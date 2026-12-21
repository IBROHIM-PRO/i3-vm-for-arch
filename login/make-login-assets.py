#!/usr/bin/env python3
"""Create the LightDM greeter background and default avatar.

GDM-style: flat dark background with the Arch Linux logo at the bottom, and a
round grey avatar with a white person silhouette.

Usage: make-login-assets.py OUTPUT_DIR
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

BG = (34, 34, 38)            # #222226, GNOME dark login background
AVATAR_BG = (61, 61, 64)     # #3d3d40
FG = (250, 250, 250)
LOGO_SVG = Path("/usr/share/pixmaps/archlinux-logo-text-dark.svg")  # white "arch", for dark bg


def background(out: Path, w=2560, h=1440):
    img = Image.new("RGB", (w, h), BG)
    if LOGO_SVG.is_file():
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "logo.png"
            logo_w = int(w * 0.14)
            subprocess.run(["rsvg-convert", "-w", str(logo_w), "-o", str(png),
                            str(LOGO_SVG)], check=True)
            logo = Image.open(png).convert("RGBA")
            img.paste(logo, ((w - logo.width) // 2, int(h * 0.90) - logo.height), logo)
    img.save(out)


def avatar(out: Path, size=512):
    s = 4  # supersample for smooth edges
    big = size * s
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, big - 1, big - 1), fill=AVATAR_BG)
    # head
    r = big * 0.118
    cx, cy = big / 2, big * 0.345
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=FG)
    # shoulders: rounded body, flat bottom
    bw, top, bottom = big * 0.235, big * 0.495, big * 0.775
    d.rounded_rectangle((cx - bw, top, cx + bw, bottom), radius=big * 0.13, fill=FG)
    d.rectangle((cx - bw, bottom - big * 0.06, cx + bw, bottom), fill=FG)
    img.resize((size, size), Image.LANCZOS).save(out)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    background(dest / "background.png")
    avatar(dest / "avatar.png")
    print(f"Login assets written to {dest}")


if __name__ == "__main__":
    main()
