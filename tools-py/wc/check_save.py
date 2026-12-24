#!/usr/bin/env python3
# Checks the saved games (savegame.py, barracks.py) against the original : the bench plays the campaign up to
# the barracks (scripts/campaign.txt), then a list of actions on the slots' zones (a click, then keys) ; the
# original's screen recorded at each wait of a dialog (0x9ff2 : a key, Y / N and each key of the line
# editor ; 0x79fe : "Load a game first." ; 0xee36 : "Loading Game..."), and at the end of the action (the
# barracks' loop again, 0x260:6 : the slots' texts and the scene redrawn into 9ED6). The model plays the same action
# on a copy of the original's memory taken before it (the file SAVEGAME.WLD of the bench's disk) ; images
# compared in order : the box's rectangle while it is open, the scene at the end (but its status line,
# drawn on the screen at each step) ; the slot written (save : name, used, the three parts of the DGROUP) and the DGROUP after a load
# (the three parts, 9D90, 9D92, 300C, 98CA) compared too. Usage : check_save.py [-i DIR] (-i : the first
# different image of each action, original and model, as PNG)
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import barracks  # noqa: E402
import bench  # noqa: E402
import check_ia  # noqa: E402
import overlays  # noqa: E402
import savegame as SG  # noqa: E402
from check_scenes import MemOrig  # noqa: E402

# (name, mouse, the bench's keys, the model's keys (ASCII), DGROUP written before : (address, bytes))
CHANGED = ((0xC255, b"\x02\x05"), (0xC260, b"\x00\x00\x01\x00"), (0xC280, b"\x34\x12"),
           (0x9912 + 0x20, b"\x07\x00\x03\x00"), (0xD256, b"\x11" * 0x19), (0x9D90, b"\x01\x00"))
ACTIONS = (
    ("save slot 0 (empty)", (120, 90), "test enter", b"test\r", ()),
    ("load slot 0 : no", (143, 91), "n", b"n", CHANGED),
    ("load slot 0", (143, 91), "y", b"y", ()),
    ("replace slot 0 : no", (120, 90), "n", b"n", ()),
    ("replace slot 0", (120, 90), "y backspace x 2 enter", b"y\x08x2\r", ()),
    ("save slot 1 : escape", (200, 90), "ab esc", b"ab\x1b", ()),
    ("save slot 3 (empty, even zone)", (140, 120), "a space b enter", b"a b\r", ()),
    ("save slot 2 : no game", (110, 100), "space", b" ", ((0x300C, b"\0\0"),)),
    ("Mission Hangar : no game", (300, 50), "space", b" ", ()),
)
NAMES = {"enter": "enter", "esc": "esc", "backspace": "backspace", "space": "space"}


def resident(b, off):
    return b.base * 16 + off - 0x1200


def main():
    lines = (bench.ROOT / "tools-py/wc/scripts/campaign.txt").read_text().splitlines()
    k = [i for i, l in enumerate(lines) if "click 300 50" in l][0]
    b = bench.Bench()
    b.play("\n".join(lines[:k]) + "\n+200")
    ds = b.base + bench.DGROUP
    caps, on = [], [False]

    def cap(tag):
        def f(mu, addr, size, _):
            if on[0]:
                px = bytes(mu.mem_read(0xA0000, 64000))
                if tag == "loop":               # (the scene drawn into 9ED6, copied by the next step)
                    seg, table = struct.unpack("<HH", mu.mem_read(ds * 16 + 0x9ED6, 4))
                    px = b"".join(bytes(mu.mem_read(seg * 16 + struct.unpack("<H", mu.mem_read(
                        ds * 16 + table + 2 * yy, 2))[0], 320)) for yy in range(200))
                caps.append((tag, px, bytes(mu.mem_read(ds * 16, 0x10000))))
        return f
    loop = overlays.target(check_ia.EXE, 0x260, 6)
    for off, tag in ((0x9FF2, "key"), (0x79FE, "wait"), (0xEE36, "ticks"), (loop, "loop")):
        a = resident(b, off)
        b.mu.hook_add(UC_HOOK_CODE, cap(tag), None, a, a)
    wld = b.disk / "GAMEDAT/SAVEGAME.WLD"
    out = Path(sys.argv[sys.argv.index("-i") + 1]) if "-i" in sys.argv else None
    bad = 0
    for name, (x, y), keys, mkeys, writes in ACTIONS:
        for a_, v_ in writes:
            b.mu.mem_write(ds * 16 + a_, v_)
        for _ in range(30):
            b.tick()
        ram0, file0 = bytes(b.mu.mem_read(0, 0x100000)), bytes(wld.read_bytes())
        caps.clear()
        on[0] = True
        b.click(x, y)
        for _ in range(40):
            b.tick()
        for kk in keys.split():
            for c in ([kk] if kk in NAMES else list(kk)):
                b.press(NAMES.get(c, c))
                for _ in range(12):
                    b.tick()
        t0 = b.ticks
        while b.ticks < t0 + 200 and not any(c[0] == "loop" for c in caps[1:]):
            b.tick()
        on[0] = False
        o = [c for c in caps]
        while o and o[0][0] == "loop":           # (the loop before the click)
            o.pop(0)
        end = next((i for i, c in enumerate(o) if c[0] == "loop"), None)
        if end is None:
            print(f"{name} : the original did not come back to the barracks' loop")
            return 1
        o = o[:end + 1]
        file1 = bytes(wld.read_bytes())

        m = MemOrig(bytearray(ram0), ds)
        m.t = check_ia.test_flight.TABLES
        m.savegame = bytearray(file0)
        s = barracks.Barracks()
        s.background = m.boundary(0x72DB, barracks.BARRACKS_FILE, barracks.BARRACKS_BLOCK)
        s.used = SG.slot_texts(m)
        imgs, rects = [], []

        def image():
            imgs.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
            bs = getattr(m, "box_saved", None)
            rects.append(bs[:4] if bs else None)
        m.image = image

        def rec(ks):
            for c in ks:
                image()
                yield c
        it = iter(mkeys)
        r = barracks.click(m, s, x, y)
        zone = r[1] if isinstance(r, tuple) else -1
        w = SG.begin(m, s.used, zone) if zone >= 0 else SG.box(m, SG._s(m, SG.FIRST)) or SG.FIRST_BOX
        if w == SG.REPLACE_ASK:
            image()
            w = SG.replace_answer(m, next(it))
        if w == SG.LOAD_ASK:
            image()
            if SG.load_answer(m, next(it)):
                image()
                SG.close(m)
        elif w == SG.NAME_EDIT:
            SG.name_keys(m, rec(it))
        elif w == SG.FIRST_BOX:
            image()
            SG.close(m)
        if zone >= 0:
            barracks.slot_end(m, s)
        sf = barracks.P.Surface(m, barracks.SCENE)     # (the model draws the scene where the original
        imgs.append(b"".join(bytes(m.ram[sf.addr(0, yy):sf.addr(0, yy) + 320]) for yy in range(200)))
        rects.append(None)                             #  does : 9ED6 of its memory)

        diffs = []
        n = min(len(o), len(imgs))
        for i in range(n):
            a = np.frombuffer(o[i][1], np.uint8).reshape(200, 320)
            e = np.frombuffer(imgs[i], np.uint8).reshape(200, 320)
            if rects[i]:
                x0, y0, x1, y1 = rects[i]
                d = int((a[y0:y1 + 1, x0:x1 + 1] != e[y0:y1 + 1, x0:x1 + 1]).sum())
            else:                                # (the status line : drawn on the screen by the step)
                d = int((a[:0xBC] != e[:0xBC]).sum())
            if d:
                diffs.append((i, d))
        res = []
        if len(o) != len(imgs):
            res.append(f"images : original {len(o)} ({' '.join(c[0] for c in o)}), model {len(imgs)}")
        if diffs:
            res.append(f"images different : {diffs[:6]}")
            if out:
                from PIL import Image
                out.mkdir(parents=True, exist_ok=True)
                pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
                i = diffs[0][0]
                for nm, px in (("original", o[i][1]), ("model", imgs[i])):
                    im = Image.frombytes("P", (320, 200), px)
                    im.putpalette(pal)
                    im.save(out / f"{name.replace(' ', '_').replace(':', '')}_{i}_{nm}.png")
        sl = zone // 2 if zone >= 0 else -1
        mf = bytes(m.savegame)
        for i in range(SG.NSLOTS):
            a_, e_ = file1[SG.SLOT * i:SG.SLOT * (i + 1)], mf[SG.SLOT * i:SG.SLOT * (i + 1)]
            na, ne = SG._cstr(a_[:SG.USED]), SG._cstr(e_[:SG.USED])
            if na != ne or a_[SG.USED:] != e_[SG.USED:]:
                res.append(f"slot {i} written : original {na} {a_[SG.USED:SG.USED + 8].hex()}..., model {ne}"
                           f" {e_[SG.USED:SG.USED + 8].hex()}... ({sum(p != q for p, q in zip(a_, e_))} bytes)")
        if name.startswith("load slot") and ":" not in name:
            dg = o[-1][2]
            for a_, n_ in [(p[1], p[2]) for p in SG.PARTS] + [(0x9D90, 4), (0x300C, 2), (0x98CA, 16)]:
                if dg[a_:a_ + n_] != bytes(m.d[a_:a_ + n_]):
                    res.append(f"DGROUP {a_:04X} ({n_}) different after the load")
        print(f"{name} (slot {sl}) : {len(o)} images" + (" : " + " ; ".join(res) if res else " : identical"))
        bad += bool(res)
    print("0 gap" if not bad else f"{bad} actions different")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
