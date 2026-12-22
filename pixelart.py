"""Pixel folder icons and mouse cursor for designs with style "pixel".
Both are drawn here as character grids, so they need no extra tools.
"""
import struct
from pathlib import Path

CURSOR_THEME = "i3-pixel"

# X = outline, o = fill, . = transparent
ARROW = """\
X...........
XX..........
XoX.........
XooX........
XoooX.......
XooooX......
XoooooX.....
XooooooX....
XoooooooX...
XooooooooX..
XoooooXXXXX.
XooXooX.....
XoX.XooX....
XX..XooX....
X....XooX...
.....XooX...
......XX....""".split()
BEAM = """\
XXX.XXX
XooXooX
.XXoXX.
..XoX..
..XoX..
..XoX..
..XoX..
..XoX..
..XoX..
..XoX..
..XoX..
..XoX..
.XXoXX.
XooXooX
XXX.XXX""".split()
HAND = """\
....XX......
...XooX.....
...XooX.....
...XooX.....
...XooXXX...
...XooXooXX.
XX.XooXooXoX
XoXXooooooooX
XooXoooooooX
.XooooooooooX
..XoooooooooX
..XooooooooX
...XoooooooX
...XooooooX
....XoooooX
....XXXXXXX""".split()

# name of the X cursor → (drawing, hotspot, other names that mean the same)
CURSORS = {
    "left_ptr": (ARROW, (0, 0), ("default", "arrow", "top_left_arrow")),
    "xterm": (BEAM, (3, 7), ("text", "ibeam")),
    "hand2": (HAND, (4, 0), ("pointer", "hand1", "pointing_hand")),
}


def _argb(colour: str) -> int:
    return 0xFF000000 | int(colour[1:], 16)


def _xcursor(rows: list, hotspot: tuple, fill: int, line: int) -> bytes:
    """One Xcursor file holding the drawing at 2x and 3x."""
    width = max(map(len, rows))
    chunks = []
    for scale in (2, 3):
        pixels = []
        for row in rows:
            out = []
            for char in row.ljust(width, "."):
                out += [{"X": line, "o": fill}.get(char, 0)] * scale
            pixels += out * scale
        w, h, nominal = width * scale, len(rows) * scale, 12 * scale
        head = struct.pack("<9I", 36, 0xFFFD0002, nominal, 1, w, h,
                           hotspot[0] * scale, hotspot[1] * scale, 0)
        chunks.append((nominal, head + struct.pack(f"<{len(pixels)}I", *pixels)))
    position = 16 + 12 * len(chunks)
    toc = b""
    for nominal, data in chunks:
        toc += struct.pack("<3I", 0xFFFD0002, nominal, position)
        position += len(data)
    return (b"Xcur" + struct.pack("<3I", 16, 0x10000, len(chunks)) + toc
            + b"".join(data for _, data in chunks))


def write_cursors(colours: dict) -> None:
    root = Path.home() / ".icons" / CURSOR_THEME
    folder = root / "cursors"
    folder.mkdir(parents=True, exist_ok=True)
    for name, (rows, hotspot, aliases) in CURSORS.items():
        data = _xcursor(rows, hotspot, _argb(colours["fg"]), _argb(colours["bg0h"]))
        for target in (name, *aliases):
            (folder / target).write_bytes(data)
    (root / "index.theme").write_text(
        "[Icon Theme]\nName=i3 pixel cursor\nInherits=Adwaita\n")


def folder_svg(colours: dict, emblem: bool) -> str:
    """A folder on a 16x16 grid; only whole squares, no curves."""
    def rect(x, y, w, h, colour):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}"/>'

    line, tab, fill = colours["bg0h"], colours["orange"], colours["yellow"]
    parts = [rect(1, 2, 6, 3, line), rect(2, 3, 4, 2, tab),
             rect(1, 4, 14, 10, line), rect(2, 5, 12, 8, tab),
             rect(2, 7, 12, 6, fill)]
    if emblem:
        parts += [rect(6, 9, 4, 1, line), rect(7, 10, 2, 2, line)]
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" '
            'viewBox="0 0 16 16" shape-rendering="crispEdges">' + "".join(parts) + "</svg>")
