#!/usr/bin/env python3
"""Reliable i3blocks battery indicator with a click-to-open stats modal."""
import os
import subprocess
from pathlib import Path


POWER = Path("/sys/class/power_supply")


def read(name: str, fallback: str = "") -> str:
    try:
        return (POWER / BATTERY / name).read_text().strip()
    except OSError:
        return fallback


try:
    BATTERY = next((entry.name for entry in POWER.iterdir()
                    if entry.name.startswith("BAT")), "")
except OSError:
    BATTERY = ""

def modal_open() -> bool:
    return subprocess.run(["pgrep", "-f", "[b]attery-rofi.py"],
                          stdout=subprocess.DEVNULL).returncode == 0


if os.environ.get("BLOCK_BUTTON") == "1" and not modal_open():
    subprocess.Popen(
        ["python3", str(Path.home() / ".config/i3/battery-rofi.py")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

if BATTERY:
    capacity = read("capacity", "0")
    status = read("status", "Unknown")
    try:
        percent = int(capacity)
    except ValueError:
        percent = 0

    levels = "󰂎󰁺󰁻󰁼󰁽󰁾󰁿󰂀󰂁󰂂󰁹"
    icon = levels[min(percent, 100) // 10]
    if status == "Charging":
        color, icon = "#b8bb26", "󰂄"
    elif status in ("Full", "Not charging"):
        color = "#b8bb26"
    elif percent <= 15:
        color = "#fb4934"
    elif percent <= 35:
        color = "#fe8019"
    else:
        color = "#fabd2f"
    print(f" <span color='{color}'>{icon}</span> {percent}% ")
