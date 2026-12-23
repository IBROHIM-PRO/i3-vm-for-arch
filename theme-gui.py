#!/usr/bin/env python3
"""Settings window for the desktop designs (Super+Ctrl+F3): colours, fonts,
gaps, corners, bar position and wallpaper; save as many designs as you like.
The engine is theme.py.
"""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
import importlib  # noqa: E402

from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

import theme as engine  # noqa: E402

live = importlib.import_module("live-wallpaper")

TITLE = "Танзимоти дизайн"          # matched by the floating rule in the i3 config
COLOURS = {
    "bg0h": "Замина (асосӣ)", "bg0": "Замина (кортҳо)", "bg1": "Замина (интихоб)",
    "bg2": "Ҳошия", "bg3": "Ҳошияи равшан", "fg": "Матни асосӣ",
    "fg2": "Матни дуюм", "fg4": "Матни хира", "gray": "Хокистарӣ",
    "red": "Сурх (хатар)", "green": "Сабз", "yellow": "Зард",
    "blue": "Кабуд (равзанаи фаъол)", "purple": "Бунафш", "aqua": "Фирӯзаӣ",
    "orange": "Норанҷӣ",
}
NUMBERS = {
    "gaps_in": "Фосила байни равзанаҳо", "gaps_out": "Фосила аз канори экран",
    "border": "Ғафсии ҳошия", "radius": "Гирдии кунҷҳо",
}


def to_hex(button) -> str:
    c = button.get_rgba()
    return "#" + "".join(f"{round(v * 255):02x}" for v in (c.red, c.green, c.blue))


def grid_with(rows) -> Gtk.Grid:
    grid = Gtk.Grid(column_spacing=16, row_spacing=10, margin=16)
    for index, (label, widget) in enumerate(rows):
        grid.attach(Gtk.Label(label=label, xalign=0, hexpand=True), 0, index, 1, 1)
        grid.attach(widget, 1, index, 1, 1)
    return grid


class Settings(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE, default_width=720, default_height=600)
        self.wallpaper = ""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=12)
        self.add(box)

        self.picker = Gtk.ComboBoxText()
        self.picker.connect("changed", self.on_pick)
        top = Gtk.Box(spacing=10)
        top.pack_start(Gtk.Label(label="Дизайн:"), False, False, 0)
        top.pack_start(self.picker, True, True, 0)
        box.pack_start(top, False, False, 0)

        tabs = Gtk.Notebook()
        box.pack_start(tabs, True, True, 0)

        self.colours = {}
        colours = Gtk.Grid(column_spacing=14, row_spacing=8, margin=16)
        for index, (key, label) in enumerate(COLOURS.items()):
            button = self.colours[key] = Gtk.ColorButton(use_alpha=False, title=label)
            column, row = (index // 8) * 2, index % 8
            colours.attach(Gtk.Label(label=label, xalign=0, hexpand=True), column, row, 1, 1)
            colours.attach(button, column + 1, row, 1, 1)
        tabs.append_page(colours, Gtk.Label(label="Рангҳо"))

        self.font = Gtk.FontButton(use_font=True)
        self.term = Gtk.FontButton(use_font=True)
        self.term.set_filter_func(lambda family, face, *_: family.is_monospace())
        tabs.append_page(grid_with([
            ("Панел, менюҳо, огоҳиномаҳо", self.font),
            ("Терминал (Alacritty)", self.term),
            ("Барои нишонаҳо шрифти «Nerd Font»-ро интихоб кунед.", Gtk.Label()),
        ]), Gtk.Label(label="Шрифтҳо"))

        self.numbers = {}
        rows = []
        for key, label in NUMBERS.items():
            low, high = engine.LIMITS[key]
            self.numbers[key] = Gtk.SpinButton.new_with_range(low, high, 1)
            rows.append((label, self.numbers[key]))
        self.bar = Gtk.ComboBoxText()
        self.bar.append("top", "Боло")
        self.bar.append("bottom", "Поён")
        self.opacity = Gtk.SpinButton.new_with_range(*engine.LIMITS["opacity"], 0.01)
        self.opacity.set_digits(2)
        rows += [("Ҷойи панел", self.bar), ("Равшании равзанаи ғайрифаъол", self.opacity)]
        self.icons = Gtk.ComboBoxText()
        for style in engine.ICON_STYLES:
            self.icons.append(style, style.split("-", 1)[-1])
        rows.append(("Услуби нишонаҳо", self.icons))
        self.style = Gtk.ComboBoxText()
        self.style.append("smooth", "Оддӣ")
        self.style.append("pixel", "Пикселӣ (8-бита)")
        rows.append(("Услуби шакл", self.style))
        chooser = Gtk.Box(spacing=8)
        self.wall_button = Gtk.Button()
        self.wall_button.connect("clicked", self.choose_wallpaper)
        keep = Gtk.Button(label="✕")
        keep.set_tooltip_text("Расми заминаро тағир надиҳад")
        keep.connect("clicked", lambda *_: self.set_wall(""))
        chooser.pack_start(self.wall_button, True, True, 0)
        chooser.pack_start(keep, False, False, 0)
        rows.append(("Расми замина (wallpaper)", chooser))
        self.live = Gtk.ComboBoxText()
        self.live.append("none", "Нест")
        for scene in live.scenes():
            self.live.append(scene, live.TITLES.get(scene, scene))
        rows.append(("Заминаи ҳаракаткунанда", self.live))
        tabs.append_page(grid_with(rows), Gtk.Label(label="Намуд"))

        name_row = Gtk.Box(spacing=10)
        name_row.pack_start(Gtk.Label(label="Номи дизайн:"), False, False, 0)
        self.name = Gtk.Entry()
        name_row.pack_start(self.name, True, True, 0)
        box.pack_start(name_row, False, False, 0)

        buttons = Gtk.Box(spacing=8)
        self.remove = Gtk.Button(label="Нест кардан")
        self.remove.connect("clicked", self.on_delete)
        buttons.pack_start(self.remove, False, False, 0)
        for label, action in (("Татбиқ кардан", self.on_apply),
                              ("Нигоҳ доштан", self.on_save),
                              ("Пӯшидан", lambda *_: self.destroy())):
            button = Gtk.Button(label=label)
            button.connect("clicked", action)
            buttons.pack_end(button, False, False, 0)
        box.pack_start(buttons, False, False, 0)
        self.status = Gtk.Label(xalign=0, wrap=True)
        box.pack_start(self.status, False, False, 0)

        self.fill_picker(engine.current())
        self.connect("key-press-event",
                     lambda _, e: e.keyval == Gdk.KEY_Escape and self.destroy())
        self.connect("destroy", Gtk.main_quit)

    # -- form <-> design ----------------------------------------------------

    def fill_picker(self, active: str) -> None:
        self.themes = engine.all_themes()
        self.picker.remove_all()
        for name, theme in self.themes.items():
            self.picker.append(name, theme["title"])
        self.picker.set_active_id(active)

    def on_pick(self, *_) -> None:
        name = self.picker.get_active_id()
        if not name:
            return
        theme = self.themes[name]
        for key, button in self.colours.items():
            rgba = Gdk.RGBA()
            rgba.parse(theme["colours"][key])
            button.set_rgba(rgba)
        self.font.set_font(f"{theme['font']} {theme['font_size']}")
        self.term.set_font(f"{theme['term_font']} {theme['term_size']}")
        for key, spin in self.numbers.items():
            spin.set_value(theme[key])
        self.bar.set_active_id(theme["bar"])
        self.opacity.set_value(theme["opacity"])
        self.set_wall(theme["wallpaper"])
        self.icons.set_active_id(theme["icons"])
        self.style.set_active_id(theme["style"])
        if not self.live.set_active_id(theme["live"] or "none"):
            self.live.set_active_id("none")
        own = name not in engine.THEMES
        self.name.set_text(theme["title"] if own else "")
        self.name.set_placeholder_text("" if own else "Дизайни ман")
        self.remove.set_sensitive(own)

    def form(self) -> dict:
        theme = {"colours": {k: to_hex(b) for k, b in self.colours.items()}}
        for key, button in (("font", self.font), ("term_font", self.term)):
            description = Pango.FontDescription.from_string(button.get_font())
            theme[key] = description.get_family()
            size_key = "font_size" if key == "font" else "term_size"
            theme[size_key] = round(description.get_size() / Pango.SCALE)
        for key, spin in self.numbers.items():
            theme[key] = spin.get_value_as_int()
        theme.update(bar=self.bar.get_active_id(), wallpaper=self.wallpaper,
                     icons=self.icons.get_active_id(),
                     style=self.style.get_active_id(),
                     live=self.live.get_active_id().replace("none", ""),
                     opacity=round(self.opacity.get_value(), 2))
        return theme

    def set_wall(self, path: str) -> None:
        self.wallpaper = path
        self.wall_button.set_label(path.rsplit("/", 1)[-1] if path else "Тағир намеёбад")

    def choose_wallpaper(self, *_) -> None:
        dialog = Gtk.FileChooserDialog(title="Расми замина", transient_for=self,
                                       action=Gtk.FileChooserAction.OPEN)
        dialog.add_buttons("Бекор", Gtk.ResponseType.CANCEL, "Интихоб", Gtk.ResponseType.OK)
        images = Gtk.FileFilter()
        images.add_pixbuf_formats()
        dialog.set_filter(images)
        if self.wallpaper:
            dialog.set_filename(self.wallpaper)
        if dialog.run() == Gtk.ResponseType.OK:
            self.set_wall(dialog.get_filename())
            self.live.set_active_id("none")     # a moving one would cover the picture
        dialog.destroy()

    # -- actions ------------------------------------------------------------

    def modified(self) -> bool:
        stored = engine.clean(self.themes[self.picker.get_active_id()])
        shown = engine.clean(dict(self.form(), title=stored["title"]))
        return shown != stored

    def store(self) -> str:
        """Save the form under its name; built-in designs are never overwritten."""
        selected = self.picker.get_active_id()
        title = self.name.get_text().strip()
        if not title:
            title, number = "Дизайни ман", 2
            taken = {t["title"] for t in self.themes.values()}
            while title in taken:
                title, number = f"Дизайни ман {number}", number + 1
        theme = dict(self.form(), title=title)
        name = engine.save(theme)
        self.fill_picker(name)
        self.status.set_text(f"Нигоҳ дошта шуд: {title}"
                             if name != selected else f"Нав шуд: {title}")
        return name

    def on_save(self, *_) -> None:
        self.store()

    def on_apply(self, *_) -> None:
        selected = self.picker.get_active_id()
        renamed = self.name.get_text().strip() not in ("", self.themes[selected]["title"])
        name = self.store() if renamed or self.modified() else selected
        self.status.set_text("Татбиқ мешавад…")
        GLib.timeout_add(50, self.run_apply, name)

    def run_apply(self, name: str) -> bool:
        try:
            engine.switch(name)
            self.status.set_text(f"Татбиқ шуд: {self.themes[name]['title']}")
        except (SystemExit, OSError) as error:
            self.status.set_text(f"Хато: {error}")
        return False

    def on_delete(self, *_) -> None:
        name = self.picker.get_active_id()
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, buttons=Gtk.ButtonsType.YES_NO,
            text=f"Дизайни «{self.themes[name]['title']}» нест карда шавад?")
        answer = dialog.run()
        dialog.destroy()
        if answer != Gtk.ResponseType.YES:
            return
        active = engine.current() == name
        engine.delete(name)
        if active:
            engine.switch("gruvbox")
        self.fill_picker("gruvbox" if active else engine.current())


if __name__ == "__main__":
    GLib.set_prgname("theme-settings")
    Settings().show_all()
    Gtk.main()
