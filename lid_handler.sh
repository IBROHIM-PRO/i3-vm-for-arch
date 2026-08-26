#!/bin/bash
# Lid close handler: polls lid state every 2 seconds
# If lid closed + HDMI connected → use only HDMI
# If lid opened → restore dual monitor setup

HDMI="HDMI-1"
LAPTOP="eDP-1"
LID_FILE=$(ls /proc/acpi/button/lid/*/state 2>/dev/null | head -1)
PREV_STATE=""

while true; do
    if [ -f "$LID_FILE" ]; then
        LID_STATE=$(awk '{print $2}' "$LID_FILE")
    else
        LID_STATE="open"
    fi

    HDMI_CONNECTED=$(xrandr 2>/dev/null | grep "^${HDMI} connected")

    if [ "$LID_STATE" != "$PREV_STATE" ]; then
        PREV_STATE="$LID_STATE"
        if [ "$LID_STATE" = "closed" ] && [ -n "$HDMI_CONNECTED" ]; then
            xrandr --output "$HDMI" --mode 2560x1440 --rate 120.00 --primary --pos 0x0 \
                   --output "$LAPTOP" --off
            sleep 1
            ~/.config/i3/set_wallpaper.sh
        elif [ "$LID_STATE" = "open" ]; then
            ~/.config/i3/display_setup.sh
        fi
    fi

    sleep 2
done
