#!/usr/bin/env bash
# The previous inline `pkill -f battery-tracker.py` could match and terminate
# its own startup shell. Keeping it in this wrapper makes reloads safe.
pkill -f '[b]attery-tracker.py' 2>/dev/null || true
exec python3 "$HOME/.config/i3/battery-tracker.py"
