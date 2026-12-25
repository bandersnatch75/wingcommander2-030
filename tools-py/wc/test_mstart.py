#!/usr/bin/env python3
# The model of a mission's start (mstart.setup) against the original : from the data segment at the entry of 0x30ba5 to the
# first round of 0x728d's loop (mstart.py capture : build/campaign/data/SSM/start.npz), the 48 missions. The stack under the loop's
# (FC00 to its SP) and the far pointers the model fakes (mission.unfake) aside. Usage : test_mstart.py [SSM...] (DEBUG=1 : the gaps'
# addresses ; SHOW=n : n gaps shown per mission ; ALL=1 : every byte, else only those the flight reads : RELEVANT). The start :
# mstart.game_state (WC2.EXE, the mission, the gameflow's 32 words and the random generator taken from the bench, "Origin" as
# the bench) ; PRE=1 : the bench's own data segment instead.
import os
import struct
import sys
import traceback
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import flight as f
import mission
import mstart


def regions(idx, gap=8):
    out = []
    for x in idx:
        if out and x <= out[-1][1] + gap:
            out[-1][1] = x
        else:
            out.append([x, x])
    return out


def relevant():
    """What the flight reads : the bytes the model's flight read before writing them in the 48 missions (mstart.py inputs), and
    the fields of state68's map (the 68030's)."""
    import state68
    r = np.zeros(0x10000, bool)
    for n in [f"{s:02d}{m}" for s in range(1, 13) for m in range(4)]:
        p = mstart.ROOT / "build/campaign/data" / n / "inputs.npy"           # (WC2's, also for SO1)
        if p.exists():
            r |= np.load(p)
    for a, n, size in state68.MAP:
        r[a:a + n * size] = True
    return r


RELEVANT = relevant()
TIME = slice(0xD130, 0xD134)                            # the 60 Hz clock : how long the original took to load (any value will do)


def unfake(got, mine):
    """mission.unfake, and "there" in the place of the pointers faked by mstart.ptr."""
    got, mine = mission.unfake(got, mine)
    for a in mstart.FAKED:
        for d in (got, mine):
            d[a:a + 4] = b"\1\0\0\0" if any(d[a:a + 4]) else bytes(4)
    for a in mstart.NEAR_FAKED:
        for d in (got, mine):
            d[a:a + 2] = b"\1\0" if any(d[a:a + 2]) else bytes(2)
    return got, mine


EXE = (mstart.ROOT / "orig/gog" / mstart.NAME).read_bytes()


def case(name):
    z = mstart.load(name)
    pre, want = (mstart.dgroup(z[k], z["base"]) for k in ("pre", "loop"))
    if mstart.SO1:                                      # (SO1's data segment in WC2's layout ; its far pointers' segment : the bench's)
        import somap
        import bench
        seg = int(z["base"]) + bench.DGROUP
        pre, want = (np.frombuffer(somap.to_wc2(x.tobytes(), mstart.ROOT / "orig/gog" / mstart.NAME, seg), np.uint8) for x in (pre, want))
    if os.environ.get("PRE"):
        m = mstart.Mem(pre.tobytes())
    else:
        p = pre.tobytes()
        seg = (int.from_bytes(p[0x27E8:0x27EA], "little") - int.from_bytes(mstart.exe_dgroup(EXE)[0x27E8:][:2], "little")) & 0xFFFF
        m = mstart.game_state(EXE, *struct.unpack_from("<HH", p, 0x467F), mstart.gameflow_of(p),
                              struct.unpack_from("<I", p, f.RANDOM3)[0], seg, origin=True)
    mstart.FAKED.clear()
    mstart.NEAR_FAKED.clear()
    try:
        mstart.setup(m)
    except mission.NotModelled as e:
        return name, f"not modelled : {e}", []
    except Exception:
        return name, traceback.format_exc(), []
    got, mine = unfake(bytes(mstart.gameflow_moved(bytearray(want.tobytes()), m.d)), bytes(m.d))
    got, mine = np.frombuffer(got, np.uint8), np.frombuffer(mine, np.uint8)
    sp = int(z["loop_regs"][mstart.REGS.index("sp")])
    gap = got != mine
    gap[0xFC00:sp] = False
    gap[TIME] = False
    if os.environ.get("ALL") is None:
        gap &= RELEVANT
    idx = np.nonzero(gap)[0]
    return name, len(idx), [(a, b, int(gap[a:b + 1].sum())) for a, b in regions(idx)]


def main():
    names = sys.argv[1:] or mstart.ALL
    total, show = {}, int(os.environ.get("SHOW", 12))
    for n in names:
        name, r, gaps = case(n)
        if isinstance(r, str):
            print(name, r)
            continue
        print(name, r, " ".join(f"{a:04x}-{b:04x}:{k}" for a, b, k in gaps[:show]) if r else "")
        for a, b, k in gaps:
            total[a] = total.get(a, 0) + 1
    print(sum(1 for n in names) , "missions")


if __name__ == "__main__":
    main()
