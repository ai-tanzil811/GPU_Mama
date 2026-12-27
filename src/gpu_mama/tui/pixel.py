"""Pixel-art widgets for the terminal: block-character banner, animated rocket scene, small helpers.

Everything is drawn with Unicode half-block characters (▀ ▄ █) and truecolor styles, so it works in
any modern terminal (Windows Terminal, iTerm2, GNOME Terminal, VS Code terminal, ...).
"""
import math

from rich.align import Align
from rich.console import Group
from rich.text import Text
from textual.widgets import Static

# --------------------------------------------------------------------------- palette
ACCENT = "#6366f1"
ACCENT2 = "#22d3ee"
COLORS = {
    "bg": "#070b18",
    "panel": "#0d1428",
    "panel2": "#111a33",
    "border": "#26345c",
    "text": "#e8eeff",
    "muted": "#8b97b8",
    "ok": "#34d399",
    "warn": "#fbbf24",
    "err": "#f87171",
    "accent": ACCENT,
    "accent2": ACCENT2,
}

BANNER_CYCLE = ["#818cf8", "#6366f1", "#4f8ff7", "#22d3ee", "#38bdf8", "#a78bfa", "#6366f1"]

# --------------------------------------------------------------------------- 5x7 pixel font
_FONT_SRC = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".###./#...#/#..../#..../#..../#...#/.###.",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".###./#...#/#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": ".###./..#../..#../..#../..#../..#../.###.",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#...#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#...#/#.#.#/##.##/#...#",
    "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "0": ".###./#...#/#..##/#.#.#/##..#/#...#/.###.",
    "1": "..#../.##../..#../..#../..#../..#../.###.",
    "2": ".###./#...#/....#/...#./..#../.#.../#####",
    "3": "####./....#/....#/.###./....#/....#/####.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": ".###./#..../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../.#.../.#.../.#...",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/....#/.###.",
    "!": "..#../..#../..#../..#../..#../...../..#..",
    "?": ".###./#...#/....#/...#./..#../...../..#..",
    "-": "...../...../...../#####/...../...../.....",
    ".": "...../...../...../...../...../..##./..##.",
    ":": "...../..#../..#../...../..#../..#../.....",
    "/": "....#/...#./...#./..#../.#.../.#.../#....",
    " ": "...../...../...../...../...../...../.....",
}
FONT = {k: v.split("/") for k, v in _FONT_SRC.items()}


def banner_grid(text, height=9):
    """Return a grid (height rows x width cols) of booleans for the text in our 5x7 pixel font."""
    text = str(text or "").upper()
    glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
    width = max(1, len(glyphs) * 6 - 1)
    top = max(0, (height - 7) // 2)
    grid = [[False] * width for _ in range(height)]
    x = 0
    for glyph in glyphs:
        for gy in range(7):
            row = glyph[gy]
            for gx in range(5):
                if row[gx] == "#":
                    y = gy + top
                    if 0 <= y < height and x + gx < width:
                        grid[y][x + gx] = True
        x += 6
    return grid


def grid_to_lines(grid, color_fn):
    """Render a grid of colors (or None) to half-block Rich Text lines."""
    lines = []
    height = len(grid)
    if height == 0:
        return lines
    width = len(grid[0]) if height else 0
    for y in range(0, height, 2):
        top_row = grid[y]
        bot_row = grid[y + 1] if y + 1 < height else [None] * width
        last = -1
        for x in range(width):
            if top_row[x] or bot_row[x]:
                last = x
        text = Text(no_wrap=True, overflow="crop")
        for x in range(last + 1):
            top = top_row[x]
            bot = bot_row[x]
            if top and bot:
                if top == bot:
                    text.append("█", style=top)
                else:
                    text.append("▀", style="%s on %s" % (top, bot))
            elif top:
                text.append("▀", style=top)
            elif bot:
                text.append("▄", style=bot)
            else:
                text.append(" ")
        lines.append(text)
    return lines


def banner_lines(text, frame=0, width_pad=0):
    """Shimmering gradient pixel banner as a list of Rich Text lines (no centering)."""
    base = banner_grid(text)
    grid = []
    for y, row in enumerate(base):
        colors = []
        for x, on in enumerate(row):
            if on:
                colors.append(BANNER_CYCLE[(x + frame) % len(BANNER_CYCLE)])
            else:
                colors.append(None)
        grid.append(colors)
    return grid_to_lines(grid, None)


def banner_renderable(text, frame=0):
    lines = banner_lines(text, frame)
    return Align.center(Group(*lines))


# --------------------------------------------------------------------------- rocket scene
ROCKET = [
    ".......rr......",
    "......rrrr.....",
    "......rwwr.....",
    ".....rrwwrr....",
    "....rwwwwwwr...",
    "....rwccccwr...",
    "....rwccccwr...",
    "....rwwwwwwr...",
    "...rrwwwwwwrr..",
    "..rrdwwwwwwdrr.",
    ".rrddrwwwwrddr.",
    ".rdddrwwwwrddd.",
    "..rrrwwwwwwrrr.",
    "....rrrrrrrr...",
    ".....rroorr....",
]
ROCKET_COLORS = {
    "r": "#f43f5e",
    "w": "#f8fafc",
    "c": "#22d3ee",
    "d": "#64748b",
    "g": "#94a3b8",
    "o": "#fb923c",
    "y": "#fde047",
    "f": "#f97316",
}
FLAME_FRAMES = [
    ["..y..", ".yoy.", ".ofo."],
    [".yyy.", ".yoy.", "..f.."],
    ["..y..", ".yoy.", ".ofo."],
    [".yyy.", ".yoy.", "..f.."],
    ["..y..", ".yoy.", ".fof."],
    [".yyy.", ".yoy.", "..f.."],
]

SCENE_W = 58
SCENE_H = 22
_STARS = [
    (3, 1, 0, 0), (12, 0, 2, 1), (20, 3, 1, 0), (29, 1, 3, 0), (37, 0, 2, 1), (45, 2, 4, 0),
    (53, 1, 1, 1), (7, 8, 2, 1), (16, 12, 0, 0), (25, 9, 3, 1), (48, 7, 1, 0), (55, 11, 4, 1),
    (1, 15, 2, 0), (10, 19, 1, 1), (22, 17, 3, 0), (33, 20, 0, 1), (42, 15, 2, 0), (51, 19, 3, 1),
    (31, 5, 4, 0), (5, 4, 1, 1), (27, 13, 0, 0), (39, 10, 2, 1), (15, 5, 3, 1), (56, 4, 0, 0),
]


def scene_grid(t):
    w, h = SCENE_W, SCENE_H
    grid = [[None] * w for _ in range(h)]

    # scrolling, twinkling stars
    for sx, sy, phase, kind in _STARS:
        y = (sy + t) % h
        x = (sx + (t // 3 if kind else 0)) % w
        twinkle = (t + phase * 3) % 6
        if kind:
            color = "#e2e8f0" if twinkle < 3 else "#60a5fa"
        else:
            color = "#94a3b8" if twinkle < 2 else "#334155"
        grid[y][x] = color
        if twinkle == 0 and kind and y + 1 < h and x + 1 < w:
            # tiny sparkle cross
            pass

    # rocket (hovers with a gentle bob + sway)
    rx = (w - len(ROCKET[0])) // 2 + int(round(math.sin(t / 5.0) * 2))
    ry = 1 + int(round(math.sin(t / 4.0) * 1.0))
    for dy, row in enumerate(ROCKET):
        for dx, ch in enumerate(row):
            if ch == ".":
                continue
            y = ry + dy
            x = rx + dx
            if 0 <= y < h and 0 <= x < w:
                grid[y][x] = ROCKET_COLORS[ch]

    # flickering flame right under the engines (rocket row 14 + 1)
    flame = FLAME_FRAMES[(t // 1) % len(FLAME_FRAMES)]
    fx = rx + 5
    fy = ry + len(ROCKET)
    for dy, row in enumerate(flame):
        for dx, ch in enumerate(row):
            if ch == ".":
                continue
            y = fy + dy
            x = fx + dx
            if 0 <= y < h and 0 <= x < w:
                grid[y][x] = ROCKET_COLORS[ch]

    # soft launch pad / orbit line at the bottom (two rows)
    for x in range(4, w - 4):
        grid[h - 2][x] = "#1e293b"
        if x % 7 < 3:
            grid[h - 1][x] = "#172036"
    return grid


def scene_renderable(t, show_hint=True):
    lines = grid_to_lines(scene_grid(t), None)
    if show_hint:
        lines.append(Text(""))
        lines.append(Text("   lift-off in 3... 2... 1...", style="italic #7c8db5"))
    return Align.center(Group(*lines))


# --------------------------------------------------------------------------- widgets
class PixelBanner(Static):
    """Animated shimmering pixel-font banner."""

    def __init__(self, text="GPU MAMA", interval=0.18, **kwargs):
        super().__init__(**kwargs)
        self.banner_text = text
        self._interval = interval
        self._frame = 0
        self._timer = None

    def on_mount(self):
        self._render_frame()
        self._timer = self.set_interval(self._interval, self._tick)

    def on_unmount(self):
        if self._timer:
            self._timer.stop()

    def _tick(self):
        try:
            if not self.display or not self.is_mounted:
                return
        except Exception:
            return
        self._frame += 1
        self._render_frame()

    def _render_frame(self):
        self.update(banner_renderable(self.banner_text, self._frame))


class RocketScene(Static):
    """Animated pixel-art rocket lifting off through scrolling stars."""

    def __init__(self, interval=0.14, show_hint=False, **kwargs):
        super().__init__(**kwargs)
        self._interval = interval
        self._show_hint = show_hint
        self._frame = 0
        self._timer = None

    def on_mount(self):
        self._render_frame()
        self._timer = self.set_interval(self._interval, self._tick)

    def on_unmount(self):
        if self._timer:
            self._timer.stop()

    def _tick(self):
        try:
            if not self.display or not self.is_mounted:
                return
        except Exception:
            return
        self._frame += 1
        self._render_frame()

    def _render_frame(self):
        self.update(scene_renderable(self._frame, show_hint=self._show_hint))


def pixel_rule(width=40, color=ACCENT, dim=ACCENT2):
    """A small decorative pixel-style divider line."""
    text = Text(no_wrap=True, overflow="crop")
    text.append("━" * max(4, width), style=color)
    return text
