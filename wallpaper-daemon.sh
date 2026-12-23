#!/bin/bash
# Wallpaper Auto-Rotate Daemon
# Cycles through all wallpapers at a set interval

# Wallpaper-Bank (optional, ~1 GB) plus the three wallpapers bundled with the repo.
WALLPAPER_DIRS=()
for _d in "$HOME/Wallpaper-Bank/wallpapers" "$HOME/.local/share/i3-wallpapers"; do
    [ -d "$_d" ] && WALLPAPER_DIRS+=("$_d")
done
[ ${#WALLPAPER_DIRS[@]} -eq 0 ] && exit 1
STATE_FILE="$HOME/.config/i3/wallpaper-state"
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"
DAEMON_PID_FILE="$HOME/.config/i3/wallpaper-daemon.pid"
INTERVAL=60  # seconds between wallpaper changes

# Run only one rotation daemon at a time.
if [ -f "$DAEMON_PID_FILE" ]; then
    OLD_PID=$(cat "$DAEMON_PID_FILE" 2>/dev/null)
    if [ -n "$OLD_PID" ] && [ "$OLD_PID" != "$$" ] &&
        grep -qa wallpaper-daemon "/proc/$OLD_PID/cmdline" 2>/dev/null; then   # not a reused PID
        exit 0
    fi
fi

# Save our PID and remove it however we exit.
echo $$ > "$DAEMON_PID_FILE"
trap '[ "$(cat "$DAEMON_PID_FILE" 2>/dev/null)" = "$$" ] && rm -f "$DAEMON_PID_FILE"' EXIT

# Collect all wallpapers
mapfile -t ALL_WALLS < <(find "${WALLPAPER_DIRS[@]}" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.bmp" \) | sort)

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
    "$HOME/.config/i3/live-wallpaper.py" static
}

while true; do
    sleep "$INTERVAL"

    # Check if we should still be running
    STATE=$(cat "$STATE_FILE" 2>/dev/null)
    [ "$STATE" != "on" ] && exit 0

    IDX=$(( (IDX + 1) % TOTAL ))
    set_wallpaper "${ALL_WALLS[$IDX]}"
done
