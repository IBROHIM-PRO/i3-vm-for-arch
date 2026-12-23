#!/usr/bin/env python3
"""Switch the whole desktop between designs: built-in ones and your own.

    theme.py                 pick a design in rofi      (Super+F3)
    theme.py next | prev     cycle through them         (Super+Shift+F3)
    theme.py settings        edit and create designs    (Super+Ctrl+F3)
    theme.py list            show the designs
    theme.py apply NAME      apply one
    theme.py login           paint the login screen again (login/install-login.sh)
    theme.py snapshot        (install.sh) remember the freshly installed files

The files in the repository are written in Gruvbox and JetBrainsMono.
`snapshot` keeps a copy of them in ~/.local/share/i3-themes/base, and every
design is generated from that copy, so switching back and forth never loses
anything. Edit the repository and run install.sh again; edits made directly in
~/.config are overwritten by the next switch. Your own designs are JSON files
in ~/.config/i3/themes.
"""
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import appstyle
import apptheme
import loginstyle
import pixelart

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
SHARE = Path.home() / ".local/share/i3-themes"
BASE = SHARE / "base"
ICONS = Path.home() / ".local/share/i3-icons"
CURRENT = CONFIG / "i3/theme"
USER_DIR = CONFIG / "i3/themes"
PICTURE = CONFIG / "i3/current-wallpaper"
LIVE = CONFIG / "i3/live-wallpaper"         # auto | off | static | scene name
ROTATION = CONFIG / "i3/wallpaper-state"    # on | off
MEMORY = CONFIG / "i3/wallpaper-memory.json"
BASE_FONT = "JetBrainsMono Nerd Font"
SKIP = SHARE / "skip.json"      # parts install.sh was told not to touch
ICON_STYLES = ("1-Light", "2-Regular", "3-Filled", "4-Duotone", "5-Duotone Line", "Pixel")
PIXEL_FONT = "DepartureMono Nerd Font"
ICON_SIZES = (16, 20, 24, 32, 48, 64, 96, 128)

# Installed files (under ~/.config) that carry colours or layout.
FILES = [
    "i3/config", "i3/i3theme.py", "i3blocks/config", "rofi/config.rasi",
    "dunst/dunstrc", "alacritty/alacritty.toml", "picom/picom.conf",
    "i3/battery-block.py", "i3/battery-block.sh", "i3/battery-rofi.py",
    "i3/bluetooth-block.sh", "i3/volume-block.sh", "i3/translate.sh",
    "i3/power-timer.sh", "i3/keyboard-layout-block.py", "i3/help_overlay.py",
    "i3/wallpaper-picker.sh", "i3/help_rofi.py", "i3/notif-center.py",
]

KEYS = ("bg0h bg0 bg1 bg2 bg3 fg fg2 fg4 gray "
        "red green yellow blue purple aqua orange").split()


def palette(colours: str) -> dict:
    return dict(zip(KEYS, ("#" + c for c in colours.split()), strict=True))


GRUVBOX = palette("1d2021 282828 3c3836 504945 665c54 ebdbb2 d5c4a1 a89984 928374 "
                  "fb4934 b8bb26 fabd2f 83a598 d3869b 8ec07c fe8019")

# Darker Gruvbox shades used by the terminal and a few widgets.
SHADES = {"#cc241d": "red", "#98971a": "green", "#d79921": "yellow",
          "#458588": "blue", "#b16286": "purple", "#689d6a": "aqua",
          "#d65d0e": "orange", "#7c6f64": "bg3"}

# radius 8 / gaps 8+4 / border 2 / top / 0.92 is what the repository ships.
THEMES = {
    "gruvbox": dict(
        title="Gruvbox — гарм, классикӣ (аслӣ)", colours=GRUVBOX,
        live="waves", gaps_in=8, gaps_out=4, border=2, radius=8, bar="top", opacity=0.92),
    "catppuccin": dict(
        title="Catppuccin Mocha — мулоим, кунҷҳои гирд",
        colours=palette("11111b 1e1e2e 313244 45475a 585b70 cdd6f4 bac2de a6adc8 7f849c "
                        "f38ba8 a6e3a1 f9e2af 89b4fa cba6f7 94e2d5 fab387"),
        live="aurora", gaps_in=12, gaps_out=8, border=2, radius=14, bar="top", opacity=0.90),
    "nord": dict(
        title="Nord — хунук, тоза, панел дар поён",
        colours=palette("242933 2e3440 3b4252 434c5e 4c566a eceff4 e5e9f0 d8dee9 7b88a1 "
                        "bf616a a3be8c ebcb8b 88c0d0 b48ead 8fbcbb d08770"),
        live="snow", gaps_in=6, gaps_out=2, border=2, radius=4, bar="bottom", opacity=0.95),
    "tokyonight": dict(
        title="Tokyo Night — кабуди шабона",
        colours=palette("16161e 1a1b26 292e42 3b4261 545c7e c0caf5 a9b1d6 9aa5ce 737aa2 "
                        "f7768e 9ece6a e0af68 7aa2f7 bb9af7 7dcfff ff9e64"),
        live="city", gaps_in=10, gaps_out=6, border=3, radius=10, bar="top", opacity=0.90),
    "dracula": dict(
        title="Dracula — бунафш, равшанранг",
        colours=palette("21222c 282a36 343746 44475a 565970 f8f8f2 e2e2dc bfbfbf 6272a4 "
                        "ff5555 50fa7b f1fa8c bd93f9 ff79c6 8be9fd ffb86c"),
        live="synthwave", gaps_in=8, gaps_out=4, border=3, radius=12, bar="top", opacity=0.92),
    "everforest": dict(
        title="Everforest — сабзи ором, фосилаҳои калон",
        colours=palette("232a2e 2d353b 343f44 3d484d 475258 d3c6aa c5b99e 9da9a0 859289 "
                        "e67e80 a7c080 dbbc7f 7fbbb3 d699b6 83c092 e69875"),
        live="fireflies", gaps_in=16, gaps_out=12, border=2, radius=10, bar="bottom", opacity=0.94),
    "sharp": dict(
        title="Sharp — сиёҳ, бе фосила ва бе кунҷи гирд",
        colours=palette("000000 0d0d0d 1c1c1c 303030 444444 e4e4e4 cfcfcf a8a8a8 767676 "
                        "ff5f5f 87d787 ffd75f 5fafff d787ff 5fd7d7 ffaf5f"),
        live="stars", gaps_in=0, gaps_out=0, border=1, radius=0, bar="top", opacity=1.0),
    # Phosphor green on near-black. Body text is paler than the accent so that
    # long sessions stay readable; red and amber keep warnings distinct.
    "hacker": dict(
        title="Hacker — сабзи Matrix, сиёҳ, кунҷҳои тез",
        colours=palette("050805 0a0f0a 101a10 1c3320 2a4d30 b6f2c0 93d6a0 74ad80 55805e "
                        "ff4d5a 39ff7a d9f25c 22d66b 5ce0c0 4dffc3 ffb000"),
        live="matrix", gaps_in=10, gaps_out=6, border=2, radius=0, bar="top", opacity=0.90,
        font_size=11, term_size=12, icons="2-Regular",
        wallpaper=str(Path.home() / ".local/share/i3-wallpapers/hacker-matrix.jpg")),
    # 8-bit: the Sweetie 16 pixel-art palette, a pixel font without smoothing,
    # thick square frames, hard shadows, pixel icons, cursor and wallpaper.
    "pixel": dict(
        title="Pixel — услуби бозиҳои 8-бита",
        colours=palette("1a1c2c 21243a 333c57 566c86 6b819c f4f4f4 d5dde5 94b0c2 6d86a3 "
                        "e6536b a7f070 ffcd75 41a6f6 c56cc5 73eff7 ef7d57"),
        live="city", gaps_in=12, gaps_out=8, border=4, radius=0, bar="top", opacity=1.0,
        font=PIXEL_FONT, term_font=PIXEL_FONT, font_size=12, term_size=13,
        icons="Pixel", style="pixel",
        wallpaper=str(Path.home() / ".local/share/i3-wallpapers/pixel-city.png")),
}


# What a design may set besides its colours, with the values of the repository.
DEFAULTS = dict(font=BASE_FONT, font_size=10, term_font=BASE_FONT, term_size=11,
                gaps_in=8, gaps_out=4, border=2, radius=8, bar="top",
                opacity=0.92, wallpaper="", icons="4-Duotone",
                style="smooth", live="")     # live: a scene of live-wallpaper.py
LIMITS = dict(font_size=(7, 20), term_size=(7, 32), gaps_in=(0, 60),
              gaps_out=(0, 60), border=(0, 10), radius=(0, 30), opacity=(0.5, 1.0))


def clean(data: dict) -> dict:
    """A complete, safe design from whatever a JSON file contains."""
    theme = dict(DEFAULTS, title=str(data.get("title") or "Дизайни ман"))
    colours = data.get("colours") if isinstance(data.get("colours"), dict) else {}
    theme["colours"] = {
        k: v.lower() if isinstance(v := colours.get(k), str)
        and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else GRUVBOX[k] for k in KEYS}
    for key, (low, high) in LIMITS.items():
        try:
            value = type(DEFAULTS[key])(data.get(key, DEFAULTS[key]))
        except (TypeError, ValueError):
            value = DEFAULTS[key]
        theme[key] = min(high, max(low, value))
    for key in ("font", "term_font"):
        # Names go into config files: no quotes, newlines or other syntax.
        name = re.sub(r"[^\w .+-]", "", str(data.get(key) or "")).strip()
        theme[key] = name or BASE_FONT
    theme["bar"] = "bottom" if data.get("bar") == "bottom" else "top"
    theme["icons"] = data.get("icons") if data.get("icons") in ICON_STYLES else DEFAULTS["icons"]
    theme["style"] = "pixel" if data.get("style") == "pixel" else "smooth"
    theme["wallpaper"] = str(data.get("wallpaper") or "")
    theme["live"] = re.sub(r"[^\w-]", "", str(data.get("live") or ""))
    return theme


def all_themes() -> dict:
    """Built-in designs first, then your own."""
    themes = {name: dict(DEFAULTS, **theme) for name, theme in THEMES.items()}
    for path in sorted(USER_DIR.glob("*.json")):
        if path.stem in THEMES:
            continue
        try:
            themes[path.stem] = clean(json.loads(path.read_text()))
        except (OSError, ValueError, AttributeError):
            print(f"Skipped broken design: {path}", file=sys.stderr)
    return themes


def save(theme: dict) -> str:
    """Write one of your designs; returns its id."""
    theme = clean(theme)
    name = re.sub(r"[^\w]+", "-", theme["title"].lower()).strip("-") or "design"
    if name in THEMES:
        name += "-2"
    USER_DIR.mkdir(parents=True, exist_ok=True)
    (USER_DIR / f"{name}.json").write_text(
        json.dumps(theme, ensure_ascii=False, indent=2) + "\n")
    return name


def delete(name: str) -> None:
    if name not in THEMES:
        (USER_DIR / f"{name}.json").unlink(missing_ok=True)


# The status bar uses one colour per design; red is kept for warnings only.
BAR_FILES = {"i3blocks/config", "i3/battery-block.py", "i3/battery-block.sh",
             "i3/bluetooth-block.sh", "i3/volume-block.sh", "i3/translate.sh",
             "i3/power-timer.sh", "i3/keyboard-layout-block.py"}


def accent(colours: dict) -> str:
    """The design's main colour, or its text colour when that is too dark to read."""
    def light(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    low, high = sorted((light(colours["blue"]), light(colours["bg0h"])))
    return colours["blue"] if (high + 0.05) / (low + 0.05) >= 3 else colours["fg"]


def one_colour(theme: dict, mapping: dict) -> dict:
    """`mapping` for the status bar: every hue except red becomes the accent."""
    hues = ("green", "yellow", "blue", "purple", "aqua", "orange")
    return mapping | {GRUVBOX[key]: accent(theme["colours"]) for key in hues}


def colour_map(theme: dict) -> dict:
    colours = theme["colours"]
    mapping = {old: colours[key] for key, old in GRUVBOX.items()}
    # A darker shade follows its colour only when that colour was changed.
    mapping.update({old: colours[key] for old, key in SHADES.items()
                    if colours[key] != GRUVBOX[key]})
    return mapping


def recolour(text: str, mapping: dict) -> str:
    """Replace every known colour in one pass (never a colour twice)."""
    return re.sub(r"#[0-9a-fA-F]{6}",
                  lambda m: mapping.get(m.group().lower(), m.group()), text)


def layout(name: str, text: str, theme: dict) -> str:
    def sub(pattern: str, value) -> None:
        nonlocal text
        text = re.sub(pattern, lambda m: f"{m.group(1)}{value}", text, flags=re.M)

    radius = theme["radius"]
    if name == "alacritty/alacritty.toml":
        text = text.replace(f'"{BASE_FONT}"', f'"{theme["term_font"]}"')
        sub(r"^(size = )[\d.]+", float(theme["term_size"]))
    else:
        # "JetBrainsMono Nerd Font 11": keep each size's distance from 10.
        delta = theme["font_size"] - 10
        text = re.sub(rf"{BASE_FONT} (\d+)",
                      lambda m: f"{theme['font']} {int(m.group(1)) + delta}", text)
        text = text.replace(f'"{BASE_FONT}"', f'"{theme["font"]}"')

    if name == "i3/config":
        sub(r"^(gaps inner )\d+", theme["gaps_in"])
        sub(r"^(gaps outer )\d+", theme["gaps_out"])
        sub(r'^(for_window \[class="\.\*"\] border pixel )\d+', theme["border"])
        sub(r"^(\s+position )(?:top|bottom)\b", theme["bar"])
    elif name == "picom/picom.conf":
        sub(r"^(corner-radius = )\d+", radius)
        sub(r"^(inactive-opacity = )[\d.]+", theme["opacity"])
    elif name == "dunst/dunstrc":
        sub(r"^(\s*corner_radius = )\d+", radius + 4 if radius else 0)
    elif name in ("rofi/config.rasi", "i3/i3theme.py"):
        sub(r"(border-radius: )14(?=px)", radius + 6 if radius else 0)
        sub(r"(border-radius: )10(?=px)", radius + 2 if radius else 0)
    if theme["style"] == "pixel":
        text = squared(name, text)
    return text


def squared(name: str, text: str) -> str:
    """Pixel style: thick square frames and hard, unblurred shadows."""
    def sub(pattern: str, value) -> None:
        nonlocal text
        text = re.sub(pattern, lambda m: f"{m.group(1)}{value}", text, flags=re.M)

    if name == "picom/picom.conf":
        sub(r"^(shadow-radius = )\d+", 0)
        sub(r"^(shadow-offset-[xy] = )-?\d+", 6)
        sub(r"^(shadow-opacity = )[\d.]+", 0.7)
        sub(r"^(fading = )\w+", "false")
    elif name == "dunst/dunstrc":
        sub(r"^(\s*frame_width = )\d+", 4)
        sub(r"^(\s*progress_bar_corner_radius = )\d+", 0)
        sub(r"^(\s*icon_corner_radius = )\d+", 0)
    elif name in ("rofi/config.rasi", "i3/i3theme.py"):
        sub(r"(\bborder: )2(?=px)", 4)
        sub(r"(border: 0 0 0 )3(?=px)", 8)
    elif name == "i3blocks/config":
        sub(r"^(border_(?:top|left|right)=)\d+", 2)
        sub(r"^(border_bottom=)\d+", 4)
    return text


def current() -> str:
    try:
        name = CURRENT.read_text().strip()
    except OSError:
        return "gruvbox"
    return name if name in all_themes() else "gruvbox"


def skipped() -> list:
    try:
        return json.loads(SKIP.read_text())
    except (OSError, ValueError):
        return []


def snapshot(icons: bool = False, skip: list | None = None) -> None:
    SHARE.mkdir(parents=True, exist_ok=True)
    if icons:                                   # freshly built, so Gruvbox
        if (ICONS / "svg").is_dir():
            shutil.copytree(ICONS / "svg", BASE / "icons", dirs_exist_ok=True)
            (SHARE / "icons-state").write_text("")
        return
    # A repainted config must never become the base of all designs.
    installed = CONFIG / "i3/config"
    if installed.is_file() and GRUVBOX["blue"] not in installed.read_text():
        sys.exit("Not the repository's files (already repainted): run ./install.sh.")
    if skip is not None:
        SKIP.write_text(json.dumps(skip))
    for name in FILES:
        source = CONFIG / name
        if source.is_file() and name not in skipped():
            (BASE / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, BASE / name)


def recolour_icons(mapping: dict, style: str) -> None:
    """Paint the UI icons in the design's style and colours.

    "Pixel" ships with the repository; the other styles need the icon pack
    that icons/build-icons.py was given.
    """
    base, state = BASE / "icons", SHARE / "icons-state"
    styled = ICONS / "styles" / style
    if not base.is_dir() and (ICONS / "svg").is_dir() and not state.is_file():
        shutil.copytree(ICONS / "svg", base)    # the pack's icons, untouched
    source_dir = styled if styled.is_dir() else base
    if not source_dir.is_dir():
        source_dir = ICONS / "styles/Pixel"
    if not source_dir.is_dir() or not shutil.which("rsvg-convert"):
        return
    wanted = json.dumps([str(source_dir), mapping], sort_keys=True)
    if state.is_file() and state.read_text() == wanted:
        return
    for folder in ("svg", *map(str, ICON_SIZES)):
        (ICONS / folder).mkdir(parents=True, exist_ok=True)
    jobs = []
    for source in source_dir.glob("*.svg"):
        target = ICONS / "svg" / source.name
        target.write_text(recolour(source.read_text(), mapping))
        jobs += [["rsvg-convert", "-w", str(size), "-h", str(size), "-o",
                  str(ICONS / str(size) / f"{source.stem}.png"), str(target)]
                 for size in ICON_SIZES]
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda job: subprocess.run(job, check=False), jobs))
    state.write_text(wanted)


def read(path: Path) -> str:
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def set_wallpaper(path: str) -> None:
    """set_wallpaper.sh shows it on the i3 restart; rotation must not replace it."""
    if path and Path(path).is_file():
        PICTURE.write_text(path + "\n")
        ROTATION.write_text("off\n")


def follow_live(theme: dict) -> None:
    """The design brings its own moving wallpaper, unless you switched them off.
    One with only a picture stops the scene that was running."""
    if (theme["live"] or theme["wallpaper"]) and read(LIVE) != "off":
        LIVE.write_text("auto\n")
        ROTATION.write_text("off\n")


def restore_background(old: str, name: str, theme: dict) -> None:
    """Keep the background you chose; each design remembers its own.

    A design brings its picture and scene only the first time, or after they
    were changed in its settings. Applying it again leaves your choice alone.
    """
    try:
        memory = json.loads(MEMORY.read_text())
    except (OSError, ValueError):
        memory = {}
    if not isinstance(memory, dict):
        memory = {}
    own = [theme["wallpaper"], theme["live"]]
    if PICTURE.is_file():               # what is on the screen belongs to `old`
        previous = memory.get(old) or {"own": own if old == name else None}
        memory[old] = previous | {"picture": read(PICTURE), "live": read(LIVE) or "auto"}
    chosen = memory.get(name) or {}
    if chosen.get("own") != own or not Path(chosen.get("picture", "")).is_file():
        set_wallpaper(theme["wallpaper"])
        follow_live(theme)
        memory[name] = {"own": own, "picture": read(PICTURE), "live": read(LIVE) or "auto"}
    elif old != name:
        set_wallpaper(chosen["picture"])
        if read(LIVE) != "off":         # off is off in every design
            LIVE.write_text(chosen.get("live", "auto").replace("off", "auto") + "\n")
    MEMORY.write_text(json.dumps(memory, ensure_ascii=False, indent=1) + "\n")


def paint_login(theme: dict) -> None:
    """A problem with the login picture must not stop the design switch."""
    try:
        loginstyle.apply(theme, accent(theme["colours"]))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Login screen not changed: {error}", file=sys.stderr)


def apply(name: str) -> None:
    themes = all_themes()
    if name not in themes:
        sys.exit(f"Unknown design: {name}. Available: {', '.join(themes)}")
    if not (BASE / "i3/config").is_file():
        sys.exit("No base files yet: run ./install.sh first.")
    theme = themes[name]
    mapping = colour_map(theme)
    with open(SHARE / "lock", "w") as lock:     # the key may be pressed repeatedly
        fcntl.flock(lock, fcntl.LOCK_EX)
        skip = skipped()
        for file in FILES:
            source, target = BASE / file, CONFIG / file
            if source.is_file() and file not in skip:
                colours = one_colour(theme, mapping) if file in BAR_FILES else mapping
                text = recolour(source.read_text(), colours)
                target.write_text(layout(file, text, theme))
        recolour_icons(mapping, theme["icons"])
        if "apps" not in skip:
            appstyle.apply(theme, CONFIG, accent(theme["colours"]))
            apptheme.apply(theme)
        restore_background(current(), name, theme)
        CURRENT.write_text(name + "\n")
        paint_login(theme)


def reload_desktop() -> None:
    if not os.environ.get("DISPLAY"):
        return
    quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    theme = all_themes()[current()]
    cursor = pixelart.CURSOR_THEME if theme["style"] == "pixel" else "Adwaita"
    resources = f"Xcursor.theme: {cursor}\n"
    if "apps" not in skipped():
        resources += apptheme.xresources(theme)
        apptheme.refresh_open()
    if shutil.which("xrdb"):
        subprocess.run(["xrdb", "-merge"], input=resources,
                       text=True, check=False, **quiet)
        subprocess.run(["xsetroot", "-cursor_name", "left_ptr"], check=False, **quiet)
    # restart (not reload): the bar, i3blocks and picom pick up the new files.
    subprocess.run(["i3-msg", "restart"], check=False, **quiet)
    subprocess.run(["pkill", "-x", "dunst"], check=False)
    # The new one exits at once while the old one still owns the D-Bus name.
    for _ in range(40):
        if subprocess.run(["pgrep", "-x", "dunst"], check=False, **quiet).returncode:
            break
        time.sleep(0.05)
    if shutil.which("dunst"):
        subprocess.Popen(["dunst"], start_new_session=True, **quiet)


def switch(name: str) -> None:
    apply(name)
    reload_desktop()


def cycle(step: int) -> None:
    themes = all_themes()
    names = list(themes)
    name = names[(names.index(current()) + step) % len(names)]
    switch(name)
    if shutil.which("notify-send") and os.environ.get("DISPLAY"):
        time.sleep(0.6)                          # dunst has just been restarted
        subprocess.run(["notify-send", "-t", "2000", "Дизайн",
                        themes[name]["title"]], check=False)


def settings() -> None:
    os.execv(sys.executable, [sys.executable,
                              str(Path(__file__).with_name("theme-gui.py"))])


def pick() -> None:
    sys.path.insert(0, str(CONFIG / "i3"))
    from i3theme import rofi_theme

    themes = all_themes()
    names = list(themes)
    active = current()
    rows = []
    for name in names:
        colours = themes[name]["colours"]
        dots = "".join(f"<span foreground='{colours[k]}'>●</span>"
                       for k in ("red", "yellow", "green", "blue", "purple"))
        mark = "  ✓" if name == active else ""
        title = themes[name]["title"].replace("&", "&amp;").replace("<", "&lt;")
        rows.append(f"{dots}  {title}{mark}")
    rows.append("󰒓  Танзимот / дизайни нави худам")
    result = subprocess.run(
        ["rofi", "-dmenu", "-i", "-markup-rows", "-no-custom", "-format", "i",
         "-p", "󰏘  Дизайн", "-selected-row", str(names.index(active))]
        + rofi_theme(width="640px", lines=min(len(rows), 12)),
        input="\n".join(rows), capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip().isdigit():
        index = int(result.stdout)
        if index == len(names):
            settings()
        else:
            switch(names[index])


def main() -> None:
    args = sys.argv[1:]
    if not args:
        pick()
    elif args in (["next"], ["prev"]):
        cycle(1 if args == ["next"] else -1)
    elif args == ["settings"]:
        settings()
    elif args == ["list"]:
        active = current()
        for name, theme in all_themes().items():
            print(f"{'*' if name == active else ' '} {name:12} {theme['title']}")
    elif args == ["login"]:
        paint_login(all_themes()[current()])
    elif args and args[0] == "snapshot":
        # snapshot [--icons] [--skip FILE|apps ...]
        rest = args[1:]
        skip = rest[rest.index("--skip") + 1:] if "--skip" in rest else None
        snapshot(icons="--icons" in rest, skip=skip)
    elif len(args) == 2 and args[0] == "apply":
        switch(args[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
