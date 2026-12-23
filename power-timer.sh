#!/usr/bin/env bash
# Shutdown / reboot / sleep timer, shown as a pill in the status bar.
#
#   power-timer.sh pick          Menu: choose when (15 min … 3 h, or type
#                                "90", "1h30", "23:30") and what to do.
#   power-timer.sh set MODE WHEN MODE = poweroff | reboot | suspend.
#   power-timer.sh screen [WHEN] Screen off now, everything keeps running
#                                (downloads, a closed lid too); with WHEN the
#                                laptop then powers off at that time.
#   power-timer.sh add SECONDS   Move the running timer (negative = sooner).
#   power-timer.sh cancel        Cancel it (also a `shutdown +N` from a terminal).
#   power-timer.sh settings      Settings menu (kept in power-timer.conf).
#   power-timer.sh status        Status-bar label (used by i3blocks):
#                                left click: menu, right click: cancel (with
#                                no timer: settings), middle click: settings,
#                                scroll: ±5 min.
#   power-timer.sh warn END      Run by systemd before the time (internal).
#   power-timer.sh fire END      Run by systemd at the time (internal).
#   power-timer.sh dark          Holds the screen off (internal, see screen_off).
#
# The timers are systemd --user units, so they keep running while the screen
# is locked and across an i3 restart. At the time, before powering off or
# rebooting, every window is asked to close (as if its × was pressed) so apps
# save their state; whatever is still open after a short wait is ended by the
# shutdown itself. A timer missed because the laptop was asleep is dropped
# instead of turning the machine off right after it wakes up.
set -u

SELF=$(readlink -f "$0")
STATE="${XDG_RUNTIME_DIR:-/tmp}/power-timer-$(id -u)"   # "END MODE"; gone at logout
LOGIND_FILE=/run/systemd/shutdown/scheduled
UNIT_PREFIX=i3-power-
SCREEN_UNIT=i3-screen-off   # not UNIT_PREFIX: changing the timer must not end it
NOTIFY_ID=73519            # one notification bubble, replaced on every change
SIGNAL=12                  # i3blocks signal of the pill
MISSED_AFTER=300           # older than this (asleep at the time): skip it
CLOCK_TZ="Asia/Dushanbe"   # same zone as the clock in the bar
ICON="$HOME/.local/share/i3-icons/64/power.png"
[ -f "$ICON" ] || ICON=system-shutdown

# Settings (power-timer.sh settings); defaults first.
CONF="$HOME/.config/i3/power-timer.conf"
ACTION=poweroff            # first in the "what to do" menu
WARN_MIN=1                 # notice with cancel / +10 min this long before; 0 = none
CLOSE_APPS=yes             # close every window before a poweroff / reboot
CLOSE_WAIT=20              # seconds windows get to close before the shutdown
SCREEN_MIN=60              # screen off: power off this many minutes later; 0 = never
load_settings() {  # only known keys and values: the file is never sourced
    local key value
    [ -f "$CONF" ] || return 0
    while IFS='=' read -r key value; do
        case "$key=$value" in
            ACTION=poweroff|ACTION=reboot|ACTION=suspend) ACTION=$value ;;
            WARN_MIN=0|WARN_MIN=1|WARN_MIN=2|WARN_MIN=5|WARN_MIN=10) WARN_MIN=$value ;;
            CLOSE_APPS=yes|CLOSE_APPS=no) CLOSE_APPS=$value ;;
            CLOSE_WAIT=10|CLOSE_WAIT=20|CLOSE_WAIT=30|CLOSE_WAIT=60) CLOSE_WAIT=$value ;;
            SCREEN_MIN=0|SCREEN_MIN=30|SCREEN_MIN=60|SCREEN_MIN=120|SCREEN_MIN=180) SCREEN_MIN=$value ;;
        esac
    done < "$CONF"
}
save_settings() {
    mkdir -p "$(dirname "$CONF")"
    printf 'ACTION=%s\nWARN_MIN=%s\nCLOSE_APPS=%s\nCLOSE_WAIT=%s\nSCREEN_MIN=%s\n' \
        "$ACTION" "$WARN_MIN" "$CLOSE_APPS" "$CLOSE_WAIT" "$SCREEN_MIN" > "$CONF"
}
next_of() {  # next_of CURRENT VALUE... → the value after CURRENT (wraps)
    local current=$1 first=$2 found=""
    shift
    for value in "$@"; do
        [ -n "$found" ] && { echo "$value"; return; }
        [ "$value" = "$current" ] && found=1
    done
    echo "$first"
}
load_settings

now() { date +%s; }
refresh_bar() { pkill -RTMIN+$SIGNAL i3blocks 2>/dev/null || true; }
notify() {  # notify SUMMARY BODY [URGENCY] [TIMEOUT_MS]
    notify-send -a "Power timer" -i "$ICON" -r "$NOTIFY_ID" \
        -u "${3:-normal}" -t "${4:-6000}" "$1" "$2" 2>/dev/null || true
}

mode_name() {
    case "$1" in
        reboot)  echo "Аз нав оғоз" ;;
        suspend) echo "Хоб" ;;
        *)       echo "Хомӯш" ;;
    esac
}
mode_icon() {
    case "$1" in
        reboot)  echo "󰜉" ;;
        suspend) echo "󰒲" ;;
        *)       echo "󰐥" ;;
    esac
}
clock() { TZ="$CLOCK_TZ" date -d "@$1" '+%H:%M'; }
left() {  # left SECONDS → "1:05:09" / "4:09"
    local s=$(( $1 < 0 ? 0 : $1 ))
    if [ "$s" -ge 3600 ]; then
        printf '%d:%02d:%02d' $((s / 3600)) $((s % 3600 / 60)) $((s % 60))
    else
        printf '%d:%02d' $((s / 60)) $((s % 60))
    fi
}
in_words() {  # in_words SECONDS → "1 соат 5 дақ"
    local m=$(( ($1 + 59) / 60 ))
    if [ "$m" -ge 60 ]; then
        if [ $((m % 60)) -eq 0 ]; then echo "$((m / 60)) соат"
        else echo "$((m / 60)) соат $((m % 60)) дақ"; fi
    else
        echo "$m дақ"
    fi
}

# ---- State ------------------------------------------------------------------

END="" MODE=""
read_state() {  # sets END and MODE; fails when no timer of ours is set
    END="" MODE=""
    [ -f "$STATE" ] && read -r END MODE < "$STATE" 2>/dev/null
    [[ "$END" =~ ^[0-9]+$ ]] && [ -n "$MODE" ] || { END="" MODE=""; return 1; }
}

# A shutdown scheduled outside this script (`shutdown +30` in a terminal) is
# shown too, so the bar never hides a pending poweroff.
LOGIND_END="" LOGIND_MODE=""
read_logind() {
    local usec="" mode=""
    LOGIND_END="" LOGIND_MODE=""
    [ -r "$LOGIND_FILE" ] || return 1
    usec=$(sed -n 's/^USEC=//p' "$LOGIND_FILE")
    mode=$(sed -n 's/^MODE=//p' "$LOGIND_FILE")
    [[ "$usec" =~ ^[0-9]+$ ]] || return 1
    case "$mode" in poweroff|reboot|halt|kexec) ;; *) return 1 ;; esac
    LOGIND_END=$(( usec / 1000000 ))
    LOGIND_MODE=$([ "$mode" = reboot ] && echo reboot || echo poweroff)
}

# Stop our systemd units, except the one running this very command (cancel or
# +10 min chosen in the warning would otherwise kill itself half-way).
stop_units() {
    local units unit
    units=$(systemctl --user list-units --all --plain --no-legend "${UNIT_PREFIX}*" 2>/dev/null |
            awk '{print $1}')
    for unit in $units; do
        [ "${unit%.*}" = "${POWER_TIMER_UNIT:-}" ] && continue
        systemctl --user stop "$unit" 2>/dev/null
    done
    systemctl --user reset-failed "${UNIT_PREFIX}*" 2>/dev/null || true
}

start_unit() {  # start_unit NAME WHEN_EPOCH COMMAND...
    local name=$1 when=$2
    shift 2
    # Realtime (@epoch), so a timer set for 23:30 fires at 23:30 even after a
    # suspend; AccuracySec: systemd would otherwise round to a minute.
    systemd-run --user --quiet --collect --unit="$name" \
        --on-calendar="@$when" --timer-property=AccuracySec=1s \
        --setenv=POWER_TIMER_UNIT="$name" \
        --setenv=DISPLAY="${DISPLAY:-:0}" \
        ${XAUTHORITY:+--setenv=XAUTHORITY="$XAUTHORITY"} \
        "$@"
}

schedule() {  # schedule MODE END [quiet]
    local mode=$1 end=$2 t
    t=$(now)
    stop_units
    if ! start_unit "${UNIT_PREFIX}fire-$end" "$end" "$SELF" fire "$end"; then
        rm -f "$STATE"
        refresh_bar
        notify "Таймер гузошта нашуд" "systemd --user кор намекунад." critical
        return 1
    fi
    [ "$WARN_MIN" -gt 0 ] && [ $((end - t)) -gt $((WARN_MIN * 60 + 15)) ] &&
        start_unit "${UNIT_PREFIX}warn-$end" $((end - WARN_MIN * 60)) "$SELF" warn "$end"
    ( umask 077; echo "$end $mode" > "$STATE" )
    refresh_bar
    [ "${3:-}" = quiet ] && return 0
    notify "$(mode_icon "$mode")  $(mode_name "$mode") соати $(clock "$end")" \
        "Баъд аз $(in_words $((end - t))). Бекор: клики рост дар панел."
}

cancel() {
    local had=""
    read_state && had=1
    stop_units
    rm -f "$STATE"
    if read_logind; then
        shutdown -c 2>/dev/null ||
            busctl call org.freedesktop.login1 /org/freedesktop/login1 \
                org.freedesktop.login1.Manager CancelScheduledShutdown >/dev/null 2>&1
        had=1
    fi
    refresh_bar
    [ -n "$had" ] && notify "Таймер бекор шуд" "Компютер хомӯш намешавад."
    return 0
}

# ---- Parsing "when" -----------------------------------------------------------

# Prints the target epoch for: "23:30" (that clock time, tomorrow if it has
# passed), "90" / "90m" / "90 дақ" (minutes), "2h" / "1.5 соат" / "1h30".
parse_when() {
    local s=$1 t h m end
    t=$(now)
    s=${s,,}
    s=${s//[[:space:]]/}
    s=${s//,/.}
    s=${s#"${s%%[0-9]*}"}               # drop a leading icon from menu rows
    if [[ "$s" =~ ^([0-9]{1,2}):([0-9]{2})$ ]]; then
        h=$((10#${BASH_REMATCH[1]})) m=$((10#${BASH_REMATCH[2]}))
        [ "$h" -le 23 ] && [ "$m" -le 59 ] || return 1
        end=$(TZ="$CLOCK_TZ" date -d "$(printf '%02d:%02d' "$h" "$m")" +%s) || return 1
        [ "$end" -le "$t" ] && end=$(TZ="$CLOCK_TZ" date -d "tomorrow $(printf '%02d:%02d' "$h" "$m")" +%s)
    elif [[ "$s" =~ ^([0-9]+(\.[0-9]+)?)(h|ч|с|соат|час|hour|hours)([0-9]+)?(m|м|min|дақ|дақиқа|мин)?$ ]]; then
        end=$(( t + $(awk -v h="${BASH_REMATCH[1]}" 'BEGIN { printf "%d", h * 3600 }') \
                  + 60 * 10#${BASH_REMATCH[4]:-0} ))
    elif [[ "$s" =~ ^([0-9]+)(m|м|min|дақ|дақиқа|мин)?$ ]]; then
        end=$(( t + 60 * 10#${BASH_REMATCH[1]} ))
    else
        return 1
    fi
    # At least a minute (time to read the notice), at most a week.
    [ $((end - t)) -ge 60 ] && [ $((end - t)) -le 604800 ] || return 1
    echo "$end"
}

# ---- Menu ---------------------------------------------------------------------

rofi_menu() {  # rofi_menu PROMPT MESSAGE [rofi options...] < rows
    local prompt=$1 mesg=$2
    shift 2
    rofi -dmenu -i -normal-window -p "$prompt" -mesg "$mesg" "$@" \
        -kb-cancel "Escape,Super+F4" \
        -theme-str 'window { width: 460px; border-color: #8ec07c; } listview { lines: 10; }' \
        -theme-str 'prompt { text-color: #8ec07c; }'
}

pick() {
    local rows mesg choice end mode t
    pgrep -u "$USER" -x rofi >/dev/null && exit 0   # one menu at a time
    t=$(now)
    rows=""
    mesg="Вақтро интихоб кунед ё нависед: 90 (дақиқа), 1h30, 23:30 (соат)"
    if read_state; then
        rows+="󰜺  Бекор кардан"$'\n'"󰐕  +15 дақиқа"$'\n'
        mesg="Ҳозира: $(mode_name "$MODE") соати $(clock "$END") (боқӣ $(left $((END - t))))"
    elif read_logind; then
        rows+="󰜺  Бекор кардан"$'\n'
        mesg="Ҳозира: $(mode_name "$LOGIND_MODE") соати $(clock "$LOGIND_END") (аз терминал)"
    fi
    rows+="󰶐  Экранро хомӯш, кор давом кунад
󰔛  15 дақиқа
󰔛  30 дақиқа
󰔛  45 дақиқа
󰔛  1 соат
󰔛  1.5 соат
󰔛  2 соат
󰔛  3 соат
󰒓  Танзимот"
    choice=$(printf '%s\n' "$rows" | rofi_menu "󰐥  Таймер" "$mesg" \
                 -theme-str 'entry { placeholder: "90 · 1h30 · 23:30"; }') || exit 0
    case "$choice" in
        "") exit 0 ;;
        *"Бекор кардан") cancel; exit 0 ;;
        *"+15 дақиқа") add 900; exit 0 ;;
        *"Танзимот") exec "$SELF" settings ;;
        *"Экранро хомӯш"*) screen_menu; exit ;;
    esac
    if ! end=$(parse_when "$choice"); then
        notify "Вақт фаҳмо нест" "Масалан: 90 (дақиқа), 1h30, 2 соат ё 23:30 — аз 1 дақиқа то 7 рӯз." normal 8000
        exit 1
    fi

    # The default action (settings) comes first, so Enter picks it.
    choice=$({ action_row "$ACTION"
               for mode in poweroff reboot suspend; do
                   [ "$mode" = "$ACTION" ] || action_row "$mode"
               done; } |
             rofi_menu "󰐥  Соати $(clock "$end")" "Баъд аз $(in_words $((end - $(now)))) чӣ кунад?" \
                 -no-custom) || exit 0
    case "$choice" in
        *reboot*)  mode=reboot ;;
        *suspend*) mode=suspend ;;
        *Хомӯш*)   mode=poweroff ;;
        *)         exit 0 ;;
    esac
    # The menu may have stayed open a while: keep at least a minute.
    [ "$end" -lt $(( $(now) + 60 )) ] && end=$(( $(now) + 60 ))
    schedule "$mode" "$end"
}

action_row() {
    case "$1" in
        reboot)  echo "󰜉  Аз нав оғоз (reboot)" ;;
        suspend) echo "󰒲  Хоб (suspend)" ;;
        *)       echo "󰐥  Хомӯш кардан" ;;
    esac
}

# ---- Screen off, laptop on ------------------------------------------------------

screen_row() {  # screen_row MINUTES
    if [ "$1" -eq 0 ]; then echo "󰶐  Танҳо экран, пурра хомӯш нашавад"
    else echo "󰔛  $(in_words $(($1 * 60)))"; fi
}

screen_menu() {
    local choice end minutes
    # A timer that is already set stays as it is.
    if read_state || read_logind; then screen_off; return; fi
    choice=$({ screen_row "$SCREEN_MIN"
               for minutes in 0 30 60 120 180; do
                   [ "$minutes" = "$SCREEN_MIN" ] || screen_row "$minutes"
               done; } |
             rofi_menu "󰶐  Экран" "Экран ҳозир хомӯш мешавад, скачат давом мекунад. Компютер баъд аз чанд вақт пурра хомӯш шавад?" \
                 -theme-str 'entry { placeholder: "90 · 1h30 · 23:30"; }') || return 0
    case "$choice" in
        "") return 0 ;;
        *"Танҳо экран"*) ;;
        *)  if ! end=$(parse_when "$choice"); then
                notify "Вақт фаҳмо нест" "Масалан: 90 (дақиқа), 1h30, 2 соат ё 23:30 — аз 1 дақиқа то 7 рӯз." normal 8000
                return 1
            fi
            schedule poweroff "$end" || return 1 ;;
    esac
    screen_off
}

# Only the screen goes dark. While it is, closing the lid does not suspend the
# laptop (inhibitor lock), so downloads go on; a key, the mouse or opening the
# lid brings the screen back and releases the lock.
screen_off() {
    systemctl --user stop "$SCREEN_UNIT.service" 2>/dev/null
    systemd-run --user --quiet --collect --unit="$SCREEN_UNIT" \
        --setenv=DISPLAY="${DISPLAY:-:0}" \
        ${XAUTHORITY:+--setenv=XAUTHORITY="$XAUTHORITY"} \
        systemd-inhibit --what=handle-lid-switch --mode=block --who="Power timer" \
        --why="Screen off, work goes on" "$SELF" dark && return 0
    notify "Экран хомӯш нашуд" "systemd --user кор намекунад." critical
    return 1
}

dark() {
    # libXext directly: `xset` is not always installed.
    python3 - <<'PY' || { notify "Экран хомӯш нашуд" "DPMS дастрас нест." critical; exit 1; }
import ctypes as c, glob, sys, time

x11, ext = c.CDLL("libX11.so.6"), c.CDLL("libXext.so.6")
x11.XOpenDisplay.restype = c.c_void_p
x11.XSync.argtypes = [c.c_void_p, c.c_int]
display = c.c_void_p(x11.XOpenDisplay(None))
a, b = c.c_int(), c.c_int()
if not display or not ext.DPMSQueryExtension(display, c.byref(a), c.byref(b)) \
        or not ext.DPMSCapable(display):
    sys.exit(1)
ON, OFF = 0, 3


def info():
    level, enabled = c.c_ushort(), c.c_ubyte()
    ext.DPMSInfo(display, c.byref(level), c.byref(enabled))
    return level.value, enabled.value


def force(level):
    ext.DPMSForceLevel(display, c.c_ushort(level))
    x11.XSync(display, 0)


def lid_closed():
    for path in glob.glob("/proc/acpi/button/lid/*/state"):
        with open(path) as state:
            return "closed" in state.read()
    return False


time.sleep(1.5)  # releasing Enter from the menu would wake the screen again
was_enabled = info()[1]
ext.DPMSEnable(display)
force(OFF)
closed = lid_closed()
while True:
    time.sleep(1)
    before, closed = closed, lid_closed()
    if closed and not before:
        time.sleep(4)  # lid_handler.sh may rearrange the monitors: dark again
        force(OFF)
    elif before and not closed:
        force(ON)
    if not closed and info()[0] == ON:
        break
if not was_enabled:
    ext.DPMSDisable(display)
    x11.XSync(display, 0)
PY
    read_state && notify "$(mode_icon "$MODE")  $(mode_name "$MODE") соати $(clock "$END")" \
        "Экран фаъол шуд, таймер давом дорад. Бекор: клики рост дар панел." normal 10000
    return 0
}

settings() {
    local row=0 choice
    pgrep -u "$USER" -x rofi >/dev/null && exit 0
    while :; do
        choice=$(printf '%s\n' \
            "󰐥  Амали пешфарз: $(mode_name "$ACTION")" \
            "󰂚  Огоҳӣ пеш аз вақт: $([ "$WARN_MIN" -gt 0 ] && echo "$WARN_MIN дақиқа" || echo "нест")" \
            "󰖭  Барномаҳоро пӯшидан: $([ "$CLOSE_APPS" = yes ] && echo "ҳа" || echo "не")" \
            "󰔛  Мӯҳлати пӯшидани онҳо: $CLOSE_WAIT сония" \
            "󰶐  Баъди экран пурра хомӯш: $([ "$SCREEN_MIN" -gt 0 ] && in_words $((SCREEN_MIN * 60)) || echo "не")" \
            "󰁍  Бозгашт ба таймер" |
            rofi_menu "󰒓  Танзимот" "Enter қимматро иваз мекунад · Esc — баромад" \
                -no-custom -format i -selected-row "$row") || exit 0
        [[ "$choice" =~ ^[0-9]+$ ]] || exit 0
        row=$choice
        case "$choice" in
            0) ACTION=$(next_of "$ACTION" poweroff reboot suspend) ;;
            1) WARN_MIN=$(next_of "$WARN_MIN" 1 2 5 10 0) ;;
            2) CLOSE_APPS=$(next_of "$CLOSE_APPS" yes no) ;;
            3) CLOSE_WAIT=$(next_of "$CLOSE_WAIT" 10 20 30 60) ;;
            4) SCREEN_MIN=$(next_of "$SCREEN_MIN" 0 30 60 120 180) ;;
            *) exec "$SELF" pick ;;
        esac
        save_settings
        # A running timer picks up the new notice time.
        read_state && schedule "$MODE" "$END" quiet
    done
}

add() {  # add SECONDS
    local delta=$1 end t
    read_state || return 0
    t=$(now)
    end=$(( END + delta ))
    [ "$end" -lt $((t + 60)) ] && end=$((t + 60))
    [ "$end" -gt $((t + 604800)) ] && end=$((t + 604800))
    [ "$end" -eq "$END" ] && return 0
    schedule "$MODE" "$end" quiet
    notify "$(mode_icon "$MODE")  $(mode_name "$MODE") соати $(clock "$end")" \
        "Баъд аз $(in_words $((end - t)))." normal 2500
}

# ---- Run by systemd -------------------------------------------------------------

# Our timer, and not one replaced or missed while asleep?
due() {  # due END
    read_state && [ "$END" = "$1" ] || return 1
    if [ $(( $(now) - END )) -gt "$MISSED_AFTER" ]; then
        rm -f "$STATE"
        refresh_bar
        notify "Таймер гузашт" "Компютер дар соати $(clock "$END") дар хоб буд, бинобар ин «$(mode_name "$MODE")» иҷро нашуд."
        return 1
    fi
}

warn() {  # warn END
    local action
    read_state && [ "$END" = "$1" ] || exit 0
    local body="Соати $(clock "$END")."
    [ "$MODE" != suspend ] && [ "$CLOSE_APPS" = yes ] &&
        body+=" Барномаҳо пӯшида мешаванд — корро нигоҳ доред."
    # Waits for a click (dunst: left click opens the choice) until the time.
    action=$(timeout $((WARN_MIN * 60 + 10)) notify-send -a "Power timer" -i "$ICON" -r "$NOTIFY_ID" \
        -u critical -t $((WARN_MIN * 60000)) \
        -A cancel="Бекор кардан" -A later="+10 дақиқа" \
        "$(mode_icon "$MODE")  $(mode_name "$MODE") баъд аз $(in_words $((END - $(now))))" \
        "$body" 2>/dev/null)
    case "$action" in
        cancel) cancel ;;
        later)  add 600 ;;
    esac
}

windows() {  # number of client windows i3 manages (scratchpad included)
    i3-msg -t get_tree 2>/dev/null | python3 -c '
import json, sys
def walk(n):
    return (1 if n.get("window") else 0) + sum(walk(c) for c in n.get("nodes", []) + n.get("floating_nodes", []))
try: print(walk(json.load(sys.stdin)))
except Exception: print(0)'
}

close_windows() {
    local i
    [ "$(windows)" -gt 0 ] || return 0
    # Like pressing × on every window: browsers, editors and Telegram save and
    # quit. Works while the screen is locked. A "save changes?" dialog keeps
    # its window open; it is ended by the shutdown after CLOSE_WAIT seconds.
    i3-msg -q '[all] kill' 2>/dev/null
    for ((i = 0; i < CLOSE_WAIT * 2; i++)); do
        [ "$(windows)" -gt 0 ] || break
        sleep 0.5
    done
    # Background apps (tray icons) and terminals get SIGTERM from the shutdown.
}

fire() {  # fire END
    local error
    due "$1" || exit 0
    if [ "$MODE" != suspend ] && [ "$CLOSE_APPS" = yes ]; then
        # The pill stays (0:00) meanwhile: a right click still cancels.
        notify "$(mode_icon "$MODE")  $(mode_name "$MODE")" "Барномаҳо пӯшида мешаванд…" critical 0
        close_windows
    fi
    rm -f "$STATE"
    refresh_bar
    error=$(systemctl "$MODE" 2>&1) && exit 0
    # Usually another user being logged in, or an app blocking shutdown.
    notify "$(mode_name "$MODE") нашуд" "$error"$'\n'"$(systemd-inhibit --list --no-pager --no-legend 2>/dev/null | awk '$NF=="block"')" critical 0
    exit 1
}

# ---- Status bar ------------------------------------------------------------------

status() {
    local t s color
    case "${BLOCK_BUTTON:-}" in
        1) setsid -f "$SELF" pick >/dev/null 2>&1 ;;
        2) setsid -f "$SELF" settings >/dev/null 2>&1 ;;
        3) if read_state || read_logind; then cancel
           else setsid -f "$SELF" settings >/dev/null 2>&1; fi ;;
        4) add 300 ;;
        5) add -300 ;;
    esac
    t=$(now)
    if read_state && [ "$END" -gt $((t - MISSED_AFTER)) ]; then
        :
    elif read_logind; then
        END=$LOGIND_END MODE=$LOGIND_MODE
    else
        echo " <span color='#928374'>󰔛</span> "
        return 0
    fi
    s=$((END - t))
    if [ "$s" -le 60 ]; then color="#fb4934"
    elif [ "$s" -le 600 ]; then color="#fe8019"
    else color="#8ec07c"; fi
    echo " <span color='$color'>$(mode_icon "$MODE")</span> <b>$(left "$s")</b> "
}

case "${1:-status}" in
    status) status ;;
    pick)   pick ;;
    set)
        case "${2:-}" in poweroff|reboot|suspend) ;; *) sed -n '2,19p' "$0" >&2; exit 2 ;; esac
        end=$(parse_when "${3:-}") || { echo "Вақт фаҳмо нест: ${3:-}" >&2; exit 2; }
        schedule "$2" "$end"
        ;;
    add)    [[ "${2:-}" =~ ^-?[0-9]+$ ]] || exit 2; add "$2" ;;
    screen)
        if [ -n "${2:-}" ]; then
            end=$(parse_when "$2") || { echo "Вақт фаҳмо нест: $2" >&2; exit 2; }
            schedule poweroff "$end" || exit 1
        fi
        screen_off
        ;;
    dark)   dark ;;
    cancel) cancel ;;
    settings) settings ;;
    warn)   warn "${2:-}" ;;
    fire)   fire "${2:-}" ;;
    *)      sed -n '2,19p' "$0" >&2; exit 2 ;;
esac
