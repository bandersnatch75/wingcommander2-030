#!/usr/bin/env python3
# Title menu (second part of 0x3cb5a; the attract demo before it, and the joystick calibration
# reached from the menu, are not modelled): buttons of TITLE.VGA block 4 on a cleared screen,
# mouse cursor (ARROW.VGA block 0: image 1 over a button, 0 elsewhere), choice by mouse click,
# S, C, Enter or Space; Secret Missions without their files: a message until a key. Same
# conventions as mission.py (Mem: DGROUP little-endian; boundaries: m.display). Without a
# screen (bench), drawing is skipped.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cockpit  # noqa: E402
import images  # noqa: E402
import pilots as P  # noqa: E402
import wctext as T  # noqa: E402

TITLE_FILE = 9          # TITLE.VGA: block 4 = the buttons
BUTTON_BLOCK = 4
START, CONTINUE, SECRET = 0, 1, 2          # button images (and the value 0x3cb5a returns)
BUTTONS = 0x2797        # entries of 10 bytes: value, x0, y0, x1, y1 (zone, 0xd306); end -1
SCREEN = 0x9EA2
WHOLE = 0xA83C          # descriptor of the whole screen (0x3fd1b)
SECRET_TEXT = 0x2668    # the text "secret missions not present"
KEY_ENTER, KEY_S, KEY_C, KEY_SPACE = 0x1C, 0x1F, 0x2E, 0x39
CLICK, KEY = 2, 3       # event kinds (0xe990)


def slots(saved):
    """Buttons shown (0x37c7e: a saved game in one of the 8 slots): 0, 1, 2, or 0, 2."""
    return [START, CONTINUE, SECRET] if saved else [START, SECRET]


def _has_screen(m):
    return hasattr(m, "ram")


def _block(m):
    return m.title_buttons                # (the original: a local of 0x3cb5a)


def _zone(m, k, image):
    """0xd306: zone of button k = rectangle of its image around (x, y) of its entry (extents:
    right, left, top, bottom)."""
    e = BUTTONS + 10 * k + 2
    x, y = m.w(e), m.w(e + 2)
    b = m.collection(_block(m))
    o = images.collection(b)[image]
    right, left, top, bottom = (images.word(b, o + 2 * j, True) for j in range(4))
    m.sw(e, x - left)
    m.sw(e + 2, y - top)
    m.sw(e + 4, x + right)
    m.sw(e + 6, y + bottom)


def draw(m, shown):
    """Screen cleared (2E16), buttons drawn at their entries."""
    if not _has_screen(m):
        return
    P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    for k, image in enumerate(shown):
        e = BUTTONS + 10 * k + 2
        P.tm_image(m, SCREEN, m.w(e), m.w(e + 2), _block(m), image)


def start(m, saved):
    """Entry of the menu: 0x4a2df once (27D1; a valid date: no effect), buttons (TITLE.VGA block 4),
    zones (third entry cut when two buttons: 27AB), screen (8501), cursor at (160, 100). -> buttons
    shown."""
    m.sw(0x27D1, 1)
    m.title_buttons = m.display_l(0x72DB, TITLE_FILE, BUTTON_BLOCK, 0)
    shown = slots(saved)
    for k, image in enumerate(shown):
        _zone(m, k, image)
    if len(shown) < 3:
        m.sw(BUTTONS + 20, -1)
    draw(m, shown)
    m.sw(0x8501, SCREEN)
    for a, v in ((0x84A4, 0xA0), (0x84A6, 0x64), (0x84EE, 0xA0), (0x84F0, 0x64)):
        m.sw(a, v)
    return shown


def under(m, x, y):
    """Entry whose zone holds (x, y) (0xd4f6: bounds included) -> its index, or -1 (0x3693e)."""
    k = 0
    while m.w(BUTTONS + 10 * k) != -1:
        e = BUTTONS + 10 * k + 2
        if m.w(e) <= x <= m.w(e + 4) and m.w(e + 2) <= y <= m.w(e + 6):
            return k
        k += 1
    return -1


def cursor(m):
    """Cursor image (0x3cb0c): the value of the entry under the mouse (1 on a button), else 0."""
    k = under(m, m.w(0x84A4), m.w(0x84A6))
    return m.w(BUTTONS + 10 * k) if k >= 0 else 0


def event(m, shown, kind, key=0, x=0, y=0):
    """One event (0xe990: kind, key code, mouse position) -> the button chosen (START, CONTINUE,
    SECRET), "secret" (Secret Missions without their files: secret_message, then redraw), or
    None. Click, Enter or Space: the button under the mouse; S: the first; C: the second, when
    there are three."""
    if kind == KEY:
        if key not in (KEY_ENTER, KEY_S, KEY_C, KEY_SPACE):
            return None                  # (0x7ba1: other keys)
        k = -1
        if key == KEY_S:
            k = 0
        elif key == KEY_C and len(shown) == 3:
            k = 1
        if k == -1:
            k = under(m, x, y)
    elif kind == CLICK:
        k = under(m, x, y)
    else:
        return None
    if k < 0:
        return None
    image = shown[k]
    if image != SECRET:
        return image
    return SECRET if m.w(0x9A8A) else "secret"


def secret_message(m):
    """Secret Missions without their files: screen cleared, the text 2668 centred from y 30 in
    the context A890 (font 0, colours 2E17 / 2E16) ; then a key (60 ticks at least: 0xee36)."""
    if not _has_screen(m):
        return
    P.tm_fill(m, WHOLE, m.b(0x2E16) & 0xFF)
    cockpit.F_74e5(m, 0xA890, 0, m.b(0x2E17) & 0xFF, m.b(0x2E16) & 0xFF)
    T.F_d83e(m, 0x1E, 0)                 # (0xd872 before: the top left of its area, replaced)
    m.sb(0xA8A0, 2)
    T.F_109b2(m, b"%s%P", SECRET_TEXT)
    m.display(0x7550, 0)


def redraw(m, shown):
    """After the message: screen cleared, buttons redrawn."""
    if _has_screen(m):
        P.tm_fill(m, WHOLE, m.b(0x2E16) & 0xFF)
        for k, image in enumerate(shown):
            e = BUTTONS + 10 * k + 2
            P.tm_image(m, SCREEN, m.w(e), m.w(e + 2), _block(m), image)


def finish(m):
    """End of the menu: buttons released, fade to 2E16 (0xee9b), screen filled, palette restored
    (0xcc00)."""
    m.display(0x10612, _block(m))
    m.display(0xEE9B, 1, m.b(0x2E16) & 0xFF, SCREEN)
    if _has_screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    m.display(0xCC00)


def draw_cursor(m, shown=None):
    """Cursor drawn into the screen at the mouse (the original's mouse library: under it saved
    and restored; here for comparing with captures of the original)."""
    P.tm_image(m, SCREEN, m.w(0x84A4), m.w(0x84A6), m.l(0x84F7), cursor(m))


def play(m, saved, events):
    """The whole menu for a list of events (kind, key, x, y) -> button chosen, or None if the
    events end first."""
    shown = start(m, saved)
    for ev in events:
        if ev[0] == "move":
            m.sw(0x84A4, ev[1])
            m.sw(0x84A6, ev[2])
            continue
        r = event(m, shown, *ev)
        if r == "secret":
            secret_message(m)
            redraw(m, shown)
        elif r is not None:
            finish(m)
            return r
    return None

