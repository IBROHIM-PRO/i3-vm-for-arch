#!/usr/bin/env bash

# A status block is visible on every i3bar; tray icons are only visible on the
# primary output. Left-click opens the normal Blueman manager.
if [ "${BLOCK_BUTTON:-}" = "1" ]; then
    nohup blueman-manager >/dev/null 2>&1 &
fi

if ! bluetoothctl show 2>/dev/null | grep -q 'Powered: yes'; then
    printf " <span color='#928374'>󰂲 off</span> \n"
    exit 0
fi

DEVICE=$(bluetoothctl devices Connected 2>/dev/null | sed -n '1s/^Device [^ ]* //p')
if [ -n "$DEVICE" ]; then
    printf " <span color='#83a598'>󰂱</span> %s \n" "$DEVICE"
else
    printf " <span color='#83a598'>󰂯</span> <span color='#928374'>on</span> \n"
fi
