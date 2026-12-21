#!/usr/bin/env bash
# Install Ibrohim's i3 setup without overwriting unrelated user configuration.
set -euo pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
CONFIG_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}
INSTALL_DEPS=false
INSTALL_WALLPAPERS=false

usage() {
    cat <<'EOF'
Usage: ./install.sh [--deps] [--wallpapers]

  --deps        Install required packages (Arch Linux only).
  --wallpapers  Clone the optional Wallpaper-Bank into ~/Wallpaper-Bank.

The default installation copies the i3 configuration and helper scripts only.
EOF
}

for arg in "$@"; do
    case "$arg" in
        --deps) INSTALL_DEPS=true ;;
        --wallpapers) INSTALL_WALLPAPERS=true ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
    esac
done

install_dependencies() {
    if ! command -v pacman >/dev/null; then
        echo "--deps is currently supported for Arch-based distributions only." >&2
        exit 1
    fi
    sudo pacman -S --needed \
        i3-wm i3lock i3blocks rofi dmenu alacritty feh flameshot \
        xorg-xrandr xorg-xdpyinfo xorg-xsetroot xss-lock picom dunst \
        network-manager-applet pasystray blueman brightnessctl \
        pipewire wireplumber libpulse python python-pillow tk \
        xdotool xorg-xprop ffmpeg gxkb dex polkit-gnome libnotify \
        bluez-utils wireless_tools thunar pavucontrol \
        ttf-liberation ttf-hack-nerd ttf-nerd-fonts-symbols noto-fonts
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
        battery-block.sh battery-block.py bluetooth-block.sh display_setup.sh fix_wallpaper.sh \
        flameshot-wrapper.sh keyboard-layout-block.py lid_handler.sh \
        lock_with_layout.sh notif-hook.sh set_wallpaper.sh start-battery-tracker.sh \
        wallpaper-daemon.sh wallpaper-next.sh wallpaper-picker.sh wallpaper-prev.sh \
        wallpaper-gui.py help_rofi.py help_overlay.py battery-rofi.py \
        battery-tracker.py notif-center.py notif-panel.py; do
        [ -f "$REPO_DIR/$file" ] && copy_file "$REPO_DIR/$file" "$CONFIG_DIR/i3/$file"
    done
}

install_optional_configs() {
    [ -f "$REPO_DIR/i3blocks/config" ] && copy_data_file "$REPO_DIR/i3blocks/config" "$CONFIG_DIR/i3blocks/config"
    [ -f "$REPO_DIR/picom/picom.conf" ] && copy_data_file "$REPO_DIR/picom/picom.conf" "$CONFIG_DIR/picom/picom.conf"
    [ -f "$REPO_DIR/rofi/config.rasi" ] && copy_data_file "$REPO_DIR/rofi/config.rasi" "$CONFIG_DIR/rofi/config.rasi"
    [ -f "$REPO_DIR/dunst/dunstrc" ] && copy_data_file "$REPO_DIR/dunst/dunstrc" "$CONFIG_DIR/dunst/dunstrc"
    [ -f "$REPO_DIR/alacritty/alacritty.toml" ] && copy_data_file "$REPO_DIR/alacritty/alacritty.toml" "$CONFIG_DIR/alacritty/alacritty.toml"
}

install_wallpapers() {
    local destination="$HOME/Wallpaper-Bank"
    if [ -d "$destination/.git" ]; then
        echo "Wallpaper-Bank already exists: $destination"
    else
        git clone --depth 1 https://github.com/JaKooLit/Wallpaper-Bank.git "$destination"
    fi
}

$INSTALL_DEPS && install_dependencies
install_i3
install_optional_configs
$INSTALL_WALLPAPERS && install_wallpapers

echo "Installed i3 setup to $CONFIG_DIR/i3"
echo "Reload i3 with Super+Shift+c, then press Super+h for the full guide."
