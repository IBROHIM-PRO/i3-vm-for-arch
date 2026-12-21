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

usage() {
    cat <<'EOF'
Usage: ./install.sh [--lang tj|ru|en] [--deps] [--wallpapers | --no-wallpapers]
                    [--nvim | --no-nvim] [--icons PATH]

  --lang LANG       Language of the installer: tj (Тоҷикӣ), ru (Русский),
                    en (English). Without it the installer asks.
  --deps            Install required packages (Arch Linux only).
  --wallpapers      Clone the Wallpaper-Bank (~1.1 GB) into ~/Wallpaper-Bank
                    without asking.
  --no-wallpapers   Do not clone it and do not ask; only the three bundled
                    wallpapers are installed.
  --nvim            Install Neovim as an IDE (LazyVim: C#, TypeScript, SQL)
                    into ~/.config/nvim without asking.
  --no-nvim         Do not install Neovim and do not ask.
  --icons PATH      Build the UI icons from your copy of the Zappicon pack
                    (its SVG folder or SVG.zip) into ~/.local/share/i3-icons.

Without the wallpaper or nvim options the installer asks about each one.
The three wallpapers in wallpapers/ are always installed.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --lang)
            [ $# -ge 2 ] || { echo "--lang needs tj, ru or en" >&2; exit 2; }
            case "$2" in tj|ru|en) UI_LANG=$2 ;; *) echo "--lang: tj, ru or en" >&2; exit 2 ;; esac
            shift ;;
        --deps) INSTALL_DEPS=true ;;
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

# Yes in any of the three languages: y/yes, ҳа/бале, д/да.
is_yes() {
    case "$1" in
        [yY]|[yY][eE][sS]|[ҳҲ]|[ҳҲ][аА]|[бБ]але|[дД]|[дД][аА]) return 0 ;;
        *) return 1 ;;
    esac
}

# ask_yes_no "<question in the chosen language>": default No; no terminal = No.
ask_yes_no() {
    local answer=""
    [ -t 0 ] || return 1
    read -r -p "$1 $(tr3 "[ҳа/НЕ]" "[да/НЕТ]" "[y/N]") " answer || answer=""
    is_yes "$answer"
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
        network-manager-applet blueman brightnessctl \
        pipewire wireplumber libpulse python python-pillow tk \
        xdotool xorg-xprop ffmpeg gxkb dex polkit-gnome libnotify librsvg \
        bluez-utils wireless_tools thunar pavucontrol translate-shell xclip xorg-xinput touchegg \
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
        flameshot-wrapper.sh keyboard-layout-block.py lid_handler.sh \
        lock_with_layout.sh notif-hook.sh set_wallpaper.sh start-battery-tracker.sh \
        wallpaper-daemon.sh wallpaper-next.sh wallpaper-picker.sh wallpaper-prev.sh \
        wallpaper-gui.py help_rofi.py help_overlay.py battery-rofi.py \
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
}

install_icons() {
    python3 "$REPO_DIR/icons/build-icons.py" "$ICON_SOURCE"
}

install_optional_configs() {
    [ -f "$REPO_DIR/i3blocks/config" ] && copy_data_file "$REPO_DIR/i3blocks/config" "$CONFIG_DIR/i3blocks/config"
    [ -f "$REPO_DIR/picom/picom.conf" ] && copy_data_file "$REPO_DIR/picom/picom.conf" "$CONFIG_DIR/picom/picom.conf"
    [ -f "$REPO_DIR/rofi/config.rasi" ] && copy_data_file "$REPO_DIR/rofi/config.rasi" "$CONFIG_DIR/rofi/config.rasi"
    [ -f "$REPO_DIR/dunst/dunstrc" ] && copy_data_file "$REPO_DIR/dunst/dunstrc" "$CONFIG_DIR/dunst/dunstrc"
    [ -f "$REPO_DIR/touchegg/touchegg.conf" ] && copy_data_file "$REPO_DIR/touchegg/touchegg.conf" "$CONFIG_DIR/touchegg/touchegg.conf"
    [ -f "$REPO_DIR/alacritty/alacritty.toml" ] && copy_data_file "$REPO_DIR/alacritty/alacritty.toml" "$CONFIG_DIR/alacritty/alacritty.toml"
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

# ---- Neovim (LazyVim IDE) -------------------------------------------------

ask_nvim() {
    echo
    say "Neovim + LazyVim: IDE-и сабук дар терминал ба ҷои Rider, WebStorm ва DataGrip" \
        "Neovim + LazyVim: лёгкая IDE в терминале вместо Rider, WebStorm и DataGrip" \
        "Neovim + LazyVim: a light terminal IDE in place of Rider, WebStorm and DataGrip"
    say "(C#/.NET, JavaScript/TypeScript/React, SQL/PostgreSQL, debugger, тестҳо). ~1 GB зеркашӣ." \
        "(C#/.NET, JavaScript/TypeScript/React, SQL/PostgreSQL, отладчик, тесты). ~1 ГБ загрузки." \
        "(C#/.NET, JavaScript/TypeScript/React, SQL/PostgreSQL, debugger, tests). ~1 GB download."
    ask_yes_no "$(tr3 "Neovim-ро ҳозир насб кунам?" "Установить Neovim сейчас?" "Install Neovim now?")"
}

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
    for file in "$REPO_DIR"/wallpapers/*.jpg; do
        [ -f "$file" ] && install -m644 "$file" "$dest/"
    done
}

ask_wallpaper_bank() {
    [ -d "$HOME/Wallpaper-Bank/.git" ] && return 1   # already installed
    echo
    say "Wallpaper-Bank: ~190 wallpaper-и иловагӣ, тақрибан 1.1 GB зеркашӣ." \
        "Wallpaper-Bank: ~190 дополнительных обоев, около 1.1 ГБ загрузки." \
        "Wallpaper-Bank: ~190 extra wallpapers, about 1.1 GB to download."
    say "Бе он 3 wallpaper-и ҳамин репо истифода мешаванд." \
        "Без него используются 3 картинки из этого репозитория." \
        "Without it, the 3 wallpapers bundled with this repo are used."
    ask_yes_no "$(tr3 "Wallpaper-Bank-ро ҳозир зеркашӣ ва насб кунам?" \
                      "Скачать и установить Wallpaper-Bank сейчас?" \
                      "Download and install Wallpaper-Bank now?")"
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

ask_language
# Ask everything first, so the rest of the install runs without stopping.
if [ "$INSTALL_WALLPAPERS" = ask ]; then
    if ask_wallpaper_bank; then INSTALL_WALLPAPERS=true; else INSTALL_WALLPAPERS=false; fi
fi
if [ "$INSTALL_NVIM" = ask ]; then
    if ask_nvim; then INSTALL_NVIM=true; else INSTALL_NVIM=false; fi
fi
echo

$INSTALL_DEPS && install_dependencies
install_translate_tools
install_touchpad_tools
install_i3
install_optional_configs
install_dev
"$REPO_DIR/theme/apply-dark-theme.sh"
install_bundled_wallpapers
if [ "$INSTALL_WALLPAPERS" = true ]; then
    install_wallpapers
else
    say "Wallpaper-ҳои ҳамин репо истифода мешаванд: ~/.local/share/i3-wallpapers" \
        "Используются обои из репозитория: ~/.local/share/i3-wallpapers" \
        "Using the bundled wallpapers in ~/.local/share/i3-wallpapers"
fi
[ -n "$ICON_SOURCE" ] && install_icons
[ "$INSTALL_NVIM" = true ] && install_nvim

echo
say "Танзимоти i3 насб шуд: $CONFIG_DIR/i3" \
    "Настройки i3 установлены: $CONFIG_DIR/i3" \
    "Installed i3 setup to $CONFIG_DIR/i3"
say "i3-ро бо Super+Shift+c аз нав бор кунед, баъд Super+h — роҳнамои пурра." \
    "Перезагрузите i3 через Super+Shift+c, затем Super+h — полное руководство." \
    "Reload i3 with Super+Shift+c, then press Super+h for the full guide."
