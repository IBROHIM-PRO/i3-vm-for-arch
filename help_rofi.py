#!/usr/bin/env python3
"""Complete, read-only shortcut and status-bar guide for this i3 setup."""
import html
import subprocess
import sys

# A `None` key starts a section heading. Keep this list aligned with i3/config.
HELP_ITEMS = [
    (None, "Барномаҳо"),
    ("Super+Enter", "Alacritty terminal"),
    ("Super+b", "Google Chrome → Web"),
    ("Super+t", "Telegram → Chat"),
    ("Super+e", "Thunar → Files"),
    ("Super+p", "Bruno → Code"),
    ("Super+Shift+a", "Antigravity → Code"),
    ("Super+Alt+w / d / r", "WebStorm / DataGrip / Rider → Code"),
    ("Super+Shift+p", "Pavucontrol"),
    ("Super+d / Shift+d", "Rofi launcher / dmenu"),

    (None, "Равзанаҳо ва layout"),
    ("Super+Shift+q / Backspace", "Пӯшидани равзана"),
    ("Super+f", "Fullscreen"),
    ("Super+Shift+h / Super+v", "Split horizontal / vertical"),
    ("Super+s / w / c", "Stacking / tabbed / split toggle"),
    ("Super+Shift+Space", "Floating toggle"),
    ("Super+Space / a", "Focus mode / parent"),
    ("Super+Arrows", "Focus window"),
    ("Super+j / k", "Focus left / down"),
    ("Super+Shift+Arrows", "Move window"),
    ("Super+r", "Resize mode; arrows ё j/k/l/; resize мекунанд"),

    (None, "Workspace-ҳо"),
    ("Super+1…5", "Web / Code / Term / Chat / Files"),
    ("Super+6…0", "Workspace 6…10"),
    ("Super+Shift+1…0", "Move window ба workspace"),
    ("Alt+Tab / Alt+Shift+Tab", "Next / previous workspace дар output"),

    (None, "Скриншот ва wallpaper"),
    ("Print", "Screenshot-и монитори зери cursor → clipboard"),
    ("Super+Print / Super+Shift+s", "Flameshot интихобӣ дар монитори зери cursor"),
    ("Super+Shift+w", "Wallpaper picker"),
    ("Super+Ctrl+Right / Left", "Wallpaper next / previous"),

    (None, "Панелҳо ва система"),
    ("Super+F2", "Battery statistics modal"),
    ("Super+n", "Notification center"),
    ("Super+Shift+n", "Notification history (Rofi)"),
    ("Super+l", "Lock screen (layout муваққатан US)"),
    ("Super+h", "Ин help"),
    ("Super+Shift+c / r", "Reload config / restart i3"),
    ("Super+Shift+e", "Exit i3"),
    ("Alt+Shift", "Иваз кардани US / RU / TJ"),

    (None, "Тугмаҳои сахтафзор"),
    ("Volume keys", "±5%, mute speaker ё microphone"),
    ("Brightness keys", "±10% brightness"),

    (None, "Status bar — дар ҳар ду экран"),
    ("Click battery", "Battery statistics modal"),
    ("Click Bluetooth", "Blueman manager"),
    ("⌨ US / RU / TJ", "Layout-и фаъол; дар ҳар ду i3bar мебарояд"),
    ("󰂱 Device / 󰂯 BT", "Bluetooth connected / powered"),
]


def row(key: str, description: str) -> str:
    key = html.escape(key).replace("Super", "")
    description = html.escape(description)
    return (
        "<span font_family='Hack Nerd Font' foreground='#d79921'><b>"
        f"{key:<24}</b></span>"
        " <span foreground='#928374'>│</span> "
        f"<span foreground='#ebdbb2'>{description}</span>"
    )


def content() -> str:
    rows = []
    for key, description in HELP_ITEMS:
        if key is None:
            rows.append(
                "<span foreground='#83a598' font_weight='bold'>"
                f"━━ {html.escape(description)} ━━</span>"
            )
        else:
            rows.append(row(key, description))
    return "\n".join(rows)


def main() -> None:
    command = [
        "rofi", "-dmenu", "-i", "-markup-rows",
        "-p", "󰌌  i3 Help", "-kb-cancel", "Escape,Super+h",
        "-theme-str", (
            "window { width: 78%; border-radius: 12px; border: 2px; "
            "border-color: #458588; background-color: #1d2021; padding: 14px; }"
        ),
        "-theme-str", "inputbar { background-color: #282828; padding: 10px 14px; border: 0 0 2px 0; border-color: #458588; }",
        "-theme-str", "listview { columns: 3; lines: 18; spacing: 3px; scrollbar: true; }",
        "-theme-str", "element { padding: 4px 8px; border-radius: 6px; }",
        "-theme-str", "element normal.normal { background-color: transparent; }",
        "-theme-str", "element alternate.normal { background-color: rgba(255,255,255,0.02); }",
        "-theme-str", "element selected.normal { background-color: #3c3836; border: 1px; border-color: #d79921; }",
        "-font", "Hack Nerd Font 12",
    ]
    try:
        subprocess.run(command, input=content(), text=True, check=False)
    except FileNotFoundError:
        sys.exit("Rofi ёфт нашуд.")


if __name__ == "__main__":
    main()
