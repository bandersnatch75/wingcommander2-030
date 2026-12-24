#!/usr/bin/env python3
# Check of the Falcon's starting state (start_state.state_falcon, boundaries the Falcon's
# way : boundaries.py) against the original : the stage (TrainSim or campaign mission) then N
# turns (scripted inputs of test_ia68.py), played by the model from the state of the head recorded
# on the original (check_ia.py -p, STAGE=f.pkl ; leftovers of the previous game reset, boundaries
# recorded replayed) and from the Falcon's state ; at each turn, areas of the DGROUP that differ
# (expected : image pointers, display, areas of the interrupts and of the input module).
# Usage : falcon_control.py STAGE.pkl [TURNS [SEED]]
import pickle
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import start_state  # noqa: E402
import boundaries  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import test_ia68  # noqa: E402
import test_flight  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
# leftovers of the previous game (start_state, measures) : set to 0 by the Falcon (9F5A..A52A : the vectors of the
# views, computed at the original's start : start_state.view_vectors since 2026-10-31, kept out of this check)
HISTORY = [(0x9F5A, 0xA52B), (0xBB90, 0xBB98), (0x3F4A, 0x3F60)]


class MemOrig(ia.Mem):
    """Loop turns : sounds and displays without effect, scripted inputs."""
    loop = None

    def sound(self, *args):
        return 0 if self.loop is not None else super().sound(*args)

    def display(self, off, *args):
        return 0 if self.loop is not None else super().display(off, *args)

    def read_input(self, kind):
        if self.loop is None:
            return super().read_input(kind)
        return _script(self, kind)


class MemF(boundaries.Falcon, ia.Mem):
    loop = None

    def display(self, off, *args):
        return 0 if self.loop is not None else super().display(off, *args)

    def read_input(self, kind):
        if self.loop is None:
            return super().read_input(kind)
        return _script(self, kind)


def _script(m, kind):
    if kind in ("d8d", "cursor"):
        return 0, None
    if not m.loop or m.loop[0][0] != kind:
        raise ia.NotModelled("input %s (script)" % kind)
    _, v, ev = m.loop.pop(0)
    return v, ev


def play(m, stage, turns, seed):
    if len(stage) > 5:
        mission.F_mission(m, *stage[5])
    else:
        mission.F_stage_trainsim(m)
    states = [bytes(m.d)]
    for keyboard, peek, ets, evs in test_ia68.script_inputs(random.Random(seed), turns):
        m.loop = [("keyboard", keyboard, None), ("peek", peek[0], peek)] + [
            ("state", e, None) for e in ets] + [("poll", e[0], e) for e in evs]
        over = ia.loop_turn(m)
        states.append(bytes(m.d))
        if over:
            break
    return states


def zones(adrs):
    out = []
    for x in sorted(adrs):
        if out and x <= out[-1][1] + 2:
            out[-1][1] = x
        else:
            out.append([x, x])
    return out


def main():
    f = sys.argv[1]
    turns = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    stage = pickle.load(open(f, "rb"))
    before = bytearray(stage[0])
    for d, over in HISTORY:
        before[d:over] = bytes(over - d)
    mo = MemOrig(bytes(before), test_flight.TABLES)
    mo.sounds, mo.displays, mo.inputs = iter(stage[2]), iter(stage[3]), iter(stage[4])
    ref = play(mo, stage, turns, seed)
    exe = (ROOT / "orig/gog/WC.EXE").read_bytes()
    opp = None if len(stage) > 5 else struct_word(stage[0], 0x3079)
    seeds = [bytes(stage[0][a:a + n]) for a, n in start_state.SEEDS]
    mf = MemF(start_state.state_falcon(exe, opp, seeds), test_flight.TABLES)
    mf.departure = bytes(mf.d)
    fal = play(mf, stage, turns, seed)
    print(f"{len(ref)} states (original), {len(fal)} (Falcon)")
    # bytes written by one side or the other (changed during the stage or the turns)
    import numpy as np
    r = np.frombuffer(b"".join(ref), np.uint8).reshape(len(ref), -1)[:, :0xF000]
    fa = np.frombuffer(b"".join(fal), np.uint8).reshape(len(fal), -1)[:, :0xF000]
    written = ((r != r[0]).any(0) | (fa != fa[0]).any(0)
              | (r[0] != np.frombuffer(bytes(before), np.uint8)[:0xF000])
              | (fa[0] != np.frombuffer(mf.departure, np.uint8)[:0xF000]))
    print(f"{int(written.sum())} bytes written")
    views = {}
    for k, (a, b) in enumerate(zip(ref, fal)):
        for z in zones([x for x in np.nonzero(written)[0] if a[x] != b[x]]):
            views.setdefault(tuple(z), []).append(k)
    for (d, over), ks in sorted(views.items()):
        print(f"  {d:04x}-{over:04x} : {len(ks)} states, from {ks[0]} to {ks[-1]}")


def struct_word(d, a):
    return int.from_bytes(d[a:a + 2], "little", signed=True)


if __name__ == "__main__":
    main()
