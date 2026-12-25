#!/usr/bin/env python3
# The mission's start on the 68030 (src/mstart.i, FLIGHT : no Mssm.DAT) against the model (mstart.game_state, setup) : FLIGHT.DAT's
# BASE (mstart.base in the 68000's order : state68.convert) and START (what the start reads from the player's files, each part made
# for its place in the state : its words and longs in the 68000's order) ; the test : scripts/mstart68_test.sh.
#   mstart68.py case [STAGE] [SSM...] : C:\MSTART.IN (per mission : series, mission, the gameflow's 32 words as CAMP keeps them (the
#   PC's order), the seed) ; compare : C:\MSTART.OUT (the state after each, 64 KB) against the model stopped at the same stage.
# Data of the player's copy : never distributed.
import json
import os
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1]))
import mission as ms
import mstart
import state68

ROOT = Path(__file__).resolve().parents[2]
EXE = (ROOT / "orig/gog/WC2.EXE").read_bytes()
EXES = (EXE, (ROOT / "orig/gog/SO1.EXE").read_bytes(), (ROOT / "orig/gog/SO2.EXE").read_bytes())   # (by campaign : FLIGHT.DAT's BASE, START ; BASE1,
                                                                                                  #  START1 ; BASE2, START2)
HD = ROOT / "build/campaign/hd"
IN, OUT, CASES = HD / "MSTART.IN", HD / "MSTART.OUT", ROOT / "build/campaign/mstart68.json"


def at_place(b, at):
    """Bytes b as they are in the 68030's state at address at."""
    d = bytearray(0x10000)
    d[at:at + len(b)] = b
    return state68.convert(bytes(d))[at:at + len(b)]


def records(b, size, at):
    """A block of records of size bytes, each made for address at."""
    return b"".join(at_place(b[o:o + size], at) for o in range(0, len(b) - size + 1, size))


def start_piece(campaign=0):
    """START : longs, the offsets of its parts (from START), then the parts : MODULE.nnn's 7 blocks (mstart.MODULE : records made for
    their places), DIFFLEVL.000 block 0 (at 4340), the sizes of OBJECTS.VGA's blocks (longs), no_pilot, cockpits, flight_patch, the screens' font, flame_dir."""
    m = mstart.base(EXES[campaign])
    name = "module." + ms.number(m.w(0xC9AE), 3)
    parts = [records(ms.block(name, k), size, at) for k, (size, at, _) in enumerate(mstart.MODULE)]
    parts.append(at_place(ms.block("difflevl.000", 0)[:0x67], 0x4340))
    from container import blocks
    n = len(blocks((ms.GAMEDAT / "OBJECTS.VGA").read_bytes()))
    parts.append(struct.pack(f">{n}I", *(len(ms.block("objects.vga", k)) for k in range(n))))
    parts.append(no_pilot())
    parts.append(cockpits())
    parts.append(flight_patch())
    f2 = ms.block("fonts.fnt", 2)                       # (the screens' font : its height, its widths)
    parts.append(bytes([f2[1], f2[0]]) + f2[4:4 + 256])
    parts.append(flame_dir())
    out, head = b"", []
    for p in parts:
        head.append(4 * len(parts) + len(out))
        out += p + bytes(len(p) & 1)
    return struct.pack(f">{len(head)}I", *head) + out


NP_FROM, NP_SIZE = 2, 62                                # (the bytes rearranged : from pilot -1's record - 2, a long across)


def no_pilot():
    """NP_SIZE bytes : pilot -1's record (7592 : no player's pilot, C1B4 = -1 : mission 073) as a pilot's record would be in the 68030's
    order (and the 2 bytes in front of it as the PC's), byte j from byte perm[j] of the state's own order there (src/mstart.i ms_player)."""
    at = ms.pilot_rec(-1) - NP_FROM

    def order(a, n):                                    # (the 68030's byte o of n at a : the PC's byte a + order[o])
        d = bytearray(0x10000)
        d[a - 4:a + n + 4] = bytes(range(1, n + 9))
        return [x - 5 for x in state68.convert(bytes(d))[a:a + n]]
    mine = order(at, NP_SIZE)
    assert sorted(mine) == list(range(NP_SIZE))
    pil = list(range(NP_FROM)) + [NP_FROM + x for x in order(0x75CE, 60)]
    return bytes(mine.index(pil[j]) for j in range(NP_SIZE))


COCKPITS = 42                                           # (PCSHIP.V00 to V41 : V15, Special Operations 1's ; V41, SO2's)
CP_SIZE = 20 * 4


def cockpits():
    """Per PCSHIP.Vnn (nn < COCKPITS ; none : zeros), 20 longs : the offset (from this part) and size of block 0Dh made for 754, of
    blocks 0Fh to 12h made for 9024 (the missiles' screen), the largest of blocks 4 to 7, the blocks that are empty (a bit each, 0 to
    31), per view 0 to 3 its window's width and height, left and top (words) ; then the blocks."""
    head, body = [0] * (20 * COCKPITS), b""
    base = 4 * len(head)
    for nn in range(COCKPITS):
        name = f"pcship.v{nn:02d}"
        if not (ms.GAMEDAT / name.upper()).exists():
            continue
        from container import blocks
        n = len(blocks((ms.GAMEDAT / name.upper()).read_bytes()))
        h = head[20 * nn:20 * nn + 20]
        for j, (k, at) in enumerate(((0xD, 0x754), (0xF, 0x9024), (0x10, 0x9024), (0x11, 0x9024), (0x12, 0x9024))):
            if k < n and ms.block(name, k):
                b = at_place(ms.block(name, k), at)
                h[2 * j], h[2 * j + 1] = base + len(body), len(b)
                body += b + bytes(len(b) & 1)
        h[10] = max(len(ms.block(name, k)) for k in range(4, 8))
        h[11] = sum(1 << k for k in range(min(n, 32)) if not ms.block(name, k))
        for v in range(4):                              # (0x1018e : the views' windows : width, height, left, top)
            b = ms.block(name, 4 + v)
            at = int.from_bytes(b[2:4], "little")
            wd, ht, left, top = (int.from_bytes(b[at + 2 * k:at + 2 * k + 2], "little") for k in range(4))
            h[12 + 2 * v], h[13 + 2 * v] = wd << 16 | ht, (left & 0xFFFF) << 16 | top & 0xFFFF
        head[20 * nn:20 * nn + 20] = h
    return struct.pack(f">{len(head)}I", *head) + body


def flight_patch():
    """What make_fly.state_of writes into the start's state (the images there, expanded memory) : (address, byte) pairs (words), then -1."""
    import make_fly
    import flight as fl
    zero = fl.Mem(bytes(0x10000), None)
    got = make_fly.state_of(zero)
    ff = make_fly.state_of(fl.Mem(b"\xff" * 0x10000, None))
    w = sorted(a for a in range(0x10000) if got[a] != 0 or ff[a] != 0xFF)
    assert all(got[a] == ff[a] for a in w)
    return b"".join(struct.pack(">HH", a, got[a]) for a in w) + struct.pack(">h", -1)


def flame_entries():
    """Every table of engine flames a class may point to (its +2Eh), from the files (the installer : the same, src/install.i in_flames) :
    each fighter's file (5 blocks) block 2, each big ship's block 40 (if any), each MISSILE.Vnn's block 2 (if any) : sorted
    [(fake pointer, its words)]."""
    from container import blocks
    seen = []
    for p in sorted(ms.GAMEDAT.glob("SHIP.V[0-9][0-9]")) + sorted(ms.GAMEDAT.glob("MISSILE.V[0-9][0-9]")):
        bl = blocks(p.read_bytes())
        k = 2 if p.name.startswith("MISSILE") or len(bl) == 5 else 40
        if k < len(bl) and len(bl[k][3]):
            seen.append(ms.fake(p.name, k))
    out = []
    for v in sorted(seen):
        name, k = ms.unfake_name(v)
        b = ms.block(name, k)
        out.append((v, [int.from_bytes(b[a:a + 2], "little", signed=True) for a in range(0, len(b) - 1, 2)]))
    return out


def flame_dir():
    """The flames' directory : a word, the count ; per table its fake pointer and its offset (longs, from the part's start) ; the tables
    (words). The 68030 (ms_tables) builds flames_data from it."""
    e = flame_entries()
    head, body = b"", b""
    for v, t in e:
        head += struct.pack(">II", v, 2 + 8 * len(e) + len(body))
        body += struct.pack(f">{len(t)}h", *t)
    return struct.pack(">H", len(e)) + head + body


def base_piece(campaign=0):
    return state68.convert(bytes(mstart.base(EXES[campaign]).d))


def inputs(name):
    """The model's inputs of mission SSM (mstate.model's : the bench's gameflow words and seed)."""
    z = mstart.load(name)
    p = mstart.dgroup(z["pre"], z["base"]).tobytes()
    if mstart.SO1:                                      # (SO1's segment in WC2's layout)
        import somap
        import bench
        p = somap.to_wc2(p, ROOT / "orig/gog" / mstart.NAME, int(z["base"]) + bench.DGROUP)
    return struct.unpack_from("<HH", p, 0x467F) + (mstart.gameflow_of(p), struct.unpack_from("<I", p, 0xA904)[0])


def model(name, stage):
    series, mission, gameflow, seed = inputs(name)
    m = mstart.game_state(EXES[mstart.SO], series, mission, gameflow, seed)     # (BENCH_EXE=SO1.EXE : its missions, FLIGHT -DFL_CAMPAIGN=1)
    mstart.FAKED.clear()
    mstart.NEAR_FAKED.clear()
    mstart.STAGE = stage
    try:
        mstart.setup(m)
    finally:
        mstart.STAGE = None
    if stage == 100:                                    # (FLIGHT's : make_fly.state_of, Mssm.DAT's STATE)
        import make_fly
        import flight as fl
        return make_fly.state_of(fl.Mem(bytes(m.d), None))
    return state68.convert(bytes(m.d))


TB_SIZE = 96 + 128 + 256 + 70 + 16                      # (ms_tables : KINDS, SHIPS, CLASSES, OBJECTS, POINTS)
TB_OUT = TB_SIZE + 2 * 112                              # (and per flames_data's long, the directory's entry, -1 : none)


def tables_gaps(name, tb):
    """The 68030's tables (ms_tables) against Mssm.DAT's pieces (make_flight.py) : the offsets that differ (TB_SIZE + 2k : flames k)."""
    import make_fly as mf
    d = (ROOT / f"build/campaign/ref/M{name}.DAT").read_bytes()
    at = dict(zip(mf.MISSION_PIECES, struct.unpack_from(f">{len(mf.MISSION_PIECES)}I", d, 8)))
    want = d[at["KINDS"]:][:96] + d[at["SHIPS"]:][:128] + d[at["CLASSES"]:][:256] + d[at["OBJECTS"]:][:70] + d[at["POINTS"]:][:16]
    gaps = [a for a in range(TB_SIZE) if tb[a] != want[a]]
    fl, e = d[at["FLAMES"]:], flame_entries()
    for k in range(112):
        o = struct.unpack_from(">I", fl, 4 * k)[0]
        i = struct.unpack_from(">h", tb, TB_SIZE + 2 * k)[0]
        if (o == 0) != (i < 0):
            gaps.append(TB_SIZE + 2 * k)
        elif o:
            t = e[i][1]
            if list(struct.unpack_from(f">{len(t)}h", fl, o)) != t:
                gaps.append(TB_SIZE + 2 * k)
    return gaps


def inputs_include(names=None):
    """build/data/camp_inputs.i : per mission the bench's gameflow words (as CAMP keeps them) and seed, for FLIGHT run alone by the tests
    (-DCAMP_MISSION : flycamp.i camp_mstart) ; -1 at the end."""
    out = ["; camp_inputs.i - generated by tools-py/wc/mstart68.py (the bench's : data of the copy, tests only)"]
    for n in names or mstart.ALL:
        series, mission, gameflow, seed = inputs(n)
        out.append(f"\tdc.w\t${series << 8 | mission:04x}")
        out.append("\tdc.b\t" + ",".join(f"${b:02x}" for b in gameflow))
        out.append(f"\tdc.l\t${seed:08x}")
    out.append("\tdc.w\t-1")
    (ROOT / "build/data/camp_inputs.i").write_text("\n".join(out) + "\n")


def case(stage, names):
    out = b""
    for n in names:
        series, mission, gameflow, seed = inputs(n)
        out += struct.pack(">HH", series, mission) + gameflow + struct.pack(">I", seed)
    IN.write_bytes(struct.pack(">HH", len(names), stage) + out)
    CASES.write_text(json.dumps({"stage": stage, "names": names}))


def compare():
    c = json.loads(CASES.read_text())
    got = OUT.read_bytes() if OUT.exists() else b""
    bad = 0
    for k, n in enumerate(c["names"]):
        mine = got[0x10000 * k:0x10000 * (k + 1)] if c["stage"] != 100 else got[(0x10000 + TB_OUT) * k:][:0x10000]
        if len(mine) < 0x10000:
            print(f"{n} : no state from the 68030")
            bad += 1
            continue
        want = model(n, c["stage"])
        gaps = [a for a in range(0x10000) if mine[a] != want[a]]
        if c["stage"] == 100:
            tb = got[(0x10000 + TB_OUT) * k + 0x10000:][:TB_OUT]
            gaps += [0x10000 + g for g in tables_gaps(n, tb)]
        if gaps:
            bad += 1
            show = " ".join(f"{a:04x}:{mine[a]:02x}/{want[a]:02x}" for a in gaps[:int(os.environ.get("SHOW", 12))])
            print(f"{n} : {len(gaps)} bytes differ (68030/model) {show}")
    print(f"stage {c['stage']} : {len(c['names'])} missions, {bad} with gaps")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "inputs":
        inputs_include(a[1:])
    elif a and a[0] == "case":
        st = int(a[1]) if len(a) > 1 else 100
        case(st, a[2:] or mstart.ALL)
    elif a and a[0] == "compare":
        sys.exit(1 if compare() else 0)
    else:
        print(__doc__ or "mstart68.py case [STAGE] [SSM...] | compare")
