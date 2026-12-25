#!/usr/bin/env python3
# Special Operations' menus against the original (scripts/so_menus_test.sh) : so_menus.py orig OUT : SO2.EXE (CAMPAIGN=n : SOn.EXE) in the
# bench, the pictures of tools-py/wc/scripts/menus.txt's shots 2 to 9 -> OUT/o2.png..o9.png (the personnel database, [C]reate, the names,
# the room and three of its places). [C]reate by a click and the mouse put back : in SO2.EXE the bench's keys are lost at times in the
# database (not in its name prompts).
import os
import sys
from pathlib import Path
CAMP = int(os.environ.get("CAMPAIGN") or 2)
os.environ["BENCH_EXE"] = f"SO{CAMP}.EXE"
sys.path.insert(0, str(Path(__file__).parent))
import bench


def orig(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    b = bench.Bench()
    b.play(f"700 key esc\n800 key esc\n1760 click 160 137\n+600 until options.v00 esc 200\n+600 image {out}/o2.png\n")
    x, y = b.cursor()
    b.play(f"+4 click 100 78\n+60 mouse {x} {y}\n+300 image {out}/o3.png\n+4 text chris\n+200 image {out}/o4.png\n+4 key enter\n"
           f"+100 text blair\n+4 key enter\n+100 text maverick\n+200 image {out}/o5.png\n+4 key enter\n+600 image {out}/o6.png\n"
           f"+4 mouse 280 100\n+100 image {out}/o7.png\n+4 mouse 20 110\n+100 image {out}/o8.png\n+4 mouse 85 90\n+100 image {out}/o9.png\n")


if __name__ == "__main__":
    orig(sys.argv[2])
