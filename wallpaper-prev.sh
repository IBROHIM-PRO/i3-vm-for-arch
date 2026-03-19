#!/bin/bash
# Switch to previous wallpaper

WALLPAPER_DIR="$HOME/Wallpaper-Bank/wallpapers"
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"

mapfile -t ALL_WALLS < <(find "$WALLPAPER_DIR" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.bmp" \) | sort)

TOTAL=${#ALL_WALLS[@]}
[ "$TOTAL" -eq 0 ] && exit 1

CURRENT=$(cat "$CURRENT_FILE" 2>/dev/null)
IDX=0
for i in "${!ALL_WALLS[@]}"; do
    [ "${ALL_WALLS[$i]}" = "$CURRENT" ] && IDX=$i && break
done

PREV=$(( (IDX - 1 + TOTAL) % TOTAL ))
feh --bg-scale --no-fehbg "${ALL_WALLS[$PREV]}"
echo "${ALL_WALLS[$PREV]}" > "$CURRENT_FILE"
