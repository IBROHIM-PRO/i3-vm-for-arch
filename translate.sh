#!/usr/bin/env bash
# Translate text with translate-shell (trans). The result is copied to the
# clipboard and shown as a notification.
#
#   translate.sh input            Type text in Rofi. Enter → English,
#                                 Alt+1 → Русский, Alt+2 → Тоҷикӣ, Alt+3 → choose
#   translate.sh replace [LANG]   Translate the selected text and paste the
#                                 result over it (default: English)
#   translate.sh pick             Translate the selected text into a language
#                                 chosen from a list
set -u

ICON="$HOME/.local/share/i3-icons/64/globe.png"
[ -f "$ICON" ] || ICON=accessories-dictionary

LANGS="en English
ru Русский
tg Тоҷикӣ
uz Oʻzbekcha
tr Türkçe
fa فارسی
ar العربية
de Deutsch
fr Français
es Español
zh 中文
ko 한국어
ja 日本語"

notify() { notify-send -a Translate -i "$ICON" -t 15000 "$1" "$2"; }

translate() {  # translate LANG TEXT
    local lang=$1 text=$2 result
    if ! command -v trans >/dev/null; then
        notify "Тарҷума" "translate-shell насб нест: sudo pacman -S translate-shell"
        return 1
    fi
    # One retry: the online translator occasionally returns nothing.
    result=$(timeout 15 trans -b -no-ansi -t "$lang" -- "$text" 2>/dev/null)
    [ -z "$result" ] && { sleep 1; result=$(timeout 15 trans -b -no-ansi -t "$lang" -- "$text" 2>/dev/null); }
    if [ -z "$result" ]; then
        notify "Тарҷума нашуд" "Интернетро санҷед ва дубора кӯшиш кунед."
        return 1
    fi
    printf '%s' "$result" | xclip -selection clipboard
    notify "Тарҷума → $lang  (дар clipboard)" "$result"
    printf '%s' "$result"
}

pick_lang() {
    printf '%s\n' "$LANGS" | rofi -dmenu -i -p "󰗊  Ба кадом забон" -no-custom \
        -theme-str 'window { width: 360px; } listview { lines: 8; }' | awk '{print $1}'
}

selection() { xclip -o -selection primary 2>/dev/null; }

case "${1:-input}" in
    input)
        text=$(rofi -dmenu -p "󰗊  Тарҷума" -lines 0 \
            -mesg "Enter: English   ·   Alt+1: Русский   ·   Alt+2: Тоҷикӣ   ·   Alt+3: дигар забон" \
            -kb-custom-1 "Alt+1" -kb-custom-2 "Alt+2" -kb-custom-3 "Alt+3" \
            -theme-str 'window { width: 760px; } listview { enabled: false; }' </dev/null)
        rc=$?
        [ -z "$text" ] && exit 0
        case $rc in
            0) lang=en ;;
            10) lang=ru ;;
            11) lang=tg ;;
            12) lang=$(pick_lang); [ -z "$lang" ] && exit 0 ;;
            *) exit 0 ;;
        esac
        translate "$lang" "$text" >/dev/null
        ;;
    replace)
        text=$(selection)
        [ -z "$text" ] && { notify "Тарҷума" "Аввал матнро интихоб (select) кунед."; exit 0; }
        translate "${2:-en}" "$text" >/dev/null || exit 1
        # The selection is still active, so pasting replaces it with the result.
        sleep 0.15
        xdotool key --clearmodifiers ctrl+v
        ;;
    pick)
        text=$(selection)
        [ -z "$text" ] && { notify "Тарҷума" "Аввал матнро интихоб (select) кунед."; exit 0; }
        lang=$(pick_lang)
        [ -z "$lang" ] && exit 0
        translate "$lang" "$text" >/dev/null
        ;;
    *)
        sed -n '2,12p' "$0" >&2
        exit 2
        ;;
esac
