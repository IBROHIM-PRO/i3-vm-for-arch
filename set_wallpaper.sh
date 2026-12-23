#!/bin/bash
# Танзими обои мизи корӣ: барқарор кардани охирин ё интихоби аввалин

# Wallpaper-Bank (optional, ~1 GB) plus the three wallpapers bundled with the repo.
WALLPAPER_DIRS=()
for _d in "$HOME/Wallpaper-Bank/wallpapers" "$HOME/.local/share/i3-wallpapers"; do
    [ -d "$_d" ] && WALLPAPER_DIRS+=("$_d")
done
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"
LIVE="$HOME/.config/i3/live-wallpaper.py"   # заминаи ҳаракаткунанда, болои расм
FEHBG_FILE="$HOME/.fehbg"

# Ивази худкор, агар фаъол буда бошад, баъд аз хомӯшу равшан идома меёбад.
resume_rotation() {
    [ "$(cat "$HOME/.config/i3/wallpaper-state" 2>/dev/null)" = on ] || return 0
    setsid "$HOME/.config/i3/wallpaper-daemon.sh" >/dev/null 2>&1 &
}

# 1. Санҷиши мавҷудияти папкаи обоиҳо
if [ ${#WALLPAPER_DIRS[@]} -eq 0 ]; then
    echo "Хато: папкаи wallpaper ёфт нашуд."
    exit 1
fi

# 2. Барқарор кардани обои охирин
if [ -f "$CURRENT_FILE" ]; then
    WP=$(cat "$CURRENT_FILE")
    if [ -f "$WP" ]; then
        # Set wallpaper and create .fehbg file
        feh --bg-scale "$WP"
        [ -x "$LIVE" ] && "$LIVE" restore
        resume_rotation
        exit 0
    fi
fi

# 3. Агар обои охирин ёфт нашавад, аввалин файлро аз папка мегирем
# Истифодаи -print -quit барои тезтар ёфтан ва дуруст хондани номҳои бо фосила
WP=$(find "${WALLPAPER_DIRS[@]}" -type f \( \
    -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" \
    -o -iname "*.webp" -o -iname "*.bmp" \
    \) | sort | head -n 1)

# 4. Танзими обои ёфтшуда
if [ -n "$WP" ]; then
    # Set wallpaper and create .fehbg file
    feh --bg-scale "$WP"
    echo "$WP" > "$CURRENT_FILE"
    if [ -x "$LIVE" ]; then "$LIVE" restore; fi
else
    echo "Дар папка ягон файл ёфт нашуд."
    exit 1
fi