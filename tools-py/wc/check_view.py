#!/usr/bin/env python3
# Checks the model of the drawing of the view (view.py) against the original executed in the bench (bench.py) :
# at each call of 0x8818 (sort), 0x8897 (clearing) and 0x8939 (drawing), the model starts from the DGROUP
# and the buffer of the view at the entry, and must give back at the return the same DGROUP (outside the stack) and the same
# buffer, byte for byte. Images : far pointers read in the memory of the bench ; state of the
# rotation : cs:[0x4aa] of SUPERTM.DRV (segment of the pointer [0x7A8A]). Memory compared : the fields
# written by these functions (ZONES) and everything the model writes (the interrupts of the clock and
# of the music change other bytes during the call).
# Usage : check_view.py [-i FOLDER] [-s SCRIPT] [-a N] [OPPONENT] [STEP] [SEED]   (-i : PNG images model /
# original ; -s tools-py/wc/scripts/campaign.txt : flight of the campaign ; -a N : key A (autopilot) at step N,
# no other key : its cinematic)
import random
import struct
import sys
from pathlib import Path

import numpy as np
from unicorn import UC_HOOK_CODE

sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402
import ia  # noqa: E402
import view  # noqa: E402

ENEMIES = {"salthi": (72, 45), "dralthi": (72, 150), "krant": (250, 45), "gratha": (250, 150)}
ZONES = set(range(view.TAKEN, view.TAKEN + 2 * view.N_OBJ)) | set(range(view.LIST, view.LIST + 2 * view.N_OBJ + 2)) | \
    set(range(view.EX, view.EX + 2 * view.N_OBJ)) | set(range(view.EY, view.EY + 2 * view.N_OBJ)) | {view.CURRENT, view.CURRENT + 1}
FUNCTIONS = {0x8818: "sort", 0x8897: "clearing", 0x8939: "drawing"}


def main():
    a = sys.argv[1:]
    folder = None
    if a[:1] == ["-i"]:
        folder = Path(a[1])
        folder.mkdir(parents=True, exist_ok=True)
        a = a[2:]
    fname = None
    if a[:1] == ["-s"]:                  # other path (scripts/campaign.txt : flight of the campaign)
        fname = a[1]
        a = a[2:]
    auto = None
    if a[:1] == ["-a"]:
        auto = int(a[1])
        a = a[2:]
    enemy = a.pop(0) if a and a[0] in ENEMIES else "salthi"
    npas = int(a[0]) if a else 300
    rnd = random.Random(int(a[1]) if len(a) > 1 else 1)
    b = bench.Bench()
    if fname:
        b.play(Path(fname).read_text())
    else:
        b.play((bench.ROOT / "tools-py/wc/scripts/simulator.txt").read_text()
                .replace("click 72 45", "click %d %d" % ENEMIES[enemy]))
    mu = b.mu
    ds = (b.base + bench.DGROUP) * 16
    stats = {off: [0, 0, 0] for off in FUNCTIONS}    # calls, gaps (memory), gaps (pixels)
    waiting = {}

    def lin(p):
        return ((p >> 16) & 0xFFFF) * 16 + (p & 0xFFFF)

    cache = {}

    def images(p):
        """Image block at pointer p, read again if it has changed (campaign : images of the big ships
        reloaded in place of other data, 0x294c0)."""
        a_ = lin(p)
        head = bytes(mu.mem_read(a_, 64))
        if a_ not in cache or cache[a_][:64] != head:
            n = struct.unpack("<I", head[:4])[0]
            cache[a_] = bytes(mu.mem_read(a_, n))
        return cache[a_]

    def state_addr(d):
        return struct.unpack_from("<H", d, 0x7A8C)[0] * 16 + 0x4AA

    def buffer(d):
        seg, table, x0, y0, x1, y1 = struct.unpack_from("<6H", d, view.DESC)
        lines = struct.unpack_from(f"<{y1 + 1}H", d, table)
        step = lines[1] - lines[0]
        e = np.zeros((200, 320), np.uint8)
        for y, o in enumerate(lines):
            e[y, :step] = np.frombuffer(bytes(mu.mem_read(seg * 16 + o, step)), np.uint8)
        return e, step, y1 + 1

    def entry(off):
        def f(mu_, addr, size, _):
            sp = b.r('sp')
            ip, cs = struct.unpack("<HH", mu.mem_read(b.r('ss') * 16 + sp, 4))
            d = bytes(mu.mem_read(ds, 0x10000))
            e, _, _ = buffer(d)
            state = struct.unpack("<H", mu.mem_read(state_addr(d), 2))[0]
            waiting[cs * 16 + ip] = (off, d, e, state, sp)
            if off == 0x8939 and __import__("os").environ.get("DUMP_OBJ"):   # (DUMP_OBJ=1 : the objects drawn)
                k = 0x3C8F + 0x10                       # (V_LIST : words, -1 at the end)
                lst = []
                for j in range(64):
                    v = struct.unpack_from("<h", d, view.LIST + 2 * j)[0]
                    if v == -1:
                        break
                    lst.append(v)
                out = []
                for v in lst:
                    i = v // 2
                    w = lambda a_: struct.unpack_from("<h", d, a_ + v)[0]
                    pimg = struct.unpack_from("<I", d, 0xC754 + 2 * v)[0]
                    out.append((i, w(0xBD1A), w(0xBFF8), w(0xBB02), w(0xBEB2), w(0xB7CA), hex(pimg),
                                len(images(pimg)) if pimg >> 16 else 0))
                print("  objects", b.step, out)
            if last[0] is not None and off != 0x8818:     # has the buffer changed between two ?
                key = (last[0], off)
                between.setdefault(key, [0, 0])
                between[key][0] += 1
                ch = last[1] != e
                between[key][1] += bool(ch.any())
                if ch.any() and folder and between[key][1] <= 5:
                    from PIL import Image
                    ys, xs = np.nonzero(ch)
                    print(f"  between {FUNCTIONS[last[0]]} and {FUNCTIONS[off]} : {int(ch.sum())} pixels, "
                          f"x {xs.min()}-{xs.max()}, y {ys.min()}-{ys.max()}, couleurs "
                          f"{sorted(set(e[ch].tolist()))[:8]}")
                    pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
                    for name, im in (("1", last[1]), ("2", e)):
                        i = Image.fromarray(im[:81, :232]).convert("P")
                        i.putpalette(pal)
                        i.resize((464, 162), Image.NEAREST).save(folder / f"entre_{between[key][1]}_{name}.png")
            if ("r", cs * 16 + ip) not in hooks:
                hooks["r", cs * 16 + ip] = mu.hook_add(UC_HOOK_CODE, retour, None, cs * 16 + ip,
                                                          cs * 16 + ip)
        return f

    def retour(mu_, addr, size, _):
        if addr not in waiting:
            return
        off, d0, e0, etat0, sp = waiting.pop(addr)
        d1 = bytes(mu.mem_read(ds, 0x10000))
        e1, step, h = buffer(d1)
        if off != 0x8818:
            last[:] = [off, e1]
        etat1 = struct.unpack("<H", mu.mem_read(state_addr(d1), 2))[0]
        m = ia.Mem(d0, None)
        e = e0.copy()
        state = etat0
        if off == 0x8818:
            view.F_8818(m)
        elif off == 0x8897:
            view.F_8897(m, e, images)
        else:
            state = view.F_8939(m, e, images, etat0)
        st = stats[off]
        st[0] += 1
        near = max([m.w(view.SCL + bx) for bx in view.objects(m) if m.w(view.TYPE + bx) > 4] or [0])
        if folder and off == 0x8939 and (st[0] % 100 == 1 or near > nearest[0]):
            nearest[0] = max(nearest[0], near)        # view of the model (objects only)
            from PIL import Image
            pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
            i = Image.fromarray(e[:h, :step]).convert("P")
            i.putpalette(pal)
            i.resize((2 * step, 2 * h), Image.NEAREST).save(
                folder / (f"vue_{st[0]:05d}.png" if st[0] % 100 == 1 else "vue_proche.png"))
        dm = [x for x in ZONES if m.d[x] != d1[x]] + \
             [x for x in range(0x10000) if m.d[x] != d0[x] and m.d[x] != d1[x] and x not in ZONES]
        dp = int((e[:h, :step] != e1[:h, :step]).sum())
        if dm or state != etat1:
            st[1] += 1
            if st[1] <= 3:
                print(f"  {FUNCTIONS[off]} : memoire {[(hex(x), d1[x], m.d[x]) for x in dm[:8]]}"
                      f" state {etat1} / {state}")
        if dp:
            st[2] += 1
            if st[2] <= 3:
                ys, xs = np.nonzero(e[:h, :step] != e1[:h, :step])
                print(f"  {FUNCTIONS[off]} : {dp} pixels d'gap (x {xs.min()}-{xs.max()}, "
                      f"y {ys.min()}-{ys.max()}), step {b.step}")
                print("    objects (i, type, x, y, image, view, angle, scale, flags) :",
                      [(bx // 2, m.w(view.TYPE + bx), m.w(view.X + bx), m.w(view.Y + bx),
                        hex(m.l(view.IMG + 2 * bx) & 0xFFFFFFFF), m.w(view.VIEW + bx), m.w(view.ANGLE + bx),
                        m.w(view.SCL + bx), m.w(view.FLAGS + bx)) for bx in view.objects(m)
                       if m.w(view.TYPE + bx) not in (0, 2, 4)])
                if folder:
                    from PIL import Image
                    pal = bytes(min(255, v * 4 + v // 16) for v in b.dac)
                    for name, im in (("model", e), ("original", e1), ("before", e0)):
                        i = Image.fromarray(im[:h, :step]).convert("P")
                        i.putpalette(pal)
                        i.save(folder / f"{FUNCTIONS[off]}_{st[2]}_{name}.png")

    hooks = {}
    last, between = [None, None], {}
    nearest = [0]
    for off in FUNCTIONS:
        a_ = b.base * 16 + off - 0x1200
        hooks[off] = mu.hook_add(UC_HOOK_CODE, entry(off), None, a_, a_)
    p0, t0 = b.step, b.ticks
    keys = ["up", "down", "left", "right", "+", "-"]
    while b.step < p0 + npas and b.ticks < t0 + 8 * npas and b.done is None:
        if b.ticks % 20 == 0:
            b.mouse_state[0], b.mouse_state[1] = rnd.randint(60, 260), rnd.randint(30, 170)
        if b.ticks % 41 == 0 and auto is None:
            b.press(rnd.choice(keys), rnd.randint(4, 30))
        if auto is not None and auto >= 0 and b.step >= p0 + auto:
            b.press("a")
            auto = -1
        b.tick()
    print(f"{enemy} : {b.step - p0} step")
    for off, (n, fm, fp) in stats.items():
        print(f"  {off:06x} {FUNCTIONS[off]:<11} {n:5d} calls, {fm} gap(s) memoire, {fp} gap(s) pixels")
    for (a_, b_), (n, c) in between.items():
        print(f"  buffer changed between {FUNCTIONS[a_]} and {FUNCTIONS[b_]} : {c} times out of {n}")


if __name__ == "__main__":
    main()
