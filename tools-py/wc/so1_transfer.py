#!/usr/bin/env python3
# Special Operations 1's transfer of a Wing Commander II pilot (SO1.EXE 0x36cce ; CAMP : campaign.i's cm_transfer with CM_CAMPAIGN=1).
# CAMPAIGN=2 : Special Operations 2's (SO2.EXE 0x36e89 : SAVEGAME.SO1's pilots, else SAVEGAME.WC2's ; SAVE_AS : the made-up save's name).
# so1_transfer.py save OUT : a made-up SAVEGAME.WC2 (9 records as CAMP writes them : word 1, the names' 60h bytes, a comment of 24h,
#   the 769 variables of STARTGLB.000) : pilots in records 0, 3, 7 (shown) and 8 (the automatic save : not read by SO1) ;
# so1_transfer.py orig SAVE|none OUT (none : no SAVEGAME.WC2, the message ; OUT named none) : SO1.EXE in the bench with it (GAMEDAT\SAVEGAME.WC2) : the list, the line lit, the room -> OUT/orig_n.png,
#   the player's names (4633) -> OUT/orig_names.bin ; so1_transfer.py check OUT FOLDER : CAMP's pictures (scripts/so1_transfer.txt) against them, and the names of CAMP's automatic save.
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC = 2 + 0x60 + 0x24 + 2 * 769
PILOTS = {0: ("jane", "doe", "ace", 4, 25, 61), 3: ("max", "power", "viper", 1, 3, 7),
          7: ("li", "wei", "dragon", 3, 300, 1234), 8: ("auto", "save", "last", 2, 9, 9)}
NAMES = 0x46                                                # (the names, the rank, the missions, the kills)
SHOTS = {1: "list", 2: "lit", 3: "room"}        # CAMP's SHOT numbers : the bench's pictures
CAMP = int(os.environ.get("CAMPAIGN") or 1)                 # (2 : Special Operations 2's : SO2.EXE, its pilots from SAVEGAME.SO1, else .WC2)
EXE = f"SO{CAMP}.EXE"
AT_NAMES, AT_VARS = {1: (0x4633, 0xCE0A), 2: (0x48CF, 0xD432)}[CAMP]   # (WC2's 4629, CF3A : somap.py)
SAVE_AS = os.environ.get("SAVE_AS", "SAVEGAME.WC2")
TWAIT = 600                                                 # (SO2 in the bench : the first key in its database is lost, any key ;
                                                            #  after the introduction's Escapes : to confirm)         # (the made-up save's name : SO2 reads SAVEGAME.SO1 first)


def save(out):
    v = (ROOT / "orig/gog/GAMEDAT/STARTGLB.000").read_bytes()
    assert len(v) >= 2 * 769
    b = bytearray()
    for k in range(9):
        r = bytearray(REC)
        if k in PILOTS:
            f, l, c, rank, m, kills = PILOTS[k]
            r[0:2] = b"\1\0"
            for o, s in ((0, f), (0x19, l), (0x32, c)):
                r[2 + o:2 + o + len(s)] = s.encode()
            r[2 + 0x3f] = rank
            r[2 + 0x41:2 + 0x45] = struct.pack("<HH", m, kills)
            r[2 + 0x60:2 + 0x60 + 5] = b"test" + bytes([k + 48])
            r[2 + 0x84:] = v[:2 * 769]
        b += r
    Path(out).write_bytes(bytes(b))


def orig(sv, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lines = ["700 key esc", "800 key esc", "1760 click 160 137", "+600 until options.v00 esc 200",
             *([f"+{TWAIT} text x", "+300 text t"] if CAMP == 2 else ["+200 text t"]), f"+300 image {out}/orig_1.png", "+4 mouse 100 55", f"+60 image {out}/orig_2.png",
             "+4 click 100 55", f"+600 image {out}/orig_3.png"]
    (out / "orig.txt").write_text("\n".join(lines) + "\n")
    if sv == "none":                                       # (no SAVEGAME.WC2 : the message, its first picture only)
        lines = lines[:next(k for k, x in enumerate(lines) if " image " in x) + 1]
        (out / "orig.txt").write_text("\n".join(lines) + "\n")
    os.environ.update(BENCH_EXE=EXE, BENCH_ADD="" if sv == "none" else f"{sv}=GAMEDAT/{SAVE_AS}")
    sys.path.insert(0, str(ROOT / "tools-py/wc"))
    import bench
    b = bench.Bench()
    b.play((out / "orig.txt").read_text())
    if sv == "none":
        return
    d = b.dgroup()
    off, seg = struct.unpack("<HH", d[AT_VARS:AT_VARS + 4])                  # (SO1's CE0A : the gameflow's variables, far)
    vars_ = bytes(b.mu.mem_read(seg * 16 + off, 2 * 769))
    (out / "orig_names.bin").write_bytes(d[AT_NAMES:AT_NAMES + NAMES] + vars_)  # (SO1's 4633 : the player's names, rank, counts)


def check(out, folder):
    bad = 0
    if Path(out).name == "none":                           # (the message only)
        r = subprocess.run([sys.executable, str(ROOT / "tools-py/wc/check_menus.py"), "compare", folder, f"1={out}/orig_1.png"],
                           capture_output=True, text=True, check=True).stdout.strip()
        print("no file :", r)
        return int(r.split()[2]) != 0
    for n in SHOTS:
        r = subprocess.run([sys.executable, str(ROOT / "tools-py/wc/check_menus.py"), "compare", folder, f"{n}={out}/orig_{n}.png"],
                           capture_output=True, text=True, check=True).stdout.strip()
        print(SHOTS[n], r)
        bad += int(r.split()[2]) != 0
    o = (Path(out) / "orig_names.bin").read_bytes()
    r = (Path(folder) / f"SAVEGAME.SO{CAMP}").read_bytes()[8 * REC:9 * REC]   # (CAMP's automatic save : record 8)
    c = r[2:2 + NAMES]
    print("the pilot :", "the same" if o[:NAMES] == c else f"different : {o[:NAMES]!r} {c!r}")
    v, cv = o[NAMES:], r[2 + 0x84:]
    gaps = [i for i in range(769) if v[2 * i:2 * i + 2] != cv[2 * i:2 * i + 2]]
    print("the variables :", "the same" if not gaps else f"{len(gaps)} different : {gaps[:10]}",
          "; variable 1 :", struct.unpack("<H", v[2:4])[0], struct.unpack("<H", cv[2:4])[0])
    bad += o[:NAMES] != c
    print("different :", bad)
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "save":
        save(a[1])
    elif a[0] == "orig":
        orig(a[1], a[2])
    else:
        sys.exit(1 if check(a[1], a[2]) else 0)
