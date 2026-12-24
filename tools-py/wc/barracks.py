#!/usr/bin/env python3
# The barracks (0x38a1d): background (file 5 block 0xC, image 0),
# the 8 slots of SAVEGAME.WLD (savegame.py; a used slot: its picture i + 1; its light 9, else 0xA),
# animated: the slots' blinking lights, a drop falling from the tap (a sound when it lands, then a
# splash), a flickering lamp; status line (the text of the zone under the mouse); a click, Enter or
# Space on a zone: a slot's (0x38943: load, save: savegame.py), 7 "Mission Hangar" (the mission), 8
# "Return to the Bar" (without a game: "Load a game first."), "View your medals" (the dress uniform,
# ending.uniform), "Exit to DOS". The original draws the
# scene into a buffer off the screen (9ED6) and copies it; here the scene is the screen itself (same
# pixels). Same conventions as bar.py.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bar  # noqa: E402
import cockpit  # noqa: E402
import ia  # noqa: E402
import pilots as P  # noqa: E402
import savegame  # noqa: E402
import wctext as T  # noqa: E402

BARRACKS_FILE, BARRACKS_BLOCK = 5, 0xC
SCENE = bar.SCENE
SCREEN = bar.SCREEN
STATUS_CTX = bar.STATUS_CTX
STATUS_DESC = bar.STATUS_DESC
ZONES = 0x1D12          # 21 entries of 10 bytes: value, x0, y0, x1, y1; end -1 (0-15 the slots)
TEXTS = 0x1E0C          # far pointer of each zone's text (2 per slot, then 16-19)
EMPTY_SLOT = 0x1E04     # far pointer: "Save this campaign  " (the text of an empty slot's zones)
PICTURES = 0x1DE4       # (x, y) of each slot's picture
DEFAULT_TEXT = bar.DEFAULT_TEXT
HANGAR, BAR, DOS, MEDALS = 16, 17, 18, 19
MISSION, BACK_TO_BAR, QUIT, FIRST, VIEW_MEDALS = 7, 8, "quit", "first", "medals"   # (a slot's zone k :
                                                                                    #  ("slot", k))


class Barracks:
    pass


def _image(m, x, y, s, i):
    bar._image(m, SCENE, x, y, s.background, i)


def _div(a, b):                          # 0x47c8 (signed, towards 0)
    q = abs(a) // b
    return -q if a < 0 else q


def slots_used(m):
    """0x381e3 for each slot: a game saved there (byte +0x11 of its 0x33C bytes)."""
    return [savegame.slot(m, i)[1] for i in range(8)]


def start(m):
    """0x38a1d until its loop: music 0x23; scene = the whole screen (0x36973); background (block
    0xC); status line (context 9900, zones 1D12, texts 1E0C); slots (0x37d83: each one's counter
    0xae23(13) and period 13 + 0xae23(12); drop off (-99), its countdown 20, splash ended (0x31),
    lamp on; 0x38385: used or not, texts) ; the scene (0x38429) ; mouse at (160, 100). -> state."""
    s = Barracks()
    m.display(0x3F764, 0x23)
    m.display(0x7EEB, 0x23, 2, 1)
    for k, v in enumerate((0xA000, m.w(SCREEN + 2), 0, 0, 0x13F, 0xC7, 0, 0xA000)):
        m.sw(SCENE + 2 * k, v)
    m.d[SCENE:SCENE + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    bar._desc_full(m, SCENE)
    m.d[STATUS_DESC:STATUS_DESC + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    m.display(0x3EEDA, 0)
    s.background = m.display_l(0x72DB, BARRACKS_FILE, BARRACKS_BLOCK, 0)
    m.sw(0x98F8, ZONES)
    m.sw(0x98FA, TEXTS)
    m.sw(0x98FC, m.w(DEFAULT_TEXT))
    m.sw(0x9900, STATUS_DESC)
    m.sw(0x990C, 0xA8A6)
    m.sw(0x990E, 0xA8A6)
    m.sb(0x9910, 2)
    m.sb(0xA8A6, 0)
    cockpit.F_74e5(m, STATUS_CTX, 0, m.b(0x2E17) & 0xFF, 0xFF)
    m.sw(0x98F6, 0)
    s.count, s.period, s.last = [0] * 8, [0] * 8, [0] * 8
    for i in range(8):
        s.count[i] = ia.F_ae23(m, 0xD, 0)
        s.period[i] = ia.F_ae23(m, 0xC, 0) + 0xD
    s.drop_y, s.drop_v, s.drop_wait, s.splash = -99, 0, 0x14, 0x31
    s.lamp_count, s.lamp, s.tick, s.text = 0, 1, 0, 0
    s.medal_t = 0                        # (the last time the medals were seen : [bp-0xa])
    savegame.open_file(m)
    s.used = savegame.slot_texts(m)
    scene(m, s)
    for a, v in ((0x84A4, 0xA0), (0x84A6, 0x64), (0x84EE, 0xA0), (0x84F0, 0x64)):
        m.sw(a, v)
    return s


def scene(m, s):
    """0x38429: the background, each slot's light 0xA, or its picture and light 9 when used."""
    _image(m, 0, 0, s, 0)
    for i in range(8):
        light = 0xA
        if s.used[i]:
            _image(m, m.w(PICTURES + 4 * i), m.w(PICTURES + 4 * i + 2), s, i + 1)
            light = 9
        _image(m, 0x8F + (i % 2) * 0x1F, 0xA7 + (i // 2) * 5, s, light)


def slot_end(m, s):
    """End of 0x38943: the slots' texts (0x38385), the scene (0x38429)."""
    s.used = savegame.slot_texts(m)
    scene(m, s)


def step(m, s):
    """0x389f0, every 2 ticks of 60 Hz: 0x384d0 (the lights' panel 0x19, the tap's wall 0x24),
    0x38517 (t = [84B4] / 3), then the status line (0x36875)."""
    _image(m, 0x93, 0xA7, s, 0x19)
    _image(m, 0x130, 0x90, s, 0x24)
    t = (m.l(0x84B4) & 0xFFFFFFFF) // 3
    for i in range(8):
        f = 0xB
        if s.used[i]:
            if t // 4 != s.last[i]:      # (5 times a second: the counter, back to 0 every period)
                s.last[i] = t // 4
                s.count[i] += 1
                if s.last[i] % s.period[i] == 0:
                    s.count[i] = 0
            f = 0x18 - s.count[i] if s.count[i] < 0xD else 0x18
        _image(m, 0x94 + (i % 2) * 0xE, 0xA6 + (i // 2) * 5, s, f)
    if s.tick != t:                      # (20 times a second: the drop; the word kept, sign-extended)
        s.tick = ia.m16(t)
        s.drop_wait -= 1
        if s.drop_wait == 0:
            s.drop_y, s.drop_v = -5, 3
        if s.drop_y != -99:
            s.drop_y += s.drop_v
            s.drop_v += 1
            if s.drop_y > 0x73:
                s.drop_y, s.splash, s.drop_wait = -99, 0x25, 0x14
                cockpit.sound(m, 0x62E, 0, 0, 0x7F, 0x78, 1, 0xA)
    if s.drop_y != -99:
        _image(m, 0x12A, s.drop_y, s, _div(s.drop_y, 0x28) + 0x1B)
        _image(m, 0x131, 0x2E, s, 0x23)
    if s.splash != 0x31:
        _image(m, 0x12A, 0x8B, s, s.splash)
        s.splash += 1
    if s.lamp_count:                     # (the lamp flickers for 2-17 steps, now and then)
        s.lamp ^= 1
        s.lamp_count -= 1
        if s.lamp_count == 0 and ia.F_ae23(m, 0x64, 0) < 0x5A:
            s.lamp = 1
    elif ia.F_ae23(m, 0x46, 0) == 0:
        s.lamp_count = ia.F_ae23(m, 0xF, 0) + 2
    _image(m, 0x2D, 0, s, 0x31 if s.lamp else 0x1A)
    status(m, s)


def status(m, s):
    """The text of the zone under the mouse (0x7038: [98FC], else " "); when it changes, the
    background of the status line (image 0x32); the text centred at y 0xBC (0x36875)."""
    k = zone_at(m, m.w(0x84EE), m.w(0x84F0))
    t = m.w(TEXTS + 4 * k) & 0xFFFF if k >= 0 else 0
    if not t:
        t = m.w(DEFAULT_TEXT) & 0xFFFF
    s.cursor = m.w(ZONES + 10 * k) if k >= 0 else 0
    if t != s.text:
        s.text = t
        _image(m, 0x13F, 0xC7, s, 0x32)
    m.d[0x9772:0x9772 + 0x40] = (bytes(m.d[t:m.d.index(0, t) + 1]) + bytes(0x40))[:0x40]
    T.F_d820(m, STATUS_CTX)
    if bar._has_screen(m):
        T.F_109b2(m, cockpit.string_ds(m, 0x1C18), 0, 0xBC, 0x9772)
    else:
        m.display(0x109B2, 0x1C18, 0, 0xBC, 0x9772)


def zone_at(m, x, y):
    """The last zone holding (x, y) (bounds included), or -1."""
    k, found = 0, -1
    while m.w(ZONES + 10 * k) != -1:
        e = ZONES + 10 * k + 2
        if m.w(e) <= x <= m.w(e + 4) and m.w(e + 2) <= y <= m.w(e + 6):
            found = k
        k += 1
    return found


def click(m, s, x, y):
    """A click, Enter or Space at (x, y) (0x3693e: the first zone holding it) -> ("slot", k) (0x38943:
    savegame.begin), MISSION ("Mission Hangar", with a game loaded: [300C]), BACK_TO_BAR (likewise;
    without a game, FIRST: 0x38061, "Load a game first."), QUIT ("Exit to DOS"; the original asks
    first, 0x38812), VIEW_MEDALS (with a game; else FIRST), or None."""
    k = 0
    while m.w(ZONES + 10 * k) != -1:
        e = ZONES + 10 * k + 2
        if m.w(e) <= x <= m.w(e + 4) and m.w(e + 2) <= y <= m.w(e + 6):
            break
        k += 1
    else:
        return None
    if k < 16:
        return ("slot", k)
    if k == DOS:
        return QUIT
    if k not in (HANGAR, BAR, MEDALS):
        return None
    if m.w(0x300C) == 0:
        return FIRST
    return {HANGAR: MISSION, BAR: BACK_TO_BAR, MEDALS: VIEW_MEDALS}[k]


def medals_start(m, s):
    """"View your medals" with a game (0x38be4): the mission's data (0x3601a(C256, C255): the subtitle's
    system and date); unless the double click's delay ([84C0] ticks of [84B4]) has not passed since the
    last time (-> 0): the screen filled with 2E16 (98B8), the scene the screen from line 24 (Falcon; the
    original: 9ED6 cut at y 0x7F; the screen's clipping lines 24 to 151: 0x542b's), the dress uniform
    with the medals and ribbons and its subtitle (ending.uniform: 0x33479 until its key) -> 1."""
    import ending
    import mission
    mission.F_3601a(m, mission._s8(m.b(0xC256)), mission._s8(m.b(0xC255)))
    if ia.s32(m.l(0x84B4) - s.medal_t) <= ia.s32(m.l(0x84C0)):
        return 0
    m.display(0x542B)
    ending.uniform(m)
    return 1


def medals_end(m, s):
    """After its key: the time kept; the screen filled with 2E16; the whole screen's clipping, the scene the
    whole screen again; the scene (0x38429), a step (0x389f0)."""
    s.medal_t = m.l(0x84B4) & 0xFFFFFFFF
    if bar._has_screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    m.sw(0x9EA8, 0)
    m.sw(0x9EAC, 0xC7)
    m.d[SCENE:SCENE + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    bar._desc_full(m, SCENE)
    scene(m, s)
    step(m, s)


def finish(m, s):
    """End (0x38cf4): slot texts released (0x37eae), background, font, music."""
    m.display(0x10612, s.background)
    m.display(0x7550, 0)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x23)

