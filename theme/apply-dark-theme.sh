#!/usr/bin/env bash
# Make the whole desktop dark: GTK 3/4 apps (Thunar, Pavucontrol, Blueman,
# file dialogs), libadwaita apps, Chrome/Electron (via the portal's
# color-scheme) and Qt apps (via Qt's GTK3 platform theme).
set -euo pipefail

CONFIG_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}

mkdir -p "$CONFIG_DIR/gtk-3.0" "$CONFIG_DIR/gtk-4.0"
cat > "$CONFIG_DIR/gtk-3.0/settings.ini" <<'INI'
[Settings]
# "Adwaita-dark" no longer exists in GTK 3.24.5x (it silently falls back to
# light Adwaita); the dark variant is selected with prefer-dark instead.
gtk-theme-name=Adwaita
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
# GTK >= 4.20 uses gtk-interface-color-scheme; prefer-dark is for older GTK 4.
gtk-interface-color-scheme=dark
gtk-application-prefer-dark-theme=1
gtk-icon-theme-name=Adwaita
gtk-cursor-theme-name=Adwaita
gtk-font-name=Noto Sans 10
INI

# GTK 4 / libadwaita and the xdg-desktop-portal colour scheme (Chrome, Electron).
if command -v gsettings >/dev/null; then
    gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' || true
    gsettings set org.gnome.desktop.interface gtk-theme 'Adwaita' || true
fi

# Qt 5/6 apps take their palette from the GTK theme. ~/.xprofile is read by
# LightDM at login, so this applies from the next login on.
# The second line also passes it to D-Bus/systemd-activated apps.
XPROFILE="$HOME/.xprofile"
touch "$XPROFILE"
for LINE in 'export QT_QPA_PLATFORMTHEME=gtk3' \
            'dbus-update-activation-environment --systemd QT_QPA_PLATFORMTHEME 2>/dev/null || true'; do
    grep -qxF "$LINE" "$XPROFILE" || printf '%s\n' "$LINE" >> "$XPROFILE"
done

echo "Dark theme applied: GTK apps opened from now on are dark; Qt apps after the next login."
