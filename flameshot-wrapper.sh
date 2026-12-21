#!/bin/bash
# Screenshot only the monitor under the mouse cursor.
#
#   flameshot-wrapper.sh full [-c|-p DIR ...]  whole monitor under the cursor
#   flameshot-wrapper.sh gui  [...]            select/edit a region, but only
#                                              on the monitor under the cursor
#
# Flameshot's own "screen containing the cursor" detection picks the wrong
# output on this dual-monitor layout, so the monitor index is computed here
# from xrandr and passed explicitly with -n.

monitor_under_cursor() {
    local X Y SCREEN WINDOW line idx geom w h x_off y_off
    eval "$(xdotool getmouselocation --shell)"
    while read -r line; do
        # e.g. " 1: +eDP-1 1920/301x1200/188+0+1440  eDP-1"
        idx=${line%%:*}
        idx=${idx// /}
        for geom in $line; do
            if [[ $geom =~ ^([0-9]+)(/[0-9]+)?x([0-9]+)(/[0-9]+)?\+([0-9]+)\+([0-9]+)$ ]]; then
                w=${BASH_REMATCH[1]}
                h=${BASH_REMATCH[3]}
                x_off=${BASH_REMATCH[5]}
                y_off=${BASH_REMATCH[6]}
                if (( X >= x_off && X < x_off + w && Y >= y_off && Y < y_off + h )); then
                    echo "$idx"
                    return
                fi
                break
            fi
        done
    done < <(xrandr --listactivemonitors | tail -n +2)
    echo 0
}

mode=${1:-gui}
[ $# -gt 0 ] && shift
monitor=$(monitor_under_cursor)

case "$mode" in
    full) exec flameshot screen -n "$monitor" "$@" ;;
    gui)  exec flameshot screen -n "$monitor" -e "$@" ;;
    *)    exec flameshot "$mode" "$@" ;;
esac
