#!/usr/bin/env python3
# The attract demo before the title menu (0x3cb5a, first part ; overlay 11a5) : the flight engine in
# cinematic mode (AC = 2 : the ships of waves 0x10 and 0x11 follow scripts, 0x3e81e ; the camera
# scripted, 664C : view 15, full screen without the frame), "In the distant future..." over the
# fight (25 steps), the fight (110 steps), the WING COMMANDER logo zoomed (100 steps), then the
# credits in an asteroid field that follows the camera (wave 0x11, 660E = 1 : 12 texts, 70 steps
# each, then 40 steps without) ; again until a key. Data : waves 0x10, 0x11 (687C + 0x4D n) and pilots
# 0x20 to 0x2D of the initial DGROUP of WC.EXE (a mission's data do not reach them). Same conventions
# as mission.py (Mem : DGROUP little-endian ; boundaries : m.display ; an image shown : 0x53bb, then
# m.image) ; a key (0x7944) : m.display(0x7944) <> 0, the original checks after each step.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import asteroids  # noqa: E402
import cockpit  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import pilots as P  # noqa: E402
from ia import m16, s32  # noqa: E402

VIEW = 0xA812
LOGO = 0x9D5C           # TITLE.VGA block 0 : WING COMMANDER (images 0 to 2)
LETTERS = 0x9D60        # TITLE.VGA block 1 : the letters of the texts (0x3e665)
IMAGES = 0x27BF         # the list of the demo's images (0x3e96f)
TEXT_START = 0x2666     # the opening text ("In the distant future...")
CREDITS = 0x277F        # 12 texts (pointers)
BOX = 0xFC12            # SUPERTM's box (the original : its stack)


def _key(m):
    return 1 if m.display(0x7944) else 0


def _shown(m):
    m.display(0x53BB)
    m.image()


def F_3ca60(m, n, y):
    """The logo at scale 0x1000 / n (n > 10) : its middle (image 1) at the view's centre (x = 3BE0 / 2,
    y), image 0 left of the middle's box (x0 - 1), image 2 at its right (x1)."""
    if n <= 0xA:
        return
    scl = m16(int(0x1000 / n))
    x = m.w(0x3BE0) >> 1
    if hasattr(m, "ram"):
        P.su_box(m, VIEW, x, y, m.l(LOGO), 1, 0, scl, 0, BOX)
        P.su_draw(m, VIEW, m16(m.w(BOX) - 1), y, m.l(LOGO), 0, 0, scl, 0)
        P.su_draw(m, VIEW, x, y, m.l(LOGO), 1, 0, scl, 0)
        P.su_draw(m, VIEW, m.w(BOX + 4), y, m.l(LOGO), 2, 0, scl, 0)


def start(m):
    """Before the loop : music 0x17, the cursor, no frame (2E06), the mission's images (0x3f51e(0)), AC =
    2, the letters ; the demo's images within the memory budget ; the inputs reset."""
    m.display(0x3F764, 0x17)
    m.display(0xEA79, 0x184, 0x168)
    m.sw(0x2E06, 0)
    mission.F_3f51e(m, 0)
    m.sw(0xAC, 2)
    m.sl(LETTERS, m.display_l(0x72DB, 9, 1, 0))
    if m.w(0x9D86) != 2:
        b = m.l(0x9D7E)
        if m.w(0x772C) in (0, 3):
            b = s32(b + 0x55F0)
        m.sl(0x9D88, b)
        m.sl(0x9D88, m.display_l(0x3E96F, IMAGES, 0, m.l(0x9D88)))
        m.sl(0x5D57, m.l(0x5CE8))
    m.display(0xA318)
    m.display(0xE86E)


def _steps(m, n, draw=None):
    """n steps (0x5515, then 0x6b06 and draw / 0x53bb, or 0x6ca0) -> 1 at a key."""
    for _ in range(n):
        ia.F_5515(m)
        if draw is None:
            if ia.F_6ca0(m):
                m.image()
        elif ia.F_6b06(m):
            draw()
        if _key(m):
            return 1
    return 0


def cycle(m):
    """One cycle of the demo -> 1 at a key."""
    for p in range(0x20, 0x2E):
        m.sb(0x6EA6 + 0x2A * p, 0)
    asteroids.F_487be(m)
    scale = [0xC8]
    m.sw(0x660E, 0)
    mission.F_30e9f(m, 0x10)
    m.sl(LOGO, m.display_l(0x72DB, 9, 0, 0))
    m.display(0x7EEB, 0x17, 2, 1)
    ia.F_4a6e5(m, 0x664C)
    m.sw(0xB0, 1)

    def text():
        cockpit.F_3e665(m, VIEW, 0x32, m.w(TEXT_START)) if hasattr(m, "ram") else None
        _shown(m)
        m.display(0x8897)

    key = _steps(m, 0x19, text)
    m.display(0x5415)
    if key or _steps(m, 0x6E):
        return 1

    def logo():
        F_3ca60(m, scale[0], m16(m.w(0x3BE6) - 6))
        _shown(m)
        m.display(0x5415)
    for _ in range(0x64):
        ia.F_5515(m)
        if ia.F_6b06(m):
            logo()
        if scale[0] > 0x10:
            scale[0] -= 4
        if _key(m):
            m.display(0x70C4, LOGO)
            return 1
    m.display(0x70C4, LOGO)
    k = ia.CAMERA_OBJECT
    m.svec(ia.SPEED + 12 * k, [ia.fmul(c, 0x9600) for c in m.vec(ia.FRONT + 12 * k)])
    mission.F_30e9f(m, 0x11)
    for a in (0xBF42, 0xBD9A, 0xD1AC):
        m.sw(a, 0)
    m.sw(0x660E, 1)
    asteroids.F_49123(m, 0)
    pending = 0                          # (a key during the 40 steps : the next text still played)
    for c in range(0xC):
        def credit(c=c):
            cockpit.F_3e665(m, VIEW, 0x32, m.w(CREDITS + 2 * c)) if hasattr(m, "ram") else None
            _shown(m)
            m.display(0x5415)
        if _steps(m, 0x46, credit) or pending:
            return 1
        pending = _steps(m, 0x28)
    if pending:
        return 1
    if m.w(0x652) and m.w(0x772C) not in (0, 3):
        m.display(0xC942, 0, 0, 0)
        while not m.display(0x7F2E):
            ia.F_5515(m)
            if ia.F_6ca0(m):
                m.image()
            if _key(m):
                return 1
    return 0


def finish(m):
    """After a key : music and sounds stopped, the images freed, the mission's end (0x3f63c), AC = 0,
    3BCE = 0, the frame (2E06 = 1)."""
    m.display(0x7F11)
    m.display(0x83F6)
    m.display(0x10612, m.l(LETTERS))
    m.display(0x10612, m.l(LOGO))
    mission.F_3e946(m, IMAGES, 0)
    m.sl(0x5D57, m.l(0x5CE8))
    mission.F_30cea(m)
    mission.F_3f63c(m)
    m.sw(0x660E, 0)
    m.sw(0xAC, 0)
    m.sw(0x3BCE, 0)
    m.sw(0x2E06, 1)
    m.display(0x3F7B4, 0x17)


def demo(m):
    """The attract demo : again until a key."""
    start(m)
    while not cycle(m):
        pass
    finish(m)
