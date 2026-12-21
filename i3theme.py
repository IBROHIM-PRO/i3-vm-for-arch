"""Shared look for the i3 helper scripts: one palette, one font, one icon set.

Every helper (rofi modals, notification panel, wallpaper picker, lock screen)
imports this module so the whole desktop stays visually consistent. Icons are
optional: build them with icons/build-icons.py; without them the helpers fall
back to Nerd Font glyphs.
"""
from pathlib import Path

# Gruvbox Dark (hard contrast)
PALETTE = {
    "bg0h": "#1d2021", "bg0": "#282828", "bg1": "#3c3836", "bg2": "#504945",
    "bg3": "#665c54", "fg": "#ebdbb2", "fg2": "#d5c4a1", "fg4": "#a89984",
    "gray": "#928374", "red": "#fb4934", "green": "#b8bb26",
    "yellow": "#fabd2f", "blue": "#83a598", "purple": "#d3869b",
    "aqua": "#8ec07c", "orange": "#fe8019",
}
P = PALETTE

ACCENT = P["blue"]          # focus, selection, frames
SURFACE = P["bg0h"]         # window background
CARD = P["bg0"]             # raised cards / rows
CARD_HOVER = P["bg1"]
BORDER = P["bg1"]

FONT_FAMILY = "JetBrainsMono Nerd Font"
FONT_FALLBACK = "Hack Nerd Font"

ICON_DIR = Path.home() / ".local/share/i3-icons"
ICON_SIZES = (16, 20, 24, 32, 48, 64, 96, 128)


def icon(key: str, size: int = 48) -> str:
    """Path of a built PNG icon (nearest size at or above `size`), or ""."""
    for candidate in [s for s in ICON_SIZES if s >= size] + [ICON_SIZES[-1]]:
        path = ICON_DIR / str(candidate) / f"{key}.png"
        if path.is_file():
            return str(path)
    return ""


def icon_svg(key: str) -> str:
    path = ICON_DIR / "svg" / f"{key}.svg"
    return str(path) if path.is_file() else ""


def rofi_icon(key: str) -> str:
    """Suffix that gives a rofi -dmenu row an icon (empty if not built)."""
    path = icon_svg(key) or icon(key, 64)
    return f"\0icon\x1f{path}" if path else ""


def font(size: int, *styles: str):
    """Tk font tuple using the first installed Nerd Font."""
    return (_tk_family(), size, *styles)


_FAMILY = None


def _tk_family() -> str:
    global _FAMILY
    if _FAMILY is None:
        try:
            import tkinter.font as tkfont
            families = set(tkfont.families())
        except Exception:
            families = set()
        _FAMILY = next((f for f in (FONT_FAMILY, FONT_FALLBACK)
                        if f in families), FONT_FALLBACK)
    return _FAMILY


def rofi_theme(width: str = "52%", accent: str = ACCENT, lines: int = 12,
               columns: int = 1, icon_size: str = "1.6em",
               inputbar: bool = True) -> list:
    """Common -theme-str arguments for the dmenu-style modals."""
    t = [
        f"window {{ width: {width}; border: 2px; border-radius: 14px; "
        f"border-color: {accent}; background-color: {P['bg0h']}; padding: 0; }}",
        "mainbox { padding: 14px; spacing: 10px; background-color: transparent; }",
        f"listview {{ columns: {columns}; lines: {lines}; spacing: 4px; "
        "fixed-height: false; scrollbar: false; border: 0; }",
        "element { padding: 8px 12px; spacing: 12px; border-radius: 10px; "
        "orientation: horizontal; children: [ element-icon, element-text ]; }",
        f"element-icon {{ size: {icon_size}; vertical-align: 0.5; }}",
        "element-text { vertical-align: 0.5; }",
        f"element normal.normal, element alternate.normal {{ background-color: transparent; text-color: {P['fg']}; }}",
        f"element selected.normal {{ background-color: {P['bg1']}; text-color: {P['fg']}; "
        f"border: 0 0 0 3px; border-color: {accent}; }}",
    ]
    if inputbar:
        t.append(f"inputbar {{ background-color: {P['bg0']}; border-radius: 10px; "
                 "padding: 10px 14px; spacing: 10px; children: [ prompt, entry ]; }")
        t.append(f"prompt {{ text-color: {accent}; }}")
        t.append(f"entry {{ placeholder: \"Search…\"; placeholder-color: {P['gray']}; }}")
    else:
        t.append("inputbar { enabled: false; }")
    # -normal-window: rofi then does not grab the keyboard, so i3 shortcuts
    # such as Print (Flameshot) still work while a modal is open. i3 floats
    # and centres it (for_window [class="Rofi"] in the i3 config).
    args = ["-normal-window"]
    for item in t:
        args += ["-theme-str", item]
    return args
