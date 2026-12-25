#!/usr/bin/env python3
# The start of a mission of the campaign (0x3c0de's flight : 0x3b6d1, 0x352f4, 0x30ba5, 0x4bd9a, then 0x728d's head up to its
# first step), to be made without the bench (the installer). capture SSM... : the original in the bench ("Origin s m", as
# start_state.py), the whole memory at the entry of 0x30ba5 and at the first step's -> build/campaign/data/SSM/start.npz (data of
# the player's copy : never distributed) ; 6 at a time.
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).resolve().parents[2]
NAME = os.environ.get("BENCH_EXE", "WC2.EXE").upper()   # (SO1.EXE, SO2.EXE : Special Operations' missions, their states apart)
SO = {"SO1.EXE": 1, "SO2.EXE": 2}.get(NAME, 0)
SO1 = SO > 0
DATA = ROOT / (f"build/campaign/data/so{SO}" if SO1 else "build/campaign/data")
ALL = [f"{s:02d}{m}" for s in range(1, 6 if SO1 else 13) for m in range(4)]     # (SO1, SO2 : 5 series)
END = 0xA0000
REGS = ['ax', 'bx', 'cx', 'dx', 'si', 'di', 'bp', 'sp', 'cs', 'ds', 'es', 'ss', 'ip']
import overlays as _ov
OVS = _ov.overlays((ROOT / "orig/gog" / NAME).read_bytes())
SETUP = 0x30BA5                                         # (in an overlay : hooked at its stub, setup_at)
LOOP = 0x7343                                           # (0x728d's loop : its first round)


def capture(name):
    import bench
    import start_state
    from test_flight import Original
    from unicorn import UC_HOOK_CODE
    start_state.use(f"m{name}")
    s, m = start_state.mission()
    os.environ["WC_ARGS"] = f"Origin s{s} m{m}"
    b = bench.Bench()
    o = Original(b)
    got = {}

    def snap(key):
        if key not in got:
            got[key] = (np.frombuffer(bytes(b.mu.mem_read(0, END)), np.uint8).copy(),
                        np.array([b.r(r) for r in REGS], np.uint16))
    a = setup_at(b, o)
    b.mu.hook_add(UC_HOOK_CODE, lambda *_: snap("pre"), None, a, a)
    a = o.lin(LOOP)
    b.mu.hook_add(UC_HOOK_CODE, lambda *_: snap("loop"), None, a, a)
    b.at_step.append(lambda b: snap("step"))
    script = f"350 click {'40 100' if (s, m) in start_state.LEFT else '158 100'}\n+150 until flight esc 100\n"
    b.play(script)
    out = DATA / name / "start.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, pre=got["pre"][0], pre_regs=got["pre"][1], step=got["step"][0], step_regs=got["step"][1],
                        loop=got["loop"][0], loop_regs=got["loop"][1],
                        base=b.base)
    return name


def setup_at(b, o):
    """The linear address of 0x30ba5's stub (the overlay's entry : the call's arguments pushed, its return address)."""
    seg, off = o.stub(SETUP)
    return seg * 16 + off


def load(name):
    z = np.load(DATA / name / "start.npz")
    return {k: z[k] for k in z.files}


def dgroup(mem, base):
    import bench
    a = (int(base) + bench.DGROUP) * 16
    return mem[a:a + 0x10000]


# --- the model -----------------------------------------------------------------------------------------------
# On a flight.Mem (the data segment) ; the far pointers the original allocates : fakes (ptr), compared as "zero or not" (test_mstart.py).
import flight as f
import loop
import weapons as w
import ai
import mission as ms
from mission import NotModelled

FAKED = set()                                           # addresses of the far pointers made by the model


class Mem(f.Mem):
    def uw(self, a):
        return self.w(a) & 0xFFFF

    def ub(self, a):
        return self.b(a) & 0xFF


def ptr(m, a, name, k):
    """A far pointer to block k of the file name (a fake : mission.fake ; an empty block : 0)."""
    if name != "alloc" and not ms.block(name, k):
        m.sl(a, 0)
        FAKED.discard(a)
        return
    m.sl(a, ms.fake(name, k))
    FAKED.add(a)


# --- the game's state before a mission, from WC2.EXE ----------------------------------------------------------
EXE_DGROUP = 0x1B160                                    # (file offset of the data segment)
EXE_DGROUPS = {"WC2.EXE": 0x1B160, "SO1.EXE": 0x1B290, "SO2.EXE": 0x1AC40}
MACHINE = ((0xC994, 0x0000AA53, 4), (0xC998, 0x0004D0D3, 4))     # far memory left (0x3b14e, farcoreleft) : GOG's DOSBox, the bench


def exe_dgroup(exe, segment=0):
    """WC2.EXE's data segment as loaded at this segment (its far pointers into the program relocated) ; SO1.EXE's : then in WC2's
    layout (somap.to_wc2)."""
    so1 = campaign_of(exe)
    name = ("WC2.EXE", "SO1.EXE", "SO2.EXE")[so1]
    at = EXE_DGROUPS[name]
    sig, last, pages, nrel, hdr = struct.unpack_from("<5H", exe)
    relo = struct.unpack_from("<H", exe, 0x18)[0]
    d = bytearray(exe[at:at + 0x10000])
    image = at - hdr * 16
    for k in range(nrel):
        o, sg = struct.unpack_from("<HH", exe, relo + 4 * k)
        a = sg * 16 + o - image
        if 0 <= a < 0xFFFF:
            struct.pack_into("<H", d, a, (struct.unpack_from("<H", d, a)[0] + segment) & 0xFFFF)
    if so1:
        import somap
        d = bytearray(somap.to_wc2(bytes(d), ROOT / "orig/gog" / name, segment + somap.DGROUPS[name] // 16))   # (its far pointers)
    return d


WC2_EXE = (ROOT / "orig/gog/WC2.EXE").read_bytes()
_EXES = {n: (ROOT / "orig/gog" / n).read_bytes()[:0x1A00 + 0x20000] for n in ("SO1.EXE", "SO2.EXE")}


def campaign_of(exe):
    """0 WC2.EXE, 1 SO1.EXE, 2 SO2.EXE (by its first bytes)"""
    for k, n in ((1, "SO1.EXE"), (2, "SO2.EXE")):
        if exe[:0x1A00 + 0x20000] == _EXES[n]:
            return k
    return 0


def view_vectors(m):
    """0x3b7d5 (the game's start) : the 62 views' axes (right B47C, top B764, front BA4C) : 0 the top, 5 bands of pitch 60 to -60 x 12
    yaws of 30 degrees, 61 the bottom (0x3b723 : 0xe3c9 then 0xe240 from the identity)."""
    def one(k, yaw, pitch):
        r, t, fr = [256, 0, 0], [0, 256, 0], [0, 0, 256]
        r, fr = f.rotate(m.t, yaw, r, fr, yaw=True)
        t, fr = f.rotate(m.t, pitch, t, fr)
        for base, v in ((0xB47C, r), (0xB764, t), (0xBA4C, fr)):
            m.svec(base + 12 * k, v)
    one(0, 0, 90)
    for band in range(5):
        for d in range(12):
            one(1 + 12 * band + d, 30 * d, 60 - 30 * band)
    one(61, 0, -90)


GAMEFLOW = 0xE56A                                       # (CF98 : the gameflow's variables from 50h on, in the near heap)


def gameflow_of(d):
    """The gameflow's 64 bytes of a data segment, where its CF98 points (SO2's near heap lies 8 bytes lower than its stack's shift
    puts it in WC2's layout : E562)."""
    at = int.from_bytes(d[0xCF98:0xCF9A], "little")
    return bytes(d[at:at + 64])


def gameflow_moved(d, mine):
    """d (a bytearray) with its gameflow's table at GAMEFLOW as the model's : CF98 = GAMEFLOW ; where it was, mine's bytes."""
    at = int.from_bytes(d[0xCF98:0xCF9A], "little")
    if at != GAMEFLOW:
        t = bytes(d[at:at + 64])
        d[at:at + 64] = mine[at:at + 64]
        d[GAMEFLOW:GAMEFLOW + 64] = t
        d[0xCF98:0xCF9A] = GAMEFLOW.to_bytes(2, "little")
    return d
STARS = 0xE366                                          # (C6E2 : STARS.0nn block 0, the series' planets, in the near heap)


def base(exe, segment=0, origin=False):
    """What game_state makes that is the same for every mission (make_flight.py : FLIGHT.DAT's BASE, in the 68000's order)."""
    m = Mem(bytes(exe_dgroup(exe, segment)))
    m.sw(0x00BC, 1 if origin else 0)
    if campaign_of(exe):                                # (SO1, SO2 : the campaign C9AE ; a new pilot a colonel : 4687, 0x36f58 ; CAMP's
        m.sw(0xC9AE, campaign_of(exe))                  #  pilot's own in the campaign's flights : flycamp.i camp_start)
        m.sw(0x4687, 5)
    view_vectors(m)
    for a, v, n in MACHINE:
        m.d[a:a + n] = v.to_bytes(n, "little")
    m.sl(0x7B81, -1)                                    # (0x2ac16 : no ship talks)
    m.sw(0xD0FF, 1)                                     # (0x1295c : the mouse's cursor, the menus' arrow ; 2 once the flight uses it)
    m.sw(0xB3CE, 0x13F)                                 # (0x57b30 : the whole screen, 320 x 200)
    m.sw(0xB3D0, 0xC7)
    b = ms.block("stars.000", 0)                        # (SO1 too : it has no STARS.001)
    m.d[STARS:STARS + len(b)] = b
    m.sw(0xC6E2, STARS)
    m.sw(0xCF98, GAMEFLOW)
    return m


def game_state(exe, series, mission, gameflow, seed=0x87654321, segment=0, origin=False):
    """The data segment as the campaign leaves it before 0x30ba5 : WC2.EXE's, what the game's start makes (0x3b14e : the views'
    axes, the stars' file, the screen's window, the far memory left ; the radio silent : base), the gameflow's table (bytes from var 50h
    on) and the mission. origin : the "Origin" argument (00BC, the bench's : its debug keys and logs ; never for the player)."""
    m = base(exe, segment, origin)
    f.CAMPAIGN = campaign_of(exe)                       # (the executable's rules for what follows : SO2's weapons' classes)
    m.d[GAMEFLOW:GAMEFLOW + len(gameflow)] = gameflow
    m.sw(0x467F, series)
    m.sw(0x4681, mission)
    m.sw(0xAE00, series)
    m.sw(0xADA0, mission)
    m.sl(f.RANDOM3, seed)
    return m


class Stop(Exception):
    pass


STAGE = None                                            # (mstart68.py : the model stopped where the 68030 is, stage n)


def stage(n):
    if STAGE == n:
        raise Stop


def setup(m):
    """The campaign's way to a flight (0x3c0de, after 0x3b6d1 and 0x352f4) : 0x30ba5(467F, 4681), 0x4bd9a, then 0x728d(-1) up to
    its loop. With STAGE n : stopped there (Stop)."""
    try:
        stage(0)
        mission_start(m, m.w(0x467F), m.w(0x4681))
    except Stop:
        return
    try:
        free_recorder(m)
        flight_start(m, -1)
    except Stop:
        pass


def flight_start(m, n):
    """0x728d's head : sound and clock, the player's sector n (-1 : his pilot's) entered, the cockpit drawn, the mouse."""
    m.d[0xCC89:0xCC90] = bytes(7)
    for a in (0x9180, 0xCD5A):
        m.sw(a, 0)
    m.sw(0x00B2, 1)
    m.sw(0xD138, 0)                                     # (0x51f80 : 0x57734, 0x575e0)
    m.sw(0xD148, m.w(0xD148) & 0xFFE0)
    m.sw(0x939D, 0)
    free_recorder(m)
    m.sw(0x0714, 1)                                     # (0x3ad52)
    m.sw(0x0710, 1)
    m.sw(0x0712, 0)
    if n == -1:
        n = m.b(ms.pilot_rec(m.w(0xC1B4)) + 0x1D)
    ms.enter(m, n)
    stage(9)
    if m.w(0x08F1) >= 8:                                # (0x483ce(0, 0))
        m.sw(loop.VIEW, -1)
        loop.change_view(m, 0)
        view_window(m)
        if m.w(0x46A6 + 2 * (m.b(0x46BE) & 0xFF)) == 1:                 # (0x9e5f : the weapons screen drawn)
            m.sw(0xC234, m.w(0xB45C) + m.w(0x750))
            m.sw(0xC236, m.w(0xB45E) + m.w(0x752))
        for n in (0, 1):                                                 # (0x99a0)
            m.sw(0x46C1 + 2 * n, m.w(0x46A6 + 8 * n + 2 * (m.b(0x46BE + n) & 0xFF)))
        if m.w(0x46A6 + 8 + 2 * (m.b(0x46BF) & 0xFF)) == 5:
            navigation_drawn(m)
    loop.copy_frame(m, 0, 0x44)
    x, y = (m.w(0xBD3E) + m.w(0xBD3A)) // 2, (m.w(0xBD38) + m.w(0xBD3C)) // 2     # (0x12e0b : the mouse in the view's centre)
    m.sw(0xCFDE, y)
    m.sw(0xCFE0, x)
    m.sw(0xD0F0, y)
    m.sw(0xD0F2, x)
    m.sw(0x00DC, 0)
    m.sw(0x00B0, 0)


def view_window(m):
    """0x1018e(B24) (the cockpit's picture shown) : the view's window B16 (width, height, half of each, left, top : the cockpit's
    block 4 + view, at its word 1 ; B22 its near address) ; 0x5a69 : the window BD34 of the view (00D8), its rectangle."""
    v = m.b(0xB24)
    if v in (4, 5):
        raise NotModelled("0x1018e : the views from outside")
    b = ms.block(string(m, 0xC944), 4 + v)
    at = int.from_bytes(b[2:4], "little")
    wd, ht, left, top = (int.from_bytes(b[at + 2 * k:at + 2 * k + 2], "little") for k in range(4))
    for a, x in ((0xB16, wd), (0xB1A, wd >> 1), (0xB18, ht), (0xB1C, ht >> 1), (0xB1E, left), (0xB20, top)):
        m.sw(a, x)
    near(m, 0xB22)
    for a, x in ((0xBD38, 0), (0xBD3A, 0), (0xBD3C, wd - 1), (0xBD3E, ht - 1)):
        m.sw(a, x)
    m.sw(0xD8, 1)                                       # (0x39b67 : the cockpit's picture shown)
    if m.w(0xBD34) == 0:
        near(m, 0xBD34)
        near(m, 0xBD36)


def out_of_system(m, p):
    """0x93a1 : is navigation point p in another group of sectors than C5F8's ?"""
    r = 0x44EB + 26 * p
    t = m.w(r + 5) & 0xFFFF
    if t > 6:                                           # (no point, 7 : the original reads a register its caller left ;
        return 0                                        #  mission 073 : in the system)
    if t in (0, 5):
        n = m.b(r + 7) & 0xFF
    else:
        n = in_sector(m, m.b(r + 7) & 0xFF)
        if n == -1:
            return 0
    return int(m.b(ms.sector(n) + 0x2D) != m.w(0xC5F8))


def navigation_drawn(m):
    """0xa326 : the navigation screen's texts (only where they end matters : the place of the distance, B346 + 0 : its window B446
    ; 0xa269 : the distance (B238) written there, B34C where it ends, 0905 the distance shown)."""
    import instruments as ins
    font = ms.block(string(m, 0x53E), 2)
    scr = ins.Screen(np.zeros((200, 320), np.int32))
    area = [m.w(0xB470 + 2 * j) for j in range(4)]
    st = lambda a: bytes(m.d[a:m.d.index(0, a)])
    title = st(0xA04)
    n = sum(font[4 + ch] for ch in title)
    wide = area[2] - area[0] + 1
    x, y = scr.text(font, area[0] + ((wide - n + 1) >> 1 if n <= wide else 0), area[1], title, 0, area)
    p = m.b(0x4426) & 0xFF
    r = 0x44EB + 26 * p
    if p >= m.b(0x44E1):                                # (0xa2e1 : no point offered, "NONE")
        name = st(0x9F7)
    elif m.d[m.w(r + 0xC) & 0xFFFF] == 0x3F:
        raise NotModelled("0xa2e1 : a point named by 0xa1d6")
    else:
        name = st(m.w(r + 0xA) & 0xFFFF)
    x, y = scr.text(font, x, y, st(0xA14).replace(b"%s", name) + st(0xA26), 0, area)
    rec = 0xB446
    m.sw(rec + 2, x)
    m.sw(rec + 4, y)
    frame(m, 0, rec)
    out = out_of_system(m, p)
    if out:
        text = 0x9DC                                    # ("Out-system")
    elif m.l(0x4422) <= 0:
        text = 0x9E7                                    # ("CALCULATING")
    else:
        put_string(m, 0xB238, "%d" % m.l(0x4422) + string(m, 0x9F3))
        text = 0xB238
    if m.w(0xB348) != -0x63:                            # (0x9026)
        x, y = scr.text(font, m.w(0xB348), m.w(0xB34A), st(text), 0, area)
        m.sw(rec + 2, x)
        m.sw(rec + 4, y)
        m.sw(0xB34C, x)
    if not out:
        m.sl(0x0905, m.l(0x4422))


def free_recorder(m):
    """0x4bd9a."""
    if m.l(0x93A9):
        raise NotModelled("0x4bd9a : 93A9")


def mission_start(m, series, n):
    """0x30ba5 : the series' and mission's data read, the objects and the cockpit made."""
    for a in (0x074A, 0x092C, 0x7C6C, 0x074C, 0x4696):
        m.sw(a, 0)
    m.sb(0x7D9A, -1)
    m.sw(0xC53C, 0x14)
    m.sw(0xC552, -1)
    module(m, series, n)
    stage(1)
    objects_start(m, series)
    stage(4)
    m.sl(0xC9A2, load_while(m, 0x88AC, m.l(0xC994), "objects.vga"))
    m.d[0x4340:0x4340 + 0x67] = near_block(m, "difflevl.000", 0, 0x4340, 0x67)
    m.sw(0x7B6E, 0x14)
    m.sw(0x7C6A, 0)
    m.sw(0xC52C, 5)
    for i in range(10):
        m.sw(0x6E46 + 2 * i, -1)
        m.sw(0x6E5A + 2 * i, -1)
    m.d[0x717E:0x7186] = bytes(8)
    stage(5)
    player(m)
    stage(6)
    for a in (0x092E, 0x0930, 0x08F5):
        m.sw(a, 0)
    cockpit(m, m.w(0x4685))
    stage(7)
    m.sw(0x9180, 0)
    m.d[0xC532:0xC537] = bytes(5)
    m.d[0xB132:0xB172] = m.d[0x084D:0x088D]             # (0x30b7a)
    m.sw(0xC5F8, m.b(ms.sector(m.w(0xC1AE)) + 0x2D))
    stage(8)


MODULE = ((0x18, 0xC1AE, True), (0x3F2, 0x71DC, True), (0x200, 0xBECC, True), (0x3C0, 0x75CE, True), (0x28, 0xBEA2, True),
          (0x28, 0xC1C6, False), (0xDE, 0xC0D0, True))


def module(m, series, n):
    """0x349d0 : MODULE.nnn (C9AE) : 7 blocks, a record per mission (4 per series) or per series (block 5) : the mission (C1AE),
    its sectors (71DC), its points (BECC), pilots (75CE), BEA2, the series' C1C6, the stars (C0D0)."""
    name = "module." + ms.number(m.w(0xC9AE), 3)
    for k, (size, at, per_mission) in enumerate(MODULE):
        b = ms.block(name, k)
        o = size * (4 * series + n if per_mission else series)
        m.d[at:at + size] = b[o:o + size]



def string(m, a):
    return bytes(m.d[a:m.d.index(0, a)]).decode("latin-1")


def copy_ptr(m, dst, src):
    """A far pointer copied (its fake too)."""
    m.sl(dst, m.l(src))
    if src in FAKED:
        FAKED.add(dst)
    else:
        FAKED.discard(dst)


def size(name, k):
    """0x577f0 : the size of block k of a file."""
    return len(ms.block(name, k))


def near_block(m, name, k, at, n):
    """0x7893(name, k, at) : block k read into the data segment (n bytes : the block's own size)."""
    b = ms.block(name, k)
    return b[:n]


def load_table(m, t, name):
    """0x399f0 : a table of 8 bytes (where, far name or 0 : name, block) : each pointer still 0 loaded ; an empty block : the
    table's end (0)."""
    while m.w(t):
        a, far, k = m.w(t) & 0xFFFF, m.l(t + 2), m.w(t + 6)
        if m.l(a) == 0:
            ptr(m, a, string(m, far & 0xFFFF) if far else name, k)
            if m.l(a) == 0:
                return 0
        t += 8
    return 1


def load_while(m, t, free, name):
    """0x39a78 : the same while the free memory holds them (a block as large as what is left : not loaded) -> what is left."""
    while m.w(t):
        a, k = m.w(t) & 0xFFFF, m.w(t + 6)
        if m.l(a) == 0:
            n = size(name, k)
            if n < free:
                ptr(m, a, name, k)
                free -= n
        t += 8
    return free


def objects_start(m, series):
    """0x3ab08 : once (89C3) : the objects taken out, the scenery's planets, the common classes."""
    if m.w(0x89C3) == 1:
        return
    m.sw(0x89C3, 1)
    m.sb(0x0B24, -1)
    for i in range(0x46):                               # (0x3ac55)
        w.remove(m, i)
    for a in (0x43C5, loop.STEPS, 0x46DA):
        m.sw(a, 0)
    m.sw(0x4689, -1)
    m.sw(0x4698, -1)
    for k in range(5):
        m.sw(ms.slot(k), -1)
    stage(2)
    planets(m, series)
    stage(3)
    common_classes(m)


def planets(m, series):
    """0x3a24d : the scenery (B468 : PLANETS.Vnn block 0) and the series' planets (C6E2 : 4 records of 8 bytes each)."""
    if m.l(0xB468):
        return
    name = "planets.v" + ms.number(m.w(0xC9AE), 2)
    ptr(m, 0xB468, name, 0)
    if m.l(0xC994) < 0x1964 or series - 1 < 0:
        return
    for k in range(4):
        e = (m.w(0xC6E2) + 32 * (series - 1) + 8 * k) & 0xFFFF
        if m.w(e) == -1:
            m.sw(0x89AC + 2 * k, -1)
            continue
        i = loop.free_slot(m)
        if i != -1:
            planet(m, e, i, name)
        m.sw(0x89AC + 2 * k, i)


def planet(m, e, i, name):
    """0x3a13c : object i a planet of record e (block - 1, yaw, pitch, roll), 7.3 million units away."""
    k, s = 2 * i, 0x45
    m.sw(f.TYPE + k, 3)
    for a, v in zip((f.RIGHT, f.TOP, f.FRONT), ((256, 0, 0), (0, 256, 0), (0, 0, 256))):      # (0xe6db)
        m.svec(a + 12 * s, v)
    f.turn(m, s, f.m16(-m.w(e + 2)), f.RIGHT, f.FRONT, True)
    f.turn(m, s, f.m16(-m.w(e + 4)), f.TOP, f.FRONT, False)
    f.turn(m, s, m.w(e + 6), f.RIGHT, f.TOP, False)
    m.svec(f.POS + 12 * i, loop.times(m.vec(f.FRONT + 12 * s), 0x753000))
    for a in (0x4880, loop.IMAGE, f.W641E):
        m.sw(a + k, 0)
    m.sw(0x4C0E + k, 0xFF)
    ptr(m, loop.POINTER + 4 * i, name, m.w(e) + 1)


def common_classes(m):
    """0x3ab66 : OBJECTS.VGA's blocks of the shots, explosions... (8854), the classes that share them, slot 4 : SHIP.V01, the missiles."""
    load_table(m, 0x8854, "objects.vga")
    for dst, src in ((0x35ED, 0x36E0), (0x34FA, 0x36E0), (0x3221, 0x36E0), (0x312E, 0x36E0), (0x210B, 0x1C4C), (0x204E, 0x1B8F)):
        copy_ptr(m, dst, src)
    ms.load_class(m, 1, 0x10, 0xB, 4)
    for dst, src in ((0x27B0, 0x24D7), (0x23E4, 0x24D7), (0x26BD, 0x24D7), (0x25CA, 0x24D7),
                     (0x26F3, 0x241A), (0x2327, 0x241A), (0x2600, 0x241A), (0x250D, 0x241A)):
        copy_ptr(m, dst, src)
    if m.w(ms.EMS):
        raise NotModelled("0x3ab66 : expanded memory")



def player(m):
    """0x3108a : the player's ship (object 0) and his wingmen's, the navigation points."""
    m.sw(0x4683, 0)
    m.sb(0xCC88, 0)
    m.d[0xCC92:0xCC99] = bytes(7)
    m.sw(0xCC86, 0)
    m.sw(0xCC9E, 0)
    p = m.w(0xC1B4)
    q = ms.pilot_rec(p)
    m.sw(0x4685, m.b(q + 0x14) & 0xFF)
    ms.load_class(m, m.w(0x4685), m.w(q + 0x15), 12, 0)
    if m.b(q + 0x13):
        ms.own_file(m, m.w(0x4685), m.b(q + 0x13))
        ms.own_ship(m, 0)                               # (0x30cb8(0) : not 0x2bf7c)
    else:
        w.create(m, 0, m.w(0x4685), -1, mission=True)
    m.sb(q + 0x1D, m.b(0xC1AE))
    if m.w(0xCC) != -1:
        m.sb(q + 0x1D, m.b(0xCC))
    ms.pilot_ship(m, 0, p, -1)
    m.d[0x468D:0x4696] = bytes(9)
    m.sw(0x7D8C, 1)
    m.sw(0x468B, -1)
    for k in range(8):
        p = m.w(0xC1B6 + 2 * k)
        if p == -1:
            continue
        q = ms.pilot_rec(p)
        v = m.b(q + 0x3B) & 0xFF
        if v != 0x19 and m.w(q + 0x35) == 5 and m.w((m.w(0xCF98) + 2 * v) & 0xFFFF) == 0:      # (0x30b38)
            continue
        if in_sector(m, p) == -1:
            ms.ship(m, p, m.w(0xC1AE))                  # (sector C1AE, then -1 : one of the player's group)
    m.sw(0x7D8C, 0)
    points(m)
    m.sw(0xB1D4, m.w(0xC1B2))
    m.sb(0x9384, 0)
    m.sw(0x46D8, 0)


def in_sector(m, p):
    """0x41401 : the sector whose ships (+51) hold pilot p : the first one with +1E = 1, else the first one's group (back
    while +1E > 1) ; -1 : none."""
    first = -1
    for k in range(10):
        r = ms.sector(k)
        for j in range(10):
            if m.w(r + 0x51 + 2 * j) == p:
                if m.b(r + 0x1E) == 1:
                    return k
                if first == -1:
                    first = k
    if first == -1:
        return -1
    while m.b(ms.sector(first) + 0x1E) > 1:
        first -= 1
    return first


def ldiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def points(m):
    """0x3310c : the navigation points (BECC : 8 records of 64 bytes : type, pilot or sector ; 44EB : 26 bytes each), the first
    one offered aimed at."""
    for k in range(8):                                  # (0x3100c : the pilots' sectors)
        t = m.w(0xBECC + 64 * k)
        if t in (1, 2, 3, 4, 6):
            p = m.w(0xBECE + 64 * k)
            if m.w(0x8018) == 0 and t != 6 and m.b(ms.pilot_rec(p) + 0x1D) == -1:
                continue
            m.sb(ms.pilot_rec(p) + 0x1D, in_sector(m, p))
    m.sw(0x7F4E, 0)                                     # (0x32e5f)
    n, si, di = 0, 0, 0xBECC
    v6 = None
    v = None
    while m.w(di) != -1 and n < 8:
        t, x = m.w(di), m.w(di + 2)
        r = 0x44EB + 26 * n
        m.sb(r + 9, 0)
        if 0 <= t <= 6:
            if t in (0, 5):
                v6 = ms.sector(x)
                v = m.vec(v6 + 0x1F)
            else:
                v6 = ms.pilot_rec(x)
                v = ms.where(m, x)
            m.sb(0x44E3 + si, n)
            si += 1
        if v is None:
            raise NotModelled("0x3310c : a point of an unknown type first")
        m.sw(r + 5, t)
        m.sb(r + 7, m.b(di + 2))
        m.sb(r + 8, -1)
        m.sw(r + 0xC, di + 4)
        m.svec(r + 0xE, v)
        m.sw(r, f.m16(ldiv(v[0], 100) >> 8))
        m.sw(r + 2, f.m16(ldiv(v[2], 100) >> 8))
        m.sw(r + 0xA, v6)
        n += 1
        m.sb(0x44E1, n)
        di += 64
    m.sb(0x44E1, n)
    m.sb(0x44E3 + si, -1)
    m.sb(0x44E2, 0)
    m.sb(0x4426, 0)
    if n:
        k = 0
        while not aim_point(m, k):
            k += 1


def aim_point(m, a):
    """0xa538(a) : point a of the list aimed at, if it is offered."""
    import navmap
    import instruments
    if m.b(0x44E1) <= a:
        a = 0
    if m.b(0x44E3 + a) == -1:
        a = 0
    m.sb(0x44E2, a)
    if navmap.a37f(m, m.b(0x44E3 + a) & 0xFF):
        return 0
    p = m.b(0x44E3 + a) & 0xFF
    m.sb(0x4426, p)
    m.sw(0x6FE0, m.w(0x44F0 + 26 * p))
    instruments.to_point(m)
    return 1


NEAR_FAKED = set()                                      # near pointers (words) of the model's allocations


def near(m, a):
    """A near block allocated (0x515c) : a fake pointer at a."""
    m.sw(a, 0xFFF0)
    NEAR_FAKED.add(a)


def put_string(m, a, text):
    b = text.encode("latin-1") + b"\0"
    m.d[a:a + len(b)] = b


def window(m, rec, k, colour, back):
    """0x7bd2(rec, k, colour, back) : a window's record ; FONTS.FNT block k (B3D6 + 4 k : loaded once) its font ; A83A = rec."""
    if m.l(0xB3D6 + 4 * k) == 0:
        ptr(m, 0xB3D6 + 4 * k, string(m, 0x53E), k)
    copy_ptr(m, rec + 6, 0xB3D6 + 4 * k)
    m.sb(rec + 0xA, colour)
    m.sb(rec + 0xB, back)
    m.sw(0xA83A, rec)


def frame(m, n, rec):
    """0x8fe1(n, rec) : B346 + 8 n : a window's record, its x, y (+2, +4), 0."""
    a = 0xB346 + 8 * n
    m.sw(a, rec)
    m.sw(a + 2, m.w(rec + 2))
    m.sw(a + 4, m.w(rec + 4))
    m.sw(a + 6, 0)


def screen_mode(m, n, mode):
    """0x98c9(n, mode) : the mode of the cockpit's screen n (B200 + 15 n : its message ; 46A6 : 4 modes each, 46BE : the
    level) ; another mode : its message ended (0x91c4)."""
    if m.w(0x46A6 + 8 * n + 2 * (m.b(0x46BE + n) & 0xFF)) != mode:
        rec = 0xB200 + 15 * n
        m.sb(rec + 0xA, 0)
        if m.l(rec + 0xB):
            raise NotModelled("0x91c4 : a message on the screen")
        m.sl(rec + 0xB, 0)
    m.sb(0x46BE + n, 0)
    m.sw(0x46A6 + 8 * n, mode)


def has_weapon(m, i, kind):
    """0x2badc : does ship i carry weapons of this kind ; 0x45519 : how many."""
    return sum(1 for k in range(m.b(w.SLOTS + w.SLOT * i) & 0xFF) if m.w(w.SLOTS + w.SLOT * i + 1 + 10 * k) == kind)


def cockpit(m, c):
    """0x3a3c1 : the cockpit of the player's class (PCSHIP.Vnn, C944), its screens and windows."""
    m.sw(0x89C1, 1)
    name = "pcship.v" + ms.number(m.w(f.record(m, 0) + 0x16), 2)
    put_string(m, 0xC944, name)
    for a in (0xB20B, 0xB20D, 0xB21A, 0xB21C):          # (0x9241)
        m.sw(a, 0)
    m.sb(0xB20A, 0)
    m.sb(0xB219, 0)
    m.d[0xB184:0xB18B] = bytes(7)                       # (0x951e)
    m.d[0xB172:0xB179] = bytes(7)
    import radio                                        # (0x5a47)
    if radio.talking(m):
        radio.talk_end(m)
    if m.w(0xBD34):
        raise NotModelled("0x5a47 : BD34")
    if m.w(0xADAE) == 0:
        m.d[0xB18E:0xB196] = bytes(8)                   # (0xcdac)
        load_table(m, 0x893C, name)
        load_table(m, 0x897C, name)
    b = ms.block(name, 0xD)
    m.d[0x754:0x754 + len(b)] = b
    if m.w(0x12B8) == 0:
        m.sw(0x8852, max(size(name, k) for k in range(4, 8)))
        near(m, 0x12B8)
    if has_weapon(m, 0, 0xB):
        n = has_weapon(m, 0, 0xB)
        n = 2 if n == 3 else n
        m.sw(0xCD58, n)
        for k in range(n):
            ptr(m, 0x12BA + 4 * k, name, k + 0xE)
        b = ms.block(name, n + 0xE)
        m.d[0x9024:0x9024 + len(b)] = b
        m.sw(0xCD5C, 0x64)
    m.d[0xBD6A:0xBD7A] = m.d[0xB3C6:0xB3D6]
    screens_windows(m)
    window(m, 0xB3E6, 2, m.b(0x8A88), m.b(0x8A82))
    m.sw(0xB3E6, 0xB3C6)
    for n, at in ((4, 0x812), (5, 0x816), (2, 0x81A), (3, 0x81E)):
        rec = m.w(0xA83A) & 0xFFFF
        m.sw(rec + 2, m.w(at))
        m.sw(rec + 4, m.w(at + 2))
        frame(m, n, rec)
    m.d[0xB45C:0xB464] = m.d[0x822:0x82A]
    m.d[0xB470:0xB478] = m.d[0x82A:0x832]
    if m.l(0xBDA4):
        raise NotModelled("0x3a3c1 : BDA4")
    m.sw(0x0918, 0)
    load_table(m, 0x8914, name)
    near(m, 0xB19C)
    m.sw(0xB19E, 0x21A6)
    for a in (0x08F9, 0x79AE, 0x08E5):
        m.sl(a, 0)
    if m.l(0xBD7A):
        ptr(m, 0x08F9, "alloc", 1)
        ptr(m, 0x79AE, "alloc", 2)
    if m.w(0x088D):
        ptr(m, 0x08E9, "alloc", 3)
    if m.l(0x08ED):
        ptr(m, 0x08E5, "alloc", 4)
    ptr(m, 0x090E, string(m, 0x8A18), 0)
    ptr(m, 0x0912, "alloc", 5)
    for k in range(1, 11):                              # (0xab4f)
        m.sw(0xB1A6 + 2 * k, 0)
    m.sw(0x0909, -1)
    m.sb(0x7B76, 0)
    m.sw(0x08F1, 8)
    for a, kind in ((0x7C6E, 0x3E), (0x7C70, 0x3F)):
        c = 0
        while c <= 0x3F and m.w(w.rec(c) + 0x18) != kind:
            c += 1
        m.sw(a, c)
    if m.w(ms.EMS) and has_weapon(m, 0, 0xB):
        raise NotModelled("0x3a3c1 : the missiles' images with expanded memory")
    m.d[0xC2DE:0xC2DE + 200] = bytes(200)


def screens_windows(m):
    """0x3a338 : the windows of the two screens (B424, B446 : their pictures B458, B46C copies of B3C6), mode 0."""
    m.d[0xB458:0xB468] = m.d[0xB3C6:0xB3D6]
    m.d[0xB46C:0xB47C] = m.d[0xB3C6:0xB3D6]
    for n, rec, pic, mode in ((0, 0xB424, 0xB458, 1), (1, 0xB446, 0xB46C, 5)):     # (1 : the weapons, 5 : the navigation)
        window(m, rec, 2, m.b(0x8A88), m.b(0x8A82))
        m.sw(rec, pic)
        m.sw(rec + 0xC, 0xBDB9)
        screen_mode(m, n, mode)
        m.sw(0x46C1 + 2 * n, 0)


def code_offset(b, pc):
    """The file offset of the code at linear address pc (resident, or in an overlay : found by its bytes) ; "lin ..." : not found."""
    from test_flight import EXE, HDR
    import overlays
    off = pc - b.base * 16 + HDR
    code = bytes(b.mu.mem_read(pc, 10))
    if 0 <= off < len(EXE) and EXE[off:off + 10] == code and not overlays.find(OVS, off):
        return f"{off:x}"
    for n in (10, 7, 5):
        k = EXE.find(code[:n])
        if k >= 0 and EXE.find(code[:n], k + 1) < 0:
            return f"{k:x}"
    return f"lin {pc:x}"


def who(name, addrs):
    """The original from 0x30ba5 to 0x728d's loop : {address of the data segment : [file offsets of the code that wrote it]} (code
    of an overlay : "ovl" + its linear address)."""
    import bench
    import start_state
    from test_flight import Original, HDR
    from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
    start_state.use(f"m{name}")
    s, m = start_state.mission()
    os.environ["WC_ARGS"] = f"Origin s{s} m{m}"
    b = bench.Bench()
    o = Original(b)
    ds = (b.base + bench.DGROUP) * 16
    on, out, want, pc, h = [0], {}, set(addrs), [0], []

    def track(mu, address, size, _):
        pc[0] = address

    def start(*_):
        if on[0] == 0:
            on[0] = 1
            try:
                h.append(b.mu.hook_add(UC_HOOK_CODE, track))
            except Exception as e:
                print("who :", e)
            print("who : started", flush=True)

    def stop(*_):
        if on[0] == 1:
            on[0] = 2
            b.mu.hook_del(h[0])
    a = setup_at(b, o)
    b.mu.hook_add(UC_HOOK_CODE, start, None, a, a)
    a = o.lin(LOOP)
    b.mu.hook_add(UC_HOOK_CODE, stop, None, a, a)

    def wr(mu, access, a, size, v, _):
        if on[0] == 1 and ds <= a < ds + 0x10000:
            for x in range(a - ds, a - ds + size):
                if x in want:
                    tag = code_offset(b, pc[0])
                    if tag not in out.setdefault(x, []):
                        out[x].append(tag)
    b.mu.hook_add(UC_HOOK_MEM_WRITE, wr)
    b.play(f"350 click {'40 100' if (s, m) in start_state.LEFT else '158 100'}\n+150 until flight esc 100\n")
    return out


class Tracked(Mem):
    """A Mem that notes the offsets read before being written (b, w, l, vec ; the bytes read through d directly : not seen)."""
    def __init__(self, d, tables=None):
        super().__init__(d, tables)
        self.read = np.zeros(0x10000, bool)
        self.written = np.zeros(0x10000, bool)

    def _r(self, a, n):
        a &= 0xFFFF
        s = slice(a, a + n)
        self.read[s] |= ~self.written[s]

    def _w(self, a, n):
        self.written[a & 0xFFFF:(a & 0xFFFF) + n] = True

    def b(self, a):
        self._r(a, 1)
        return super().b(a)

    def w(self, a):
        self._r(a, 2)
        return super().w(a)

    def l(self, a):
        self._r(a, 4)
        return super().l(a)

    def vec(self, a):
        self._r(a, 12)
        return super().vec(a)

    def sb(self, a, v):
        self._w(a, 1)
        super().sb(a, v)

    def sw(self, a, v):
        self._w(a, 2)
        super().sw(a, v)

    def sl(self, a, v):
        self._w(a, 4)
        super().sl(a, v)

    def svec(self, a, v):
        self._w(a, 12)
        super().svec(a, v)


def model_inputs(name, steps=3000, seed=1):
    """The model's flight (loop.py, mission.py, instruments) from 0x728d's loop, keys at random : the offsets it reads before
    writing them -> SSM/inputs.npy."""
    import random
    import instruments
    from test_loop import KEYS
    z = load(name)
    m = Tracked(dgroup(z["loop"], z["base"]).tobytes())
    rnd, board, held = random.Random(seed), loop.Keyboard(), {}
    codes = list(KEYS.values()) + [0x1E, 0x31, 0x14, 0x26, 0x39]      # (+ A, N, T, L, Space : the autopilot, the instruments, fire)
    why = ""
    try:
        for n in range(steps):
            if n % 4 == 0 and rnd.random() < 0.5:
                k = rnd.choice(codes)
                held[k] = n + rnd.randint(1, 10)
            for k in [k for k, t in held.items() if t <= n]:
                del held[k]
            loop.keys(m, board.step(set(held)))
            loop.step(m)
            loop.image(m)
            if m.w(0xB0):
                why = f"B0 = {m.w(0xB0)} at step {n}"
                break
    except Exception as e:
        why = f"{type(e).__name__} {e} at step {n}"
    np.save(DATA / name / "inputs.npy", m.read)
    return name, int(m.read.sum()), why


if __name__ == "__main__":
    work = {"capture": capture, "inputs": model_inputs}[sys.argv[1]]
    with ProcessPoolExecutor(6) as p:
        for r in p.map(work, sys.argv[2:] or ALL):
            print(r, flush=True)
