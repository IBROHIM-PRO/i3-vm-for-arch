#!/usr/bin/env python3
"""
Battery Stats Rofi Modal.

Logic:
  - A DISCHARGE session = time from unplugging charger to plugging back in.
    start_cap may be any % (e.g. 80), end_cap may be any % (e.g. 5 or 0).
  - A CHARGE session = time from plugging in to unplugging.
    start_cap may be any % (e.g. 30), end_cap may be any % (e.g. 70 or 100).
  - Segment view: across ALL discharge sessions, compute average minutes spent
    in the ranges 100–80 / 80–20 / 20–5 using per-session snapshots.
  - Stats for discharge and charge shown separately, per day/week/month.
"""
import json
import os
import subprocess
from datetime import datetime, timezone, timedelta

from i3theme import P, rofi_icon, rofi_theme

DATA_FILE = os.path.expanduser("~/.local/share/battery-stats/history.json")
POWER_SUPPLY_PATH = "/sys/class/power_supply"
MAX_VALID_SESSION_MINUTES = 36 * 60
RANGE_HISTORY_DAYS = 90


# ── Hardware helpers ──────────────────────────────────────────────────────────

def read_bat(f):
    try:
        battery = next(name for name in os.listdir(POWER_SUPPLY_PATH)
                       if name.startswith("BAT"))
        with open(os.path.join(POWER_SUPPLY_PATH, battery, f)) as fh:
            return fh.read().strip()
    except Exception:
        return None


def bat_info():
    cap              = read_bat("capacity")
    status           = read_bat("status")
    energy_now       = read_bat("energy_now")
    energy_full      = read_bat("energy_full")
    energy_full_design = read_bat("energy_full_design")
    power_now        = read_bat("power_now")
    cycle_count      = read_bat("cycle_count")
    return {
        "cap":               int(cap)              if cap              else 0,
        "status":            status                or "Unknown",
        "energy_now":        int(energy_now)       if energy_now       else 0,
        "energy_full":       int(energy_full)      if energy_full      else 0,
        "energy_full_design":int(energy_full_design) if energy_full_design else 0,
        "power_now":         int(power_now)        if power_now        else 0,
        "cycle_count":       int(cycle_count)      if cycle_count      else 0,
    }


# ── Data helpers ──────────────────────────────────────────────────────────────

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"sessions": [], "daily": {}}


def ts_to_dt(ts):
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def fmt_duration(minutes, show_zero=False):
    if minutes is None or minutes < 0:
        return "—"
    if minutes < 1 and not show_zero:
        return "< 1 дақ"
    h = int(minutes) // 60
    m = int(minutes) % 60
    if h > 0:
        return f"{h} соат {m:02d} дақ"
    return f"{m} дақ"


# ── Session analytics ─────────────────────────────────────────────────────────

def get_current_session(sessions):
    """Return the open (unfinished) session, or None."""
    for s in reversed(sessions):
        if s.get("end_time") is None:
            return s
    return None


def session_elapsed(s):
    """Minutes elapsed since session start (for open sessions)."""
    try:
        t0  = ts_to_dt(s["start_time"])
        now = datetime.now(timezone.utc)
        return (now - t0).total_seconds() / 60
    except Exception:
        return None


def sessions_in_window(sessions, stype, days):
    """Return closed sessions of given type within last N days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = []
    for s in sessions:
        if s.get("type") != stype:
            continue
        dur = s.get("duration_min")
        if not dur:
            continue
        try:
            if ts_to_dt(s["start_time"]) >= cutoff:
                result.append(s)
        except Exception:
            pass
    return result


def total_minutes(sessions_list):
    return sum(s.get("duration_min", 0) or 0 for s in sessions_list
               if 0 < (s.get("duration_min", 0) or 0) <= MAX_VALID_SESSION_MINUTES)


def avg_per_day(sessions_list, days):
    t = total_minutes(sessions_list)
    return t / days if t > 0 else None


def avg_session_duration(sessions_list):
    durs = [s["duration_min"] for s in sessions_list
            if s.get("duration_min") and s["duration_min"] <= MAX_VALID_SESSION_MINUTES]
    return sum(durs) / len(durs) if durs else None


def get_segment_averages(sessions):
    """
    Across ALL discharge sessions, compute average minutes spent
    in the ranges 100–80, 80–20, 20–5 using snapshots.
    Only counts sessions that actually passed through each range.
    """
    buckets = {"100-80": [], "80-20": [], "20-5": []}

    for s in sessions:
        if s.get("type") != "discharging":
            continue
        try:
            if ts_to_dt(s["start_time"]) < datetime.now(timezone.utc) - timedelta(days=RANGE_HISTORY_DAYS):
                continue
        except Exception:
            continue
        snaps = s.get("snapshots", [])
        if len(snaps) < 2:
            continue

        def time_in_range(lo, hi):
            """Minutes spent with capacity in [lo, hi]."""
            in_r = [sn for sn in snaps if lo <= sn["cap"] <= hi]
            if len(in_r) < 2:
                return None
            try:
                # Sum only consecutive samples.  A suspend, shutdown, or
                # daemon restart can leave a multi-hour gap which is not time
                # spent draining through this range.
                minutes = 0.0
                for earlier, later in zip(in_r, in_r[1:]):
                    delta = (ts_to_dt(later["time"]) -
                             ts_to_dt(earlier["time"])).total_seconds() / 60
                    if 0 < delta <= 5:
                        minutes += delta
                return minutes if minutes > 0 else None
            except Exception:
                return None

        t1 = time_in_range(80, 100)
        t2 = time_in_range(20, 79)
        t3 = time_in_range(5,  19)

        if t1: buckets["100-80"].append(t1)
        if t2: buckets["80-20"].append(t2)
        if t3: buckets["20-5"].append(t3)

    return {k: (sum(v) / len(v) if v else None) for k, v in buckets.items()}


def last_n_sessions(sessions, stype, n=5):
    """Return last N closed sessions of given type."""
    closed = [s for s in sessions
              if s.get("type") == stype and s.get("duration_min") is not None]
    return closed[-n:]


# ── Health ────────────────────────────────────────────────────────────────────

def health_info(bat):
    rows = []
    if bat["energy_full_design"] > 0:
        pct   = bat["energy_full"] / bat["energy_full_design"] * 100
        wear  = 100 - pct
        if pct >= 90:   verdict = "Аъло  ✓"
        elif pct >= 75: verdict = "Хуб"
        elif pct >= 60: verdict = "Қабул"
        else:           verdict = "Суст — иваз кунед !"
        rows.append(("󰋌", "Саломатӣ",    f"{pct:.1f}%  ({verdict})"))
        rows.append(("󰋌", "Фарсудашавӣ", f"{wear:.1f}%"))
        ef  = bat["energy_full"]      / 1_000_000
        efd = bat["energy_full_design"] / 1_000_000
        rows.append(("󰂄", "Сиға воқеӣ / тарроҳӣ", f"{ef:.1f} / {efd:.1f} Wh"))
    cyc = bat["cycle_count"]
    if cyc:
        if cyc < 300:   cv = "Хуб"
        elif cyc < 500: cv = "Миёна"
        else:           cv = "Зиёд"
        rows.append(("󰔁", "Давраҳои зарядкунӣ", f"{cyc}  ({cv})"))
    return rows


# ── Rofi entry builders ───────────────────────────────────────────────────────

def build_entries(bat, data):
    sessions = data.get("sessions", [])
    entries  = []

    def hdr(title):
        entries.append(("header", f"━━━  {title}  ━━━"))

    def sep():
        entries.append(("sep", "─" * 48))

    def row(icon, label, value, val_color="#fabd2f", lbl_color="#ebdbb2"):
        entries.append(("row", icon, label, value, lbl_color, val_color))

    cap    = bat["cap"]
    status = bat["status"]

    # ── 1. Ҳолати ҷорӣ ────────────────────────────────────────
    hdr("⚡ Ҳолати ҷории батарея")

    if status == "Charging":
        s_str, s_icon, s_clr = "Зарядшаванда", "󱐋", "#b8bb26"
    elif status == "Discharging":
        s_str = "Истифода"
        s_icon = "󰁹"
        s_clr = "#fabd2f" if cap > 20 else "#fb4934"
    elif status == "Full":
        s_str, s_icon, s_clr = "Пур  (100%)", "󰁹", "#b8bb26"
    else:
        s_str, s_icon, s_clr = status, "󰂑", "#a89984"

    row(s_icon, "Ҳолат", f"{s_str}  {cap}%", val_color=s_clr)

    if bat["power_now"] > 0:
        row("󱤭", "Истеъмол", f"{bat['power_now']/1_000_000:.1f} W")

    if bat["energy_full"] > 0:
        row("󰂄", "Энергия", f"{bat['energy_now']/1_000_000:.1f} / {bat['energy_full']/1_000_000:.1f} Wh")

    # Current open session
    cur = get_current_session(sessions)
    if cur:
        elapsed = session_elapsed(cur)
        sc      = cur["start_cap"]
        etype   = "Зарядкунӣ" if cur["type"] == "charging" else "Истифода"
        row("󱑂", f"Сессияи ҷорӣ ({etype})",
            f"{sc}% → {cap}%  |  {fmt_duration(elapsed)} гузашт")
        delta = abs(cap - sc)
        if delta > 0 and elapsed and elapsed > 0:
            rate = elapsed / delta
            row("󰔟", "Суръати ҷорӣ", f"{rate:.1f} дақ/%")

    # Time-to-empty estimate from kernel
    if status == "Discharging" and bat["power_now"] > 0 and bat["energy_now"] > 0:
        mins_left = bat["energy_now"] / bat["power_now"] * 60
        row("⏱", "Тахминан то холӣ", fmt_duration(mins_left))

    if status == "Charging" and bat["power_now"] > 0 and bat["energy_full"] > bat["energy_now"]:
        mins_left = (bat["energy_full"] - bat["energy_now"]) / bat["power_now"] * 60
        row("⏱", "Тахминан то пурӣ", fmt_duration(mins_left), val_color="#b8bb26")

    # ── 2. Сегментҳои хомӯшӣ (миёна аз ҳама сессияҳо) ────────
    sep()
    hdr("📊 Вақти холӣ шудан аз рӯи диапазон (миёна)")

    segs = get_segment_averages(sessions)
    has_seg = any(v for v in segs.values())
    if has_seg:
        row("󰁺", "100% → 80%", fmt_duration(segs["100-80"]) if segs["100-80"] else "маълумот нест")
        row("󰁾", "80%  → 20%", fmt_duration(segs["80-20"])  if segs["80-20"]  else "маълумот нест")
        row("󰂃", "20%  → 5%",  fmt_duration(segs["20-5"])   if segs["20-5"]   else "маълумот нест",
            val_color="#fb4934")
        total_s = sum(segs.values()) if all(segs.values()) else None
        if total_s:
            row("󱧥", "100% → 5%  (якҷоя)", fmt_duration(total_s))
    else:
        row("󰂑", "Маълумот", "Daemon маълумот ҷамъ мекунад…", val_color="#a89984")

    # ── 3. Охирин сессияҳои холӣ шудан ────────────────────────
    sep()
    hdr("🔋 Охирин 5 сессияи истифода (аз заряд канда шудан)")

    d_recent = last_n_sessions(sessions, "discharging", 5)
    if d_recent:
        for s in reversed(d_recent):
            sc  = s.get("start_cap", "?")
            ec  = s.get("end_cap",   "?")
            dur = s.get("duration_min")
            mpp = s.get("min_per_pct")
            try:
                dt  = ts_to_dt(s["start_time"]).strftime("%d.%m %H:%M")
            except Exception:
                dt = "?"
            rate_str = f"  ({mpp:.1f} дақ/%)" if mpp else ""
            row("󰁹", f"{dt}  |  {sc}%→{ec}%",
                f"{fmt_duration(dur)}{rate_str}", val_color="#fabd2f")
    else:
        row("󰂑", "Сессияҳо", "Ҳанӯз нест", val_color="#a89984")

    # ── 4. Охирин сессияҳои зарядкунӣ ─────────────────────────
    sep()
    hdr("󱐋 Охирин 5 сессияи зарядкунӣ")

    c_recent = last_n_sessions(sessions, "charging", 5)
    if c_recent:
        for s in reversed(c_recent):
            sc  = s.get("start_cap", "?")
            ec  = s.get("end_cap",   "?")
            dur = s.get("duration_min")
            mpp = s.get("min_per_pct")
            try:
                dt  = ts_to_dt(s["start_time"]).strftime("%d.%m %H:%M")
            except Exception:
                dt = "?"
            rate_str = f"  ({mpp:.1f} дақ/%)" if mpp else ""
            row("󱐋", f"{dt}  |  {sc}%→{ec}%",
                f"{fmt_duration(dur)}{rate_str}", val_color="#b8bb26")
    else:
        row("󰂑", "Сессияҳо", "Ҳанӯз нест", val_color="#a89984")

    # ── 5. Омори холӣ шудан ────────────────────────────────────
    sep()
    hdr("📉 Омори истифода (холӣ шудан)")

    for label, days in [("Имрӯз", 1), ("3 рӯз", 3), ("Ҳафта", 7), ("Моҳ", 30)]:
        sl  = sessions_in_window(sessions, "discharging", days)
        tot = total_minutes(sl)
        avg = avg_per_day(sl, days)
        avg_sess = avg_session_duration(sl)
        if tot > 0:
            detail = f"{fmt_duration(tot)} умумӣ  |  ~{fmt_duration(avg)}/рӯз  |  ~{fmt_duration(avg_sess)}/сессия"
        else:
            detail = "маълумот нест"
        row("📅", label, detail, val_color="#fabd2f")

    # ── 6. Омори зарядкунӣ ─────────────────────────────────────
    sep()
    hdr("📈 Омори зарядкунӣ")

    for label, days in [("Имрӯз", 1), ("3 рӯз", 3), ("Ҳафта", 7), ("Моҳ", 30)]:
        sl  = sessions_in_window(sessions, "charging", days)
        tot = total_minutes(sl)
        avg = avg_per_day(sl, days)
        avg_sess = avg_session_duration(sl)
        if tot > 0:
            detail = f"{fmt_duration(tot)} умумӣ  |  ~{fmt_duration(avg)}/рӯз  |  ~{fmt_duration(avg_sess)}/сессия"
        else:
            detail = "маълумот нест"
        row("󱐋", label, detail, val_color="#b8bb26")

    # ── 7. Саломатии батарея ───────────────────────────────────
    sep()
    hdr("🔬 Саломатии батарея")

    for icon, lbl, val in health_info(bat):
        row(icon, lbl, val, val_color="#83a598")

    if bat["energy_full_design"] > 0:
        pct    = bat["energy_full"] / bat["energy_full_design"] * 100
        filled = round(pct / 5)
        bar    = "█" * filled + "░" * (20 - filled)
        row("", "Нишондиҳанда", f"{bar}  {pct:.0f}%", val_color="#83a598")

    return entries


# ── Rofi renderer ─────────────────────────────────────────────────────────────

# Glyph used by build_entries → icon from the shared icon set.
GLYPH_ICONS = {
    "󱐋": "battery-charging", "󰁹": "battery-good", "󰂑": "info",
    "󱤭": "bolt", "󰂄": "battery-full", "󱑂": "stopwatch", "󰔟": "timer",
    "⏱": "hourglass", "󰁺": "battery-full", "󰁾": "battery-half",
    "󰂃": "battery-low", "󱧥": "chart", "📅": "calendar", "󰋌": "heart",
    "󰔁": "refresh", "": "chart",
}
HEADER_ICONS = (
    ("Ҳолати ҷори", "battery-good"), ("диапазон", "chart"),
    ("сессияи истифода", "history"), ("сессияи зарядкунӣ", "battery-charging"),
    ("истифода (холӣ", "calendar"), ("зарядкунӣ", "plug"), ("Саломатӣ", "heart"),
)
ROW_SEP = "\x1e"


def render_rofi(entries):
    lines = []
    for e in entries:
        if e[0] == "header":
            title = e[1].strip("━ ").split(" ", 1)[-1]
            key = next((k for word, k in HEADER_ICONS if word in title), "info")
            lines.append(f"<span foreground='{P['blue']}' size='large'><b>{title}</b></span>"
                         + rofi_icon(key))
        elif e[0] == "sep":
            continue
        elif e[0] == "row":
            _, icon, label, value, lbl_clr, val_clr = e
            key = GLYPH_ICONS.get(icon)
            glyph = "" if key and rofi_icon(key) else f"<span foreground='{P['blue']}'>{icon}</span>  "
            l_s = f"<span foreground='{P['fg4']}'>{label:<30}</span>"
            v_s = f"<span foreground='{val_clr}'><b>{value}</b></span>"
            lines.append(f"{glyph}{l_s} {v_s}" + (rofi_icon(key) if key else ""))
    return ROW_SEP.join(lines)


def main():
    bat  = bat_info()
    data = load_data()
    text = render_rofi(build_entries(bat, data))

    rofi_cmd = [
        "rofi", "-dmenu", "-i", "-markup-rows",
        "-me-select-entry", "",
        "-me-accept-entry", "",
        "-me-accept-custom", "",
        "-p", "󰁹 Батарея",
        "-sep", ROW_SEP, "-no-custom",
        "-font", "JetBrainsMono Nerd Font 11",
    ] + rofi_theme(width="52%", accent=P["green"], lines=16,
                   icon_size="1.5em", inputbar=False)


    while True:
        result = subprocess.run(rofi_cmd, input=text, text=True, capture_output=True)
        if result.returncode != 0:
            break


if __name__ == "__main__":
    main()
