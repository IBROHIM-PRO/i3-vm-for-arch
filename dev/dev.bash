# Sourced from ~/.bashrc by install.sh: tab completion for `dev` and the
# `p` function, which jumps into a project folder (p core → ~/project/core-v2-main).
p() {
    local dir
    dir=$(dev path "$@") && [ -n "$dir" ] && cd "$dir" || return
    dev info
}

_dev_complete() {
    local cur=${COMP_WORDS[COMP_CWORD]} prev=${COMP_WORDS[1]:-}
    if [ "$COMP_CWORD" -eq 1 ]; then
        COMPREPLY=($(compgen -W "$(dev commands) help" -- "$cur"))
    elif [ "$COMP_CWORD" -eq 2 ]; then
        case "$prev" in
            db)   COMPREPLY=($(compgen -W "update add remove list to sql drop new shell ls help" -- "$cur")) ;;
            new)  COMPREPLY=($(compgen -W "sln api lib console test react vue next db help" -- "$cur")) ;;
            up|down|logs|ps) COMPREPLY=($(compgen -W "prod" -- "$cur")) ;;
            lang) COMPREPLY=($(compgen -W "tj ru en" -- "$cur")) ;;
            path) COMPREPLY=($(compgen -W "$(ls "${DEV_PROJECTS:-$HOME/project}" 2>/dev/null)" -- "$cur")) ;;
        esac
    fi
}
_p_complete() {
    COMPREPLY=($(compgen -W "$(ls "${DEV_PROJECTS:-$HOME/project}" 2>/dev/null)" -- "${COMP_WORDS[COMP_CWORD]}"))
}
complete -F _dev_complete dev
complete -F _p_complete p
