#!/usr/bin/env python3
# State of the start of the first flight of the campaign : the data segment of WC2.EXE at the entry of the first step, from
# the original run in the bench (~10 s), kept in build/data/start.bin (data of the player's copy : never distributed) ; and
# start.pal : the 256 colours of the screen (6 bits per component : WC2PAL with the colours of the mission's space) ;
# start.json : the file and block of the images each object points to (4A24 ; the scenery : B468), of those of the instruments
# (B41A : "gauges", BD66 : "cross", "class N" : picture of a class on the target screen, "flames N" : table of its engine flames,
# "image N" : images of a class, 7 to 2D, the shots, missiles, explosions, debris), recognised in memory ; "skip", "out" :
# per navigation point, not offered (0xa37f), out of the system (0x93a1).
# lock.bin... (start_state.py lock) : see STATES.
# jump.bin... (start_state.py jump) : the start, the player in a Broadsword, jump points (test_jumps.jump_setup) : the jump and its view.
# fight.bin, .json, .pal (start_state.py fight) : the same for the first fight : the player and his wingman moved to the first
# navigation point, the three enemies just there (test_ai.to_the_point).
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).resolve().parents[2]
SO = {"SO1.EXE": 1, "SO2.EXE": 2}.get(os.environ.get("BENCH_EXE", "").upper(), 0)   # (the campaign of BENCH_EXE)
SO1 = SO > 0                                                # (a Special Operations : its states apart, build/data/soN : the same names)
DIR = ROOT / (f"build/data/so{SO}" if SO1 else "build/data")
FILE = DIR / "start.bin"
IMAGES = FILE.with_suffix(".json")
PALETTE = FILE.with_suffix(".pal")
NOBJ = 70
MISSION = (ROOT / "tools-py/wc/scripts" / (f"so{SO}_mission1.txt" if SO1 else "mission1.txt")).read_text()   # (BENCH_EXE=SO1.EXE : SO1's first flight)
# state -> arguments of the original, script of the bench, cockpit, per view (front, right, left, rear) : its window (B16, B18, B1E,
#   B20 of the original, 0x1018d) : width, height, left, top
#   "lock" : first fight of the fifth series, in a ship with guided missiles and the lead sight
FERRET = (None, MISSION, "PCSHIP.V00", [(320, 136, 0, 0), (320, 133, 0, 0), (320, 133, 0, 0), (320, 104, 0, 0)])
BROADSWORD = (None, MISSION, "PCSHIP.V02", [(320, 116, 0, 0), (304, 101, 8, 43), (304, 101, 8, 43), (238, 135, 40, 18)])
STATES = {"start": FERRET, "fight": FERRET, "jump": BROADSWORD,
          "lock": (("Origin s5 m1", "Origin s2 m1", "Origin s3 m1")[SO],   # (SO1 : its mission in the same ship ; SO2 : PCSHIP.V41,
                   f"350 click 158 100\n+150 until pcship.v{'41' if SO == 2 else '03'} esc 150\n+260\n", "PCSHIP.V03",  # missiles 13h, 40h)
                   [(320, 136, 0, 0), (320, 140, 0, 0), (320, 140, 0, 0), (320, 118, 0, 0)])}
LEFT = () if SO1 else ((2, 2), (9, 1))                     # (the missions whose briefing's choice is on the left)
MISSILES = [0xF, 0x10, 0x11, 0x12, 0x13]


def use(name):
    """State asked for from now on (STATES ; "mSSM" : the mission M of the series SS of the campaign, build/campaign/data/SSM ; "xSSM" :
    the same made by the model, not the bench : mstate.py)."""
    global FILE, IMAGES, PALETTE
    FILE = DIR / f"{name}.bin"
    if mission():
        FILE = ROOT / (f"build/campaign/data/so{SO}" if SO1 else "build/campaign/data") / name[1:] / f"{name}.bin"
    IMAGES, PALETTE = FILE.with_suffix(".json"), FILE.with_suffix(".pal")


def mission():
    """(series, mission) of a state "mSSM", else None."""
    n = FILE.stem
    return (int(n[1:3]), int(n[3])) if len(n) == 4 and n[0] in "mx" and n[1:].isdigit() else None


def cockpit():
    """File of the cockpit, windows of its views."""
    if mission() or SO1:                                    # (the player's class : its file's number, + 16h ; a view's window : at the start
        from container import blocks                        #  of its block of instruments, 4 + the view : 0x1018d)
        d = state()
        ship = f"PCSHIP.V{d[0x14BC + 243 * d[0x4B3C] + 0x16]:02d}"
        out = []
        for _, _, _, b, *_ in blocks((ROOT / "orig/gog/GAMEDAT" / ship).read_bytes())[4:8]:
            at = int.from_bytes(b[2:4], "little")
            out.append(tuple(int.from_bytes(b[at + 2 * k:at + 2 * k + 2], "little") for k in range(4)))
        return ship, out
    return STATES[FILE.stem][2:]


def run():
    """The original in the bench, at the start of the mission of the state asked for."""
    import bench
    if mission():                                           # (the room of series 2 and 9's later missions : the way out on the left)
        s, m = mission()
        args = f"Origin s{s} m{m}"
        script = f"350 click {'40 100' if (s, m) in LEFT else '158 100'}\n+150 until flight esc 100\n+2\n"
    else:
        args, script = STATES[FILE.stem][:2]
    if args:
        os.environ["WC_ARGS"] = args
    else:
        os.environ.pop("WC_ARGS", None)
    b = bench.Bench()
    b.play(script)
    return b


def make():
    if FILE.stem[0] == "x":                                 # (the model's : mstate.py)
        import mstate
        return mstate.write(FILE.stem[1:], FILE, IMAGES, PALETTE)
    import random
    import test_ai
    from test_flight import Original
    b = run()
    o, d, nav = Original(b), b.dgroup(), {}
    for name, off in (("skip", 0xA37F), ("out", 0x93A1)):  # (before the move : the overlays cannot be called from there)
        nav[name] = [int(answer(b, o, off, p, d) != 0) if p < d[0x44E1] else 1 for p in range(8)]
    if FILE.stem == "jump":
        import test_jumps
        test_jumps.jump_setup(o)
    elif FILE.stem != "start" and not mission():
        test_ai.to_the_point(o, random.Random(1), *(((-40000, 55000),) if FILE.stem == "lock" else ()))
    FILE.parent.mkdir(parents=True, exist_ok=True)
    d = b.dgroup()
    FILE.write_bytes(d)
    PALETTE.write_bytes(bytes(b.dac[:768]))
    IMAGES.write_text(json.dumps(pointed(b, d) | nav))


def answer(b, o, off, p, d):
    return o.call(off, [p], d)[0] & 0xFFFF


def pointed(b, d):
    """{"scenery" or object : [file, block]} of the image pointers not zero."""
    from container import blocks
    known = {}
    for p in sorted((ROOT / "orig/gog/GAMEDAT").iterdir()):
        try:
            for k, (_, _, _, body, _) in enumerate(blocks(p.read_bytes())):
                if body:
                    known.setdefault(bytes(body), [p.name, k])
        except Exception:                                   # (not a container)
            pass
    out = {}
    classes = sorted({d[0x4B3C + i] for i in range(10) if d[0x64AA + 2 * i] >= 12})
    for name, a in ([("scenery", 0xB468), ("gauges", 0xB41A), ("cross", 0xBD66), ("outline", 0xBD7A), ("arcs", 0xB3C2)]
                    + [(f"class {c}", 0x14BC + 243 * c + 0xEF) for c in classes]
                    + [(f"flames {c}", 0x14BC + 243 * c + 0x2E) for c in classes + MISSILES]
                    + [(f"image {c}", 0x14BC + 243 * c + 0xEB) for c in range(7, 0x2E)] + [("flame", 0x14BC + 243 * 0x2B + 0xEB)]
                    + [(str(i), 0x4A24 + 4 * i) for i in range(NOBJ)]):
        off, seg = (int.from_bytes(d[a + k:a + k + 2], "little") for k in (0, 2))
        if off == 0x772E:                                   # (".wNN" : a big ship's images, read as needed ; make_fly.py : by its class)
            continue
        if seg and name.startswith("flames"):               # (16000 bytes at most : to the end of the table)
            body = bytes(b.mu.mem_read(seg * 16 + off, 16000))
            hit = [v for k, v in known.items() if (v[0].startswith("SHIP.V") or int(name[7:]) in MISSILES) and 40 < len(k) <= 16000 and body.startswith(k)]
            assert len(hit) == 1, f"{name} ({seg:04x}:{off:04x}) not recognised : {hit}"
            out[name] = hit[0]
        elif seg:
            at = seg * 16 + off
            size = int.from_bytes(b.mu.mem_read(at, 4), "little")
            body = bytes(b.mu.mem_read(at, size)) if 8 < size < 0x40000 else b""
            assert body in known, f"images of {name} ({seg:04x}:{off:04x}) not recognised"
            out[name] = known[body]
    return out


def palette16():
    """The 256 colours of the screen in RGB565."""
    if not PALETTE.exists():
        make()
    return rgb565(PALETTE.read_bytes())


def rgb565(p):
    return [(p[3 * k] >> 1) << 11 | p[3 * k + 1] << 5 | p[3 * k + 2] >> 1 for k in range(256)]


def images():
    if not IMAGES.exists():
        make()
    return json.loads(IMAGES.read_text())


def flame_tables(known=None):
    """Per class of the ships of the flight (known : answer of pointed()) : the words of its table of engine flames
    (loop.flames_of)."""
    from container import blocks
    out = {}
    for name, at in (known or images()).items():
        if name.startswith("flames "):
            file, k = at
            b = blocks((ROOT / "orig/gog/GAMEDAT" / file).read_bytes())[k][3]
            out[int(name[7:])] = [int.from_bytes(b[a:a + 2], "little", signed=True) for a in range(0, len(b), 2)]
    return out


def state():
    if not FILE.exists():
        make()
    return bytearray(FILE.read_bytes())


if __name__ == "__main__":
    use(sys.argv[1] if len(sys.argv) > 1 else "start")
    make()
    print(f"{FILE.relative_to(ROOT)} : {FILE.stat().st_size} bytes")
