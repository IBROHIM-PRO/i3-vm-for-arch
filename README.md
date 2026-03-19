# i3 Window Manager Configuration

## Тавсифи конфигурация

Ин конфигурацияи i3 барои мудирияти равзанаҳо бо тарҳбандии зебо ва имкониятҳои махсуси корбарӣ таҳия шудааст.

## Барномаҳои лозимӣ (Required Packages)

### Барои Arch Linux/Manjaro:
```bash
sudo pacman -S i3-wm i3lock i3status i3blocks dmenu rxvt-unicode
sudo pacman -S xorg-xrandr xorg-setxkbmap xss-lock
sudo pacman -S picom dunst nm-applet pasystray blueman-applet
sudo pacman -S python python-pyqt5 python-pillow  # барои wallpaper-gui.py
sudo pacman -S gxkb  # барои индикатори клавиатура
```

### Барои Ubuntu/Debian:
```bash
sudo apt install i3 i3lock i3status i3blocks dmenu rxvt-unicode
sudo apt install x11-xserver-utils xss-lock
sudo apt install picom dunst network-manager-gnome pasystray blueman
sudo apt install python3 python3-pyqt5 python3-pil
sudo apt install gxkb
```

## Насб кардан (Installation)

1. **Нусхабардории файлҳо:**
```bash
# Нусхабардории конфигурацияи i3
cp config ~/.config/i3/config

# Нусхабардории скриптҳо
cp *.sh ~/.config/i3/
cp *.py ~/.config/i3/

# Додани иҷозати иҷро ба скриптҳо
chmod +x ~/.config/i3/*.sh
chmod +x ~/.config/i3/*.py
```

2. **Танзимоти клавиатура:**
```bash
# Танзимати забонҳо (English, Russian, Tajik)
setxkbmap -layout us,ru,tj -option 'grp:alt_shift_toggle'
```

3. **Бозоғозии i3:**
```bash
i3-msg reload
# ё
# барои бозоғозии пурра
i3-msg restart
```

## Хусусиятҳои махсус

### 🖥️ Танзимоти дупарчами монитор
- **HDMI-1**: Монитори асосӣ (2560x1440@120Hz)
- **eDP-1**: Монитори ноутбук (1680x1050)
- **Мухтас**: Автоматӣ танзим мекад ҳангоми пайваст кардан/ҷудо кардани HDMI

### ⌨️ Пуштибонии бисёрзабона
- Забонҳо: English (us), Russian (ru), Tajik (tj)
- Иваз кардан: `Alt+Shift`
- Индикатор: gxkb

### 🖼️ Мудирияти тасвирҳо
- Скриптҳои автоматӣ барои иваз кардани тасвирҳо
- GUI барои интихоби тасвир: `wallpaper-gui.py`
- Фармонҳо:
  - `wallpaper-next.sh` - тасвири навбатӣ
  - `wallpaper-prev.sh` - тасвири қаблӣ
  - `wallpaper-picker.sh` - интихоби тасвир

### 🔐 Қулфши экрани i3lock
- Ранг: 1d2021 ( Gruvbox dark )
- Пуштибонии забонҳо ҳангоми қулфшудан
- Иваз кардан: `Mod+l`

### 🌐 Танзимоти шабака
- nm-applet - индикатори Wi-Fi
- pasystray - идораи аудио
- blueman-applet - идораи Bluetooth

## Фармонҳои муфид

### Фармонҳои асосӣ:
- `Mod+Enter` - терминал нав
- `Mod+d` - dmenu ( барномаҳо )
- `Mod+Shift+q` - пӯшидани равзана
- `Mod+Shift+r` - бозоғозии i3
- `Mod+l` - қулф кардани экрани
- `Mod+Shift+e` - баромадан

### Фармонҳои workspace:
- `Mod+1-9` - гузариш ба workspace
- `Mod+Shift+1-9` - интиқоли равзана ба workspace

## Танзимоти иловагӣ

### Барои индикатори батарея:
Файли `~/.config/i3blocks/config`-ро таҳрир кунед ва илова намоед:
```
[battery]
command=~/.config/i3blocks/battery
interval=30
```

### Барои тағйири рангҳо:
Дар файлҳои `config` тағйир додани мутагиёсети ранг:
```bash
set $bg        #282828
set $fg        #ebdbb2
set $blue      #458588
# ва ғайра...
```

## Мушкилоти имконпазир

### Мушкили забон ҳангоми қулфшудан:
Агар забон ҳангоми ворид кардани парол иваз нашавад, тафтиш кунед:
```bash
# Тафтиши танзимати клавиатура
setxkbmap -query

# Бозсозии танзимот
setxkbmap -layout us,ru,tj -option 'grp:alt_shift_toggle'
```

### Мушкили мониторҳо:
```bash
# Бозсозии танзимати монитор
~/.config/i3/display_setup.sh
```

## Муаллиф

Конфигурацияи шахсии i3 бо пуштибонии забонҳои тоҷикӣ, русӣ ва англисӣ.
