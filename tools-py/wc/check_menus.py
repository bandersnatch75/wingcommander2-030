#!/usr/bin/env python3
# Tests of the campaign's menus (src/campaign.i, -DCM_TEST ; scripts/campaign.sh -t).
# check_menus.py events SCRIPT : a script -> the events of cm_test. A line : "menu|scene WAIT key NAME" (WAIT : 200 Hz ticks), "... at X Y",
#   "... click X Y", "... text WORD", "... shot N", "... end".
# check_menus.py sheet FOLDER OUT.png : the pictures SHOTnn.BIN of a drive.
# check_menus.py compare FOLDER N=ORIGINAL.png ... : a picture against the original's (bench.py's "image"), pixel by pixel.
import sys
from pathlib import Path
import numpy as np
from PIL import Image

KEYS = {"esc": 1, "enter": 28, "space": 57, "back": 14}
for row, code in (("1234567890", 2), ("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
    for i, c in enumerate(row):
        KEYS[c] = code + i


def events(path):
    out = []
    for line in Path(path).read_text().splitlines():
        w = line.split("#")[0].split()
        if not w:
            continue
        place, wait, what = {"menu": 1, "scene": 2}[w[0]], int(w[1]), w[2]
        if what == "text":
            out += [(place, wait if not i else 4, 1, KEYS[c], 0) for i, c in enumerate(w[3])]
        elif what == "key":
            out.append((place, wait, 1, KEYS[w[3]], 0))
        elif what in ("at", "click"):
            out.append((place, wait, 2 + (what == "click"), int(w[3]), int(w[4])))
        elif what == "shot":
            out.append((place, wait, 4, int(w[3]), 0))
        elif what == "end":
            out.append((place, wait, 0, 0, 0))
        else:
            raise SystemExit("? " + line)
    for e in out:
        print("\tdc.w\t" + ",".join(map(str, e)))


def picture(path):
    b = Path(path).read_bytes()
    dac = np.frombuffer(b[64000:64768], np.uint8).reshape(256, 3).astype(int)
    return dac[np.frombuffer(b[:64000], np.uint8).reshape(200, 320)]


def main():
    if sys.argv[1] == "events":
        return events(sys.argv[2])
    if sys.argv[1] == "sheet":
        f = sorted(Path(sys.argv[2]).glob("SHOT*.BIN"))
        for p in f:                                         # (the gameflow's variables not zero, but the pilots' table)
            v = np.frombuffer(p.read_bytes()[64768:], "<i2")
            print(p.stem, {i: int(x) for i, x in enumerate(v) if x and not 78 < i < 112 and i})
        s = Image.new("RGB", (4 * 324, (len(f) + 3) // 4 * 204))
        for i, p in enumerate(f):
            s.paste(Image.fromarray((picture(p) * 4).astype(np.uint8)), (i % 4 * 324, i // 4 * 204))
        s.save(sys.argv[3])
        return print(len(f), "pictures")
    for a in sys.argv[3:]:
        n, orig = a.split("=")
        o = np.array(Image.open(orig).convert("RGB")).astype(int) >> 2
        g = np.abs(o - picture(Path(sys.argv[2]) / ("SHOT%02d.BIN" % int(n)))).max(axis=2) > 0
        ys, xs = np.nonzero(g)
        print(n, orig.split("/")[-1], int(g.sum()), "different", (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else "")


main()
