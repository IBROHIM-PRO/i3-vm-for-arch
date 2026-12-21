#!/usr/bin/env python3
"""Touchpad gestures for i3, read straight from libinput.

touchegg fixes a swipe's direction when it begins, so swiping right and then
left again needs the fingers lifted in between. This reads the raw swipe
movement from `libinput debug-events` (libinput-tools; the user must be in
the `input` group) and fires an action every time the fingers have travelled
far enough in one direction, so one swipe can go → and straight back ←.

  3 fingers ← / →   next / previous workspace (keeps stepping on a long swipe)
  3 fingers ↑       window list (only if no rofi is open)
  3 fingers ↓       close the open rofi, otherwise the last workspace
  4 fingers ← / →   focus the other monitor
  4 fingers ↑       fullscreen on / off
  4 fingers ↓       move the window to the other monitor

Without libinput-tools or the input group it falls back to touchegg.
"""
import fcntl
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import time

# Distances in libinput's unaccelerated units (1/1000 inch, about 0.025 mm).
STEP = 250           # travel before the first action, and to turn back
REPEAT = 900         # travel to repeat the same direction in one swipe
NO_REPEAT = float("inf")

ROFI_OPEN = 'pgrep -u "$USER" -x rofi >/dev/null'
ACTIONS = {
    # (fingers, direction): (shell command, distance to repeat it)
    (3, "left"):  ("i3-msg -q workspace next_on_output", REPEAT),
    (3, "right"): ("i3-msg -q workspace prev_on_output", REPEAT),
    (3, "up"):    (f"{ROFI_OPEN} || exec rofi -show window -normal-window", NO_REPEAT),
    (3, "down"):  ('pkill -u "$USER" -x rofi || i3-msg -q workspace back_and_forth', NO_REPEAT),
    (4, "left"):  ("i3-msg -q focus output right", NO_REPEAT),
    (4, "right"): ("i3-msg -q focus output left", NO_REPEAT),
    (4, "up"):    ("i3-msg -q fullscreen toggle", NO_REPEAT),
    (4, "down"):  ("i3-msg -q move container to output next", NO_REPEAT),
}

UPDATE = re.compile(
    r"GESTURE_SWIPE_UPDATE\s+\S+\s+(\d+)\s+\S+/\s*\S+\s+\(\s*(-?[\d.]+)/\s*(-?[\d.]+)"
)


class Swipe:
    def __init__(self, fingers):
        self.fingers = fingers
        self.x = self.y = 0.0
        self.last = None  # direction of the last action in this swipe

    def move(self, dx, dy):
        self.x += dx
        self.y += dy
        # Travel restarts at 0 after each action, so turning back fires the
        # opposite direction after STEP, while going on needs REPEAT.
        if abs(self.x) >= abs(self.y):
            direction, travel = ("right" if self.x > 0 else "left"), abs(self.x)
        else:
            direction, travel = ("down" if self.y > 0 else "up"), abs(self.y)
        action = ACTIONS.get((self.fingers, direction))
        if not action:
            return
        command, repeat = action
        if travel >= (repeat if direction == self.last else STEP):
            self.x = self.y = 0.0
            self.last = direction
            run(command)


def run(command):
    subprocess.Popen(["sh", "-c", command], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def can_read_input():
    return shutil.which("libinput") and any(
        os.access(dev, os.R_OK) for dev in glob.glob("/dev/input/event*"))


def single_instance():
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "i3-gestures.lock")
    lock = open(path, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)
    return lock


def main():
    if not can_read_input():
        if shutil.which("touchegg"):
            if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "touchegg"],
                              stdout=subprocess.DEVNULL).returncode != 0:
                os.execvp("touchegg", ["touchegg"])
        sys.exit(0)

    _lock = single_instance()
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)  # reap finished commands
    # Only one of the two may handle gestures; the root touchegg daemon is left alone.
    subprocess.run(["pkill", "-u", str(os.getuid()), "-x", "touchegg"])

    while True:
        proc = subprocess.Popen(["stdbuf", "-oL", "libinput", "debug-events"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        swipe = None
        for line in proc.stdout:
            if "GESTURE_SWIPE_UPDATE" in line:
                m = UPDATE.search(line)
                if m:
                    fingers, dx, dy = int(m[1]), float(m[2]), float(m[3])
                    if swipe is None or swipe.fingers != fingers:
                        swipe = Swipe(fingers)
                    swipe.move(dx, dy)
            elif "GESTURE_SWIPE_BEGIN" in line or "GESTURE_SWIPE_END" in line:
                swipe = None
        proc.wait()
        time.sleep(2)


if __name__ == "__main__":
    main()
