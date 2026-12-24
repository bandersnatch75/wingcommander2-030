#!/usr/bin/env python3
# Test of the functions of an object of src/flight.i (rotations 0x2b155, motion 0x2b1e0, actuator
# 0x2ceb6, setpoint 0x2d09b / 0x2d124, afterburner 0x2f80d) against the model (ia.py, flight.py),
# on states taken from real games of the bench (the four opponents, the player firing) :
#   test_objet68.py states [PER_OPPONENT] : capture -> build/data/states_real.npz (DGROUP)
#   test_objet68.py case [SEED] : cases -> build/data/volo.bin (states in 68000 order : never distributed)
#   test_objet68.py compare : emu/hd/VOLO.BIN (VOLO.PRG in Hatari) against the model.
# Variants : state or timer of the object forced (afterburner, states 3, 5, 6, 8) to cover the
# rare branches. Run by scripts/flight68_object.sh.
import random
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import ia
import state68
import test_flight

ROOT = Path(__file__).resolve().parents[2]
STATES = ROOT / "build/data/states_real.npz"
CASE = ROOT / "build/data/volo.bin"
OUTPUT_FILE = ROOT / "emu/hd/VOLO.BIN"
NO = 0x7FFF
NAMES = {1: "rotations", 2: "motion", 3: "actuator", 4: "setpoint", 5: "setpoint to",
        6: "afterburner", 7: "rotations, roll force", 8: "motion, C364 force"}
# areas compared (same as src/flight_o.s) : address, step per object, bytes
ZONES = [(0xA9C2, 12, 12), (0xCAE2, 12, 12), (0xAEB6, 12, 12), (0xB1B6, 12, 12), (0xB4B6, 12, 12),
         (0xCA56, 2, 2), (0xC68A, 2, 2), (0xBF42, 2, 2), (0xBD9A, 2, 2), (0xD1AC, 2, 2),
         (0xC6BE, 2, 2), (0xC378, 2, 2), (0xB8E2, 2, 2), (0xBE6C, 4, 4), (0xB9F6, 4, 4),
         (0xC458, 1, 1), (0x3BD0, 0, 4), (0x9152, 0, 4), (0xBB82, 0, 12), (0x3F4A, 0, 10)]
NAMES_ZONES = ["position", "speed", "right", "top", "front", "state", "timer", "pitch",
              "yaw", "roll", "aimed pitch", "aimed yaw", "aimed roll", "energie",
              "setpoint", "C458", "random", "sound afterburner", "acceleration player", "root"]
SIZE = sum(z[2] for z in ZONES)


def capture(by_opp):
    import bench
    import check_ia
    states = []
    for name, (x, y) in check_ia.ENEMIES.items():
        b = bench.Bench()
        b.play((bench.ROOT / "tools-py/wc/scripts/simulator.txt").read_text()
                .replace("click 72 45", "click %d %d" % (x, y)))
        rnd = random.Random(len(states) + 3)
        p0, t0, latest = b.step, b.ticks, None
        step_capture = sorted(rnd.sample(range(20, 600), by_opp))
        while step_capture and b.ticks < t0 + 8 * 700 and b.done is None:
            d = b.dgroup()
            if b.step - p0 >= step_capture[0] and latest != b.step:
                states.append(np.frombuffer(bytes(d), np.uint8))
                step_capture.pop(0)
                latest = b.step
            ex, ey, cx, cy = (struct.unpack_from("<h", d, a)[0]
                              for a in (ia.SCREEN_X + 2, 0xAD44 + 2, 0x3BE4, 0x3BE6))
            if ex != -0x7FFF and 0 <= ex + cx < 320 and 0 <= ey + cy < 200:
                b.mouse_state[0], b.mouse_state[1], b.mouse_state[2] = ex + cx, ey + cy, 1
            else:
                b.mouse_state[2] = 0
                if b.ticks % 20 == 0:
                    b.mouse_state[0], b.mouse_state[1] = rnd.randint(60, 260), rnd.randint(30, 170)
            if b.ticks % 41 == 0:
                b.press(rnd.choice(["up", "down", "left", "right", "+", "-", "tab"]),
                          rnd.randint(4, 30))
            b.tick()
        print(f"{name} : {len(states)} states")
    STATES.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(STATES, dgroup=np.array(states))


def word(d, a):
    return struct.unpack_from("<h", d, a)[0]


def list_case(states, rnd):
    lst = []
    for s, d in enumerate(states):
        d = bytes(d)
        for i in range(61):
            t = word(d, ia.TYPE + 2 * i)
            if t >= 8:
                lst.append((1, s, i, NO, NO, 0))
                lst.append((7, s, i, NO, NO, rnd.choice([1, -1, 5, -30, 30, rnd.randint(-30, 30)])))
            if t > 3:
                lst.append((2, s, i, NO, NO, 0))
            if i < 10 and t >= 11:
                if i:
                    lst.append((3, s, i, NO, NO, 0))
                    lst.append((3, s, i, 8, NO, 0))
                for e, mn in ((1, rnd.choice([1, 2, 5])), (3, rnd.choice([1, 4])), (5, NO),
                              (6, NO), (-1, NO)):
                    lst.append((2, s, i, e, mn, 0))
                lst.append((4, s, i, NO, NO, rnd.choice([256, -256, -2, rnd.randint(-5000, 5000)])))
                lst.append((5, s, i, NO, NO, rnd.choice([0, 0x500, rnd.randint(0, 0x3000)])))
                lst.append((6, s, i, rnd.choice([NO, -1, 1, 8]), NO, rnd.choice([2, 5, 8, 10, 40])))
                lst.append((8, s, i, rnd.choice([NO, 1, 3]), NO, rnd.choice([1, 0, 4])))
    return lst


def case(seed):
    states = np.load(STATES)["dgroup"]
    lst = list_case(states, random.Random(seed))
    data = bytearray(struct.pack(">H", len(states)))
    for d in states:
        data += state68.convert(bytes(d))
    data += struct.pack(">H", len(lst))
    for op, s, i, e, mn, a in lst:
        data += struct.pack(">5hi", op, s, i, e, mn, a)
    CASE.write_bytes(data)
    print(f"{len(states)} states, {len(lst)} case -> {CASE.relative_to(ROOT)}")


def model(d, op, i, e, mn, a):
    m = ia.Mem(d, test_flight.TABLES)
    if e != NO:
        m.so(ia.STATE, i, e)
    if mn != NO:
        m.so(ia.TIMER, i, mn)
    if op == 1:
        ia._rotations(m, i)
    elif op == 2:
        ia._motion(m, i)
    elif op == 3:
        ia._actuator(m, i)
    elif op == 4:
        ia.F_2d09b(m, i, a)
    elif op == 5:
        ia.F_2d124(m, i, a)
    elif op == 6:
        ia.F_2f80d(m, i, a & 0xFFFF)
    elif op == 7:
        m.so(0xD1AC, i, a)
        ia._rotations(m, i)
    elif op == 8:
        m.so(0xC364, i, a)
        ia._motion(m, i)
    image = state68.convert(bytes(m.d))
    output = bytearray()
    for addr, step, n in ZONES:
        output += image[addr + step * i:addr + step * i + n]
    return bytes(output)


def compare():
    states = np.load(STATES)["dgroup"]
    data = CASE.read_bytes()
    k = 2 + 0x10000 * len(states)
    n = struct.unpack_from(">H", data, k)[0]
    output = OUTPUT_FILE.read_bytes()
    if len(output) != 128 * n:
        print(f"VOLO.BIN : {len(output)} bytes, {128 * n} expected")
        return 1
    stats, examples = {}, []
    for c in range(n):
        op, s, i, e, mn, a = struct.unpack_from(">5hi", data, k + 2 + 14 * c)
        got = output[128 * c:128 * c + SIZE]
        att = model(bytes(states[s]), op, i, e, mn, a)
        key = (op, e != NO or mn != NO)
        st = stats.setdefault(key, [0, 0])
        st[0] += 1
        if got != att:
            st[1] += 1
            if len(examples) < 10:
                wrong, pos = [], 0
                for name, (_, _, t) in zip(NAMES_ZONES, ZONES):
                    if got[pos:pos + t] != att[pos:pos + t]:
                        wrong.append((name, got[pos:pos + t].hex(), att[pos:pos + t].hex()))
                    pos += t
                examples.append((NAMES[op], s, i, e, mn, a, wrong))
    for (op, force), (nb, f) in sorted(stats.items()):
        print(f"  {NAMES[op]:15s}{' (force)' if force else '':9s} {nb:6d} case, {f} gap(s)")
    for x in examples:
        print("  ex.", x)
    return 1 if examples else 0


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "states":
        capture(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    elif c == "case":
        case(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    else:
        sys.exit(compare())
