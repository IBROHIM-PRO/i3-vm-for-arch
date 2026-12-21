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
i3lock -n --color 1d2021
