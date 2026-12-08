"""UI building blocks for Pong: display, pixel digits, text input, etc.

Everything is plain white on black, like the original. The window is a fixed
800x600. F11 (or Alt+Enter) toggles fullscreen, which scales the same 800x600
picture up, so nothing about the layout ever changes.
"""


import sys
import pygame as pg

WIDTH, HEIGHT = 800, 600

WHITE = (255, 255, 255) # (255, 25, 255) LILLE ser lwk kul ut
BLACK = (0, 0, 0)
GREY = (140, 140, 140)
DIM = (70, 70, 70)

# -- display --

_fullscreen = False

def _set_mode(fullscreen):
    # SCALED needs a fresh window; reusing the old one can fail with
    # "failed to create renderer", so restart the display module first.
    pg.display.quit()
    pg.display.init()
    pg.display.set_caption("Pong")
    if fullscreen:
        try:
            return pg.display.set_mode((WIDTH, HEIGHT), pg.SCALED | pg.FULLSCREEN)
        except pg.error:
            # no renderer available (some drivers): plain fullscreen instead
            return pg.display.set_mode((WIDTH, HEIGHT), pg.FULLSCREEN)
    return pg.display.set_mode((WIDTH, HEIGHT))

def init_display():
    pg.display.set_caption("Pong")
    return _set_mode(False)

def surface():
    """Alwasy ask for current screen: togglig fullscreen replaces it"""
    return pg.display.get_surface()

THEMES = {"white": (255, 255, 255), "purple": (255, 25 ,255)}
_theme = "white"

def set_theme(name):
    global _theme
    if name in THEMES:
        _theme = name

def get_theme():
    return _theme

def present():
    """Show the fram in the chosen color. Use instead of pg.display.flip()"""
    tint = THEMES[_theme]
    if tint != (255, 255, 255):
        surface().fill(tint, special_flags=pg.BLEND_RGB_MULT)
    pg.display.flip()

def toggle_fullscreen():
    global _fullscreen
    _fullscreen = not _fullscreen
    return _set_mode(_fullscreen)

def handle_global_event(event):
    """Call this first for every event. Handles closing the window and fullscreen. Returns True when the event was used."""
    if event.type == pg.QUIT:
        pg.quit()
        sys.exit()
    if event.type == pg.KEYDOWN:
        alt_enter = event.key == pg.K_RETURN and event.mod & pg.KMOD_ALT
        if event.key == pg.K_F11 or alt_enter:
            toggle_fullscreen()
            return True
    return False

# -- text --
_FONT_NAMES = "consolas,couriernew,dejavusansmono,liberationmono,menlo,monospace"
_font_cache = {}

def font(size):
    if size not in _font_cache:
        _font_cache[size] = pg.font.SysFont(_FONT_NAMES, size, bold=True)
    return _font_cache[size]


def draw_text(surf, text, size, center=None, topleft=None, color=WHITE):
    img = font(size).render(text, True, color)
    rect = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
    surf.blit(img, rect)
    return rect

# ---------------- pixel glyphs (scores and logo) ----------------

_DIGITS = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "001", "001", "001"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
}

_LOGO = {
    "P": ("11111", "10001", "11111", "10000", "10000"),
    "O": ("01110", "10001", "10001", "10001", "01110"),
    "N": ("10001", "11001", "10101", "10011", "10001"),
    "G": ("01111", "10000", "10111", "10001", "01110"),
}

def _draw_glyphs(surf, text, glyphs, glyph_w, cx, y, px, color):
    total = len(text) * glyph_w * px + (len(text) - 1) * px
    x = cx - total // 2
    for ch in text:
        for row, bits in enumerate(glyphs[ch]):
            for col, bit in enumerate(bits):
                if bit == "1":
                    pg.draw.rect(surf, color, (x + col * px, y + row * px, px, px))
        x += glyph_w * px + px


def draw_score(surf, value, cx, y, px=10, color=WHITE):
    _draw_glyphs(surf, str(value), _DIGITS, 3, cx, y, px, color)


def draw_logo(surf, cx, y, px=16):
    _draw_glyphs(surf, "PONG", _LOGO, 5, cx, y, px, WHITE)


# ---------------- buttons and menus ----------------

def draw_button(surf, rect, label, selected, size=28):
    if selected:
        pg.draw.rect(surf, WHITE, rect)
        color = BLACK
    else:
        pg.draw.rect(surf, WHITE, rect, 2)
        color = WHITE
    draw_text(surf, label, size, center=rect.center, color=color)


def draw_title(surf, text):
    draw_text(surf, text, 44, center=(WIDTH // 2, 100))
    # a short dashed rule, like the centre line of the court
    for i in range(-4, 5):
        pg.draw.rect(surf, GREY, (WIDTH // 2 + i * 20 - 5, 145, 10, 4))


def draw_footer(surf, text):
    draw_text(surf, text, 18, center=(WIDTH // 2, HEIGHT - 28), color=GREY)


class Menu:
    """A vertical list of buttons. run() returns the value of the chosen item.
    Works with mouse, arrow keys/W/S + Enter. Escape returns `esc` if given."""

    BUTTON_W, BUTTON_H, GAP = 380, 56, 18

    def __init__(self, title, items, logo=False, esc=None):
        self.title = title
        self.items = items
        self.logo = logo
        self.esc = esc

    def _rects(self):
        top = 270 if self.logo else 200
        x = WIDTH // 2 - self.BUTTON_W // 2
        return [pg.Rect(x, top + i * (self.BUTTON_H + self.GAP), self.BUTTON_W, self.BUTTON_H)
                for i in range(len(self.items))]

    def run(self):
        clock = pg.time.Clock()
        selected = 0
        rects = self._rects()
        while True:
            for event in pg.event.get():
                if handle_global_event(event):
                    continue
                if event.type == pg.KEYDOWN:
                    if event.key in (pg.K_UP, pg.K_w):
                        selected = (selected - 1) % len(self.items)
                    elif event.key in (pg.K_DOWN, pg.K_s):
                        selected = (selected + 1) % len(self.items)
                    elif event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                        return self.items[selected][1]
                    elif event.key == pg.K_ESCAPE and self.esc is not None:
                        return self.esc
                elif event.type == pg.MOUSEMOTION:
                    for i, rect in enumerate(rects):
                        if rect.collidepoint(event.pos):
                            selected = i
                elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    for i, rect in enumerate(rects):
                        if rect.collidepoint(event.pos):
                            return self.items[i][1]

            screen = surface()
            screen.fill(BLACK)
            if self.logo:
                draw_logo(screen, WIDTH // 2, 80)
            else:
                draw_title(screen, self.title)
            for i, (rect, (label, _)) in enumerate(zip(rects, self.items)):
                draw_button(screen, rect, label, i == selected)
            draw_footer(screen, "Arrow keys and Enter, or click.  F11 toggles fullscreen.")
            present()
            clock.tick(60)


# ---------------- text input and messages ----------------

def _paste():
    try:
        if not pg.scrap.get_init():
            pg.scrap.init()
        data = pg.scrap.get_text()
        if isinstance(data, bytes):
            data = data.decode("utf-8", "ignore")
        return (data or "").replace("\x00", "").strip()
    except Exception:
        return ""


def text_prompt(title, prompt, default="", hint="", allowed=None, max_len=40, upper=False):
    """Full-screen text field. Returns the text, or None if the player goes back."""
    clock = pg.time.Clock()
    text = default
    box = pg.Rect(WIDTH // 2 - 220, 250, 440, 56)
    back = pg.Rect(WIDTH // 2 - 220, 360, 210, 56)
    ok = pg.Rect(WIDTH // 2 + 10, 360, 210, 56)
    while True:
        for event in pg.event.get():
            if handle_global_event(event):
                continue
            if event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    return None
                if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    if text.strip():
                        return text.strip()
                elif event.key == pg.K_BACKSPACE:
                    text = text[:-1]
                elif event.key == pg.K_v and event.mod & pg.KMOD_CTRL:
                    for ch in _paste():
                        if (allowed is None or ch in allowed) and len(text) < max_len:
                            text += ch.upper() if upper else ch
                elif event.unicode and event.unicode.isprintable():
                    ch = event.unicode.upper() if upper else event.unicode
                    if (allowed is None or ch in allowed) and len(text) < max_len:
                        text += ch
            elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                if back.collidepoint(event.pos):
                    return None
                if ok.collidepoint(event.pos) and text.strip():
                    return text.strip()

        screen = surface()
        screen.fill(BLACK)
        draw_title(screen, title)
        draw_text(screen, prompt, 24, center=(WIDTH // 2, 220), color=GREY)
        pg.draw.rect(screen, WHITE, box, 2)
        caret = "_" if (pg.time.get_ticks() // 500) % 2 == 0 else " "
        draw_text(screen, text + caret, 28, topleft=(box.x + 14, box.y + 13))
        if hint:
            draw_text(screen, hint, 18, center=(WIDTH // 2, 330), color=GREY)
        mouse = pg.mouse.get_pos()
        draw_button(screen, back, "Back", back.collidepoint(mouse))
        draw_button(screen, ok, "OK", ok.collidepoint(mouse))
        draw_footer(screen, "Enter to confirm, Escape to go back.")
        present()
        clock.tick(60)


def message_screen(title, lines=(), button="OK"):
    """Shows a message and waits for Enter, Escape, Space or a click."""
    clock = pg.time.Clock()
    rect = pg.Rect(WIDTH // 2 - 110, 440, 220, 56)
    while True:
        for event in pg.event.get():
            if handle_global_event(event):
                continue
            if event.type == pg.KEYDOWN and event.key in (
                    pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE, pg.K_SPACE):
                return
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and rect.collidepoint(event.pos):
                return
        screen = surface()
        screen.fill(BLACK)
        draw_title(screen, title)
        for i, line in enumerate(lines):
            draw_text(screen, line, 22, center=(WIDTH // 2, 230 + i * 34))
        draw_button(screen, rect, button, rect.collidepoint(pg.mouse.get_pos()))
        present()
        clock.tick(60)
