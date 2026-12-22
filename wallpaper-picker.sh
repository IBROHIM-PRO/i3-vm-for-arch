#!/bin/bash
# Wallpaper Picker - rofi modal with thumbnails
# Shows all wallpapers, allows selection, next/prev keys, and auto-rotate toggle

# Wallpaper-Bank (optional, ~1 GB) plus the three wallpapers bundled with the repo.
WALLPAPER_DIRS=()
for _d in "$HOME/Wallpaper-Bank/wallpapers" "$HOME/.local/share/i3-wallpapers"; do
    [ -d "$_d" ] && WALLPAPER_DIRS+=("$_d")
done
[ ${#WALLPAPER_DIRS[@]} -eq 0 ] && exit 1
STATE_FILE="$HOME/.config/i3/wallpaper-state"
CURRENT_FILE="$HOME/.config/i3/current-wallpaper"
DAEMON_PID_FILE="$HOME/.config/i3/wallpaper-daemon.pid"
THUMB_DIR="$HOME/.cache/wallpaper-thumbs"
INTERVAL=60  # seconds between auto-rotate

mkdir -p "$THUMB_DIR"

# ── Generate thumbnail for a wallpaper ─────────────────────────
generate_thumb() {
    local src="$1"
    local name
    name=$(basename "$src")
    local thumb="$THUMB_DIR/${name%.*}.png"
    if [ ! -f "$thumb" ]; then
        ffmpeg -loglevel quiet -i "$src" \
            -vf "scale=320:200:force_original_aspect_ratio=increase,crop=320:200" \
            -frames:v 1 -update 1 "$thumb" 2>/dev/null \
            || cp "$src" "$thumb" 2>/dev/null
    fi
    echo "$thumb"
}

# ── Set wallpaper on all monitors ──────────────────────────────
set_wallpaper() {
    local img="$1"
    feh --bg-scale --no-fehbg "$img"
    echo "$img" > "$CURRENT_FILE"
    "$HOME/.config/i3/live-wallpaper.py" static
}

# ── Check daemon status ────────────────────────────────────────
is_daemon_running() {
    if [ -f "$DAEMON_PID_FILE" ]; then
        local pid
        pid=$(cat "$DAEMON_PID_FILE")
        kill -0 "$pid" 2>/dev/null && return 0
    fi
    return 1
}

# ── Start auto-rotate daemon ───────────────────────────────────
start_daemon() {
    echo "on" > "$STATE_FILE"
    nohup "$HOME/.config/i3/wallpaper-daemon.sh" > /dev/null 2>&1 &
}

# ── Stop auto-rotate daemon ────────────────────────────────────
stop_daemon() {
    echo "off" > "$STATE_FILE"
    if [ -f "$DAEMON_PID_FILE" ]; then
        local pid
        pid=$(cat "$DAEMON_PID_FILE")
        kill "$pid" 2>/dev/null
        rm -f "$DAEMON_PID_FILE"
    fi
}

# ── Collect all wallpapers (flat, including subdirs) ───────────
mapfile -t ALL_WALLS < <(find "${WALLPAPER_DIRS[@]}" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" -o -iname "*.webp" -o -iname "*.bmp" \) | sort)

if [ ${#ALL_WALLS[@]} -eq 0 ]; then
    notify-send -a Wallpaper -i "$HOME/.local/share/i3-icons/64/images.png" "Wallpaper Picker" "Ягон расм дар ~/Wallpaper-Bank/wallpapers ё ~/.local/share/i3-wallpapers ёфт нашуд!"
    exit 1
fi

# ── Generate missing thumbnails in parallel (first run only) ────
JOBS=$(nproc 2>/dev/null || echo 4)
for img in "${ALL_WALLS[@]}"; do
    name=$(basename "$img")
    [ -f "$THUMB_DIR/${name%.*}.png" ] && continue
    generate_thumb "$img" >/dev/null &
    while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do wait -n; done
done
wait

# ── Build rofi input: "name\0icon\x1fthumbnail_path" ───────────
ROFI_INPUT=""
for img in "${ALL_WALLS[@]}"; do
    thumb=$(generate_thumb "$img")
    name=$(basename "$img")
    ROFI_INPUT+="${name}\0icon\x1f${thumb}\n"
done

# ── Auto-rotate toggle label ───────────────────────────────────
if is_daemon_running; then
    TOGGLE_LABEL="⏹ Хомуш кун авторотатсия"
else
    TOGGLE_LABEL="▶ Фаъол кун авторотатсия"
fi

TOGGLE_ICON="$HOME/.local/share/i3-icons/svg/shuffle.svg"
[ -f "$TOGGLE_ICON" ] || TOGGLE_ICON=/usr/share/icons/hicolor/48x48/apps/system-file-manager.png
ROFI_INPUT="$TOGGLE_LABEL\0icon\x1f$TOGGLE_ICON\n$ROFI_INPUT"

# ── Launch rofi picker ─────────────────────────────────────────
CHOSEN=$(printf "%b" "$ROFI_INPUT" | rofi -normal-window \
    -dmenu \
    -i \
    -p "🖼 Девор расм" \
    -show-icons \
    -icon-size 100 \
    -theme-str '
        window { width: 960px; border-color: #d3869b; }
        listview { columns: 4; lines: 3; spacing: 10px; fixed-height: true; }
        element { orientation: vertical; padding: 10px; spacing: 6px; border-radius: 12px; children: [ element-icon, element-text ]; }
        element-icon { size: 150px; border-radius: 8px; }
        element-text { horizontal-align: 0.5; text-color: #a89984; }
        element selected.normal { border: 2px; border-color: #d3869b; background-color: #3c3836; }
    ' \
    -kb-move-word-forward "" \
    -kb-move-word-back "" \
    -kb-custom-1 "ctrl+Right" \
    -kb-custom-2 "ctrl+Left" \
    -format "i:s" \
    2>/dev/null)

EXIT_CODE=$?

# ── Handle custom keybindings (Ctrl+Right / Ctrl+Left) ─────────
if [ $EXIT_CODE -eq 10 ]; then
    # Ctrl+Right → next wallpaper
    CURRENT=$(cat "$CURRENT_FILE" 2>/dev/null)
    IDX=0
    for i in "${!ALL_WALLS[@]}"; do
        [ "${ALL_WALLS[$i]}" = "$CURRENT" ] && IDX=$i && break
    done
    NEXT=$(( (IDX + 1) % ${#ALL_WALLS[@]} ))
    set_wallpaper "${ALL_WALLS[$NEXT]}"
    exit 0
fi

if [ $EXIT_CODE -eq 11 ]; then
    # Ctrl+Left → previous wallpaper
    CURRENT=$(cat "$CURRENT_FILE" 2>/dev/null)
    IDX=0
    for i in "${!ALL_WALLS[@]}"; do
        [ "${ALL_WALLS[$i]}" = "$CURRENT" ] && IDX=$i && break
    done
    PREV=$(( (IDX - 1 + ${#ALL_WALLS[@]}) % ${#ALL_WALLS[@]} ))
    set_wallpaper "${ALL_WALLS[$PREV]}"
    exit 0
fi

[ -z "$CHOSEN" ] && exit 0

# ── Parse chosen item ──────────────────────────────────────────
ROW_INDEX=$(echo "$CHOSEN" | cut -d':' -f1)
CHOSEN_NAME=$(echo "$CHOSEN" | cut -d':' -f2-)

# ── Toggle button ──────────────────────────────────────────────
if [ "$ROW_INDEX" = "0" ]; then
    if is_daemon_running; then
        stop_daemon
        notify-send -a Wallpaper -i "$HOME/.local/share/i3-icons/64/images.png" "Wallpaper" "Авторотатсия хомуш карда шуд"
    else
        start_daemon
        notify-send -a Wallpaper -i "$HOME/.local/share/i3-icons/64/images.png" "Wallpaper" "Авторотатсия фаъол карда шуд (ҳар ${INTERVAL}с)"
    fi
    exit 0
fi

# ── Find and apply chosen wallpaper ───────────────────────────
for img in "${ALL_WALLS[@]}"; do
    if [ "$(basename "$img")" = "$CHOSEN_NAME" ]; then
        set_wallpaper "$img"
        notify-send -a Wallpaper -i "$HOME/.local/share/i3-icons/64/images.png" "Wallpaper" "$(basename "$img")"
        exit 0
    fi
done
