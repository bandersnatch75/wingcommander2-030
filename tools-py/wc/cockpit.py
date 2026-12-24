#!/usr/bin/env python3
# Display of the cockpit during the flight (TrainSim first) : view copied to the screen, sight, marks
# of the target, texts, instruments ; model of the original, function by function, on the memory of the
# PC (pc.MemPC) and the graphics drivers (pilots.py). Checked by check_pc.py (SITES : pieces
# of the original compared with the model in the bench). docs/analysis.md, "Cockpit".
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402
import pilots as P  # noqa: E402
import wctext as T  # noqa: E402

VIEW, SCREEN = 0xA812, 0x9EA2      # descriptors : view (232 x 81 in the TrainSim), VGA screen
BG = 0x2E25


def byte(m, a):
    return m.b(a) & 0xFF


def F_53bb(m):
    """View copied to the screen (SUPERTM entry 3, by the segments of entry [3BEC] of the table of the
    views) ; views 4 and 5 (full screen) : TM [0x7A5A] ; then 0x4e82 (debugging texts if [BE])."""
    v = byte(m, 0x3BEE)
    if v in (4, 5):                          # full screen : the view copied (TM [7A5A]), at y = 24
        if v == 4:                           #  for the 4
            m.sw(SCREEN + 6, 0x18)
        P.tm_copy(m, VIEW, SCREEN)
        m.sw(SCREEN + 6, 0)
    else:
        P.su_copy(m, VIEW, SCREEN, m.w(0x3BEC) & 0xFFFF)
    # (BE : the original's debugging texts, 0x4e82 : set by its debugging keys, B6 : never on the Falcon)


def strip_trainsim(m):
    """0x6cd6 (TrainSim) : top strip of the view filled with the background (TM entry 17), under the texts."""
    P.tm_rectangle(m, VIEW, 10, 10, m.w(0xA81A), 0x11, byte(m, BG))


def string_ds(m, a):
    return T.string_near(m, a)


def F_6bae(m, x, y):
    """Score, time and "1 UP" of the TrainSim (format 0x2c7) : score [9D98] (long, followed by a 0)."""
    buf = T.sprintf(m, None, string_ds(m, 0x2C2), m.w(0x9D98), m.w(0x9D9A))   # (stack of the original)
    T.F_10990(m, string_ds(m, 0x2C7), x, y, buf, x + 0x82, m.w(0x9D96), x + 0xBE)


def F_6bfa(m):
    """TrainSim, once per rendered frame : texts (context 9EE6), time - 1 and one point ; pause
    between the waves (C4 > 0) : text of the wave in the buffer of the context."""
    if m.w(0x3077) == 0:
        return
    T.F_d820(m, 0x9EE6)
    F_6bae(m, 10, 10)
    if m.w(0xC4) > 0:                      # pause : "Wave n complete" / "Mission n complete"
        P.COUNT["pause (6bfa)"] += 1
        buf = T.sprintf(m, None, string_ds(m, 0x2E8), m.w(0x9D9C), m.w(0x9D9E))
        T.F_d83e(m, int((m.w(0xA81C) + m.w(0xA818)) / 2) - 5, m.w(0xA816))
        if m.w(0x660B) != -1:
            T.F_109b2(m, string_ds(m, 0x2ED), m.w(0x307B) + 1, buf)
        else:
            T.F_109b2(m, string_ds(m, 0x314), m.w(0x3079) + 1, buf)
        return
    m.sl(0x9D98, m.l(0x9D98) + 1)
    m.sw(0x9D96, m.w(0x9D96) - 1)
    if m.w(0x9D96) <= 0:
        m.sw(0xAE, 4)


# --- sight and marks of the target (0x23c9e, 0x23de7) ----------------------------------------------
X_SCR, Y_SCR = 0xACC4, 0xAD44       # position of the objects on the screen (relative to the centre ; 0x8001 : not seen)
TEAM = 0xBE94
CLASS = 0xBFF8


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s8(v):
    v &= 0xFF
    return v - 0x100 if v & 0x80 else v


def cos_8b45(m, a):
    """0x8b45 : cosine (table of 91 words DGROUP:3C92, 256 = 1) ; a < 0 : + 360 once ; a >= 360 :
    index outside the table (like the original)."""
    a &= 0xFFFF
    if a & 0x8000:
        a = (a + 0x168) & 0xFFFF
    if a < 0x5A:
        return m.w(0x3C92 + 2 * a)
    if a < 0xB4:
        return s16(-m.w(0x3C92 + 2 * ((0x5A - (a - 0x5A)) & 0xFFFF)))
    if a < 0x10E:
        return s16(-m.w(0x3C92 + 2 * (a - 0xB4)))
    return m.w(0x3C92 + 2 * ((0x5A - (a - 0x10E)) & 0xFFFF))


def sin_8ae9(m, a):
    """0x8ae9 : sine (same table)."""
    a &= 0xFFFF
    if a & 0x8000:
        a = (a + 0x168) & 0xFFFF
    if a < 0x5A:
        return m.w(0x3C92 + 2 * ((0x5A - a) & 0xFFFF))
    if a < 0xB4:
        return m.w(0x3C92 + 2 * (a - 0x5A))
    if a < 0x10E:
        return s16(-m.w(0x3C92 + 2 * ((0x5A - (a - 0xB4)) & 0xFFFF)))
    return s16(-m.w(0x3C92 + 2 * (a - 0x10E)))


def sound(m, *args):
    """0x8465 : a sound (driver 0xb343 : its handle, recorded in the bench), if [654]."""
    if m.w(0x654) == 0:
        return 0
    rec, _, flags, vol, pan, ident, prio = (list(args) + [0] * 7)[:7]
    return m.sound(rec, flags, vol, pan, ident, prio)


def F_221c4(m):
    return 1 if m.w(0x8D96) > 0 else 0


def F_215d3(m):
    return 1 if m.w(0x767) < 8 else 0


# --- messages of the screens of the cockpit (8D20 : left, 8D2F : right) -------------------------------
# Record of 15 bytes : +0 text context, +2 x, +4 y, +6 colour, +8 colour shown, +A
# blinks left (FF : endless), +B text (far pointer, 0 : none).
def F_219d1(m, si):
    """Message si redrawn ; blinks (background colour 2E16 a third of the time : clock 84B4 in ticks
    of 60 Hz, periods of 40) ; at each return to the colour, one blink less (at 0 : background
    colour, cleared). Returns 1 if drawn in the background colour (nothing outside the view of the cockpit)."""
    if m.w(0x6624) != 0:
        return 1
    before = m.w(si + 8)
    phase = (m.l(0x84B4) & 0xFFFFFFFF) // 0x28 % 3
    m.sw(si + 8, byte(m, 0x2E16) if phase == 0 else m.w(si + 6))
    if byte(m, si + 0xA) != 0xFF:
        if m.w(si + 8) == byte(m, 0x2E16) and m.w(si + 6) == before:
            m.sb(si + 0xA, max(0, s8(m.b(si + 0xA)) - 1))
        if m.b(si + 0xA) == 0:
            m.sw(si + 8, byte(m, 0x2E16))
    di = 1 if m.w(si + 8) == byte(m, 0x2E16) else 0
    c = m.w(si)
    col = m.b(c + 0xA)
    m.sb(c + 0xA, m.b(si + 8))
    T.F_7597(m, c, m.w(si + 2), m.w(si + 4), m.w(si + 0xB), 2)
    m.sb(c + 0xA, col)
    return di


def F_21aa4(m, si):
    """Message si removed (cleared : drawn in the background colour)."""
    m.sb(si + 0xA, 0)
    if m.l(si + 0xB) != 0:
        F_219d1(m, si)
    m.sl(si + 0xB, 0)


def F_21b11(m, si, c, x, y, off, seg, col, n):
    """New message si (the old one removed) : text seg:off with context c at (x, y), colour col,
    n blinks."""
    if m.l(si + 0xB) != 0:
        F_21aa4(m, si)
    m.sw(si, c)
    m.sw(si + 2, x)
    m.sw(si + 4, y)
    m.sw(si + 6, col)
    m.sw(si + 8, col)
    m.sw(si + 0xB, off)
    m.sw(si + 0xD, seg)
    m.sb(si + 0xA, n)


def F_2232d(m, text, col, n):
    """Message of the left screen (8D20) : the text (stack of the caller) copied to 8CF7, at the bottom of the
    screen (y = [9F40] - 6), colour col, n blinks ; nothing in a view without the cockpit (3077) or with the
    screen damaged (mode 0)."""
    if m.w(0x3077) != 0 or ia.F_22029(m, 0) == 0:
        return
    if m.l(0x8D2B) != 0:
        F_21aa4(m, 0x8D20)
    m.d[0x8CF7:0x8CF7 + len(text) + 1] = text + b"\0"
    F_21b11(m, 0x8D20, 0x9F02, m.w(0x9F3A), s16(m.w(0x9F40) - 6), 0x8CF7, m.ds, col, n)


def F_21b81(m, off, seg, col, n):
    """Message of the right screen (8D2F), at the bottom of the screen (y = [9F54] - 6)."""
    F_21b11(m, 0x8D2F, 0x9F24, m.w(0x9F4E), s16(m.w(0x9F54) - 6), off, seg, col, n)


def F_21b55(m, si):
    """Message si redrawn at each frame ; removed when it has finished blinking."""
    if m.l(si + 0xB) != 0:
        di = F_219d1(m, si)
        if m.b(si + 0xA) == 0 and di:
            F_21aa4(m, si)


def F_23385(m):
    """End of the locking : 6636 = 1 if it was in progress ; message 77D removed ; 6638 = -1."""
    if m.w(0x6638) > -1:
        m.sw(0x6636, 1)
    si = 0x8D2F                                   # 0x21be4 -> 0x21aca
    if (m.w(si + 0xD) & 0xFFFF) == m.ds and m.w(si + 0xB) == m.w(0x77D):
        F_21aa4(m, si)
    m.sw(0x6638, -1)


def F_2334c(m, n):
    m.sw(0x6638, n)
    m.sw(0x6636, 0)
    m.sw(0x663A, ia.random(m, 0x167))


def F_2336a(m, n):
    if m.w(0x6638) == -1:
        F_2334c(m, n)
        return 1
    return 0


def F_233a8(m):
    if ia.F_222c0(m, 5):
        F_23385(m)
        m.sw(0x6638, -(ia.random(m, 0x1E) + 10))
        sound(m, 0x54E, m.ds, 0, 0x7F, 0x40, 2, -1)
        return 1
    return 0


def F_21bac(m, off, seg, col, n):
    """Message of the right screen, if it is not there already."""
    if (m.w(0x8D3C) & 0xFFFF) != (seg & 0xFFFF) or m.w(0x8D3A) != s16(off):
        F_21b81(m, off, seg, col, n)


def F_233f9(m, dist):
    """Locking in progress : one step (6638 - 1) ; acquired at 0 (663F) : sound and message 77D."""
    if m.w(0x6638) <= 0:
        return 0
    if ia.F_222c0(m, 5):
        return 1
    m.sw(0x6638, m.w(0x6638) - 1)
    m.sw(0x663F, 1 if m.w(0x6638) == 0 else 0)
    flight = int((s16(dist * 2)) / 5)
    if m.w(0x663F):
        if not F_233a8(m):
            sound(m, 0x5C6, m.ds, 0, 0x7F, flight, 2, -1)
            F_21bac(m, m.w(0x77D), m.ds, byte(m, 0x2E1A), 2)
    else:
        sound(m, 0x5BE, m.ds, 0, 0x7F, flight, 2, -1)
    return 1


def F_234a7(m, o):
    """Locking of a missile on target o (signed byte, -1 : none) : enemy target near the
    centre (x^2 + y^2 <= 0xE10, 16-bit products), weapon 0x1D (heat-seeking missile : target
    ahead, COS_J <= -0x41) or 0x1F ; else end (0x23385)."""
    if o == 0xFF:
        F_23385(m)
        return
    o = s8(o)
    if m.w(TEAM + 2 * o) == m.w(TEAM) or byte(m, 0xD251) >= 4:
        F_23385(m)
        return
    si, di = m.w(X_SCR + 2 * o), m.w(Y_SCR + 2 * o)
    if si == -0x7FFF:
        return
    if m.w(0x6638) < -1:
        m.sw(0x6638, m.w(0x6638) + 1)
        return
    if s16(s16(si * si) + s16(di * di)) > 0xE10:
        F_23385(m)
        return
    weapon = m.w(0xC473 + 5 * m.w(0x6632))
    if weapon == 0x1D:
        ia.F_27ead(m, 0, o)
        if m.w(0xACC2) > -0x41:
            F_23385(m)
            return
        if not F_2336a(m, 0x12):
            F_233f9(m, si)
    elif weapon == 0x1F:
        if not F_2336a(m, 0x20):
            F_233f9(m, si)
    else:
        F_23385(m)


def F_23753(m, col, o, frame, lock, margin, rect):
    """Marks around object o in the view (colour col ; col = background : clearing of the previous
    marks, rect) : box of the object (SUPERTM entry 2) widened by margin ; frame (TM 18) or
    corners (TM 14, a sixth of the sides + 1) ; colour 2E1A of an enemy -> 2E18 if it is in the team of the
    player ; lock : symbol of the locking (image 1 of block [A84C]) turning around the centre
    at distance 2 x [6638] (angle 663A += BF42 + D1AC), place kept at 794 / 8D9C. rect : 4 words
    (x0, y0, x1, y1 ; x0 = 0x8001 : no mark)."""
    loc = [0, 0, 0, 0]
    o = o & 0xFF
    os_ = s8(o)
    if col == byte(m, BG):
        ok = m.w(rect) != -0x7FFF
        loc = [m.w(rect + 2 * k) for k in range(4)]
        px = py = 0
    else:
        ok = o != 0xFF and m.w(X_SCR + 2 * os_) != -0x7FFF
        if ok:
            px = s16(m.w(X_SCR + 2 * os_) + m.w(0x3BE4))
            py = s16(m.w(Y_SCR + 2 * os_) + m.w(0x3BE6))
            tmp = 0xFFF0                       # (local rect of the original : on its stack)
            saved = bytes(m.d[tmp:tmp + 8])
            r = P.su_box(m, VIEW, px, py, m.l(0xC754 + 4 * os_), m.w(0xBB02 + 2 * os_),
                           m.w(0xBEB2 + 2 * os_), m.w(0xB8F6 + 2 * os_), m.w(0xB7CA + 2 * os_), tmp)
            loc = [m.w(tmp + 2 * k) for k in range(4)]
            m.d[tmp:tmp + 8] = saved
            if r:
                loc = [loc[0] - margin, loc[1] - margin, loc[2] + margin, loc[3] + margin]
            else:
                ok = False
    if not ok:
        m.sw(rect, -0x7FFF)
        return
    if byte(m, 0x2E1A) == col and m.w(TEAM + 2 * os_) == m.w(TEAM):
        col = byte(m, 0x2E18)
    x0, y0, x1, y1 = (s16(v) for v in loc)
    if frame:
        P.tm_frame(m, VIEW, x0, y0, x1, y1, col)
    else:
        d = int((x1 - x0) / 6) + 1
        for xa, ya, xb, yb in ((x0, y0, x0 + d, y0), (x0, y1, x0 + d, y1), (x1, y0, x1 - d, y0),
                               (x1, y1, x1 - d, y1)):
            P.tm_line(m, VIEW, xa, ya, xb, yb, col)
        d = int((y1 - y0) / 6) + 1
        for xa, ya, xb, yb in ((x0, y0, x0, y0 + d), (x0, y1, x0, y1 - d), (x1, y0, x1, y0 + d),
                               (x1, y1, x1, y1 - d)):
            P.tm_line(m, VIEW, xa, ya, xb, yb, col)
    if lock:
        if col == byte(m, BG):
            if m.w(0x794) != -0x7FFF:
                P.tm_erase_image(m, VIEW, m.w(0x794), m.w(0x8D9C), m.l(0xA84C), 1, byte(m, BG))
                m.sw(0x794, -0x7FFF)
        elif m.w(0x6638) > -1:
            m.sw(0x663A, m.w(0x663A) + m.w(0xBF42) + m.w(0xD1AC))
            r = s16(2 * m.w(0x6638))
            px = s16(px + ((cos_8b45(m, m.w(0x663A)) * r) >> 8))
            py = s16(py + ((sin_8ae9(m, m.w(0x663A)) * r) >> 8))
            P.tm_image(m, VIEW, px, py, m.l(0xA84C), 1)
            m.sw(0x794, px)
            m.sw(0x8D9C, py)
    if col != byte(m, BG):
        for k in range(4):
            m.sw(rect + 2 * k, loc[k])
    else:
        m.sw(rect, -0x7FFF)


# --- radio messages (0x26230) : text in the view, target of the communications (B04) ---------------------
# Local variables of the functions on the stack of the original : here at the top of the DGROUP (stack of
# the original : nothing is kept there from one call to the next ; on the Falcon, unused). The text
# context of 0x235b0 stays designated there by [80CC] (like the original, on its stack).
LOCALS = 0xFC00                  # 0x235b0 : context (0x11), frame (0x10), cut text (0x52), copy
LOCALS_RADIO = LOCALS + 0xD0     # 0x26230 : "name: text" (0x5a)
DIGITS = 0x9772                # (BUFFER of the instruments : text of the message after the $)


def strcpy(m, dst, src):
    t = T.string_near(m, src) + b"\0"
    m.d[dst:dst + len(t)] = t


def F_235b0(m, off, seg, col):
    """Message seg:off at the top of the view (frame [780 + 4 k], k = cockpit BFF4 ; 0x13F - 2 x wide,
    0x3C high), colour col (2E25 : clears), cut into lines of (width / 6) characters (a
    new line after the last space : place computed like the original, ahead of the copied
    text) ; 70E = 70A (message shown)."""
    c, rect, dst, src = LOCALS, LOCALS + 0x12, LOCALS + 0x22, LOCALS + 0x74
    t = T.string_far(m, ((seg & 0xFFFF) << 16) | (off & 0xFFFF)) + b"\0"
    m.d[src:src + len(t)] = t
    m.d[dst] = 0
    m.d[rect:rect + 0x10] = bytes(m.d[m.w(0x9EE6) & 0xFFFF:(m.w(0x9EE6) & 0xFFFF) + 0x10])
    m.d[c:c + 0x11] = bytes(m.d[0x9EE6:0x9EE6 + 0x11])
    m.sw(c, rect)
    k = s8(m.b(0xBFF4))
    x, y = m.w(0x780 + 4 * k), m.w(0x782 + 4 * k)
    for j, v in enumerate((x, y, s16(0x13F - x), s16(y + 0x3C))):     # 0x2357e
        m.sw(rect + 4 + 2 * j, v)
    m.sb(c + 0xA, col)
    m.sb(c + 0xB, 0xFF)
    n = int(s16(m.w(rect + 8) - m.w(rect + 4)) / 6)
    si, di, i, white = dst, src, 0, -1
    while m.d[di]:
        m.d[si] = m.d[di]
        if m.d[si] == 0x20:
            white = i
        if (i + 1) - int((i + 1) / n) * n == 0:
            if white == -1:
                si += 1
                m.d[si] = 0xA
            else:
                m.d[(si + i - white) & 0xFFFF] = 0xA
        di, si, i = di + 1, si + 1, i + 1
    m.d[si] = 0
    T.F_7597(m, c, x, y, dst, 2)
    m.sl(0x70E, m.l(0x70A))


def F_26004(m):
    """End of the radio message : duration 8D96 at 0 (0x221b9), the screen of the face given back (mode 6 :
    0x25fb7), 70A = 0."""
    m.sw(0x8D96, 0)
    if ia.F_22029(m, 1) == 6:
        F_25fb7(m)
    m.sl(0x70A, 0)


# --- the faces of the radio messages (docs/analysis.md "Radio") ------------------------------------------
# The original : with EMS (AE0, 0x3f068) and the video images not suppressed (ADF = 0, key V). WINGMEN.VGA (file
# 0xB) : block 0 / 9 the background of the Confederation / of the Kilrathi (808 / 810), 0xB the noise of a dying
# speaker (80C), the faces at 8E90 + 4 speaker. Right screen in mode 6 (pushed), the face animated by 0x2486d.
FACES, FACE_BG0, FACE_DYING, FACE_BG1 = 0x8E90, 0x808, 0x80C, 0x810


def F_258f4(m, s, e):
    """Face of speaker s loaded at 8E90 + 4 s : WINGMEN.VGA block s + 1 (named pilots 0-7), 0xA (8-11 and 13 : the
    Kilrathi) ; 12 (the Confederation) and -1 : none."""
    if 0 <= s <= 7:
        b = s + 1
    elif 8 <= s < 12 or s == 13:
        b = 0xA
    else:
        return
    m.sl(FACES + 4 * s, m.boundary(0x72DB, 0xB, b, e))


def F_26058(m, team):
    """Images of the face's screen loaded if missing : background of the team (0 : block 0 at 808 ; 1 : block 9 at
    810 ; other : none), noise (block 0xB at 80C) ; 1 if all are there."""
    ok = 1
    for t, a, b in ((0, FACE_BG0, 0), (1, FACE_BG1, 9)):
        if team == t:
            if m.l(a) == 0:
                m.sl(a, m.boundary(0x72DB, 0xB, b, 0))
            ok = 1 if m.l(a) != 0 else 0
    if m.l(FACE_DYING) == 0:
        m.sl(FACE_DYING, m.boundary(0x72DB, 0xB, 0xB, 0))
    return 1 if ok and m.l(FACE_DYING) != 0 else 0


def F_25f61(m):
    """The face's images freed (0x70c4), B06, B04, B08 = -1."""
    for a in (FACES + 4 * s16(m.w(0xB08)), FACE_BG0, FACE_BG1, FACE_DYING):
        m.boundary(0x70C4, a & 0xFFFF, 0)
    m.sw(0xB06, -1)
    m.sw(0xB04, -1)
    m.sw(0xB08, -1)


def F_25fb7(m):
    """Screen of the face given back : the noise (0x23f12, the screen cleared again) if the face is loaded, the
    images freed (0x25f61), mode 6 popped. (After a message replaced by another one, B08 = -1 : the 'face' is
    the long 8E8C, the values 8E8C-8E8F of the radio's menu : read and cleared, like the original.)"""
    import instruments
    import radio
    if m.l((FACES + 4 * s16(m.w(0xB08))) & 0xFFFF) != 0:
        instruments.F_23f12(m, 1, 1, 0xC, 0x17, 1)
    F_25f61(m)
    if ia.F_22029(m, 1) == 6:
        radio.pop(m, 1)


def F_2486d(m):
    """Right screen in mode 6, each image : speaker gone (team 2) : 0x25fb7 ; one turn in two (C752 odd), the
    video images not suppressed : speaker in state 9 (dying) : noise image [BB8E] / 5 (team 0) or 2 of [80C] ;
    else 0xae23(7, 0) < 3 : the screen cleared, background and image 0-2 of the face (the mouth)."""
    import instruments
    k = s16(m.w(0xB04))
    team = m.w((TEAM + 2 * k) & 0xFFFF)
    if team == 2:
        F_25fb7(m)
        return
    if instruments.rem(m.w(0xC752), 2) == 0 or s16(m.w(0xB08)) == -1 or m.b(0xADF) != 0:
        return
    x, y = m.w(0x9F4E), m.w(0x9F50)
    if m.w((ia.STATE + 2 * k) & 0xFFFF) == 9:
        n = int(s16(m.w((0xBB8E + 2 * k) & 0xFFFF)) / 5) if team == 0 else 2
        P.tm_image(m, 0x9F4A, x, y, m.l(FACE_DYING), n)
        return
    si = ia.F_ae23(m, 7, 0)
    if si >= 3:
        return
    instruments.F_2211a(m, 1)
    P.tm_image(m, 0x9F4A, x, y, m.l(FACE_BG0 if team == 0 else FACE_BG1), 0)
    P.tm_image(m, 0x9F4A, x, y, m.l(FACES + 4 * s16(m.w(0xB08))), si)


def F_2372e(m, over):
    """Message 70E cleared (background colour of the view) ; end : the current one stopped first."""
    if over:
        F_26004(m)
    F_235b0(m, m.w(0x70E), m.w(0x710), byte(m, BG))


def F_23ee1(m, off, seg, col, duration):
    """New message in the view (the old one stopped and cleared) : 70A, colour 8CB0, duration 8D96."""
    if F_221c4(m):
        F_2372e(m, 1)
    m.sw(0x70A, off)
    m.sw(0x70C, seg)
    m.sw(0x8CB0, col)
    m.sw(0x8D96, duration)


def F_258c0(p, e):
    """Speaker of the radio texts : named pilot p (0-7 ; 9-12 : -1 if e = 1), else 12 (team 0) or
    13 (Kilrathi)."""
    if p == -1:
        return 0xC if e == 0 else 0xD
    return p - 1 if e == 1 else p


def F_26108(m, src):
    """Text src (near) with its codes replaced in DIGITS : $C callsign of the player (record
    [C240] + 0xE), $N and $P his name, $R his rank (table 17BE ; double '.' avoided) ; other : nothing."""
    m.d[DIGITS] = 0
    p = m.w(0xC240) & 0xFFFF
    while True:
        q = m.d.tobytes().find(b"$", src, src + len(T.string_near(m, src)))
        if q < 0:
            break
        over = DIGITS + len(T.string_near(m, DIGITS))
        m.d[over:over + q - src] = bytes(m.d[src:q])
        m.d[over + q - src] = 0
        c = m.d[q + 1]
        q += 2
        if c in (0x43, 0x4E, 0x50, 0x52):
            over = DIGITS + len(T.string_near(m, DIGITS))
            a = {0x43: p + 0xE, 0x4E: p, 0x50: p, 0x52: m.w(0x17BE + 2 * m.w(p + 0x1E))}[c]
            strcpy(m, over, a)
            if c == 0x52:
                n = len(T.string_near(m, DIGITS))
                if m.d[DIGITS + n - 1] == 0x2E and m.d[q] == 0x2E:
                    m.d[DIGITS + n - 1] = 0
        src = q
    over = DIGITS + len(T.string_near(m, DIGITS))
    strcpy(m, over, src)
    return DIGITS


def F_26230(m, k, msg):
    """Radio message msg of ship k : target of the communications B04 = k, speaker (B06 : named
    pilot D1A2 + k ; B08 : texts 8ED6 + 0x2C B08, read from COMMUNIC.DAT) ; "name: text" (name : callsign
    of the named pilot, name 9-12 of table ACF, or of the ship_class), codes replaced, in the view
    during (min(5, length / 2) + 5) x (ADC + 1) turns. Face (AE0, ADF = 0) : the right screen in mode 6."""
    if getattr(m, "falcon", False) and m.l(0x70E) != m.l(0x70A) and m.l(0x70E) != 0:
        F_2372e(m, 0)                    # (Falcon : an expired message, 0x23de7 skipped : cleared before 8DF8 is written)
    m.sw(0xB04, k)
    p = s8(m.b(0xD1A2 + k))
    m.sw(0xB06, p)
    q = F_258c0(p, m.w(TEAM + 2 * k))
    m.sw(0xB08, q)
    if q == -1:
        return
    if m.b(0xAE0) != 0 and m.b(0xADF) == 0:          # the face (EMS)
        f = FACES + 4 * q
        if m.l(f) == 0:
            F_258f4(m, q, 0)
        team = m.w(TEAM + 2 * k)
        if m.l(f) != 0 and F_26058(m, team):
            import instruments
            import radio
            radio.push(m, 1, 6)
            instruments.F_23f12(m, 1, 3, 0xC, 0x17, 1)
            x, y = m.w(0x9F4E), m.w(0x9F50)
            P.tm_image(m, 0x9F4A, x, y, m.l(FACE_BG0 if team == 0 else FACE_BG1), 0)
            P.tm_image(m, 0x9F4A, x, y, m.l(f), 0)
    t = m.l(0x8ED6 + 0x2C * q + 4 * msg)
    if 0 <= p <= 7:
        name = m.w(0x98CA + 2 * p) + 0xE
    elif 9 <= p <= 12:
        name = m.w(0xACF + 2 * p)
    else:
        name = m.w(0x49DC + 0x6F * m.w(CLASS + 2 * k))
    b = LOCALS_RADIO
    s_ = T.string_near(m, name) + b": " + T.string_far(m, t) + b"\0"
    m.d[b:b + len(s_)] = s_
    r = F_26108(m, b)
    n = len(T.string_near(m, b))                                   # 0x610a
    duration = s16((min(5, n >> 1) + 5) * (s8(m.b(0xADC)) + 1))
    strcpy(m, 0x8DF8, r)                                              # 0x2602d
    F_23ee1(m, 0x8DF8, m.ds, byte(m, 0x2E19), duration)


def F_61db(m, duration, fmt, *args):
    """Message of the cockpit (key M...) : text fmt (near) formatted (one %d), old message
    cleared, copied to 8DF8, colour 2E1A ; duration 0 : (min(5, length / 2) + 5) x (ADC + 1)."""
    s_ = T.string_near(m, fmt)
    if args:
        s_ = s_.replace(b"%d", str(args[0]).encode(), 1)
    if duration == 0:
        duration = s16((min(5, len(s_) >> 1) + 5) * (s8(m.b(0xADC)) + 1))   # 0x610a
    F_2372e(m, 1)
    s_ += b"\0"
    m.d[0x8DF8:0x8DF8 + len(s_)] = s_
    F_23ee1(m, 0x8DF8, m.ds, byte(m, 0x2E1A), duration)


def F_23c9e(m):
    """In the view, after the objects : locking (0x234a7), marks of the target of the
    communications (B04, 2E19) and of the target (C284, 2E1A ; blinking while 6638 = 0), sight
    (image 0 of block [A84C] at the centre), message 70A, mouse cursor (background saved, TM 7)."""
    F_234a7(m, byte(m, 0xC284))
    if F_221c4(m) and m.w(0xB04) != -1:
        m.sb(0x8CF6, m.b(0xB04))
        F_23753(m, byte(m, 0x2E19), byte(m, 0x8CF6), 0, 0, 2, 0x79E)
    if m.w(0x6638) == 0:
        if m.w(0xC752) % 2 == 0:
            m.sb(0x77F, m.b(0x77F) ^ 1)
        if byte(m, 0x77F) == 1:
            F_23753(m, byte(m, 0x2E1A), byte(m, 0xC284), m.w(0x6641), 1, 1, 0x796)
    else:
        F_23753(m, byte(m, 0x2E1A), byte(m, 0xC284), m.w(0x6641), 1, 1, 0x796)
    P.tm_image(m, VIEW, m.w(0x3BE4), m.w(0x3BE6), m.l(0xA84C), 0)
    m.sw(0x6634, 0)
    if m.l(0x70A) != 0:
        F_235b0(m, m.w(0x70A), m.w(0x70C), m.w(0x8CB0))
    if m.w(0xC6) == 1:
        P.tm_save(m, m.w(0x8501), m.l(0x84FD), m.w(0x84EE),
                    m.w(0x84F0), m.l(0x84F7), m.w(0x84FB))
        P.tm_image(m, m.w(0x8501), m.w(0x84EE), m.w(0x84F0), m.l(0x84F7), m.w(0x84FB))


def F_23de7(m):
    """After the copy of the view : background of the cursor given back (TM 8), marks cleared (background
    colour), message 70E, cursor of the screens of the cockpit (75F, on the screen)."""
    if m.w(0xC6) == 1:
        P.tm_restore(m, m.w(0x8501), m.l(0x84FD), m.w(0x84EE),
                       m.w(0x84F0), m.l(0x84F7), m.w(0x84FB))
    if byte(m, 0x8CF6) != 0xFF:
        F_23753(m, byte(m, BG), byte(m, 0x8CF6), 0, 0, 2, 0x79E)
        m.sb(0x8CF6, 0xFF)
    F_23753(m, byte(m, BG), byte(m, 0xC284), m.w(0x6641), 1, 1, 0x796)
    if m.l(0x70E) != m.l(0x70A) and m.l(0x70E) != 0:
        F_2372e(m, 0)
    if F_215d3(m) and m.l(0x75F) != 0:
        P.tm_save(m, SCREEN, m.l(0x75F), m.w(0x8D3E), m.w(0x8D40),
                    m.l(0x763), m.w(0x767))
        P.tm_image(m, SCREEN, m.w(0x8D3E), m.w(0x8D40), m.l(0x763), m.w(0x767))
        m.sb(0x712, 0xFF)


def F_23dcc(m):
    """Background under the cursor of the screens of the cockpit given back (0x246e6, TM 8)."""
    if F_215d3(m) and m.l(0x75F) != 0 and m.l(0x763) != 0:
        P.tm_restore(m, SCREEN, m.l(0x75F), m.w(0x8D3E), m.w(0x8D40),
                       m.l(0x763), m.w(0x767))


def F_221e2(m):
    if F_221c4(m):
        m.sw(0x8D96, m.w(0x8D96) - 1)
        if m.w(0x8D96) <= 0:
            F_26004(m)


# --- launch : "Get Ready" (0x3e516) -------------------------------------------------------------------
def _box_letter(m, c, e):
    tmp = 0xFFF0                               # (local rectangle of the original : on its stack)
    saved = bytes(m.d[tmp:tmp + 8])
    if not P.su_box(m, VIEW, 0, 0, m.l(0x9D60), c, 0, e, 0, tmp):
        m.d[tmp:tmp + 8] = saved         # (outside the view : the original's rectangle not written ; here
        return 0                         #  0 ; never with the game's letters)
    x1 = m.w(tmp + 4)
    m.d[tmp:tmp + 8] = saved
    return x1


def F_3e490(m, s, e):
    """Width of text s (letters A..z : images of block [9D60], scale e ; space 6 e / 256)."""
    si = 0
    for ch in s:
        if ch == 10:
            break
        if 0x41 <= ch <= 0x7A:
            si += _box_letter(m, ch - 0x41, e) + 1 + (s16(e * 2) >> 8)
        elif ch == 0x20:
            si += s16(e * 6) >> 8
    return s16(si)


def F_3e516(m, string, x, y, e):
    """Text (near string) centred in x, at scale e (SUPERTM, image = letter - 'A')."""
    s = T.string_near(m, string)
    si = s16(x - int(F_3e490(m, s, e) / 2))
    yy = s16(y - (s16(e << 4) >> 9))
    for ch in s:
        if ch == 10:
            break
        if 0x41 <= ch <= 0x7A:
            c = ch - 0x41
            P.su_draw(m, VIEW, si, yy, m.l(0x9D60), c, 0, e, 0)
            si = s16(si + _box_letter(m, c, e) + 1 + (s16(e * 2) >> 8))
        elif ch == 0x20:
            si = s16(si + (s16(e * 6) >> 8))


# --- centred text (0x3e665 : pilot lost, 0x3be82) -----------------------------------------------------
def _letter_3e665(ch):                     # image of the character (A..z, '.', ','), or None
    if 0x41 <= ch <= 0x7A:
        return ch - 0x41
    return {0x2E: 0x3A, 0x2C: 0x3B}.get(ch)


def _width_3e665(m, s, img):             # 0x3e5e6 : width of the line (up to \n)
    import images
    b = m.collection(img)
    si = 0
    for ch in s:
        if ch == 10:
            break
        c = _letter_3e665(ch)
        if c is not None:                  # (0xd565 : right extent of the image, + 2)
            si += images.word(b, images.collection(b)[c], True) + 2
        elif ch == 0x20:
            si += 6
    return s16(si)


def F_3e665(m, desc, y, string):
    """Text (near string) in lines of 16, centred in 320 x 128 (y : not read), letters of block
    [9D60] without scale (image = letter - 'A' ; '.' 0x3A, ',' 0x3B ; step = right extent + 2 ;
    space 6 ; other characters skipped)."""
    import images
    s = T.string_near(m, string)
    img = m.l(0x9D60)
    b = m.collection(img)
    n = s.count(10) + 1
    di = int((0x80 - 16 * n) / 2)
    si = s16(0x140 - _width_3e665(m, s, img)) >> 1
    for k, ch in enumerate(s):
        c = _letter_3e665(ch)
        if c is not None:
            P.tm_image(m, desc, si, di, img, c)
            si = s16(si + images.word(b, images.collection(b)[c], True) + 2)
        elif ch == 0x20:
            si = s16(si + 6)
        elif ch == 10:
            si = s16(0x140 - _width_3e665(m, s[k + 1:], img)) >> 1
            di += 0x10


# --- launch of a campaign mission : tube (0x3c000) ----------------------------------------------------
def F_3c000(m, n):
    """Launch tube at distance n (more than 10) : three pieces of image [9D58] (left,
    centre, right) in the view, at scale 0x1a00 / n, around the centre of the view."""
    if n <= 0xA:
        return
    si = s16(int(0x1A00 / n))
    x, y = m.w(0x3BE0) >> 1, m.w(0x3BE2) >> 1
    tmp = 0xFFF0                               # (local rectangle of the original : on its stack)
    saved = bytes(m.d[tmp:tmp + 8])
    if not P.su_box(m, VIEW, x, y, m.l(0x9D58), 1, 0, si, 0, tmp):
        m.d[tmp:tmp + 8] = saved         # (outside the view : the original's rectangle not written ; here
        return                           #  nothing drawn ; never : the tube is around the centre)
    x0, x1 = m.w(tmp), m.w(tmp + 4)
    m.d[tmp:tmp + 8] = saved
    P.su_draw(m, VIEW, s16(x0 - 1), y, m.l(0x9D58), 0, 0, si, 0)
    P.su_draw(m, VIEW, x, y, m.l(0x9D58), 1, 0, si, 0)
    P.su_draw(m, VIEW, x1, y, m.l(0x9D58), 2, 0, si, 0)


# --- at the start of the game (0x3fd1b) ---------------------------------------------------------------
def F_3fd1b(m):
    """Text contexts set at the start : A890 (whole screen A83C, font 1, debugging) and
    9EE6 (texts of the view A812 : font 1, colours [2E1A] / 0xFF, buffer A8A6, centred) ; A83C =
    copy of 9EA2 (the screen, cleared to colour [2E16])."""
    P.tm_fill(m, SCREEN, byte(m, 0x2E16))
    m.d[0xA83C:0xA84C] = m.d[0x9EA2:0x9EB2]
    m.sw(0xA890, 0xA83C)
    m.sw(0xA89C, 0xA8A6)
    F_74e5(m, 0xA890, 1, byte(m, 0x2E1C), byte(m, 0x2E16))
    m.sw(0x9EE6, 0xA812)
    m.sw(0x9EF2, 0xA8A6)
    m.sb(0x9EF6, 2)
    F_74e5(m, 0x9EE6, 1, byte(m, 0x2E1A), 0xFF)


def F_e3cb(m, img):
    """Mouse cursor (at the start) : image img (block 0 of ARROW.VGA), save buffer
    (heap) of the size of the largest of its images (0xd268), image 1 at rest."""
    from images import collection
    m.sl(0x84F7, img)
    n = max(size_image(m, k, img) for k in range(len(collection(m.collection(img)))))
    m.sl(0x84FD, m.boundary(0x1058D, n, 0x10))
    m.sw(0x84FB, 1)


# --- loading of the cockpit (0x3f068) -----------------------------------------------------------------
def size_image(m, n, img):
    """0xd2c2 : bytes of a save of the rectangle of image n (width + 3 below 12 pixels)."""
    from images import collection, word
    if (img >> 16) & 0xFFFF == 0:
        raise ia.NotModelled("image block missing (0xd2c2)")
    block = m.collection(img)
    offs = collection(block)
    if n >= len(offs) or 4 * n >= word(block, 4):
        raise ia.NotModelled("image outside the block (0xd306)")
    dr, ga, ha, ba = (word(block, offs[n] + 2 * k, True) for k in range(4))
    w = (dr + ga + 1) & 0xFFFF
    if w < 0xC:
        w += 3
    return (w * ((ba + ha + 1) & 0xFFFF)) & 0xFFFFFFFF


def F_74e5(m, c, font, c1, c2):
    """Text context c : font n (block n of file 0 = FONTS.FNT, kept at 9EB4 + 4 n),
    colours 1 and 2 ; current context."""
    a = 0x9EB4 + 4 * font
    if m.l(a) == 0:
        m.sl(a, m.boundary(0x72DB, 0, font, 0x10 if font == 1 else 0))
    m.sl(c + 6, m.l(a))
    m.sb(c + 0xA, c1)
    m.sb(c + 0xB, c2)
    T.F_d820(m, c)


def F_3efc2(m):
    """Left screens (9F36, context 9F02, mode 1) and right screens (9F4A, 9F24, mode 3 / 5)."""
    import boundaries
    m.d[0x9F4A:0x9F5A] = m.d[0x9EA2:0x9EB2]
    m.d[0x9F36:0x9F46] = m.d[0x9F4A:0x9F5A]
    F_74e5(m, 0x9F02, 2, byte(m, 0x2E1C), byte(m, 0x2E16))
    m.sw(0x9F02, 0x9F36)
    m.sw(0x9F0E, 0xA8A6)
    boundaries.f_22048(m, 0, 1)
    m.sw(0xCA46, 0)
    F_74e5(m, 0x9F24, 2, byte(m, 0x2E1C), byte(m, 0x2E16))
    m.sw(0x9F24, 0x9F4A)
    m.sw(0x9F30, 0xA8A6)
    boundaries.f_22048(m, 1, 3 if m.w(0x3077) else 5)
    m.sw(0xCA48, 0)


def list_images(m, lst, default):
    """0x3e8f0 : images of a list (pointer of the field, file (-1 : default), block ; end 0)
    loaded (0x72db) if the field is zero."""
    si = lst
    while m.w(si):
        p, f, b = (m.w(si + 2 * k) & 0xFFFF for k in range(3))
        if m.l(p) == 0:
            m.sl(p, m.boundary(0x72DB, default if f == 0xFFFF else f, b, 0))
            if m.l(p) == 0:
                return 0
        si += 6
    return 1


def F_3f068(m, cls):
    """Cockpit of ship_class cls (file ship_class + 0x11) : images (lists 2DD0, 2DB2), table of the
    views (block 6), descriptors of the screens and of the gauges, text contexts (fonts of
    FONTS.FNT), number fields (speeds, shields), save buffers (heap) ; texts
    of the communications (0x3118d)."""
    import mission
    if m.w(0x2E10) == 1:
        if byte(m, 0xBFF4) == cls & 0xFF:
            return
        mission.F_3f459(m)                   # (another cockpit loaded : freed first)
    m.sw(0x2E10, 1)
    m.sb(0xBFF4, cls)
    m.sb(0x9D64, mission.cockpit_file(cls))
    for i in range(4):                        # 0x245ab
        m.sw(0x8CB2 + 2 * i, 0)
    mission.F_21aea(m)
    for i in range(7):                        # 0x21ccb
        m.sb(0x8CA8 + i, 0)
        m.sb(0x8D8E + i, 0)
    if F_221c4(m):                            # 0x5363 (a radio message in progress : stopped)
        F_26004(m)
    if m.w(0xA812) != 0:
        m.boundary(0xE101, 0xA812)
    list_images(m, 0x2DD0, s8(m.b(0x9D64)))
    m.sw(0x9EB2, m.boundary(0x724C, s8(m.b(0x9D64)), 6))
    m.d[0xA854:0xA864] = m.d[0x9EA2:0x9EB2]
    F_3efc2(m)
    F_74e5(m, 0x9EC4, 2, byte(m, 0x2E1C), byte(m, 0x2E16))
    m.sw(0x9EC4, 0x9EA2)
    T.F_d820(m, 0x9EC4)
    k = s8(m.b(0xBFF4))
    for field, t in ((4, 0x46BC), (5, 0x46D0), (2, 0x46E4), (3, 0x46F8)):
        T.F_d83e(m, m.w(t + 2 + 4 * k), m.w(t + 4 * k))
        __import__("instruments").F_21838(m, field, 0x9EC4)
    m.d[0x9F3A:0x9F42] = m.d[0x470C + 8 * k:0x470C + 8 * k + 8]
    m.d[0x9F4E:0x9F56] = m.d[0x4734 + 8 * k:0x4734 + 8 * k + 8]
    if getattr(m, "ems", False):              # (the Falcon : the hands of a PC with EMS)
        __import__("instruments").hands_load(m)
    if m.l(0xA88C) != 0:
        __import__("instruments").F_3f20f(m)
    list_images(m, 0x2DB2, 0)
    m.sl(0x8CBE, (m.ds << 16) | m.boundary(0x4ADF, size_image(m, 2, m.l(0xA84C)) & 0xFFFF))
    m.sl(0x769, 0)
    di = 0
    for si in range(s8(m.b(0xC472))):
        t = m.w(0xC473 + 5 * si)
        if m.w(0x49DE + 0x6F * t) == 0xB:
            di = max(di, s16(size_image(m, s16((t - 0x18) * 2 + 1), m.l(0xA864))))
    if di:
        m.sl(0x769, m.boundary(0x1058D, di, 0))
    m.sl(0x75F, 0)
    if m.l(0x763) != 0:
        di = 0
        for si in range(8):
            di = max(di, s16(size_image(m, si, m.l(0x763))))
        if di:
            m.sl(0x75F, m.boundary(0x1058D, di, 0))
    m.sl(0x926, 0)
    di = 0
    for si in range(9):
        di = max(di, s16(size_image(m, si, m.l(0xA864))))
    if di:
        m.sl(0x926, m.boundary(0x1058D, di, 0))
    for i in range(10, 0, -1):               # 0x22ff2
        m.sw(0x8CC8 + 2 * i, 0)
    m.sw(0x77B, -1)
    m.boundary(0x3118D)
    m.sb(0xADE, 0)
    m.sw(0x767, 8)
    if m.w(0x9D86) == 2 or ia.s32(m.l(0x9D88)) > 0x59D8 or getattr(m, "ems", False):
        m.sb(0xAE0, 1)                        # (the Falcon : m.ems, the memory of a PC with EMS)
    else:
        m.sb(0xAE0, 0)


# functions of the original outside the model, replayed (pc.MemPC.boundary) : loading of a block,
# memory freed, buffer of the view allocated / freed
BOUNDARIES = (0x72DB, 0x10612, 0x70C4, 0xDC35, 0xE101, 0x724C, 0x4ADF, 0x1058D, 0x3118D,
              0xEC9D, 0xEC5F)     # (mouse cursor of the original : hidden, shown)

# name : (entry, exit, model) : piece of code of the original (offsets of WC.EXE)
SITES = {
    "53bb": (0x6CBC, 0x6CC0, F_53bb),
    "strip": (0x6CD6, 0x6CF4, strip_trainsim),
    "6bfa": (0x6CB3, 0x6CB7, F_6bfa),
    "23c9e": (0x6B46, 0x6B4B, F_23c9e),
    "221e2": (0x6CAE, 0x6CB3, F_221e2),
    "23dcc": (0x6CB7, 0x6CBC, F_23dcc),
    "23de7": (0x6CC7, 0x6CCC, F_23de7),
    "d8de": (0xD8DE, None, lambda m, ch, *_: T.chr_(m, ch), "function"),
    "24bba": (0x6EE3, 0x6EE8, lambda m: __import__("instruments").F_24bba(m, m.regs["si"])),
    "3e516": (0x3E516, None, lambda m, c, x, y, e, *_: F_3e516(m, c & 0xFFFF, x, y, e), "function"),
    "3c000": (0x3C000, None, lambda m, n, *_: F_3c000(m, n), "function"),
    "3f068": (0x3F068, None, lambda m, c, *_: F_3f068(m, c), "function"),
    "3ea73": (0x3EA73, None, lambda m, v, *_: __import__("instruments").F_3ea73(m, v), "function"),
    # navigation map in flight (key N : 0x32e7f)
    "32c1c": (0x32C1C, None, lambda m, *_: _nm().F_32c1c(m), "function"),
    "32e2e": (0x32E2E, None, lambda m, *_: _nm().F_32e2e(m), "function"),
    "32977": (0x32977, None, lambda m, a, *_: _nm().F_32977(m, a), "function"),
    "3253b": (0x3253B, None, lambda m, c, aye, *_: _nm().F_3253b(m, c & 0xFF, aye), "function"),
    "328d0": (0x328D0, None, lambda m, f, *_: _nm().F_328d0(m, f), "function"),
    "32d10": (0x32D10, None, lambda m, x, y, *_: _nm().F_32d10(m, s16(x), s16(y)), "function"),
    "32dcc": (0x32DCC, None, lambda m, *_: _nm().F_32dcc(m), "function"),
    "7ba1": (0x7BA1, None, lambda m, p, *_: _nm()._7ba1(m, m.w(p + 2)), "function"),
}


def _nm():
    import navmap
    return navmap
