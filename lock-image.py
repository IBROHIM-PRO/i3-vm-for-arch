#!/usr/bin/env python3
"""Render the i3lock background: just the current wallpaper, scaled to fill
every monitor (no text, no card).

Usage: lock-image.py OUTPUT.png   (exit status 1 if the image could not be made)
"""
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

CURRENT_FILE = Path.home() / ".config/i3/current-wallpaper"
FALLBACK = (29, 32, 33)  # #1d2021


def monitors():
    """[(w, h, x, y)] of the active outputs."""
    out = subprocess.run(["xrandr", "--listactivemonitors"],
                         capture_output=True, text=True).stdout
    return [tuple(int(v) for v in m) for m in
            re.findall(r"(\d+)/\d+x(\d+)/\d+\+(\d+)\+(\d+)", out)]


def cover(img, w, h):
    """Scale and centre-crop like feh --bg-fill."""
    scale = max(w / img.width, h / img.height)
    img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))),
                     Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    outs = monitors()
    if not outs:
        sys.exit(1)
    try:
        wallpaper = Image.open(CURRENT_FILE.read_text().strip()).convert("RGB")
    except Exception:
        sys.exit(1)  # lock_with_layout.sh then falls back to a plain colour

    width = max(w + x for w, h, x, y in outs)
    height = max(h + y for w, h, x, y in outs)
    canvas = Image.new("RGB", (width, height), FALLBACK)
    for w, h, x, y in outs:
        canvas.paste(cover(wallpaper, w, h), (x, y))
    canvas.save(sys.argv[1], optimize=False, compress_level=1)


if __name__ == "__main__":
    main()
