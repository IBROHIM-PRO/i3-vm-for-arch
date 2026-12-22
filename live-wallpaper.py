#!/usr/bin/env python3
"""Moving wallpaper in the colours of the current design.

    live-wallpaper.py            pick a scene in rofi      (Super+F5)
    live-wallpaper.py toggle     on / off                  (Super+Shift+F5)
    live-wallpaper.py set NAME   a scene, `auto` (the design's own) or `off`
    live-wallpaper.py list       show the scenes
    live-wallpaper.py restore    (set_wallpaper.sh) start it if it should run
    live-wallpaper.py static     a picture was chosen: stop until the next design

The drawing is done by i3-live (live/i3-live.c), compiled on first use. It
stops by itself while windows cover the wallpaper or the screen is off, and
slows down on battery. The still wallpaper stays underneath and on the lock
screen. Your own scenes: put NAME.glsl into ~/.config/i3/live-scenes.
"""
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import theme as designs  # noqa: E402

SHARE = Path.home() / ".local/share/i3-live"
CONFIG = designs.CONFIG / "i3"
STATE = CONFIG / "live-wallpaper"          # auto | off | static | scene name
ROTATION = CONFIG / "wallpaper-state"
SOURCE, BINARY = SHARE / "i3-live.c", SHARE / "i3-live"
GLYPHS = SHARE / "glyphs.pgm"
def system_language() -> str:
    """tj, ru or en, from the language of the system."""
    for key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if value := os.environ.get(key):
            return {"tg": "tj", "ru": "ru"}.get(value[:2].lower(), "en")
    return "en"


LANGUAGE = system_language()


def tr(tajik: str, russian: str, english: str) -> str:
    return {"tj": tajik, "ru": russian}.get(LANGUAGE, english)


TITLES = {
    "matrix": tr("Matrix — борони код", "Matrix — дождь из кода", "Matrix — code rain"),
    "city": tr("Шаҳри пикселӣ", "Пиксельный город", "Pixel city"),
    "synthwave": tr("Synthwave — офтоб", "Synthwave — закат", "Synthwave sunset"),
    "aurora": tr("Шафақи қутбӣ", "Северное сияние", "Aurora"),
    "snow": tr("Барф дар кӯҳҳо", "Снег в горах", "Mountain snow"),
    "stars": tr("Байни ситораҳо", "Среди звёзд", "Starfield"),
    "fireflies": tr("Кирмакҳои шабтоб", "Светлячки в лесу", "Forest fireflies"),
    "waves": tr("Мавҷҳои ором", "Спокойные волны", "Calm waves"),
}
FOLLOW = tr("Мувофиқи дизайн", "Как в дизайне", "Match the design")
OFF = tr("Хомӯш (расми оддӣ)", "Выключить (обычная картинка)", "Off (still picture)")
HEADING = tr("Заминаи ҳаракаткунанда", "Живые обои", "Moving wallpaper")
CHARS = "0123456789ABCDEFGHKLMNPRSTXYZ<>/\\|=+*{}[]()#$%&@!?;:~^ҒӢҚӮҲҶЖЯЮЭ"


def scenes() -> dict:
    """name → file; your own scenes replace built-in ones of the same name."""
    found = {}
    for folder in (SHARE / "scenes", CONFIG / "live-scenes"):
        found.update({p.stem: p for p in sorted(folder.glob("*.glsl"))})
    order = list(TITLES)
    return dict(sorted(found.items(), key=lambda item: (
        order.index(item[0]) if item[0] in order else len(order), item[0])))


def state() -> str:
    try:
        return STATE.read_text().strip() or "auto"
    except OSError:
        return "auto"


def wanted() -> str:
    """The scene that should be running, or "" for none."""
    name = state()
    if name == "auto":
        name = designs.all_themes()[designs.current()]["live"]
    return name if name in scenes() else ""


def build() -> bool:
    if BINARY.is_file() and BINARY.stat().st_mtime >= SOURCE.stat().st_mtime:
        return True
    if not shutil.which("cc"):
        print("A C compiler is needed: sudo pacman -S gcc", file=sys.stderr)
        return False
    new = BINARY.with_suffix(".new")
    result = subprocess.run(["cc", "-O2", "-o", str(new), str(SOURCE), "-lX11", "-lXext",
                             "-lXrandr", "-lGL", "-lm"], check=False)
    if result.returncode == 0:
        new.replace(BINARY)
    return result.returncode == 0


def make_glyphs() -> None:
    """An 8x8 table of characters for the matrix scene."""
    if GLYPHS.is_file() and GLYPHS.stat().st_mtime >= Path(__file__).stat().st_mtime:
        return
    from PIL import Image, ImageDraw, ImageFont
    width, height = 32, 52
    path = subprocess.run(["fc-match", "-f", "%{file}", "JetBrainsMono Nerd Font Mono:bold"],
                          capture_output=True, text=True, check=False).stdout
    font = ImageFont.truetype(path, 42)
    missing = bytes(font.getmask("\U0010fffe"))     # the empty box
    chars = [c for c in CHARS if bytes(font.getmask(c)) != missing]
    sheet = Image.new("L", (width * 8, height * 8))
    draw = ImageDraw.Draw(sheet)
    for index in range(64):
        draw.text((index % 8 * width + width / 2, index // 8 * height + height / 2),
                  chars[index % len(chars)], font=font, fill=255, anchor="mm")
    sheet.save(GLYPHS)


def running() -> dict:
    """pid → command line of every i3-live of this user."""
    found = {}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            args = (proc / "cmdline").read_bytes().decode().split("\0")[:-1]
        except (OSError, UnicodeDecodeError):
            continue
        if args and args[0] == str(BINARY):
            found[int(proc.name)] = args
    return found


def stop() -> None:
    pids = list(running())
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for _ in range(40):
        if not running():
            return
        time.sleep(0.05)


def restore(restart: bool = False) -> None:
    """Make what runs match what is wanted; leaves a correct one alone."""
    if not os.environ.get("DISPLAY"):
        return
    SHARE.mkdir(parents=True, exist_ok=True)
    with open(SHARE / "lock", "w") as lock:     # called twice at login
        fcntl.flock(lock, fcntl.LOCK_EX)
        name = wanted()
        if not name:
            stop()
            return
        rebuilt = not BINARY.is_file() or BINARY.stat().st_mtime < SOURCE.stat().st_mtime
        if not build():
            return
        make_glyphs()
        colours = designs.all_themes()[designs.current()]["colours"]
        command = [str(BINARY), str(scenes()[name]), str(GLYPHS),
                   *(colours[key] for key in designs.KEYS)]
        if list(running().values()) == [command] and not (rebuilt or restart):
            return
        stop()
        os.set_inheritable(lock.fileno(), False)
        with open(SHARE / "log", "w") as log:
            subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                             start_new_session=True)


def choose(name: str) -> None:
    if name not in ("auto", "off", "static") and name not in scenes():
        sys.exit(f"Unknown scene: {name}. Available: auto, off, {', '.join(scenes())}")
    STATE.write_text(name + "\n")
    if name not in ("off", "static"):
        ROTATION.write_text("off\n")            # picture rotation would stop it again
    restore()


def static() -> None:
    if state() != "off":
        STATE.write_text("static\n")
    restore()


def notify(text: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Wallpaper", "-t", "2000",
                        HEADING, text], check=False)


def toggle() -> None:
    if wanted():
        choose("off")
        notify(OFF)
        return
    choose("auto")
    if not wanted():                             # a design without its own scene
        choose(next(iter(scenes()), "off"))
    notify(TITLES.get(wanted(), wanted()) or OFF)


def pick() -> None:
    from i3theme import rofi_theme
    now = state()
    own = designs.all_themes()[designs.current()]["live"]
    names = ["auto", *scenes(), "off"]
    labels = {**TITLES, "auto": f"{FOLLOW} ({TITLES.get(own, own or '—')})",
              "off": OFF}
    icons = {"auto": "󰏘", "off": "󰅖"}
    rows = [f"{icons.get(n, '󰐊')}  {labels.get(n, n)}{'  ✓' if n == now else ''}" for n in names]
    result = subprocess.run(
        ["rofi", "-dmenu", "-i", "-no-custom", "-format", "i", "-p", f"󰸉  {HEADING}",
         "-selected-row", str(names.index(now) if now in names else len(names) - 1)]
        + rofi_theme(width="560px", lines=min(len(rows), 12)),
        input="\n".join(rows), capture_output=True, text=True, check=False)
    if result.returncode == 0 and result.stdout.strip().isdigit():
        choose(names[int(result.stdout)])


def main() -> None:
    args = sys.argv[1:]
    actions = {"toggle": toggle, "restore": restore, "static": static}
    if not args:
        pick()
    elif len(args) == 1 and args[0] in actions:
        actions[args[0]]()
    elif args == ["list"]:
        active = wanted()
        for name in scenes():
            print(f"{'*' if name == active else ' '} {name:12} {TITLES.get(name, name)}")
    elif len(args) == 2 and args[0] == "set":
        choose(args[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
