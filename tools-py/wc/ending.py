#!/usr/bin/env python3
# The end of the campaign (0x4077a, the next series -1 : series 12 or 13 finished) : the medal (0x33511, briefing.py),
# then by 3008 : 0x40 the victory (0x3d7fc) and the credits with fireworks (0x3e189(1)), 0x41 the defeat (0x3de42)
# and the credits (0x3e189(0)), else the series' cinematic (0x4847b, briefing.py) and the credits (fireworks if 300A
# = 0) ; 300C = 0, back to the menu (0x40514 returns 0). The victory and the defeat : the flight engine in
# cinematic mode (AC = 2, no frame : 2E06 = 0 ; the waves 0x12 / 0x13, the camera scripted : 6714 / 67D4), like the
# attract demo (attract.py). Same conventions : boundaries by m.display ; an image shown : m.image() ; the
# drawings only with a screen (World : m.ram ; check_ia's memory : the displays replayed).
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402
import mission  # noqa: E402
import pilots as P  # noqa: E402
import trainsim  # noqa: E402
import wctext as T  # noqa: E402
from ia import ldiv, lmul, m16, s32  # noqa: E402

VIEW, SCENE, SCREEN = 0xA812, 0x9ED6, 0x9EA2
SUBTITLE_V = (0x2B42, 0x2B44, 0x2B46)    # the victory's texts (pointers), 0x2b48 to 0x2b4c the defeat's
FIGHTERS = 0x2B4E                        # 3 patterns of a pair of fighters : x, y, flags (random(3) : 0 to 3, the
                                         #  4th : the words after them, 2B60)
OBJ_IMG = 0xC754                         # (object : image pointer, long ; BB02, BEB2 = BFF8 its class, B8F6
                                         #  its scale : 0x3d760)


def _screen(m):
    return hasattr(m, "ram")


def _subtitle(m, fmt, text):
    """A98E filled (2E16), the context of the scenes (0xd820(A82A)), the text at (0, 160) (0x109b2 "%X%Y%s%P")."""
    if _screen(m):
        P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
        T.F_d820(m, 0xA82A)
        T.F_109b2(m, T.string_near(m, fmt), 0, 0xA0, m.w(text))
    else:
        m.display(0xD820, 0xA82A)
        m.display(0x109B2)


def _shown(m):
    m.display(0x53BB)
    m.image()
    m.display(0x5415)


def _before(c, z):                       # C42A (sign-extended) < z (long) : the original's comparison
    return c < z


def F_3d760(m, angle, dist, img, w12, w14, w16):
    """A ship of the ending : the first free object (10 to 60) of type 3, the camera's axes (0x3F) reset and turned
    by angle (yaw), at dist x 256 along its front ; BB02 = w12, BEB2 = class = w14, B8F6 = w16, its image -> it (-1 :
    none)."""
    s = ia.F_286b8(m)
    if s == -1:
        return -1
    m.so(ia.TYPE, s, 3)
    ia.F_27ae2(m, 0x3F)
    import flight
    r, f = flight.rotate(m.t, angle, m.vec(ia.RIGHT + 12 * 0x3F), m.vec(ia.FRONT + 12 * 0x3F), yaw=True)
    m.svec(ia.RIGHT + 12 * 0x3F, r)
    m.svec(ia.FRONT + 12 * 0x3F, f)
    ia.F_27c33(m, 0x3F)
    k = s32(dist << 8)
    m.svec(ia.pv(s), [ia.fmul(c, k) for c in m.vec(ia.FRONT + 12 * 0x3F)])
    m.so(0xBB02, s, w12)
    m.so(0xBEB2, s, w14)
    m.so(ia.CLASS, s, w14)
    m.so(0xB8F6, s, w16)
    m.sl(OBJ_IMG + 4 * s, img)
    return s


def victory(m, wait0=4, zq0=0):
    """0x3d7fc : piece 0x21, the mission's images (0x3f51e(0)), AC = 2, no frame, the wave 0x12 (0x30e9f), TITLE.VGA
    blocks 3 (the planet) and 2 (the Tiger's Claw, the fighters) ; the planet (0x3d760 : angle -4, at 30 000, B8F6 =
    0x50) ; the camera script 6714 ; 250 steps (0x5515 ; an image if 0x6b06) : texts at 0, 100, 180 ; from 90 the
    planet grows ; while C42A < z (z from -1500, + 15 per step) : the 16 pairs of fighters (projected : x / z, y / z,
    scale 65 536 / z, gone below 16 ; then z + 100, y + 4000), before 170 a new pair every 8 images (random pattern
    of 3 : 2B4E), the Tiger's Claw (scale 0x40000 / z, y0 / z ; y0 from -70 000, + 200 per image). Then the end :
    TITLE.VGA block 5 on the screen (images 0, then 1 to 17 and again from 12, 40 times 8 ticks), faded out. wait0 :
    the fighters' first counter (4 on the game's path : check_end.py), zq0 the Tiger's Claw's scale before its
    first image (locals of the original, not set : its stack ; a pair born uses the scale of the previous image)."""
    m.display(0x3F764, 0x21)
    m.display(0x7EEB, 0x21, 2, 1)
    mission.F_54aa(m)
    mission.F_3f51e(m, 0)
    m.sw(0xAC, 2)
    m.sw(0x2E06, 0)
    mission.F_30e9f(m, 0x12)
    planet = m.display_l(0x72DB, 9, 3, 0) & 0xFFFFFFFF
    claw = m.display_l(0x72DB, 9, 2, 0) & 0xFFFFFFFF
    obj = F_3d760(m, -4, 0x7530, planet, 0, 0, 0x50)
    m.sw(0x3BCC, 1)
    ia.F_4a6e5(m, 0x6714)
    pairs = [None] * 16                  # [x, y, z, sx, sy, flags, scale] (longs ; scale None : free)
    m.cine_pairs = pairs
    z, y0, wait, zq = -1500, -70000, wait0, zq0
    m.sw(0xB0, 1)
    for step in range(0xFA):
        sub = {0: 0, 100: 1, 180: 2}.get(step)
        if sub is not None:
            _subtitle(m, 0x2CA3, SUBTITLE_V[sub])
        ia.F_5515(m)
        if ia.F_6b06(m):
            if step > 0x5A:
                m.so(0xB8F6, obj, m.o(0xB8F6, obj) + 1)
            c = m16(m.w(0xC42A))
            if _before(c, z):
                for p in pairs:
                    if p is None or p[6] is None or not p[2] > c:
                        continue
                    p[3] = m16(ldiv(p[0], p[2]))
                    p[4] = m16(ldiv(p[1], p[2]))
                    p[6] = ldiv(0x10000, p[2])
                    if p[6] < 0x10:
                        p[6] = None
                        continue
                    if _screen(m):
                        P.su_draw(m, VIEW, m16(m.w(0x3BE4) + p[3]), m16(m.w(0x3BE6) + p[4]), claw, 1, 0,
                                  p[6] & 0xFFFF, p[5])
                    p[2] = s32(p[2] + 0x64)
                    p[1] = s32(p[1] + 0xFA0)
                if step < 0xAA:
                    wait = m16(wait - 1)
                    if wait < 1:
                        free = [k for k in range(16) if pairs[k] is None or pairs[k][6] is None][:2]
                        if len(free) > 1:
                            d = FIGHTERS + 6 * ia.random(m, 3)
                            for k, dx in zip(free, (m16(m.w(d)), m16(m.w(d) - 4))):
                                x = lmul(z, lmul(zq, dx) >> 8)
                                y = s32(lmul(z, lmul(zq, m16(m.w(d + 2))) >> 8) + y0)
                                pairs[k] = [x, y, s32(z + 0x28), 0, 0, m.w(d + 4), 0x100]
                        wait = 8
                zq = ldiv(0x40000, z)
                yq = m16(ldiv(y0, z))
                if _screen(m):
                    P.su_draw(m, VIEW, m.w(0x3BE4), m16(m.w(0x3BE6) + yq), claw, 0, 0, zq & 0xFFFF, 0)
                y0 = s32(y0 + 0xC8)
            _shown(m)
        z = s32(z + 0xF)
    m.display(0x10612, claw)
    m.display(0x10612, planet)
    mission.F_30cea(m)
    m.display(0x7550, 0)
    mission.F_3f63c(m)
    end = m.display_l(0x72DB, 9, 5, 0) & 0xFFFFFFFF
    if _screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    k = 0
    for f in range(0x29):
        if _screen(m):
            P.tm_image(m, SCREEN, 0, 0, end, k)
        m.image()
        k += 1
        if f and k > 0x11:
            k = 0xC
    m.display(0x10612, end)
    m.display(0xEE9B, 1, m.b(0x2E16) & 0xFF, 0xA83C)
    if _screen(m):
        P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.display(0xCC00)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x21)
    m.sw(0x3BCE, 0)
    m.sw(0xAC, 0)
    m.sw(0x2E06, 1)
    m.display(0xEE9B, 1, m.b(0x2E16) & 0xFF, 0xA83C)
    if _screen(m):
        P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.display(0xCC00)


def defeat(m):
    """0x3de42 : piece 0x22, the series' images (0x3f51e(C256)), AC = 2, no frame, the wave 0x13, TITLE.VGA block 2
    (the Tiger's Claw), [62FA] COCKPIT... file 3 block 14 if absent ; the camera script 67D4 ; the first text ; 260
    steps : while C42A < z (z from -1000) and before 198 : the Tiger's Claw (scale 0x40000 / z, y0 / z), then y0 +
    400 ; z + v (v 15, + 10 per step after 170) ; at 150 the second text, 190 an explosion at the camera's front x
    0x271000 (0x39), 198 the view filled (2E17) and B4 = 1, 210 the third text. Then the end of the mission's
    sequence, A98E filled ; 3BCE = 0, AC = 0, the frame again."""
    v = 0xF
    m.display(0x3F764, 0x22)
    m.display(0x7EEB, 0x22, 2, 1)
    mission.F_3f51e(m, ia._s8(m.b(0xC256)))
    m.sw(0xAC, 2)
    m.sw(0x2E06, 0)
    mission.F_54aa(m)
    mission.F_30e9f(m, 0x13)
    claw = m.display_l(0x72DB, 9, 2, 0) & 0xFFFFFFFF
    if m.l(0x62FA) == 0:
        m.sl(0x62FA, m.display_l(0x72DB, 3, 0xE, 0))
    m.sw(0x3BCC, 1)
    ia.F_4a6e5(m, 0x67D4)
    _subtitle(m, 0x2CAC, 0x2B48)
    z, y0 = -1000, -70000
    m.sw(0xB0, 1)
    for si in range(0x104):
        ia.F_5515(m)
        if ia.F_6b06(m):
            if _before(m16(m.w(0xC42A)), z) and si < 0xC6 and _screen(m):
                P.su_draw(m, VIEW, m.w(0x3BE4), m16(m.w(0x3BE6) + m16(ldiv(y0, z))), claw, 0, 0,
                          ldiv(0x40000, z) & 0xFFFF, 0)
            _shown(m)
        if _before(m16(m.w(0xC42A)), z):
            y0 = s32(y0 + 0x190)
        z = s32(z + v)
        if si > 0xAA:
            v = m16(v + 0xA)
        if si == 0x96:
            _subtitle(m, 0x2CB5, 0x2B4A)
        elif si == 0xBE:
            s = ia.F_286b8(m)
            if s != -1:
                ia.F_2cacc(m, s, 0x39, -1)
                d = [ia.fmul(x, 0x271000) for x in m.vec(ia.FRONT + 12 * ia.CAMERA_OBJECT)]
                m.so(0xC6D2, s, m.o(0xC6D2, s) << 2)
                m.svec(ia.SPEED + 12 * s, [0, 0, 0])
                m.svec(ia.pv(s), [s32(a + b) for a, b in zip(m.vec(ia.pv(ia.CAMERA_OBJECT)), d)])
        elif si == 0xC6:
            if _screen(m):
                P.tm_fill(m, VIEW, m.b(0x2E17) & 0xFF)
            m.sw(0xB4, 1)
        elif si == 0xD2:
            _subtitle(m, 0x2CBE, 0x2B4C)
    m.display(0x10612, m.l(0x62FA))
    m.sl(0x62FA, 0)
    m.display(0x10612, claw)
    mission.F_30cea(m)
    m.display(0x7550, 0)
    mission.F_3f63c(m)
    if _screen(m):
        P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x22)
    m.sw(0x3BCE, 0)
    m.sw(0xAC, 0)
    m.sw(0x2E06, 1)


def uniform(m):
    """0x33479 : the dress uniform with every medal and ribbon (BRIEFING.VGA block 8 at [1422], [988C] = 0 : 0x33af9
    without its background), the scene filled, then the subtitle "$R $N, aka $C. $S system, dateline $D." ([1426] :
    0x355e4 ; A98E filled, 0x109b2 at 16CD, colour 2E17) ; shown, [1422] freed ; a key (0x79fe : outside the
    model)."""
    import briefing
    m.sl(0x1422, m.display_l(0x72DB, 4, 8, 0))
    m.sl(0x988C, 0)
    mission.F_54aa(m)
    if _screen(m):
        P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
        briefing._medal_decorations(m)
    briefing.F_355e4(m, T.string_near(m, m.w(0x1426)))
    m.display(0x54F8)
    m.image()
    if _screen(m):
        import cockpit
        P.tm_fill(m, 0xA98E, m.b(0x2E16) & 0xFF)
        T.F_109b2(m, cockpit.string_ds(m, 0x16CD), 0, 0xA0, m.b(0x2E17) & 0xFF, briefing.DIGITS)
    m.display(0x70C4, 0x1422)


def credits(m, fireworks):
    """0x3e189 : the cursor (0xea79), piece 0x17, scene (0x542b), the uniform (0x33479), font 0, A83C and the scene
    filled ; the sparks free (0x3ade0), TITLE.VGA block 17 (fireworks) at [9B1A], the letters at [9D60] ; "The End"
    (0x3e665 at 0x3A) faded in ; 320 images : the scene filled ; with fireworks, from the second image on, when
    random(100) < 40 or beyond 280, a free spark (of 30) born at random in the view, colour 0-2 ; the fireworks
    (0x3ae00) ; before 160 "The End", beyond 190 the music fading (0xc2ee(320 - i)) and "For Now..." ; shown."""
    m.display(0xEA79, 0x87B, 8)
    m.display(0x3F764, 0x17)
    m.display(0x7EEB, 0x17, 2, 1)
    m.display(0x542B)
    uniform(m)
    m.display(0x7550, 0)
    if _screen(m):
        P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
        P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
    trainsim.F_3ade0(m)
    m.sl(0x9B1A, m.display_l(0x72DB, 9, 0x11, 0))
    m.sl(0x9D60, m.display_l(0x72DB, 9, 1, 0))
    m.display(0x3E665, SCENE, 0x3A, m.w(0x2B66))
    m.display(0xF1E8, SCREEN, SCENE)
    m.image()
    m.sw(0xB0, 1)
    shown = 0
    for di in range(0x140):
        if _screen(m):
            P.tm_fill(m, SCENE, m.b(0x2E16) & 0xFF)
        if fireworks and shown and (ia.random(m, 0x64) < 0x28 or di > 0x118):
            for si in range(0x1E):
                a = trainsim.SPARKS + 12 * si
                if m.w(a) == -1:
                    m.sw(a, 0)
                    m.sw(a + 2, ia.F_ae23(m, m.w(0xA81A), 0))
                    m.sw(a + 4, ia.F_ae23(m, m.w(0xA81C), 0))
                    m.sw(a + 6, ia.F_ae23(m, 2, 0))
                    break
        shown = trainsim.F_3ae00(m, SCENE, 0x1E)
        if di < 0xA0:
            m.display(0x3E665, SCENE, 0x3A, m.w(0x2B66))
        elif di > 0xBE:
            m.display(0xC2EE, 0x140 - di)
            m.display(0x3E665, SCENE, 0x3A, m.w(0x2B68))
        m.display(0x54F8)
        m.image()
    m.display(0x10612, m.l(0x9B1A))
    m.display(0x10612, m.l(0x9D60))
    m.display(0x5490)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x17)
