#!/usr/bin/env python3
# Minimal briefing of a campaign mission : the lines of BRIEFING.000 as subtitles, without
# the scenes (room, map, animated faces). Subtitle like the original (checked to the pixel on
# the 24 lines of mission 1 : check_briefing.py) : font 0 of FONTS.FNT, paragraph centred
# at y = 160 over the whole width, colour of the speaker (table 2E34), codes replaced (0x355e4).
# BRIEFING.000 : block 4 x series + number ; in the header, 10 offsets (longs) : lines and texts
# of the briefing, of the debriefing, then of the conversations of the bar. Line (13 bytes) : scene (0 title,
# 1-5 room, map..., 20 commander, 21 wingman, 29 player ; 254 : end), speaker (colour), ?, duration,
# offsets of the name, of the text, of the phonetics (motion of the lips), of the animation.
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402
import mission  # noqa: E402
import pilots as P  # noqa: E402
import wctext as T  # noqa: E402

FILE = "BRIEFING.000"
COLOURS = 0x2E34                # colour of the speaker (words)
DIGITS = 0x9772                # text after the codes
LOCALS = 0xFC00                  # context (0x11) and descriptor (0x10) of the subtitle (cockpit.LOCALS)
Y_SUBTITLE = 160
END = 254


BRIEFING, DEBRIEFING = 0, 2              # parts of BRIEFING.000 (lines ; texts : the next one)


def replies(series, num, part=BRIEFING):
    """Lines of the briefing (or of the debriefing) of the mission : (scene, speaker, c, duration, text,
    phonetics, animation, condition)."""
    return replies_block(mission.block(FILE, 4 * series + num), 4 * part, 4 * part + 4)


def replies_block(b, orec, otxt):
    """Lines of a block of BRIEFING.000 : in the header, at the offsets orec and otxt, those of the lines
    and of their texts (low words of the longs, like 0x3a385)."""
    rec = struct.unpack_from("<H", b, orec)[0]
    txt = struct.unpack_from("<H", b, otxt)[0]

    def s(o):                            # (past the end of the block : empty ; the END line of a talk
        if txt + o >= len(b):            #  without lines, series 11 mission 0)
            return b""
        return b[txt + o:b.index(b"\0", txt + o)]
    out, k = [], rec
    while True:
        a, p, c, d, o1, o2, o3, o4 = struct.unpack_from("<BBBH4H", b, k)
        out.append((a, p, c, d, s(o2), s(o3), s(o4), s(o1)))
        if a == END:
            break
        k += 13
    return out


def scene_played(r, prev):
    """Scene of line r (0x34b2e) : beyond 0x3b (6 bits), and 18, 19, 31 to 49 (its table's default), no
    preparation : that of the previous one goes on (255 : the continuation of a close-up)."""
    s = r[0] & 0x3F
    return prev if s > 0x3B or s in (18, 19) or 31 <= s <= 49 else s


# --- conditions of the lines (0x3455c) ----------------------------------------------------------------
def _state_wingman(m, p):
    """0x344c2 : wingman p (C260 + 2 p : mission of his death, 4 series + mission ; 0 alive) : 3 alive,
    1 dead during this mission, 2 before ; later : the original returns ax as it is (C255)."""
    v = m.w(0xC260 + 2 * p)
    if v == 0:
        return 3
    cur = ia.m16(m.b(0xC256) * 4 + m.b(0xC255))
    if cur == v:
        return 1
    return 2 if cur > v else m.b(0xC255)


def _all_objectives(m):                  # 0x34494 : objectives 0 to BD18 - 1 all completed (0x227ac)
    return 1 if all(m.b(0xD25E + 0x19 * k) & 2 for k in range(m.b(0xBD18))) else 0


def condition(m, cond):
    """0x3455c : condition of a line (bytes : operation, then numbers separated by
    commas, the last one being the line aimed at) -> number of the line aimed at (first true
    operation), or None. Operations : 1 go to ; 2 / 3 C27E < / >= a ; 4 / 5 wingman p (0x344c2) != / == 3 ;
    6 / 7 victories (9E12) zero / not ; 8 / 9 victories of the wingman (9E16) ; 10 2FFA zero ; 11 / 12
    objective k not completed / completed (0x227ac) ; 13 976E == 4 ; 14 976E < 3 ; 15 976E == 3 ; 16 2FFC !=
    1 ; 17 2FFE zero ; 18 2FFE == 1 and C27A == 1 ; 19 3000 != 1 ; 20-23 ship_class C242 != 0, 2, 3, 1 ; 24
    C242 != 1 and C242 < 3002 ; 25 C242 == 1 or C242 >= 3002 ; 26 2FFE == 1 and C27A > 1 ; 27 / 28
    objective k bit 2 (0x22766) / not ; 29 / 30 wingman == 2 / == 1 ; 31 / 32 flag 1 of C270 + p not /
    yes (0x44d10) ; 33 flags 2 and 1 not ; 34 flag 2 ; 35 points completed == possible (0x402af,
    0x4026e) ; 36 < ; 37 / 38 all the objectives / not (0x34494) ; other : nothing."""
    i = 0

    def number():                        # 0x34518 : up to ',' or ')' (atoi)
        nonlocal i
        j = i
        while cond[i] not in (0x2C, 0x29):
            i += 1
        t = cond[j:i].strip()
        i += 1
        try:
            return int(t)
        except ValueError:
            n = b""
            for ch in t:
                if not (48 <= ch <= 57 or (not n and ch in b"+-")):
                    break
                n += bytes([ch])
            return int(n) if n not in (b"", b"+", b"-") else 0
    while i < len(cond):
        op = cond[i]
        i += 1
        c = m.w(0xC242)
        if op == 1:
            return number()
        if op in (2, 3, 4, 5, 11, 12, 27, 28, 29, 30, 31, 32, 33, 34):
            a = number()
            n = number()
            if op == 2:
                true = m.w(0xC27E) < a
            elif op == 3:
                true = m.w(0xC27E) >= a
            elif op == 4:
                true = _state_wingman(m, a) != 3
            elif op == 5:
                true = _state_wingman(m, a) == 3
            elif op == 11:
                true = not m.b(0xD25E + 0x19 * a) & 2
            elif op == 12:
                true = bool(m.b(0xD25E + 0x19 * a) & 2)
            elif op == 27:
                true = bool(m.b(0xD25E + 0x19 * a) & 4)
            elif op == 28:
                true = not m.b(0xD25E + 0x19 * a) & 4
            elif op == 29:
                true = _state_wingman(m, a) == 2
            elif op == 30:
                true = _state_wingman(m, a) == 1
            else:
                f = m.d[(0xC270 + a) & 0xFFFF]
                if op == 31:
                    true = f & 1 == 0
                elif op == 32:
                    true = f & 1 != 0
                elif op == 33:
                    true = f & 2 == 0 and f & 1 == 0
                else:
                    true = f & 2 != 0
        elif 6 <= op <= 38 and op not in (27, 28):
            n = number()
            true = {6: m.w(0x9E12) == 0, 7: m.w(0x9E12) != 0, 8: m.w(0x9E16) == 0, 9: m.w(0x9E16) != 0,
                    10: m.w(0x2FFA) == 0, 13: m.w(0x976E) == 4, 14: m.w(0x976E) < 3, 15: m.w(0x976E) == 3,
                    16: m.w(0x2FFC) != 1, 17: m.w(0x2FFE) == 0,
                    18: m.w(0x2FFE) == 1 and m.w(0xC27A) == 1, 19: m.w(0x3000) != 1, 20: c != 0, 21: c != 2,
                    22: c != 3, 23: c != 1, 24: c != 1 and c < m.w(0x3002),
                    25: c == 1 or c >= m.w(0x3002), 26: m.w(0x2FFE) == 1 and m.w(0xC27A) > 1,
                    35: _points(m, True) == _points(m, False), 36: _points(m, True) < _points(m, False),
                    37: _all_objectives(m) != 0, 38: _all_objectives(m) == 0}.get(op)
            if true is None:             # (operations without effect : only the number is read)
                continue
        else:
            continue
        if true:
            return n
    return None


def _points(m, filled):
    return mission.F_402af(m) if filled else mission.F_4026e(m)


def cont(m, reps):
    """Lines played (0x34b2e : conditions evaluated before each line, jump without playing it) :
    numbers in order, up to the end (254)."""
    k, out = 0, []
    while reps[k][0] != END:
        if reps[k][7]:
            n = condition(m, reps[k][7])
            if n is not None and n != k:
                k = n
                continue
        out.append(k)
        k += 1
    return out


def _strcat(m, t):
    n = len(T.string_near(m, DIGITS))
    m.d[DIGITS + n:DIGITS + n + len(t) + 1] = t + b"\0"


def _dec(v, width=0):
    return b"%0*d" % (width, v) if width else b"%d" % v


def F_355e4(m, src):
    """Text src (bytes) with its codes replaced in DIGITS : $C callsign of the player ([C240] +
    0xE), $N / $P his name, $R his rank (17BE ; double '.' avoided), $S name of the series (9574), $T time
    ([9556] : bytes hour, minutes : %02d:%02d), $D date ([9558] : day, year : %03d.%03d of the year
    then of the day), $E (12E8, 12E6), $K / $L (9E12, 9E16 : %d), $A the medal ([1418 + 2 [976E]]), $W k the
    string [986A + 2 k] ; other : nothing."""
    m.d[DIGITS] = 0
    p = m.w(0xC240) & 0xFFFF
    i = 0
    while True:
        q = src.find(b"$", i)
        if q < 0:
            break
        _strcat(m, src[i:q])
        c = src[q + 1] if q + 1 < len(src) else 0
        i = q + 2
        if c == 0x43:
            _strcat(m, T.string_near(m, p + 0xE))
        elif c in (0x4E, 0x50):
            _strcat(m, T.string_near(m, p))
        elif c == 0x52:
            _strcat(m, T.string_near(m, m.w(0x17BE + 2 * m.w(p + 0x1E))))
            n = len(T.string_near(m, DIGITS))
            if m.d[DIGITS + n - 1] == 0x2E and i < len(src) and src[i] == 0x2E:
                m.d[DIGITS + n - 1] = 0
        elif c == 0x53:
            _strcat(m, T.string_near(m, 0x9574))
        elif c == 0x54:
            a = m.w(0x9556) & 0xFFFF
            _strcat(m, _dec(m.b(a), 2) + b":" + _dec(m.b(a + 1), 2))
        elif c == 0x44:
            a = m.w(0x9558) & 0xFFFF
            _strcat(m, _dec(m.w(a + 2), 3) + b"." + _dec(m.w(a), 3))
        elif c == 0x45:
            _strcat(m, _dec(m.w(0x12E8), 3) + b"." + _dec(m.w(0x12E6), 3))
        elif c == 0x4B:
            _strcat(m, _dec(m.w(0x9E12)))
        elif c == 0x4C:
            _strcat(m, _dec(m.w(0x9E16)))
        elif c == 0x41:                      # the medal's name ([1418 + 2 [976E]])
            _strcat(m, T.string_near(m, m.w(0x1418 + 2 * m.w(0x976E))))
        elif c == 0x57:                      # the string [986A + 2 k], k : the next character ('0' + n : the
            k = src[i] if i < len(src) else 0  #  name of pilot n, 98CA + 2 n)
            i += 1
            _strcat(m, T.string_near(m, m.w(0x986A + 2 * (k - 256 if k > 127 else k))))
    _strcat(m, src[i:])
    return DIGITS


SCENE = 0x9ED6                   # descriptor of the buffer of the scene
TABLE_SCENE = 0x830C + 2 * 24    # (Falcon : lines 24 to 151 of the screen, TABLE_VGA of world.py)


def begin(m):
    """Screen cleared (black) before the first line ; on the Falcon, buffer of the scene = the screen from
    line 24 (the original : off-screen buffer copied at y = 24) ; images of the room."""
    m.display(0x7EEB, 0x18, 2, 1)            # (0x33365 : the music of the briefing, faded in 1 tick)
    P.tm_fill(m, 0x9EA2, 0)
    for k, v in enumerate((0xA000, TABLE_SCENE, 0, 0, 319, 127, 0, 0xA000)):
        m.sw(SCENE + 2 * k, v)
    load_images(m)


def subtitle(m, r):
    """Line r : area of the subtitle (y 160 to 199) cleared, text centred (font 0, colour of the
    speaker [2E34 + 2 p]). Context and descriptor in LOCALS (copies of 9EE6 and of the screen 9EA2) ;
    font 0 loaded once, kept at 9EB4 (like 0x74e5)."""
    c, desc = LOCALS, LOCALS + 0x12
    m.d[desc:desc + 0x10] = bytes(m.d[0x9EA2:0x9EB2])
    for k, v in enumerate((0, Y_SUBTITLE, 319, 199)):
        m.sw(desc + 4 + 2 * k, v)
    P.tm_fill(m, desc, 0)
    m.d[c:c + 0x11] = bytes(m.d[0x9EE6:0x9EE6 + 0x11])
    m.sw(c, desc)
    if m.l(0x9EB4) == 0:
        m.sl(0x9EB4, m.boundary(0x72DB, 0, 0, 0))
    m.sl(c + 6, m.l(0x9EB4))
    m.sb(c + 0xA, m.w(0x9886) if r[1] == 0xFF else m.w(COLOURS + 2 * r[1]))   # (0xff : the previous one)
    F_355e4(m, r[4])
    T.F_7597(m, c, 0, Y_SUBTITLE, DIGITS, 2)


# --- scenes (first image of each one ; animations : play, below) --------------------------------------
# Buffer of the scene : descriptor (320 x 128 ; the original : 9ED6, off screen, copied at y = 24) ;
# images : [988C] BRIEFING.VGA block 0 (backgrounds), [975A] block 1 (wall screen), [975E] block 3 (gestures of the
# commander), [987E] block 4 (bodies of the audience), [9872] block 5 (heads), [9888] block 2 (commander
# in front of the screen) ; file 4 = BRIEFING.VGA.
# Audience : 8 records of 16 bytes at 136E (x, y of the body, x, y of the head, scale, presence 1378,
# image of the head 1379, number of images 137A, table of the images per frame [137B]) ; per frame f :
# angle of the head 14E8 + 0x18 p + 2 f, offsets 1428 / 1488 + 0xC p + f (bytes).
FILE_BRIEFING = 4
FILE_COCKPIT = 8                 # COCKPIT.VGA (block 2 : frame of the navigation map)
IMAGES = ((0x988C, 0), (0x975A, 1), (0x975E, 3), (0x987E, 4), (0x9872, 5))
AUDIENCE = IMAGES[3:]              # (bodies and heads : freed by the scenes of the commander)


def load_images(m):
    """Images of the room (0x33310 : start of the briefing ; 0x10:0x23b = loading of a block)."""
    for a, block in IMAGES:
        if m.l(a) == 0:
            m.sl(a, m.boundary(0x72DB, FILE_BRIEFING, block, 0))


def F_35151(m, D, p, f, v):
    """Pilot p of the audience, frame f : head (SUPERTM, image [1379] (+ v if v < [137A]), angle, scale
    [1376]) then body (image f, without angle) ; nothing if absent (1378 = 0)."""
    a = 0x136E + 16 * p
    if m.b(a + 0xA) == 0:
        return
    di = m.b(a + 0xB)
    if m.b(a + 0xC) > v:
        di += v
    scl = m.w(a + 8)
    angle = m.w(0x14E8 + 0x18 * p + 2 * f)
    x = ia.m16(m.w(a + 4) + m.b(0x1428 + 0xC * p + f))
    y = ia.m16(m.w(a + 6) + m.b(0x1488 + 0xC * p + f))
    P.su_draw(m, D, x, y, m.l(0x9872), di, angle, scl, 0)
    P.su_draw(m, D, m.w(a), ia.m16(m.w(a + 2) + 0xA), m.l(0x987E), f, 0, scl, 0)


def _room(m, D, wall, v):
    for a, block in AUDIENCE:                   # (audience freed by a scene of the commander : reload)
        if m.l(a) == 0:
            m.sl(a, m.boundary(0x72DB, FILE_BRIEFING, block, 0))
    P.tm_image(m, D, 0, 0, m.l(0x988C), 0)
    P.tm_image(m, D, 0xF1, 0x3C, m.l(0x975A), wall)
    P.tm_image(m, D, 0xF1, 0x40, m.l(0x975A), 0x16)
    for p in range(8):
        F_35151(m, D, p, 0, v(p))


def _commander(m, D, image):
    """Commander in front of the screen (block 2 of BRIEFING.VGA, loaded for the scene) : backgrounds 1 and 2 (x -0x60
    and 0xE0), commander at (0xF0, 0x7F), background 3 at (0xFC, 0x7F)."""
    for a in (0x9888, 0x987E, 0x9872):           # (images freed : 0x10:0x24)
        if m.l(a):
            m.boundary(0x70C4, a, 0)
            m.sl(a, 0)
    m.sl(0x9888, m.boundary(0x72DB, FILE_BRIEFING, 2, 0))
    P.tm_image(m, D, -0x60, 0, m.l(0x988C), 1)
    P.tm_image(m, D, 0xE0, 0, m.l(0x988C), 2)
    P.tm_image(m, D, 0xF0, 0x7F, m.l(0x9888), image)
    P.tm_image(m, D, 0xFC, 0x7F, m.l(0x988C), 3)


FILE_FACES = 6                         # TALKING.VGA
# 0x357c2 : background of the close-ups according to [1659] (0 -> 4, 1 -> 5... ; -1 (5-7, beyond 13) : filled with
# 2E16 ; 2, 8 : zoom effect (0x4c0:0x2a), outside the model)
BGS_FACE = {0: 4, 1: 5, 3: 1, 4: 2, 5: -1, 6: -1, 7: -1, 9: 2, 10: 0, 11: 1, 12: 0, 13: 1}


def _face(m, D, si):
    """Close-up of speaker si (scene 20 + si : 0x357c2 then 0x35b0c(-1, -1)) : background [165D] (image of
    [988C]), face (TALKING.VGA block si, image 0) ; eyes and mouth (positions 12EA + 8 si) : by
    the animation, not on the first image ; foregrounds [9AE0] (1659 = 5 : image 10 ; 6 : 10 and 11)."""
    c = m.w(0x1659)
    if c in (2, 8):                      # stars behind the character (the bar : 0x34b2e mode 2)
        import funeral
        m.sw(0x165D, c // 8)             # (2 : background 0, stars in the scene cut at y 0x4C ; 8 :
        m.display(0x3EEDA, 0)          #  background 1, stars in the whole scene)
        if c == 2:
            m.d[0x9D46:0x9D56] = m.d[D:D + 0x10]
            m.sw(0x9D50, 0x4C)
        funeral.stars_init(m, 0x9D46 if c == 2 else D, -1, 0x10)
        m.sw(0x165F, 1)
    else:
        m.sw(0x165D, BGS_FACE.get(c, -1))
    if m.w(0x165B) != si and m.l(0x9888):
        m.boundary(0x70C4, 0x9888, 0)
        m.sl(0x9888, 0)
    if m.l(0x9888) == 0:
        m.sl(0x9888, m.boundary(0x72DB, FILE_FACES, si, 0))
    m.sw(0x165B, si)
    if m.l(0x9890) == 0:
        m.sl(0x9890, m.boundary(0x72DB, FILE_FACES, 0xB, 0))
    for k, a in enumerate((0x98A4, 0x98A6, 0x98A0, 0x98A2)):
        m.sw(a, m.w(0x12EA + 8 * si + 2 * k))
    _face_image(m, D, -1, -1)


def _face_image(m, D, mouth, eyes):
    """0x35b0c : image of a close-up : background (according to [9770] and [165D]), face [9888] image 0, eyes
    (image eyes + 0xB at (98A4, 98A6)) and mouth (image mouth + 1 at (98A0, 98A2)) if > -1,
    foregrounds [9AE0] (1659 = 5 : image 10 ; 6 : 10 and 11)."""
    c = m.w(0x1659)
    if m.w(0x165F) == 1:                 # (stars : 0x3b07b)
        import funeral
        funeral.stars(m)
    t = m.w(0x9770)
    if t == 3:
        P.tm_fill(m, D, m.b(0x2E25) & 0xFF)
    elif not 0 <= t <= 5:
        P.tm_fill(m, D, m.b(0x2E16) & 0xFF)
    elif m.w(0x165D) != -1:
        P.tm_image(m, D, 0, 0, m.l(0x988C), m.w(0x165D))
    else:
        P.tm_fill(m, D, m.b(0x2E16) & 0xFF)
    P.tm_image(m, D, 0, 0, m.l(0x9888), 0)
    if eyes > -1:
        P.tm_image(m, D, m.w(0x98A4), m.w(0x98A6), m.l(0x9888), eyes + 0xB)
    if mouth > -1:
        P.tm_image(m, D, m.w(0x98A0), m.w(0x98A2), m.l(0x9888), mouth + 1)
    if m.w(0x1661):                      # accessory (scene + 0x40) : [9890] image min(speaker, 1) (0x70a0)
        P.tm_image(m, D, 0, 0, m.l(0x9890), min(m.w(0x165B), 1))
    if c in (5, 6):
        if c == 6:
            P.tm_image(m, D, 0, 0, m.l(0x9AE0), 0xA)
        P.tm_image(m, D, 0, 0, m.l(0x9AE0), 0xB if c == 6 else 0xA)


def _room_debrief(m, D):
    """0x3422f : room of the debriefing (BRIEFING.VGA block 6, [988C]) : background (images 2, 3 at x [164F]),
    layers (4, 5 at [1651] ; 8 at [1657] ; 7 at [1653]), the wingman of the series (D90 : image D90 + 9, and
    6, at [1655]) if he is alive (C260)."""
    img = m.l(0x988C)
    P.tm_image(m, D, m.w(0x164F), 0, img, 2)
    P.tm_image(m, D, ia.m16(m.w(0x164F) + 0x140), 0, img, 3)
    P.tm_image(m, D, ia.m16(m.w(0x1651) - 1), 0x7F, img, 4)
    P.tm_image(m, D, m.w(0x1651), 0x7F, img, 5)
    P.tm_image(m, D, m.w(0x1657), 0x7F, img, 8)
    a = m.w(0xD90)
    if m.w(0xC260 + 2 * a) == 0:
        if a != 0:
            P.tm_image(m, D, m.w(0x1655), 0x20, img, a + 9)
        P.tm_image(m, D, m.w(0x1655), 0x20, img, 6)
        if a == 0:
            P.tm_image(m, D, m.w(0x1655), 0x20, img, a + 9)
    P.tm_image(m, D, m.w(0x1653), 0x7F, img, 7)


def scene(m, D, s, c=0xFE):
    """First image of scene s in buffer D (c : 3rd byte of the line, kept at 1659 except FE) :
    0 room and wall screen (0x33c57, frame 0), 1 room (0x33da0), 5 end (0x33e5e, frame 0) ; 2 and 3
    commander in front of the screen (0x35061 ; 0x34037 : image [15FA] of its animation) ; 20 to 30 close-up
    of speaker s - 20 (0x357c2). Other scenes : nothing (4 : the navigation map, plan)."""
    if c != 0xFE:
        m.sw(0x1659, c - 256 if c > 127 else c)
    if 20 <= s <= 30:
        _face(m, D, s - 20)
    elif s == 0:
        _room(m, D, 0, lambda p: m.b(m.w(0x137B + 16 * p) & 0xFFFF))
    elif s == 1:
        _room(m, D, 0x15, lambda p: 0)
    elif s == 5:
        _room(m, D, 0, lambda p: 0)
    elif s == 2:
        _commander(m, D, 0)
        m.boundary(0x70C4, 0x9888, 0)           # (freed after the image : 0x35061)
        m.sl(0x9888, 0)
    elif s == 3:
        _commander(m, D, m.b(0x15FA))
    # (10, 11 : the debriefing, and the others : nothing before the animation)


TABLE_PLAN = 0x830C + 2 * 4     # (Falcon : map on the screen from line 4)


def prepare(m, series, num):
    """Before the briefing (like the original at the start of the briefing) : data of the mission (0x3601a) and
    navigation points (0x31c3e), which the map shows."""
    mission.F_3601a(m, series, num)
    mission.F_31c3e(m)


def plan(m):
    """Scene 4 (0x3633b, 0x32c84) : area of the scene cleared (2E16), chosen point 660D = [1659], navigation
    map (navmap.F_32a62 : frame COCKPIT.VGA block 2 at [117C], positions of the ship
    points 0x22b25) in a buffer of 260 x 156 that the original copies to the screen at y = 4 ; on the
    Falcon, this buffer is the screen from line 4 (then the descriptor of the scene is given back ;
    font 2 freed : 0x7550)."""
    import navmap
    P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
    m.sb(0x660D, m.w(0x1659))
    saved = bytes(m.d[SCENE:SCENE + 0x10])
    m.sl(0x117C, m.boundary(0x72DB, FILE_COCKPIT, 2, 0))
    for k, v in enumerate((0xA000, TABLE_PLAN, 0, 0, 0x103, 0x9B, 0, 0xA000)):
        m.sw(SCENE + 2 * k, v)
    P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
    for n in range(m.b(0xBD18)):
        mission.F_22b25(m, n)
    navmap.F_32a62(m, 0x12C4, 0)
    m.sl(0x9EBC, 0)
    m.d[SCENE:SCENE + 0x10] = saved


def end_plan(m):
    """End of scene 4 (0x3633b) : screen filled with 2E16 from line 4 (top of the copy of the map,
    9EA8 = 4) to line 151."""
    d = LOCALS + 0x12
    m.d[d:d + 0x10] = bytes(m.d[0x9EA2:0x9EB2])
    for k, v in enumerate((0, 4, 319, 0x97)):
        m.sw(d + 4 + 2 * k, v)
    P.tm_fill(m, d, m.b(0x2E16) & 0xFF)


def reply(m, r, prev):
    """Line r (prev : scene of the previous one, None at the start) : [1659] = 3rd byte (except FE) ; scene
    redrawn if it changes (the map, scene 4 : at each line, the chosen point following [1659]) ;
    subtitle."""
    if r[2] != 0xFE:
        m.sw(0x1659, r[2] - 256 if r[2] > 127 else r[2])
    if prev == 4 and r[0] != 4:
        end_plan(m)
    if r[0] == 4:
        plan(m)
    elif r[0] != prev:
        scene(m, SCENE, r[0])
    subtitle(m, r)


# --- animations (one step per vertical retrace of the VGA : 70 Hz ; durations in ticks of 60 Hz) -----
# Each line is played step by step (play : generator) : at each step, "image" if an image is
# shown (the original : 0x54f8, wait for the vertical retrace then copy of the buffer), else "step".
# On the Falcon, 7 steps every 5 VBLs (70 Hz) ; the image shown is the last state.
IMAGE, STEP = "image", "step"


def steps_of(duration):
    """Duration in ticks of 60 Hz -> steps of 70 Hz."""
    return duration * 7 // 6


def list_phonetic(m, t):
    """0x3553e : mouth of each letter (table 167A ; '$' : 9) and its number of steps (digits that
    follow, 1 else) ; other characters : nothing. End : -1."""
    out, i = [], 0
    while i < len(t):
        c = t[i]
        i += 1
        if c == 0x24:
            v = 9
        elif 0x61 <= c <= 0x7A:
            v = m.w(0x167A + 2 * c)
        else:
            continue
        n, ch = 1, b""
        while i < len(t) and 0x30 <= t[i] <= 0x39:
            ch += t[i:i + 1]
            i += 1
            n = int(ch)
        out.append((v, n))
    return out + [(-1, 0)]


def list_animation(t):
    """0x354a0 : "RA45,81,01," -> R : restart (-2) ; else (hexadecimal digit, number up to the
    comma) : image of the eyes and its number of steps. End : -1."""
    out, i, k = [], 0, 0
    while i < len(t):
        c = t[i]
        i += 1
        if c == 0x52:
            out.append((-2, k))
            continue
        v = c - 0x37 if 0x41 <= c <= 0x46 else c - 0x30
        ch = b""
        while i < len(t) and t[i] != 0x2C:
            ch += t[i:i + 1]
            i += 1
        i += 1
        out.append((v, int(ch or b"0")))
        k += 1
    return out + [(-1, 0)]


class _List:
    """Reading of a list (0x3595f, 0x36424) : step counter ; at the first step, element 0 is
    skipped (the pointer advances before the read, like the original)."""

    def __init__(self, l):
        self.l, self.k, self.n, self.v = l, 0, 0, 0

    def step(self):
        """-> "over" the first time the end is read, else None ; self.v : current value."""
        n = self.n
        self.n -= 1
        if n != 0:
            return None
        if self.l[self.k][0] != -1:
            self.k += 1
        if self.l[self.k][0] == -2:
            self.k = 0
        v, c = self.l[self.k]
        if v == -1:
            self.v = -1
            return "over"
        self.v, self.n = v, 2 * c
        return None

    def finished(self):
        return self.l[self.k][0] == -1


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def _wait(n):
    for _ in range(n):
        yield STEP


def _ceremony(m, r, d):
    """Scene 17 (preparation : 165B = -1 ; animation 0x3a314) : subtitle (0x355e4 ; A98E filled with
    2E16, 0x109b2 "%X%Y%F%s%P" : x 0, y 160, colour [9886]) ; then one image of the ceremony
    (funeral.F_3a15e, B0 = 1 first) per step until the end of the duration."""
    import cockpit
    import funeral
    if r[0] == 17:
        m.sw(0x165B, -1)
    F_355e4(m, r[4])
    P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
    T.F_d820(m, 0xA82A)                  # (context of the scenes : the other subtitles, LOCALS)
    T.F_109b2(m, cockpit.string_ds(m, 0x246A), 0, 0xA0, m.w(0x9886) & 0xFF, DIGITS)
    m.sw(0xB0, 1)
    for _ in range(steps_of(d)):
        yield IMAGE if funeral.F_3a15e(m) else STEP


# --- the colonel's office (0x35e33 : 0x34b2e mode 4 ; BRIEFING.000 block 1, BRIEFING.VGA block 7 at [988C]) ------
OFFICE_SCENES = (9, 12, 13, 14, 15)
FILE_OFFICE = 1                         # (BRIEFING.000 block 1 : lines at its +0, texts at its +4)
MUSIC_OFFICE = 0x24


def _office_prep(m, s, prev):
    """Scenes 9 and 12 to 15, preparation (0x34c77 / 0x34c82) : 165B = -1 ; 12 to 15, when the scene changes :
    stars over the whole scene (0x3eeda(0), 9ED6 copied to 9D46, 0x3af36(9D46, -1, 0x10), 165F = 1)."""
    import funeral
    if s == 9 or s != prev:
        m.sw(0x165B, -1)
        if s != 9:
            m.display(0x3EEDA, 0)
            m.d[0x9D46:0x9D56] = m.d[SCENE:SCENE + 0x10]
            funeral.stars_init(m, 0x9D46, -1, 0x10)
            m.sw(0x165F, 1)


def _office_scene(m, r, d, s):
    """Scenes 9 and 12 to 15, 0x35232 : subtitle like the ceremony's (0x355e4 ; A98E filled with 2E16 ; 0x109b2 "%X%Y%F%s%P" at
    1730 : x 0, y 160, colour [9886]) ; 9 : image 0 of [988C] (the title), shown, wait (0x7adb) ; 12 to 15 :
    until the timer of the line ends, an image per step : stars (0x3b07b), image 3 of [988C], image s - 8
    (the colonel), image 8 at (0x50, 0x7F) (a key ends it : outside the model)."""
    import cockpit
    import funeral
    F_355e4(m, r[4])
    P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
    T.F_d820(m, 0xA82A)                  # (context of the scenes : the other subtitles, LOCALS)
    T.F_109b2(m, cockpit.string_ds(m, 0x1730), 0, 0xA0, m.w(0x9886) & 0xFF, DIGITS)
    img = m.l(0x988C)
    if s == 9:
        P.tm_image(m, SCENE, 0, 0, img, 0)
        yield IMAGE
        yield from _wait(steps_of(d))
        return
    for _ in range(steps_of(d)):
        if m.w(0x165F) == 1:
            funeral.stars(m)
        P.tm_image(m, SCENE, 0, 0, img, 3)
        P.tm_image(m, SCENE, 0, 0, img, s - 8)
        P.tm_image(m, SCENE, 0x50, 0x7F, img, 8)
        yield IMAGE


def office_replies():
    """Lines of the office (BRIEFING.000 block 1)."""
    return replies_block(mission.block(FILE, FILE_OFFICE), 0, 4)


def office_start(m):
    """0x35e33 before the lines : music 0x24 (0x3f764, 0x7eeb(0x24, 2, 1)), scene and subtitles (0x542b,
    0x54aa), the office (BRIEFING.VGA block 7 at [988C]), 0x34b2e mode 4 ([9770])."""
    m.display(0x3F764, MUSIC_OFFICE)
    m.display(0x7EEB, MUSIC_OFFICE, 2, 1)
    m.display(0x542B)
    mission.F_54aa(m)
    m.sl(0x988C, m.display_l(0x72DB, FILE_BRIEFING, 7, 0))
    m.sw(0x9770, 4)


def office_end(m):
    """0x35e33 after the lines : 0x34b2e's end (subtitle cleared, faces freed ; the stars' images if 165F),
    [988C] freed, font 0 (0x7550), scene freed (0x5490), music stopped (0x7f11, 0x3f7b4)."""
    import funeral
    funeral.eulogy_end(m)
    if m.w(0x165F) == 1:
        mission.F_3ef82(m)
        m.sw(0x165F, 0)
    m.display(0x10612, m.l(0x988C))
    m.sl(0x988C, 0)
    m.display(0x7550, 0)
    m.display(0x5490)
    m.display(0x7F11)
    m.display(0x3F7B4, MUSIC_OFFICE)


def office(m):
    """0x35e33 (between two missions when 2FFA = 1 : promotion, ejection, new fighter), step by step (IMAGE or
    STEP)."""
    office_start(m)
    reps, prev = office_replies(), None
    for j in cont(m, reps):
        yield from play(m, reps[j], prev)
        prev = scene_played(reps[j], prev)
    office_end(m)


# --- the medal ceremony (0x33511 : 0x34b2e mode 5 ; BRIEFING.000 block 2, BRIEFING.VGA blocks 8 at [1422] and 10
# at [988C]) ------------------------------------------------------------------------------------------------------
MEDAL_SCENES = (6, 7, 8, 16)
FILE_MEDAL = 2                          # (BRIEFING.000 block 2 : lines at its +0, texts at its +4)
MUSICS_MEDAL = (0x25, 0x26, 0x27, 0x28)
MEDAL_MUSIC = (0x27, 0x27, 0x28, 0x26, 0x28)   # (0x33681's table at cs:0x4ca : the piece after the hangar's doors)


def _medal_subtitle(m, r, fmt):
    """Subtitle of the medal's scenes (0x355e4 ; A98E filled with 2E16 ; 0x109b2 at fmt : x 0, y 160, colour
    [9886])."""
    import cockpit
    F_355e4(m, r[4])
    P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
    T.F_109b2(m, cockpit.string_ds(m, fmt), 0, 0xA0, m.w(0x9886) & 0xFF, DIGITS)


def _medal_decorations(m):
    """0x33af9 : the dress uniform ([988C] image 1, [1422] image 0xB), the rank ([1422] image rank + 0x21 at
    (0xFD, 0x26), mirrored at (0x43, 0x26)), the ribbons (C249 + k, k < 12 : image k + 0xD, rows of 0xB pixels from
    x 0xBC, the next row 3 lines lower beyond 0xE8), the medals (C244 + k, k < 5 : x [140E + 2 k] ; k < 3 : one
    image k + 0x19 per medal, 2 lines apart, then image k + 0x1C)."""
    img, bg = m.l(0x1422), m.l(0x988C)
    P.tm_image(m, SCENE, 0, 0, bg, 1)
    P.tm_image(m, SCENE, 0, 0, img, 0xB)
    rank = m.w((m.w(0xC240) & 0xFFFF) + 0x1E) + 0x21
    P.tm_image(m, SCENE, 0xFD, 0x26, img, rank)
    P.su_draw(m, SCENE, 0x43, 0x26, img, rank, 0, 0xFF, 0x10)
    x, y = 0xBC, 0x4E
    for k in range(12):
        if m.b(0xC249 + k):
            if x >= 0xE8:
                y, x = y + 3, 0xBC
            P.tm_image(m, SCENE, x, y, img, k + 0xD)
            x += 0xB
    y0 = y + 5
    for k in range(5):
        n = m.b(0xC244 + k)
        if n:
            x, y = m.w(0x140E + 2 * k), y0
            if k < 3:
                for _ in range(n):
                    P.tm_image(m, SCENE, x, y, img, k + 0x19)
                    y += 2
            P.tm_image(m, SCENE, x, y, img, k + 0x1C)


def _medal_scene(m, r, d, s):
    """Scenes 16 (0x33681 : the hangar's doors open, 81 images, then the piece of the medal [976E]), 6 (0x337e4 :
    the speaker's mouth, the line's phonetics like scene 2, [1422] image v + 1 at (0x79, 8)), 7 (0x33941 : the
    medal zoomed in from (x [140E + 2 [976E]], 0x57), 32 images, scale 51 200 / n, n from 200) and 8 (0x33a1d :
    the applause, an image per step until the timer of the line ends : [1422] image 0x26 + (9 + k) % 3) ; then the
    wait of the line (0x7adb)."""
    img, bg = m.l(0x1422), m.l(0x988C)
    if s == 16:
        _medal_subtitle(m, r, 0x16D8)
        for si in range(0, 0xA2, 2):
            P.tm_image(m, SCENE, 0, 0, img, 0x29)
            P.tm_image(m, SCENE, 0x5C - si, 0x40, img, 0x2B)
            P.tm_image(m, SCENE, si + 0xE4, 0x40, img, 0x2C)
            P.tm_image(m, SCENE, 0, 0x40, img, 0x2A)
            P.su_draw(m, SCENE, 0x13F, 0x40, img, 0x2A, 0, 0x100, 0x10)
            yield IMAGE
        yield from _wait(steps_of(d))
        k = m.w(0x976E)
        if 0 <= k <= 4:
            m.display(0x7EEB, MEDAL_MUSIC[k], 1, -1)
        return
    if s == 6:
        _medal_subtitle(m, r, 0x16E3)
        ph = _List(list_phonetic(m, r[5]))
        while not ph.finished():
            ph.step()
            P.tm_image(m, SCENE, 0, 0, bg, 0)
            P.tm_image(m, SCENE, 0, 0, img, 0)
            if ph.v > -1:
                P.tm_image(m, SCENE, 0x79, 8, img, ph.v + 1)
            yield IMAGE
        P.tm_image(m, SCENE, 0, 0, bg, 0)
        P.tm_image(m, SCENE, 0, 0, img, 0)
        yield IMAGE
        yield from _wait(steps_of(d))
        return
    if s == 7:
        import barracks
        _medal_subtitle(m, r, 0x16EE)
        x, y, n = m.w(0x140E + 2 * m.w(0x976E)), 0x57, 200
        for _ in range(0x20):
            _medal_decorations(m)
            P.su_draw(m, SCENE, x, y, img, 0xC, 0, barracks._div(0xC800, n) & 0xFFFF, 0)
            x, y, n = x - 1, y + 2, n - 1
            yield IMAGE
        yield from _wait(steps_of(d))
        return
    _medal_subtitle(m, r, 0x16F9)                # 8
    P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
    for k in range(steps_of(d)):
        P.tm_image(m, SCENE, 0, 0, bg, 0)
        P.tm_image(m, SCENE, 0, 0, img, 0)
        P.tm_image(m, SCENE, 0, 0, img, (9 + k) % 3 + 0x26)
        yield IMAGE
    yield from _wait(steps_of(d))


def medal_replies():
    """Lines of the medal ceremony (BRIEFING.000 block 2)."""
    return replies_block(mission.block(FILE, FILE_MEDAL), 0, 4)


def medal_start(m, k):
    """0x33511 before the lines (k : the medal, 3006) : the four pieces (0x3f764), music 0x25 (0x7eeb(0x25, 2,
    1)), scene and subtitles (0x542b, 0x54aa), BRIEFING.VGA blocks 8 at [1422] and 10 at [988C], [976E] = k,
    one more of it (C244 + k), 0x34b2e mode 5 ([9770]). The Golden Sun (k = 3) a second time : nothing (-> 0 ;
    3006 = -1, like after the ceremony)."""
    if k == 3 and ia._s8(m.b(0xC247)) > 0:
        m.sw(0x3006, -1)                 # (0x4080e, after the call)
        return 0
    for p in MUSICS_MEDAL:
        m.display(0x3F764, p)
    m.display(0x7EEB, 0x25, 2, 1)
    m.display(0x542B)
    mission.F_54aa(m)
    m.sl(0x1422, m.display_l(0x72DB, FILE_BRIEFING, 8, 0))
    m.sl(0x988C, m.display_l(0x72DB, FILE_BRIEFING, 10, 0))
    m.sw(0x976E, k)
    m.sb(0xC244 + k, m.b(0xC244 + k) + 1)
    m.sw(0x9770, 5)
    return 1


def medal_end(m):
    """0x33511 after the lines : 0x34b2e's end (subtitle cleared, faces freed), [988C] and [1422] freed (0x70c4),
    the music stopped (0x7f11), font 0 (0x7550), scene freed (0x5490), the pieces released (0x3f7b4) ; 3006 = -1
    (0x4080e, the caller's)."""
    import funeral
    funeral.eulogy_end(m)
    if m.w(0x165F) == 1:
        mission.F_3ef82(m)
        m.sw(0x165F, 0)
    m.display(0x70C4, 0x988C)
    m.display(0x70C4, 0x1422)
    m.display(0x7F11)
    m.display(0x7550, 0)
    m.display(0x5490)
    for p in MUSICS_MEDAL:
        m.display(0x3F7B4, p)
    m.sw(0x3006, -1)                     # (0x4080e, after the call)


def medal(m, k):
    """0x33511 (the medal k, 3006, after the debriefing), step by step (IMAGE or STEP)."""
    if not medal_start(m, k):
        return
    reps, prev = medal_replies(), None
    for j in cont(m, reps):
        yield from play(m, reps[j], prev)
        prev = scene_played(reps[j], prev)
    medal_end(m)


# --- the cinematics between two systems (0x4847b : MIDGAME.V0c, 0x34b2e mode 6) ----------------------------------
# MIDGAME.V0c (file [3978 + 2 c]) : block 0 the images of the backgrounds ([9E4C]), 1 + v the objects ([9E58] : number
# N of objects per scene (word), then 0x36 bytes per object and per scene, then their scripts), 3 + v the images of
# the objects ([9E50]), 5 + v the lines ([9E54]) ; v = 300A (0 : the threshold reached).
# Object (0x36 bytes) : +0 kind (0 : a background, its images side by side every 320 pixels ; 2 : not drawn),
# +2 its script (offset in the block), +4 / +8 / +C its start, the current place, the place of the last drawing
# (far pointers), +10 the bits of the targets (1 angle, 2 scale, 4 x, 8 y, 0x10 flags), +12 the steps to wait,
# +14 its images, +18 x, +1A y, +1C angle, +1E scale, +20 flags (SUPERTM), +22 to +2A their last additions, +2C to
# +34 the targets (x, y, angle, scale, flags).
CINE_FILES = 0x3978
CINE_REC = 0x36


def _cine_block(m, a):                  # linear address of the block at the far pointer [a]
    return m.lin(m.l(a))


def _cine_lin(m, rec, k):
    """The far pointer at rec + k, linear : the one the model wrote (m.cine_ptr : its blocks may lie beyond the
    first MB), else the original's (check_anim : its memory)."""
    p = getattr(m, "cine_ptr", {}).get(rec + k)
    if p is not None:
        return p
    off, seg = struct.unpack_from("<HH", m.ram, rec + k)
    return m.lin((seg << 16) | off)


def _cine_rw(m, a, signed=True):
    v = m.ram[a] | (m.ram[a + 1] << 8)
    return v - 0x10000 if signed and v & 0x8000 else v


def _cine_ww(m, a, v):
    m.ram[a] = v & 0xFF
    m.ram[a + 1] = (v >> 8) & 0xFF


def _cine_wfar(m, rec, k, a):
    if not hasattr(m, "cine_ptr"):
        m.cine_ptr = {}
    m.cine_ptr[rec + k] = a


def _cine_skip(m, a, ch):
    """0x47b52 : from a, the next opcode ch (the others skipped : A, L, Q 3 bytes ; B, G, J, R, W 2 ; D up to 0xFF ;
    E, P, S 1 ; X 10) -> its address, None at the end (0)."""
    while m.ram[a]:
        c = m.ram[a]
        a += 1
        if c == ch:
            return a - 1
        k = c - 0x41
        if k in (0, 11, 16):
            a += 3
        elif k in (1, 6, 9, 17, 22):
            a += 2
        elif k in (4, 15, 18):
            a += 1
        elif k == 23:
            a += 10
        elif k == 3:
            while True:
                a += 1
                if m.ram[a - 1] == 0xFF:
                    break
    return None


def _cine_clamp_scale(m, rec):
    v = _cine_rw(m, rec + 0x1E)
    _cine_ww(m, rec + 0x1E, 0x40 if v < 0x40 else 0x1FFF if v > 0x1FFF else v)


def _cine_wrap_angle(m, rec):
    v = _cine_rw(m, rec + 0x1C)
    while v < 0:
        v += 0x168
    while v >= 0x168:
        v -= 0x168
    _cine_ww(m, rec + 0x1C, v)


def _cine_draw(m, rec, si, idx):
    """An image of the object (SUPERTM, [7A8A]) at (x + si, y), its angle, scale and flags ; not drawn for a kind 2
    or when [B0] > 0."""
    if _cine_rw(m, rec) == 2 or ia.m16(m.w(0xB0)) > 0:
        return
    off, seg = struct.unpack_from("<HH", m.ram, rec + 0x14)
    img = (seg << 16) | off
    P.su_draw(m, SCENE, ia.m16(_cine_rw(m, rec + 0x18) + si), _cine_rw(m, rec + 0x1A), img, ia._s8(idx),
              _cine_rw(m, rec + 0x1C), _cine_rw(m, rec + 0x1E, False), _cine_rw(m, rec + 0x20, False))


def _cine_object(m, rec, objects):
    """0x47c2e : a step of the object's script -> 1 if it ends the scene (E, or a target reached). From +C while
    it waits (+12), else from +8 ; opcodes until 0 or the end of the step : R a b the place of object b of scene a
    (objects : its address) ; D the images (bytes up to 0xFF) drawn, the end of the step (+C : its place) ; E the
    same, then E again (the end of the scene) ; X x y angle scale flags (words) ; L / A c v : set / add (T steps to
    wait, X, Y, R angle (0 to 359), S scale (0x40 to 0x1FFF), F flags ; A keeps the addition) ; Q c v : a target
    (X, Y, R, S, F) ; P the end of the step ; W v : [9E60] = v, [3988] = 1 ; B v : a label ; J v : the end of the
    step, to label v ; G v : to label v ; others : nothing. Then the wait counts down, or : +12 = the steps to
    wait, +8 = here, the targets tested (0x47bfa : the value beyond the target in the direction of the last
    addition, or on it if none)."""
    di, wait, end = 0, 0, False
    p = _cine_lin(m, rec, 0xC) if _cine_rw(m, rec + 0x12) else _cine_lin(m, rec, 8)
    while m.ram[p] and not end:
        c = m.ram[p]
        p += 1
        if c == 0x52:                                  # R
            a, b = ia._s8(m.ram[p]), ia._s8(m.ram[p + 1])
            p += 2
            src = objects(a, b)
            m.ram[rec + 0x18:rec + 0x22] = m.ram[src + 0x18:src + 0x22]
        elif c in (0x44, 0x45):                        # D, E
            start = p - 1
            if c == 0x44:
                _cine_wfar(m, rec, 0xC, start)
            else:
                di = 1
            si, kind = 0, _cine_rw(m, rec)
            while True:
                e = m.ram[p]
                p += 1
                if e == 0xFF:
                    break
                _cine_draw(m, rec, si, e)
                if c == 0x45 or kind == 0:
                    si += 0x140
            if c == 0x45:
                p = start
            end = True
        elif c == 0x58:                                # X
            for k in range(5):
                m.ram[rec + 0x18 + 2 * k:rec + 0x1A + 2 * k] = m.ram[p + 2 * k:p + 2 * k + 2]
            p += 10
        elif c in (0x4C, 0x41, 0x51):                  # L, A, Q
            t, v = m.ram[p], _cine_rw(m, p + 1)
            p += 3
            if c == 0x51:
                k = {0x58: (0x2C, 4), 0x59: (0x2E, 8), 0x53: (0x32, 2), 0x52: (0x30, 1), 0x46: (0x34, 0x10)}.get(t)
                if k:
                    _cine_ww(m, rec + k[0], v)
                    _cine_ww(m, rec + 0x10, _cine_rw(m, rec + 0x10, False) | k[1])
                continue
            if t == 0x54:
                wait = ia.m16(wait + v) if c == 0x41 else v
                continue
            k = {0x58: (0x18, 0x22), 0x59: (0x1A, 0x24), 0x46: (0x20, 0x2A), 0x53: (0x1E, 0x28),
                 0x52: (0x1C, 0x26)}.get(t)
            if k is None:
                continue
            if c == 0x41:
                _cine_ww(m, rec + k[0], _cine_rw(m, rec + k[0]) + v)
                _cine_ww(m, rec + k[1], v)
            else:
                _cine_ww(m, rec + k[0], v)
            if t == 0x53:
                _cine_clamp_scale(m, rec)
            elif t == 0x52:
                _cine_wrap_angle(m, rec)
        elif c == 0x50:                                # P
            end = True
        elif c == 0x57:                                # W
            m.sw(0x9E60, _cine_rw(m, p))
            m.sw(0x3988, 1)
            p += 2
        elif c == 0x42:                                # B
            p += 2
        elif c in (0x4A, 0x47):                        # J, G
            if c == 0x4A:
                end = True
            v = _cine_rw(m, p, False)
            p += 2
            q = _cine_lin(m, rec, 4)
            while True:
                q = _cine_skip(m, q, 0x42) + 1
                w = _cine_rw(m, q, False)
                q += 2
                if w == v:
                    break
            p = q
    if _cine_rw(m, rec + 0x12):
        _cine_ww(m, rec + 0x12, _cine_rw(m, rec + 0x12) - 1)
        return 0
    _cine_ww(m, rec + 0x12, wait)
    _cine_wfar(m, rec, 8, p)
    bits = _cine_rw(m, rec + 0x10, False)
    if di or not bits:
        return di
    for bit, tgt, cur, add in ((0x10, 0x34, 0x20, 0x2A), (4, 0x2C, 0x18, 0x22), (8, 0x2E, 0x1A, 0x24),
                               (2, 0x32, 0x1E, 0x28), (1, 0x30, 0x1C, 0x26)):
        if bits & bit:
            t, c_, d_ = _cine_rw(m, rec + tgt), _cine_rw(m, rec + cur), _cine_rw(m, rec + add)
            if (c_ <= t) if d_ < 0 else (c_ >= t) if d_ > 0 else (c_ == t):
                di = 1
    return di


def _cine_scene(m, r, d, k):
    """0x48243 : scene k (50 + k) : [9E60] = -1, [3988] = 0, the subtitle (format 398A) ; the N objects of scene k
    (images : block 0 for the backgrounds, else 3 + v ; their script at its start) ; then a step per image, every
    object (0x47c2e) ; [9E60] counted down to 0 (then the end) ; the end : an object done ; without [9E60] (-1), the
    wait of the line."""
    import cockpit
    m.sw(0x9E60, -1)
    m.sw(0x3988, 0)
    F_355e4(m, r[4])
    P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
    T.F_109b2(m, cockpit.string_ds(m, 0x398A), 0, 0xA0, m.w(0x9886) & 0xFF, DIGITS)
    blk = _cine_block(m, 0x9E58)
    n = _cine_rw(m, blk)

    def objects(a, b):
        return blk + 2 + (a * n + b) * CINE_REC
    for j in range(n):
        rec = objects(k, j)
        img = (m.l(0x9E4C) if _cine_rw(m, rec) == 0 else m.l(0x9E50)) & 0xFFFFFFFF
        struct.pack_into("<HH", m.ram, rec + 0x14, img & 0xFFFF, img >> 16)
        _cine_wfar(m, rec, 4, blk + _cine_rw(m, rec + 2, False))
        _cine_wfar(m, rec, 8, _cine_lin(m, rec, 4))
    m.sw(0xB0, 1)
    di = 0
    while True:
        m.sw(0xB0, m.w(0xB0) - 1)
        for j in range(n):
            di |= _cine_object(m, objects(k, j), objects)
        yield IMAGE
        if ia.m16(m.w(0x9E60)) != -1:
            if m.w(0x9E60) == 0:
                di += 1
            else:
                m.sw(0x9E60, m.w(0x9E60) - 1)
        if m.w(0xB0) == 0:
            m.sw(0xB0, m.w(0xB2) + (1 if m.w(0x2E14) else 0))
        if di:
            if ia.m16(m.w(0x9E60)) == -1:
                yield from _wait(steps_of(d))
            return


def cinematic_replies(m, c, v):
    """Lines of the cinematic c, variant v (MIDGAME.V0c block 5 + v)."""
    return replies_block(mission.block(mission.fname(m, m.w(CINE_FILES + 2 * c)), 5 + v), 0, 4)


def cinematic_start(m, c, v):
    """0x4847b before the lines (c : 3008, v : 300A) : piece 0x21 + v (0x3f764, 0x7eeb(p, 2, 1)), scene and
    subtitles (0x542b, 0x54aa), the blocks of MIDGAME.V0c (0x47a60 : [9E4C] block 0, [9E58] 1 + v (objects at +2 :
    [9E5C]), [9E50] 3 + v, [9E54] 5 + v (lines at the offset of its word +0 : [9E48], texts +4 : [9E62])), the
    screen cleared ([A82A] filled with 2E16, 0xd820), "Meanwhile..." (TITLE.VGA block 1 at [9D60], 0x3e665 at
    398A + 0xB) faded in (0xf1e8), [9D60] freed, the wait of 100 ticks (0x7adb), A83C filled ; 0x34b2e mode 6.
    Step by step (IMAGE or STEP)."""
    import cockpit
    p = 0x21 + v
    m.display(0x3F764, p)
    m.display(0x7EEB, p, 2, 1)
    m.display(0x542B)
    mission.F_54aa(m)
    f = m.w(CINE_FILES + 2 * c)
    for a, b in ((0x9E4C, 0), (0x9E58, 1 + v), (0x9E50, 3 + v), (0x9E54, 5 + v)):
        m.sl(a, m.display_l(0x72DB, f, b, 0))
    lines = _cine_block(m, 0x9E54)
    for a, k in ((0x9E48, 0), (0x9E62, 4)):
        m.sw(a, m.w(0x9E54) + _cine_rw(m, lines + k, False))
        m.sw(a + 2, m.w(0x9E56))
    m.sw(0x9E5C, m.w(0x9E58) + 2)
    m.sw(0x9E5E, m.w(0x9E5A))
    P.tm_fill(m, m.w(0xA82A), m.b(0x2E16) & 0xFF)
    T.F_d820(m, 0xA82A)
    m.sl(0x9D60, m.display_l(0x72DB, 9, 1, 0))
    cockpit.F_3e665(m, SCENE, 0x40, 0x3995)
    m.display(0xF1E8, 0x9EA2, 0x9ED6)
    m.display(0x70C4, 0x9D60)
    yield IMAGE
    yield from _wait(steps_of(0x64))
    P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.sw(0x9770, 6)


def cinematic_end(m, v):
    """0x4847b after the lines : 0x34b2e's end, the music faded (0xc2ee(0x1e)), the screen faded out (0xee9b) and
    cleared (A83C), 0xcc00, font 0 (0x7550), scene freed (0x5490), the blocks freed (0x47b11), the music stopped
    (0x7f11), the piece released."""
    import funeral
    funeral.eulogy_end(m)
    if m.w(0x165F) == 1:
        mission.F_3ef82(m)
        m.sw(0x165F, 0)
    m.display(0xC2EE, 0x1E)
    m.display(0xEE9B, 1, m.b(0x2E16) & 0xFF, 0xA83C)
    P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.display(0xCC00)
    m.display(0x7550, 0)
    m.display(0x5490)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x21 + v)


def cinematic(m, c, v):
    """0x4847b (the cinematic c of the end of a series, its variant v), step by step (IMAGE or STEP)."""
    yield from cinematic_start(m, c, v)
    reps, prev = cinematic_replies(m, c, v), None
    for j in cont(m, reps):
        yield from play(m, reps[j], prev)
        prev = scene_played(reps[j], prev)
    cinematic_end(m, v)


def _room_frame(m, si):                 # 0x33c57 : frame si (wall screen si, heads of the audience)
    _room(m, SCENE, si, lambda p: m.b((m.w(0x137B + 16 * p) & 0xFFFF) + si))


def play(m, r, prev):
    """Line r played step by step (prev : scene of the previous one, None at the start) : preparation of the
    scene if it changes (first image : shown), subtitle, then the animation of the scene ;
    waits for the duration of the line (0x7adb, timer 0x2d0:0xe)."""
    if r[0] != 0xFF:                         # (accessory : bit 0x40 of the scene)
        m.sw(0x1661, 1 if r[0] & 0x40 else 0)
    if r[2] != 0xFE:
        m.sw(0x1659, r[2] - 256 if r[2] > 127 else r[2])
    s_, d = scene_played(r, prev), r[3]
    if s_ is None:                           # (no scene yet : the original's -2, its tables' default)
        s_ = -1
    if r[1] != 0xFF:                         # colour of the speaker (0xff : that of the previous one)
        m.sw(0x9886, m.w(COLOURS + 2 * r[1]))
    if prev == 4 and s_ != 4:
        end_plan(m)
    if s_ == 4:
        plan(m)
        subtitle(m, r)
        yield IMAGE
        yield from _wait(steps_of(d))
        return
    if s_ == 17:                             # 0x3a314 : ceremony of the funeral (funeral.py)
        yield from _ceremony(m, r, d)
        return
    if 50 <= s_ <= 59:                       # the cinematics (0x4847b) : preparation 0x34c38 (165B = -1)
        m.sw(0x165B, -1)
        if r[4]:
            yield from _cine_scene(m, r, d, s_ - 50)
        return
    if s_ in MEDAL_SCENES:                   # the medal ceremony (0x33511) : preparation 0x34c77 (165B = -1)
        m.sw(0x165B, -1)
        if r[4]:
            yield from _medal_scene(m, r, d, s_)
        return
    if s_ in OFFICE_SCENES:                  # 0x35232 : the colonel's office (0x35e33)
        _office_prep(m, s_, prev)
        if r[4]:                             # (0x34d82 : a line without text : its preparation only)
            yield from _office_scene(m, r, d, s_)
        return
    change = s_ != prev
    if change and s_ in (1, 2) or change and 20 <= s_ <= 30:
        scene(m, SCENE, s_)                  # (0x33da0, 0x35061, 0x357c2 : shown)
        subtitle(m, r)
        yield IMAGE
    else:
        subtitle(m, r)
    if s_ == 0:                              # 0x33c57 : 22 frames
        for si in range(0x16):
            _room_frame(m, si)
            if si == 0x15:                   # (0x33d99, after the 22 frames : the music, after the current piece)
                m.display(0x7EEB, 0x19, 1, -1)
            yield IMAGE
        yield from _wait(steps_of(d))
    elif s_ == 1:                            # 0x36424 (1) : nothing, wait
        yield from _wait(steps_of(d))
    elif s_ == 2:                            # 0x36424 (2) : gestures of the commander (block 3)
        ph = _List(list_phonetic(m, r[5]))
        while not ph.finished():
            if ph.step() == "over":
                close_timer = steps_of(d)
            if ph.v > -1:
                P.tm_image(m, SCENE, 0xE1, 0x22, m.l(0x975E), ph.v)
            yield IMAGE
            if ph.finished():
                if close_timer <= 0:               # (timer expired : exit without waiting)
                    return
                break
        yield from _wait(steps_of(d))
    elif s_ == 3:                            # 0x34037 : tracking shot (32 frames)
        x0, xc, xf, di = -0x60, 0xF0, 0xFC, 0
        v8 = va = vc = 0
        _commander(m, SCENE, m.b(0x15FA))
        for si in range(0x20):
            P.tm_image(m, SCENE, x0, 0, m.l(0x988C), 1)
            P.tm_image(m, SCENE, s16(x0 + 0x140), 0, m.l(0x988C), 2)
            P.tm_image(m, SCENE, xc, 0x7F, m.l(0x9888), m.b(0x15FA + di))
            P.tm_image(m, SCENE, xf, 0x7F, m.l(0x988C), 3)
            yield IMAGE
            if di < 0x22:
                di += 1
            if si < 0xC:
                v8, va, vc = m.w(0x15B2 + 2 * si), m.w(0x15CA + 2 * si), m.w(0x15E2 + 2 * si)
            if si > 0x18:
                v8 = m.w(0x15B2 + 2 * (0x23 - si))
            x0, xc, xf = s16(x0 + v8), s16(xc + va), s16(xf + vc)
        yield from _wait(steps_of(d))
        m.boundary(0x70C4, 0x9888, 0)
        m.sl(0x9888, 0)
    elif s_ == 10:                           # 0x3436e : tracking shot of the debriefing room (48)
        for a, v in ((0x164F, 0), (0x1651, 0x50), (0x1653, 0x116), (0x1655, 0xC8), (0x1657, 0x158)):
            m.sw(a, v)
        for si in range(0x30):
            t = m.b(0x161D + si)
            for a, k in ((0x164F, 0), (0x1651, 1), (0x1657, 2), (0x1655, 3), (0x1653, 3)):
                m.sw(a, m.w(a) - ia.maxi(t + k, 0))
            _room_debrief(m, SCENE)
            yield IMAGE
        yield from _wait(steps_of(d))
    elif s_ == 11:                           # 0x36424 (11) : gestures of the commander in this room
        ph = _List(list_phonetic(m, r[5]))
        while not ph.finished():
            if ph.step() == "over":
                close_timer = steps_of(d)
            _room_debrief(m, SCENE)
            if ph.v > -1:
                P.tm_image(m, SCENE, m.w(0x1657), 0x35, m.l(0x988C), ph.v + 0x11)
            yield IMAGE
            if ph.finished():
                if close_timer <= 0:
                    return
                break
        yield from _wait(steps_of(d))
    elif s_ == 5:                            # 0x33e5e : the audience stands up (40 frames)
        m.display(0x7EEB, 0x1A, 1, -1)       # (0x33e84 : the music of the end of the briefing)
        standing = list(m.d[0x15A8:0x15B2])
        for p in range(8):
            m.sb(0x137D + 16 * p, 0)
        for _ in range(0x28):
            for a, block in AUDIENCE:
                if m.l(a) == 0:
                    m.sl(a, m.boundary(0x72DB, FILE_BRIEFING, block, 0))
            P.tm_image(m, SCENE, 0, 0, m.l(0x988C), 0)
            P.tm_image(m, SCENE, 0xF1, 0x3C, m.l(0x975A), 0)
            P.tm_image(m, SCENE, 0xF1, 0x40, m.l(0x975A), 0x16)
            for p in range(8):
                if standing[p] == 0 and ia.random(m, 5) == 0:
                    standing[p] = 1
                f = m.b(0x137D + 16 * p)
                F_35151(m, SCENE, p, f, 0)
                if standing[p] == 1 and f < 0xB:
                    m.sb(0x137D + 16 * p, f + 1)
            yield IMAGE
        yield from _wait(steps_of(d))
    else:                                    # 0x3595f : close-up, mouth and eyes (20 to 30 ; the default of
                                             #  the original's table : before any scene too)
        ph = _List(list_phonetic(m, r[5]))
        an = _List(list_animation(r[6]) if r[6] else [(-1, 0)])
        close_timer = None
        m.sw(0xB0, 1)
        while not (ph.finished() and an.finished()):
            if ph.step() == "over" and close_timer is None:
                close_timer = steps_of(d)
            an.step()
            if an.v == 0xA:
                an.v = -1
            m.sw(0xB0, m.w(0xB0) - 1)            # (an image every [B2] steps)
            if m.w(0xB0) < 1:
                m.sw(0xB0, m.w(0xB2))
                _face_image(m, SCENE, ph.v, an.v)
                yield IMAGE
            else:
                yield STEP
            if close_timer is not None:            # (0x260:6 : timer expired)
                if close_timer <= 0:
                    return
                close_timer -= 1
        if close_timer is None:
            _face_image(m, SCENE, -1, -1)
            yield IMAGE
            yield from _wait(steps_of(d))


# --- debriefing of the commander (0x35cf8) ------------------------------------------------------------
def debriefing_start(m, series, num):
    """0x35cf8, before the lines : music according to the success (points completed > 70 % or no
    point : 0x21, else 0x22 ; outside the model), data of the mission (0x3601a), scene and context of the
    subtitles (0x542b, 0x54aa ; A98E filled with 2E16), debriefing room (BRIEFING.VGA block 6 at
    [988C])."""
    pts, rem = mission.F_4026e(m), mission.F_402af(m)
    k = 0x21 if pts == 0 or int(rem * 100 / pts) > 0x46 else 0x22
    m.display(0x3F764, k)
    m.display(0x7EEB, k, 2, 1)
    mission.F_3601a(m, series, num)
    m.display(0x542B)
    mission.F_54aa(m)
    if hasattr(m, "ram"):
        P.tm_fill(m, m.w(0xA82A) & 0xFFFF, m.b(0x2E16) & 0xFF)
    T.F_d820(m, 0xA82A)
    m.sl(0x988C, m.display_l(0x72DB, FILE_BRIEFING, 6, 0))


def debriefing_end(m):
    """0x35cf8, after the lines : images freed, font 0, scene freed (0x5490), music."""
    m.display(0x10612, m.l(0x988C))
    m.sl(0x988C, 0)
    m.display(0x10612, m.l(0x989C))
    m.display(0x7550, 0)
    m.display(0x5490)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x21)
    m.display(0x3F7B4, 0x22)


def promotion(m):
    """0x406fa (without ejection) : draw 0 to 5 ; C27C + draw > 7 -> C27C = 0, promotion (2FFC) if the
    rank (+0x1E of record C240) is below 3 (9D90 zero) or below 4 (9D90 positive) ; 2FFA too."""
    r = ia.F_ae23(m, 5, 0)
    if (m.w(0xC27C) + r) & 0xFFFF > 7:
        m.sw(0xC27C, 0)
        g = m.w((m.w(0xC240) & 0xFFFF) + 0x1E)
        p = 1 if (m.w(0x9D90) == 0 and g < 3) or (m.w(0x9D90) > 0 and g < 4) else 0
        m.sw(0x2FFC, p)
        m.sw(0x2FFA, 1 if m.w(0x2FFA) or p else 0)
