# Sourced from ~/.bashrc by install.sh. Lets Super+Shift+t translate the
# command line you are typing in bash, in place: translate.sh sends Ctrl+x t
# when a terminal is focused, and this binding swaps the line for its
# translation (target language from Super+Alt+t).
[[ $- == *i* ]] || return 0

__translate_line() {
    [[ -n $READLINE_LINE ]] || return 0
    local out
    out=$("$HOME/.config/i3/translate.sh" text "$READLINE_LINE") || return 0
    [[ -n $out ]] || return 0
    READLINE_LINE=$out
    READLINE_POINT=${#out}
}
bind -x '"\C-xt": __translate_line'
