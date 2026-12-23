#!/usr/bin/env bash
# Install Ibrohim's i3 setup without overwriting unrelated user configuration.
set -euo pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
CONFIG_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}
INSTALL_DEPS=false
INSTALL_WALLPAPERS=ask
INSTALL_NVIM=ask
UI_LANG=""   # tj | ru | en
ICON_SOURCE=""
THEME=""
ASSUME_YES=false

usage() {
    cat <<'EOF'
Usage: ./install.sh [options]

Run it in a terminal without options to choose everything from menus
(arrow keys, Space, Enter). Only what you tick is installed.

  --yes             No menus: install the default parts.
  --lang LANG       tj (Тоҷикӣ), ru (Русский), en (English).
  --theme NAME      Design to apply (see theme.py list), e.g. hacker.
  --deps            Install required packages (Arch Linux only).
  --wallpapers      Clone the Wallpaper-Bank (~1.1 GB) into ~/Wallpaper-Bank.
  --no-wallpapers   Do not clone it.
  --nvim            Neovim as an IDE (LazyVim: C#, TypeScript, SQL).
  --no-nvim         Do not install Neovim.
  --icons PATH      Build the UI icons from your copy of the Zappicon pack
                    (its SVG folder or SVG.zip) into ~/.local/share/i3-icons.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --lang)
            [ $# -ge 2 ] || { echo "--lang needs tj, ru or en" >&2; exit 2; }
            case "$2" in tj|ru|en) UI_LANG=$2 ;; *) echo "--lang: tj, ru or en" >&2; exit 2 ;; esac
            shift ;;
        --deps) INSTALL_DEPS=true ;;
        -y|--yes) ASSUME_YES=true ;;
        --theme)
            [ $# -ge 2 ] || { echo "--theme needs a name" >&2; exit 2; }
            THEME=$2; shift ;;
        --wallpapers) INSTALL_WALLPAPERS=true ;;
        --no-wallpapers) INSTALL_WALLPAPERS=false ;;
        --nvim) INSTALL_NVIM=true ;;
        --no-nvim) INSTALL_NVIM=false ;;
        --icons)
            [ $# -ge 2 ] || { echo "--icons needs a path" >&2; exit 2; }
            ICON_SOURCE=$2; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

# ---- Language -------------------------------------------------------------

# tr3 "Тоҷикӣ" "Русский" "English": print the text in the chosen language.
tr3() {
    case "$UI_LANG" in
        tj) printf '%s' "$1" ;;
        ru) printf '%s' "$2" ;;
        *)  printf '%s' "$3" ;;
    esac
}
say()  { printf '%s\n' "$(tr3 "$@")"; }
warn() { printf '%s\n' "$(tr3 "$@")" >&2; }

ask_language() {
    local answer=""
    [ -n "$UI_LANG" ] && return 0
    # No terminal to ask on (e.g. piped/CI): follow the system locale.
    if [ ! -t 0 ]; then
        case "${LANG:-}" in tg*) UI_LANG=tj ;; ru*) UI_LANG=ru ;; *) UI_LANG=en ;; esac
        return 0
    fi
    echo
    echo "  Забонро интихоб кунед / Выберите язык / Choose a language:"
    echo "    1) Тоҷикӣ"
    echo "    2) Русский"
    echo "    3) English"
    read -r -p "  [1/2/3]: " answer || answer=""
    case "$answer" in
        1|tj|TJ) UI_LANG=tj ;;
        2|ru|RU) UI_LANG=ru ;;
        *) UI_LANG=en ;;
    esac
}

interactive() { [ "$ASSUME_YES" = false ] && [ -t 0 ] && [ -t 1 ]; }

ask_language() {
    [ -n "$UI_LANG" ] && return 0
    case "${LANG:-}" in tg*) UI_LANG=tj ;; ru*) UI_LANG=ru ;; *) UI_LANG=en ;; esac
    interactive || return 0
    local codes=(tj ru en) start=0
    case "$UI_LANG" in ru) start=1 ;; en) start=2 ;; esac
    ui_banner
    ui_select "Забон / Язык / Language" "$start" "Тоҷикӣ" "Русский" "English"
    UI_LANG=${codes[UI_INDEX]}
}

# The parts chosen in the menu; everything except the extras by default.
PARTS="bar rofi dunst picom alacritty touchegg designs apps dev translate touchpad pixelfont"
# Games: only for a laptop with Intel graphics, whose settings these are.
light_games() { python3 "$REPO_DIR/games/cs2-light.py" --check 2>/dev/null; }
if light_games; then PARTS+=" games"; fi
want() { [[ " $PARTS " == *" $1 "* ]]; }

# Menus: what to install, then which design.
choose() {
    local keys=() i
    UI_LABELS=() UI_ON=()
    item() { keys+=("$1"); UI_ON+=("$2"); UI_LABELS+=("$3"); }
    flag() { if [ "$1" = true ]; then echo 1; else echo 0; fi; }
    item deps "$(flag "$INSTALL_DEPS")" "$(tr3 "Бастаҳои лозимӣ (pacman, sudo)" "Нужные пакеты (pacman, sudo)" "Required packages (pacman, sudo)")"
    item bar 1 "$(tr3 "Панели i3blocks" "Панель i3blocks" "i3blocks status bar")"
    item rofi 1 "$(tr3 "Менюҳои Rofi" "Меню Rofi" "Rofi menus")"
    item dunst 1 "$(tr3 "Огоҳиномаҳо (dunst)" "Уведомления (dunst)" "Notifications (dunst)")"
    item picom 1 "$(tr3 "Шаффофӣ ва соя (picom)" "Прозрачность и тени (picom)" "Transparency and shadows (picom)")"
    item alacritty 1 "$(tr3 "Терминали Alacritty" "Терминал Alacritty" "Alacritty terminal")"
    item designs 1 "$(tr3 "Дизайнҳо ва танзимоти онҳо (Super+F3)" "Дизайны и их настройки (Super+F3)" "Designs and their settings (Super+F3)")"
    item pixelfont 1 "$(tr3 "Шрифти пикселӣ Departure Mono (барои дизайни Pixel)" "Пиксельный шрифт Departure Mono (для дизайна Pixel)" "Departure Mono pixel font (for the Pixel design)")"
    item apps 1 "$(tr3 "Барномаҳо ва папкаҳо бо ранги дизайн" "Программы и папки в цветах дизайна" "Apps and folders follow the design")"
    item dev 1 "$(tr3 "Фармони dev барои лоиҳаҳо" "Команда dev для проектов" "The dev command for projects")"
    item translate 1 "$(tr3 "Тарҷума (Super+Shift+t)" "Перевод (Super+Shift+t)" "Translator (Super+Shift+t)")"
    item touchpad 1 "$(tr3 "Ишораҳои touchpad (ноутбук)" "Жесты тачпада (ноутбук)" "Touchpad gestures (laptop)")"
    item touchegg 1 "$(tr3 "Танзимоти touchegg" "Настройки touchegg" "touchegg settings")"
    item games "$(if light_games; then echo 1; else echo 0; fi)" "$(tr3 "Бозиҳо: GameMode ва CS2-и сабук (ноутбуки Intel)" "Игры: GameMode и лёгкий CS2 (ноутбук Intel)" "Games: GameMode and a light CS2 (Intel laptop)")"
    item nvim "$(flag "$INSTALL_NVIM")" "Neovim IDE (~1 GB)"
    item wallpapers "$(flag "$INSTALL_WALLPAPERS")" "$(tr3 "Расмҳои иловагӣ: Wallpaper-Bank (~1.1 GB)" "Доп. обои: Wallpaper-Bank (~1.1 ГБ)" "Extra wallpapers: Wallpaper-Bank (~1.1 GB)")"
    item login "$(if command -v lightdm-gtk-greeter >/dev/null; then echo 1; else echo 0; fi)" "$(tr3 "Экрани login (sudo)" "Экран входа (sudo)" "Login screen (sudo)")"

    ui_banner
    ui_checklist "$(tr3 "Чиро насб кунам? (танзимоти i3 ҳамеша насб мешавад)" "Что установить? (настройки i3 ставятся всегда)" "What to install? (the i3 config is always installed)")"
    PARTS=""
    for i in "${!keys[@]}"; do [ "${UI_ON[i]}" = 1 ] && PARTS+=" ${keys[i]}"; done
    INSTALL_DEPS=false INSTALL_NVIM=false INSTALL_WALLPAPERS=false
    if want deps; then INSTALL_DEPS=true; fi
    if want nvim; then INSTALL_NVIM=true; fi
    if want wallpapers; then INSTALL_WALLPAPERS=true; fi

    if want designs && [ -z "$THEME" ]; then
        local names=() titles=() line name start=0 current
        current=$(cat "$CONFIG_DIR/i3/theme" 2>/dev/null || echo gruvbox)
        # "theme.py list" prints: <mark> <name padded> <title>
        while IFS= read -r line; do
            read -r name line <<<"${line:2}"
            [ "$name" = "$current" ] && start=${#names[@]}
            names+=("$name"); titles+=("$line")
        done < <(PYTHONDONTWRITEBYTECODE=1 python3 "$REPO_DIR/theme.py" list 2>/dev/null)
        if [ ${#names[@]} -gt 0 ]; then
            echo
            ui_select "$(tr3 "Кадом дизайн?" "Какой дизайн?" "Which design?")" "$start" "${titles[@]}"
            THEME=${names[UI_INDEX]}
        fi
    fi

    if [ -z "$ICON_SOURCE" ]; then
        echo
        printf '%s?%s %s\n' "$C_C" "$C_0" "$(tr3 "Роҳ ба SVG.zip-и Zappicon (холӣ = бе он)" "Путь к SVG.zip из Zappicon (пусто = без него)" "Path to the Zappicon SVG.zip (empty = skip)")"
        read -r -e -p "  ❯ " ICON_SOURCE || ICON_SOURCE=""
        ICON_SOURCE=${ICON_SOURCE/#\~/$HOME}
    fi

    echo
    ui_select "$(tr3 "Насбро сар кунам?" "Начать установку?" "Start the installation?")" 0 \
        "$(tr3 "Ҳа, насб кун" "Да, установить" "Yes, install")" "$(tr3 "Не, баромадан" "Нет, выйти" "No, quit")"
    [ "$UI_INDEX" = 0 ] || ui_abort
}

# ---- Packages -------------------------------------------------------------

install_dependencies() {
    if ! command -v pacman >/dev/null; then
        warn "--deps танҳо барои дистрибутивҳои бар Arch асосёфта кор мекунад." \
             "--deps пока поддерживается только в дистрибутивах на базе Arch." \
             "--deps is currently supported for Arch-based distributions only."
        exit 1
    fi
    say "Насби бастаҳои лозимӣ..." "Установка нужных пакетов..." "Installing required packages..."
    sudo pacman -S --needed \
        git i3-wm i3lock i3blocks rofi dmenu alacritty feh flameshot \
        xorg-xrandr xorg-xdpyinfo xorg-xsetroot xss-lock picom dunst \
        network-manager-applet blueman brightnessctl gtk3 python-gobject \
        pipewire wireplumber libpulse python python-pillow tk \
        xdotool xorg-xprop ffmpeg dex polkit-gnome libnotify librsvg \
        bluez-utils wireless_tools thunar pavucontrol translate-shell xclip xorg-xinput touchegg \
        gcc libglvnd mesa libx11 libxext libxrandr \
        ttf-liberation ttf-jetbrains-mono-nerd ttf-nerd-fonts-symbols noto-fonts
}

# The translator (Super+Shift+t) needs these three; install them even without
# --deps when one is missing, since a plain ./install.sh is the usual way in.
install_translate_tools() {
    local missing=() cmd
    for cmd in trans:translate-shell xclip:xclip xdotool:xdotool; do
        command -v "${cmd%%:*}" >/dev/null || missing+=("${cmd#*:}")
    done
    [ ${#missing[@]} -eq 0 ] && return 0
    if command -v pacman >/dev/null; then
        say "Насби асбобҳои тарҷума: ${missing[*]}" \
            "Установка инструментов перевода: ${missing[*]}" \
            "Installing translator tools: ${missing[*]}"
        sudo pacman -S --needed --noconfirm "${missing[@]}" ||
            warn "${missing[*]} насб нашуд; тарҷума (Super+Shift+t) кор намекунад." \
                 "Не удалось установить ${missing[*]}; перевод (Super+Shift+t) не будет работать." \
                 "Could not install ${missing[*]}; translation (Super+Shift+t) will not work."
    else
        warn "Барои тарҷума (Super+Shift+t) ${missing[*]}-ро насб кунед." \
             "Для перевода (Super+Shift+t) установите ${missing[*]}." \
             "Install ${missing[*]} for translation (Super+Shift+t)."
    fi
}

# Laptops only: touchpad settings need xinput. Gestures come from gestures.py,
# which reads libinput (libinput-tools + the input group); touchegg, whose root
# daemon (touchegg.service) must run, is its fallback.
install_touchpad_tools() {
    grep -qi touchpad /proc/bus/input/devices 2>/dev/null || return 0
    command -v pacman >/dev/null || {
        warn "Барои touchpad xorg-xinput, libinput-tools ва touchegg-ро насб кунед." \
             "Для тачпада установите xorg-xinput, libinput-tools и touchegg." \
             "Install xorg-xinput, libinput-tools and touchegg for the touchpad."
        return 0
    }
    local missing=()
    command -v xinput >/dev/null || missing+=(xorg-xinput)
    command -v libinput >/dev/null || missing+=(libinput-tools)
    command -v touchegg >/dev/null || missing+=(touchegg)
    if [ ${#missing[@]} -gt 0 ]; then
        say "Насби асбобҳои touchpad: ${missing[*]}" \
            "Установка инструментов тачпада: ${missing[*]}" \
            "Installing touchpad tools: ${missing[*]}"
        sudo pacman -S --needed --noconfirm "${missing[@]}" || {
            warn "${missing[*]} насб нашуд; ишораҳои touchpad кор намекунанд." \
                 "Не удалось установить ${missing[*]}; жесты тачпада не будут работать." \
                 "Could not install ${missing[*]}; touchpad gestures will not work."
            return 0
        }
    fi
    if ! systemctl is-active --quiet touchegg.service; then
        sudo systemctl enable --now touchegg.service ||
            warn "touchegg.service оғоз нашуд; ишораҳо кор намекунанд." \
                 "Не удалось запустить touchegg.service; жесты не будут работать." \
                 "Could not start touchegg.service; gestures will not work."
    fi
    # gestures.py reads /dev/input; the group counts from the next login.
    if ! id -nG "$USER" | grep -qw input; then
        sudo usermod -aG input "$USER" &&
            say "Шумо ба гурӯҳи input илова шудед; ишораҳои нав баъд аз login-и нав кор мекунанд." \
                "Вы добавлены в группу input; новые жесты заработают после повторного входа." \
                "You were added to the input group; the new gestures work after logging in again."
    fi
    # Apply now, without logging out: the settings and the gesture client.
    if [ -n "${DISPLAY:-}" ]; then
        "$REPO_DIR/touchpad.sh" setup
    fi
}

# ---- Files ----------------------------------------------------------------

copy_file() {
    local source=$1 target=$2
    install -Dm755 "$source" "$target"
}

copy_data_file() {
    local source=$1 target=$2
    install -Dm644 "$source" "$target"
}

install_i3() {
    say "Насби танзимоти i3..." "Установка настроек i3..." "Installing the i3 configuration..."
    mkdir -p "$CONFIG_DIR/i3"
    copy_data_file "$REPO_DIR/config" "$CONFIG_DIR/i3/config"

    local file
    for file in \
        battery-block.sh battery-block.py bluetooth-block.sh display_setup.sh fix_wallpaper.sh volume-block.sh translate.sh translate-readline.bash touchpad.sh gestures.py power-timer.sh \
        flameshot-wrapper.sh game-mode.sh keyboard-layout-block.py lid_handler.sh \
        lock_with_layout.sh notif-hook.sh set_wallpaper.sh start-battery-tracker.sh \
        wallpaper-daemon.sh wallpaper-next.sh wallpaper-picker.sh wallpaper-prev.sh \
        wallpaper-gui.py wallpaper-picker.py live-wallpaper.py help_rofi.py help_overlay.py battery-rofi.py \
        battery-tracker.py notif-center.py notif-panel.py lock-image.py; do
        [ -f "$REPO_DIR/$file" ] && copy_file "$REPO_DIR/$file" "$CONFIG_DIR/i3/$file"
    done
    # Super+Shift+t in a terminal: bash translates the typed line in place.
    BASHRC_LINE='[ -f ~/.config/i3/translate-readline.bash ] && . ~/.config/i3/translate-readline.bash'
    touch "$HOME/.bashrc"
    grep -qxF "$BASHRC_LINE" "$HOME/.bashrc" || printf '\n%s\n' "$BASHRC_LINE" >> "$HOME/.bashrc"
    # pasystray is replaced by the volume pill; hide its XDG autostart entry
    # (dex --autostart would otherwise start a second tray icon).
    mkdir -p "$CONFIG_DIR/autostart"
    printf '[Desktop Entry]\nType=Application\nName=PulseAudio System Tray\nHidden=true\n' \
        > "$CONFIG_DIR/autostart/pasystray.desktop"
    # Shared palette/icon helper imported by the Python scripts.
    copy_data_file "$REPO_DIR/i3theme.py" "$CONFIG_DIR/i3/i3theme.py"
    # Moving wallpaper (Super+F5): needs theme.py; compiled when first started.
    copy_data_file "$REPO_DIR/theme.py" "$CONFIG_DIR/i3/theme.py"
    copy_data_file "$REPO_DIR/appstyle.py" "$CONFIG_DIR/i3/appstyle.py"
    copy_data_file "$REPO_DIR/apptheme.py" "$CONFIG_DIR/i3/apptheme.py"
    copy_data_file "$REPO_DIR/loginstyle.py" "$CONFIG_DIR/i3/loginstyle.py"
    copy_data_file "$REPO_DIR/pixelart.py" "$CONFIG_DIR/i3/pixelart.py"
    local live="$HOME/.local/share/i3-live"
    cmp -s "$REPO_DIR/live/i3-live.c" "$live/i3-live.c" ||
        copy_data_file "$REPO_DIR/live/i3-live.c" "$live/i3-live.c"
    for file in "$REPO_DIR"/live/scenes/*.glsl; do
        copy_data_file "$file" "$live/scenes/${file##*/}"
    done
}

install_icons() {
    python3 "$REPO_DIR/icons/build-icons.py" "$ICON_SOURCE"
}

install_optional_configs() {
    local part source target
    for part in bar:i3blocks/config picom:picom/picom.conf rofi:rofi/config.rasi \
                dunst:dunst/dunstrc touchegg:touchegg/touchegg.conf alacritty:alacritty/alacritty.toml; do
        source="$REPO_DIR/${part#*:}" target="$CONFIG_DIR/${part#*:}"
        if want "${part%%:*}" && [ -f "$source" ]; then copy_data_file "$source" "$target"; fi
    done
}

# Departure Mono (SIL OFL), patched with Nerd Font glyphs; drawn without smoothing.
install_pixel_font() {
    local dest="$HOME/.local/share/fonts/DepartureMono" tmp
    if [ ! -f "$dest/DepartureMonoNerdFont-Regular.otf" ]; then
        say "Зеркашии шрифти пикселӣ..." "Загрузка пиксельного шрифта..." "Downloading the pixel font..."
        tmp=$(mktemp -d) || return 0
        if curl -fsSL -o "$tmp/font.zip" https://github.com/ryanoasis/nerd-fonts/releases/latest/download/DepartureMono.zip &&
           python3 -m zipfile -e "$tmp/font.zip" "$tmp/out"; then
            mkdir -p "$dest"
            install -m644 "$tmp"/out/*.otf "$tmp/out/LICENSE" "$dest/"
            fc-cache -f "$dest"
        else
            warn "Шрифти пикселӣ зеркашӣ нашуд." "Не удалось загрузить пиксельный шрифт." \
                 "Could not download the pixel font."
        fi
        case "$tmp" in /tmp/?*) rm -r -- "$tmp" ;; esac
    fi
}

install_designs() {
    local skip=() part file
    mkdir -p "$HOME/.local/share/i3-icons/styles/Pixel"
    for file in "$REPO_DIR"/icons/pixel/*.svg; do
        install -m644 "$file" "$HOME/.local/share/i3-icons/styles/Pixel/"
    done
    copy_data_file "$REPO_DIR/fontconfig/50-i3-pixel-font.conf" "$CONFIG_DIR/fontconfig/conf.d/50-i3-pixel-font.conf"
    copy_data_file "$REPO_DIR/pixelart.py" "$CONFIG_DIR/i3/pixelart.py"
    copy_file "$REPO_DIR/theme.py" "$CONFIG_DIR/i3/theme.py"
    copy_file "$REPO_DIR/theme-gui.py" "$CONFIG_DIR/i3/theme-gui.py"
    copy_data_file "$REPO_DIR/appstyle.py" "$CONFIG_DIR/i3/appstyle.py"
    # Telegram, JetBrains, Bruno, Neovim and btop (apptheme.py looks for these names).
    copy_data_file "$REPO_DIR/apptheme.py" "$CONFIG_DIR/i3/apptheme.py"
    copy_data_file "$REPO_DIR/loginstyle.py" "$CONFIG_DIR/i3/loginstyle.py"
    copy_file "$REPO_DIR/bruno-design.py" "$CONFIG_DIR/i3/bruno-design.py"
    copy_data_file "$REPO_DIR/telegram/night.tdesktop-palette" "$CONFIG_DIR/i3/telegram-night.tdesktop-palette"
    copy_data_file "$REPO_DIR/nvim/lua/plugins/i3-design.lua" "$CONFIG_DIR/i3/nvim-design.lua"
    # Designs must not repaint the configs you chose to keep.
    for part in bar:i3blocks/config picom:picom/picom.conf rofi:rofi/config.rasi \
                dunst:dunst/dunstrc alacritty:alacritty/alacritty.toml; do
        want "${part%%:*}" || skip+=("${part#*:}")
    done
    want apps || skip+=(apps)
    python3 "$CONFIG_DIR/i3/theme.py" snapshot --skip "${skip[@]}"
}

# ---- dev: short commands for projects ----------------------------------------

# Small (one Python file), so it is always installed: `dev run`, `dev db`,
# `dev push`… and `p <name>` to jump into a project. It speaks the language
# chosen above.
install_dev() {
    say "Насби фармони dev (dev help)..." "Установка команды dev (dev help)..." "Installing the dev command (dev help)..."
    copy_file "$REPO_DIR/dev/dev.py" "$HOME/.local/bin/dev"
    copy_data_file "$REPO_DIR/dev/dev.bash" "$CONFIG_DIR/dev/dev.bash"
    printf '%s\n' "$UI_LANG" > "$CONFIG_DIR/dev/lang"
    local line='[ -f ~/.config/dev/dev.bash ] && . ~/.config/dev/dev.bash'
    touch "$HOME/.bashrc"
    grep -qxF "$line" "$HOME/.bashrc" || printf '\n%s\n' "$line" >> "$HOME/.bashrc"
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) ;;
        *) grep -qF '.local/bin' "$HOME/.bashrc" ||
               printf '%s\n' 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc" ;;
    esac
}

# ---- Games ------------------------------------------------------------------

# GameMode, its power settings and light CS2 settings; game-mode.sh itself is
# always installed. What you have configured yourself is kept.
install_games() {
    local ini="$CONFIG_DIR/gamemode.ini"
    say "Насби танзимоти бозиҳо..." "Установка настроек для игр..." "Installing the game settings..."
    if ! command -v gamemoderun >/dev/null; then
        if ! command -v pacman >/dev/null || ! sudo pacman -S --needed --noconfirm gamemode; then
            warn "gamemode насб нашуд; бозиҳо бе он ҳам кор мекунанд." \
                 "Не удалось установить gamemode; игры работают и без него." \
                 "Could not install gamemode; games work without it too."
        fi
    fi
    # The group lets GameMode change the governor without a password.
    if getent group gamemode >/dev/null && ! id -nG "$USER" | grep -qw gamemode; then
        sudo usermod -aG gamemode "$USER" &&
            say "Шумо ба гурӯҳи gamemode илова шудед; баъд аз login-и нав кор мекунад." \
                "Вы добавлены в группу gamemode; заработает после повторного входа." \
                "You were added to the gamemode group; it counts after logging in again."
    fi
    [ -e "$ini" ] || copy_data_file "$REPO_DIR/games/gamemode.ini" "$ini"
    copy_file "$REPO_DIR/games/cs2-light.py" "$CONFIG_DIR/i3/games/cs2-light.py"
    copy_data_file "$REPO_DIR/games/cs2-autoexec.cfg" "$CONFIG_DIR/i3/games/cs2-autoexec.cfg"
    python3 "$CONFIG_DIR/i3/games/cs2-light.py" ||
        warn "Танзимоти CS2 иваз нашуд." "Настройки CS2 не изменены." "The CS2 settings were not changed."
}

# ---- Neovim (LazyVim IDE) -------------------------------------------------

install_nvim() {
    local dest="$CONFIG_DIR/nvim" backup pkgs=() missing=() pkg
    echo
    say "Насби Neovim (LazyVim)..." "Установка Neovim (LazyVim)..." "Installing Neovim (LazyVim)..."

    # Editor, search tools, git UI, and what Mason needs to build/fetch the
    # language servers: npm (TypeScript, ESLint…) and the .NET SDK (C#).
    for pkg in neovim:nvim git:git ripgrep:rg fd:fd lazygit:lazygit tree-sitter-cli:tree-sitter \
               unzip:unzip curl:curl gcc:gcc make:make nodejs:node npm:npm dotnet-sdk:dotnet xclip:xclip; do
        command -v "${pkg#*:}" >/dev/null || missing+=("${pkg%%:*}")
    done
    # ASP.NET Core (Web API projects) is a separate package from dotnet-sdk.
    if ! { command -v dotnet >/dev/null && dotnet --list-runtimes 2>/dev/null | grep -q Microsoft.AspNetCore.App; }; then
        missing+=(aspnet-runtime aspnet-targeting-pack)
    fi
    if [ ${#missing[@]} -gt 0 ]; then
        if command -v pacman >/dev/null; then
            say "Бастаҳо: ${missing[*]}" "Пакеты: ${missing[*]}" "Packages: ${missing[*]}"
            if ! sudo pacman -S --needed --noconfirm "${missing[@]}"; then
                # Without nvim there is nothing to set up; without the rest
                # (lazygit, a language toolchain…) only that part is missing.
                if ! command -v nvim >/dev/null; then
                    warn "Бастаҳо насб нашуданд; Neovim насб карда нашуд." \
                         "Не удалось установить пакеты; Neovim не установлен." \
                         "Could not install the packages; Neovim was not installed."
                    return 0
                fi
                warn "Баъзе бастаҳо насб нашуданд (${missing[*]}); баъдтар бо pacman насб кунед." \
                     "Некоторые пакеты не установились (${missing[*]}); установите их позже через pacman." \
                     "Some packages did not install (${missing[*]}); install them later with pacman."
            fi
        else
            warn "Ин бастаҳоро насб кунед ва install.sh --nvim-ро боз иҷро кунед: ${missing[*]}" \
                 "Установите эти пакеты и запустите install.sh --nvim снова: ${missing[*]}" \
                 "Install these packages, then run install.sh --nvim again: ${missing[*]}"
            return 0
        fi
    fi

    # Keep a config that is not ours: move it aside instead of mixing files.
    if [ -e "$dest" ] && ! grep -qs 'lazyvim.plugins.extras.lang.dotnet' "$dest/lua/config/lazy.lua"; then
        backup="$dest.bak-$(date +%Y%m%d-%H%M%S)"
        mv "$dest" "$backup"
        say "Танзимоти пешинаи Neovim нигоҳ дошта шуд: $backup" \
            "Прежние настройки Neovim сохранены: $backup" \
            "Your previous Neovim config was kept at: $backup"
    fi
    mkdir -p "$dest"
    cp -r "$REPO_DIR/nvim/init.lua" "$REPO_DIR/nvim/stylua.toml" "$REPO_DIR/nvim/.neoconf.json" \
          "$REPO_DIR/nvim/lua" "$dest/"
    [ -f "$REPO_DIR/nvim/lazy-lock.json" ] && [ ! -f "$dest/lazy-lock.json" ] &&
        cp "$REPO_DIR/nvim/lazy-lock.json" "$dest/"

    # Download the plugins, then the language servers, formatters and
    # debuggers, so the first start is ready to work.
    say "Зеркашии плагинҳо..." "Загрузка плагинов..." "Downloading plugins..."
    nvim --headless "+Lazy! sync" +qa >/dev/null 2>&1 || true
    say "Насби серверҳои забон, форматкунандаҳо ва debugger (якчанд дақиқа)..." \
        "Установка языковых серверов, форматтеров и отладчиков (несколько минут)..." \
        "Installing language servers, formatters and debuggers (a few minutes)..."
    if nvim --headless -c "luafile $REPO_DIR/nvim/scripts/install-tools.lua"; then
        say "Neovim тайёр аст. Бо фармони nvim кушоед; тугмаҳо: Super+h." \
            "Neovim готов. Запуск: nvim; горячие клавиши: Super+h." \
            "Neovim is ready. Start it with nvim; shortcuts: Super+h."
    else
        warn "Баъзе асбобҳо насб нашуданд; дар nvim :Mason-ро кушода, боз кӯшиш кунед." \
             "Некоторые инструменты не установились; откройте :Mason в nvim и повторите." \
             "Some tools did not install; open :Mason in nvim and retry them."
    fi
}

# ---- Wallpapers -----------------------------------------------------------

install_bundled_wallpapers() {
    local dest="$HOME/.local/share/i3-wallpapers" file
    mkdir -p "$dest"
    for file in "$REPO_DIR"/wallpapers/*.jpg "$REPO_DIR"/wallpapers/*.png; do
        [ -f "$file" ] && install -m644 "$file" "$dest/"
    done
    copy_data_file "$REPO_DIR/wallpapers/categories.tsv" "$dest/categories.tsv"
}

install_wallpapers() {
    local destination="$HOME/Wallpaper-Bank"
    if [ -d "$destination/.git" ]; then
        say "Wallpaper-Bank аллакай ҳаст: $destination" \
            "Wallpaper-Bank уже есть: $destination" \
            "Wallpaper-Bank already exists: $destination"
    else
        command -v git >/dev/null || {
            warn "Барои зеркашии Wallpaper-Bank git лозим аст" \
                 "Для загрузки Wallpaper-Bank нужен git" \
                 "git is required to download Wallpaper-Bank"
            return 1
        }
        git clone --depth 1 https://github.com/JaKooLit/Wallpaper-Bank.git "$destination"
    fi
}

# ---- Run ------------------------------------------------------------------

# shellcheck source=installer-ui.sh
. "$REPO_DIR/installer-ui.sh"
trap ui_restore EXIT
trap ui_abort INT

ask_language
# Ask everything first, so the rest of the install runs without stopping.
if interactive; then
    choose
else
    if [ "$INSTALL_WALLPAPERS" = ask ]; then INSTALL_WALLPAPERS=false; fi
    if [ "$INSTALL_NVIM" = ask ]; then INSTALL_NVIM=false; fi
fi
trap - INT
echo

if [ "$INSTALL_DEPS" = true ]; then install_dependencies; fi
if want translate; then install_translate_tools; fi
if want touchpad; then install_touchpad_tools; fi
install_i3
install_optional_configs
if want dev; then install_dev; fi
if want apps; then "$REPO_DIR/theme/apply-dark-theme.sh"; fi
install_bundled_wallpapers
if want pixelfont; then install_pixel_font; fi
if [ "$INSTALL_WALLPAPERS" = true ]; then
    install_wallpapers
else
    say "Wallpaper-ҳои ҳамин репо истифода мешаванд: ~/.local/share/i3-wallpapers" \
        "Используются обои из репозитория: ~/.local/share/i3-wallpapers" \
        "Using the bundled wallpapers in ~/.local/share/i3-wallpapers"
fi
if want designs; then install_designs; fi
if [ -n "$ICON_SOURCE" ]; then
    install_icons
    if want designs; then python3 "$CONFIG_DIR/i3/theme.py" snapshot --icons; fi
fi
if want designs; then
    python3 "$CONFIG_DIR/i3/theme.py" apply "${THEME:-$(cat "$CONFIG_DIR/i3/theme" 2>/dev/null || echo gruvbox)}"
fi
if want games; then install_games; fi
if [ "$INSTALL_NVIM" = true ]; then install_nvim; fi
if want login; then sudo "$REPO_DIR/login/install-login.sh"; fi

echo
say "Танзимоти i3 насб шуд: $CONFIG_DIR/i3" \
    "Настройки i3 установлены: $CONFIG_DIR/i3" \
    "Installed i3 setup to $CONFIG_DIR/i3"
say "i3-ро бо Super+Shift+c аз нав бор кунед, баъд Super+h — роҳнамои пурра." \
    "Перезагрузите i3 через Super+Shift+c, затем Super+h — полное руководство." \
    "Reload i3 with Super+Shift+c, then press Super+h for the full guide."
