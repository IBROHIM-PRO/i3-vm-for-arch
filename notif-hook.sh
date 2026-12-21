#!/usr/bin/env bash
# Dunst script hook — called by dunst for every notification.
# Appends the notification to the notification-center history and, if the app
# is muted in the panel/center, mutes that app's own audio streams.
#
# dunst passes DUNST_APP_NAME, DUNST_SUMMARY, DUNST_BODY, DUNST_ID,
# DUNST_URGENCY, DUNST_ICON_PATH, ... as environment variables. They are read
# by Python from the environment and never pasted into code: notification text
# comes from arbitrary programs and websites.

export NOTIF_TS
NOTIF_TS="$(date -u +%Y-%m-%dT%H:%M:%S+00:00)"

exec python3 - <<'PYEOF'
import fcntl
import json
import os
import subprocess
from pathlib import Path

DATA_DIR = Path.home() / ".local/share/notif-center"
DATA_FILE = DATA_DIR / "history.json"
MUTE_FILE = DATA_DIR / "muted_apps.json"
LOCK_FILE = DATA_DIR / ".lock"
MAX_STORE = 200

env = os.environ.get
app = env("DUNST_APP_NAME") or "Unknown"
entry = {
    "id": env("DUNST_ID", ""),
    "app": app,
    "summary": env("DUNST_SUMMARY", ""),
    "body": env("DUNST_BODY", ""),
    "urgency": env("DUNST_URGENCY", ""),
    "icon": env("DUNST_ICON_PATH", ""),
    "received_at": env("NOTIF_TS", ""),
    "source": "dunst_hook",
}

DATA_DIR.mkdir(parents=True, exist_ok=True)


def mute_app_streams(name):
    """Mute only the audio streams that belong to `name`."""
    needle = name.lower()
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
                            str(stream.get("index")), "1"],
                           capture_output=True, timeout=3)


try:
    muted = {k.lower() for k in json.loads(MUTE_FILE.read_text())}
except Exception:
    muted = set()
if app.lower() in muted:
    mute_app_streams(app)

with open(LOCK_FILE, "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        history = json.loads(DATA_FILE.read_text())
        if not isinstance(history, list):
            history = []
    except Exception:
        history = []

    # dunst recycles ids after a restart, so compare the content too.
    def key(n):
        return (n.get("id"), n.get("app"), n.get("summary"), n.get("body"))

    if key(entry) not in {key(n) for n in history}:
        history.insert(0, entry)

    tmp = DATA_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(history[:MAX_STORE], indent=2))
    os.replace(tmp, DATA_FILE)
PYEOF
