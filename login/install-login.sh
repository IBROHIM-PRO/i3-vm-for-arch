#!/usr/bin/env bash
# Install the GDM-style LightDM greeter look. Run with sudo:
#     sudo ./login/install-login.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ASSETS=/usr/share/backgrounds/i3-login
THEME=/usr/share/themes/i3-login
CONF=/etc/lightdm/lightdm-gtk-greeter.conf

python3 "$HERE/make-login-assets.py" "$ASSETS"
chmod 755 "$ASSETS"
chmod 644 "$ASSETS"/*.png

install -Dm644 "$HERE/theme/gtk-3.0/gtk.css" "$THEME/gtk-3.0/gtk.css"

if [ -f "$CONF" ] && [ ! -f "$CONF.orig" ]; then
    cp -p "$CONF" "$CONF.orig"
    echo "Original greeter config kept at $CONF.orig"
fi
install -Dm644 "$HERE/lightdm-gtk-greeter.conf" "$CONF"

echo "Done. The new login screen appears at the next logout or reboot."
echo "To undo: sudo mv $CONF.orig $CONF"
