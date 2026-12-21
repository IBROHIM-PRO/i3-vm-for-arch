#!/usr/bin/env bash
# Touchpad settings for libinput on X11 (needs xorg-xinput).
#
#   touchpad.sh setup    Apply the settings below (run by i3 on start/reload)
#   touchpad.sh toggle   Turn the touchpad off / on (Fn touchpad key, Super+F9)
set -u

ICON="$HOME/.local/share/i3-icons/64/cursor.png"
[ -f "$ICON" ] || ICON=input-touchpad

touchpads() { xinput list --name-only 2>/dev/null | grep -i 'touchpad'; }

prop() {  # prop DEVICE "libinput Property" VALUES… (skipped if unsupported)
    local dev=$1 name=$2; shift 2
    xinput list-props "$dev" 2>/dev/null | grep -qF "$name (" &&
        xinput set-prop "$dev" "$name" "$@" 2>/dev/null
}

if ! command -v xinput >/dev/null; then
    [ "${1:-}" = toggle ] && notify-send -i "$ICON" "Touchpad" "xinput насб нест: sudo pacman -S xorg-xinput"
    exit 0
fi

case "${1:-setup}" in
    setup)
        touchpads | while IFS= read -r dev; do
            prop "$dev" "libinput Tapping Enabled" 1                 # tap = click
            prop "$dev" "libinput Tapping Button Mapping Enabled" 1 0 # 2 fingers = right, 3 = middle
            prop "$dev" "libinput Tapping Drag Enabled" 1             # tap and drag
            prop "$dev" "libinput Tapping Drag Lock Enabled" 0
            prop "$dev" "libinput Natural Scrolling Enabled" 1        # content follows fingers
            prop "$dev" "libinput Scroll Method Enabled" 1 0 0        # two-finger scrolling
            prop "$dev" "libinput Horizontal Scroll Enabled" 1
            prop "$dev" "libinput Click Method Enabled" 1 0           # press bottom-right = right click (2-finger tap too)
            prop "$dev" "libinput Disable While Typing Enabled" 1     # no stray taps while typing
            prop "$dev" "libinput Middle Emulation Enabled" 0
            prop "$dev" "libinput Accel Profile Enabled" 1 0 0        # adaptive
            prop "$dev" "libinput Accel Speed" 0.3
        done
        ;;
    toggle)
        dev=$(touchpads | head -1)
        [ -n "$dev" ] || { notify-send -i "$ICON" "Touchpad" "Touchpad ёфт нашуд."; exit 1; }
        if xinput list-props "$dev" | grep -q "Device Enabled ([0-9]*):[[:space:]]*1"; then
            xinput disable "$dev" && notify-send -i "$ICON" -h string:x-dunst-stack-tag:touchpad "Touchpad хомӯш" "Барои фаъол кардан: Super+F9"
        else
            xinput enable "$dev" && "$0" setup && notify-send -i "$ICON" -h string:x-dunst-stack-tag:touchpad "Touchpad фаъол" "Super+F9 — хомӯш кардан"
        fi
        ;;
    *)
        sed -n '2,6p' "$0" >&2
        exit 2
        ;;
esac
