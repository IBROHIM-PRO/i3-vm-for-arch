#!/usr/bin/env python3
"""
Wallpaper Picker — rofi-style modal
- Vertical list: thumbnail + name per row
- 10 items visible, scroll/pagination loads more
- Toggle switch ON/OFF for auto-rotate
- Next / Prev buttons
- Search bar
- Keyboard: Up/Down to navigate, Enter to apply, Escape to close
"""

import os
import subprocess
import signal
import tkinter as tk
from PIL import Image, ImageTk
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

# ── Config ────────────────────────────────────────────────────
# Wallpaper-Bank (optional, ~1 GB) plus the three wallpapers bundled with the repo.
WALLPAPER_DIRS = (Path.home() / "Wallpaper-Bank" / "wallpapers",
                  Path.home() / ".local" / "share" / "i3-wallpapers")
THUMB_DIR     = Path.home() / ".cache" / "wallpaper-thumbs"
CURRENT_FILE  = Path.home() / ".config" / "i3" / "current-wallpaper"
STATE_FILE    = Path.home() / ".config" / "i3" / "wallpaper-state"
DAEMON_PID    = Path.home() / ".config" / "i3" / "wallpaper-daemon.pid"
DAEMON_SCRIPT = Path.home() / ".config" / "i3" / "wallpaper-daemon.sh"

THUMB_W  = 300
THUMB_H  = 170
GRID_COLS = 4
GRID_ROWS = 3
PAGE     = GRID_COLS * GRID_ROWS  # 12 items per page
WIN_W    = GRID_COLS * (THUMB_W + 20) + 40
WIN_H    = GRID_ROWS * (THUMB_H + 20) + 180

from i3theme import P, font, icon as icon_path  # noqa: E402  shared Gruvbox look

BG       = P["bg0h"]
BG2      = P["bg0"]
BG_ROW   = P["bg0"]
BG_HOV   = P["bg2"]
BG_SEL   = P["purple"]      # ring around the selected / current wallpaper
FG       = P["fg"]
FG_DIM   = P["gray"]
ACCENT   = P["purple"]
GREEN    = P["green"]
RED_C    = P["red"]
BORDER   = P["bg1"]

# Fonts need a Tk root to resolve the installed family; set in WallpaperPicker.
FONT = FONT_B = FONT_SM = FONT_TITLE = None
_IMAGES = {}


def tk_icon(key, size=24):
    path = icon_path(key, size)
    if not path:
        return None
    if path not in _IMAGES:
        try:
            _IMAGES[path] = tk.PhotoImage(file=path)
        except tk.TclError:
            return None
    return _IMAGES[path]

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


# ── Helpers ───────────────────────────────────────────────────

def all_wallpapers():
    walls = []
    for p in sorted(p for d in WALLPAPER_DIRS if d.is_dir() for p in d.rglob("*")):
        if p.is_file() and p.suffix.lower() in EXTS:
            walls.append(p)
    return walls


def make_thumb(src: Path) -> Image.Image:
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    cache = THUMB_DIR / (src.stem + ".png")
    if cache.exists():
        return Image.open(cache).convert("RGB")
    try:
        img = Image.open(src).convert("RGB")
        
        # For modal display, use faster processing with lower quality
        # Resize first with faster method, then fit to canvas
        img.thumbnail((THUMB_W * 2, THUMB_H * 2), Image.Resampling.BILINEAR)
        
        # Calculate the aspect ratios
        img_aspect = img.width / img.height
        thumb_aspect = THUMB_W / THUMB_H

        if img_aspect > thumb_aspect:
            # Image is wider than thumbnail, fit by width
            new_width = THUMB_W
            new_height = int(THUMB_W / img_aspect)
        else:
            # Image is taller than thumbnail, fit by height
            new_height = THUMB_H
            new_width = int(THUMB_H * img_aspect)

        img = img.resize((new_width, new_height), Image.Resampling.BILINEAR)

        new_img = Image.new("RGB", (THUMB_W, THUMB_H), (40, 40, 40))
        paste_x = (THUMB_W - new_width) // 2
        paste_y = (THUMB_H - new_height) // 2
        new_img.paste(img, (paste_x, paste_y))
        
        # Save with lower quality for faster loading
        new_img.save(cache, "PNG", quality=85, optimize=True)
        return new_img
    except Exception:
        return Image.new("RGB", (THUMB_W, THUMB_H), (40, 40, 40))


def set_wallpaper(path: Path):
    subprocess.Popen(["feh", "--bg-scale", "--no-fehbg", str(path)])
    CURRENT_FILE.write_text(str(path))
    # Show the picture, not the moving wallpaper.
    subprocess.Popen([str(Path.home() / ".config/i3/live-wallpaper.py"), "static"])


def get_current():
    try:
        p = Path(CURRENT_FILE.read_text().strip())
        return p if p.exists() else None
    except Exception:
        return None


def is_daemon_running():
    try:
        pid = int(DAEMON_PID.read_text().strip())
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def start_daemon():
    STATE_FILE.write_text("on")
    subprocess.Popen(
        ["nohup", str(DAEMON_SCRIPT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def stop_daemon():
    STATE_FILE.write_text("off")
    try:
        pid = int(DAEMON_PID.read_text().strip())
        os.kill(pid, signal.SIGTERM)
        DAEMON_PID.unlink(missing_ok=True)
    except Exception:
        pass


# ── Toggle Switch Canvas Widget ───────────────────────────────

class ToggleSwitch(tk.Canvas):
    W, H = 72, 32

    def __init__(self, parent, state: bool, command=None, **kw):
        super().__init__(parent, width=self.W, height=self.H,
                         bg=BG2, highlightthickness=0, cursor="hand2", **kw)
        self._on      = state
        self._command = command
        self._anim_x  = None
        self.bind("<Button-1>", self._click)
        self._draw()

    def _draw(self):
        self.delete("all")
        r = self.H // 2
        if self._on:
            # green pill
            self.create_oval(0, 0, self.H, self.H, fill=GREEN, outline="")
            self.create_oval(self.W - self.H, 0, self.W, self.H,
                             fill=GREEN, outline="")
            self.create_rectangle(r, 0, self.W - r, self.H,
                                  fill=GREEN, outline="")
            # white knob — right side
            kx = self.W - r
            self.create_oval(kx - r + 4, 4, kx + r - 4, self.H - 4,
                             fill=P["fg"], outline="")
            self.create_text(14, self.H // 2, text="ON",
                             fill=P["bg0h"], font=font(8, "bold"))
        else:
            # grey pill
            self.create_oval(0, 0, self.H, self.H, fill=P["bg2"], outline="")
            self.create_oval(self.W - self.H, 0, self.W, self.H,
                             fill=P["bg2"], outline="")
            self.create_rectangle(r, 0, self.W - r, self.H,
                                  fill=P["bg2"], outline="")
            # white knob — left side
            kx = r
            self.create_oval(kx - r + 4, 4, kx + r - 4, self.H - 4,
                             fill=P["fg"], outline="")
            self.create_text(self.W - 16, self.H // 2, text="OFF",
                             fill=P["fg4"], font=font(8, "bold"))

    def _click(self, _=None):
        self._on = not self._on
        self._draw()
        if self._command:
            self._command(self._on)

    def set_state(self, state: bool):
        self._on = state
        self._draw()


# ── Main Window ───────────────────────────────────────────────

class WallpaperPicker(tk.Tk):
    def __init__(self):
        super().__init__()
        global FONT, FONT_B, FONT_SM, FONT_TITLE
        FONT, FONT_B, FONT_SM = font(10), font(11, "bold"), font(9)
        FONT_TITLE = font(13, "bold")
        self.title("Wallpaper Picker")
        self.configure(bg=BG)
        self.resizable(False, True)
        self.attributes("-type", "dialog")   # floating on i3

        self._all_walls: list[Path] = all_wallpapers()
        self._visible:   list[Path] = list(self._all_walls)
        self._thumbs:    dict       = {}
        self._photo_refs: list      = []
        self._sel_idx = 0
        self._offset  = 0          # pagination offset
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._scrolling = False    # prevent rapid scrolling during animation

        self._build_ui()
        self._center()
        self._render_page()
        self._preload_page()

        # Bind click-outside-to-close
        self.bind("<Button-1>", self._check_click_outside)
        self._canvas.bind("<Button-1>", self._check_click_outside)
        
        # Make the window grab focus and click events
        self.grab_set()

        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Left>",  lambda e: self._move_grid(-1, 0))
        self.bind("<Right>", lambda e: self._move_grid(1, 0))
        self.bind("<Up>",     lambda e: self._move_grid(0, -1))
        self.bind("<Down>",   lambda e: self._move_grid(0, 1))
        self.bind("<Return>", lambda e: self._apply_sel())
        self.bind("<Prior>",  lambda e: self._page(-1))   # PageUp
        self.bind("<Next>",   lambda e: self._page(1))    # PageDown

    def _check_click_outside(self, event):
        """Check if click was outside the window and close if so"""
        # Get window boundaries
        x1 = self.winfo_x()
        y1 = self.winfo_y()
        x2 = x1 + self.winfo_width()
        y2 = y1 + self.winfo_height()
        
        # Get click position (global coordinates)
        click_x = event.x_root
        click_y = event.y_root
        
        # Check if click is outside window bounds
        if not (x1 <= click_x <= x2 and y1 <= click_y <= y2):
            self.destroy()
        else:
            # If click is inside, don't propagate the event further
            return "break"

    # ── UI ────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Title bar ────────────────────────────────────────
        title_bar = tk.Frame(self, bg=BG, pady=14, padx=18)
        title_bar.pack(fill="x")

        logo = tk_icon("images", 32)
        if logo:
            tk.Label(title_bar, image=logo, bg=BG).pack(side="left", padx=(0, 10))
        tk.Label(title_bar, text="Wallpapers",
                 bg=BG, fg=FG, font=FONT_TITLE).pack(side="left")

        def icon_button(key, glyph, text, cmd, hover):
            img = tk_icon(key, 20)
            label = f" {text}" if text else ("" if img else glyph)
            btn = tk.Label(title_bar, text=label, image=img or "", compound="left",
                           bg=BG2, fg=FG, font=FONT, cursor="hand2", padx=10, pady=6)
            btn.bind("<Button-1>", lambda e: cmd())
            btn.bind("<Enter>", lambda e: btn.configure(bg=hover))
            btn.bind("<Leave>", lambda e: btn.configure(bg=BG2))
            return btn

        icon_button("close", "✕", "", self.destroy, P["red"]).pack(side="right", padx=(6, 0))
        icon_button("play", "▶", "Next", self._next_wall, BG_HOV).pack(side="right", padx=4)
        icon_button("history", "◀", "Prev", self._prev_wall, BG_HOV).pack(side="right", padx=4)

        # Toggle switch
        self._toggle = ToggleSwitch(
            title_bar, state=is_daemon_running(),
            command=self._on_toggle
        )
        self._toggle.configure(bg=BG)
        self._toggle.pack(side="right", padx=(8, 16))

        shuffle = tk_icon("shuffle", 20)
        tk.Label(title_bar, text=" Авто", image=shuffle or "", compound="left",
                 bg=BG, fg=FG_DIM, font=FONT_SM).pack(side="right")

        # ── Search bar ───────────────────────────────────────
        search_wrap = tk.Frame(self, bg=BG, padx=18, pady=4)
        search_wrap.pack(fill="x")

        search_bg = tk.Frame(search_wrap, bg=BG2, padx=12, pady=8)
        search_bg.pack(fill="x")

        search_img = tk_icon("search", 20)
        tk.Label(search_bg, text="" if search_img else "\uf002 ", image=search_img or "",
                 bg=BG2, fg=FG_DIM, font=FONT).pack(side="left", padx=(0, 8))

        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", self._on_search)
        self._entry = tk.Entry(search_bg, textvariable=self._search_var,
                               bg=BG2, fg=FG, insertbackground=FG,
                               font=FONT, relief="flat", bd=0)
        self._entry.pack(side="left", fill="x", expand=True)
        self._entry.focus_set()

        # ── Separator ────────────────────────────────────────
        tk.Frame(self, bg=BG, height=6).pack(fill="x")

        # ── List area ────────────────────────────────────────
        list_wrap = tk.Frame(self, bg=BG)
        list_wrap.pack(fill="both", expand=True)

        self._canvas = tk.Canvas(list_wrap, bg=BG, highlightthickness=0,
                                 width=WIN_W)
        self._sb = tk.Scrollbar(list_wrap, orient="vertical",
                                command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._sb.set)
        self._sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._list_frame = tk.Frame(self._canvas, bg=BG)
        self._win_id = self._canvas.create_window(
            (0, 0), window=self._list_frame, anchor="nw", width=WIN_W
        )
        self._list_frame.bind("<Configure>",
                              lambda e: self._canvas.configure(
                                  scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Button-4>",
                          lambda e: self._smooth_scroll(-1))  # Scroll up = previous page
        self._canvas.bind("<Button-5>",
                          lambda e: self._smooth_scroll(1))   # Scroll down = next page
        
        # Also bind to main window and list frame for better coverage
        self.bind("<Button-4>", lambda e: self._smooth_scroll(-1))
        self.bind("<Button-5>", lambda e: self._smooth_scroll(1))
        self._list_frame.bind("<Button-4>", lambda e: self._smooth_scroll(-1))
        self._list_frame.bind("<Button-5>", lambda e: self._smooth_scroll(1))

        # ── Status / pagination bar ───────────────────────────
        self._status_bar = tk.Frame(self, bg=BG2, pady=5, padx=12)
        self._status_bar.pack(fill="x", side="bottom")

        self._lbl_status = tk.Label(self._status_bar, text="",
                                    bg=BG2, fg=FG_DIM, font=FONT_SM)
        self._lbl_status.pack(side="left")

        self._lbl_page = tk.Label(self._status_bar, text="",
                                  bg=BG2, fg=FG_DIM, font=FONT_SM)
        self._lbl_page.pack(side="right")

        # page nav buttons
        tk.Button(self._status_bar, text="▲", bg=BG2, fg=FG,
                  relief="flat", font=FONT_SM, cursor="hand2",
                  command=lambda: self._page(-1)).pack(side="right", padx=2)
        tk.Button(self._status_bar, text="▼", bg=BG2, fg=FG,
                  relief="flat", font=FONT_SM, cursor="hand2",
                  command=lambda: self._page(1)).pack(side="right", padx=2)

    def _center(self):
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x  = (sw - WIN_W) // 2
        y  = (sh - WIN_H) // 2
        self.geometry(f"{WIN_W}x{WIN_H}+{x}+{y}")

    # ── Page rendering ────────────────────────────────────────

    def _render_page(self):
        for w in self._list_frame.winfo_children():
            w.destroy()
        self._grid_widgets = []

        page_walls = self._visible[self._offset: self._offset + PAGE]

        placeholder = ImageTk.PhotoImage(
            Image.new("RGB", (THUMB_W, THUMB_H), (45, 45, 45)))

        for local_idx, p in enumerate(page_walls):
            global_idx = self._offset + local_idx
            photo = self._thumbs.get(p, placeholder)

            row = local_idx // GRID_COLS
            col = local_idx % GRID_COLS

            # Create grid cell
            cell = tk.Frame(self._list_frame, bg=BG_ROW, cursor="hand2")
            cell.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")

            # Configure grid weights
            self._list_frame.grid_rowconfigure(row, weight=1)
            self._list_frame.grid_columnconfigure(col, weight=1)

            # thumbnail
            img_lbl = tk.Label(cell, image=photo, bg=BG_ROW, bd=0,
                               width=THUMB_W, height=THUMB_H)
            img_lbl.image = photo
            img_lbl.pack(padx=3, pady=3)   # 3px ring shows hover/selection colour

            # bind
            for w in (cell, img_lbl):
                w.bind("<Button-1>",
                       lambda e, gi=global_idx: self._on_click(gi))
                w.bind("<Enter>",
                       lambda e, li=local_idx: self._hover(li))
                w.bind("<Leave>",
                       lambda e, li=local_idx: self._unhover(li))

            self._grid_widgets.append((cell, img_lbl))

        self._canvas.yview_moveto(0)
        self._update_status()
        # highlight current
        cur = get_current()
        for li, p in enumerate(page_walls):
            if p == cur:
                self._set_cell_bg(li, BG_SEL)
                break
        # highlight selected if on this page
        local_sel = self._sel_idx - self._offset
        if 0 <= local_sel < len(self._grid_widgets):
            self._set_cell_bg(local_sel, BG_SEL)

    def _set_cell_bg(self, local_idx: int, color: str):
        if local_idx < 0 or local_idx >= len(self._grid_widgets):
            return
        cell, img_lbl = self._grid_widgets[local_idx]
        cell.config(bg=color)
        img_lbl.config(bg=color)

    def _hover(self, local_idx: int):
        global_idx = self._offset + local_idx
        if global_idx != self._sel_idx:
            self._set_cell_bg(local_idx, BG_HOV)

    def _unhover(self, local_idx: int):
        global_idx = self._offset + local_idx
        if global_idx == self._sel_idx:
            self._set_cell_bg(local_idx, BG_SEL)
        else:
            self._set_cell_bg(local_idx, BG_ROW)

    def _update_status(self):
        total  = len(self._visible)
        pg_cur = self._offset // PAGE + 1
        pg_tot = max(1, (total + PAGE - 1) // PAGE)
        self._lbl_status.config(
            text=f"Ҷамъ {total} расм")
        self._lbl_page.config(
            text=f"Саҳ {pg_cur} / {pg_tot}  ")

    # ── Thumbnail preloading (batch, non-blocking) ────────────

    def _preload_page(self):
        """Load all thumbnails for current page concurrently"""
        page_walls = self._visible[self._offset: self._offset + PAGE]
        
        # Submit all thumbnail loading tasks concurrently
        futures = []
        for global_idx, p in enumerate(page_walls):
            actual_idx = self._offset + global_idx
            if p not in self._thumbs:
                future = self._executor.submit(self._load_thumbnail_async, actual_idx, p)
                futures.append(future)
        
        # Start processing results as they complete
        for future in futures:
            future.add_done_callback(self._handle_thumbnail_loaded)
    
    def _load_thumbnail_async(self, global_idx: int, p: Path):
        """Load thumbnail in background thread"""
        try:
            img = make_thumb(p)
            photo = ImageTk.PhotoImage(img)
            return global_idx, photo
        except Exception:
            return None
    
    def _handle_thumbnail_loaded(self, future):
        """Handle completed thumbnail loading"""
        try:
            result = future.result()
            if result:
                global_idx, photo = result
                # Update UI on main thread
                self.after(0, lambda: self._update_thumbnail_display(global_idx, photo))
        except Exception:
            pass
    
    def _update_thumbnail_display(self, global_idx: int, photo):
        """Update thumbnail display on main thread"""
        if global_idx >= self._offset and global_idx < self._offset + PAGE:
            local_idx = global_idx - self._offset
            if 0 <= local_idx < len(self._grid_widgets):
                # Store in cache
                p = self._visible[global_idx]
                self._thumbs[p] = photo
                
                # Update display
                _, img_lbl = self._grid_widgets[local_idx]
                img_lbl.config(image=photo)
                img_lbl.image = photo

    # ── Interactions ──────────────────────────────────────────

    def _on_click(self, global_idx: int):
        self._sel_idx = global_idx
        # Check if we need to change page to show the selected item
        old_page = self._offset // PAGE
        new_page = global_idx // PAGE
        
        if new_page != old_page:
            self._offset = new_page * PAGE
            self._render_page()
            self._preload_page()
        else:
            self._refresh_highlight()
        self._apply_sel()

    def _apply_sel(self):
        if 0 <= self._sel_idx < len(self._visible):
            p = self._visible[self._sel_idx]
            set_wallpaper(p)
            self._lbl_status.config(text=f"✔  {p.name}")

    def _move_grid(self, dx: int, dy: int):
        """Move cursor in grid with smooth navigation and scrolling"""
        if not self._visible:
            return
            
        current_row = self._sel_idx // GRID_COLS
        current_col = self._sel_idx % GRID_COLS
        
        new_row = max(0, min(GRID_ROWS - 1, current_row + dy))
        new_col = max(0, min(GRID_COLS - 1, current_col + dx))
        
        new_idx = new_row * GRID_COLS + new_col
        
        # Calculate global position and check if we need to scroll
        global_new_idx = self._offset + new_idx
        
        if global_new_idx >= len(self._visible):
            return
            
        old_page = self._offset // PAGE
        new_page = global_new_idx // PAGE
        
        self._sel_idx = global_new_idx
        
        if new_page != old_page:
            # Smooth page transition
            self._offset = new_page * PAGE
            self._render_page()
            self._preload_page()
        else:
            self._refresh_highlight()

    def _refresh_highlight(self):
        # Calculate local index within current page
        local_idx = self._sel_idx - self._offset
        for li in range(len(self._grid_widgets)):
            gi = self._offset + li
            if gi == self._sel_idx:
                self._set_cell_bg(li, BG_SEL)
            else:
                self._set_cell_bg(li, BG_ROW)

    def _smooth_scroll(self, direction: int):
        """Smooth animated scrolling between pages"""
        if self._scrolling:
            return  # Prevent overlapping scroll animations
            
        total = len(self._visible)
        if total <= PAGE:
            return  # No scrolling needed if everything fits on one page
            
        max_off = max(0, ((total - 1) // PAGE) * PAGE)
        new_off = self._offset + direction * PAGE
        new_off = max(0, min(max_off, new_off))
        
        if new_off == self._offset:
            return  # Already at boundary
            
        self._scrolling = True
        self._animate_scroll(self._offset, new_off, 0)
    
    def _animate_scroll(self, start_offset: int, end_offset: int, step: int):
        """Animate the scroll transition"""
        steps = 8  # Number of animation steps
        if step >= steps:
            # Animation complete
            self._offset = end_offset
            self._sel_idx = end_offset
            self._render_page()
            self._preload_page()
            self._scrolling = False
            return
            
        # Calculate intermediate position with easing
        progress = (step + 1) / steps
        # Ease-in-out cubic function for smooth animation
        if progress < 0.5:
            eased = 4 * progress * progress * progress
        else:
            eased = 1 - pow(-2 * progress + 2, 3) / 2
            
        # Update visual feedback during animation
        progress_pct = int(progress * 100)        
        # Continue animation
        self.after(30, lambda: self._animate_scroll(start_offset, end_offset, step + 1))

    def _page(self, direction: int):
        """Page navigation for buttons (instant, no animation)"""
        total   = len(self._visible)
        max_off = max(0, ((total - 1) // PAGE) * PAGE)
        new_off = self._offset + direction * PAGE
        new_off = max(0, min(max_off, new_off))
        if new_off == self._offset:
            return
        self._offset  = new_off
        self._sel_idx = new_off
        self._render_page()
        self._preload_page()

    def _prev_wall(self):
        walls = self._all_walls
        cur   = get_current()
        if cur and cur in walls:
            idx = walls.index(cur)
            p   = walls[(idx - 1) % len(walls)]
        else:
            p = walls[-1] if walls else None
        if p:
            set_wallpaper(p)
            self._lbl_status.config(text=f"◀  {p.name}")

    def _next_wall(self):
        walls = self._all_walls
        cur   = get_current()
        if cur and cur in walls:
            idx = walls.index(cur)
            p   = walls[(idx + 1) % len(walls)]
        else:
            p = walls[0] if walls else None
        if p:
            set_wallpaper(p)
            self._lbl_status.config(text=f"▶  {p.name}")

    def _on_toggle(self, state: bool):
        if state:
            start_daemon()
        else:
            stop_daemon()

    # ── Search ────────────────────────────────────────────────

    def _on_search(self, *_):
        q = self._search_var.get().lower().strip()
        self._visible  = [p for p in self._all_walls
                          if q in p.name.lower()] if q else list(self._all_walls)
        self._offset   = 0
        self._sel_idx  = 0
        self._render_page()
        self.after(50, self._preload_page)


# ── Entry ─────────────────────────────────────────────────────

if __name__ == "__main__":
    app = WallpaperPicker()
    app.mainloop()
