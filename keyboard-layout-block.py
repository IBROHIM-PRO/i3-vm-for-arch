#!/usr/bin/env python3
"""Print the active XKB group for i3blocks on every output."""
import ctypes as c

LABELS = ("US", "RU", "TJ")


class XkbStateRec(c.Structure):
    _fields_ = [
        ("group", c.c_ubyte), ("locked_group", c.c_ubyte),
        ("base_group", c.c_ubyte), ("latched_group", c.c_ubyte),
        ("mods", c.c_ubyte), ("base_mods", c.c_ubyte),
        ("latched_mods", c.c_ubyte), ("locked_mods", c.c_ubyte),
        ("compat_state", c.c_ubyte), ("grab_mods", c.c_ubyte),
        ("compat_grab_mods", c.c_ubyte), ("lookup_mods", c.c_ubyte),
        ("ptr_buttons", c.c_ushort),
    ]


lib = c.CDLL("libX11.so.6")
lib.XOpenDisplay.restype = c.c_void_p
display = lib.XOpenDisplay(None)

if display:
    state = XkbStateRec()
    # XkbUseCoreKbd = 0x0100
    if lib.XkbGetState(c.c_void_p(display), 0x0100, c.byref(state)) == 0:
        label = LABELS[state.group] if state.group < len(LABELS) else f"G{state.group + 1}"
        print(f" <span color='#fe8019'>󰌌</span> <b>{label}</b> ")
    lib.XCloseDisplay(c.c_void_p(display))
