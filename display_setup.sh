#!/bin/bash
# Display setup: HDMI-1 primary (top), eDP-1 laptop (bottom)
# Auto-detects lid state and HDMI connection

HDMI="HDMI-1"
LAPTOP="eDP-1"

HDMI_CONNECTED=$(xrandr | grep "^${HDMI} connected")
LID_STATE=$(cat /proc/acpi/button/lid/LID*/state 2>/dev/null | awk '{print $2}')

if [ -n "$HDMI_CONNECTED" ]; then
    if [ "$LID_STATE" = "closed" ]; then
        # Lid closed + external monitor → use only external
        xrandr --output "$HDMI" --mode 2560x1440 --rate 120.00 --primary --pos 0x0 \
               --output "$LAPTOP" --off
    else
        # Both connected and lid open → external on top, laptop below
        xrandr --output "$HDMI" --mode 2560x1440 --rate 120.00 --primary --pos 0x0 \
               --output "$LAPTOP" --mode 1680x1050 --pos 0x1440
    fi
else
    # No external monitor → laptop only
    xrandr --output "$HDMI" --off \
           --output "$LAPTOP" --mode 1680x1050 --primary --pos 0x0
fi

# Re-apply wallpaper after display configuration
sleep 1
~/.config/i3/set_wallpaper.sh
# Also re-apply feh settings for current wallpaper
if [ -f ~/.fehbg ]; then
    sh ~/.fehbg
fi
