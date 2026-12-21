#!/usr/bin/env bash
# i3blocks volume pill, shown on every monitor (replaces the pasystray tray
# icon, which only appeared on the primary output and was started twice).
#   left click: pavucontrol   right click: mute   scroll: ±5%
SINK=@DEFAULT_AUDIO_SINK@
case "${BLOCK_BUTTON:-}" in
    1) nohup pavucontrol >/dev/null 2>&1 & ;;
    3) wpctl set-mute "$SINK" toggle ;;
    4) wpctl set-volume -l 1.5 "$SINK" 5%+ ;;
    5) wpctl set-volume "$SINK" 5%- ;;
esac

RAW=$(wpctl get-volume "$SINK" 2>/dev/null) || { echo " <span color='#928374'>󰖁 n/a</span> "; exit 0; }
VOL=$(awk '{printf "%d", $2*100}' <<<"$RAW")
if grep -q MUTED <<<"$RAW"; then
    echo " <span color='#fb4934'>󰝟</span> <span color='#928374'>mute</span> "
elif [ "$VOL" -ge 60 ]; then
    echo " <span color='#83a598'>󰕾</span> ${VOL}% "
elif [ "$VOL" -ge 25 ]; then
    echo " <span color='#83a598'>󰖀</span> ${VOL}% "
else
    echo " <span color='#83a598'>󰕿</span> ${VOL}% "
fi
