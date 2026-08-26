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
POWER_SUPPLY_PATH = "/sys/class/power_supply"
POLL_INTERVAL = 60  # seconds
# Do not count suspended/offline time as battery usage after a daemon restart.
MAX_RESUME_GAP_MINUTES = 10


def bat_info():
    try:
        battery = next(name for name in os.listdir(POWER_SUPPLY_PATH)
                       if name.startswith("BAT"))
    except (FileNotFoundError, StopIteration):
        return None, None
    battery_path = os.path.join(POWER_SUPPLY_PATH, battery)

    def read(f):
        try:
            with open(os.path.join(battery_path, f)) as fh:
                return fh.read().strip()
        except Exception:
            return None

    cap = read("capacity")
    status = read("status")
    if cap is None or status is None:
        return None, None
    try:
        return int(cap), status  # Charging / Discharging / Full / Not charging
    except ValueError:
        return None, None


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
    tmp_file = f"{DATA_FILE}.tmp"
    with open(tmp_file, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_file, DATA_FILE)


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
    if status == "Discharging":
        return "discharging"
    if status == "Charging":
        return "charging"
    return None


def session_last_seen(session):
    """Latest trustworthy timestamp in a saved session."""
    snapshots = session.get("snapshots") or []
    stamp = snapshots[-1].get("time") if snapshots else session.get("start_time")
    try:
        return datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None


def update_daily_total(data, session, fallback_date):
    """Record a completed, valid session once."""
    duration = session.get("duration_min") or 0
    if duration <= 0:
        return
    daily = data.setdefault("daily", {})
    date = session.get("date", fallback_date)
    today = daily.setdefault(date, {
        "discharge_min": 0, "charge_min": 0, "min_cap": 100, "max_cap": 0,
    })
    key = "discharge_min" if session["type"] == "discharging" else "charge_min"
    today[key] = round(today[key] + duration, 1)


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
    initial_type = status_to_type(prev_status)

    # Resume only an uninterrupted recent session with the same power state.
    for s in reversed(sessions):
        if s.get("end_time") is None:
            seen = session_last_seen(s)
            age_min = ((datetime.now(timezone.utc) - seen).total_seconds() / 60
                       if seen and seen.tzinfo else MAX_RESUME_GAP_MINUTES + 1)
            if age_min <= MAX_RESUME_GAP_MINUTES and s.get("type") == initial_type:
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

        # Full/Not charging do not represent a charging session. Finish any
        # current session instead of creating a fake charging record.
        if stype is None:
            if current_session is not None:
                close_session(current_session, prev_cap if prev_cap is not None else cap, ts)
                update_daily_total(data, current_session, date)
                current_session = None
                save_data(data)
            prev_cap, prev_status = cap, status
            time.sleep(POLL_INTERVAL)
            continue

        if current_session is None:
            current_session = new_session(stype, ts, cap, date)
            sessions.append(current_session)
        elif current_session["type"] != stype:
            # Close with the last state observed before plug/unplug, then
            # begin a clean session. Do not add a charging sample to the old
            # discharge session (or the reverse).
            close_session(current_session, prev_cap if prev_cap is not None else cap, ts)
            update_daily_total(data, current_session, date)
            current_session = new_session(stype, ts, cap, date)
            sessions.append(current_session)
        else:
            current_session["snapshots"].append({"time": ts, "cap": cap})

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
