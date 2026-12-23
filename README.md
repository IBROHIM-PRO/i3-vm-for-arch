# Ibrohim's i3 workstation

A Gruvbox Dark i3 setup for a laptop plus an external monitor. It includes a
shared status bar, Rofi/Dunst/Picom themes, wallpaper controls, notifications,
and battery statistics.

## Install

```bash
git clone https://github.com/IBROHIM-PRO/i3-vm-for-arch.git
cd i3-vm-for-arch
./install.sh --deps
```

In a terminal the installer is menu driven (arrow keys, `Space`, `Enter`): pick
the language, tick the parts you want (packages, bar, menus, notifications,
terminal, designs, app theming, `dev`, translator, touchpad, Neovim,
Wallpaper-Bank, login screen) and choose a design. Only ticked parts are
installed; the i3 config itself is always installed. `--yes` skips the menus
and `--theme hacker` chooses a design from the command line.

Reload i3 with `Super+Shift+c`. Press `Super+h` for the complete interactive
shortcut guide.

## Icons

The Rofi modals, notification panel, wallpaper picker, Dunst and the lock
screen use a recoloured set of the **Zappicon** duotone icons. The pack is a
commercial asset, so it is not stored in this repository: build the icons from
your own copy (its `SVG` folder or `SVG.zip`):

```bash
./install.sh --icons ~/path/to/Zappicon/SVG.zip
```

`icons/manifest.tsv` lists which icon is used for what and in which Gruvbox
colour; the result goes to `~/.local/share/i3-icons`. Everything still works
without it, using Nerd Font glyphs.

## Design

One Gruvbox Dark palette and JetBrainsMono Nerd Font everywhere: i3 borders and
bar, i3blocks "pills", Rofi, Dunst, Alacritty, the Tk panels (`i3theme.py`) and
a lock screen that shows the blurred current wallpaper with a lock card.

System apps are dark too: `theme/apply-dark-theme.sh` (run by `install.sh`)
selects dark Adwaita for GTK 3/4, `prefer-dark` for libadwaita, Chrome and
Electron, and `QT_QPA_PLATFORMTHEME=gtk3` for Qt apps (from the next login).

## Designs

| Key | Action |
| --- | --- |
| `Super+F3` | Pick a design |
| `Super+Shift+F3` / `Super+Alt+F3` | Next / previous design |
| `Super+Ctrl+F3` | Settings window: edit and create your own designs |

Nine designs are built in: `gruvbox` (default), `catppuccin`, `nord`,
`tokyonight`, `dracula`, `everforest`, `sharp` and `hacker` (with its
own wallpaper, which switches auto-rotation off), plus `pixel`: an 8-bit look
with the Departure Mono pixel font (no smoothing), thick square frames, hard
shadows and its own pixel icons, mouse cursor and wallpaper. The pixel icons
are [pixelarticons](https://github.com/halfmage/pixelarticons) (MIT). A design sets the colours,
fonts and font sizes, gaps, borders, corner radius, transparency, bar position
icon style and optionally the wallpaper. GTK apps (Thunar,
dialogs) and folder icons follow the design; open programs do so when reopened. Built-in ones are never overwritten: changing one
saves a copy under your own name in `~/.config/i3/themes/*.json`. The login
screen follows the design as well, once it is installed (see below).

These programs follow the design too, when they are installed (`apptheme.py`):

| Program | How |
| --- | --- |
| Telegram | Once: send yourself `~/.local/share/i3-themes/apps/telegram.tdesktop-theme`, open it in the chat and apply it |
| JetBrains IDEs | The theme "i3 design" is selected once, while the IDE is closed; your later choice stays. The old settings are kept as `*.before-designs` |
| Bruno | Start it from the application menu, with its Dark theme selected |
| Neovim | The LazyVim setup below; open editors change at once |
| btop, xterm | When reopened; a btop theme you chose yourself stays |

To leave programs alone, clear "Apps and folders follow the design" in the
installer.

Designs are generated from the files `install.sh` copies, so make your own
config edits in the repository and run it again; edits made directly in
`~/.config` are lost on the next switch.

## Login screen

The LightDM GTK greeter looks like the current design: a still of its moving
wallpaper (code rain for `hacker`, the pixel city for `pixel`…), one small card
with your name and the password, the clock on top, and the design's colours,
font, corners and borders. Your own designs get one too. Install it once, after
`./install.sh`:

```bash
sudo ./login/install-login.sh
```

From then on every design switch repaints it without a password
(`loginstyle.py`): the stylesheet and two pictures are in `/var/lib/i3-login`,
which belongs to you; the greeter's configuration stays root's.
The original `/etc/lightdm/lightdm-gtk-greeter.conf` is kept as `.orig`.

## Wallpapers

Put images (png/jpg/webp) anywhere under `~/Wallpaper-Bank/wallpapers` or
`~/.local/share/i3-wallpapers`; both folders are used.

| Key | Action |
| --- | --- |
| `Super+Shift+w` | Wallpaper picker: pictures and moving wallpapers (Enter applies; toggle auto-rotate) |
| `Super+Ctrl+→` / `Super+Ctrl+←` | Next / previous wallpaper |

The buttons at the top of the picker filter by group: moving, dark, light,
anime, nature, city, space and tech (rooms, computers) (click, or `Ctrl+→` / `Ctrl+←`).
Dark and light are measured; the other groups are listed in
`wallpapers/categories.tsv`, and pictures of your own are grouped by words in
their file or folder name (`anime`, `forest`, `city`…).

The picker and the moving wallpaper menu speak Tajik, Russian or English,
whichever the system language (`LANG`) is; English for any other.

### Moving wallpaper

| Key | Action |
| --- | --- |
| `Super+F5` | Choose a scene, the design's own one, or none |
| `Super+Shift+F5` | On / off |

Every design has a scene, painted in its colours: `matrix` (hacker), `city`
(pixel, tokyonight), `synthwave` (dracula), `aurora` (catppuccin), `snow`
(nord), `stars` (sharp), `fireflies` (everforest) and `waves` (gruvbox). Your
own designs choose one in the settings window (`Super+Ctrl+F3`). Choosing a
picture stops the scene.

What you choose stays: after a reboot, after `install.sh` and after applying the
same design again. Each design remembers its own background, so switching away
and back brings yours back (`~/.config/i3/wallpaper-memory.json`). A running
slideshow continues after a reboot.

`live/i3-live.c` draws them with OpenGL at 12–24 frames per second, on every
monitor and below all windows. It pauses on a monitor that is covered by
windows and while the screen is off, and runs slower on battery. It is compiled
on first use (`gcc`). Add your own scene as `~/.config/i3/live-scenes/NAME.glsl`;
the files in `live/scenes` are examples (`scene(p)` returns the colour of pixel
`p`, `R` is the size, `T` the time, and `BG0`, `GREEN`… the design's colours).

## Games

`game-mode.sh` gives a game the whole laptop: it stops picom and the moving
wallpaper, turns on [GameMode](https://github.com/FeralInteractive/gamemode)
when it is installed, and puts everything back when the game closes. In Steam:
the game → Properties → Launch options:

```
~/.config/i3/game-mode.sh %command%
```

`game-mode.sh --laptop 1280x800 %command%` plays on the laptop's own screen,
switched to that size, even with a monitor connected; the screens and
workspaces come back afterwards.

On a laptop with Intel graphics, `install.sh` also installs GameMode and sets up
CS2 (*Games* in the menu): 1280x800 on the laptop's screen, the lowest quality,
a steady 70 FPS and the launch options above. CS2 has to be installed and
started once, and Steam closed; otherwise do that and then run

```bash
~/.config/i3/games/cs2-light.py
```

Your own launch options, `autoexec.cfg` and `~/.config/gamemode.ini` are kept;
the first originals are in `~/.local/share/cs2-backup`.

## Translate

Type in any text field (Telegram, Chrome, ...) and press `Super+Shift+t`: the
whole field is replaced by its translation. `Super+Ctrl+t` translates only the
selected text. `Super+Alt+t` (or a click on the `EN` pill in the bar) picks the
target language, English by default. In a terminal the bash command line is
translated in place (open a new terminal after installing).

It uses `translate-shell`, `xclip` and `xdotool`; `./install.sh` installs them
when they are missing. Translation needs an internet connection.

## Shutdown timer

`Super+F4`, or a click on the `󰔛` pill at the right end of the bar, opens a
menu: 15 min … 3 h, or type `90` (minutes), `1h30`, `2 соат` or a clock time
such as `23:30`; then choose poweroff, reboot or sleep. The pill then counts
down (orange in the last 10 minutes, red in the last one). Right click
cancels, scrolling moves the time by ±5 minutes. A `shutdown +30` typed in a
terminal is shown and cancelled the same way.

**Screen off, laptop on** (`󰶐 Экранро хомӯш, кор давом кунад` in the menu, or
`power-timer.sh screen [1h]`): the monitors go dark at once while downloads and
everything else keep running, even with the lid closed. The menu asks when the
laptop should then power off completely: after 1 hour by default, any other
time, or never; a timer that is already running is kept. A key, the mouse or
opening the lid brings the screen back; the poweroff timer stays until you
cancel it.

**Settings** (`󰒓 Танзимот` at the bottom of the menu, a middle click on the
pill, or a right click while no timer is set): the default action (first in
the list, so Enter picks it), the notice before the time (1, 2, 5, 10 minutes
or none), whether windows are closed before a poweroff / reboot, how long
they get to close (10–60 s), and how long after "screen off" the laptop powers
off (30 min … 3 h, or never). They are kept in `~/.config/i3/power-timer.conf`.

The timers are systemd `--user` units, so they run while the screen is locked.
A minute before (see settings), a notification offers *cancel* or *+10 min*.
At the time, before a poweroff or reboot, every window is asked to close (like
pressing ×), so browsers, editors and Telegram save and quit; whatever is
still open after 20 seconds (a "save changes?" dialog) is ended by the
shutdown. If the laptop
was asleep at that time, the timer is dropped instead of turning it off right
after it wakes up. Close the lid only with an external monitor attached or
after "screen off": otherwise the laptop sleeps and the timer waits for it.

## Touchpad

`./install.sh` installs `xorg-xinput`, `libinput-tools` and `touchegg` on a
laptop, adds you to the `input` group (log in again once) and enables
`touchegg.service`. Tap to click (two fingers: right click, three: middle);
pressing the bottom-right corner of the pad is a right click too,
two-finger natural scrolling, and taps are ignored while typing.
`Super+F9` or the Fn touchpad key turns the touchpad off and on.

| Gesture | Action |
| --- | --- |
| 3 fingers ← / → | next / previous workspace; turn back without lifting |
| 3 fingers ↑ | list of all windows (once, if it is not open yet) |
| 3 fingers ↓ | close that list, otherwise last workspace |
| 4 fingers ← / → | focus the other monitor |
| 4 fingers ↑ | fullscreen on / off |
| 4 fingers ↓ | move the window to the other monitor |

Gestures live in `gestures.py`, which reads libinput itself so a swipe can
change direction; without `libinput-tools` or the `input` group it falls back
to touchegg (`touchegg/touchegg.conf`). Settings live in `touchpad.sh`.

## Neovim IDE (optional)

`nvim/` is a [LazyVim](https://www.lazyvim.org) config that does the work of
Rider, WebStorm and DataGrip in one light terminal editor. `./install.sh`
asks before installing it to `~/.config/nvim` (an existing different config
is moved to `~/.config/nvim.bak-…`), then downloads the plugins and the
language tools, so the first `nvim` start is ready.

| Instead of | In Neovim |
| --- | --- |
| Rider (C#/.NET) | Roslyn language server (`roslyn.nvim`), csharpier, netcoredbg debugger, tests |
| WebStorm (JS/TS/React) | vtsls, ESLint, Prettier, Tailwind, js-debug-adapter |
| DataGrip (SQL) | vim-dadbod + DB UI (`Space D`) with completion; local PostgreSQL preset |

JetBrains-style keys: `F5` debug, `F9` breakpoint, `F10`/`F11` step,
`F2` rename, `F12` go to definition, `Alt+Enter` code action. `Space` shows
every other key; `Super+h` lists the main ones. Database connections live in
`nvim/lua/plugins/database.lua`; `nvim/scripts/install-tools.lua` installs the
Mason tools without opening the editor.

## dev — short project commands

`dev` (installed to `~/.local/bin`) finds the project around the current
folder — a .NET solution, a Node frontend, docker compose, git — and runs the
long commands for it, printing each one first. Messages follow the language
chosen in the installer (`dev lang tj|ru|en`).

| Command | Does |
| --- | --- |
| `dev` | what the project is: solution, runnable project, EF contexts, scripts, compose files |
| `dev run` / `dev watch` | `dotnet run` (from the project folder, like Rider) or `npm run dev` |
| `dev build` · `dev test` · `dev setup` | build, tests, restore tools/packages and `node_modules` |
| `dev db` · `dev db add <Name>` | `dotnet ef database update` / `migrations add` with the right `--project`/`--startup-project` |
| `dev up` · `down` · `logs` | docker compose (the `*.dev.yml` file when there is one; `prod` for the main one) |
| `dev push "msg"` | commit all, `pull --rebase`, push (warns about secret-looking files) |
| `dev clone owner/repo` | clone into `~/project` and set it up |
| `dev new sln|api|lib|react|vue|next|db <Name>` | new projects; `lib`/`test` inside a solution are added to it |
| `p <name>` | `cd` into a project in `~/project` (`p core`) |

`dev help` lists everything. Projects live in `~/project` (`DEV_PROJECTS`).

## What is included

- `config` and all i3 helper scripts
- `i3blocks/config` — duplicated status indicators on every output
- `picom/picom.conf`, `rofi/config.rasi`, `dunst/dunstrc`, and Alacritty config
- Battery tracker and click-to-open battery statistics
- Notification panel: click a card to jump to and focus its source app
- Bluetooth and active keyboard layout indicators on laptop and monitor

## Screen layout

The supplied display script assumes:

- `HDMI-1`: 2560×1440 @120Hz, primary
- `eDP-1`: 1920×1200, below the external monitor

Edit `display_setup.sh` and `lid_handler.sh` if your output names or modes are
different. The notification panel is positioned for the same layout.

## Main controls

| Control | Action |
| --- | --- |
| `Super+h` | Complete help overlay |
| `Super+p` | Bruno on the **Code** workspace |
| `Super+F2` or click battery | Battery statistics |
| `Super+n` | Notification side panel |
| `Super+Shift+n` | Notification history in Rofi |
| Click notification card | Focus its application/workspace |
| `Alt+Shift` | US / RU / TJ keyboard layout |
| Click / scroll volume | Pavucontrol / ±5% (right click: mute) |
| `Super+l` | Lock screen |

The system tray itself belongs to the primary i3bar by design. Volume,
Bluetooth and keyboard state are i3blocks entries, so they are visible on both
displays (pasystray is not used; `install.sh` hides its autostart entry).
