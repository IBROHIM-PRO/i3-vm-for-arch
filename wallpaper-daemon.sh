#!/bin/bash
# Wallpaper Auto-Rotate Daemon
# Cycles through all wallpapers at a set interval

WALLPAPER_DIR="$HOME/Wallpaper-Bank/wallpapers"
STATE_FILE="$HOME/.config/i3/wallpaper-state"
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"
DAEMON_PID_FILE="$HOME/.config/i3/wallpaper-daemon.pid"
INTERVAL=60  # seconds between wallpaper changes

# Save our PID
echo $$ > "$DAEMON_PID_FILE"

# Collect all wallpapers
mapfile -t ALL_WALLS < <(find "$WALLPAPER_DIR" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.bmp" \) | sort)

TOTAL=${#ALL_WALLS[@]}
[ "$TOTAL" -eq 0 ] && exit 1

# Find current index
IDX=0
CURRENT=$(cat "$CURRENT_FILE" 2>/dev/null)
for i in "${!ALL_WALLS[@]}"; do
    [ "${ALL_WALLS[$i]}" = "$CURRENT" ] && IDX=$i && break
done

set_wallpaper() {
    feh --bg-scale --no-fehbg "$1"
    echo "$1" > "$CURRENT_FILE"
}

while true; do
    sleep "$INTERVAL"

    # Check if we should still be running
    STATE=$(cat "$STATE_FILE" 2>/dev/null)
    [ "$STATE" != "on" ] && rm -f "$DAEMON_PID_FILE" && exit 0

    IDX=$(( (IDX + 1) % TOTAL ))
    set_wallpaper "${ALL_WALLS[$IDX]}"
done
