#!/bin/bash
# Lock with the US layout so the password is always typed predictably, then
# restore the normal US/RU/TJ layouts after unlocking.
# -n keeps i3lock in the foreground: xss-lock needs that to delay suspend until
# the screen is locked, and the layout must not be restored while still locked.

restore_layout() {
    setxkbmap -layout us,ru,tj -option '' -option grp:alt_shift_toggle
}
trap restore_layout EXIT

# Already locked (e.g. Super+l followed by a suspend): do not stack lockers.
pgrep -x i3lock >/dev/null && exit 0

setxkbmap -layout us

# Only the current wallpaper (lock-image.py), no text. i3lock still draws its
# round indicator (green while typing, red on a wrong password).
# Plain colour as a fallback.
IMAGE="${XDG_RUNTIME_DIR:-/tmp}/i3lock-$(id -u).png"
if timeout 3 python3 "$HOME/.config/i3/lock-image.py" "$IMAGE" 2>/dev/null; then
    i3lock -n --color 1d2021 --image "$IMAGE"
else
    i3lock -n --color 1d2021
fi
rm -f "$IMAGE"
