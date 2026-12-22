#!/usr/bin/env python3
"""Complete, read-only shortcut and status-bar guide for this i3 setup."""
import html
import subprocess
import sys

from i3theme import P, rofi_icon, rofi_theme

SUPER = "\U000f0633 "  # "command key" glyph (Nerd Font)

# (icon key, shortcut, description). A `None` shortcut starts a section.
HELP_ITEMS = [
    ("grid", None, "Барномаҳо"),
    ("command", "Super+Enter", "Alacritty terminal"),
    ("globe", "Super+b", "Google Chrome → Web"),
    ("send", "Super+t", "Telegram → Chat"),
    ("folder", "Super+e", "Thunar → Files"),
    ("code", "Super+p", "Bruno → Code"),
    ("code", "Super+Shift+a", "Antigravity → Code"),
    ("code", "Super+Alt+w / d / r", "WebStorm / DataGrip / Rider"),
    ("sliders", "Super+Shift+p", "Pavucontrol"),
    ("search", "Super+d / Shift+d", "Rofi launcher / dmenu"),

    ("layout", None, "Равзанаҳо ва layout"),
    ("close", "Super+Shift+q / ⌫", "Пӯшидани равзана"),
    ("display", "Super+f", "Fullscreen"),
    ("layout", "Super+Shift+h / v", "Split horizontal / vertical"),
    ("sidebar", "Super+s / w / c", "Stacking / tabbed / split"),
    ("cursor", "Super+Shift+Space", "Floating toggle"),
    ("cursor", "Super+Space / a", "Focus mode / parent"),
    ("cursor", "Super+Arrows · j / k", "Focus window"),
    ("cursor", "Super+Shift+Arrows", "Move window"),
    ("sliders", "Super+r", "Resize: arrows ё j/k/l/;"),

    ("desktop", None, "Workspace-ҳо"),
    ("desktop", "Super+1…5", "Web / Code / Term / Chat / Files"),
    ("desktop", "Super+6…0", "Workspace 6…10"),
    ("desktop", "Super+Shift+1…0", "Move window ба workspace"),
    ("refresh", "Alt+Tab / Alt+Shift+Tab", "Workspace-и баъдӣ / пештара"),

    ("camera", None, "Скриншот ва wallpaper"),
    ("camera", "Print", "Монитори зери cursor → clipboard"),
    ("crop", "Super+Print / Shift+s", "Интихоб дар монитори зери cursor"),
    ("images", "Super+Shift+w", "Wallpaper: расм ва ҳаракаткунанда, филтр бо Ctrl+→ / ←"),
    ("shuffle", "Super+Ctrl+→ / ←", "Wallpaper next / previous"),
    ("images", "Super+F5 / Shift+F5", "Заминаи ҳаракаткунанда: интихоб / хомӯш-фаъол"),

    ("bell", None, "Панелҳо ва система"),
    ("battery-good", "Super+F2", "Омори батарея"),
    ("power", "Super+F4", "Таймери хомӯш / reboot / хоб (90 · 1h30 · 23:30)"),
    ("bell", "Super+n", "Панели огоҳиҳо"),
    ("chat", "Super+Shift+n", "Таърихи огоҳиҳо (Rofi)"),
    ("lock", "Super+l", "Қуфли экран"),
    ("help", "Super+h", "Ин help"),
    ("sliders", "Super+F3", "Интихоби дизайн"),
    ("refresh", "Super+Shift/Alt+F3", "Дизайни баъдӣ / пештара"),
    ("gear", "Super+Ctrl+F3", "Танзимоти дизайн: ранг, шрифт, фосила"),
    ("refresh", "Super+Shift+c / r", "Reload / restart i3"),
    ("logout", "Super+Shift+e", "Exit i3"),
    ("keyboard", "Alt+Shift", "US / RU / TJ"),

    ("globe", None, "Тарҷума (translate) — дар ҳар барнома ва терминал"),
    ("globe", "Super+Shift+t", "Матни майдонро тарҷума кун (боз пахш: матни аслӣ)"),
    ("globe", "Super+Ctrl+t", "Танҳо матни интихобшударо тарҷума кун"),
    ("globe", "Super+Alt+t", "Забони тарҷумаро интихоб кун (пешфарз EN)"),

    ("code", None, "Neovim (LazyVim) — C#, TypeScript, SQL · фармон: nvim"),
    ("search", "Space Space / Space /", "Ёфтани файл / ҷустуҷӯ дар лоиҳа"),
    ("sidebar", "Space e", "Дарахти файлҳо"),
    ("code", "gd · F12 / gr", "Ба таъриф / ҳамаи истифодаҳо"),
    ("code", "F2 · Alt+Enter", "Rename / code action (мисли Rider)"),
    ("code", "Space c f", "Формат кардани код"),
    ("cursor", "F9 / F5 / F10 / F11", "Breakpoint / debug / step over / into"),
    ("command", "Space t t / Space t r", "Тестҳои файл / тести наздиктарин"),
    ("grid", "Space D", "Базаи маълумот (DataGrip): ҷадвалҳо ва query"),
    ("refresh", "Space g g · Ctrl+/", "Git (lazygit) · терминал"),
    ("help", "Space ? · Space", "Ҳамаи тугмаҳо (which-key)"),

    ("command", None, "dev — фармонҳои кӯтоҳи лоиҳа (лоиҳаро худаш меёбад) · dev help"),
    ("command", "p <ном> · dev ls", "Ба лоиҳа гузаштан (p core) / ҳамаи лоиҳаҳо"),
    ("command", "dev · dev run / watch", "Чӣ лоиҳа аст · иҷро (dotnet run, npm run dev)"),
    ("command", "dev build / test / setup", "Build / тестҳо / restore + npm install"),
    ("grid", "dev db · dev db add <Ном>", "Базаро нав кардан · миграцияи нав (EF Core)"),
    ("grid", "dev up / down / logs", "Docker compose"),
    ("refresh", "dev push \"паём\" · dev pull", "commit + push · git pull"),
    ("refresh", "dev clone owner/repo", "Ба ~/project гирифтан ва setup"),
    ("code", "dev new sln|api|react|db <Ном>", "Лоиҳаи нав"),

    ("cursor", None, "Touchpad — ишораҳо (gestures)"),
    ("cursor", "3 ангушт ← / →", "Workspace-и баъдӣ / пештара (бе бардоштан)"),
    ("cursor", "3 ангушт ↑", "Рӯйхати ҳамаи равзанаҳо (як бор)"),
    ("cursor", "3 ангушт ↓", "Рӯйхатро пӯшидан / workspace-и охирин"),
    ("cursor", "4 ангушт ← / →", "Ба монитори дигар"),
    ("cursor", "4 ангушт ↑", "Fullscreen фаъол / хомӯш"),
    ("cursor", "4 ангушт ↓", "Равзанаро ба монитори дигар"),
    ("cursor", "1 / 2 / 3 ангушт tap", "Клик / клики рост / клики миёна"),
    ("cursor", "Пахши кунҷи рост-поён", "Клики рост (тугмаи рости touchpad)"),
    ("cursor", "Super+F9 / Fn", "Touchpad хомӯш / фаъол"),

    ("sliders", None, "Тугмаҳои сахтафзор"),
    ("volume", "Volume keys", "±5%, mute speaker / mic"),
    ("brightness", "Brightness keys", "±10% равшанӣ"),

    ("chart", None, "Status bar — дар ҳар ду экран"),
    ("volume", "Click / scroll volume", "Pavucontrol / ±5% · right: mute"),
    ("battery-good", "Click battery", "Омори батарея"),
    ("bluetooth", "Click Bluetooth", "Blueman manager"),
    ("globe", "Click 󰗊 EN", "Забони тарҷумаро иваз кун"),
    ("power", "Click 󰔛 / right / scroll", "Таймер: меню / бекор / ±5 дақ"),
    ("gear", "Middle click 󰔛", "Танзимоти таймер (огоҳӣ, амал, пӯшидани барномаҳо)"),
    ("keyboard", "󰌌 US / RU / TJ", "Layout-и фаъол"),
]


def row(key: str, description: str) -> str:
    key = html.escape(key).replace("Super", SUPER)
    return (f"<span foreground='{P['yellow']}'><b>{key}</b></span>\n"
            f"<span foreground='{P['fg4']}' size='small'>{html.escape(description)}</span>")


def heading(title: str) -> str:
    return (f"<span foreground='{P['blue']}' size='large'><b>{html.escape(title)}</b></span>\n"
            f"<span foreground='{P['bg2']}' size='small'>──────────────</span>")


SEP = "\x1e"


def content() -> str:
    rows = []
    for icon_key, shortcut, description in HELP_ITEMS:
        text = heading(description) if shortcut is None else row(shortcut, description)
        rows.append(text + rofi_icon(icon_key))
    return SEP.join(rows)


def main() -> None:
    command = [
        "rofi", "-dmenu", "-i", "-markup-rows", "-sep", SEP, "-eh", "2",
        "-p", "󰌌  i3 Help", "-kb-cancel", "Escape,Super+h",
        "-font", "JetBrainsMono Nerd Font 11",
        "-no-custom",
    ] + rofi_theme(width="80%", lines=9, columns=3, icon_size="2.2em")
    try:
        subprocess.run(command, input=content(), text=True, check=False)
    except FileNotFoundError:
        sys.exit("Rofi ёфт нашуд.")


if __name__ == "__main__":
    main()
