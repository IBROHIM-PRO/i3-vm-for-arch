#!/bin/bash
# Скрипти насб кардани конфигурацияи i3
# Installation script for i3 configuration

echo "️ Насб кардани конфигурацияи i3..."
echo "🚀 Installing i3 configuration..."

# Тафтиши мавҷуд будани феҳрист
if [ ! -d "$HOME/.config/i3" ]; then
    echo "📁 Эҷоди феҳристи ~/.config/i3..."
    mkdir -p "$HOME/.config/i3"
fi

# Насб кардани барномаҳои лозимӣ (Arch Linux)
install_packages() {
    echo "📦 Насб кардани барномаҳои лозимӣ..."
    
    if command -v pacman &> /dev/null; then
        echo "🔧 Arch Linux/Manjaro detected..."
        sudo pacman -S --needed i3-wm i3lock i3status i3blocks dmenu rxvt-unicode \
            xorg-xrandr xorg-setxkbmap xss-lock picom dunst nm-applet pasystray \
            blueman-applet python python-pyqt5 python-pillow gxkb
    elif command -v apt &> /dev/null; then
        echo "🔧 Ubuntu/Debian detected..."
        sudo apt update
        sudo apt install -y i3 i3lock i3status i3blocks dmenu rxvt-unicode \
            x11-xserver-utils xss-lock picom dunst network-manager-gnome pasystray \
            blueman python3 python3-pyqt5 python3-pil gxkb
    else
        echo "⚠️  Системаи шумо дастгирӣ намешавад. Барномаҳоро дастӣ насб кунед."
        echo "⚠️  Your system is not supported. Please install packages manually."
    fi
}

# Нусхабардории файлҳо
copy_files() {
    echo "📋 Нусхабардории файлҳои конфигурация..."
    
    # Феҳристи ҷорӣ
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    
    # Нусхабардории конфигурация
    if [ -f "$SCRIPT_DIR/config" ]; then
        cp "$SCRIPT_DIR/config" "$HOME/.config/i3/config"
        echo "✅ config нусхабардор шуд"
    fi
    
    # Нусхабардории скриптҳо
    for script in *.sh; do
        if [ -f "$SCRIPT_DIR/$script" ]; then
            cp "$SCRIPT_DIR/$script" "$HOME/.config/i3/$script"
            chmod +x "$HOME/.config/i3/$script"
            echo "✅ $script нусхабардор шуд"
        fi
    done
    
    # Нусхабардории скриптҳои Python
    for script in *.py; do
        if [ -f "$SCRIPT_DIR/$script" ]; then
            cp "$SCRIPT_DIR/$script" "$HOME/.config/i3/$script"
            chmod +x "$HOME/.config/i3/$script"
            echo "✅ $script нусхабардор шуд"
        fi
    done
}

# Танзимоти клавиатура
setup_keyboard() {
    echo "⌨️  Танзимати клавиатура..."
    setxkbmap -layout us,ru,tj -option 'grp:alt_shift_toggle'
    echo "✅ Забонҳо насб шуданд: English, Russian, Tajik"
}

# Эҷоди феҳристҳои лозимӣ
create_directories() {
    echo "📁 Эҷоди феҳристҳои лозимӣ..."
    
    # Феҳрист барои тасвирҳо
    if [ ! -d "$HOME/Pictures/Wallpapers" ]; then
        mkdir -p "$HOME/Pictures/Wallpapers"
        echo "📁 Феҳристи тасвирҳо эҷод шуд: ~/Pictures/Wallpapers"
    fi
}

# Бозоғозии i3
restart_i3() {
    echo "🔄 Бозоғозии i3..."
    if pgrep -x "i3" > /dev/null; then
        i3-msg reload
        echo "✅ i3 бозсозӣ шуд"
        echo "🔄 Барои таъсири пурра, i3-ро бозоғоз кунед: Mod+Shift+r"
    else
        echo "ℹ️  i3 кор намекунад. Баъд аз ворид шудан иҷро кунед: i3-msg reload"
    fi
}

# Тафтиши мавҷудияти барномаҳо
check_dependencies() {
    echo "🔍 Тафтиши барномаҳои лозимӣ..."
    
    local missing=()
    
    for cmd in i3 i3lock i3status dmenu xrandr setxkbmap; do
        if ! command -v $cmd &> /dev/null; then
            missing+=($cmd)
        fi
    done
    
    if [ ${#missing[@]} -eq 0 ]; then
        echo "✅ Ҳамаи барномаҳои лозимӣ мавҷуданд"
    else
        echo "⚠️  Барномаҳои мавҷуднадошта: ${missing[*]}"
        echo "📦 Насб кардани барномаҳоро тавсия мешавад..."
        return 1
    fi
}

# Функсияи асосӣ
main() {
    echo "🎯 Шурӯъи насбкунӣ..."
    
    # Тафтиш вобастаҳо
    if ! check_dependencies; then
        read -p "📦 Барномаҳои мавҷуднадошда насб карда шаванд? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            install_packages
        fi
    fi
    
    # Эҷоди феҳристҳо
    create_directories
    
    # Нусхабардории файлҳо
    copy_files
    
    # Танзимоти клавиатура
    setup_keyboard
    
    # Бозоғозии i3
    restart_i3
    
    echo ""
    echo "🎉 Насбкунӣ ба анҷом расид!"
    echo "📚 Маълумоти бештар дар README.md"
    echo "🔑 Фармонҳои муҳим:"
    echo "   Mod+Enter     - терминал"
    echo "   Mod+d         - барномаҳо"
    echo "   Mod+l         - қулфши экрани"
    echo "   Mod+Shift+r   - бозоғозии i3"
    echo ""
    echo "🌐 Ивази забон: Alt+Shift"
    echo "🖼️ Тасвири нав: wallpaper-next.sh"
    echo "🖼️ Интихоби тасвир: wallpaper-gui.py"
}

# Иҷрои функсияи асосӣ
main "$@"
