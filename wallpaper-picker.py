#!/usr/bin/env python3
"""Wallpaper picker in rofi (Super+Shift+w): pictures and moving wallpapers,
with filter buttons on top.

Buttons: click, or Ctrl+→ / Ctrl+← / Ctrl+Tab. Typing searches in the open group.
Dark and light are measured from the picture. The other groups come from
categories.tsv (next to the pictures); a picture that is not listed there is
grouped by words in its file or folder name.
"""
import hashlib
import importlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
live = importlib.import_module("live-wallpaper")

HOME = Path.home()
CONFIG = live.CONFIG
BUNDLED = HOME / ".local/share/i3-wallpapers"
FOLDERS = (HOME / "Wallpaper-Bank/wallpapers", BUNDLED)
TYPES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
CURRENT, ROTATION = CONFIG / "current-wallpaper", CONFIG / "wallpaper-state"
DAEMON_PID = CONFIG / "wallpaper-daemon.pid"
THUMBS = HOME / ".cache/wallpaper-thumbs"
BRIGHTNESS = THUMBS / "brightness.json"
LISTS = Path(os.environ.get("XDG_RUNTIME_DIR") or HOME / ".cache") / "i3-wallpaper-picker"
SIZE = (320, 200)
LIGHT = 90                                  # mean brightness (0-255) of a light picture

# group → button. The order is the order of the buttons.
tr = live.tr
TABS = {
    "all": "󰋁 " + tr("Ҳама", "Все", "All"),
    "live": tr("Ҳаракаткунанда", "Движущиеся", "Moving"),
    "dark": "󰖔 " + tr("Торик", "Тёмные", "Dark"),
    "light": "󰖙 " + tr("Равшан", "Светлые", "Light"),
    "anime": "󰄛 " + tr("Аниме", "Аниме", "Anime"),
    "nature": "󰌪 " + tr("Табиат", "Природа", "Nature"),
    "city": "󰅆 " + tr("Шаҳр", "Город", "City"),
    "space": "󰑣 " + tr("Кайҳон", "Космос", "Space"),
    "tech": "󰍹 " + tr("Техно", "Техно", "Tech"),
}
WORDS = {"anime": "anime manga lofi chan waifu", "space": "space galaxy planet nebula star stars",
         "nature": "nature forest mountain lake river sea beach flower garden sunset sunrise tree snow",
         "city": "city street buildings tokyo town road urban",
         "tech": "room computer desktop programmer code coder linux hacker game retro tech"}
SCENES = {"city": "city", "stars": "space", "snow": "nature", "aurora": "nature",
          "fireflies": "nature", "matrix": "tech"}


def pictures() -> list:
    return sorted(p for folder in FOLDERS if folder.is_dir()
                  for p in folder.rglob("*") if p.suffix.lower() in TYPES)


def groups(path: Path, listed: dict) -> set:
    if path.name in listed:
        return listed[path.name]
    words = set(re.findall(r"[a-z]+", f"{path.parent.name} {path.stem}".lower()))
    return {group for group, keys in WORDS.items() if words & set(keys.split())}


def read_categories() -> dict:
    try:
        lines = (BUNDLED / "categories.tsv").read_text().splitlines()
    except OSError:
        return {}
    pairs = (line.split("\t") for line in lines if "\t" in line and line[0] != "#")
    return {pair[0]: set(pair[1].split()) for pair in pairs}


def thumbnail(path: Path) -> Path:
    target = THUMBS / f"{path.stem}.png"
    if not target.is_file() or target.stat().st_mtime < path.stat().st_mtime:
        from PIL import Image, ImageOps
        try:
            with Image.open(path) as image:
                ImageOps.fit(image.convert("RGB"), SIZE).save(target)
        except (OSError, ValueError):
            return path
    return target


def brightness(items: list) -> dict:
    """picture → mean brightness, measured once per thumbnail."""
    try:
        known = json.loads(BRIGHTNESS.read_text())
    except (OSError, ValueError):
        known = {}
    result, fresh = {}, {}
    for path, thumb in items:
        key = f"{path}:{thumb.stat().st_mtime_ns}"
        if key not in known:
            from PIL import Image, ImageStat
            try:
                with Image.open(thumb) as image:
                    known[key] = round(ImageStat.Stat(image.convert("L")).mean[0])
            except (OSError, ValueError):
                known[key] = 0
        result[path] = fresh[key] = known[key]
    BRIGHTNESS.write_text(json.dumps(fresh))
    return result


def scene_thumbnail(name: str, source: Path, colours: list) -> str:
    """One frame of a scene in the colours of the design, with a play mark."""
    mark = hashlib.sha1((source.read_text() + "".join(colours)).encode()).hexdigest()[:12]
    target = THUMBS / f"live-{name}-{mark}.png"
    if target.is_file():
        return str(target)
    from PIL import Image, ImageDraw
    shot = target.with_suffix(".ppm")
    result = subprocess.run([str(live.BINARY), "--shot", "1280", "800", "130", str(shot),
                             str(source), str(live.GLYPHS), *colours],
                            capture_output=True, check=False)
    if result.returncode:
        return live_icon()
    with Image.open(shot) as image:
        image = image.convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)
    shot.unlink()
    draw = ImageDraw.Draw(image)
    draw.rectangle((276, 156, 311, 191), fill=colours[0], outline=colours[5], width=2)
    draw.polygon(((288, 164), (288, 183), (303, 173)), fill=colours[5])
    for old in THUMBS.glob(f"live-{name}-{'?' * 12}.png"):      # other colours
        old.unlink(missing_ok=True)
    image.save(target)
    return str(target)


def live_icon() -> str:
    return str(HOME / ".local/share/i3-icons/svg/images.svg")


def rotating() -> bool:
    try:
        # After a reboot the number may belong to another program.
        return b"wallpaper-daemon" in Path(
            f"/proc/{int(DAEMON_PID.read_text())}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


def row(text: str, icon: str, info: str) -> str:
    text = re.sub(r"[\0\x1f\n]", " ", text)
    return f"{text}\0icon\x1f{icon}\x1finfo\x1f{info}"


def write_lists() -> None:
    THUMBS.mkdir(parents=True, exist_ok=True)
    LISTS.mkdir(parents=True, exist_ok=True)
    rows = {group: [] for group in TABS}
    active = {group: [] for group in TABS}

    def add(names, line, is_current=False):
        for group in names:
            if is_current:
                active[group].append(str(len(rows[group])))
            rows[group].append(line)

    icons = HOME / ".local/share/i3-icons/svg"
    add(["all"], row("⏹ " + tr("Ивази худкорро қатъ кун", "Остановить смену", "Stop slideshow")
                     if rotating() else "▶ " + tr("Ивази худкор", "Автосмена", "Slideshow"),
                     str(icons / "shuffle.svg"), "rotate"))

    design = live.designs.all_themes()[live.designs.current()]
    colours = [design["colours"][key] for key in live.designs.KEYS]
    scenes, running = live.scenes(), live.wanted()
    if scenes and live.build():
        live.make_glyphs()
        with ThreadPoolExecutor(4) as pool:
            thumbs = dict(zip(scenes, pool.map(
                lambda item: scene_thumbnail(*item, colours), scenes.items())))
        if design["live"] in scenes:
            add(["live"], row(live.FOLLOW, thumbs[design["live"]], "live:auto"),
                live.state() == "auto")
        for name in scenes:
            extra = [SCENES[name]] if name in SCENES else []
            add(["all", "live", *extra], row(live.TITLES.get(name, name), thumbs[name], f"live:{name}"),
                name == running)
        add(["live"], row(live.OFF, str(icons / "close.svg"), "live:off"), not running)

    try:
        current = CURRENT.read_text().strip()
    except OSError:
        current = ""
    found, listed = pictures(), read_categories()
    with ThreadPoolExecutor() as pool:
        items = list(zip(found, pool.map(thumbnail, found)))
    light = brightness(items)
    for path, thumb in items:
        tone = "light" if light[path] >= LIGHT else "dark"
        add(["all", tone, *sorted(groups(path, listed) & set(TABS))],
            row(path.name, str(thumb), f"picture:{path}"), not running and str(path) == current)

    for group in TABS:
        head = "\0no-custom\x1ftrue\n"
        if active[group]:
            head += f"\0active\x1f{','.join(active[group])}\n"
        if not rows[group]:
            rows[group] = [tr("Дар ин гурӯҳ расм нест", "В этой группе нет картинок",
                              "No pictures in this group") + "\0nonselectable\x1ftrue"]
        (LISTS / group).write_text(head + "\n".join(rows[group]) + "\n")


def notify(text: str) -> None:
    subprocess.Popen(["notify-send", "-a", "Wallpaper", "-i",
                      str(HOME / ".local/share/i3-icons/64/images.png"), "Wallpaper", text],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_rotation() -> None:
    ROTATION.write_text("off\n")
    if rotating():
        os.kill(int(DAEMON_PID.read_text()), signal.SIGTERM)


def chosen(info: str) -> None:
    kind, _, value = info.partition(":")
    if kind == "rotate":
        if rotating():
            stop_rotation()
            notify(tr("Ивази худкор хомӯш шуд", "Автосмена выключена", "Slideshow is off"))
        else:
            ROTATION.write_text("on\n")
            subprocess.Popen([str(CONFIG / "wallpaper-daemon.sh")], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            notify(tr("Ивази худкор: ҳар 60 сония", "Автосмена: каждые 60 секунд",
                      "Slideshow: every 60 seconds"))
    elif kind == "live":
        if value != "off":
            stop_rotation()
        live.choose(value)
        notify(live.TITLES.get(live.wanted(), live.wanted()) or live.OFF)
    elif kind == "picture":
        subprocess.run(["feh", "--bg-scale", "--no-fehbg", value], check=False,
                       stdout=subprocess.DEVNULL)
        CURRENT.write_text(value + "\n")
        live.static()
        notify(Path(value).name)


def show() -> None:
    from i3theme import P, rofi_theme
    write_lists()
    main_colour = live.designs.accent(
        live.designs.all_themes()[live.designs.current()]["colours"])
    # rofi runs one script per button at start; nine Pythons would be slow.
    for group in TABS:
        script = LISTS / f"{group}.sh"
        script.write_text(
            '#!/bin/sh\n[ "$ROFI_RETV" = 0 ] && exec cat ' + shlex.quote(str(LISTS / group))
            + f'\n[ -n "$ROFI_INFO" ] && exec {shlex.quote(str(Path(__file__).resolve()))}'
            + ' --chosen "$ROFI_INFO"\n')
        script.chmod(0o700)
    modes = ",".join(f"{label}:{LISTS / group}.sh" for group, label in TABS.items())
    style = [
        f"entry {{ placeholder: \"{tr('Ҷустуҷӯ…', 'Поиск…', 'Search…')}\"; }}",
        "mainbox { children: [ inputbar, mode-switcher, listview ]; }",
        "mode-switcher { spacing: 6px; }",
        f"button {{ padding: 8px 4px; background-color: {P['bg0']}; text-color: {P['fg4']}; "
        "cursor: pointer; }",
        f"button selected {{ background-color: {P['bg2']}; text-color: {main_colour}; }}",
        "listview { fixed-height: true; spacing: 10px; flow: horizontal; fixed-columns: true; }",
        "element { orientation: vertical; padding: 10px; spacing: 6px; cursor: pointer; }",
        "element-icon { size: 150px; }",
        f"element-text {{ horizontal-align: 0.5; text-color: {P['fg4']}; "
        f"highlight: bold {main_colour}; }}",
        f"element normal.active, element alternate.active {{ background-color: {P['bg0']}; "
        f"border: 2px; border-color: {P['bg3']}; }}",
        f"element selected.normal, element selected.active {{ background-color: {P['bg1']}; "
        f"border: 2px; border-color: {main_colour}; }}",
    ]
    command = ["rofi", *rofi_theme(width="1420px", accent=main_colour, columns=5, lines=3)]
    for item in style:
        command += ["-theme-str", item]
    command += ["-modes", modes, "-show", TABS["all"], "-show-icons", "-i",
                "-kb-move-word-forward", "", "-kb-move-word-back", "",
                "-kb-mode-next", "Shift+Right,Control+Tab,Control+Right",
                "-kb-mode-previous", "Shift+Left,Control+ISO_Left_Tab,Control+Left"]
    os.execvp("rofi", command)


def main() -> None:
    if sys.argv[1:2] == ["--chosen"]:
        chosen(sys.argv[2])
    elif not sys.argv[1:]:
        show()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
