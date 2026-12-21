#!/usr/bin/env python3
"""
Notification Center for i3 / dunst.
- Shows dunst notification history in rofi modal
- Click notification → focus its source app window (via i3-msg)
- Mute/unmute notification sounds per app
- Clear all / clear individual
- Auto-removes old notifications (>15 shown → oldest disappear from bottom)
- Store extra history in ~/.local/share/notif-center/history.json
  (dunst history is limited; we maintain our own persistent log)
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

DATA_DIR = os.path.expanduser("~/.local/share/notif-center")
DATA_FILE = os.path.join(DATA_DIR, "history.json")
MUTE_FILE = os.path.join(DATA_DIR, "muted_apps.json")
MAX_VISIBLE = 20
MAX_STORE = 200
ROW_SEP = "\x1e"

os.makedirs(DATA_DIR, exist_ok=True)


# ── Data helpers ──────────────────────────────────────────────────────────────

def load_history():
    try:
        with open(DATA_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def save_history(history):
    # History is kept newest-first, so keep the head of the list.
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(history[:MAX_STORE], f, indent=2)
    os.replace(tmp, DATA_FILE)


def load_muted():
    try:
        with open(MUTE_FILE) as f:
            return {k.lower(): v for k, v in json.load(f).items()}
    except Exception:
        return {}


def save_muted(muted):
    with open(MUTE_FILE, "w") as f:
        json.dump(muted, f, indent=2)


# ── Dunst integration ─────────────────────────────────────────────────────────

def get_dunst_history():
    """Fetch dunst notification history via dunstctl."""
    try:
        result = subprocess.run(
            ["dunstctl", "history"],
            capture_output=True, text=True, timeout=3
        )
        if result.returncode != 0:
            return []
        data = json.loads(result.stdout)
        notifs = []
        for item in (data.get("data") or [[]])[0]:
            def gv(field):
                v = item.get(field, {})
                if isinstance(v, dict):
                    return v.get("data", "")
                return v or ""
            notifs.append({
                "id": str(gv("id")),
                "app": str(gv("appname")) or "Unknown",
                "summary": str(gv("summary")),
                "body": str(gv("body")),
                "time": str(gv("timestamp")),
                "icon": str(gv("icon_path")),
                "source": "dunst",
            })
        return notifs
    except Exception:
        return []


def merge_history(stored, dunst_notifs):
    """Merge dunst history into our stored history.

    dunst recycles ids after a restart, so the content is part of the key.
    """
    def key(n):
        return (n.get("id"), n.get("app"), n.get("summary"), n.get("body"))

    existing = {key(n) for n in stored}
    for n in dunst_notifs:
        if key(n) not in existing:
            n["received_at"] = datetime.now(timezone.utc).isoformat()
            stored.append(n)
            existing.add(key(n))
    # Sort newest first
    stored.sort(key=lambda n: n.get("received_at", ""), reverse=True)
    return stored


# ── App focus helpers ─────────────────────────────────────────────────────────

def focus_app(app_name):
    """Try to focus window matching the app name using i3-msg."""
    if not app_name or app_name.lower() in ("unknown", "dunst", "system", ""):
        return

    # Map common app/notification names to i3 window class substrings
    app_map = {
        "telegram": "telegram",
        "telegram desktop": "telegram",
        "tdesktop": "telegram",
        "chrome": "google-chrome",
        "google chrome": "google-chrome",
        "google-chrome": "google-chrome",
        "firefox": "firefox",
        "slack": "slack",
        "discord": "discord",
        "thunderbird": "thunderbird",
        "evolution": "evolution",
        "code": "code",
        "vscode": "code",
    }

    key = app_name.lower()
    search_term = app_map.get(key, key)

    # Walk i3 tree to find a matching window and focus it
    try:
        result = subprocess.run(
            ["i3-msg", "-t", "get_tree"],
            capture_output=True, text=True, timeout=3
        )
        tree = json.loads(result.stdout)

        def find_window(node):
            """Recursively find first window whose class/name matches search_term."""
            win_class = (node.get("window_properties") or {}).get("class", "").lower()
            win_title = (node.get("name") or "").lower()
            win_instance = (node.get("window_properties") or {}).get("instance", "").lower()
            if node.get("window") and (
                search_term in win_class or
                search_term in win_instance or
                search_term in win_title
            ):
                return node["id"]
            for child in node.get("nodes", []) + node.get("floating_nodes", []):
                found = find_window(child)
                if found:
                    return found
            return None

        win_id = find_window(tree)
        if win_id:
            subprocess.run(
                ["i3-msg", f"[con_id={win_id}]", "focus"],
                capture_output=True, timeout=3
            )
    except Exception:
        pass


# ── Sound mute via PulseAudio/PipeWire ───────────────────────────────────────

def set_app_streams_mute(app_name, mute):
    """(Un)mute only the PipeWire/PulseAudio streams that belong to app_name."""
    needle = app_name.lower()
    try:
        out = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                             capture_output=True, text=True, timeout=3).stdout
        streams = json.loads(out or "[]")
    except Exception:
        return
    for stream in streams:
        props = stream.get("properties", {})
        names = " ".join(str(props.get(k, "")) for k in (
            "application.name", "application.process.binary",
            "application.id")).lower()
        if needle and needle in names:
            subprocess.run(["pactl", "set-sink-input-mute",
                            str(stream.get("index")), "1" if mute else "0"],
                           capture_output=True, timeout=3)


def mute_app_sound(app_name, muted_dict):
    """Toggle sound mute for this app.

    The muted list is shared with notif-panel.py and notif-hook.sh; the hook
    mutes the app's streams whenever a new notification from it arrives.
    """
    key = app_name.lower()
    if key in muted_dict:
        del muted_dict[key]
        action = "unmuted"
    else:
        muted_dict[key] = True
        action = "muted"
    save_muted(muted_dict)
    set_app_streams_mute(app_name, action == "muted")
    return action


# ── Rofi rendering ────────────────────────────────────────────────────────────

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_entry(n, idx, muted, max_show):
    app = n.get("app", "Unknown")
    # Keep every entry exactly three lines tall (rofi -eh 3).
    summary = " ".join(str(n.get("summary", "")).split())
    body = " ".join(str(n.get("body", "")).split())
    received = n.get("received_at", "")

    is_muted = app.lower() in muted

    mute_icon = "󰝟" if is_muted else "󰕾"
    mute_color = "#fb4934" if is_muted else "#83a598"

    try:
        dt = datetime.fromisoformat(received)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        time_str = dt.astimezone().strftime("%H:%M")
    except Exception:
        time_str = ""

    app_colored = f"<span foreground='#83a598' font_weight='bold'>{esc(app)}</span>"
    mute_s = f"<span foreground='{mute_color}'>{mute_icon}</span>"
    time_s = f"<span foreground='#504945' size='small'>{esc(time_str)}</span>"
    summary_s = f"<span foreground='#ebdbb2' font_weight='bold'>{esc(summary)}</span>"
    body_s = f"<span foreground='#a89984' size='small'>{esc(body[:80])}</span>"

    line = f"{mute_s} {app_colored}  {time_s}\n  {summary_s}\n  {body_s}"
    return line


def show_rofi(history, muted):
    if not history:
        items = ["<span foreground='#504945'>Паёмҳо нест</span>"]
        entries_meta = [None]
    else:
        # Show newest first, max MAX_VISIBLE
        visible = history[:MAX_VISIBLE]
        items = []
        entries_meta = []
        for i, n in enumerate(visible):
            items.append(render_entry(n, i, muted, MAX_VISIBLE))
            entries_meta.append(n)

        # Separator + actions
        items.append("<span foreground='#504945'>──────────────────────────────────────</span>")
        entries_meta.append({"_action": "sep"})

        items.append("<span foreground='#fb4934' font_weight='bold'>󰆴  Ҳамаро тоза кунед (Clear All)</span>")
        entries_meta.append({"_action": "clear_all"})

    # Entries span three lines, so separate rows with RS (0x1e) instead of a
    # newline; otherwise rofi shows each line as its own row and the selected
    # index no longer matches entries_meta.
    text = ROW_SEP.join(i.replace(ROW_SEP, " ") for i in items)

    rofi_cmd = [
        "rofi", "-dmenu", "-i", "-markup-rows",
        "-sep", ROW_SEP, "-eh", "3",
        "-p", "󰂞 Паёмҳо",
        "-me-select-entry", "",
        "-me-accept-entry", "MousePrimary",
        "-format", "i",
        "-theme-str", (
            "window { width: 48%; border-radius: 12px; border: 2px; "
            "border-color: #458588; background-color: #1d2021; padding: 10px; }"
        ),
        "-theme-str", "inputbar { enabled: false; }",
        "-theme-str", "listview { columns: 1; lines: 15; spacing: 4px; border: 0px; }",
        "-theme-str", "element { padding: 8px 12px; border-radius: 8px; }",
        "-theme-str", "element normal normal { background-color: transparent; text-color: #ebdbb2; }",
        "-theme-str", "element alternate normal { background-color: rgba(255,255,255,0.02); text-color: #ebdbb2; }",
        "-theme-str", "element selected normal { background-color: #282828; border: 1px; border-color: #458588; }",
        "-font", "Hack Nerd Font 12",
    ]

    result = subprocess.run(rofi_cmd, input=text, text=True, capture_output=True)
    return result.returncode, result.stdout.strip(), entries_meta


def handle_selection(sel_index_str, entries_meta, history, muted):
    try:
        idx = int(sel_index_str)
    except ValueError:
        return history, muted, False

    if idx < 0 or idx >= len(entries_meta):
        return history, muted, False

    meta = entries_meta[idx]
    if meta is None:
        return history, muted, False

    action = meta.get("_action")

    if action == "clear_all":
        history.clear()
        save_history(history)
        return history, muted, True

    if action == "sep":
        return history, muted, True

    # Regular notification: first click = focus app, hold Shift or secondary = mute toggle
    # Since rofi can't easily distinguish modifier keys, we use a secondary menu
    app = meta.get("app", "Unknown")
    notif_id = meta.get("id", "")

    # Show action sub-menu
    sub_items = [
        f"<span foreground='#b8bb26'>󰏬  Ба барнома гузар: {esc(app)}</span>",
        f"<span foreground='#83a598'>{'󰝟  Садоро фаъол кун' if app.lower() in muted else '󰕾  Садоро хомӯш кун'}: {esc(app)}</span>",
        f"<span foreground='#fb4934'>󰆴  Ин паёмро нест кун</span>",
    ]
    sub_text = "\n".join(sub_items)

    sub_cmd = [
        "rofi", "-dmenu", "-i", "-markup-rows",
        "-p", f"󰂞 {esc(app)}",
        "-format", "i",
        "-me-select-entry", "",
        "-me-accept-entry", "MousePrimary",
        "-theme-str", (
            "window { width: 35%; border-radius: 12px; border: 2px; "
            "border-color: #458588; background-color: #1d2021; padding: 10px; }"
        ),
        "-theme-str", "inputbar { enabled: false; }",
        "-theme-str", "listview { columns: 1; lines: 4; spacing: 4px; border: 0px; }",
        "-theme-str", "element { padding: 10px 14px; border-radius: 8px; }",
        "-theme-str", "element normal normal { background-color: transparent; text-color: #ebdbb2; }",
        "-theme-str", "element selected normal { background-color: #282828; border: 1px; border-color: #458588; }",
        "-font", "Hack Nerd Font 13",
    ]

    sub_result = subprocess.run(sub_cmd, input=sub_text, text=True, capture_output=True)
    if sub_result.returncode != 0:
        return history, muted, True

    try:
        sub_idx = int(sub_result.stdout.strip())
    except ValueError:
        return history, muted, True

    if sub_idx == 0:
        # Focus app
        focus_app(app)
        return history, muted, False  # keep main open
    elif sub_idx == 1:
        # Mute toggle
        mute_app_sound(app, muted)
        muted = load_muted()
        return history, muted, True  # reopen to show updated
    elif sub_idx == 2:
        # Remove this notification
        history = [n for n in history if not (
            n.get("id") == notif_id and n.get("app") == app
        )]
        save_history(history)
        return history, muted, True

    return history, muted, False


def main():
    # Sync dunst history into our store
    history = load_history()
    dunst_notifs = get_dunst_history()
    history = merge_history(history, dunst_notifs)
    save_history(history)

    muted = load_muted()

    keep_open = True
    while keep_open:
        retcode, sel, entries_meta = show_rofi(history, muted)
        if retcode != 0 or not sel:
            break
        history, muted, keep_open = handle_selection(sel, entries_meta, history, muted)


if __name__ == "__main__":
    main()
