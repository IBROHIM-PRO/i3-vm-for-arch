#!/usr/bin/env python3
"""Light CS2 settings for a laptop with Intel graphics.

    cs2-light.py          apply (Steam closed, CS2 installed and started once)
    cs2-light.py --check  exit 0 when this computer is such a laptop

Sets the lowest quality at 1280x800 (1280x720 on a 16:9 screen), a steady
70 FPS (autoexec.cfg) and launch options that start the game through
game-mode.sh. Your own launch options are kept, and so is an autoexec.cfg of
yours. The first originals are saved in ~/.local/share/cs2-backup.
"""
import glob
import os
import pathlib
import re
import shutil
import subprocess
import sys

HOME = pathlib.Path.home()
HERE = pathlib.Path(__file__).resolve().parent
BACKUP = HOME / ".local/share/cs2-backup"
GAME_MODE = HOME / ".config/i3/game-mode.sh"
MARK = "// Light settings for the laptop"
LOWEST = {
    "fullscreen": 0, "nowindowborder": 1, "mat_vsync": 0, "shaderquality": 0,
    "r_texturefilteringquality": 0, "msaa_samples": 0, "r_csgo_cmaa_enable": 0,
    "videocfg_shadow_quality": 0, "videocfg_dynamic_shadows": 0,
    "videocfg_texture_detail": 0, "videocfg_particle_detail": 0,
    "videocfg_ao_detail": 0, "videocfg_parallax_detail": 0,
    "videocfg_hdr_detail": 3, "videocfg_fsr_detail": 0,
}


def panels():
    return glob.glob("/sys/class/drm/card*-eDP-*") + glob.glob("/sys/class/drm/card*-LVDS-*")


def is_intel_laptop():
    vendors = {pathlib.Path(p).read_text().strip()
               for p in glob.glob("/sys/class/drm/card[0-9]/device/vendor")}
    return bool(panels()) and vendors == {"0x8086"}


def game_size():
    """The small size with the shape of the laptop's own screen."""
    for panel in panels():
        modes = pathlib.Path(panel, "modes").read_text().split()
        if modes:
            width, height = map(int, re.match(r"(\d+)x(\d+)", modes[0]).groups())
            return (1280, 800) if width / height < 1.7 else (1280, 720)
    return 1280, 720


def running(name):
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", name],
                          stdout=subprocess.DEVNULL).returncode == 0


def backup(path, name):
    target = BACKUP / name
    if not target.exists():
        BACKUP.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)


def write(path, text):
    """Replace in one step: a half-written Steam file would lose its settings."""
    new = path.with_name(path.name + ".i3-new")
    new.write_text(text, encoding="utf-8", errors="surrogateescape")
    shutil.copymode(path, new)
    os.replace(new, path)


def read(path):
    return path.read_text(encoding="utf-8", errors="surrogateescape")


def set_video(path, size):
    old = text = read(path)
    for key, value in {**LOWEST, "defaultres": size[0], "defaultresheight": size[1]}.items():
        text = re.sub(rf'("setting\.{key}"\s+)"[^"]*"', rf'\g<1>"{value}"', text)
    if text != old:
        backup(path, f"{path.parents[3].name}-cs2_video.txt")
        write(path, text)


def new_options(old, size):
    if "game-mode.sh" in old:
        return old
    start = f"{GAME_MODE} --laptop {size[0]}x{size[1]}"
    if "%command%" in old:      # VAR=1 wrapper %command% -args
        return old.replace("%command%", f"{start} %command%", 1)
    return f"{start} %command% {old}".strip()


def set_options(path, size):
    """True when CS2 is known to this account (it was started once)."""
    text = read(path)
    for m in re.finditer(r'\n(\t+)"730"\n\t+\{\n', text):
        end = text.index("\n" + m.group(1) + "}", m.end() - 1) + 1
        block = text[m.end():end]
        if '"LastPlayed"' in block:
            break
    else:
        return False
    line = re.compile(r'\t+"LaunchOptions"\t\t"((?:\\.|[^"\\])*)"\n')
    found = line.search(block)
    old = found.group(1) if found else ""
    new = new_options(old, size)
    if new != old:
        backup(path, f"{path.parents[1].name}-localconfig.vdf")
        block = f'{m.group(1)}\t"LaunchOptions"\t\t"{new}"\n' + line.sub("", block)
        write(path, text[:m.end()] + block + text[end:])
    return True


def main():
    if sys.argv[1:] == ["--check"]:
        return 0 if is_intel_laptop() else 1
    if sys.argv[1:]:
        print(__doc__)
        return 2
    again = f"then run: {pathlib.Path(__file__).resolve()}"
    steam = next((p for p in (HOME / ".local/share/Steam", HOME / ".steam/steam")
                  if (p / "steamapps").is_dir()), None)
    libraries = [steam] if steam else []
    if steam and (steam / "steamapps/libraryfolders.vdf").exists():
        libraries += map(pathlib.Path, re.findall(r'"path"\s+"([^"]+)"',
                                                  read(steam / "steamapps/libraryfolders.vdf")))
    game = next((p for p in (lib / "steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg"
                             for lib in libraries) if p.is_dir()), None)
    if not game:
        print(f"CS2 is not installed yet. Install it in Steam, start it once, close Steam, {again}")
        return 0
    if running("steam") or running("cs2"):
        print(f"Steam is open and would undo the change. Close Steam (Steam > Exit), {again}")
        return 0

    size = game_size()
    autoexec = game / "autoexec.cfg"
    if not autoexec.exists() or read(autoexec).startswith(MARK):
        shutil.copyfile(HERE / "cs2-autoexec.cfg", autoexec)
    else:
        print(f"Kept your own {autoexec}; the light one is {HERE / 'cs2-autoexec.cfg'}")
    done = False
    for config in steam.glob("userdata/*/config/localconfig.vdf"):
        video = config.parents[1] / "730/local/cfg/cs2_video.txt"
        if video.exists() and set_options(config, size):
            set_video(video, size)
            done = True
    if done:
        print(f"CS2: {size[0]}x{size[1]} on the laptop's screen, lowest quality, 70 FPS. "
              f"Originals: {BACKUP}")
    else:
        print(f"Start CS2 once and close Steam, {again}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
