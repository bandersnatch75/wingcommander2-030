#!/usr/bin/env python3
# Boundaries of the preparation of a mission as the Falcon will do them (docs/decisions.md,
# stage C) : instead of replaying the writes recorded on the original, each function of images,
# of cockpit or of files does what the logic needs. The far pointers of the PC (loaded
# images) become non-zero handles (file, block) : the logic only tests them
# for zero and copies them. The memory budget of the images of 0x3e96f is that of the reference
# machine ([9D7E], DOSBox of GOG : what the original loads there, and thus the neighbouring classes it
# takes, depends on it). The geometry of the view comes from the cockpit's file (block 6). The displays,
# sounds and screens are without effect.
import struct

import ia
import mission


def handle(fname, block):
    """Non-zero value of an image pointer (file, block) : segment 0x100 + file (never
    zero, even for file 0 of the fonts), offset block + 1."""
    return (((fname & 0xFF) | 0x100) << 16) | ((block + 1) & 0xFFFF)


def size_block(m, fname, block):
    """Size of a block for the budget of 0x3e96f (0x113e1) : raw block, its length ; LZW block,
    the decompressed size (first 4 bytes)."""
    import container
    d = (mission.GAMEDAT / mission.fname(m, fname).upper()).read_bytes()
    ent = container.read(d)
    off, ind = ent[block]
    fins = sorted({o for o, _ in ent} | {len(d)})
    over = fins[fins.index(off) + 1]
    return struct.unpack_from("<i", d, off)[0] if ind == 1 else over - off


class Falcon:
    """Mixin of a memory of the model (ia.Mem) : boundaries done the Falcon's way."""
    falcon = True

    def display(self, off, *args):
        f = BOUNDARIES.get(off)
        return f(self, *args) if f else 0

    def display_l(self, off, *args):
        f = BOUNDARIES.get(off)
        return (f(self, *args) or 0) if f else 0

    def sound(self, *args):
        self.nsons_falcon = getattr(self, "nsons_falcon", 0) + 1
        return self.nsons_falcon

    def read_input(self, kind):
        if kind in ("cursor", "d8d"):
            return 0, None
        return super().read_input(kind)


class MemFalcon(Falcon, ia.Mem):
    pass


# --- files and images ---------------------------------------------------------------------------------
def f_72db(m, fname=0, block=0, *_):         # loading of a block : handle
    return handle(fname, block)


def f_3e8f0(m, lst, _, default):
    """List of images (pointer of the field, file (-1 : default), block ; end 0) : loaded."""
    si = lst
    while m.w(si):
        p, f, b = (m.w(si + 2 * k) & 0xFFFF for k in range(3))
        if m.l(p) == 0:
            m.sl(p, handle(default if f == 0xFFFF else f, b))
        si += 6
    return 1


def f_3e96f(m, lst, _, budget):
    """Like 0x3e8f0, within the budget limit (size of the blocks) ; returns what is left of it."""
    si = lst
    while m.w(si):
        p, f, b = (m.w(si + 2 * k) & 0xFFFF for k in range(3))
        if m.l(p) == 0:
            t = size_block(m, f, b)
            if t < budget:
                m.sl(p, handle(f, b))
                budget = ia.s32(budget - t)
        si += 6
    return budget & 0xFFFFFFFF


def f_3ede9(m, e, k):
    """Scenery object k (type 3) of entry e (image of PLANETS.VGA, yaw, pitch, roll) :
    0x753000 ahead, in the direction given by the three angles (axes of object 63)."""
    m.so(ia.TYPE, k, 3)
    ia.F_27ae2(m, 0x3F)
    ia._rotate_object(m, 0x3F, -e[1], "yaw")
    ia._rotate_object(m, 0x3F, -e[2], "pitch")
    ia._rotate_object(m, 0x3F, e[3], "roll")
    m.svec(ia.pv(k), [ia.fmul(c, 0x753000) for c in m.vec(ia.FRONT + 12 * 0x3F)])
    m.so(0xBEB2, k, 0)
    m.so(0xBB02, k, 0)
    m.so(ia.CLASS, k, 0)
    m.so(0xB8F6, k, 0xFF)
    m.sl(0xC754 + 4 * k, handle(0xC, e[0] + 1))


def f_3eeda(m, a):
    """Images of the planets ; campaign (series a > 0) : up to 4 scenery objects of the series (table
    of CAMP.000, block 0, loaded by the original in the near heap : [9A68] ; 4 entries of 8
    bytes per series, -1 : none), objects in 2E08."""
    if m.l(0x9F46) != 0:
        return
    m.sl(0x9F46, handle(0xC, 0))
    if m.w(0x3077) or a - 1 < 0:
        return
    t = mission.block("CAMP.000", 0)
    for si in range(4):
        e = struct.unpack_from("<4h", t, 32 * (a - 1) + 8 * si)
        k = -1
        if e[0] != -1:
            k = ia.F_286b8(m)
            if k != -1:
                f_3ede9(m, e, k)
        m.sw(0x2E08 + 2 * si, k)


def f_3f587(m):
    f_3e8f0(m, 0x2CDA, 0, -1)
    for a in (0x5E35, 0x5DC6, 0x5C79, 0x5C0A):
        m.sl(a, m.l(0x5EA4))
    m.sl(0x55F8, m.l(0x54AB))
    m.sl(0x55A9, m.l(0x545C))
    f_307f9(m, 0x1D, 3)
    for a in (0x5667, 0x57B4, 0x5745):
        m.sl(a, m.l(0x56D6))
    for a in (0x5618, 0x5765, 0x56F6):
        m.sl(a, m.l(0x5687))


def f_307f9(m, c, place):
    """Images of ship_class c in the place (C13A + 0xD place : ship_class, 3 pointers)."""
    if c == -1:
        return
    if c >= 0x3A or c < -1:
        raise ia.NotModelled("ship_class %d outside the table (0x307f9)" % c)
    r = 0xC13A + 0xD * place
    if m.l(r + 1):
        return
    m.sb(r, c)
    m.sb(0x955A, c + 0x16)
    f = (c + 0x16) & 0xFF
    cl = 0x49DC + 0x6F * c
    if c == 0x16:                        # asteroids : file 3 (classes 0x22 to 0x28)
        h = handle(3, 0xD)
        m.sl(0x5B9B, h)
        h = handle(3, 0x10)
        for a in (0x5ABD, 0x59DF, 0x5901, r + 1):
            m.sl(a, h)
        if m.w(0x9D86) == 2:
            h = handle(3, 0x11)
            for a in (0x5B2C, 0x5A4E, 0x5970):
                m.sl(a, h)
        for s in range(10, 0x3D):
            if m.o(ia.TYPE, s) == 9:
                m.sl(0xC754 + 4 * s, m.l(0x49DC + 0x6F * m.o(ia.CLASS, s) + 0x67))
        return
    if c == 0x17:
        return
    t = m.w(cl + 2)
    if t in (0xB, 0xC):
        for k, (off, block) in enumerate(((0x67, 0), (0x18, 2), (0x6B, 1))):
            h = handle(f, block)
            m.sl(r + 1 + 4 * k, h)
            m.sl(cl + off, h)
        for s in range(10):
            if m.o(ia.TYPE, s) >= 0xB and m.o(ia.CLASS, s) == c:
                m.sl(0xC754 + 4 * s, m.l(r + 1))
        return
    # ([7680] : the original's images in EMS pages : not on the Falcon)
    h = handle(f, 0x25)
    m.sl(r + 9, h)
    m.sl(cl + 0x6B, h)
    for s in range(1, 10):
        if m.o(ia.CLASS, s) == c:
            m.sl(0xC754 + 4 * s, 0)
            m.so(0xBFE0, s, -1)


def f_70c4(m, p):                         # memory freed : null pointer (None : pointer of the stack)
    if p is not None:
        m.sl(p, 0)


# --- cockpit and view ---------------------------------------------------------------------------------
def f_22048(m, scrn, mode):             # mode of a cockpit screen (stack reset)
    m.sb(0xD1A0 + scrn, 0)
    m.sw(0xBF32 + 8 * scrn + 2 * m.b(0xD1A0 + scrn), mode)


def f_3f068(m, cls):
    """Cockpit of ship_class cls : file (ship_class + 0x11), table of the views (block 6, stored in the
    DGROUP like the original : E464), modes of the screens (0x3efc2), attachment points (470C, 4734)."""
    if m.w(0x2E10) == 1:
        if m.b(0xBFF4) == cls:
            return
        m.sw(0x2E10, 0)                  # (another cockpit loaded : freed first, 0x3f459 ; here its flag)
    m.sw(0x2E10, 1)
    m.sb(0xBFF4, cls)
    m.sb(0x9D64, mission.cockpit_file(cls))
    mission.F_21aea(m)
    for k in range(7):                   # 0x21ccb
        m.sb(0x8CA8 + k, 0)
        m.sb(0x8D8E + k, 0)
    f_3e8f0(m, 0x2DD0, 4, m.b(0x9D64))
    views = mission.block(mission.fname(m, m.b(0x9D64)), 6)
    m.d[0xE464:0xE464 + len(views)] = views
    m.sw(0x9EB2, 0xE464)
    m.d[0xA854:0xA864] = m.d[0x9EA2:0x9EB2]
    f_22048(m, 0, 1)                     # 0x3efc2
    m.sw(0xCA46, 0)
    f_22048(m, 1, 3 if m.w(0x3077) else 5)
    m.sw(0xCA48, 0)
    m.d[0x9F3A:0x9F42] = m.d[0x470C + 8 * cls:0x470C + 8 * cls + 8]
    m.d[0x9F4E:0x9F56] = m.d[0x4734 + 8 * cls:0x4734 + 8 * cls + 8]
    m.sl(0x769, handle(m.b(0x9D64), 5))


def F_87c1(m, v):
    """Geometry of view v : table of the views of the cockpit ([9EB2] : offset of entry v at
    +2 + 2 v), or 3BEF / 3BFF (views 4, 5) ; 3BE0 width (3BE4 half of it), 3BE2 height (3BE6),
    3BE8, 3BEA ; 3BEC the entry."""
    m.sb(0x3BEE, v)
    if v == 5:
        si = 0x3BFF
    elif v == 4:
        si = 0x3BEF
    else:
        t = m.w(0x9EB2) & 0xFFFF
        si = (t + m.w(t + 2 + 2 * v)) & 0xFFFF
    m.sw(0x3BE0, m.w(si))
    m.sw(0x3BE4, (m.w(si) & 0xFFFF) >> 1)
    m.sw(0x3BE2, m.w(si + 2))
    m.sw(0x3BE6, (m.w(si + 2) & 0xFFFF) >> 1)
    m.sw(0x3BE8, m.w(si + 4))
    m.sw(0x3BEA, m.w(si + 6))
    m.sw(0x3BEC, si)


def f_3ea73(m, v):
    """View v of the cockpit : geometry (0x87c1), rectangle of the view (A816..A81C), view 0 : start of the
    weapons (8DE6 / 8DE8 : 9F3A / 9F3C + table 64CE of the ship_class)."""
    if m.b(0x3BEE) == v:
        return
    m.sb(0x3BEE, v)
    m.sb(0x9D64, m.b(0xBFF4) + 0x11)
    if v == 0:
        c = m.b(0xBFF4)
        m.sw(0x8DE6, m.w(0x9F3A) + m.w(0x64CE + 4 * c))
        m.sw(0x8DE8, m.w(0x9F3C) + m.w(0x64D0 + 4 * c))
    if v > 7:                            # (4 : full screen 320 x 128, frame 2E06 : display only ; 6 : full
        return                           #  screen 320 x 200, geometry 5 ; 7 : the pod, 0 ; 5 : like 4 ;
    F_87c1(m, {5: 4, 6: 5, 7: 0}.get(v, v))   #  beyond : nothing)
    m.sw(0xC2, 1)
    for k, val in enumerate((0, 0, m.w(0x3BE0) - 1, m.w(0x3BE2) - 1)):
        m.sw(0xA816 + 2 * k, val)


def f_30afb(m, place):
    """Images of the ship_class of the place (C13A + 0xD place) freed : ship_class of type 0xD (0x307ab :
    images of the ships of the ship_class, 9 = r + 9) ; then, if loaded (r + 1), the three pointers
    and those of the record of the ship_class (+0x67, +0x18, +0x6B), and those of the ships of type >= 0xB of
    the ship_class ; 0x16 : outside the model, 0x17 : nothing more ; -1 (empty place) : nothing."""
    r = 0xC13A + 0xD * place
    c = m.b(r)
    c = c - 256 if c > 127 else c
    if c >= 0x3A or c < -1:
        raise ia.NotModelled("ship_class %d outside the table (0x30afb)" % c)
    cl = 0x49DC + 0x6F * c
    if c == -1:                          # (an empty place, the landing of McAuliffe : the original reads the
        if m.w(cl + 2) == 0xD or m.l(r + 1) != 0:     #  "record" before the table, [496F] = 0x200, then
            raise ia.NotModelled("ship_class -1 (0x30afb)")   #  finds no pointer : nothing)
        return
    if m.w(cl + 2) == 0xD:
        for s in range(1, 10):           # 0x307ab
            if m.o(ia.CLASS, s) == c:
                m.sl(0xC754 + 4 * s, 0)
                m.so(0xBFE0, s, -1)
        m.sl(r + 9, 0)
        m.sl(cl + 0x6B, 0)
    if m.l(r + 1) == 0:
        return
    m.sl(r + 1, 0)
    if c == 0x16:                        # asteroids : images of the classes 0x22 to 0x28 freed
        for a in (0x5B9B, 0x5970, 0x5B2C, 0x5ABD, 0x5A4E, 0x59DF, 0x5901):
            m.sl(a, 0)
        for s in range(10, 0x3D):
            if m.o(ia.CLASS, s) == 0x28:
                ia.F_286e6(m, s)
            elif m.o(ia.TYPE, s) == 9:
                m.sl(0xC754 + 4 * s, 0)
        return
    if c == 0x17:
        return
    m.sl(cl + 0x67, 0)
    m.sl(r + 5, 0)
    m.sl(cl + 0x18, 0)
    m.sl(r + 9, 0)
    m.sl(cl + 0x6B, 0)
    for s in range(10):
        if m.o(ia.TYPE, s) >= 0xB and m.o(ia.CLASS, s) == c:
            m.sl(0xC754 + 4 * s, 0)


BOUNDARIES = {
    0x72DB: f_72db, 0x3EEDA: f_3eeda, 0x3F587: f_3f587, 0x3E96F: f_3e96f, 0x307F9: f_307f9,
    0x70C4: f_70c4, 0x10612: lambda m, *a: 0, 0x3F068: f_3f068, 0x3EA73: f_3ea73, 0x30AFB: f_30afb,
}
