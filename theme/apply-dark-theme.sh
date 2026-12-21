#!/usr/bin/env bash
# Make the whole desktop dark: GTK 3/4 apps (Thunar, Pavucontrol, Blueman,
# file dialogs), libadwaita apps, Chrome/Electron (via the portal's
# color-scheme) and Qt apps (via Qt's GTK3 platform theme).
set -euo pipefail

CONFIG_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}

mkdir -p "$CONFIG_DIR/gtk-3.0" "$CONFIG_DIR/gtk-4.0"
cat > "$CONFIG_DIR/gtk-3.0/settings.ini" <<'INI'
[Settings]
gtk-theme-name=Adwaita-dark
gtk-application-prefer-dark-theme=1
gtk-icon-theme-name=Adwaita
gtk-cursor-theme-name=Adwaita
gtk-font-name=Noto Sans 10
gtk-xft-antialias=1
gtk-xft-hinting=1
gtk-xft-hintstyle=hintslight
gtk-xft-rgba=rgb
INI
cat > "$CONFIG_DIR/gtk-4.0/settings.ini" <<'INI'
[Settings]
gtk-application-prefer-dark-theme=1
gtk-icon-theme-name=Adwaita
gtk-cursor-theme-name=Adwaita
gtk-font-name=Noto Sans 10
INI

# GTK 4 / libadwaita and the xdg-desktop-portal colour scheme (Chrome, Electron).
if command -v gsettings >/dev/null; then
    gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' || true
    gsettings set org.gnome.desktop.interface gtk-theme 'Adwaita-dark' || true
fi

# Qt 5/6 apps take their palette from the GTK theme. ~/.xprofile is read by
# LightDM at login, so this applies from the next login on.
# GTK 4 apps such as Pavucontrol ignore gtk-theme-name on X11, so GTK_THEME
# forces the dark Adwaita variant for GTK 3 and 4 alike. The last line passes
# both variables to D-Bus/systemd-activated apps as well.
XPROFILE="$HOME/.xprofile"
touch "$XPROFILE"
for LINE in 'export QT_QPA_PLATFORMTHEME=gtk3' \
            'export GTK_THEME=Adwaita:dark' \
            'dbus-update-activation-environment --systemd GTK_THEME QT_QPA_PLATFORMTHEME 2>/dev/null || true'; do
    grep -qxF "$LINE" "$XPROFILE" || printf '%s\n' "$LINE" >> "$XPROFILE"
done

echo "Dark theme applied; apps started after the next login are all dark."
