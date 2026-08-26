#!/usr/bin/env bash
# Stop only the tracker recorded by its PID file. Pattern-based pkill can also
# match the shell that is launching this script.
PID_FILE="$HOME/.local/share/battery-stats/tracker.pid"
if [ -r "$PID_FILE" ]; then
    old_pid=$(cat "$PID_FILE")
    if kill -0 "$old_pid" 2>/dev/null; then
        kill "$old_pid" 2>/dev/null || true
        for _ in 1 2 3 4 5; do
            kill -0 "$old_pid" 2>/dev/null || break
            sleep 0.1
        done
    fi
fi
exec python3 "$HOME/.config/i3/battery-tracker.py"
