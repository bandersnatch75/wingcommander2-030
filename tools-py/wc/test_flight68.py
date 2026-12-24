#!/usr/bin/env python3
# Test of src/flight.i and src/controls.i (68030) against the Python model (flight.py) :
#   test_flight68.py case [N [SEED]] : N random cases per operation -> build/data/volt.bin (tables of the player's WC2.EXE :
#     never distributed)
#   test_flight68.py compare : reads emu/hd/VOLT.BIN (written by VOLT.PRG in Hatari) : d0 and the fields of the object case
#     by case, then the WHOLE state (64 KB) after the last case (a stray write would show there).
# The cases follow one another in the same state, like a game. Run by scripts/flight68_test.sh.
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import flight as f
import state68

ROOT = Path(__file__).resolve().parents[2]
CASE, OUTPUT = ROOT / "build/data/volt.bin", ROOT / "emu/hd/VOLT.BIN"
TABLES = f.Tables.from_exe((ROOT / "orig/gog/WC2.EXE").read_bytes())
A, B, C = 0xF000, 0xF00C, 0xF018                    # work vectors
SHIPS = list(range(15, 33))                         # classes with random records
EXTRA = ((A, 9, 4),)
# fields of a case : (address, bytes from an object to the next, number, size)
FIELDS = ([(A, 0, 9, 4)] + [(v, 12, 3, 4) for v in state68.VECTORS]
          + [(a, 2, 1, 2) for a in state68.WORDS_OBJ + state68.WORDS_SHIPS]
          + [(f.SETPOINT, 4, 1, 4), (f.FUEL, 4, 1, 4), (f.CLASS, 1, 1, 1), (f.DRAW, 1, 1, 1), (f.KEY, 0, 2, 1),
             (f.DAMAGE, 0, 1, 1)]
          + [(a, 0, n, s) for a, n, s in state68.GLOBALS if a not in (0x4338, 0xEE, 0xFA)] + [(f.SIDE, 0, 1, 2)])
NBYTES = sum(n * s for _, _, n, s in FIELDS)


def nothing(m, i, a):
    return 0


def call(g):
    def h(m, i, a):
        g(m, i, a)
        return 0
    return h


def rotate(yaw):
    def h(m, i, a):
        u, v = f.rotate(m.t, a, m.vec(A), m.vec(B), yaw)
        m.svec(A, u)
        m.svec(B, v)
        return 0
    return h


def normalise(m, i, a):
    n = m.t.length(m.vec(A))
    m.svec(A, f.normalise(m.t, m.vec(A)))
    return 1 if n else 0


OPS = [("nothing", nothing),
       ("fmul", lambda m, i, a: f.fmul(m.l(A), m.l(B))),
       ("fdiv", lambda m, i, a: f.fdiv(m.l(A), m.l(B) or 1)),
       ("length", lambda m, i, a: m.t.length(m.vec(A))),
       ("dot", lambda m, i, a: f.dot(m.vec(A), m.vec(B))),
       ("cross", call(lambda m, i, a: m.svec(C, f.cross(m.vec(A), m.vec(B))))),
       ("normalise", normalise),
       ("cosine", lambda m, i, a: m.t.cos(a)),
       ("sine", lambda m, i, a: m.t.sin(a)),
       ("rotate, pitch / roll", rotate(False)),
       ("rotate, yaw", rotate(True)),
       ("random", lambda m, i, a: m.random(a)),
       ("rotations", call(lambda m, i, a: f.rotations(m, i))),
       ("motion", call(lambda m, i, a: f.motion(m, i))),
       ("actuator of the AI", call(lambda m, i, a: f.actuator(m, i))),
       ("setpoint + delta", call(lambda m, i, a: f.change_setpoint(m, i, a))),
       ("setpoint towards", call(lambda m, i, a: f.setpoint_towards(m, i, a))),
       ("afterburner", call(lambda m, i, a: f.afterburner(m, i, a))),
       ("state", call(lambda m, i, a: f.set_state(m, i, a))),
       ("speed max", lambda m, i, a: f.speed_max(m, i)),
       ("acceleration", lambda m, i, a: f.acceleration(m, i)),
       ("rotations of the player", call(lambda m, i, a: f.rotations_player(m))),
       ("stick on the keyboard", call(lambda m, i, a: f.stick_keyboard(m))),
       ("throttle", call(lambda m, i, a: f.throttle(m, a))),
       ("afterburner key", call(lambda m, i, a: f.afterburner_key(m))),
       ("mouse", call(lambda m, i, a: f.mouse(m, a, m.l(A), m.l(B))))]
ARGS = {"cosine": lambda r: r.randint(-360, 359), "sine": lambda r: r.randint(-360, 359),
        "rotate, pitch / roll": lambda r: r.randint(-359, 359), "rotate, yaw": lambda r: r.randint(-359, 359),
        "random": lambda r: r.choice([0, 1, 2, 99, 100, 7000, 0xFFFF, r.randint(0, 0xFFFF)]),
        "setpoint + delta": lambda r: r.choice([0, 256, -256, r.randint(-2**17, 2**17)]),
        "setpoint towards": lambda r: r.choice([0, r.randint(-2**17, 2**17)]),
        "afterburner": lambda r: r.randint(1, 10), "state": lambda r: r.randint(-1, 9),
        "throttle": lambda r: r.randint(-4, 4), "mouse": lambda r: r.randint(0, 3)}


def fields(m, i):
    """Fields of object i, in 68000 order."""
    out = b""
    for a, step, n, size in FIELDS:
        a += step * i
        out += b"".join(bytes(m.d[k:k + size])[::-1] for k in range(a, a + n * size, size))
    return out


def start(rnd):
    m = f.Mem(TABLES.d, TABLES)
    for c in SHIPS:
        r = f.CLASSES + f.RECORD * c
        m.sw(r + f.C_SPEED, rnd.randint(20, 500))
        m.sl(r + f.C_ACC, rnd.randint(100, 8000))
        for o in (f.C_YAW, f.C_PITCH, f.C_ROLL):
            m.sw(r + o, rnd.randint(0, 20))
    m.sw(0xA328, 0xD0F0)
    for k, v in enumerate((0, 0, 319, rnd.randint(130, 199))):
        m.sw(0xBD38 + 2 * k, v)
    return m


def cases(n, seed):
    """Same sequence for 'case' and 'compare' : yields (operation, i, argument, state before) ; the caller runs it."""
    from test_flight_shake import shake
    rnd = random.Random(seed)
    m = start(rnd)
    yield m
    order = [op for op in range(1, len(OPS)) for _ in range(n)]
    rnd.shuffle(order)
    for op in order:
        name = OPS[op][0]
        player = name in ("rotations of the player", "stick on the keyboard", "throttle", "afterburner key", "mouse")
        i = 0 if player or rnd.random() < 0.2 else rnd.randint(1, 9)
        shake(m, i, rnd, SHIPS)
        k = rnd.choice([300, 70000, 2**20, 2**24] + ([2**31 - 1] if name in ("fmul", "fdiv", "length") else []))
        for at in (A, B, C):
            m.svec(at, [rnd.choice([0, 1, -1, 256, -k]) if rnd.random() < 0.05 else rnd.randint(-k, k) for _ in range(3)])
        if name == "mouse":
            m.sl(A, rnd.randint(0, 319))
            m.sl(B, rnd.randint(0, 199))
            m.sw(0xEC, rnd.randint(0, 1))
        if name == "fdiv" and m.l(B) == 0:
            m.sl(B, 1)
        m.sw(f.CURSOR_USED, rnd.randint(0, 1))
        a = ARGS.get(name, lambda r: 0)(rnd)
        yield op, i, a


def image(m):
    return state68.convert(m.d, state68.MAP + EXTRA)


def case(n, seed):
    g = cases(n, seed)
    m = next(g)
    data = [image(m), struct.pack(">HH", len(FIELDS), NBYTES)]
    data += [struct.pack(">HHH", a, step, k * s) for a, step, k, s in FIELDS]
    body, count = [], 0
    for op, i, a in g:
        body.append(struct.pack(">HHI", op, i, a & f.M) + fields(m, i))
        OPS[op][1](m, i, a)
        count += 1
    CASE.parent.mkdir(parents=True, exist_ok=True)
    CASE.write_bytes(b"".join(data) + struct.pack(">I", count) + b"".join(body))
    (CASE.parent / "volt.txt").write_text(f"{n} {seed}")
    print(f"{count} cases, {NBYTES} bytes of fields each -> {CASE.relative_to(ROOT)} ({CASE.stat().st_size} bytes)")


def compare():
    n, seed = map(int, (CASE.parent / "volt.txt").read_text().split())
    out = OUTPUT.read_bytes() if OUTPUT.exists() else b""
    g = cases(n, seed)
    m = next(g)
    size = 4 + NBYTES
    total = n * (len(OPS) - 1)
    if len(out) != total * size + 0x10000 + 12:
        print(f"VOLT.BIN : {len(out)} bytes, {total * size + 0x10000 + 12} expected")
        return 1
    stats, wrong = {}, 0
    for k, (op, i, a) in enumerate(g):
        r = OPS[op][1](m, i, a)
        got, want = out[k * size:(k + 1) * size], struct.pack(">I", r & f.M) + fields(m, i)
        s = stats.setdefault(op, [0, 0, None])
        s[0] += 1
        if got != want:
            s[1] += 1
            if s[2] is None:
                at, bad = 4, [] if got[:4] == want[:4] else [("d0", got[:4].hex(), want[:4].hex())]
                for ad, step, c, sz in FIELDS:
                    if got[at:at + c * sz] != want[at:at + c * sz]:
                        bad.append((f"{ad:04x}", got[at:at + c * sz].hex(), want[at:at + c * sz].hex()))
                    at += c * sz
                s[2] = (i, a, bad[:4])
    for op, (c, w, ex) in sorted(stats.items()):
        wrong += w
        print(f"  {OPS[op][0]:26s} {c:6d} cases, {w} gap(s)" + (f"\n     ex. (object, argument, [field, 68030, model]) {ex}" if ex else ""))
    final = out[total * size:total * size + 0x10000]
    stray = [k for k in range(0x10000) if final[k] != image(m)[k]] if final != image(m) else []
    print(f"  whole state after {total} cases : {len(stray)} byte(s) different", [f"{k:04x}" for k in stray[:12]])
    steps, ticks, objs = struct.unpack(">3I", out[-12:])
    print(f"  time : {steps} steps of {objs} ships (rotations on 3 axes, motion, actuator) + 60 objects (motion) : "
          f"{ticks * 5 / steps:.1f} ms per step")
    return 1 if wrong or stray else 0


if __name__ == "__main__":
    if sys.argv[1] == "case":
        case(int(sys.argv[2]) if len(sys.argv) > 2 else 400, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    else:
        sys.exit(compare())
