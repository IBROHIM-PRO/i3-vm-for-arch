# Arrow-key menus for install.sh (sourced, not run).
#   ↑/↓ or k/j move · Space tick · a all/none · Enter confirm · q quit
C_DIM=$'\e[2m' C_B=$'\e[1m' C_G=$'\e[32m' C_C=$'\e[36m' C_0=$'\e[0m'

ui_restore() { printf '\e[?25h'; }
ui_abort() { ui_restore; printf '\n%s\n' "$(tr3 "Бекор шуд; чизе насб нашуд." "Отменено; ничего не установлено." "Cancelled; nothing was installed.")"; exit 130; }

ui_banner() {
    printf '\e[2J\e[H%s' "$C_G"
    cat <<'ART'
  ╭──────────────────────────────────────────────╮
  │   ▸ i3 workstation for Arch                  │
  │     designs · bar · menus · tools            │
  ╰──────────────────────────────────────────────╯
ART
    printf '%s\n' "$C_0"
}

# One key press → UI_KEY: up, down, space, all, enter, quit.
ui_key() {
    local k rest=""
    IFS= read -rsn1 k || ui_abort
    if [ "$k" = $'\e' ]; then
        IFS= read -rsn2 -t 0.05 rest || true
        k+=$rest
    fi
    case "$k" in
        $'\e[A'|k) UI_KEY=up ;;
        $'\e[B'|j) UI_KEY=down ;;
        ' ') UI_KEY=space ;;
        a) UI_KEY=all ;;
        '') UI_KEY=enter ;;
        q|$'\e') UI_KEY=quit ;;
        *) UI_KEY=other ;;
    esac
}

# Cut a line to the terminal width: a wrapped line would break the redraw.
ui_fit() { local max=$(( $(tput cols 2>/dev/null || echo 80) - 8 )); printf '%s' "${1:0:max}"; }

# ui_select "Title" DEFAULT_INDEX label...   → UI_INDEX
ui_select() {
    local title=$1 i; UI_INDEX=$2; shift 2
    local items=("$@")
    printf '%s?%s %s%s%s\n' "$C_C" "$C_0" "$C_B" "$title" "$C_0"
    printf '\e[?25l'
    while true; do
        for i in "${!items[@]}"; do
            if [ "$i" = "$UI_INDEX" ]; then
                printf '\e[K  %s❯ %s%s\n' "$C_G" "$(ui_fit "${items[i]}")" "$C_0"
            else
                printf '\e[K    %s\n' "$(ui_fit "${items[i]}")"
            fi
        done
        ui_key
        case "$UI_KEY" in
            up) UI_INDEX=$(( (UI_INDEX - 1 + ${#items[@]}) % ${#items[@]} )) ;;
            down) UI_INDEX=$(( (UI_INDEX + 1) % ${#items[@]} )) ;;
            enter) break ;;
            quit) ui_abort ;;
        esac
        printf '\e[%dA' "${#items[@]}"
    done
    ui_restore
}

# ui_checklist "Title" — reads and changes the arrays UI_LABELS and UI_ON (0/1).
ui_checklist() {
    local i cursor=0 count=${#UI_LABELS[@]} box pointer all
    printf '%s?%s %s%s%s\n' "$C_C" "$C_0" "$C_B" "$1" "$C_0"
    printf '  %s%s%s\n' "$C_DIM" "$(tr3 "↑↓ ҳаракат · Space қайд · a ҳама · Enter давом · q баромад" \
        "↑↓ выбор · Space отметить · a все · Enter дальше · q выход" \
        "↑↓ move · Space tick · a all · Enter continue · q quit")" "$C_0"
    printf '\e[?25l'
    while true; do
        for i in "${!UI_LABELS[@]}"; do
            box="◯"; [ "${UI_ON[i]}" = 1 ] && box="${C_G}◉${C_0}"
            pointer=" "; [ "$i" = "$cursor" ] && pointer="${C_G}❯${C_0}"
            printf '\e[K  %s %s %s\n' "$pointer" "$box" "$(ui_fit "${UI_LABELS[i]}")"
        done
        ui_key
        case "$UI_KEY" in
            up) cursor=$(( (cursor - 1 + count) % count )) ;;
            down) cursor=$(( (cursor + 1) % count )) ;;
            space) UI_ON[cursor]=$(( 1 - UI_ON[cursor] )) ;;
            all) all=0; for i in "${!UI_ON[@]}"; do [ "${UI_ON[i]}" = 0 ] && all=1; done
                 for i in "${!UI_ON[@]}"; do UI_ON[i]=$all; done ;;
            enter) break ;;
            quit) ui_abort ;;
        esac
        printf '\e[%dA' "$count"
    done
    ui_restore
}
