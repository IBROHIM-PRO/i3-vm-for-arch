#!/usr/bin/env bash
# In-place translation for any text field (Telegram, Chrome, …).
#
#   translate.sh field       Translate everything typed in the focused field
#                            into the target language and put it back in place
#                            (Ctrl+A, Ctrl+C, translate, Ctrl+V). Pressing it
#                            again on that translation restores the original.
#   translate.sh selection   Same, but only the currently selected text.
#   translate.sh pick        Choose the target language (remembered; default
#                            English). The status bar shows the current one.
#   translate.sh status      Print the status-bar label (used by i3blocks).
#   translate.sh text TEXT   Print TEXT translated (used by the bash binding
#                            in translate-readline.bash for terminals).
#
# The user's clipboard is restored afterwards.
set -u

STATE="$HOME/.config/i3/translate-lang"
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

notify() { notify-send -a Translate -i "$ICON" -t "${3:-5000}" "$1" "$2"; }
target() { local l; l=$(cat "$STATE" 2>/dev/null); echo "${l:-en}"; }
refresh_bar() { pkill -RTMIN+11 i3blocks 2>/dev/null || true; }

translate() {  # translate LANG TEXT → stdout
    local result
    result=$(timeout 15 trans -b -no-ansi -t "$1" -- "$2" 2>/dev/null)
    # One retry: the online translator occasionally returns nothing.
    [ -z "$result" ] && { sleep 1; result=$(timeout 15 trans -b -no-ansi -t "$1" -- "$2" 2>/dev/null); }
    printf '%s' "$result"
}

# Toggle: the last original and its translation are kept, so pressing the key
# again on the translated text puts the original text back.
LAST="${XDG_RUNTIME_DIR:-/tmp}/translate-last-$(id -u)"
trim() { local t=$1; t="${t#"${t%%[![:space:]]*}"}"; printf '%s' "${t%"${t##*[![:space:]]}"}"; }

translate_or_restore() {  # translate_or_restore TEXT → stdout
    local text=$1 result
    if [ -f "$LAST.result" ] && [ "$(trim "$text")" = "$(trim "$(cat "$LAST.result")")" ]; then
        cat "$LAST.orig"
        rm -f "$LAST.orig" "$LAST.result"   # the next press translates again
        return 0
    fi
    result=$(translate "$(target)" "$text")
    [ -n "$result" ] || return 1
    ( umask 077; printf '%s' "$text" > "$LAST.orig"; printf '%s' "$result" > "$LAST.result" )
    printf '%s' "$result"
}

clip_get() { xclip -o -selection clipboard 2>/dev/null; }
clip_set() { printf '%s' "$1" | xclip -selection clipboard; }

# Save and restore the whole clipboard, images included: reading it as text
# alone used to turn a copied picture into an empty clipboard.
CLIP_SAVE="${XDG_RUNTIME_DIR:-/tmp}/translate-clip-$(id -u)"
CLIP_TYPE=""
clip_save() {
    local targets type
    targets=$(timeout 2 xclip -o -selection clipboard -t TARGETS 2>/dev/null)
    CLIP_TYPE=""
    for type in image/png image/jpeg image/bmp UTF8_STRING text/plain STRING; do
        if grep -qxF "$type" <<<"$targets"; then CLIP_TYPE=$type; break; fi
    done
    [ -n "$CLIP_TYPE" ] || return 0
    ( umask 077; timeout 2 xclip -o -selection clipboard -t "$CLIP_TYPE" > "$CLIP_SAVE" 2>/dev/null ) ||
        CLIP_TYPE=""
}
clip_restore() {
    [ -n "$CLIP_TYPE" ] && [ -f "$CLIP_SAVE" ] &&
        xclip -selection clipboard -t "$CLIP_TYPE" -i "$CLIP_SAVE"
    rm -f "$CLIP_SAVE"
}

# Keys are sent only after the user lets go of Super/Shift/Ctrl/Alt (checked
# with XQueryKeymap). xdotool --clearmodifiers used to release them and then
# press them again on its virtual keyboard, where nothing released them: Super
# and Shift stayed stuck and Alt+Tab etc. stopped working until re-pressed.
MOD_KEYS="Super_L Super_R Shift_L Shift_R Control_L Control_R Alt_L Alt_R"
wait_mods_released() {  # up to ~1.5 s
    python3 - <<'PY' 2>/dev/null
import ctypes, time
x = ctypes.cdll.LoadLibrary("libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
d = ctypes.c_void_p(x.XOpenDisplay(None))
codes = {x.XKeysymToKeycode(d, x.XStringToKeysym(n.encode())) for n in
         "Super_L Super_R Shift_L Shift_R Control_L Control_R Alt_L Alt_R".split()}
km = (ctypes.c_char * 32)()
for _ in range(30):
    x.XQueryKeymap(d, km)
    if not any(km[c // 8][0] >> (c % 8) & 1 for c in codes if c):
        break
    time.sleep(0.05)
PY
}
release_mods() { xdotool keyup $MOD_KEYS 2>/dev/null; }
send_keys() { release_mods; xdotool key "$@"; }

in_place() {  # in_place select_all(yes|no)
    local text result class i
    command -v trans >/dev/null || { notify "Тарҷума" "translate-shell насб нест: sudo pacman -S translate-shell"; exit 1; }

    # Terminals: Ctrl+A/Ctrl+C would move the cursor and cancel the line, so
    # send Ctrl+x t instead; bash (translate-readline.bash) translates the line.
    trap release_mods EXIT
    wait_mods_released
    class=$(xdotool getactivewindow getwindowclassname 2>/dev/null)
    case "$class" in
        Alacritty|kitty|XTerm|URxvt|foot|st-256color)
            send_keys ctrl+x t
            exit 0
            ;;
    esac

    clip_save
    clip_set ""                                   # so we can tell when the copy arrived
    [ "$1" = yes ] && send_keys ctrl+a
    send_keys ctrl+c
    text=""
    for i in 1 2 3 4 5 6 7 8 9 10; do
        sleep 0.05
        text=$(clip_get)
        [ -n "$text" ] && break
    done
    if [ -z "$text" ]; then
        clip_restore
        notify "Тарҷума" "Матн ёфт нашуд. Аввал дар майдон чизе нависед."
        exit 0
    fi

    result=$(translate_or_restore "$text")
    if [ -z "$result" ]; then
        clip_restore
        notify "Тарҷума нашуд" "Интернетро санҷед ва дубора кӯшиш кунед."
        exit 1
    fi

    # The text is still selected, so pasting replaces it with the translation.
    clip_set "$result"
    sleep 0.05
    send_keys ctrl+v
    sleep 0.3
    clip_restore
}

case "${1:-field}" in
    field)     in_place yes ;;
    selection) in_place no ;;
    pick)
        choice=$(printf '%s\n' "$LANGS" | rofi -dmenu -i -no-custom -normal-window \
            -p "󰗊  Тарҷума ба" -mesg "Ҳозира: $(target)   ·   баъд Super+Shift+T" \
            -theme-str 'window { width: 380px; } listview { lines: 9; }')
        [ -z "$choice" ] && exit 0
        mkdir -p "$(dirname "$STATE")"
        echo "${choice%% *}" > "$STATE"
        refresh_bar
        notify "Тарҷума → ${choice#* }" "Акнун Super+Shift+T ба ${choice#* } тарҷума мекунад."
        ;;
    text)
        shift
        [ -n "${1:-}" ] || exit 0
        result=$(translate_or_restore "$1")
        [ -n "$result" ] || { notify "Тарҷума нашуд" "Интернетро санҷед ва дубора кӯшиш кунед."; exit 1; }
        printf '%s' "$result"
        ;;
    status)
        [ "${BLOCK_BUTTON:-}" = 1 ] && setsid -f "$0" pick >/dev/null 2>&1
        echo " <span color='#8ec07c'>󰗊</span> $(target | tr '[:lower:]' '[:upper:]') "
        ;;
    *)
        sed -n '2,16p' "$0" >&2
        exit 2
        ;;
esac
