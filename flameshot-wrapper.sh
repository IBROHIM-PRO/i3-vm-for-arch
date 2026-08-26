#!/bin/bash

# Садоҳоро нигоҳ дор
declare -A MUTE_STATES
while IFS= read -r line; do
    if [[ "$line" =~ ^"Sink Input #"([0-9]+) ]]; then
        CURRENT_ID="${BASH_REMATCH[1]}"
    fi
    if [[ "$line" =~ "Mute: no" ]] && [ -n "$CURRENT_ID" ]; then
        MUTE_STATES[$CURRENT_ID]="unmuted"
        CURRENT_ID=""
    fi
done < <(pactl list sink-inputs)

# Агар фармони аввал "full" бошад, монитори фаъолро муайян кун
args=("$@")
if [ "${args[0]}" = "full" ]; then
    # Муайян кардани мониторе, ки курсори муш дар он ҷойгир аст
    eval $(xdotool getmouselocation --shell)
    monitor_index=0
    while read -r line; do
        idx=$(echo "$line" | awk -F: '{print $1}' | tr -d ' ')
        geom=""
        for word in $line; do
            if [[ $word =~ [0-9]+x[0-9]+ ]]; then
                geom="$word"
                break
            fi
        done
        if [[ -n "$geom" && $geom =~ ^([0-9]+)(/[0-9]+)?x([0-9]+)(/[0-9]+)?\+([0-9]+)\+([0-9]+)$ ]]; then
            w="${BASH_REMATCH[1]}"
            h="${BASH_REMATCH[3]}"
            x_off="${BASH_REMATCH[5]}"
            y_off="${BASH_REMATCH[6]}"
            if (( X >= x_off && X < x_off + w && Y >= y_off && Y < y_off + h )); then
                monitor_index="$idx"
                break
            fi
        fi
    done < <(xrandr --listactivemonitors | tail -n +2)
    
    # Фармони "full"-ро ба "screen -n $monitor_index" табдил деҳ
    shift
    flameshot screen -n "$monitor_index" "$@"
else
    flameshot "$@"
fi

# Садоро барқарор кун
sleep 0.3
for SINK_ID in "${!MUTE_STATES[@]}"; do
    pactl set-sink-input-mute "$SINK_ID" 0
done
