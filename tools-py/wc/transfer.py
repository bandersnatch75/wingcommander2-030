#!/usr/bin/env python3
# The transfer of a pilot of Wing Commander I (0x36dad : "[game text removed]").
# transfer.py wld OUT : a made-up SAVEGAME.WLD of WC1 (8 records of 33Ch ; +11h used, +1AAh the game, at +142h the pilot : last
#   name, +0Eh the callsign, +1Eh the rank, +20h missions, +22h kills) : pilots of WC1, one of Secret Missions 1, an unused one.
# transfer.py orig WLD FOLDER : the original from its title to the room through the transfer (the pilot "1", first name chris),
#   its pictures FOLDER/o1..o8.png and its names (DS:4629, 46h bytes) FOLDER/names.bin (~15 s).
# transfer.py check FOLDER DRIVE : the Falcon's pictures (scripts/campaign.sh -t tools-py/wc/scripts/transfer.txt) against the
#   original's, and the pilot of its SAVEGAME.WC2 (record 8, the game kept) against the original's names.
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))

REC, PILOT = 0x33C, 0x142
PILOTS = [(1, b"Smith", b"Ace", 3, 25, 61, 0, 1), (2, b"Jones", b"Skip", 1, 4, 9, 1, 1), (3, b"Lee", b"Hunter", 0, 0, 0, 0, 0),
          (5, b"Taggart", b"Paladin", 4, 300, 1000, 0, 1), (6, b"Blair", b"Maverick", 0, 1, 3, 0, 1)]
# the Falcon's shots (transfer.txt) -> the original's pictures
PAIRS = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8}
SCRIPT = """700 key esc
800 key esc
1700 click 160 137
+600 until options.v00 esc 200
+60 image {d}/o1.png
+10 key t 30
+120 image {d}/o2.png
+10 key w 30
+120 image {d}/o3.png
+10 text WC1
+60 image {d}/o4.png
+10 key enter 1
+120 image {d}/o5.png
+10 click 100 44
+120 image {d}/o6.png
+10 text Chris
+60 image {d}/o7.png
+10 key enter
+300 image {d}/o8.png
"""


def wld():
    d = bytearray(8 * REC)
    for k, last, call, rank, missions, kills, game, used in PILOTS:
        r = k * REC
        d[r + 0x11] = used
        struct.pack_into("<H", d, r + 0x1AA, game)
        d[r + PILOT:r + PILOT + len(last)] = last
        d[r + PILOT + 0xE:r + PILOT + 0xE + len(call)] = call
        struct.pack_into("<HHH", d, r + PILOT + 0x1E, rank, missions, kills)
    return bytes(d)


def orig(path, out):
    import os
    os.environ["BENCH_EMS"] = "1"
    os.environ["BENCH_ADD"] = f"{path}=GAMEDAT/WC1/SAVEGAME.WLD"      # (the game's folder : GAMEDAT)
    import bench
    out.mkdir(parents=True, exist_ok=True)
    b = bench.Bench()
    b.play(SCRIPT.format(d=out))
    (out / "names.bin").write_bytes(bytes(b.mu.mem_read((b.base + bench.DGROUP) * 16 + 0x4629, 0x46)))


def picture(path):
    b = Path(path).read_bytes()
    dac = np.frombuffer(b[64000:64768], np.uint8).reshape(256, 3).astype(int)
    return dac[np.frombuffer(b[:64000], np.uint8).reshape(200, 320)]


def check(folder, drive):
    bad = 0
    for shot, o in PAIRS.items():
        f = picture(drive / f"SHOT{shot:02d}.BIN")                         # (6 bits, as check_menus.py)
        g = np.array(Image.open(folder / f"o{o}.png").convert("RGB")).astype(int) >> 2
        n = int((np.abs(f - g).max(axis=2) > 0).sum())
        bad += n > 0
        print(f"picture {shot} / o{o} : {n} different")
    names = (folder / "names.bin").read_bytes()
    rec = (drive / "SAVEGAME.WC2").read_bytes()
    size = len(rec) // 9
    mine = rec[8 * size + 2:8 * size + 2 + 0x46]
    ok = mine == names
    print("names :", [names[a:a + 0x19].split(b"\0")[0] for a in (0, 0x19, 0x32)], struct.unpack("<3H", names[0x3F:0x45]),
          "the same" if ok else f"DIFFERENT : {mine.hex()} / {names.hex()}")
    return bad == 0 and ok


def main():
    if sys.argv[1] == "wld":
        Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
        Path(sys.argv[2]).write_bytes(wld())
    elif sys.argv[1] == "orig":
        orig(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    elif sys.argv[1] == "check":
        sys.exit(0 if check(Path(sys.argv[2]), Path(sys.argv[3])) else 1)


if __name__ == "__main__":
    main()
