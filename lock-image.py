#!/usr/bin/env python3
"""Render the i3lock background: the current wallpaper, blurred and dimmed,
with a lock icon, the lock time and a hint centred on every monitor.

Usage: lock-image.py OUTPUT.png   (exit status 1 if the image could not be made)
"""
import re
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from i3theme import P, icon

CURRENT_FILE = Path.home() / ".config/i3/current-wallpaper"


def monitors():
    """[(w, h, x, y)] of the active outputs."""
    out = subprocess.run(["xrandr", "--listactivemonitors"],
                         capture_output=True, text=True).stdout
    return [tuple(int(v) for v in m) for m in
            re.findall(r"(\d+)/\d+x(\d+)/\d+\+(\d+)\+(\d+)", out)]


def font_path(style="Bold"):
    for pattern in (f"JetBrainsMono Nerd Font:style={style}", "JetBrainsMono Nerd Font",
                    "DejaVu Sans:style=Bold"):
        path = subprocess.run(["fc-match", "-f", "%{file}", pattern],
                              capture_output=True, text=True).stdout.strip()
        if path:
            return path
    return None


def hex_rgb(value, alpha=255):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def cover(img, w, h):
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
    width = max(w + x for w, h, x, y in outs)
    height = max(h + y for w, h, x, y in outs)
    canvas = Image.new("RGBA", (width, height), hex_rgb(P["bg0h"]))

    try:
        wallpaper = Image.open(CURRENT_FILE.read_text().strip()).convert("RGB")
    except Exception:
        wallpaper = None

    bold, regular = font_path("Bold"), font_path("Regular")
    lock_png = icon("lock", 128)
    lock_icon = Image.open(lock_png).convert("RGBA") if lock_png else None
    # Same zone as the status-bar clock (the system clock is kept in UTC).
    now = datetime.now(ZoneInfo("Asia/Dushanbe"))

    for w, h, x, y in outs:
        if wallpaper is not None:
            # Blur a small copy (fast), then scale it up: soft and cheap.
            small = cover(wallpaper, max(1, w // 8), max(1, h // 8))
            small = small.filter(ImageFilter.GaussianBlur(6))
            bg = small.resize((w, h), Image.BILINEAR).convert("RGBA")
        else:
            bg = Image.new("RGBA", (w, h), hex_rgb(P["bg0h"]))
        bg = Image.alpha_composite(bg, Image.new("RGBA", (w, h), hex_rgb(P["bg0h"], 150)))

        draw = ImageDraw.Draw(bg)
        scale = h / 1080
        cx, cy = w // 2, int(h * 0.42)

        # Card behind the icon and text.
        card_w, card_h = int(460 * scale), int(400 * scale)
        draw.rounded_rectangle((cx - card_w // 2, cy - card_h // 2, cx + card_w // 2,
                                cy + card_h // 2), radius=int(28 * scale),
                               fill=hex_rgb(P["bg0h"], 200), outline=hex_rgb(P["bg1"]),
                               width=2)

        if lock_icon is not None:
            size = int(112 * scale)
            ic = lock_icon.resize((size, size), Image.LANCZOS)
            bg.alpha_composite(ic, (cx - size // 2, cy - card_h // 2 + int(36 * scale)))

        def text(value, size, colour, top, path):
            fnt = ImageFont.truetype(path, size) if path else ImageFont.load_default()
            draw.text((cx, top), value, font=fnt, fill=hex_rgb(colour), anchor="mt")

        # i3lock shows a still image, so show when it was locked, not a clock.
        text("Қуфл шуд", int(54 * scale), P["fg"], cy - int(22 * scale), bold)
        text(now.strftime("%H:%M  ·  %a %d %b"), int(20 * scale), P["fg4"],
             cy + int(60 * scale), regular)
        text("Барои кушодан парол ворид кунед", int(16 * scale), P["orange"],
             cy + int(120 * scale), regular)
        canvas.paste(bg, (x, y))

    canvas.convert("RGB").save(sys.argv[1], optimize=False, compress_level=1)


if __name__ == "__main__":
    main()
