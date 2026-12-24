#!/usr/bin/env python3
# The introduction (0x492c0, overlay 1225 : "the conductor") : an orchestra in front of the Earth
# (TITLE.VGA blocks 6 to 17), its musicians animated by tables of the DGROUP, the conductor's
# gestures, the zoom on the stage, the OriginFX logo coming from afar, then the fireworks around it
# (those of the TrainSim's "Victory" : trainsim.F_3ae00). The original follows the music (7730 : its
# position, with a sound card 772C = 1 or 2) ; without a sound card (the Falcon, 772C = 0), counters
# set the durations. Same conventions as funeral.py (Mem : DGROUP little-endian ; boundaries :
# m.display ; an image shown : 0x54f8, then m.image). Esc : the flag of the keyboard interrupt (es:[0x23]),
# here m.esc, set by a key (0x7944) ; checked by the original after each image.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402
import pilots as P  # noqa: E402
import trainsim  # noqa: E402
from ia import m16  # noqa: E402

SCENE = 0x9ED6
BACK = 0x9E66           # far pointers : TITLE.VGA blocks 6 (the stage) to 17 (fireworks : 9E92)
LOGO = 0x9E96           # TITLE.VGA block 3 : the OriginFX logo
MUSIC = 0x9E9A          # MUSIC.MID block 0x13
GESTURES = 0x39B2       # the conductor's gestures : 20 letters ('a' : image 0)
POSES = 0x39C9          # per musician : a pointer to its letters (images ; + 0x1F : the last one)
PLACES = 0x39DD         # per musician : x, y, dx, dy (8 bytes ; 9 : the conductor, 3A25)
CONDUCTOR = 9           # (TITLE.VGA block 0x10, 9E8E)
# The Falcon (until a music player gives 7730) : the music's positions 1 to 5 at these ticks of 60 Hz
# after the start (the bench's AdLib : 0x492c0 called at tick 0) ; one VBL (50 Hz) per image or per turn
# of a wait.
MUSIC_TICKS = (339, 608, 1051, 1277, 1402)
BOX = 0xFC12


def _has_screen(m):
    return hasattr(m, "ram")


def _block(m, k):                        # far pointer of TITLE.VGA block 6 + k
    return m.l(BACK + 4 * k)


def _image(m, x, y, img, i):
    if _has_screen(m):
        P.tm_image(m, SCENE, x, y, img, i)


def _su(m, x, y, img, i, scl):
    if _has_screen(m):
        P.su_draw(m, SCENE, x, y, img, i, 0, scl, 0)


def _letter(m, k, j):                    # image of musician k at position j of its letters
    return m16(m.b((m.w(POSES + 2 * k) + j) & 0xFFFF) - 0x61)


def _place(m, k):
    a = PLACES + 8 * k
    return m.w(a), m.w(a + 2), m.w(a + 4), m.w(a + 6)


def _clock(m):                           # (the Falcon : a VBL more, the music's position)
    m.intro_vbl = getattr(m, "intro_vbl", 0) + 1
    t = m.intro_vbl * 6 // 5
    m.sw(0x7730, sum(1 for x in MUSIC_TICKS if t >= x))


def _show(m):
    m.display(0x54F8)
    m.image()
    if getattr(m, "falcon", False):
        _clock(m)


def _key(m):                             # 0x7944 : a key pressed -> Esc
    if m.display(0x7944):
        m.esc = 1
    return m.esc


def _wait(m, n):                         # with a sound card : the music's position n awaited (m.tick : the
    while not _key(m) and m.w(0x7730) < n:   #  music goes on : the Falcon's clock, or the bench's record)
        if getattr(m, "falcon", False):
            _clock(m)
        else:
            m.tick()


def _due(m):                             # B0 counted down : an image due every [B2] turns
    m.sw(0xB0, m.w(0xB0) - 1)
    if m.w(0xB0) < 1:
        m.sw(0xB0, m.w(0xB2))
        return True
    return False


def _sound_card(m):                      # (the Falcon : the path with the music)
    return getattr(m, "falcon", False) or m.w(0x772C) in (1, 2)


def F_49475(m, y):
    """The stage (image 0 of block 6 at (0, 0)) and the logo's top (block 3, image 0) at (0xA0, y)."""
    _image(m, 0, 0, _block(m, 0), 0)
    _image(m, 0xA0, y, m.l(LOGO), 0)


def _musicians(m, n, j):                 # musicians 0 to n - 1 at position j of their letters
    for k in range(n):
        x, y, _, _ = _place(m, k)
        _image(m, x, y, _block(m, k + 1), _letter(m, k, j))


def F_494af(m):
    """Scene 1 : the stage, the 10 musicians (image 0), faded in (0xf1e8 : from the colour of the screen's
    corner to the scene's palette)."""
    F_49475(m, 0x18)
    for k in range(10):
        x, y, _, _ = _place(m, k)
        _image(m, x, y, _block(m, k + 1), 0)
    m.display(0xF1E8, 0x9EA2, SCENE)


def F_4950a(m):
    """Scene 2 : the musicians play their letters forwards (0 to 31), then backwards down to a random
    start (9 to 22), forwards again... ; with a sound card until the music's position 1, else 31 turns
    at least."""
    di, n = 0, 0
    m.sw(0xB0, 1)
    start = 0
    while True:
        di = start
        while di < 0x20:
            if _due(m):
                F_49475(m, 0x18)
                _musicians(m, 10, di)
                _show(m)
            if _key(m) or m.w(0x7730) >= 1:
                return
            n += 1
            di += 1
        start = ia.F_ae23(m, 0xD, 0) + 9
        di = 0x1F
        while di >= start:
            if _due(m):
                F_49475(m, 0x18)
                _musicians(m, 10, di)
                _show(m)
            if _key(m) or m.w(0x7730) >= 1:
                return
            n += 1
            di -= 1
        if not _sound_card(m) and n > 0x1E:
            return


def F_496a2(m):
    """Scene 3 : the conductor's 20 gestures (letters 39B2 ; 'p' and 'q' : notes played by the sound card,
    [8A88]), the musicians at their last letter ; then all at rest (the conductor : letter 39C6), shown
    with a sound card once the music reaches 2."""
    m.sw(0xB0, 1)
    for si in range(0x14):
        g = m.b(GESTURES + si)
        if g in (0x70, 0x71) and _sound_card(m):
            m.display(0x8A88)
            m.sw(0xB0, 1)
        if _due(m):
            F_49475(m, 0x18)
            _musicians(m, 9, 0x1F)
            x, y, _, _ = _place(m, CONDUCTOR)
            _image(m, x, y, _block(m, CONDUCTOR + 1), m16(g - 0x61))
            _show(m)
        if _key(m):
            return
    F_49475(m, 0x18)
    _musicians(m, 9, 0x1F)
    x, y, _, _ = _place(m, CONDUCTOR)
    _image(m, x, y, _block(m, CONDUCTOR + 1), m16(m.b(0x39C6) - 0x61))
    if _sound_card(m):                   # (without a sound card : drawn, not shown)
        _wait(m, 2)
        _show(m)


def F_49a4d(m):
    """Scene 4 : the zoom : di from 1 (di += di / 4 + 1, below 0x78) : each musician at (x + dx di,
    y + dy di), scale 0x100 + 4 di dy (SUPERTM), at its last letter ; the conductor : letter 39C7."""
    m.sw(0xB0, 1)
    di = 1
    while di < 0x78:
        if _due(m):
            F_49475(m, 0x18)
            for k in range(9):
                x, y, dx, dy = _place(m, k)
                _su(m, m16(x + dx * di), m16(y + dy * di), _block(m, k + 1), _letter(m, k, 0x1F),
                    m16(4 * di * dy + 0x100))
            x, y, dx, dy = _place(m, CONDUCTOR)
            _su(m, m16(x + di * dx), m16(y + di * dy), _block(m, CONDUCTOR + 1),
                m16(m.b(0x39C7) - 0x61), m16(4 * di * dy + 0x100))
            _show(m)
        if _key(m):
            return
        di = m16(di + int(di / 4) + 1)


def F_499b3(m, y, scl):
    """The OriginFX logo at scale scl : its middle (block 6, image 2) at (0xA2, y), the left part
    (image 1) at the left of the middle's box, the right part (image 3) at its right."""
    if _has_screen(m):
        P.su_box(m, SCENE, 0xA2, y, _block(m, 0), 2, 0, scl, 0, BOX)
    x0, x1 = m.w(BOX), m.w(BOX + 4)
    _su(m, x0, y, _block(m, 0), 1, scl)
    _su(m, 0xA2, y, _block(m, 0), 2, scl)
    _su(m, x1, y, _block(m, 0), 3, scl)


def F_49bb0(m):
    """Scene 5 : the logo coming from afar : di from 5000 down to 1000 ; every 200 turns the top of
    the logo at y = 120 000 / di, every 100 turns the scale 256 000 / di, y of the logo
    (si, from 0x3B) - 2 (+ 2 below di 3000) ; image when one of them changes ; the logo's middle passing
    over the top's y : the top drawn first. -> the logo's y."""
    latched, si = 0, 0x3B
    m.sw(0xB0, 1)
    di, c8, c10 = 0x1388, 0, 0
    ytop = scl = 0
    while di >= 0x3E8:
        changed = 0
        if c8 == 0:
            changed = 1
            ytop = m16(ia.ldiv(0x1D4C0, di))
            c8 = 0xC8
        if c10 == 0:
            changed = 1
            scl = m16(ia.ldiv(0x3E800, di))
            si = m16(si - 2 if di > 0xBB8 else si + 2)
            c10 = 0x64
        if changed and _due(m):
            _image(m, 0, 0, _block(m, 0), 0)
            if _has_screen(m):
                P.su_box(m, SCENE, 0xA2, si, _block(m, 0), 2, 0, scl, 0, BOX)
            if m.w(BOX + 6) < ytop:
                latched = 1
            if not latched:
                F_499b3(m, si, scl)
                _image(m, 0xA0, ytop, m.l(LOGO), 0)
            else:
                _image(m, 0xA0, ytop, m.l(LOGO), 0)
                F_499b3(m, si, scl)
            _show(m)
        if _key(m):
            return si
        di -= 1
        c8 -= 1
        c10 -= 1
    _image(m, 0, 0, _block(m, 0), 0)
    F_499b3(m, si, scl)
    _show(m)
    return si


def _spark(m, k):                        # spark k : frame 0, x, y, colour at random
    a = trainsim.SPARKS + 12 * k
    m.sw(a, 0)
    m.sw(a + 2, ia.F_ae23(m, 0x13F, 0))
    m.sw(a + 4, ia.F_ae23(m, 0x7F, 0))
    m.sw(a + 6, ia.F_ae23(m, 2, 0))


def F_49d62(m, y):
    """The fireworks around the logo (at y) : sparks born one at a time (with a sound card : the music
    decides), 5 at most ; after 10 images (or the music's position 5) and the 5 sparks free : 29 sparks at
    once, then one more at the 4th image, until the 30 are free ; the sounds of the sparks released."""
    m.display(0xB76F)
    trainsim.F_3ade0(m)
    di, n = 0, 0
    born = 0
    while True:
        if di == 0:
            if _sound_card(m):
                born = 1 if ia.F_ae23(m, 0 if m.w(0x7730) >= 4 else 5, 0) == 0 else 0
            else:
                born = 1 if ia.F_ae23(m, 0, 0) == 0 else 0
        if born and di == 0:
            for k in range(5):
                if m.w(trainsim.SPARKS + 12 * k) == -1:
                    _spark(m, k)
                    break
        _image(m, 0, 0, _block(m, 0), 0)
        free = trainsim.F_3ae00(m, SCENE, 5)
        F_499b3(m, y, 0x100)
        _show(m)
        n += 1
        if di == 1 and free == 5:
            break
        if _sound_card(m):
            if m.w(0x7730) >= 5:
                di = 1
        elif n > 0xA:
            di = 1
        if _key(m):
            return
    for k in range(0x1D):
        _spark(m, k)
    free, j = 0, 0
    while free != 0x1E:
        j += 1
        if j == 4:
            _spark(m, 0x1D)
        _image(m, 0, 0, _block(m, 0), 0)
        free = trainsim.F_3ae00(m, SCENE, 0x1E)
        F_499b3(m, y, 0x100)
        _show(m)
        if _key(m):
            return
    for si in range(0x1D, -1, -1):
        a = trainsim.SPARKS + 12 * si
        if m.w(a) != -1:
            m.display(0xB724, m.w(a + 8), m.w(a + 0xA), si)


def F_492c0(m):
    """The introduction : its blocks, the scene (0x542b), its music (0xc8aa), the 5 scenes (Esc
    stops), with a sound card the end of the music awaited, the fireworks ; then the music stopped, a fade
    to 2E16, the screen filled, the palette given back, the blocks freed."""
    m.esc = 0
    if getattr(m, "falcon", False):
        m.intro_vbl = 0
        m.sw(0x7730, 0)
    m.sl(MUSIC, m.display_l(0x72DB, 7, 0x13, 0))
    for k in range(0xC):
        if m.w(0x2E14) == 3 and 7 <= k <= 9:
            continue
        m.sl(BACK + 4 * k, m.display_l(0x72DB, 9, k + 6, 0))
    m.sl(0x9B1A, m.l(0x9E92))
    m.sl(LOGO, m.display_l(0x72DB, 9, 3, 0))
    m.display(0x542B)
    m.display(0xC8AA, m.l(MUSIC))
    y = None
    for scene in (F_494af, F_4950a, F_496a2, F_49a4d, F_49bb0):
        y = scene(m)
        if m.esc:
            break
    if not m.esc:
        if _sound_card(m):
            _wait(m, 3)
        if not m.esc:
            F_49d62(m, y)
    m.esc = 0
    m.display(0xC2EE, 0)
    m.display(0xEE9B, 1, m.b(0x2E16) & 0xFF, 0xA83C)
    if _has_screen(m):
        P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.display(0xCC00)
    for k in range(0xD):
        m.display(0x10612, m.l(BACK + 4 * k))
    m.display(0x10612, m.l(MUSIC))
    m.display(0x5490)
