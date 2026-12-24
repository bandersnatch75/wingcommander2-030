#!/usr/bin/env python3
# A mission's start made by the model, not the bench (docs/decisions.md 2026-12-23) : what start_state.py gives make_fly.py
# (state, palette, image pointers, cockpit, flames), from WC2.EXE, the player's files and the mission (mstart.game_state, setup).
# start_state.use("xSSM") : its files written once (build/campaign/data/SSM/xSSM.*) ; make_fly.py FOLDER xSSM : the flight's data from it. The gameflow's 32 words and the random generator : the bench's
# (mstart.py capture), as the check needs them ; FLIGHT takes the gameflow's words from CAMP.
import os
import struct
import sys
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import mission as ms
import mstart
import start_state

ROOT = Path(__file__).resolve().parents[2]
EXE = (ROOT / "orig/gog/WC2.EXE").read_bytes()
SKIP_OFFSET = 0x772E                                    # (".wNN" : a big ship's images, read as needed : by its class)


@lru_cache(None)
def model(name):
    """The data segment at the first round of the flight's loop (0x7343) of mission SSM, made by the model."""
    z = mstart.load(name)
    p = mstart.dgroup(z["pre"], z["base"]).tobytes()
    m = mstart.game_state(EXE, *struct.unpack_from("<HH", p, 0x467F), p[mstart.GAMEFLOW:mstart.GAMEFLOW + 64],
                          struct.unpack_from("<I", p, 0xA904)[0])
    mstart.FAKED.clear()
    mstart.NEAR_FAKED.clear()
    mstart.setup(m)
    return m


def state(name):
    m = model(name)
    if os.environ.get("MSTATE_BENCH"):                  # (a check : the bench's own state at 0x7343, the model's pointers kept)
        z = mstart.load(name)
        d = bytearray(mstart.dgroup(z["loop"], z["base"]).tobytes())
        for a in set(mstart.FAKED) | set(ms.pointers()) | {0xB468, 0xB41A, 0xBD66, 0xBD7A, 0xB3C2}:
            d[a:a + 4] = m.d[a:a + 4]
        return bytes(d)
    return bytes(m.d)


def palette(name):
    """The 256 colours of the flight (6 bits) : BRIEF.PAL block 0 (0x3b040, 8 bits per component : 0x12c13 / 4), colour 248 the lights'
    flash out (0x39af0 : B420)."""
    m = model(name)
    b = bytearray(x >> 2 for x in ms.block("brief.pal", 0))
    b[3 * 248:3 * 249] = m.d[0xB420:0xB423]
    return bytes(b)


def palette16(name):
    return start_state.rgb565(palette(name))


def cockpit(name):
    """File of the cockpit (PCSHIP.Vnn of the player's class), windows of its views (start_state.cockpit's)."""
    from container import blocks
    m = model(name)
    ship = f"PCSHIP.V{m.w(0x14BC + 243 * m.b(0x4B3C) + 0x16):02d}"
    out = []
    for _, _, _, b, *_ in blocks((ROOT / "orig/gog/GAMEDAT" / ship).read_bytes())[4:8]:
        at = int.from_bytes(b[2:4], "little")
        out.append(tuple(int.from_bytes(b[at + 2 * k:at + 2 * k + 2], "little") for k in range(4)))
    return ship, out


def images(name):
    """start_state.images() from the model's fake far pointers (mission.fake : file and block), and the points skipped / out of the
    system (0xa37f, 0x93a1)."""
    import navmap
    m = model(name)
    d = bytes(m.d)
    classes = sorted({d[0x4B3C + i] for i in range(10) if struct.unpack_from("<h", d, 0x64AA + 2 * i)[0] >= 12})
    out = {}
    for n, a in ([("scenery", 0xB468), ("gauges", 0xB41A), ("cross", 0xBD66), ("outline", 0xBD7A), ("arcs", 0xB3C2)]
                 + [(f"class {c}", 0x14BC + 243 * c + 0xEF) for c in classes]
                 + [(f"flames {c}", 0x14BC + 243 * c + 0x2E) for c in classes + start_state.MISSILES]
                 + [(f"image {c}", 0x14BC + 243 * c + 0xEB) for c in range(7, 0x2E)] + [("flame", 0x14BC + 243 * 0x2B + 0xEB)]
                 + [(str(i), 0x4A24 + 4 * i) for i in range(start_state.NOBJ)]):
        v = struct.unpack_from("<I", d, a)[0]
        if v == 0 or v & 0xFFFF == SKIP_OFFSET:
            continue
        got = ms.unfake_name(v)
        assert got, f"{name} : {n} ({v:08x}) not a fake pointer"
        out[n] = list(got)
    n = m.b(0x44E1)
    out["skip"] = [navmap.a37f(m, p) if p < n else 1 for p in range(8)]
    out["out"] = [mstart.out_of_system(m, p) if p < n else 1 for p in range(8)]
    return out


def flame_tables(name):
    return start_state.flame_tables(images(name))


def write(name, state_file, images_file, palette_file):
    """start_state.make()'s files for "xSSM"."""
    import json
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_bytes(state(name))
    images_file.write_text(json.dumps(images(name)))
    palette_file.write_bytes(palette(name))
