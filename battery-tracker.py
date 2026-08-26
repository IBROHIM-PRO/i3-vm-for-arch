#!/usr/bin/env python3
"""
Battery tracker daemon.
Logs every discharge/charge session with timestamps and capacity snapshots.
Runs in background, wakes every 60s.
Data: ~/.local/share/battery-stats/history.json
"""
import json
import os
import sys
import time
import atexit
from datetime import datetime, timezone

DATA_DIR = os.path.expanduser("~/.local/share/battery-stats")
DATA_FILE = os.path.join(DATA_DIR, "history.json")
PID_FILE = os.path.join(DATA_DIR, "tracker.pid")
BAT_PATH = "/sys/class/power_supply/BAT0"
POLL_INTERVAL = 60  # seconds
# A laptop cannot legitimately keep one uninterrupted charge/discharge session
# for days. This also protects statistics after a suspended system or a clock
# change.
MAX_RESUMABLE_SESSION_MINUTES = 36 * 60


def bat_info():
    def read(f):
        try:
            with open(os.path.join(BAT_PATH, f)) as fh:
                return fh.read().strip()
        except Exception:
            return None

    cap = read("capacity")
    status = read("status")
    if cap is None or status is None:
        return None, None
    return int(cap), status  # status: Charging / Discharging / Full / Not charging


def load_data():
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"sessions": [], "daily": {}}


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def now_ts():
    return datetime.now(timezone.utc).isoformat()


def now_date():
    return datetime.now().strftime("%Y-%m-%d")


def close_session(session, end_cap, end_ts):
    """Finalize a session: compute duration, delta, rate."""
    session["end_time"] = end_ts
    session["end_cap"] = end_cap
    try:
        t0 = datetime.fromisoformat(session["start_time"])
        t1 = datetime.fromisoformat(end_ts)
        if t0.tzinfo is None:
            t0 = t0.replace(tzinfo=timezone.utc)
        if t1.tzinfo is None:
            t1 = t1.replace(tzinfo=timezone.utc)
        duration_min = (t1 - t0).total_seconds() / 60
        session["duration_min"] = round(duration_min, 1)
        delta_cap = abs(end_cap - session["start_cap"])
        session["delta_cap"] = delta_cap
        if delta_cap > 0 and duration_min > 0:
            session["min_per_pct"] = round(duration_min / delta_cap, 2)
    except Exception:
        pass


def new_session(stype, ts, cap, date):
    return {
        "type": stype,          # "discharging" | "charging"
        "start_time": ts,
        "start_cap": cap,
        "end_time": None,
        "end_cap": None,
        "duration_min": None,
        "delta_cap": None,
        "min_per_pct": None,
        "snapshots": [{"time": ts, "cap": cap}],
        "date": date,
    }


def status_to_type(status):
    return "discharging" if status == "Discharging" else "charging"


def main():
    data = load_data()
    with open(PID_FILE, "w") as f:
        f.write(str(os.getpid()))

    def clear_pid():
        try:
            if open(PID_FILE).read().strip() == str(os.getpid()):
                os.unlink(PID_FILE)
        except OSError:
            pass
    atexit.register(clear_pid)
    sessions = data.setdefault("sessions", [])

    prev_cap, prev_status = bat_info()
    current_session = None

    # Resume an open session only when it is recent. A stale record otherwise
    # turns weeks or months while the daemon was stopped into battery time.
    for s in reversed(sessions):
        if s.get("end_time") is None:
            try:
                age_min = (datetime.now(timezone.utc) -
                           datetime.fromisoformat(s["start_time"])).total_seconds() / 60
            except Exception:
                age_min = MAX_RESUMABLE_SESSION_MINUTES + 1
            if age_min <= MAX_RESUMABLE_SESSION_MINUTES:
                current_session = s
            else:
                sessions.remove(s)
                save_data(data)
            break

    while True:
        cap, status = bat_info()
        if cap is None:
            time.sleep(POLL_INTERVAL)
            continue

        ts  = now_ts()
        date = now_date()
        stype = status_to_type(status)

        if current_session is None:
            current_session = new_session(stype, ts, cap, date)
            sessions.append(current_session)
        else:
            # Always append snapshot first
            current_session["snapshots"].append({"time": ts, "cap": cap})

            status_changed = (prev_status is not None and status != prev_status)
            if status_changed:
                # Close with the PREVIOUS cap (last known value before plug/unplug)
                close_session(current_session, prev_cap if prev_cap is not None else cap, ts)

                # Update daily totals for the closed session
                daily = data.setdefault("daily", {})
                s_date = current_session.get("date", date)
                today = daily.setdefault(s_date, {
                    "discharge_min": 0, "charge_min": 0,
                    "min_cap": 100, "max_cap": 0,
                })
                dur = current_session.get("duration_min") or 0
                if current_session["type"] == "discharging":
                    today["discharge_min"] = round(today["discharge_min"] + dur, 1)
                else:
                    today["charge_min"] = round(today["charge_min"] + dur, 1)

                # Start fresh session
                current_session = new_session(stype, ts, cap, date)
                sessions.append(current_session)

        # Track daily min/max cap
        daily = data.setdefault("daily", {})
        today = daily.setdefault(date, {
            "discharge_min": 0, "charge_min": 0,
            "min_cap": cap, "max_cap": cap,
        })
        today["min_cap"] = min(today.get("min_cap", cap), cap)
        today["max_cap"] = max(today.get("max_cap", cap), cap)

        # Trim old data
        if len(sessions) > 2000:
            data["sessions"] = sessions[-2000:]
            sessions = data["sessions"]
        old_dates = sorted(daily.keys())[:-90]
        for d in old_dates:
            del daily[d]

        save_data(data)

        prev_cap   = cap
        prev_status = status
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
