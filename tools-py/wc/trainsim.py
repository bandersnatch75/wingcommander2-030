#!/usr/bin/env python3
# TrainSim stages (0x419ee): the wave forced at the start of a new campaign ([3004]), "Victory"
# (0x3b5c1, fireworks 0x3ade0 / 0x3ae00) after the last wave, "Game Over" (0x3b755). Same
# conventions as mission.py (Mem: DGROUP little-endian; boundaries: m.display). Without a screen
# (bench), drawing is skipped.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cockpit  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import pilots as P  # noqa: E402
from ia import ldiv, m16, s32  # noqa: E402

VIEW = 0xA812
SCREEN_DESC = 0x9EA2
SPARKS = 0x9B1E         # 30 sparks of 12 bytes: frame (-1: free), x, y, colour 0-2, sound (long)
VICTORY, GAME_OVER = 0x251E, 0x2526     # texts ("Victory", "Game Over")


def _has_screen(m):
    return hasattr(m, "ram")


def forced_wave(m):
    """New campaign ([3004], after the launch 0x3b4ee of stage 2): time 100, D22C = byte [49EC +
    0x6F [BFF8]] + 1, D24E = 4, C430 = C988 = C432 = C98A = 0, next wave forced (660B = 2,
    0x312dd), time 25."""
    m.sw(0x9D96, 0x64)
    m.sb(0xD22C, m.b(0x49EC + 0x6F * m.w(0xBFF8)) + 1)
    m.sb(0xD24E, 4)
    for a in (0xC430, 0xC988, 0xC432, 0xC98A):
        m.sw(a, 0)
    m.sw(0x660B, 2)
    ia.F_312dd(m)
    m.sw(0x9D96, 0x19)


def _scaled_text(m, text, scale):
    """0x3e516: text centred at (3BE4, 3BE6), at the scale given."""
    if _has_screen(m):
        cockpit.F_3e516(m, text, m.w(0x3BE4), m.w(0x3BE6), scale)
    else:
        m.display(0x3E516, text, m.w(0x3BE4), m.w(0x3BE6), scale)


def F_3ade0(m):
    """Fireworks: the 30 sparks free."""
    for si in range(0x1E):
        m.sw(SPARKS + 12 * si, -1)


def F_3ae00(m, desc, n):
    """Fireworks drawn into desc (sparks n - 1 down to 0): image frame + 8 x colour of [9B1A] at (x,
    y); frame 1: a sound placed by x (0x7f - 0x7f x / 0x13f), its handle kept; after frame 7: free,
    sound released (0x8494). -> number of free sparks."""
    free = 0
    for si in range(n - 1, -1, -1):
        a = SPARKS + 12 * si
        if m.w(a) == -1:
            free += 1
            continue
        if _has_screen(m):
            P.tm_image(m, desc, m.w(a + 2), m.w(a + 4), m.l(0x9B1A), m16(m.w(a) + 8 * m.w(a + 6)))
        f = m.w(a)
        m.sw(a, f + 1)
        if f == 7:
            m.sw(a, -1)
            m.display(0x8494, m.w(a + 8), m.w(a + 0xA), si)
        elif m.w(a) == 1:
            pan = (0x7F - ldiv(m.w(a + 2) * 0x7F, 0x13F)) & 0xFF
            h = cockpit.sound(m, 0x63E, getattr(m, "ds", 0), 0, 0x7F, pan, si, 1)
            if getattr(m, "falcon", False):
                h = 0                        # (Falcon: no handle from its sound player)
            m.sw(a + 8, h & 0xFFFF)
            m.sw(a + 0xA, (h >> 16) & 0xFFFF if not getattr(m, "falcon", False) else 0)
    return free


def victory(m):
    """0x3b5c1, after the last wave: fireworks (TITLE.VGA block 0x11 in 9B1A, letters block 1 in
    9D60), 80 steps (0x6d7d): from the first image on, one chance in 8 (0x86b6(7)) a spark is born
    at random in the view (A81A, A81C), colour 0-2; images: fireworks, "Victory" growing (0xc800 /
    di, di from 500 to 100 by 10), view copied (0x53bb). (A key cuts it short: not modelled.)"""
    shown = 0
    F_3ade0(m)
    m.sl(0x9B1A, m.display_l(0x72DB, 9, 0x11, 0))
    m.sl(0x9D60, m.display_l(0x72DB, 9, 1, 0))
    di = 0x1F4
    m.sw(0xB0, 1)
    for _ in range(0x50):
        if ia.random(m, 7) == 0 and shown:
            for si in range(0x1E):
                a = SPARKS + 12 * si
                if m.w(a) == -1:
                    m.sw(a, 0)
                    m.sw(a + 2, ia.F_ae23(m, m.w(0xA81A), 0))
                    m.sw(a + 4, ia.F_ae23(m, m.w(0xA81C), 0))
                    m.sw(a + 6, ia.F_ae23(m, 2, 0))
                    break
        if mission.F_6d7d(m):
            shown = F_3ae00(m, VIEW, 0x1E)
            _scaled_text(m, VICTORY, ldiv(0xC800, di) & 0xFFFF)
            m.display(0x53BB)
            m.image()
        if di > 0x64:
            di -= 10
    m.display(0x10612, m.l(0x9D60))
    m.display(0x10612, m.l(0x9B1A))


def game_over(m):
    """0x3b755, the player lost: letters (9D60), the player explodes (0x2e449(0): debris 6600), view 4
    (6624), C42A = 100; camera at the debris + its forward axis x -0x2C00, axes copied (B1B6 ->
    B492), B792, 0x27c33(0x3D), 0x26f4a(CDBE), 0x2988d, 0x2a893; music 0x16; 80 steps, from the 21st
    "Game Over" growing (di from 700 to 100 by 10). (A key cuts it short: not modelled.)"""
    m.sl(0x9D60, m.display_l(0x72DB, 9, 1, 0))
    s = ia.F_2e449(m, 0) & 0xFF
    m.sb(0x6600, s)
    s = s - 256 if s > 127 else s
    m.sw(0x6624, 4)
    m.sw(0xC42A, 0x64)
    cam = ia.CAMERA_OBJECT
    d = [ia.fmul(c, -0x12C00) for c in m.vec(ia.FRONT + 12 * s)]   # (a local of 0x3b755)
    m.svec(ia.pv(cam), [s32(a + b) for a, b in zip(m.vec(ia.pv(s)), d)])
    m.svec(ia.TOP + 12 * cam, m.vec(ia.TOP + 12 * s))
    m.svec(ia.FRONT + 12 * cam, d)
    ia.F_27c33(m, cam)
    m.svec(ia.SPEED + 12 * cam, [0, 0, 0])
    ia.F_2988d(m)
    mission.F_2a893(m)
    m.display(0x7EEB, 0x16, 2, 1)
    di = 0x2BC
    m.sw(0xB0, 1)
    for si in range(0x50):
        if mission.F_6d7d(m):
            if si > 0x14:
                _scaled_text(m, GAME_OVER, ldiv(0xC800, di) & 0xFFFF)
            m.display(0x53BB)
            m.image()
        if di > 0x64:
            di -= 10
    m.display(0x7F11)
    m.display(0x10612, m.l(0x9D60))


# --- high scores (squadron TrainSim table) and new campaign reset ------------------------------------
TABLE = 0x9DB2          # 6 entries of 5 bytes: pilot (8: the player; 0xff: none), score (long)
PLAYER = 8


def _s8(v):
    return v - 256 if v & 0x80 else v


def _score(m, k):
    return s32(m.l(TABLE + 5 * k + 1))


def F_40a69(m, k, pilot, score):
    """Entry k = (pilot, score)."""
    m.sb(TABLE + 5 * k, pilot)
    m.sl(TABLE + 5 * k + 1, score & 0xFFFFFFFF)


def F_40b42(m, pilot):
    """-> entry of the pilot (searched from the last), or -1."""
    for k in range(5, -1, -1):
        if _s8(m.b(TABLE + 5 * k)) == pilot:
            return k
    return -1


def F_40a97(m):
    """Table sorted, higher scores first (each entry against the following ones, swapped)."""
    for si in range(6):
        for di in range(si + 1, 6):
            if _score(m, di) > _score(m, si):
                a, b = TABLE + 5 * si, TABLE + 5 * di
                ea, eb = bytes(m.d[a:a + 5]), bytes(m.d[b:b + 5])
                m.d[a:a + 5], m.d[b:b + 5] = eb, ea


def F_40b68(m, pilot, score):
    """Score of the pilot written (in his entry, else the last), table sorted -> his entry."""
    k = F_40b42(m, pilot)
    F_40a69(m, k if k != -1 else 5, pilot, score)
    F_40a97(m)
    return F_40b42(m, pilot)


def F_40ba8(m):
    """Initial table: 5 pilots drawn (0xae23(14), not the player, not twice), scores from 10 000 +
    0x86b6(2000), each 100 + 0x86b6(1500) lower; the player last with 0."""
    score = 0x2710 + ia.random(m, 0x7D0)
    for si in range(5):
        while True:
            di = ia.F_ae23(m, 0xE, 0)
            if di == PLAYER:
                continue
            if any(_s8(m.b(TABLE + 5 * k)) == di for k in range(si)):
                continue
            break
        score -= 0x64 + ia.random(m, 0x5DC)
        F_40a69(m, si, di, score)
    F_40a69(m, 5, PLAYER, 0)


def F_367a0(m):
    """Pilot pointers: 98CA + 2k -> 9912 + 0x26 k (k < 8), player record C240 = 9A42, 9558 = C274,
    9556 = C278."""
    for si in range(8):
        m.sw(0x98CA + 2 * si, 0x9912 + 0x26 * si)
    m.sw(0xC240, 0x9A42)
    m.sw(0x9558, 0xC274)
    m.sw(0x9556, 0xC278)


def F_37869(m):
    """New campaign: player record (C240 <- 17C8, 0x44 bytes), pilot records (9912 <- 180C, 0x156),
    high score table (0x40ba8), pointers (0x367a0)."""
    m.d[0xC240:0xC240 + 0x44] = m.d[0x17C8:0x17C8 + 0x44]
    m.d[0x9912:0x9912 + 0x156] = m.d[0x180C:0x180C + 0x156]
    F_40ba8(m)
    F_367a0(m)


def score_place(m, score):
    """Start of 0x4120e: the player's score (his entry, else 9DCC) lower than score -> written and
    sorted (0x40b68) -> his place, else -1."""
    k = F_40b42(m, PLAYER)
    cur = s32(m.l(0x9DCC)) if k == -1 else _score(m, k)
    if cur < s32(score):
        return F_40b68(m, PLAYER, score)
    return -1


# --- name entry of a new campaign (0x411be) ------------------------------------------------------
import wctext as T  # noqa: E402

AREA = 0x300E           # descriptor of the text area of the cockpit screen (0x41116)
TEXT_CTX = 0x9DA0       # its text context
EDIT_DESC = 0xFD40      # (the original: a copy on the stack of 0x40e8a, line of the edited text)
CONGRATS, LAST_NAME, CALLSIGN = 0x30AE, 0x30FB, 0x3107
KEY_ENTER, KEY_ESC, KEY_BACKSPACE = 0x0D, 0x1B, 0x08


def _font_height(m):
    return m.fw(T.font(m))


def _char_width(m, ch):                  # 0xd856
    return m.fb(T.font(m), 4 + (ch & 0xFF))


def _text_width(m, s):
    """0xd20d: widths added while under 320; stopped over it: the width of the next character
    taken off."""
    w, k = 0, 0
    while w < 0x140 and k < len(s):
        w += _char_width(m, s[k])
        k += 1
    if k < len(s):
        w -= _char_width(m, s[k])
    return w


def _fill(m, desc, colour):
    if _has_screen(m):
        P.tm_fill(m, desc, colour & 0xFF)


def _desc_rect(m, d, x0, y0, x1, y1):
    for k, v in enumerate((x0, y0, x1, y1)):
        m.sw(d + 4 + 2 * k, v)


def F_41116(m):
    """Text area of the cockpit screen: 300E = the screen 9EA2 cut to 301E (x0, y0, x1, y1), filled
    with 2E16; context 9DA0 (buffer A8A6, font 1, colours 2E22 / 2E16) on it, current."""
    m.d[AREA:AREA + 0x10] = m.d[0x9EA2:0x9EB2]
    m.d[AREA + 4:AREA + 0xC] = m.d[0x301E:0x3026]
    _fill(m, AREA, m.b(0x2E16))
    m.sw(TEXT_CTX + 0xC, 0xA8A6)
    m.sw(TEXT_CTX + 0xE, 0xA8A6)                 # (0xccfe : buffer emptied)
    m.sb(0xA8A6, 0)
    T.F_d820(m, TEXT_CTX)
    cockpit.F_74e5(m, TEXT_CTX, 1, m.b(0x2E22) & 0xFF, m.b(0x2E16) & 0xFF)
    m.sw(TEXT_CTX, AREA)
    c = m.b(TEXT_CTX + 0xB)                      # (0x408c0 : filled with the colour 2, 2E16 if FF)
    _fill(m, AREA, m.b(0x2E16) if c == 0xFF else c)


def F_4118e(m, text):
    """Paragraph centred from the top of the area (y0 + 2)."""
    T.F_d83e(m, m.w(AREA + 6) + 2, m.w(AREA + 4))
    m.sb(TEXT_CTX + 0x10, 2)
    if _has_screen(m):
        T.F_109b2(m, cockpit.string_ds(m, text))
        T.F_109b2(m, b"%P")
    else:
        m.display(0x109B2, text)
        m.display(0x109B2, 0x30AB)


def _print(m, s):
    if _has_screen(m):
        T.F_10990(m, s.replace(b"%", b"%%"))
    else:
        m.display(0x10990, s)


def _cursor(m):                          # 0x40da3(' ') : a space in the colours swapped (a block),
    c = T.ctx(m)                         #  one pixel right of the position
    x, b = m.w(c + 2), m.b(c + 0xB)
    m.sw(c + 2, x + 1)
    m.sb(c + 0xB, m.b(c + 0xA))
    _print(m, b" ")
    m.sb(c + 0xB, b)
    m.sw(c + 2, x)


def _rub(m, ch, x):
    """0x40e17: the rectangle of character ch at (x, y) filled with the colour 2."""
    c = T.ctx(m)
    d = m.w(c) & 0xFFFF
    m.d[0xFD50:0xFD60] = m.d[d:d + 0x10]
    _desc_rect(m, 0xFD50, x, m.w(c + 4), x + _char_width(m, ch) - 1, m.w(c + 4) + _font_height(m) - 1)
    _fill(m, 0xFD50, m.b(c + 0xB))


def _uncursor(m):                        # 0x40df6(' ') : one pixel right of the position
    c = T.ctx(m)
    _rub(m, 0x20, m.w(c + 2) + 1)


def edit(m, field, n, mode, keys):
    """0x40e8a: line editor in the current context at its position, from the text at field (a
    DGROUP address); keys: an iterator of key codes (ASCII). Enter (text not empty): text written
    back -> 1; Escape (text not empty) -> 0; Backspace: last character rubbed out; characters:
    alphanumeric (the C type table 8573), a space but not first, n at most; mode 1: upper case, 2:
    digits only."""
    c = T.ctx(m)
    b0 = m.b(c + 0xB)
    if b0 == 0xFF:
        m.sb(c + 0xB, m.b(0x2E16))
    x, y = m.w(c + 2), m.w(c + 4)
    desc = m.w(c) & 0xFFFF
    m.d[EDIT_DESC:EDIT_DESC + 0x10] = m.d[desc:desc + 0x10]
    m.sw(c, EDIT_DESC)
    buf = bytearray(m.d[field:m.d.index(0, field)])
    _desc_rect(m, EDIT_DESC, x, y, m16(x + _text_width(m, buf)), m16(y + _font_height(m)))
    _fill(m, EDIT_DESC, m.b(c + 0xB))
    m.sw(EDIT_DESC + 8, m.w(desc + 8))
    _print(m, bytes(buf))
    _cursor(m)
    for key in keys:
        if key == KEY_ENTER:
            if buf:
                _uncursor(m)
                m.d[field:field + len(buf) + 1] = bytes(buf) + b"\0"
                m.sw(c, desc)
                m.sb(c + 0xB, b0)
                return 1
        elif key == KEY_ESC:
            if buf:
                _uncursor(m)
                m.sw(c, desc)
                return 0
        elif key == KEY_BACKSPACE and buf:
            _uncursor(m)
            w = _char_width(m, buf[-1])           # (0xcc53)
            d = m.w(c) & 0xFFFF
            m.d[0xFD50:0xFD60] = m.d[d:d + 0x10]
            x0 = m.w(d + 4) + _text_width(m, buf) - w
            _desc_rect(m, 0xFD50, x0, m.w(c + 4), x0 + w - 1, m.w(c + 4) + _font_height(m) - 1)
            _fill(m, 0xFD50, m.b(c + 0xB))
            m.sw(c + 2, m.w(c + 2) - w)
            _cursor(m)
            buf.pop()
        elif len(buf) < n and key != KEY_BACKSPACE:
            if m.b(0x8573 + (key & 0xFF)) & 0xE or (key == 0x20 and buf):
                if mode == 1:
                    key = key - 0x20 if m.b(0x8573 + (key & 0xFF)) & 8 else key
                elif mode == 2 and not 0x30 <= key <= 0x39:
                    key = 0
                if key:
                    _uncursor(m)
                    buf.append(key & 0xFF)
                    T.F_d83e(m, y, x)
                    _print(m, bytes(buf))
                    _cursor(m)
    raise ia.NotModelled("name entry: keys ran out")


def F_410cf(m, dx, y, prompt, field, n, keys):
    """A field: the prompt at (x0 + dx, y) (left aligned), the field emptied, then edited until
    Enter (Escape: emptied again)."""
    m.sb(TEXT_CTX + 0x10, 0)
    T.F_d83e(m, y, m.w(AREA + 4) + dx)
    _print(m, bytes(m.d[prompt:m.d.index(0, prompt)]))
    while True:
        m.sb(field, 0)
        if edit(m, field, n, 0, keys):
            return


def name_entry(m, keys):
    """0x411be (new campaign, after its Game Over): area cleared, "CONGRATULATIONS!..." ; last
    name (13 characters, in the player record [C240]) and callsign ([C240] + 0xE)."""
    keys = iter(keys)
    F_41116(m)
    F_4118e(m, CONGRATS)
    rec = m.w(0xC240) & 0xFFFF
    F_410cf(m, 0xA, m.w(TEXT_CTX + 4) + 2, LAST_NAME, rec, 0xD, keys)
    F_410cf(m, 0xA, m.w(TEXT_CTX + 4) + 0xA, CALLSIGN, rec + 0xE, 0xD, keys)


# --- high score screen (0x412d2) --------------------------------------------------------------------
# The original draws into two buffers off the screen (0xdc35: the strip "SQUADRON: TRAINSIM" at 300E,
# the table at 9E02) and copies them into the text area of the cockpit screen (301E: x0, y0, x1,
# y1); here they are drawn straight into the screen cut to that area (same pixels): 9E02 = the
# screen 9EA2 cut to 301E, the strip drawn at its place each step.
SQUADRON, HIGH_SCORES, SCORE_FMT, LINE_FMT = 0x3026, 0x318E, 0x319E, 0x31A3
SCORE_TEXT = 0xFCA0     # (the original: a local of 0x412d2)
TABLE_CTX, TABLE_DESC, STRIP = 0x9DD0, 0x9E02, 0x9DE2


def _area(m):
    return tuple(m.w(0x301E + 2 * k) for k in range(4))


def _name(m, k):
    """0x40a1f: name of the pilot of entry k: <= 8, his callsign (9920 + 0x26 id); else [3027 + 2 id]."""
    p = _s8(m.b(TABLE + 5 * k))
    return (0x9920 + 0x26 * p) & 0xFFFF if p <= 8 else m.w(0x3027 + 2 * p) & 0xFFFF


def hs_start(m):
    """0x412d2 until its wait: screen cleared (0), the TrainSim cockpit (file [9D64] block 0); context
    9DA0 (font 1, 2E22 / 2E16); strip: width of "SQUADRON: TRAINSIM" rounded up to 8 (+8) (3016),
    height font + 2 (3018), place 9DE6..9DEC (x centred, even; y 0x1D + 0xae23(0x4E), bottom at most
    0x6D); table: context 9DD0 (font 1) on 9E02, "HIGH SCORES" centred at the top, the 6 entries
    (number, name, score "%0ld" + "0")."""
    if _has_screen(m):
        P.tm_fill(m, SCREEN_DESC, 0)
    m.hs_cockpit = m.display_l(0x72DB, m.b(0x9D64), 0, 0)
    if _has_screen(m):
        P.tm_image(m, SCREEN_DESC, 0, 0, m.hs_cockpit, 0)
    cockpit.F_74e5(m, TEXT_CTX, 1, m.b(0x2E22) & 0xFF, m.b(0x2E16) & 0xFF)
    T.F_d820(m, TEXT_CTX)
    m.sw(TEXT_CTX + 0xC, 0xA8A6)
    m.sw(TEXT_CTX + 0xE, 0xA8A6)
    m.sb(0xA8A6, 0)
    s = bytes(m.d[SQUADRON:m.d.index(0, SQUADRON)])
    w = (_text_width(m, s) & 0xFFF8) + 8
    m.sw(AREA + 8, w)
    h = _font_height(m)
    m.sw(AREA + 0xA, h + 2)
    m.d[STRIP:STRIP + 0x10] = m.d[0x9EA2:0x9EB2]
    m.d[STRIP + 4:STRIP + 0xC] = m.d[0x301E:0x3026]
    _fill(m, STRIP, m.b(0x2E16))
    x0 = (0xA0 - int(w / 2)) & 0xFFFE
    m.sw(STRIP + 4, x0)
    m.sw(STRIP + 8, x0 + w)
    y0 = ia.F_ae23(m, 0x4E, 0) + 0x1D
    m.sw(STRIP + 6, y0)
    m.sw(STRIP + 0xA, min(y0 + h + 2, 0x6D))
    cockpit.F_74e5(m, TABLE_CTX, 1, m.b(0x2E22) & 0xFF, m.b(0x2E16) & 0xFF)
    m.d[TABLE_DESC:TABLE_DESC + 0x10] = m.d[0x9EA2:0x9EB2]
    m.d[TABLE_DESC + 4:TABLE_DESC + 0xC] = m.d[0x301E:0x3026]
    m.d[0x9DF2:0x9E02] = m.d[0x9EA2:0x9EB2]
    m.d[0x9DF6:0x9DFE] = m.d[0x301E:0x3026]
    m.sw(TABLE_CTX, TABLE_DESC)
    m.sw(TABLE_CTX + 0xC, 0xA8A6)
    T.F_d820(m, TABLE_CTX)
    m.sw(TABLE_CTX + 0xE, 0xA8A6)
    m.sb(0xA8A6, 0)
    m.hs_line = h + 3


def hs_table(m):
    """0x408e8, shown part: the area filled with 2E16, the table drawn (title, entries)."""
    x0, y0, x1, y1 = _area(m)
    c = m.b(TABLE_CTX + 0xB)
    _fill(m, TABLE_DESC, m.b(0x2E16) if c == 0xFF else c)
    T.F_d820(m, TABLE_CTX)
    T.F_d83e(m, y0 + 1, x0)
    m.sb(TABLE_CTX + 0x10, 0)
    if _has_screen(m):
        T.F_109b2(m, cockpit.string_ds(m, HIGH_SCORES), 2)
    else:
        m.display(0x109B2, HIGH_SCORES, 2)
    m.sb(TABLE_CTX + 0x10, 0)
    for k in range(6):
        if m.b(TABLE + 5 * k) == 0xFF:
            continue
        m.sw(TABLE_CTX + 0xE, m.w(TABLE_CTX + 0xC))
        m.sb(m.w(TABLE_CTX + 0xC) & 0xFFFF, 0)
        sc = m.l(TABLE + 5 * k + 1)
        T.sprintf(m, SCORE_TEXT, b"%0ld", sc & 0xFFFF, sc >> 16)
        args = (x0 + 0xA, (k + 1) * m.hs_line + y0 + 1, k + 1, _name(m, k), x0 + 0x96, SCORE_TEXT)
        if _has_screen(m):
            T.F_10990(m, cockpit.string_ds(m, LINE_FMT), *args)
        else:
            m.display(0x10990, LINE_FMT, *args)


def hs_scroll_start(m):
    """0x40955, start: the area filled with 2E16, the strip from y 0x6D."""
    x0, y0, x1, y1 = _area(m)
    _fill(m, TABLE_DESC, m.b(0x2E16))
    h = _font_height(m)
    m.sw(STRIP + 6, 0x6D)
    m.sw(STRIP + 0xA, 0x6D + h + 2)


def hs_scroll_step(m):
    """A step (every 3 ticks): the strip one line up, drawn cut to the area (its background over its
    last line) -> False once it has left the area."""
    x0, y0, x1, y1 = _area(m)
    m.sw(STRIP + 6, m.w(STRIP + 6) - 1)
    m.sw(STRIP + 0xA, m.w(STRIP + 0xA) - 1)
    sx0, sy0, sx1, sy1 = (m.w(STRIP + 4 + 2 * k) for k in range(4))
    if sx1 < x0 or sx0 > x1 or sy1 < y0 or sy0 > y1:
        return False
    if _has_screen(m):
        d = 0xFD50
        m.d[d:d + 0x10] = m.d[0x9EA2:0x9EB2]
        _desc_rect(m, d, max(sx0, x0), max(sy0, y0), min(sx1, x1), min(sy1, y1))
        P.tm_fill(m, d, m.b(0x2E16) & 0xFF)
        T.F_d820(m, TEXT_CTX)
        m.sw(TEXT_CTX, d)
        T.F_d83e(m, sy0 + 1, sx0)
        T.F_10990(m, cockpit.string_ds(m, SQUADRON))
        m.sw(TEXT_CTX, AREA)
    return True


def hs_end(m):
    """End: font 1 released (0x7550), buffers released (0xe101), cockpit image released."""
    m.display(0x7550, 1)
    m.display(0x10612, m.hs_cockpit)
