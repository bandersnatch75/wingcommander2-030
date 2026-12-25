#!/usr/bin/env python3
# Checks the model of the weapons (weapons.py) against the original code run in the bench, in the first flight of the
# campaign (scripts/mission1.txt) :
#  1) the functions called on random battles (ships, shots, missiles, mines, asteroids, debris close together) : the WHOLE
#     data segment after the call is compared ;
#  2) a real flight where the player shoots at his wing : each call made by the game.
# The sounds, messages of the cockpit, AI of the ships are taken out of the original for 1 (a return in their place).
# 0 gap expected. Usage : test_weapons.py [N_RANDOM [STEPS [SEED [FUNCTION]]]]
import os
import random
import struct
import sys
import traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
import flight as f
import lock
import loop
import mission
import overlays
import start_state
import weapons as w
from test_flight import Original, Report, SOUND, CLOCK, TABLES, EXE, RETURN, gaps, what
from test_flight_shake import shake
from unicorn import UC_HOOK_CODE
import test_flight

OVERLAYS = overlays.overlays(EXE)
test_flight.SEGMENTS = tuple(x for x in test_flight.SEGMENTS if x[0] < 0x20000) + tuple(
    (v["file_off"], v["file_off"] + v["size"]) for v in OVERLAYS)
test_flight.OVERLAYS.update({v["file_off"]: v["file_off"] + v["size"] for v in OVERLAYS})
sys.setrecursionlimit(2500)
A = 0xF000                              # work vectors in the data segment
# far functions replaced by a return : sounds, messages, screens of the cockpit, radio's music, AI, end of a wave
OUT = (0x440EE, 0x9C15, 0x9BCE, 0xD00A, 0x9A31, 0x933A, 0x14E8B, 0x52FC3, 0x3DB1E, 0x3E523, 0x3DD33, 0x44BC3)
COCKPIT = [(0x46C1, 0x46C3), (0xB1D7, 0xB21E)]   # (weapons screen to draw again ; the messages of the screens, 0x9c15 taken out : test_messages.py)
CALLER = {"destroy", "explode", "systems, a ship"}


def vec_args(m, v):
    m.svec(A, v)
    return [A]


# name -> (file offset, arguments(m, rnd), model(m, arguments), pascal)
def some_vector(m, rnd, k=256):
    return f.normalise(m.t, [rnd.randint(-k, k) for _ in range(3)])


def ship(m, rnd):
    return rnd.choice([i for i in range(10) if m.w(f.TYPE + 2 * i) >= 12])


def thing(m, rnd, types=range(4, 15)):
    c = [i for i in range(loop.NVIEW) if m.w(f.TYPE + 2 * i) in types]
    return rnd.choice(c) if c else 0


CLASSES = list(range(7, 0x30))


def args_create(m, rnd):
    s = rnd.randint(10, 66)
    c = rnd.choice(CLASSES)
    if rnd.random() < 0.2:
        s, c = rnd.randint(0, 9), rnd.choice([0, 1, 0xF, 0x13])
    return [0, rnd.randint(-1, 9), c, s]


def args_damage(m, rnd):
    by = thing(m, rnd, (8, 8, 11, 12, 9)) if rnd.random() < 0.95 else thing(m, rnd)
    return vec_args(m, some_vector(m, rnd)) + [rnd.choice([0, 1, 5, 30, 60, 300, 1500]), thing(m, rnd, (11, 12, 13, 14)), by]


def args_systems(m, rnd):
    i = ship(m, rnd)
    by = thing(m, rnd, (8, 11))
    return [rnd.randint(0, 3), rnd.choice([1, 5, 20, 60, 200]), i, m.b(loop.OWNER + by), by]


def slot(m, rnd, i):
    return rnd.randrange(max(1, m.b(w.SLOTS + w.SLOT * i)))


def args_slot(m, rnd):
    armed = [i for i in range(10) if m.w(f.TYPE + 2 * i) >= 12 and m.b(w.SLOTS + w.SLOT * i) > 0]
    i = rnd.choice(armed) if armed else ship(m, rnd)       # (a ship without weapons : its slot 0 is garbage, never fired by the game)
    return [slot(m, rnd, i), i]


PASCAL, C = True, False
FUNCTIONS = {
    "create": (0x2BF7C, args_create, lambda m, a: w.create(m, a[3], a[2], a[1])),
    "remove": (0xF227, lambda m, r: [r.randint(0, 66)], lambda m, a: w.remove(m, a[0])),
    "script": (0x499C0, lambda m, r: [thing(m, r, (5, 6, 9, 10))], lambda m, a: w.animate(m, a[0])),
    "animations": (0x49B09, lambda m, r: [thing(m, r)], lambda m, a: w.animations(m, a[0])),
    "timers": (0x48E4B, lambda m, r: [], lambda m, a: w.timers(m)),
    "force": (0xF36F, lambda m, r: vec_args(m, some_vector(m, r)) + second(m, r) + [thing(m, r, (11, 12, 13, 9))],
              lambda m, a: w.push(m, m.vec(a[0]), m.vec(a[1]), a[2])),
    "twist": (0xF65E, lambda m, r: vec_args(m, some_vector(m, r)) + second(m, r) + [thing(m, r, (12,))],
              lambda m, a: w.twist(m, m.vec(a[0]), m.vec(a[1]), a[2])),
    "aim": (0xED1D, lambda m, r: [thing(m, r, range(8, 15)), 0] + vec_args(m, [r.randint(-k, k) for k in [r.choice(
        [300, 20000, 2**20, 2**22])] * 3]), lambda m, a: w.aim(m, a[0], m.vec(a[2]))),
    "fire": (0x2F267, args_slot, lambda m, a: w.fire(m, *a)),
    "fire, guns": (0x2F8E3, lambda m, r: [ship(m, r)], lambda m, a: w.fire_guns(m, a[0])),
    "fire, missile": (0x2F821, lambda m, r: [ship(m, r)], lambda m, a: w.fire_missile(m, a[0])),
    "weapon lost": (0x2BDAE, args_slot, lambda m, a: w.lose_weapon(m, *a)),
    "damage": (0x2CB48, args_damage, lambda m, a: w.damage(m, m.vec(a[0]), *a[1:])),
    "systems": (0x2D23B, args_systems, lambda m, a: w.systems(m, *a)),
    "destroy": (0x2E530, lambda m, r: [thing(m, r), thing(m, r) if r.random() < 0.9 else -1], lambda m, a: w.destroy(m, *a)),
    "blast": (0x2E034, lambda m, r: [r.choice([4000, 14500, 30000]), thing(m, r)], lambda m, a: w.blast(m, *a)),
    "death": (0x2DC86, lambda m, r: [ship(m, r) or 1], lambda m, a: w.death(m, a[0])),
    "hit of an asteroid": (0x49C6B, lambda m, r: [thing(m, r, (9,)), r.choice([0, 3])], lambda m, a: w.asteroid_hit(m, *a)),
    "collision": (0x49CE9, lambda m, r: [thing(m, r, range(8, 15))], lambda m, a: w.collision(m, a[0])),
    "objects": (0x4942A, lambda m, r: [], lambda m, a: w.objects(m)),
    "collision, on the view": (0x49CE9, lambda m, r: on_view(m, r), lambda m, a: w.collision(m, a[0])),
}
REAL_DRAW = {"collision, on the view"}                  # (the driver's own box, DF1E : weapons.seen with box_of)


def on_view(m, rnd):
    """A collision, the objects projected at random places of the screen and around it (0x42f60 : the box against the view)."""
    for i in range(loop.NVIEW):
        if m.l(0x4A24 + 4 * i) == 0:                    # (no images : never projected in the game)
            m.sw(w.SCREEN_X + 2 * i, w.HIDDEN)
        elif m.w(f.TYPE + 2 * i) and rnd.random() < 0.8:
            m.sw(w.SCREEN_X + 2 * i, rnd.randint(-330, 330))
            m.sw(0x47F4 + 2 * i, rnd.randint(-200, 200))
    return [thing(m, rnd, range(8, 15))]


def bench_box(o):
    """weapons.box_of from the images in the bench's memory (as test_instruments.bounds)."""
    import scale

    def box_of(m, i, clip):
        at = (m.w(0x4A26 + 4 * i) & 0xFFFF) * 16 + (m.w(0x4A24 + 4 * i) & 0xFFFF)
        n = int.from_bytes(o.b.mu.mem_read(at, 4), "little")
        block = bytes(o.b.mu.mem_read(at, n))
        return scale.box(block, m.w(0x46DC + 2 * i), m.w(w.SCREEN_X + 2 * i) + m.w(0xB1A), m.w(0x47F4 + 2 * i) + m.w(0xB1C),
                         m.w(0x4C0E + 2 * i), m.w(0x4880 + 2 * i), m.w(0x4B82 + 2 * i), clip)
    return box_of


def second(m, rnd):
    m.svec(A + 12, [rnd.randint(-k, k) for k in [rnd.choice([3000, 100000, 2**19])] * 3])
    return [A + 12]


def battle(m, rnd, spread=None):
    """Random battle : everything within a few hundred units."""
    for i in range(70):
        m.sw(f.TYPE + 2 * i, 0)
    m.sw(0xBDA2, 0)                                     # (flight recorder)
    m.sw(0x714, 0)                                      # (music)
    m.sw(f.STATE, 0)
    centre = [rnd.randint(-2**22, 2**22) for _ in range(3)]
    spread = spread or rnd.choice([100, 400, 400, 2000, 20000])
    r = rnd.random
    few = r() < 0.15
    m.sw(w.STEPS, rnd.randint(0, 3000))
    for i in range(loop.NVIEW):
        k = 2 * i
        m.sw(loop.SCREEN_X + k, rnd.choice([loop.HIDDEN, 0, 30]))
        if i < 10:
            c = 0 if i == 0 else rnd.choice([0, 0, 0, 1, 0xF, 0x10, 0x11, 0x12, 0x13, 0x14, None])
        else:
            c = rnd.choice([7, 8, 9, 10, 12, 13, 14, 0x15, 0x16, 0x1A, 0x1C, 0x1F, 0x20, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2A, 0x2B, 0x2D,
                            0x2E] if few else [8, 9, 9, 12, 0x15, 0x16, 0x1C, 0x24, 0x25, 0x27, 0x28, 0x2B, 0x2E] + [None] * 12)
        if c is None:
            continue
        shake(m, i, rnd, [0])
        w.create(m, i, c, rnd.randint(0, 9) if r() < 0.9 else -1)
        for a, b in zip((f.RIGHT, f.TOP, f.FRONT), (0, 12, 24)):
            m.svec(a + 12 * i, m.vec(a + 12 * rnd.randint(0, i)))
        m.svec(f.POS + 12 * i, [x + (rnd.randint(-spread, spread) << 8) + rnd.randint(0, 255) for x in centre])
        if c in (0x24, 0x25, 0x26, 0x27, 0x28):
            m.sw(w.SCRIPT + k, rnd.choice([0, 1, 2, 12]) if c == 0x25 else rnd.randint(0, 3))
        m.sw(f.SPIN + k, rnd.choice([-1, 0, 1, 2, 4, 20]))
        m.sb(w.LAUNCHED + i, rnd.choice([0, 0, 1, 5]))
        m.sb(w.DELAY + i, rnd.choice([1, 1, 2]))
        m.sw(loop.HULL + k, rnd.choice([0, 3, 25, 40]))
        m.sw(w.BORN + k, rnd.randint(0, 5))
        if c == 0x2E and r() < 0.5:
            m.sw(f.W641E + k, 0x2F)
    for i in range(10):
        k = 2 * i
        t = m.w(f.TYPE + k)
        m.sw(f.STATE + k, rnd.choice([-1, -1, 0, 1, 2, 5, 8, 9]))
        m.sw(f.SIDE + k, rnd.randint(0, 1))
        m.sb(0x67CA + i, rnd.randint(0, 3))
        m.sw(0x7012 + k, -1)
        m.sb(0x7170 + i, rnd.choice([0, 1]) if t >= 13 else 0)
        m.sb(0x7166 + i, rnd.choice([0, 1]))
        m.sw(f.HELD + k, rnd.choice([1, 4, 4]) if t == 11 else rnd.choice([0, 1, 4]))
        m.sw(0x70A8 + k, rnd.choice([0, 0, 0, 1, 2]))
        m.sw(0x6E1E + k, rnd.randint(0, 9))
        m.sw(0x6EDC + k, rnd.randint(0, 9))
        m.sb(0x6E8C + i, rnd.choice([-1, 3]))
        m.sb(w.TARGET + i, rnd.choice([-1, 0, 0, rnd.randint(0, 9)]))
        m.sw(0xC518 + k, rnd.choice([0, 1]))
        m.sw(0xC41E + k, rnd.randint(0, 3))
        m.sw(0xC4BE + k, rnd.randint(0, 3))
        m.sw(0xC53E + k, rnd.randint(0, 300))
        if t < 12:
            continue
        for j in range(2):
            m.sw(w.SHIELD + 4 * i + 2 * j, rnd.choice([0, 5, 40, 40, 1000]))
        for j in range(4):
            m.sw(w.ARMOUR + 8 * i + 2 * j, rnd.choice([0, 0, 3, 40]))
        m.sb(0x67C0 + i, rnd.choice([0, 0, 1, 4, 5]))
        m.sb(0x67AC + i, rnd.randint(0, 5))
        m.sb(0x67B6 + i, rnd.choice([-1, 2]))
        m.sb(0x6E82 + i, rnd.randint(0, 4))
        m.sw(w.ENERGY + k, rnd.randint(-5, 100))
        n = rnd.randint(1, 8)
        s = w.SLOTS + w.SLOT * i
        m.sb(s, n)
        for j in range(n):
            kind = rnd.choice([7, 8, 9, 10, 12, 15, 16, 17, 18, 19, 20])
            m.sw(s + 10 * j + 1, kind)
            m.sb(s + 10 * j + 10, kind)
            m.sb(s + 10 * j + 9, rnd.choice([0, 0, 1]))
            for q in range(3):
                m.sw(s + 10 * j + 3 + 2 * q, rnd.randint(-150, 150))
    if m.w(f.TYPE + 2 * 1) == 0:
        m.sw(f.TYPE + 2, 12)
        m.sb(f.CLASS + 1, 0)
    for a, c in ((loop.VIEW, [0, 0, 1, 3]), (0x43C5, [0, 1]), (0x74A, [0, 1]), (0x92C, [0, 1]), (0xC0, [1, 1, 0]), (0xC2, [1, 1, 1, 0]),
                 (0x939F, [0, 1]), (0x7D16, [0, 1, 1]), (0x7C6A, [0, 1]), (0x7C6C, [0, 50]), (0x7C72, [-1, 2]),
                 (w.WINGMAN, [-1, 1, 2]), (w.MISSILE, [-1, 3]), (0x46CF, [0, 1]), (w.GUN, [0x80, 7, 9, 8]), (w.MISSILES, [-1, 0, 1]),
                 (0x86E6, [0, 1]), (0x6EDC, [1])):
        m.sw(a, rnd.choice(c))
    m.sw(w.NERVES, rnd.randint(0, 10))
    m.sb(0x7B76, rnd.choice([0, 1]))
    m.sb(0x9384, rnd.choice([0, 1, 1]))                 # (the landing : cleared, possible, the home's pilot)
    m.sw(0xBE, rnd.choice([0, 1, 1]))
    m.sw(0xB1D4, m.w(0x6E1E + 2 * rnd.randint(1, 9)))
    m.sw(0xB0, 0)
    if rnd.random() < 0.3:
        m.svec(f.SPEED, [0, 0, 0])
    for k in range(9):
        m.sb(f.DAMAGE + k, rnd.randint(0, 3))
    for k in range(70):
        m.sb(0xC4D2 + k, rnd.choice([0, 0, 0, 1]))
    m.sl(0xABBA, rnd.randint(0, f.M))


# 0x39b67(n), the cockpit's pictures, taken out : only B[0B24] = n kept (mov bx, sp ; mov al, ss:[bx + 4] ; mov [0B24], al ; retf)
COCKPIT_OUT = b"\x8B\xDC\x36\x8A\x47\x04\xA2\x24\x0B\xCB"


def cockpit_out():
    """COCKPIT_OUT with B24's place in the executable run (SO1, SO2 : another layout)."""
    if not test_flight.OTHER:
        return COCKPIT_OUT
    import somap
    return COCKPIT_OUT[:7] + somap.data(0xB24, test_flight._PATH)[0].to_bytes(2, "little") + COCKPIT_OUT[9:]


def take_out(o, off, code=None):
    """A return in the place of the function off (or the code given), also each time its overlay is read again."""
    mu = o.b.mu
    code = code or (cockpit_out() if off == 0x39B67 else b"\xCB")
    a = o.lin(off)
    if a and bytes(mu.mem_read(a, 6)) == EXE[test_flight.X(off):test_flight.X(off) + 6]:
        mu.mem_write(a, code)
    if os.environ.get("WHY"):
        print("take_out", hex(off), hex(test_flight.X(off)), a and hex(a), a and bytes(mu.mem_read(a, 6)) == code[:6], bool(overlays.find(OVERLAYS, test_flight.X(off))))
    mu.ctl_flush_tb()

    def again(b, name, at, lin, n):
        x = test_flight.X(off)
        if str(name).upper().endswith(test_flight.NAME) and at <= x < at + n:
            mu.mem_write(lin + x - at, code)
            print("out", hex(off)) if WATCH or os.environ.get("WHY") else None
    if overlays.find(OVERLAYS, test_flight.X(off)):
        o.b.after_read.append(again)


STACK_AT = int(os.environ.get("STACK", "-1"), 16)
WATCH = os.environ.get("WATCH", "")     # (debug : FUNCTION's first gap : who writes this address, in the original and in the model)


def model_gap(m, a, model, o, off, before):
    x = f.Mem(before, TABLES)
    w.chain.depth, w.chain.ever, w.chain.unset = 0, False, False
    model(x, a)
    if w.chain.ever or w.chain.unset:
        return False
    try:
        return gaps(o.call(off, a, before)[1], x.d, SOUND + stack(o, len(a)) + COCKPIT)
    except AssertionError:
        return True


def trace(o, off, a, before, rep):
    from unicorn import UC_HOOK_MEM_WRITE
    b, mu = o.b, o.b.mu
    if WATCH == "random":
        return trace_random(o, off, a, before)
    if WATCH == "calls":
        return trace_calls(o, off, a, before)
    return trace_writes(o, off, a, before)


def trace_calls(o, off, a, before):
    """WATCH=calls : calls of the functions of the destruction, side by side."""
    b, mu, one, two = o.b, o.b.mu, [], []
    names = {"destroy": (0x2E530, 2), "blast": (0x2E034, 2), "damage": (0x2CB48, 4), "create": (0x2BF7C, 4), "remove": (0xF227, 1)}

    def h(mu, address, size, n):
        name, k = n
        sp = b.r("ss") * 16 + b.r("sp")
        r = list(struct.unpack(f"<{k}h", mu.mem_read(sp + 4, 2 * k)))
        one.append((name, r[1:] if name == "damage" else r[::-1][:2] if name == "create" else r))
    hooks = [mu.hook_add(UC_HOOK_CODE, h, (n, k), o.lin(x), o.lin(x)) for n, (x, k) in names.items()]
    if os.environ.get("AT"):                            # (AT=2e15b : registers there)
        def at(mu, address, size, _):
            bp = struct.unpack("<16h", mu.mem_read(b.r("ss") * 16 + b.r("bp") - 32, 32))
            one.append(("at", {r: b.r(r) for r in ("ax", "dx", "bx", "si", "di")}, bp))
        x = o.lin(int(os.environ["AT"], 16))
        hooks.append(mu.hook_add(UC_HOOK_CODE, at, None, x, x))
    try:
        o.call(off, a, before)
    except AssertionError as e:
        print(e)
    for k in hooks:
        mu.hook_del(k)
    old = {}

    def wrap(name, k):
        g = old[name] = getattr(w, name)

        def h(m, *z):
            two.append((name, list(z[1:]) if name == "damage" else list(z[:2]) if name == "create" else list(z)))
            return g(m, *z)
        setattr(w, name, h)
    for n, (x, k) in names.items():
        wrap(n, k)
    name = next(n for n, v in FUNCTIONS.items() if v[0] == off)
    try:
        FUNCTIONS[name][2](f.Mem(before, TABLES), a)
    finally:
        for n, g in old.items():
            setattr(w, n, g)
    for k in range(max(len(one), len(two))):
        x, y = one[k] if k < len(one) else "-", two[k] if k < len(two) else "-"
        print("  " if x == y else "**", x, y)


def trace_writes(o, off, a, before):
    """Writes of the original and of the model, address by address : the first ones that differ."""
    from unicorn import UC_HOOK_MEM_WRITE
    b, mu, one, two = o.b, o.b.mu, {}, {}
    n = [0]
    lo, hi = stack(o, len(a))[0]

    def note(d, at, v, who):
        n[0] += 1
        if not lo <= at < hi and not 0xB12 <= at < 0xB16 and not A <= at < A + 24:
            d.setdefault(at, []).append((v, n[0], who))

    def h(mu, kind, address, size, value, _):
        ip = b.r("cs") * 16 + b.r("ip")
        for k in range(size):
            at = address - o.ds + k
            if test_flight.OTHER:                       # (the executable's offset -> WC2's)
                at = test_flight.somap.back(at, test_flight._PATH)
            note(one, at, value >> 8 * k & 255, ip)
            if at == STACK_AT:                          # (STACK=adr : the callers when the original writes it, by bp)
                bp, chain = b.r("bp"), []
                for _ in range(8):
                    base = b.r("ss") * 16 + bp
                    bp, ret, seg = struct.unpack("<HHH", mu.mem_read(base, 6))
                    chain.append(f"{seg:04x}:{ret:04x}")
                print("writes", hex(at), "at", hex(ip), "callers", chain)
    k = mu.hook_add(UC_HOOK_MEM_WRITE, h, None, o.ds, o.ds + 0xFFFF)
    hooks = [k]
    for x in filter(None, os.environ.get("CALLER", "").split(",")):    # (CALLER=adr,... : WC2's functions ; who calls them)
        def called(mu, address, size, x):
            ret, seg = struct.unpack("<HH", mu.mem_read(b.r("ss") * 16 + b.r("sp"), 4))
            print("call", x, "from", hex(seg * 16 + ret - b.base * 16 + test_flight.HDR), "(file of the executable)")
        from unicorn import UC_HOOK_CODE
        a0 = o.lin(int(x, 16))
        hooks.append(mu.hook_add(UC_HOOK_CODE, called, x, a0, a0))
    code = None
    print("arguments", a)
    try:
        o.call(off, a, before)
    except AssertionError as e:
        print(e)
    for k in hooks:
        mu.hook_del(k)
    who = lambda: [f"{y.name}:{y.lineno}" for y in traceback.extract_stack()[-9:-2]]

    class Watched(f.Mem):
        def sw(self, x, v):
            super().sw(x, v)
            for k in (0, 1):
                note(two, x + k, v >> 8 * k & 255, who())

        def sb(self, x, v):
            super().sb(x, v)
            note(two, x, v & 255, who())

        def sl(self, x, v):
            super().sl(x, v)
            for k in range(4):
                note(two, x + k, v >> 8 * k & 255, who())

        def svec(self, x, v):
            for k in range(3):
                self.sl(x + 4 * k, v[k])
    name = next(n for n, v in FUNCTIONS.items() if v[0] == off)
    FUNCTIONS[name][2](Watched(before, TABLES), a)
    first = []
    for at in set(one) | set(two):
        x, y, old = one.get(at, []), two.get(at, []), before[at]
        x = [e for k, e in enumerate(x) if e[0] != (x[k - 1][0] if k else old)]     # (writes without effect : out)
        y = [e for k, e in enumerate(y) if e[0] != (y[k - 1][0] if k else old)]
        for j in range(max(len(x), len(y))):
            p, q = x[j] if j < len(x) else None, y[j] if j < len(y) else None
            if not p or not q or p[0] != q[0]:
                first.append((p[1] if p else 10**9, q[1] if q else 10**9, at, p, q))
                break
    first = [x for x in first if x[2] not in range(0xB39A, 0xB3A6) and x[2] not in (0x4408, 0x4409)]     # (written twice by the original)
    for k in (0, 1):
        print("first for the", ("original", "model")[k])
        for x in sorted(first, key=lambda x: x[k])[:10]:
            code = bytes(mu.mem_read(x[3][2], 10)) if x[3] else b""
            print(f"  {x[2]:04x}", x[3] and (x[3][0], hex((find_all(EXE, code) or [0])[0])), x[4] and (x[4][0], x[4][2]))


def trace_random(o, off, a, before):
    """Draws of the original and of the model, side by side, with who asks."""
    b, mu, one, two = o.b, o.b.mu, [], []

    def h(mu, address, size, n):
        sp = b.r("ss") * 16 + b.r("sp")
        ip, cs, x, y = struct.unpack("<HHhh", mu.mem_read(sp, 8))
        code = bytes(mu.mem_read(cs * 16 + ip, 12))
        one.append(((x,) if n == 1 else (y, x) if n == 2 else (), [hex(q) for q in find_all(EXE, code)][:3]))
    hooks = [mu.hook_add(UC_HOOK_CODE, h, n, o.lin(x), o.lin(x)) for x, n in ((0x1014C, 1), (0x16AC7, 2), (0x28E4, 0))]
    print("arguments", a)
    try:
        o.call(off, a, before)
    except AssertionError as e:
        print(e)
    for k in hooks:
        mu.hook_del(k)
    who = lambda: [y.name for y in traceback.extract_stack()[-7:-2]]
    old = f.Mem.random, w.random3, w.rand

    def r1(m, n):
        two.append(((f.m16(n),), who()))
        return old[0](m, n)

    def r3(m, lo, hi):
        two.append(((lo, hi), who()))
        return old[1](m, lo, hi)

    def r0(m):
        two.append(((), who()))
        return old[2](m)
    f.Mem.random, w.random3, w.rand, loop.random3 = r1, r3, r0, r3
    name = next(n for n, v in FUNCTIONS.items() if v[0] == off)
    FUNCTIONS[name][2](f.Mem(before, TABLES), a)
    for k in range(max(len(one), len(two))):
        x, y = one[k] if k < len(one) else "-", two[k] if k < len(two) else "-"
        print("  " if x[0] == y[0] else "**", x, y)
    f.Mem.random, w.random3, w.rand, loop.random3 = *old, old[1]


def stack(o, nargs):
    """Chains of explosions go deep : 0x2000 bytes of stack ignored."""
    lo, hi = o.stack(nargs)[0]
    return [(lo - 0x3C00, hi)]


def find_all(d, code):
    k, out = d.find(code[:8]), []
    while k >= 0:
        out.append(k)
        k = d.find(code[:8], k + 1)
    return out


def functions(o, n, rnd, rep, only=None):
    o.listen()
    d0, mu = o.b.dgroup(), o.b.mu
    for off in OUT:
        take_out(o, off)
    stub = RETURN + 16
    mu.mem_write(stub, b"\xB8\x01\x00\xCB")             # mov ax, 1 ; retf : drawing functions of the driver
    seed = rnd.random()
    for turn in range(n):
        for name, (off, args, model) in FUNCTIONS.items():
            rnd = random.Random(f"{seed} {turn} {name}")  # (so that a function can be run alone : the same battles)
            if only and name != only or o.lin(off) is None and o.stub(off) is None:
                continue
            m = f.Mem(d0, TABLES)
            battle(m, rnd)
            for a in (0xDF1E, 0xDED2, 0xDEEA):
                if a == 0xDF1E and name in REAL_DRAW:
                    continue
                m.sw(a, stub & 15)
                m.sw(a + 2, stub >> 4)
            w.box_of = bench_box(o) if name in REAL_DRAW and not os.environ.get("NO_BOX") else None   # (NO_BOX : the control)
            a = args(m, rnd)
            before = bytes(m.d)
            if WATCH and (g := model_gap(m, a, model, o, off, before)):
                if os.environ.get("SHOW"):
                    q = f.Mem(before, TABLES)
                    print("show", eval(os.environ["SHOW"], globals(), dict(m=q, a=a)))
                print(g if g is True else [hex(x[0] if isinstance(x, tuple) else x) for x in g][:20])
                trace(o, off, a, before, rep)
                return
            # (pascal functions take their arguments pushed in the same order as here : the first is the last pushed)
            try:
                got = o.call(off, a, before)[1]
            except AssertionError as e:
                got = str(e)
            w.chain.depth, w.chain.ever, w.chain.unset = 0, False, False
            try:
                model(m, a)
            except NotImplementedError:
                continue
            except mission.NotModelled:                 # (a state the made-up battle cannot give : not compared)
                rep.note(name + " (not modelled)", True)
                continue
            if w.chain.ever or w.chain.unset:           # (the original : its stack over its data ; a word never written)
                rep.note("(without end : not compared)" if w.chain.ever else "(word never written : not compared)", True)
                continue
            if isinstance(got, str):
                rep.note(name + " (original)", False, (a, got))
                continue
            g = gaps(*mission.unfake(got, m.d), SOUND + stack(o, len(a)) + COCKPIT + mission.FILES)
            rep.note(name, not g, what(before, got, m.d, g, a, name))
            rep.sounds(name, o, m, a)


# --- 2) a real fight ----------------------------------------------------------------------------------
WORDS = [f.TYPE, f.SIDE, f.SPIN, f.HELD, f.W641E, f.PITCH, f.YAW, f.ROLL, f.VMAX, f.TIMER, loop.SCREEN_X, loop.SCREEN_Y,
         loop.DEPTH, loop.IMAGE, loop.ANGLE, loop.MIRROR, loop.SIZE, loop.SCALE, loop.RADIUS, loop.HULL, w.BORN, w.SCRIPT]
SHIPS = [(w.ENERGY, 2), (0x66F9, 1), (0x70A8, 2), (0x67C0, 1), (0x67CA, 1), (0x67AC, 1), (0x67B6, 1), (0x6E82, 1), (0x6720, 1), (0x7152, 2),
         (w.TARGET, 1), (f.STATE, 2), (f.SKILL, 2), (f.AIM_PITCH, 2), (f.AIM_YAW, 2), (f.SETPOINT, 4), (f.FUEL, 4), (w.SHIELD, 4), (w.SHIELD_MAX, 4), (w.ARMOUR, 8),
         (0xC41E, 2), (0xC4BE, 2)]
BYTES = [f.CLASS, loop.OWNER, loop.TOUCHED, w.DELAY, w.LAUNCHED]
SINGLE = [(f.STICK_P, 2), (f.STICK_Y, 2), (f.STICK_R, 2), (loop.STEPS, 2), (loop.VIEW, 2), (loop.NEAR, 2), (f.KEY, 1), (f.PREVIOUS, 1),
          (f.RANDOM3, 4), (0xCCAC, 2), (w.MISSILE, 2), (w.WINGMAN, 2), (w.GUN, 2), (w.MISSILES, 2), (w.NERVES, 2), (0x7C6C, 2), (0x7C6A, 2),
          (w.END, 2), (w.LIGHTS, 36), (0xB41E, 6), (0x4683, 2), (0xCC88, 8), (f.DAMAGE, 9), (0xC4D2, 70), (0x7D16, 2), (0x939D, 2),
          (w.SLOTS, w.SLOT)]
SHARED = [(f.RANDOM, 4), (0xABBA, 4), (w.TARGET, 1), (0x74A, 2), (0x92C, 2), (0x46CF, 2), (f.SHIFTS, 2), (0x46A6, 32)]


def differences(d, m):
    """Fields of the fight that differ."""
    bad = []

    def see(a, n, what):
        x, y = d[a:a + n], bytes(m.d[a:a + n])
        if x != y:
            bad.append((what, x.hex(), y.hex()))
    for a, n in SINGLE:
        see(a, n, f"{a:04x}")
    for i in range(loop.NVIEW):
        if i == m.w(loop.NAV):
            continue
        if struct.unpack_from("<h", d, f.TYPE + 2 * i)[0] == 0 == m.w(f.TYPE + 2 * i):
            continue
        for a in WORDS:
            see(a + 2 * i, 2, f"{a:04x}+{i}")
        for a in BYTES:
            see(a + i, 1, f"{a:04x}+{i}")
        for a in (f.POS, f.SPEED, f.RIGHT, f.TOP, f.FRONT):
            see(a + 12 * i, 12, f"{a:04x}+{i}")
        for a, n in SHIPS if i < 10 else ():
            if i or a != w.TARGET:                      # (the player's : by the targets, left out)
                see(a + n * i, n, f"{a:04x}+{i}")
    return bad


def place(o, rnd, again=False, weak=False):
    m = f.Mem(o.b.dgroup(), TABLES)
    arrange(m, rnd, again, weak)
    o.put(bytes(m.d))


def arrange(m, rnd, again=False, weak=False):
    """The ships of the flight brought in front of the player, two of them enemies ; missiles for him."""
    ahead, right, top, at = m.vec(f.FRONT), m.vec(f.RIGHT), m.vec(f.TOP), m.vec(f.POS)
    for n, i in enumerate((1, 3, 4, 5, 2)):
        if m.w(f.TYPE + 2 * i) < 12 or m.w(f.STATE + 2 * i) == 9:
            continue
        p = at
        for e, k in ((ahead, rnd.randint(500, 1600) if i != 2 else 6000), (right, rnd.randint(-150, 150)), (top, rnd.randint(-100, 100))):
            p = loop.add(p, loop.times(e, k << 8))
        m.svec(f.POS + 12 * i, p)
        m.svec(f.SPEED + 12 * i, m.vec(f.SPEED))
        m.sw(f.SIDE + 2 * i, 1 if i in (1, 3, 5) else 0)
    if not again:
        m.sb(w.SLOTS, 8)
        for j, kind in enumerate((15, 17, 15, 16, 20, 15)):
            p = w.SLOTS + 10 * (j + 2)
            m.sw(p + 1, kind)
            m.sb(p + 10, kind)
            m.sb(p + 9, 1 if j else 0)
            for q, v in enumerate((0, 30, 40)):
                m.sw(p + 3 + 2 * q, v)
        m.sw(w.MISSILES, 2)
    if weak:                                            # (a collision kills)
        for j in range(2):
            m.sw(w.SHIELD + 2 * j, 2)
        for j in range(4):
            m.sw(w.ARMOUR + 2 * j, 2)
        m.svec(f.POS + 48, loop.add(at, loop.times(ahead, 250 << 8)))
        m.svec(f.SPEED + 48, [0, 0, 0])


def fight(o, nsteps, rnd, rep, out=(0x52FC3, 0x3DB1E, 0x3E523, 0x3DD33, 0x44BC3), setting=None, upkeep=None,
          end="shots/test_weapons_end.png", names=None, frame=False):
    """The player shoots at the others, their AI taken out ; the model fights ALONE from the first step. setting : in the place
    of place() ; upkeep(m) : [(address, bytes)] written in both before each step. frame : the steps taken from the frame (0x736d,
    0x738e : the keys only without a jump going on, 7D52) instead of the keys' function."""
    b, mu = o.b, o.b.mu
    w.box_of = bench_box(o)                             # (the real flight : the driver's own boxes, 0x42f60)
    for off in out:
        take_out(o, off)
    b.press("t", 8)                                     # (screen of the target : the cross of the navigation point, an object, goes)
    for _ in range(40):
        b.tick()
    if setting:
        setting(o, rnd)
    else:
        place(o, rnd, weak=rnd.random() < 0.4)
    board, events, s, seen = loop.Keyboard(), [], {"m": None, "n": 0, "held": {}, "first": None}, {}

    def begin(mu, address, size, _):
        d = b.dgroup()
        if s["m"] is None:
            s["m"] = f.Mem(d, TABLES)
        else:
            s["n"] += 1
            bad = differences(d, s["m"])
            rep.note("state after a step, the model fighting alone", not bad, (s["n"], bad[:8]))
            if bad and WATCH and not s["first"]:        # (debug : everything about the first gap)
                s["first"] = 1
                print("\nstep", s["n"], "events", events)
                for x in bad:
                    print("  ", *x)
                g, h = f.Mem(d, TABLES), s["m"]
                for i in range(loop.NVIEW):
                    if max(g.w(f.TYPE + 2 * i), h.w(f.TYPE + 2 * i)) > 4:
                        print(i, [(x.w(f.TYPE + 2 * i), hex(x.w(f.W641E + 2 * i)), x.w(f.STATE + 2 * i), x.w(f.SPIN + 2 * i), x.b(loop.OWNER + i),
                                   x.w(loop.SCREEN_X + 2 * i), x.w(loop.DEPTH + 2 * i), x.w(loop.IMAGE + 2 * i), x.w(0x4412)) for x in (g, h)])
            if bad:
                s["m"] = f.Mem(d, TABLES)               # (put back : the following gaps are others)
        m = s["m"]
        for a, n in SHARED:
            m.d[a:a + n] = d[a:a + n]
        for a, c in upkeep(m) if upkeep else ():
            m.d[a:a + len(c)] = c
            mu.mem_write(o.dsa(a), bytes(c))
        for i in range(loop.NVIEW):
            t = m.w(f.W641E + 2 * i) if m.w(f.TYPE + 2 * i) else 0
            if t and m.w(w.BORN + 2 * i) == m.w(loop.STEPS) - 1 and t not in (0x2B, 0x2E):
                seen[t] = seen.get(t, 0) + 1
        events.clear()

    def event(mu, address, size, _):
        if b.r("ax"):
            at = b.r("ss") * 16 + b.r("bp") - 0x1C
            t, _, code = struct.unpack("<3H", mu.mem_read(at, 6))
            events.append((t, code))

    def flown(mu, address, size, _):
        x = s["m"]
        x.sw(f.SHIFTS, struct.unpack("<H", mu.mem_read(o.dsa(f.SHIFTS), 2))[0])
        w.chain.depth = 0
        if not frame or x.w(0x7D52) == 0:
            loop.keys(x, list(events))
        loop.step(x)
        if x.w(w.END) == 0:
            loop.image(x)
            lock.step(x)                                # (0xd584's lock : its count draws from 0x16aaa (A904), 0xb2c4)
            w.repair(x)
    for off, h in ((0x736D, begin), (0x659F, event), (0x738E, flown)) if frame else ((0x6658, begin), (0x659F, event), (0x667D, flown)):
        mu.hook_add(UC_HOOK_CODE, h, None, o.lin(off), o.lin(off))
    names = names or ["space"] * 5 + ["enter"] * 2 + ["left", "right", "up", "down", "w", "g", "+", "-", "f1", "f1", "f4"]
    t0 = b.ticks
    while s["n"] < nsteps and b.ticks < t0 + 8 * nsteps + 200 and b.done is None:
        if b.ticks % 17 == 0:
            b.press(rnd.choice(names), rnd.randint(4, 60))
        b.tick()
    b.scrn()[0].save(bench.ROOT / end)
    if os.environ.get("WHY"):
        g = f.Mem(b.dgroup(), TABLES)
        print("steps", s["n"], "ticks", b.ticks - t0, "done", b.done, "at", hex(b.r("cs") * 16 + b.r("ip")),
              {hex(a): g.w(a) for a in (0x7D52, 0x7D54, 0x441C, 0x5D8E, 0x7012, 0xB0, 0xB2, 0x8FCB)})
    print("objects born, by kind (641E) :", {hex(k): v for k, v in sorted(seen.items())}, "; end", f.Mem(b.dgroup(), TABLES).w(w.END))


def start():
    b = bench.Bench()
    b.play((test_flight.SCRIPT if test_flight.OTHER else bench.ROOT / f"tools-py/wc/scripts/mission1{'_ems' if b.ems else ''}.txt").read_text())
    o = Original(b)
    import radio
    radio.DSEG = o.ds >> 4                                  # (the segment of the far pointers to the texts : the bench's)
    if test_flight.OTHER:                                   # (the views of its first flight's cockpit : their windows, loop.cockpit)
        import start_state
        loop.WINDOWS = start_state.cockpit()[1]
    return o


def main():
    n, steps, seed = [int(sys.argv[k]) if len(sys.argv) > k else v for k, v in ((1, 100), (2, 300), (3, 1))]
    rnd = random.Random(seed)
    loop.flames_of = start_state.flame_tables()
    w.pilot = w.buoy = w.tail_turret = w.no_pilot           # (the AI is put out here : test_ai.py)
    wrong = 0
    for title, g, k in (("1) functions, random battles", functions, n), ("2) the player shoots", fight, steps)):
        if k:
            rep = Report()
            g(start(), k, rnd, rep, *([sys.argv[4]] if g is functions and len(sys.argv) > 4 else []))
            wrong += rep.show(title)
    print("total :", wrong, "gap(s)")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
