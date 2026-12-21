#!/usr/bin/env python3
"""Generate the three bundled Gruvbox wallpapers (original artwork, free to share).

Usage: wallpapers/generate.py [OUTPUT_DIR]   (default: this folder)
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 2560, 1440


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def vertical_gradient(top, bottom):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line((0, y, W, y), fill=lerp(top, bottom, y / (H - 1)))
    return img


def ridge(rng, base, amp, roughness):
    """Mountain silhouette: sum of a few sines plus small noise."""
    waves = [(rng.uniform(0.6, 3.2), rng.uniform(0, math.tau), rng.uniform(0.3, 1.0))
             for _ in range(5)]
    pts = []
    for x in range(0, W + 8, 8):
        u = x / W
        y = sum(a * math.sin(f * math.tau * u + p) for f, p, a in waves)
        pts.append((x, base - amp * y / 2.5 + rng.uniform(-roughness, roughness)))
    return pts + [(W, H), (0, H)]


def mountains(out):
    rng = random.Random(7)
    img = vertical_gradient(rgb("#3c3836"), rgb("#d65d0e"))
    d = ImageDraw.Draw(img, "RGBA")
    # sun with soft glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = int(W * 0.68), int(H * 0.52)
    for r, a in ((420, 40), (300, 60), (200, 90)):
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb("#fabd2f") + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    img.paste(glow, (0, 0), glow)
    d.ellipse((cx - 130, cy - 130, cx + 130, cy + 130), fill=rgb("#fabd2f"))
    layers = ["#7c6f64", "#665c54", "#504945", "#3c3836", "#282828", "#1d2021"]
    for i, colour in enumerate(layers):
        base = H * (0.55 + i * 0.08)
        d.polygon(ridge(rng, base, 160 - i * 18, 6), fill=rgb(colour))
    img.save(out, quality=90)


def waves(out):
    img = vertical_gradient(rgb("#1d2021"), rgb("#282828"))
    d = ImageDraw.Draw(img)
    colours = ["#458588", "#689d6a", "#98971a", "#d79921", "#d65d0e", "#cc241d", "#b16286"]
    for i, colour in enumerate(colours):
        base = H * 0.30 + i * H * 0.085
        amp = 90 - i * 6
        phase = i * 0.7
        pts = [(x, base + amp * math.sin(x / W * math.tau * 1.3 + phase)
                + 30 * math.sin(x / W * math.tau * 3.1 + phase * 2))
               for x in range(0, W + 8, 8)]
        d.polygon(pts + [(W, H), (0, H)], fill=lerp(rgb(colour), rgb("#1d2021"), 0.15))
    img.save(out, quality=90)


def aurora(out):
    rng = random.Random(3)
    img = vertical_gradient(rgb("#1d2021"), rgb("#282828"))
    # stars
    d = ImageDraw.Draw(img)
    for _ in range(450):
        x, y = rng.randrange(W), rng.randrange(int(H * 0.75))
        c = lerp(rgb("#ebdbb2"), rgb("#1d2021"), rng.uniform(0.2, 0.8))
        r = rng.choice((1, 1, 1, 2))
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    # aurora ribbons
    ribbons = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ribbons)
    for colour, base, amp, phase in (("#8ec07c", 0.36, 120, 0.0), ("#83a598", 0.44, 90, 1.3),
                                     ("#d3869b", 0.30, 70, 2.1)):
        for k in range(26):
            y0 = H * base + k * 6
            pts = [(x, y0 + amp * math.sin(x / W * math.tau * 0.9 + phase))
                   for x in range(0, W + 16, 16)]
            rd.line(pts, fill=rgb(colour) + (max(0, 120 - k * 4),), width=12)
    ribbons = ribbons.filter(ImageFilter.GaussianBlur(22))
    img.paste(ribbons, (0, 0), ribbons)
    # horizon hills
    d = ImageDraw.Draw(img)
    d.polygon(ridge(rng, H * 0.86, 70, 3), fill=rgb("#1d2021"))
    img.save(out, quality=90)


def main():
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    dest.mkdir(parents=True, exist_ok=True)
    mountains(dest / "gruvbox-mountains.jpg")
    waves(dest / "gruvbox-waves.jpg")
    aurora(dest / "gruvbox-aurora.jpg")
    print(f"Wallpapers written to {dest}")


if __name__ == "__main__":
    main()
