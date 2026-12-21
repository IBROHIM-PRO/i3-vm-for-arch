#!/bin/bash
# Танзими обои мизи корӣ: барқарор кардани охирин ё интихоби аввалин

WALLPAPER_DIR="$HOME/Wallpaper-Bank/wallpapers"
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"
FEHBG_FILE="$HOME/.fehbg"

# 1. Санҷиши мавҷудияти папкаи обоиҳо
if [ ! -d "$WALLPAPER_DIR" ]; then
    echo "Хато: Папкаи $WALLPAPER_DIR ёфт нашуд."
    exit 1
fi

# 2. Барқарор кардани обои охирин
if [ -f "$CURRENT_FILE" ]; then
    WP=$(cat "$CURRENT_FILE")
    if [ -f "$WP" ]; then
        # Set wallpaper and create .fehbg file
        feh --bg-scale "$WP"
        exit 0
    fi
fi

# 3. Агар обои охирин ёфт нашавад, аввалин файлро аз папка мегирем
# Истифодаи -print -quit барои тезтар ёфтан ва дуруст хондани номҳои бо фосила
WP=$(find "$WALLPAPER_DIR" -type f \( \
    -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" \
    -o -iname "*.webp" -o -iname "*.bmp" \
    \) | sort | head -n 1)

# 4. Танзими обои ёфтшуда
if [ -n "$WP" ]; then
    # Set wallpaper and create .fehbg file
    feh --bg-scale "$WP"
    echo "$WP" > "$CURRENT_FILE"
else
    echo "Дар папка ягон файл ёфт нашуд."
    exit 1
fi