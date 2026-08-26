#!/usr/bin/env bash
# Dunst script_action hook — called by dunst for every notification.
# Appends notification to our notification center history.
# dunst passes these env vars: DUNST_APP_NAME, DUNST_SUMMARY, DUNST_BODY,
# DUNST_ID, DUNST_URGENCY, DUNST_ICON_PATH, DUNST_TIMESTAMP

DATA_DIR="$HOME/.local/share/notif-center"
DATA_FILE="$DATA_DIR/history.json"
MUTE_FILE="$DATA_DIR/muted_apps.json"
MAX_STORE=200

mkdir -p "$DATA_DIR"

APP="${DUNST_APP_NAME:-Unknown}"
SUMMARY="${DUNST_SUMMARY:-}"
BODY="${DUNST_BODY:-}"
ID="${DUNST_ID:-}"
URGENCY="${DUNST_URGENCY:-}"
ICON="${DUNST_ICON_PATH:-}"
TS="$(date -u +%Y-%m-%dT%H:%M:%S+00:00)"

# Check if this app is muted — suppress sound via pactl
if [ -f "$MUTE_FILE" ]; then
    APP_LOWER=$(echo "$APP" | tr '[:upper:]' '[:lower:]')
    IS_MUTED=$(python3 -c "
import json, sys
try:
    m = json.load(open('$MUTE_FILE'))
    print('yes' if '$APP_LOWER' in [k.lower() for k in m.keys()] else 'no')
except:
    print('no')
" 2>/dev/null)
    if [ "$IS_MUTED" = "yes" ]; then
        # Mute all pactl sink inputs from this app (best effort)
        pactl list sink-inputs short 2>/dev/null | while read -r idx rest; do
            pactl set-sink-input-mute "$idx" 1 2>/dev/null
        done
    fi
fi

# Append to JSON history using python3
python3 - <<PYEOF
import json, os

data_file = "$DATA_FILE"
max_store = $MAX_STORE

entry = {
    "id": "$ID",
    "app": "$APP",
    "summary": """$SUMMARY""",
    "body": """$BODY""",
    "urgency": "$URGENCY",
    "icon": "$ICON",
    "received_at": "$TS",
    "source": "dunst_hook",
}

try:
    with open(data_file) as f:
        history = json.load(f)
except Exception:
    history = []

# Deduplicate by id+app
existing = {(n.get("id"), n.get("app")) for n in history}
key = (entry["id"], entry["app"])
if key not in existing:
    history.insert(0, entry)

history = history[:max_store]

with open(data_file, "w") as f:
    json.dump(history, f, indent=2)
PYEOF
