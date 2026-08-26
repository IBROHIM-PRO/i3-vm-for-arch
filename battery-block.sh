#!/usr/bin/env bash

# Left-clicking the battery value opens the detailed battery modal.
if [ "${BLOCK_BUTTON:-}" = "1" ]; then
    if ! pgrep -f '[b]attery-rofi.py' >/dev/null; then
        nohup python3 "$HOME/.config/i3/battery-rofi.py" >/dev/null 2>&1 &
    fi
fi

BAT=$(find /sys/class/power_supply -maxdepth 1 -type d -name 'BAT*' -printf '%f\n' | head -n 1)
[ -z "$BAT" ] && exit 0

CAP=$(cat "/sys/class/power_supply/$BAT/capacity" 2>/dev/null || echo 0)
STA=$(cat "/sys/class/power_supply/$BAT/status" 2>/dev/null || echo Unknown)

if [ "$STA" = "Charging" ]; then
    CLR='#b8bb26'; ICON='󱐋󰁹'
elif [ "$CAP" -le 20 ]; then
    CLR='#fb4934'; ICON='󰂃'
else
    CLR='#fabd2f'; ICON='󰁹'
fi

printf "<span color='%s'>%s %s%%</span>" "$CLR" "$ICON" "$CAP"
