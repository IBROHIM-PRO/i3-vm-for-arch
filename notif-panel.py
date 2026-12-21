#!/usr/bin/env python3
"""
Notification side-panel — macOS-style, right edge of the screen.
Super+n to toggle. Closes when another window becomes active.
"""
import json
import os
import re
import signal
import subprocess
import sys
import tkinter as tk
from datetime import datetime, timezone
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_DIR    = Path.home() / ".local/share/notif-center"
HIST_FILE   = DATA_DIR / "history.json"
MUTE_FILE   = DATA_DIR / "muted_apps.json"
PID_FILE    = DATA_DIR / "panel.pid"
PANEL_TITLE = "notif-panel-window"

# ── Theme (shared Gruvbox palette, see i3theme.py) ─────────────────────────────
from i3theme import P, font, icon as icon_path

BG         = P["bg0h"]
SIDEBAR_BG = P["bg0h"]
CARD_BG    = P["bg0"]
CARD_HOV   = P["bg1"]
BORDER     = P["bg1"]
FG         = P["fg"]
FG2        = P["fg4"]
FG3        = P["gray"]
ACCENT     = P["blue"]
GREEN      = P["green"]
ORANGE     = P["orange"]
RED        = P["red"]
YELLOW     = P["yellow"]

PANEL_W    = 420
BAR_H      = 30

URGENCY_COLOR = {"low": FG2, "normal": FG, "critical": RED}

# App name fragment → icon key in ~/.local/share/i3-icons
APP_ICON_KEYS = (
    ("telegram", "send"), ("chrome", "globe"), ("chromium", "globe"),
    ("firefox", "globe"), ("whatsapp", "chat"), ("discord", "chat"),
    ("slack", "chat"), ("mail", "envelope"), ("thunderbird", "envelope"),
    ("flameshot", "camera"), ("wallpaper", "images"), ("battery", "battery-good"),
    ("volume", "volume"), ("pasystray", "volume"), ("network", "wifi"),
    ("bluetooth", "bluetooth"), ("blueman", "bluetooth"), ("code", "code"),
    ("jetbrains", "code"), ("bruno", "code"),
)

APP_ICONS = {
    "telegram": "\uf2c6", "discord": "\uf392", "chrome": "\uf268",
    "firefox": "\uf269", "spotify": "\uf1bc", "volume": "\uf028",
    "network": "\uf1eb", "battery": "\uf240", "flameshot": "\U000f024f",
    "code": "\U000f0a1e", "jetbrains": "\ue7b5",
}

_IMAGES = {}


def tk_icon(key, size=24):
    """PhotoImage for an icon key (cached), or None when icons are not built."""
    path = icon_path(key, size)
    if not path:
        return None
    if (path, size) not in _IMAGES:
        try:
            _IMAGES[(path, size)] = tk.PhotoImage(file=path)
        except tk.TclError:
            return None
    return _IMAGES[(path, size)]


def app_icon_key(app_name):
    lo = app_name.lower()
    return next((key for name, key in APP_ICON_KEYS if name in lo), "bell")

def get_icon(app_name):
    lo = app_name.lower()
    for k, v in APP_ICONS.items():
        if k in lo:
            return v
    return "\uf0f3"

# ── Data helpers ───────────────────────────────────────────────────────────────
def load_history():
    try:
        return json.loads(HIST_FILE.read_text())
    except Exception:
        return []

def save_history(h):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = HIST_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(h, indent=2))
    os.replace(tmp, HIST_FILE)

def load_muted():
    # Keys are lower-case app names, shared with notif-center.py/notif-hook.sh.
    try:
        return {k.lower(): v for k, v in json.loads(MUTE_FILE.read_text()).items()}
    except Exception:
        return {}

def set_app_streams_mute(app_name, mute):
    """(Un)mute only the audio streams that belong to app_name."""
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

def save_muted(m):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MUTE_FILE.write_text(json.dumps(m, indent=2))

def fmt_time(ts):
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local = dt.astimezone()
        diff  = (datetime.now(tz=local.tzinfo) - local).total_seconds()
        if diff < 60:      return "just now"
        elif diff < 3600:  return f"{int(diff//60)}m ago"
        elif diff < 86400: return f"{int(diff//3600)}h ago"
        else:              return local.strftime("%d %b")
    except Exception:
        return ""

# ── PID ────────────────────────────────────────────────────────────────────────
def write_pid():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))

def read_pid():
    try:
        return int(PID_FILE.read_text().strip())
    except Exception:
        return None

def is_panel_process(pid):
    """Guard against a stale PID file whose PID now belongs to another app."""
    try:
        return b"notif-panel" in Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return False

def kill_running():
    pid = read_pid()
    if pid and pid != os.getpid() and not is_panel_process(pid):
        PID_FILE.unlink(missing_ok=True)
        return False
    if pid and pid != os.getpid():
        try:
            os.kill(pid, signal.SIGTERM)
            PID_FILE.unlink(missing_ok=True)
            return True
        except ProcessLookupError:
            PID_FILE.unlink(missing_ok=True)
    return False

def focused_area():
    """(x, y, width, height) of the focused workspace, excluding i3bar.

    winfo_screenwidth/height describe the whole X screen (both monitors), so
    use i3's view of the focused output instead.
    """
    try:
        out = subprocess.run(["i3-msg", "-t", "get_workspaces"],
                             capture_output=True, text=True, timeout=2).stdout
        for ws in json.loads(out):
            if ws.get("focused"):
                r = ws["rect"]
                return r["x"], r["y"], r["width"], r["height"]
    except Exception:
        pass
    return None

def get_active_window_title():
    try:
        r = subprocess.run(["xprop", "-root", "_NET_ACTIVE_WINDOW"],
                           capture_output=True, text=True, timeout=0.3)
        m = re.search(r'0x[0-9a-fA-F]+', r.stdout)
        if not m:
            return ""
        r2 = subprocess.run(["xprop", "-id", m.group(0), "WM_NAME"],
                            capture_output=True, text=True, timeout=0.3)
        m2 = re.search(r'"(.+)"', r2.stdout)
        return m2.group(1) if m2 else ""
    except Exception:
        return ""


def focus_notification_source(app_name):
    """Switch to and focus the window that produced a notification."""
    if not app_name:
        return

    aliases = {
        "telegram": "telegram", "telegram desktop": "telegram",
        "tdesktop": "telegram", "google chrome": "google-chrome",
        "chrome": "google-chrome", "code": "code", "vscode": "code",
    }
    needle = aliases.get(app_name.lower(), app_name.lower())

    try:
        result = subprocess.run(["i3-msg", "-t", "get_tree"],
                                capture_output=True, text=True, timeout=2)
        tree = json.loads(result.stdout)

        def find(node, workspace=None):
            if node.get("type") == "workspace":
                workspace = node.get("name")
            props = node.get("window_properties") or {}
            haystack = " ".join((props.get("class", ""),
                                  props.get("instance", ""),
                                  node.get("name", ""))).lower()
            if node.get("window") and needle in haystack:
                return node.get("id"), workspace
            for child in node.get("nodes", []) + node.get("floating_nodes", []):
                found = find(child, workspace)
                if found:
                    return found
            return None

        found = find(tree)
        if found:
            con_id, workspace = found
            command = f"workspace {json.dumps(workspace)}; [con_id={con_id}] focus" if workspace else f"[con_id={con_id}] focus"
            subprocess.run(["i3-msg", command], capture_output=True,
                           text=True, timeout=2)
    except Exception:
        pass

# ── Panel ──────────────────────────────────────────────────────────────────────
class NotifPanel:
    def __init__(self):
        self.root = tk.Tk()
        global FONT_ICON, FONT_HEAD, FONT_B, FONT_SM, FONT_XS
        FONT_ICON = font(13)
        FONT_HEAD = font(15, "bold")
        FONT_B    = font(11, "bold")
        FONT_SM   = font(10)
        FONT_XS   = font(9)
        self.root.title(PANEL_TITLE)
        self.root.configure(bg=BG)
        # overrideredirect=False — i3 manages focus → _NET_ACTIVE_WINDOW works
        # titlebar removed via i3 rule: border none
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.97)

        area = focused_area()
        if area:
            x, y, w, h = area
        else:
            x, y = 0, BAR_H
            w = self.root.winfo_screenwidth()
            h = self.root.winfo_screenheight() - BAR_H
        self.root.geometry(f"{PANEL_W}x{h}+{x + w - PANEL_W}+{y}")
        self.root.update_idletasks()

        self._build_ui()
        self._reload()

        self.root.bind("<Escape>", lambda e: self._close())
        self.root.focus_force()
        self._alive = True
        self._spy_proc = None
        self._focus_lost = False
        # After 1.2 s start watching _NET_ACTIVE_WINDOW in a background thread
        self.root.after(1200, self._start_spy)

        write_pid()
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _start_spy(self):
        """Run xprop -spy -root _NET_ACTIVE_WINDOW in a thread.
        When active window changes to something other than ours, close."""
        import threading
        if not self._alive:
            return
        # _NET_ACTIVE_WINDOW names the WM-managed toplevel ("wrapper"), not
        # the inner Tk window returned by winfo_id(). Read both here, on the
        # Tk thread: Tk calls are not safe from the watcher thread.
        self._our_xids = {self.root.winfo_id()}
        try:
            self._our_xids.add(int(self.root.wm_frame(), 16))
        except (tk.TclError, ValueError):
            pass
        t = threading.Thread(target=self._spy_thread, daemon=True)
        t.start()
        self._poll_focus()

    def _poll_focus(self):
        if not self._alive:
            return
        if self._focus_lost:
            self._close()
        else:
            self.root.after(150, self._poll_focus)

    def _spy_thread(self):
        try:
            self._spy_proc = subprocess.Popen(
                ["xprop", "-spy", "-root", "_NET_ACTIVE_WINDOW"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True
            )
            for line in self._spy_proc.stdout:
                if not self._alive:
                    break
                # line: _NET_ACTIVE_WINDOW(WINDOW): window id # 0xABCDEF
                m = re.search(r'0x([0-9a-fA-F]+)', line)
                if not m:
                    continue
                active_xid = int(m.group(1), 16)
                if active_xid != 0 and active_xid not in self._our_xids:
                    self._focus_lost = True  # picked up by _poll_focus
                    break
        except Exception:
            pass

    def _close(self):
        self._alive = False
        try:
            if self._spy_proc:
                self._spy_proc.terminate()
        except Exception:
            pass
        PID_FILE.unlink(missing_ok=True)
        try:
            self.root.destroy()
        except Exception:
            pass

    def _mk_icon_btn(self, parent, icon, fg_n, fg_h, cmd, bg=None, key=None):
        """Round-ish icon button: PNG icon when available, glyph otherwise."""
        b = bg or SIDEBAR_BG
        img = tk_icon(key, 20) if key else None
        lbl = tk.Label(parent, text="" if img else icon, image=img or "",
                       font=FONT_ICON, bg=b, fg=fg_n, cursor="hand2",
                       padx=7, pady=6, bd=0)
        lbl.bind("<Button-1>", lambda e: cmd())
        lbl.bind("<Enter>",    lambda e: lbl.configure(fg=fg_h, bg=CARD_HOV))
        lbl.bind("<Leave>",    lambda e: lbl.configure(fg=fg_n, bg=b))
        return lbl

    def _build_ui(self):
        # ── Header
        hdr = tk.Frame(self.root, bg=SIDEBAR_BG, height=64)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)

        logo = tk_icon("bell-ring", 32)
        if logo:
            tk.Label(hdr, image=logo, bg=SIDEBAR_BG).pack(side="left", padx=(18, 0))
        tk.Label(hdr, text="Огоҳиҳо", font=FONT_HEAD,
                 bg=SIDEBAR_BG, fg=FG, anchor="w").pack(
            side="left", padx=12, pady=16)

        btn_f = tk.Frame(hdr, bg=SIDEBAR_BG)
        btn_f.pack(side="right", padx=12)
        self._mk_icon_btn(btn_f, "󰩺", FG3, RED,   self._clear_all, key="trash").pack(side="right", padx=2)
        self._mk_icon_btn(btn_f, "󰑐", FG3, ACCENT, self._reload, key="refresh").pack(side="right", padx=2)
        # global mute toggle
        self.mute_btn = self._mk_icon_btn(
            btn_f, "󰖀", FG3, ORANGE, self._toggle_mute_all, key="volume")
        self.mute_btn.pack(side="right", padx=4)

        # separator
        tk.Frame(self.root, bg=ACCENT, height=2).pack(fill="x")

        # (mute_frame kept as empty placeholder — no per-app bar)
        self.mute_frame = tk.Frame(self.root, bg=BG)
        self.mute_frame.pack(fill="x")

        # scroll canvas
        self.canvas = tk.Canvas(self.root, bg=BG,
                                highlightthickness=0, borderwidth=0)
        self.canvas.pack(fill="both", expand=True)

        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self._cwin = self.canvas.create_window(
            (0, 0), window=self.list_frame, anchor="nw")

        self.list_frame.bind("<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
            lambda e: self.canvas.itemconfig(self._cwin, width=e.width))

        self.canvas.bind_all("<Button-4>",
            lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind_all("<Button-5>",
            lambda e: self.canvas.yview_scroll(2, "units"))

    # ── Data ───────────────────────────────────────────────────────────────────
    def _is_all_muted(self):
        apps = list(dict.fromkeys(
            n.get("app", "") for n in self.history if n.get("app")))
        return bool(apps) and all(a.lower() in self.muted for a in apps)

    def _reload(self):
        self.history = load_history()
        self.muted   = load_muted()
        # update global mute button icon
        try:
            muted = self._is_all_muted()
            img = tk_icon("volume-mute" if muted else "volume", 20)
            if img:
                self.mute_btn.configure(image=img)
            else:
                self.mute_btn.configure(text="󰝟" if muted else "󰖀",
                                        fg=ORANGE if muted else FG3)
        except Exception:
            pass
        self._render_list()

    def _toggle_mute_all(self):
        apps = list(dict.fromkeys(
            n.get("app", "") for n in self.history if n.get("app")))
        m = load_muted()
        mute = not self._is_all_muted()
        for a in apps:
            if mute:
                m[a.lower()] = True
            else:
                m.pop(a.lower(), None)
            set_app_streams_mute(a, mute)
        save_muted(m)
        self._reload()

    def _render_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.history:
            empty = tk.Frame(self.list_frame, bg=BG)
            empty.pack(fill="both", expand=True, pady=80)
            img = tk_icon("bell-check", 96)
            if img:
                tk.Label(empty, image=img, bg=BG).pack()
            else:
                tk.Label(empty, text="\uf0f3", font=font(40),
                         bg=BG, fg=BORDER).pack()
            tk.Label(empty, text="Огоҳӣ нест", font=FONT_B,
                     bg=BG, fg=FG2).pack(pady=(12, 2))
            tk.Label(empty, text="Ҳама чиз тоза аст", font=FONT_XS,
                     bg=BG, fg=FG3).pack()
            return

        groups: dict = {}
        for n in self.history:
            a = n.get("app", "Unknown")
            groups.setdefault(a, []).append(n)

        for app, notifs in groups.items():
            self._render_group(app, notifs)

    def _render_group(self, app, notifs):
        ghdr = tk.Frame(self.list_frame, bg=BG)
        ghdr.pack(fill="x", padx=14, pady=(16, 6))

        img = tk_icon(app_icon_key(app), 24)
        if img:
            tk.Label(ghdr, image=img, bg=BG).pack(side="left")
        else:
            tk.Label(ghdr, text=get_icon(app), font=FONT_ICON,
                     bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(ghdr, text=f"  {app.upper()}", font=FONT_B,
                 bg=BG, fg=FG2).pack(side="left")
        tk.Label(ghdr, text=f" {len(notifs)} ", font=FONT_XS,
                 bg=CARD_HOV, fg=FG).pack(side="left", padx=8)

        clr = tk.Label(ghdr, text="Clear", font=FONT_XS,
                       bg=BG, fg=FG3, cursor="hand2")
        clr.pack(side="right", padx=4)
        clr.bind("<Button-1>", lambda e, a=app: self._clear_group(a))
        clr.bind("<Enter>",    lambda e: clr.configure(fg=RED))
        clr.bind("<Leave>",    lambda e: clr.configure(fg=FG3))

        for notif in notifs:
            self._render_card(notif)

    def _render_card(self, notif):
        app     = notif.get("app", "Unknown")
        summary = notif.get("summary", "")
        body    = notif.get("body", "")
        urgency = notif.get("urgency", "normal")
        ts      = notif.get("received_at", "")

        urg_col    = URGENCY_COLOR.get(urgency.lower(), FG)
        stripe_col = (RED    if urgency.lower() == "critical" else
                      ACCENT if urgency.lower() == "normal"   else BORDER)

        wrap = tk.Frame(self.list_frame, bg=BG)
        wrap.pack(fill="x", padx=12, pady=3)

        card = tk.Frame(wrap, bg=CARD_BG, highlightthickness=0)
        card.pack(fill="x")

        tk.Frame(card, bg=stripe_col, width=3).pack(side="left", fill="y")

        inner = tk.Frame(card, bg=CARD_BG)
        inner.pack(side="left", fill="both", expand=True, padx=14, pady=12)

        # top row: time  (actions shown on hover)
        top = tk.Frame(inner, bg=CARD_BG)
        top.pack(fill="x", pady=(0, 4))

        tk.Label(top, text=fmt_time(ts), font=FONT_XS,
                 bg=CARD_BG, fg=FG3).pack(side="left")

        # dismiss — hidden until hover
        dis = tk.Label(top, text="󰅖", font=FONT_ICON,
                       bg=CARD_BG, fg=CARD_BG, cursor="hand2")
        dis.pack(side="right", padx=(4, 0))
        dis.bind("<Button-1>", lambda e, n=notif: self._delete_notif(n))
        dis.bind("<Enter>",    lambda e: dis.configure(fg=RED))
        dis.bind("<Leave>",    lambda e: dis.configure(fg=CARD_BG))

        # (per-card mute removed — use global mute button in header)

        summary_label = None
        body_label = None
        if summary:
            summary_label = tk.Label(inner, text=summary, font=FONT_B,
                                     bg=CARD_BG, fg=urg_col,
                                     wraplength=PANEL_W - 80,
                                     justify="left", anchor="w")
            summary_label.pack(fill="x")
        if body:
            body_label = tk.Label(inner, text=body, font=FONT_SM,
                                  bg=CARD_BG, fg=FG2,
                                  wraplength=PANEL_W - 80,
                                  justify="left", anchor="w")
            body_label.pack(fill="x", pady=(3, 0))

        def open_source(_event=None, source=app):
            focus_notification_source(source)

        # hover: reveal dismiss icon + highlight card
        def on_enter(e, c=card):
            c.configure(bg=CARD_HOV)
            inner.configure(bg=CARD_HOV)
            top.configure(bg=CARD_HOV)
            for lbl in c.winfo_children():
                try: lbl.configure(bg=CARD_HOV)
                except Exception: pass
            dis.configure(fg=RED, bg=CARD_HOV)
        def on_leave(e, c=card):
            c.configure(bg=CARD_BG)
            inner.configure(bg=CARD_BG)
            top.configure(bg=CARD_BG)
            for lbl in c.winfo_children():
                try: lbl.configure(bg=CARD_BG)
                except Exception: pass
            dis.configure(fg=CARD_BG, bg=CARD_BG)

        for w in (card, inner, top):
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", open_source)
        for w in (summary_label, body_label):
            if w is not None:
                w.bind("<Enter>", on_enter)
                w.bind("<Leave>", on_leave)
                w.bind("<Button-1>", open_source)

    def _delete_notif(self, notif):
        h   = load_history()
        key = (notif.get("id"), notif.get("app"), notif.get("received_at"))
        save_history([n for n in h
                      if (n.get("id"), n.get("app"),
                          n.get("received_at")) != key])
        self._reload()

    def _clear_group(self, app):
        save_history([n for n in load_history() if n.get("app") != app])
        self._reload()

    def _clear_all(self):
        save_history([])
        self._reload()

    def run(self):
        self.root.mainloop()

# ── Entry point ────────────────────────────────────────────────────────────────
def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "--toggle"
    if arg == "--close":
        kill_running()
        return
    if arg == "--toggle":
        if kill_running():
            return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    NotifPanel().run()

if __name__ == "__main__":
    main()
