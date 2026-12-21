#!/usr/bin/env bash
# Install Ibrohim's i3 setup without overwriting unrelated user configuration.
set -euo pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
CONFIG_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}
INSTALL_DEPS=false
INSTALL_WALLPAPERS=ask
ICON_SOURCE=""

usage() {
    cat <<'EOF'
Usage: ./install.sh [--deps] [--wallpapers | --no-wallpapers] [--icons PATH]

  --deps            Install required packages (Arch Linux only).
  --wallpapers      Clone the Wallpaper-Bank (~1.1 GB) into ~/Wallpaper-Bank
                    without asking.
  --no-wallpapers   Do not clone it and do not ask; only the three bundled
                    wallpapers are installed.
  --icons PATH   Build the UI icons from your copy of the Zappicon pack
                 (its SVG folder or SVG.zip) into ~/.local/share/i3-icons.

Without either wallpaper option the installer asks whether to download the
Wallpaper-Bank. The three wallpapers in wallpapers/ are always installed.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --deps) INSTALL_DEPS=true ;;
        --wallpapers) INSTALL_WALLPAPERS=true ;;
        --no-wallpapers) INSTALL_WALLPAPERS=false ;;
        --icons)
            [ $# -ge 2 ] || { echo "--icons needs a path" >&2; exit 2; }
            ICON_SOURCE=$2; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

install_dependencies() {
    if ! command -v pacman >/dev/null; then
        echo "--deps is currently supported for Arch-based distributions only." >&2
        exit 1
    fi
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
    local missing=() cmd pkg
    for cmd in trans:translate-shell xclip:xclip xdotool:xdotool; do
        command -v "${cmd%%:*}" >/dev/null || missing+=("${cmd#*:}")
    done
    [ ${#missing[@]} -eq 0 ] && return 0
    if command -v pacman >/dev/null; then
        echo "Installing translator tools: ${missing[*]}"
        sudo pacman -S --needed --noconfirm "${missing[@]}" ||
            echo "Could not install ${missing[*]}; translation (Super+Shift+t) will not work." >&2
    else
        echo "Install ${missing[*]} for translation (Super+Shift+t)." >&2
    fi
}

# Laptops only: touchpad settings need xinput, gestures need touchegg, whose
# root daemon (touchegg.service) must run for the per-user client to work.
install_touchpad_tools() {
    grep -qi touchpad /proc/bus/input/devices 2>/dev/null || return 0
    command -v pacman >/dev/null || { echo "Install xorg-xinput and touchegg for the touchpad." >&2; return 0; }
    local missing=()
    command -v xinput >/dev/null || missing+=(xorg-xinput)
    command -v touchegg >/dev/null || missing+=(touchegg)
    if [ ${#missing[@]} -gt 0 ]; then
        echo "Installing touchpad tools: ${missing[*]}"
        sudo pacman -S --needed --noconfirm "${missing[@]}" ||
            { echo "Could not install ${missing[*]}; touchpad gestures will not work." >&2; return 0; }
    fi
    if ! systemctl is-active --quiet touchegg.service; then
        sudo systemctl enable --now touchegg.service ||
            echo "Could not start touchegg.service; gestures will not work." >&2
    fi
    # Apply now, without logging out: the settings and the gesture client.
    if [ -n "${DISPLAY:-}" ]; then
        "$REPO_DIR/touchpad.sh" setup
        pgrep -u "$USER" -x touchegg >/dev/null || setsid -f touchegg >/dev/null 2>&1
    fi
}

copy_file() {
    local source=$1 target=$2
    install -Dm755 "$source" "$target"
}

copy_data_file() {
    local source=$1 target=$2
    install -Dm644 "$source" "$target"
}

install_i3() {
    mkdir -p "$CONFIG_DIR/i3"
    copy_data_file "$REPO_DIR/config" "$CONFIG_DIR/i3/config"

    local file
    for file in \
        battery-block.sh battery-block.py bluetooth-block.sh display_setup.sh fix_wallpaper.sh volume-block.sh translate.sh translate-readline.bash touchpad.sh \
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

install_bundled_wallpapers() {
    local dest="$HOME/.local/share/i3-wallpapers" file
    mkdir -p "$dest"
    for file in "$REPO_DIR"/wallpapers/*.jpg; do
        [ -f "$file" ] && install -m644 "$file" "$dest/"
    done
}

ask_wallpaper_bank() {
    local answer
    [ -d "$HOME/Wallpaper-Bank/.git" ] && return 1   # already installed
    # No terminal to ask on (e.g. piped/CI): keep the small default.
    [ -t 0 ] || return 1
    echo
    echo "Wallpaper-Bank: ~190 extra wallpapers, about 1.1 GB to download."
    echo "Without it, the 3 wallpapers bundled with this repo are used."
    read -r -p "Download and install Wallpaper-Bank now? [y/N] " answer
    case "$answer" in
        [yY]|[yY][eE][sS]|[ҳҲ]а|бале|Бале) return 0 ;;
        *) return 1 ;;
    esac
}

install_wallpapers() {
    local destination="$HOME/Wallpaper-Bank"
    if [ -d "$destination/.git" ]; then
        echo "Wallpaper-Bank already exists: $destination"
    else
        command -v git >/dev/null || { echo "git is required to download Wallpaper-Bank" >&2; return 1; }
        git clone --depth 1 https://github.com/JaKooLit/Wallpaper-Bank.git "$destination"
    fi
}

$INSTALL_DEPS && install_dependencies
install_translate_tools
install_touchpad_tools
install_i3
install_optional_configs
"$REPO_DIR/theme/apply-dark-theme.sh"
install_bundled_wallpapers
if [ "$INSTALL_WALLPAPERS" = ask ]; then
    if ask_wallpaper_bank; then INSTALL_WALLPAPERS=true; else INSTALL_WALLPAPERS=false; fi
fi
if [ "$INSTALL_WALLPAPERS" = true ]; then
    install_wallpapers
else
    echo "Using the bundled wallpapers in ~/.local/share/i3-wallpapers"
fi
[ -n "$ICON_SOURCE" ] && install_icons

echo "Installed i3 setup to $CONFIG_DIR/i3"
echo "Reload i3 with Super+Shift+c, then press Super+h for the full guide."
