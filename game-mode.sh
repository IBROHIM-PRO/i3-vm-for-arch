#!/bin/bash
# Run a game without anything else drawing on the screen.
#   Steam → the game → Properties → Launch options:
#       ~/.config/i3/game-mode.sh %command%
#       ~/.config/i3/game-mode.sh --laptop 1280x800 %command%
# While it runs: no compositor (picom would copy every frame again), no moving
# wallpaper on the other monitor, and GameMode's performance governor.
# --laptop plays on the laptop's own screen, switched to a smaller size, even
# with a monitor connected. Everything comes back when the game closes.

GAME_WS="9:󰊴 Game"
STATE="${XDG_RUNTIME_DIR:-/tmp}/i3-game-mode"       # what to put back
i3() { i3-msg -q "$@" 2>/dev/null; }

# (internal) Started through i3, so it outlives the game, this script and Steam:
# waits for the script to end in any way, then puts the desktop back.
if [ "$1" = --watch ]; then
    while kill -0 "$2" 2>/dev/null; do sleep 0.5; done
    { read -r laptop size primary; mapfile -t workspaces; } <"$STATE"
    if [ "$laptop" != - ]; then
        xrandr --output "$laptop" --mode "$size"
        [ "$primary" != - ] && xrandr --output "$primary" --primary
        # An empty workspace is gone by now and may come back on another screen.
        for line in "${workspaces[@]}"; do
            i3 "focus output ${line%% *}; workspace \"${line#* }\""
            i3-msg -t get_workspaces | python3 -c '
import json, sys
sys.exit(not any(w["focused"] and w["output"] == sys.argv[1] for w in json.load(sys.stdin)))' "${line%% *}" ||
                i3 "move workspace to output ${line%% *}"
        done
    fi
    # picom refuses to start while the old one is still closing, so try again.
    for _ in {1..8}; do
        pgrep -u "$UID" -x picom >/dev/null && break
        picom --config "$HOME/.config/picom/picom.conf" -b
        sleep 1
    done
    exec "$HOME/.config/i3/set_wallpaper.sh"
fi

SIZE=""
if [ "$1" = --laptop ]; then SIZE=$2; shift 2; fi
[ $# -gt 0 ] || { sed -n '2,10s/^# \{0,1\}//p' "$0"; exit 2; }

WINDOWS='[class="^(cs2|steam_app_[0-9]+)$"]'

# Started again at once: let the previous run finish putting things back.
for _ in {1..20}; do
    pgrep -u "$UID" -f 'game-mode\.sh --watch' >/dev/null || break
    sleep 0.5
done

# The laptop screen, when it is on (not with the lid closed): name, size, primary
LAPTOP="" OLD_SIZE="" OLD_PRIMARY=""
if [ -n "$SIZE" ]; then
    outputs=$(xrandr)
    LAPTOP=$(awk '/^(eDP|LVDS|DSI)[^ ]* connected.* [0-9]+x[0-9]+\+/ { print $1; exit }' <<<"$outputs")
    OLD_SIZE=$(awk -v out="$LAPTOP" '$2 ~ /connected/ { on = $1 == out } on && /\*/ { print $1; exit }' <<<"$outputs")
    OLD_PRIMARY=$(awk '$3 == "primary" { print $1; exit }' <<<"$outputs")
fi

{
    echo "${LAPTOP:--} ${OLD_SIZE:--} ${OLD_PRIMARY:--}"
    # Visible workspaces, the focused one last, to return to them afterwards
    i3-msg -t get_workspaces | python3 -c '
import json, sys
for w in sorted(json.load(sys.stdin), key=lambda w: w["focused"]):
    if w["visible"]: print(w["output"], w["name"])'
} >"$STATE"
i3 "exec --no-startup-id $HOME/.config/i3/game-mode.sh --watch $$"

pkill -u "$UID" -x picom
pkill -u "$UID" -x i3-live

if [ -n "$LAPTOP" ]; then
    xrandr --output "$LAPTOP" --mode "$SIZE" --primary || xrandr --output "$LAPTOP" --primary
    i3 "focus output $LAPTOP; workspace \"$GAME_WS\""
    # The window comes later; bring it here wherever you are by then.
    (
        for _ in {1..600}; do
            kill -0 $$ 2>/dev/null || break
            sleep 0.5
            # Moving a window to the workspace it is on makes i3 leave that workspace.
            i3 "${WINDOWS%]} workspace=\"^$GAME_WS\$\"] focus" && break
            i3 "$WINDOWS move container to workspace \"$GAME_WS\"" || continue
            i3 "$WINDOWS focus" && break
        done
    ) &
fi

command -v gamemoderun >/dev/null && set -- gamemoderun "$@"
"$@"
