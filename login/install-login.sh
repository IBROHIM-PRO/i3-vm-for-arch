#!/usr/bin/env bash
# Make the LightDM login screen follow the desktop design. Run once with sudo:
#     sudo ./login/install-login.sh          (after ./install.sh)
# Later design switches (Super+F3) repaint it without a password: only the
# stylesheet and two pictures in /var/lib/i3-login belong to you, the greeter's
# configuration stays owned by root.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi
OWNER=${SUDO_USER:-${1:-}}
if [ -z "$OWNER" ] || [ "$OWNER" = root ] || ! id -u "$OWNER" >/dev/null 2>&1; then
    echo "Whose design? Run it with sudo from your account, or: $0 USER" >&2
    exit 1
fi
command -v lightdm-gtk-greeter >/dev/null || {
    echo "lightdm-gtk-greeter is missing: sudo pacman -S lightdm lightdm-gtk-greeter" >&2
    exit 1
}

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
OWNER_HOME=$(getent passwd "$OWNER" | cut -d: -f6)
LOGIN=/var/lib/i3-login
CONF=/etc/lightdm/lightdm-gtk-greeter.conf
ENGINE="$OWNER_HOME/.config/i3/theme.py"
[ -f "${ENGINE%/*}/loginstyle.py" ] || { echo "Run ./install.sh first (with the designs)." >&2; exit 1; }

install -d -m755 -o "$OWNER" -g "$(id -gn "$OWNER")" "$LOGIN"

# The greeter cannot read your home folder, so the pixel font is shared.
FONT="$OWNER_HOME/.local/share/fonts/DepartureMono/DepartureMonoNerdFont-Regular.otf"
if [ -f "$FONT" ]; then
    install -Dm644 "$FONT" /usr/share/fonts/i3-login/DepartureMonoNerdFont-Regular.otf
    install -Dm644 "$HERE/../fontconfig/50-i3-pixel-font.conf" /etc/fonts/conf.d/50-i3-pixel-font.conf
    fc-cache /usr/share/fonts/i3-login
fi

# Paint first (as you, not as root), so the greeter never starts without it.
runuser -u "$OWNER" -- env HOME="$OWNER_HOME" DISPLAY="${DISPLAY:-}" \
    XAUTHORITY="${XAUTHORITY:-$OWNER_HOME/.Xauthority}" PYTHONDONTWRITEBYTECODE=1 \
    python3 "$ENGINE" login
for file in gtk.css background.png avatar.png; do
    [ -s "$LOGIN/$file" ] || { echo "$LOGIN/$file was not made; nothing changed." >&2; exit 1; }
done

install -Dm644 "$HERE/theme/gtk-3.0/gtk.css" /usr/share/themes/i3-login/gtk-3.0/gtk.css
if [ -f "$CONF" ] && [ ! -f "$CONF.orig" ]; then
    cp -p "$CONF" "$CONF.orig"
    echo "Original greeter config kept at $CONF.orig"
fi
install -Dm644 "$HERE/lightdm-gtk-greeter.conf" "$CONF"

echo "Done. The new login screen appears at the next logout or reboot."
echo "To undo: sudo mv $CONF.orig $CONF"
