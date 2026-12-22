#!/usr/bin/env python3
"""Build the recoloured icon set used by the i3 helpers.

The source icons (the Zappicon pack) are a commercial asset and are not part of
this repository. Point this script at your own copy:

    ./icons/build-icons.py ~/path/to/Zappicon/SVG        # folder, or
    ./icons/build-icons.py ~/path/to/H173.../SVG.zip     # the zip itself

Output: ~/.local/share/i3-icons/{svg,16,20,24,32,48,64,96,128}/<key>.{svg,png}
Requires rsvg-convert (librsvg).
"""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from i3theme import ICON_DIR, PALETTE  # noqa: E402

STYLE = "4-Duotone"
SOURCE_COLOUR = "#353566"
STYLES = ("1-Light", "2-Regular", "3-Filled", "4-Duotone", "5-Duotone Line")
SIZES = (16, 20, 24, 32, 48, 64, 96, 128)


def manifest():
    for line in (HERE / "manifest.tsv").read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            key, source, colour = line.split()
            yield key, source, PALETTE[colour]


def index_sources(root: Path, style: str = STYLE):
    found = {}
    for svg in root.rglob(f"{style}/*.svg"):
        found.setdefault(svg.stem, svg)
    return found


def build(root: Path, dest: Path):
    if not shutil.which("rsvg-convert"):
        sys.exit("rsvg-convert not found: sudo pacman -S librsvg")
    sources = index_sources(root)
    if not sources:
        sys.exit(f"No '{STYLE}' SVG icons found under {root}")
    (dest / "svg").mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        (dest / str(size)).mkdir(parents=True, exist_ok=True)

    missing = []
    built = 0
    for key, source, colour in manifest():
        svg_path = sources.get(source)
        if svg_path is None:
            missing.append(source)
            continue
        svg = svg_path.read_text().replace(SOURCE_COLOUR, colour)
        out_svg = dest / "svg" / f"{key}.svg"
        out_svg.write_text(svg)
        for size in SIZES:
            subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size),
                            "-o", str(dest / str(size) / f"{key}.png"),
                            str(out_svg)], check=True)
        built += 1
    # Every style, in Gruvbox: theme.py takes the one a design asks for.
    for style in STYLES:
        styled = index_sources(root, style)
        out = dest / "styles" / style
        for key, source, colour in manifest():
            if source in styled:
                out.mkdir(parents=True, exist_ok=True)
                (out / f"{key}.svg").write_text(
                    styled[source].read_text().replace(SOURCE_COLOUR, colour))
    print(f"Built {built} icons in {dest}")
    if missing:
        print("Not found in the pack:", ", ".join(missing), file=sys.stderr)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).expanduser()
    dest = Path(sys.argv[2]).expanduser() if len(sys.argv) > 2 else ICON_DIR
    if src.is_file() and zipfile.is_zipfile(src):
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(src) as archive:
                members = [m for m in archive.namelist()
                           if m.endswith(".svg") and any(f"/{s}/" in m for s in STYLES)]
                archive.extractall(tmp, members)
            build(Path(tmp), dest)
    elif src.is_dir():
        build(src, dest)
    else:
        sys.exit(f"Not a folder or zip: {src}")


if __name__ == "__main__":
    main()
