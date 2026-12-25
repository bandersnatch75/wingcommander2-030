#!/usr/bin/env python3
# Model of the missions of WC2.EXE (docs/analysis.md, "Sectors and waves") : the sectors of a mission (records of 101 bytes
# at 71DC), entering one (0x32021), its next wave when the last enemy fighter is dead (0x2dbb6, 0x32306), the ships of the
# pilots (records of 60 bytes at 75CE ; 0x327fd), the classes they need (0x31da8, 0x312fd, 0x3196e), the AI records read
# from INTEL.nnn, INTELSHP.nnn (0x3298c) and ALTINT.nnn (an event, 0x31ea5). Works on a flight.Mem ; addresses in comments :
# offsets in WC2.EXE. Checked against the original by test_mission.py.
# Memory : a far pointer the original allocates (images, flames, pictures of a class) is FAKE here : only "none" (0) or
# "there" matters (the 68030 finds a fighter's images by its file : loop.fighter_file). Left out : expanded memory (A92A,
# ADAE, 440C), the flight recorder (BDA2), the scripts of the events (0x52fc3 : the end of the flight, comms).
from pathlib import Path
import flight as f
import loop
import weapons as w
import ai
import radio
import fields
from flight import m16, POS, TYPE, SIDE, CLASS, W641E, SETPOINT, HELD
from loop import SCREEN_X, HIDDEN, POINTER
from weapons import rec, WINGMAN, TARGET
from ai import PILOTS, SECTORS, NAVS, NAV_N, ORDER, WHO, LEADER, STYLE, PILOT, MANOEUVRE, DEST

SECTOR, WAVE, SYSTEM = 0x441C, 0x441E, 0xC5F8          # sector we are in ; its next wave (-1 none) ; its group (C5F8)
CLASS_FILE = 0x45BB                                     # 5 classes : file, kind, type, then far pointers : images, flames,
CLASS_SLOT = 22                                         #   target picture, pieces (expanded memory)
FIELDS, NFIELDS = 0x4429, 0x4427                        # areas of asteroids or mines : 7 x 20 bytes, their number
FLAMES = 0x6536                                         # far pointer of each object's flames
EVENT, EVENT_N = 0x7D9A, 0x7D9B                         # pending event (FF none) and its counters 7D9B to 7DA3
EMS = 0xA92A                                            # expanded memory (the Falcon : 1, faces and speech)
INTEL, INTEL_SIZE = 0xC9EE, 81                          # 5 AI records (6E46 : a ship's ; 6E5A : which file it came from)
GAMEDAT = Path(__file__).resolve().parents[2] / "orig/gog/GAMEDAT"


NotModelled = fields.NotModelled


_files = {}


def block(name, k):
    """Block k of the file name of the player's copy."""
    if name not in _files:
        from container import blocks
        if not (GAMEDAT / name.upper()).exists():
            raise NotModelled(f"{name} : no such file (a fatal error of the original)")
        _files[name] = [bytes(x[3]) for x in blocks((GAMEDAT / name.upper()).read_bytes())]
    if k >= len(_files[name]):
        raise NotModelled(f"{name} : no block {k}")
    return _files[name][k]


FILE_TAGS = (("ship.v", 1), ("objects.vga", 2), ("pilotanm.vga", 3), ("pcship.v", 4), ("planets.v", 5), ("cockpit.vga", 6),
             ("missile.v", 7), ("fonts.fnt", 8), ("message.v", 9), ("xship.v", 10), ("alloc", 15))


def fake(name, k):
    """A far pointer to block k of the file name : F0 ; its tag (FILE_TAGS : 01 SHIP.Vnn, 02 OBJECTS.VGA, 03 PILOTANM.VGA, 04
    PCSHIP.Vnn, 05 PLANETS.Vnn, 06 COCKPIT.VGA, 07 MISSILE.Vnn, 08 FONTS.FNT, 09 MESSAGE.Vnn ; 0F : an allocation, k its number) ; nn ;
    k (the 68030 : the same)."""
    name = name.lower()
    tag = next(t for pre, t in FILE_TAGS if name.startswith(pre))
    nn = int(name[len(next(pre for pre, t in FILE_TAGS if t == tag)):]) if name[-1].isdigit() and "." in name else 0
    return 0xF0000000 | tag << 16 | nn << 8 | k


def unfake_name(v):
    """(file name, block) of a fake pointer, or None."""
    if v >> 24 != 0xF0:
        return None
    tag, nn, k = v >> 16 & 0xFF, v >> 8 & 0xFF, v & 0xFF
    pre = next(p for p, t in FILE_TAGS if t == tag)
    return (pre.upper() + (f"{nn:02d}" if pre.endswith(".v") else "")), k


def pointers():
    """Where the original keeps the far pointers it allocates for a mission : the 5 class slots, the classes' images, flames
    and pictures, the objects' images and flames."""
    p = [slot(n) + o for n in range(5) for o in (6, 0xA, 0xE, 0x12)]
    p += [rec(c) + o for c in range(0x40) for o in (0x2E, 0xEB, 0xEF)]
    return p + [POINTER + 4 * i for i in range(70)] + [FLAMES + 4 * i for i in range(10)] + [0x3407]


def unfake(got, mine):
    """The original's state and the model's, with "there" in the place of a pointer where the model has a FAKE one (for
    the tests)."""
    got, mine = bytearray(got), bytearray(mine)
    for a in POINTERS:
        if mine[a + 3] == 0xF0:
            for d in (got, mine):
                d[a:a + 4] = b"\1\0\0\0" if any(d[a:a + 4]) else bytes(4)
    return got, mine


def free(m, a):
    """0x7598(a, 0) : the far pointer at a given back (without expanded memory : always)."""
    m.sl(a, 0)


def number(n, digits):
    """The name of a file : the number on at least digits figures (0x38d5 and the "0"s added)."""
    return str(n).rjust(digits, "0")


def sector(n):
    return (SECTORS + 101 * n) & 0xFFFF


def pilot_rec(p):
    return (PILOTS + 60 * p) & 0xFFFF


def plain(m):
    for a in (0xADAE, 0x440C, 0xBDA2):
        if m.w(a):
            raise NotModelled(f"{a:04x} : expanded memory or the recorder")


# --- the events of a sector ------------------------------------------------------------------------------
def events(m, r):
    """0x31ea5 : the three events of sector r (+37 : kind, a, b) : 0 the AI record of ship a from ALTINT.b ; 1 an event
    pending (7D9A, its counters ; b = 4 : a script at once) ; 2 : 7DA5, 7DA6."""
    for e in range(r + 0x37, r + 0x40, 3):
        kind, a, b = m.b(e) & 0xFF, m.b(e + 1) & 0xFF, m.b(e + 2) & 0xFF
        if kind == 0:
            data = block("altint." + number(b, 3), 0)
            at = (INTEL + INTEL_SIZE * m.w(STYLE + 2 * a)) & 0xFFFF
            m.d[at:at + len(data)] = data
        elif kind == 1:
            for x in (0x7D9B, 0x7D9F, 0x7D9D, 0x7DA1):
                m.sw(x, 0)
            if b == 0:
                m.sw(0x7DA3, 0)
                m.sb(EVENT, a)
                m.sw(0x7D9F, 1)
            elif b in (1, 2, 3, 5):
                m.sb(EVENT, a)
                if b in (2, 5):
                    m.sw(0x7D9B, m.w(0x7D9B) + 1)
                if b == 3:
                    m.sw(0x7D9D, m.w(0x7D9D) + 1)
                if b == 5:
                    m.sw(0x7DA1, m.w(0x7DA1) + 1)
            elif b == 4:
                script(m, a)
                if m.w(w.END):
                    return
            m.sb(e, -1)
        elif kind == 2:
            m.sb(0x7DA5, a)
            m.sb(0x7DA6, b)


# --- classes ---------------------------------------------------------------------------------------------
def slot(n):
    return CLASS_FILE + CLASS_SLOT * n


def free_class_slot(m):
    """0x31d26."""
    return next((n for n in range(5) if m.w(slot(n)) == -1), -1)


def loaded(m, nn):
    """0x31d4e."""
    return any(m.w(slot(n)) == nn for n in range(5))


def wanted(m, r, nn):
    """0x31d78 : is file nn one of the classes of sector r ?"""
    return nn != -1 and any(m.w(r + 0x3F + 2 * k) == nn for k in range(3))


def big(m, t):
    return t >= 13 or (m.w(0x440C) and t == 12)


def classes(m, r):
    """0x31da8 : the classes of sector r loaded ; those of the slots 1-3 that it no longer needs given back."""
    if radio.talking(m):                                # (0x5a47 : the talk stopped, its sound given back)
        radio.talk_end(m)
    free_big_images(m)
    for n in range(1, 4):
        if m.w(slot(n)) != -1 and not wanted(m, r, m.w(slot(n))):
            free_class(m, n)
            m.sw(slot(n), -1)
    v2 = None
    for k in range(3):
        nn = m.w(r + 0x3F + 2 * k)
        if nn == -1:
            continue
        kind = m.w(r + 0x4B + 2 * k)
        if kind in (0x3D, 0x2C):
            n = free_class_slot(m)
            if v2 is None:
                raise NotModelled("0x31da8 : a register never written")
        else:
            if loaded(m, nn):
                continue
            n = free_class_slot(m)
            if n == -1:
                continue
            v2 = m.w(r + 0x45 + 2 * k)
        load_class(m, nn, kind, v2, n)


def free_big_images(m):
    """0x31201 : the images of the big ships (one per object) given back."""
    for i in range(10):
        if big(m, m.w(TYPE + 2 * i)):
            free(m, POINTER + 4 * i)
            m.sw(0x6E32 + 2 * i, -1)


def load_class(m, nn, kind, t, n):
    """0x312fd : class slot n becomes file nn (SHIP.Vnn) of this kind (641E) and type (14h of its record)."""
    plain(m)
    if nn == -1 or m.l(slot(n) + 6):
        return
    s, r = slot(n), rec(n)
    m.sw(s, nn)
    name = ("missile.v" if t == 0xB else "ship.v") + number(nn, 2)
    if m.w(0x440C) and t == 12:                         # (440C : the big ships' files, XSHIP.Vnn, type 13)
        name, t = "xship.v" + number(nn, 2), 13
    m.sw(s + 2, kind)
    m.sw(s + 4, t)
    objects = lambda lo, hi, ok: [i for i in range(lo, hi) if ok(i)]
    image = lambda i: m.l(rec(m.b(CLASS + i) & 0xFF) + 0xEB)
    if kind == 0x3D:                                    # (a class of its own : objects.vga 13h)
        m.sl(rec(0x2E) + 0xEB, fake("objects.vga", 0x13))
        m.sl(s + 6, m.l(rec(0x2E) + 0xEB))
        for i in objects(1, 10, lambda i: m.w(W641E + 2 * i) == 0x3D):
            m.sl(POINTER + 4 * i, image(i))
        return
    if kind == 0x2C:                                    # (pilotanm.vga 2)
        if m.l(rec(0x2C) + 0xEB) == 0:
            m.sl(rec(0x2C) + 0xEB, fake("pilotanm.vga", 2))
            m.sl(s + 6, m.l(rec(0x2C) + 0xEB))
        for i in objects(1, 70, lambda i: m.w(W641E + 2 * i) == 0x2C):
            m.sl(POINTER + 4 * i, image(i))
        return
    if kind == 5:                                       # (asteroids : classes 16h, 18h, 1Ah ; 17h, 19h, 1Bh)
        for c in (0x1A, 0x18, 0x16):
            m.sl(rec(c) + 0xEB, fake("objects.vga", 0x10))
        m.sl(s + 6, fake("objects.vga", 0x10))
        if m.w(0xC99C) == 2:
            for c in (0x1B, 0x19, 0x17):
                m.sl(rec(c) + 0xEB, fake("objects.vga", 0x11))
        for i in objects(10, 0x43, lambda i: m.w(TYPE + 2 * i) == 9):
            m.sl(POINTER + 4 * i, image(i))
        return
    if kind == 6:                                       # (mines : class 15h)
        if m.l(rec(0x15) + 0xEB) == 0:
            m.sl(rec(0x15) + 0xEB, fake("objects.vga", 0xF))
            m.sl(s + 6, m.l(rec(0x15) + 0xEB))
        for i in objects(10, 0x43, lambda i: m.w(W641E + 2 * i) == 0x15):
            m.sl(POINTER + 4 * i, m.l(rec(0x15) + 0xEB))
        return
    if (t == 12 and kind != 0x33) or t == 11:
        if t != 11 and m.w(0x7D8E) == 0:
            data = block(name, 3)
            m.d[r:r + len(data)] = data
        for at, k in ((0xEB, 0), (0x2E, 2), (0xEF, 1)):
            m.sl(r + at, fake(name, k))
        m.sl(s + 6, m.l(r + 0xEB))
        m.sl(s + 0xA, m.l(r + 0x2E))
        m.sl(s + 0xE, m.l(r + 0xEF))
        if t == 12 and m.w(EMS):                        # (the pieces of its wreck : with expanded memory)
            m.sl(s + 0x12, fake(name, 4))
            m.sl(0x3407, m.l(s + 0x12))
        for i in range(10):
            if m.w(TYPE + 2 * i) >= 11 and m.w(rec(m.b(CLASS + i) & 0xFF) + 0x16) == nn:
                m.sl(FLAMES + 4 * i, m.l(s + 0xA))
                m.sl(POINTER + 4 * i, m.l(s + 6))
        if t == 11:
            for at in (0xEB, 0x2E, 0xEF):
                m.sl(rec(kind) + at, m.l(r + at))
        return
    if m.w(EMS):                                        # (a big ship : with expanded memory, its views (blocks 0 to 24h) in
        m.sl(s + 0x12, fake(name, 0x27))                #  a table of the near heap, 7D90 : left out ; its pieces)
    data = block(name, 0x26)
    m.d[r:r + len(data)] = data
    m.sl(r + 0xEF, fake(name, 0x25))
    m.sl(s + 0xE, m.l(r + 0xEF))
    m.sl(r + 0x2E, fake(name, 0x28))
    m.sl(s + 0xA, m.l(r + 0x2E))
    for i in range(10):
        if m.w(rec(m.b(CLASS + i) & 0xFF) + 0x16) == nn:
            m.sl(FLAMES + 4 * i, m.l(s + 0xA))
            free(m, POINTER + 4 * i)
            m.sw(0x6E32 + 2 * i, -1)


def free_class(m, n):
    """0x3196e : class slot n given back."""
    s, r = slot(n), rec(n)
    nn, kind, t = m.w(s), m.w(s + 2), m.w(s + 4)
    if big(m, t) or kind == 0x33:
        n2 = next((k for k in range(5) if m.w(rec(k) + 0x16) == nn), 5)     # (0x3124b)
        if big(m, m.w(rec(n2) + 0x14)):
            for i in range(1, 10):
                if m.w(rec(m.b(CLASS + i) & 0xFF) + 0x16) == nn:
                    free(m, POINTER + 4 * i)
                    m.sw(0x6E32 + 2 * i, -1)
        free(m, s + 0xE)
        m.sl(r + 0xEF, 0)
        free(m, s + 0xA)
    if m.l(s + 6) == 0:
        return
    free(m, s + 6)
    if kind in (0x3D, 0x2C):
        for i in range(1, 10 if kind == 0x3D else 70):
            if m.w(W641E + 2 * i) == kind:
                m.sl(POINTER + 4 * i, 0)
        return
    if kind == 5:
        free(m, rec(0x1C) + 0xEB)
        free(m, rec(0x17) + 0xEB)
        for c in (0x1B, 0x1A, 0x19, 0x18):
            m.sl(rec(c) + 0xEB, 0)
        for i in range(10, 0x43):
            if m.w(W641E + 2 * i) == 0x1C:
                w.remove(m, i)
            elif m.w(TYPE + 2 * i) == 9:
                m.sl(POINTER + 4 * i, 0)
        return
    if kind == 6:
        free(m, rec(0x15) + 0xEB)
        return
    m.sl(r + 0xEB, 0)
    free(m, s + 0xA)
    m.sl(r + 0x2E, 0)
    free(m, s + 0xE)
    m.sl(r + 0xEF, 0)
    free(m, s + 0x12)
    for i in range(10):
        if m.w(TYPE + 2 * i) >= 11 and m.b(CLASS + i) == n:
            m.sl(POINTER + 4 * i, 0)


# --- the ship of a pilot ---------------------------------------------------------------------------------
def leads(m, p):
    """0x3276c : the player or one of his wingmen (C1B4, C1B6) ?"""
    return p == m.w(0xC1B4) or any(m.w(0xC1B6 + 2 * k) == p for k in range(8))


def where(m, p):
    """0x30b10 : the place of pilot p in its sector (+1D)."""
    q = pilot_rec(p)
    return loop.add(m.vec(sector(m.b(q + 0x1D)) + 0x1F), m.vec(q + 0x1E))


def ship(m, p, n):
    """0x327fd : the ship of pilot p in sector n ; its object, or -1. Areas of asteroids (5) or mines (6) : an area
    (0x43a43), None (the original returns a register of its caller)."""
    if p == -1:
        return -1
    q = pilot_rec(p)
    c, kind = m.b(q + 0x14) & 0xFF, m.w(q + 0x15)
    if kind in (0x3D, 0x2C):
        i = w.ship_slot(m)                              # (0x2bd2e)
        if i == -1:
            raise NotModelled("0x327fd : no place for a kind 3D, 2C")
        w.appear(m, i, -1, kind)
        m.sw(SIDE + 2 * i, 2)
        m.sw(PILOT + 2 * i, p)
        m.svec(POS + 12 * i, loop.add(m.vec(sector(n) + 0x1F), m.vec(q + 0x1E)))
        m.sw(SIDE + 2 * i, 0)
        return i
    if kind in (5, 6):
        if m.w(NFIELDS) < 7:                            # (0x43a43)
            a = FIELDS + 20 * m.w(NFIELDS)
            m.sw(a, kind)
            m.svec(a + 2, loop.add(m.vec(sector(n) + 0x1F), m.vec(q + 0x1E)))
            m.sw(a + 0x10, m16(m.w(q + 0x31) + 3000))
            m.sw(a + 0xE, m16(m.w(q + 0x31) + 3000))
            m.sw(a + 0x12, m.w(q + 0x35))
            m.sw(NFIELDS, m.w(NFIELDS) + 1)
        return None
    if ai.ship_of(m, p) != -1 or m.b(q + 0x37):
        return -1
    if m.w((m.w(0xCF98) + 2 * (m.b(q + 0x35) & 0xFF)) & 0xFFFF) == 0:     # (0x30b38 : that order cannot be)
        if m.w(q + 0x35) == 5 and m.w(q + 0x17) == 0:
            return -1
        m.sw(q + 0x35, 3)
    m.sb(q + 0x1D, n)
    if leads(m, p):
        n = -1
    if m.b(q + 0x13):
        own_file(m, c, m.b(q + 0x13))
    i = w.ship_slot(m)                                  # (0x2bd2e(1, -1, class))
    if i == -1:
        return -1
    w.create(m, i, c, -1, mission=True)
    m.svec(POS + 12 * i, [0, 0, 0])
    m.svec(f.SPEED + 12 * i, [0, 0, 0])
    m.sw(SIDE + 2 * i, 2)
    if m.w(WINGMAN) == -1 and m.w(q + 0x35) > 4 and m.w(q + 0x17) == 0:
        m.sw(WINGMAN, i)
    pilot_ship(m, i, p, n)
    if m.b(q + 0x13):
        own_ship(m, i)
    clocks(m, i)
    if m.w(ORDER + 2 * i) == 7:                         # (0x30b4b : waits)
        m.sw(f.SPIN + 2 * i, m.w(TYPE + 2 * i))
        m.sw(TYPE + 2 * i, 1)
    return i


def own_file(m, c, k):
    """0x30ef8(c, k) : class record 4 becomes block k of ALTSHIPS.nnn (nnn : C9AE), with the name, file (c) and far pointers
    (images, flames, target picture) of the slot loaded with file c."""
    j = next((j for j in range(6) if m.w(CLASS_FILE + CLASS_SLOT * j) == c), -1)
    r, to = w.rec(j), w.rec(4)
    name = bytes(m.d[r:m.d.index(0, r)])
    keep = [m.l(r + a) for a in (0x2E, 0xEB, 0xEF)]
    b = block("altships." + number(m.w(0xC9AE), 3), k)
    m.d[to:to + len(b)] = b
    m.d[to:to + len(name) + 1] = name + b"\0"
    m.sw(to + 0x16, c)
    for a, v in zip((0x2E, 0xEB, 0xEF), keep):
        m.sl(to + a, v)


def own_ship(m, i):
    """0x30cb8(i) : ship i made again from class record 4 (its own file)."""
    r = w.rec(4)
    m.sb(w.CLASS + i, 4)
    m.sl(w.POINTER + 4 * i, m.l(r + 0xEB))
    m.sl(0x6536 + 4 * i, m.l(r + 0x2E))
    w.made(m, i, r, -1, None)


def pilot_ship(m, i, p, n):
    """0x324d3 : ship i becomes pilot p's, from sector n (-1 : the player's group)."""
    k = 2 * i
    m.sw(0x8E7E, 0)
    m.sb(0x6E96 + i, -1)
    m.sb(0x6720 + i, -1)
    m.sw(0x6E32 + k, -1)
    m.sb(0x67A2 + i, 0)
    m.sw(0x673E + k, 0)
    m.sb(0x67C0 + i, 0)
    m.sb(0x67CA + i, 0)
    m.sw(loop.HULL + k, 0)
    m.sw(0x70F8 + k, 0)
    m.sb(0x67AC + i, 0)
    m.sb(0x67B6 + i, 0)
    m.sw(PILOT + k, p)
    m.sb(0x655E + i, n)
    q = pilot_rec(p)
    m.sb(0x6E8C + i, m.b(q + 0x3B))
    m.svec(POS + 12 * i, where(m, p))
    f.turn(m, i, m16(-m.w(q + 0x2A)), f.RIGHT, f.FRONT, True)      # (0xe950, 0xe91f, 0xe981)
    f.turn(m, i, m16(-m.w(q + 0x2C)), f.TOP, f.FRONT, False)
    f.turn(m, i, m.w(q + 0x2E), f.RIGHT, f.TOP, False)
    m.sw(SIDE + k, m.w(q + 0x17))
    m.sl(SETPOINT + 4 * i, f.s32(m.w(q + 0x31) << 8))
    m.sw(0x6E6E + k, m.w(q + 0x35))
    for j in range(3):
        m.sw(0xCD6C + 6 * i + 2 * j, 0)
    m.sb(0x709E + i, 0)
    m.sw(0x7152 + k, 0)
    m.sw(0xC41E + k, 0)
    m.sw(0xC4BE + k, 0)
    m.sw(0xC9DA + k, f.random3(m, 0, 200) + 600)
    if m.w(SIDE + k) == 1:
        m.sw(0xC9DA + k, m.w(0xC9DA + k) >> 1)
    m.sw(0xC9B2 + k, f.random3(m, 0, 400) + 600)
    m.sw(0xC9C6 + k, 0)
    w.speed_limit(m, i)
    m.sw(0xC53E + k, 0)
    c = m.w(f.record(m, i) + 0x26)
    m.sw(0xC53E + k, c if m16(m.w(w.ARMOUR + 8 * i) + c) < 400 else m16(int(c / 2) + 1))
    if ai.has(m, i, 0x3C) != -1:                        # (0x2ba4f : a cloak)
        m.sw(0x70A8 + k, 0)
        m.sb(w.SLOTS + w.SLOT * i, m.b(w.SLOTS + w.SLOT * i) - 1)
    else:
        m.sw(0x70A8 + k, 2)
    m.sw(0x70BC + k, 0)
    ai.order(m, i, m.w(q + 0x1B))
    m.sw(WHO + k, m.b(q + 0x3A))
    m.sw(LEADER + k, ai.ship_of(m, m.b(q + 0x38)))
    formation(m, i, q)
    m.svec(f.SPEED + 12 * i, [0, 0, 0])
    intel(m, i)
    m.sw(0x70E4 + k, 0 if m.b(q) == 0x3F else 1)
    m.sw(0x6EA0 + k, q)
    m.sb(0x7166 + i, 0)
    m.sb(0x7170 + i, m.b(q + 0x19))
    m.sb(0xB378 + i, 0)
    if m.w(W641E + k) >= 0x39:
        m.sw(0xCFAA + k, 0)


def formation(m, i, q):
    """0x323e3 : its place in the formation of its leader (pilot +38 ; tables 7DA7 : 8 formations of 8 places)."""
    if m.b(q + 0x39) == -1:
        return
    top, j = q, i
    while m.b(top + 0x38) != -1:
        j = ai.ship_of(m, m.b(top + 0x38) & 0xFF)
        top = pilot_rec(m.b(top + 0x38) & 0xFF)
    t = 0x7DA7 + 48 * (m.b(top + 0x39) & 0xFF)
    a, b = t + 6 * (m.b(q + 0x30) & 0xFF), t + 6 * (m.b(top + 0x30) & 0xFF)
    for o in (0, 2, 4):
        m.sw(0x65E0 + 6 * i + o, m16(m.w(a + o) - m.w(b + o)))
    if j == 0 and m.w(0x7D8C) == 0:
        return
    loop.copy_frame(m, j, i)                            # (j = -1, a leader with no ship : the axes of "object -1",
                                                        #  the words in front of the arrays, as the original)
    p = loop.add(m.vec(sector(m.b(top + 0x1D)) + 0x1F), m.vec(top + 0x1E))
    for o, axis in ((4, f.FRONT), (2, f.TOP), (0, f.RIGHT)):          # (0x3f1e4)
        p = ai.shift(m, p, m.vec(axis + 12 * i), m.w(0x65E0 + 6 * i + o))
    m.svec(POS + 12 * i, p)
    m.sl(SETPOINT + 4 * i, f.s32(m.w(top + 0x31) << 8))


def clocks(m, i):
    """0x3279b : its period of decision and its turn in it (several fighters of the same period take turns)."""
    m.sb(0x6770 + i, m.b(0x7E97 + 2 * m.w(0x6E6E + 2 * i)))
    m.sb(0x6766 + i, 1)
    j = 1
    while j <= 9:
        if (m.w(TYPE + 2 * j) == 12 and j != i and m.b(0x6766 + j) == m.b(0x6766 + i)
                and m.b(0x6770 + j) == m.b(0x6770 + i)):
            m.sb(0x6766 + i, m.b(0x6766 + i) + 1)
            j = 1                                       # (then its own j += 1 : again from ship 2, ship 1 never seen again)
            if m.b(0x6766 + i) > m.b(0x6770 + i):
                break
        j += 1


def intel(m, i):
    """0x3298c : orders, goal ; an enemy fighter (or the wingman) gets its AI record : INTEL.nnn of its pilot (+3B) or
    INTELSHP.nnn of its ship's file, shared by the ships that have the same."""
    k = 2 * i
    m.sb(0x7076 + i, 0)
    ai.calm(m, i)
    m.sw(f.STATE + k, -1)
    m.sw(0x8E16 + k, 0)
    di = m.w(WHO + k)
    m.svec(DEST + 12 * i, m.vec(sector(m.w(SECTOR)) + 0x1F))
    o = m.w(ORDER + k)
    if o in (1, 2, 3, 4):
        m.sw(WHO + k, di)
    if o == 2:
        for n in range(10):
            for s in range(10):
                if m.w(sector(n) + 0x51 + 2 * s) == m.w(WHO + k):
                    di = n
    if o in (2, 6):
        m.svec(DEST + 12 * i, m.vec(sector(di) + 0x1F))
    if o == 7:
        m.sw(HELD + k, 7)
        m.sw(MANOEUVRE + k, 0)
    if o == 9 or (o == 7 and m.w(SIDE + k) != 1):
        ai.where_is(m, m.w(0xC1B2), (DEST + 12 * i) & 0xFFFF)
    m.sb(0x715C + i, 0)
    m.sw(STYLE + k, -1)
    if i == 0 or m.w(TYPE + k) != 12 or (i != m.w(WINGMAN) and m.w(SIDE + k) == 0):
        return
    o = m.w(0x6E6E + k)
    if o == 5:
        nn, shp = m.b(0x6E8C + i) & 0xFF, 0
    elif o < 5:
        nn, shp = m.w(f.record(m, i) + 0x16), 1
    else:
        raise NotModelled("0x3298c : an order of the pilot above 5 (a fatal error)")
    used = [0] * 5
    for d in range(10):
        if m.w(STYLE + 2 * d) != -1:
            used[m.w(STYLE + 2 * d)] = 1
        if m.w(0x6E5A + 2 * d) == m16(nn + 100 * shp):
            m.sw(STYLE + k, m.w(STYLE + 2 * d))
            m.sw(0x6E5A + k, m16(nn + 100 * shp))
            return
    n = next((d for d in range(5) if not used[d]), 5)
    m.sw(STYLE + k, n)
    m.sw(0x6E5A + k, m16(nn + 100 * shp))
    name = ("intelshp." if shp else "intel.") + number(nn, 3)
    data = block(name, 0)
    at = (INTEL + INTEL_SIZE * n) & 0xFFFF
    m.d[at:at + len(data)] = data
    if i == m.w(WINGMAN):
        data = block(name, 1)
        m.d[0x717E:0x717E + len(data)] = data
        radio.load_face(m, m.b(0x6E8C + i) & 0xFF)
        m.sw(0x4420, -1)
        if m.l(0x7B78):
            m.sw(0x4420, m.b(0x6E8C + i) & 0xFF)
    elif not shp:
        data = block(name, 1)
        if int.from_bytes(data[8:10], "little"):
            m.sw(0x718A, int.from_bytes(data[8:10], "little"))
        if int.from_bytes(data[10:12], "little"):
            m.sw(0xC53C, int.from_bytes(data[10:12], "little"))
            m.sw(0xC552, m.b(0x6E8C + i) & 0xFF)


# --- sectors and waves -----------------------------------------------------------------------------------
def place(m, i, near, d, di=None):
    """0x322ca : ship i moved at random around the player (up to d) until it is near away from him and away from the
    others (0x32244, 0xdefe)."""
    if i is None:                                       # (an area : the original passes on its register di, its caller's)
        i = di
    if i in (-1, 0):
        return
    while not free_place(m, i, near):
        m.svec(POS + 12 * i, loop.add(m.vec(POS), loop.random_vector(m, m.random(d))))


def free_place(m, i, d):
    """0x32244."""
    if w.distance(m, i, 0) < d:
        return False
    for j in range(70):
        if j == i or m.w(TYPE + 2 * j) < 8:
            continue
        v = loop.sub(m.vec(POS + 12 * j), m.vec(POS + 12 * i))
        m.svec(w.GAP, v)
        if w.near(m, v, m16(m16(m.w(loop.RADIUS + 2 * j) + m.w(loop.RADIUS + 2 * i)) * 2)):
            return False
    return True


def next_wave(m, di=-1):
    """0x32306 : the next wave of the sector, if there is one ; 1 : it came. di : the caller's register (an area of the wave
    places that object !)."""
    if m.w(WAVE) == -1 or m.w(0xAE):
        return 0
    v = m.w(WAVE)
    r = sector(m.w(SECTOR) + v - 1)
    m.sw(WAVE, v + 1)
    if m.b(r + 0x1E) != v:
        m.sw(WAVE, -1)
        return 0
    plain(m)
    if m.w(EMS):
        for i in range(10, 70):
            if m.w(W641E + 2 * i) == 0x20:
                w.remove(m, i)
    events(m, r)
    classes(m, r)
    m.sb(r + 0x1E, -1)
    for k in range(10):
        place(m, ship(m, m.w(r + 0x51 + 2 * k), m.w(SECTOR)), 5000, 10000, di)
    return 1


def wave_over(m, di=-1):
    """0x2dbb6 (after a ship's death, 0x2dc86 ; 0x407f4) : no enemy fighter left -> the navigation point done (0x2db50), the
    pending event, the next wave. di : the caller's register (0x2dc86 : its sparks ; 0x407f4 : 1)."""
    if any(m.w(TYPE + 2 * i) == 12 and m.w(SIDE + 2 * i) == 1 for i in range(10)):
        return
    point_done(m)
    if m.b(EVENT) != -1 and m.w(0x7D9B):
        if m.w(0x7DA1):
            script(m, m.b(EVENT) & 0xFF)
            m.sb(EVENT, -1)
            m.sw(0x7DA1, 0)
        else:
            m.sw(0x7DA3, 0)
            m.sw(0x7D9F, m.w(0x7D9F) + 1)
    if next_wave(m, di):
        return
    if any(m.w(SIDE + 2 * i) == 1 and m.w(TYPE + 2 * i) for i in range(1, 10)):
        return
    if m.b(EVENT) != -1:
        m.sw(0x7DA3, 0)
        m.sw(0x7D9F, m.w(0x7D9F) + 1)
    if m.w(0x9180) and m.w(0x9182):
        script(m, m16(m.w(0x4685) + 0x12C))
        m.sw(0x9180, 0)
        m.sw(0x9182, 0)


def script(m, n):
    """0x52fc3(n, 1) : a script of the mission (a talk, the flight's end : 75h) ; left out (asked)."""
    if n == 0x75 and m.w(0x86E4):
        m.sw(w.END, 1)
    loop.asked.append(("script", n))


def pending(m):
    """The start of 0x5c1d (each step) : the pending event's script 40 steps later ; every 32 steps the sector checked ; every
    16 the areas of asteroids or mines (0x43a8b)."""
    if m.w(0xAE) or m.w(0x8FCB):
        return
    if m.b(EVENT) != -1 and m.w(0x7D9F):
        m.sw(0x7DA3, m.w(0x7DA3) + 1)
        if m.w(0x7DA3) == 40:
            m.sw(0x7DA3, 0)
            m.sw(0x7D9F, 0)
            script(m, m.b(EVENT) & 0xFF)
            m.sb(EVENT, -1)
    if m.w(loop.STEPS) & 31 == 0:
        check_sector(m)
    if m.w(NFIELDS) and m.w(loop.STEPS) & 15 == 0:
        fields.areas(m)


def point_done(m):
    """0x2db50 : no enemy ship left (types 12 to 14) : the navigation point of kind 5 of this sector done (0xa253(n, 2))."""
    if any(m.w(TYPE + 2 * i) >= 12 and m.w(SIDE + 2 * i) == 1 for i in range(10)) or m.w(0x7D4E):
        return
    for n in range(m.b(NAV_N)):
        d = NAVS - 5 + 26 * n
        if m.w(d + 5) == 5 and m.b(d + 7) == m.w(SECTOR):
            m.sb(NAVS + 4 + 26 * n, m.b(NAVS + 4 + 26 * n) | 2)
            return


def enter(m, n):
    """0x32021 : the player enters sector n : the ships of the last one taken out, its own created, its classes loaded."""
    plain(m)
    m.sw(SECTOR, n)
    r = sector(n)
    m.sw(SYSTEM, m.b(r + 0x2D))
    events(m, r)
    m.sw(WAVE, 2 if m.b(sector(n + 1) + 0x1E) == 2 else -1)
    m.sw(0x8E12, 0x7FFF)
    for i in range(10):
        if m.w(W641E + 2 * i) == 0x20:
            w.remove(m, i)
        elif m.w(W641E + 2 * i) == 0x2C:
            w.remove(m, i)
            free(m, 0x3F6B)
    for i in range(1, 10):
        k = 2 * i
        if m.w(TYPE + k) == 0 or m.b(0x655E + i) == -1:
            continue
        if m.w(TYPE + k) >= 12 and m.w(ORDER + k) == 5:
            m.sb(pilot_rec(m.w(PILOT + k)) + 0x37, 3)
        if big(m, m.w(TYPE + k)):
            free(m, POINTER + 4 * i)
        if m.w(SCREEN_X + k) != m16(HIDDEN) and m.w(0x7D52) == 0:
            w.destroy(m, i, -1)
        else:
            w.remove(m, i)
    fields.leave(m)                                     # (0x43118 : the objects of the areas)
    m.sw(NFIELDS, 0)
    classes(m, r)
    for k in range(10):
        if m.w(r + 0x51 + 2 * k) != -1:
            ship(m, m.w(r + 0x51 + 2 * k), n)
    for k in range(0, 8, 2):
        if m.b(r + 0x2F + k) != -1:
            m.sb(sector(m.b(r + 0x30 + k) & 0xFF) + 0x1E, m.b(r + 0x2F + k))
    now = m.b(ai.NAV_NOW) & 0xFF
    if m.w(NAVS + 26 * now) == 0 and m.b(sector(m.b(NAVS + 2 + 26 * now) & 0xFF) + 0x1E) == 0:
        m.sb(NAVS + 4 + 26 * now, m.b(NAVS + 4 + 26 * now) | 1)
    for k in range(m.b(NAV_N)):                         # (0xa683 : the navigation points that follow a pilot)
        if m.w(NAVS + 26 * k) in (1, 2, 3, 4):
            ai.where_is(m, m.b(NAVS + 2 + 26 * k), NAVS + 9 + 26 * k)
    m.sw(0x46D8, 0)                                     # (0x306e7 : no target)
    m.sb(TARGET, -1)
    if m.w(WINGMAN) != -1:
        m.sb(TARGET + m.w(WINGMAN), -1)
        m.sw(0x717C, -1)
        ai.mode(m, m.w(WINGMAN), 10)
    for a in (0xB20B, 0xB20D, 0xB21A, 0xB21C):          # (0x9241 : the messages of the screens)
        m.sw(a, 0)
    m.sb(0xB20A, 0)
    m.sb(0xB219, 0)
    m.sb(0x9384, 0)
    m.sw(0x7D4E, 0)


def check_sector(m):
    """0x726b (every 32 steps) : the sector the player is in (0x722b) ; another -> entered."""
    n = m.w(SECTOR)
    for k in range(10):
        r = sector(k)
        if m.b(r + 0x1E) == 1 and m.b(r + 0x2D) == m.w(SYSTEM) and \
                w.whole(w.length(m, loop.sub(m.vec(POS), m.vec(r + 0x1F)))) < m.w(r + 0x2B):
            n = k
            break
    if n != m.w(SECTOR):
        enter(m, n)


POINTERS = pointers()
# what the original's file reads leave (the last read, the far heap, DOS's errno : test_radio.FILES) : ignored by the tests
FILES = [(0xA913, 0xA923), (0xA520, 0xA524), (0xDD34, 0xDD38), (0xA4F0, 0xA50E), (0xF14E, 0xF152), (0x94, 0x96)]
