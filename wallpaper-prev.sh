#!/bin/bash
# Switch to previous wallpaper

# Wallpaper-Bank (optional, ~1 GB) plus the three wallpapers bundled with the repo.
WALLPAPER_DIRS=()
for _d in "$HOME/Wallpaper-Bank/wallpapers" "$HOME/.local/share/i3-wallpapers"; do
    [ -d "$_d" ] && WALLPAPER_DIRS+=("$_d")
done
[ ${#WALLPAPER_DIRS[@]} -eq 0 ] && exit 1
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"

mapfile -t ALL_WALLS < <(find "${WALLPAPER_DIRS[@]}" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.bmp" \) | sort)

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
"$HOME/.config/i3/live-wallpaper.py" static   # show the picture, not the moving one
