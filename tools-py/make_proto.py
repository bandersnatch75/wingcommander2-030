#!/usr/bin/env python3
# Data of the prototype of the engine (src/proto.s, docs/prototype.md) : scene of the worst screen of the flight,
# taken from the GOG copy (orig/gog/GAMEDAT) : front cockpit of PCSHIP.V00, 6 ships (37 views
# each), palette WC2PAL, stars, scenario of 250 steps (position, scale, view of each
# ship). Output : build/data/proto.bin (included by incbin : measuring prototype, never
# distributed) and build/data/proto.i (offsets and constants).
#
# Formats (big-endian) :
#   8-bit palette : 256 longs of the Videl ($RRGG00BB, 6 bits per component) ;
#   16-bit palette : 256 RGB565 words ;
#   cockpit : 320x200 bytes (index ; transparent = 0, black) ;
#   cockpit in the strip : number of segments (word), then per segment : y, x, length (words),
#     pixels (bytes, even length) ;
#   ship image : width, height, hot spot x, y (words), table of the lines (height words :
#     offset from the start of the image), then per line : number of segments (word), segments :
#     x, length (words), pixels (length rounded up to even) ;
#   scenario : STEP x NV entries of 8 bytes : x, y (screen of the hot spot), scale (8.8, 0x100 = 1,
#     like SUPERTM.DRV), image number (words) ; angles : STEP x NV words (roll, -DROT=1) ;
#   trig : |cos| and |sin| of SUPERTM.DRV (2 x 360 bytes) ; images also in the format of src/scale.i
#     (P_IMAGES_R).
import math
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent / "wc"))
from container import blocks
from images import collection, image, palette_wc2
import scale
from test_scale import image_preparee

G = Path(__file__).resolve().parents[1] / "orig/gog/GAMEDAT"
OUTPUT = Path(sys.argv[1] if len(sys.argv) > 1 else "build/data")
STRIP_Y0, STRIP_Y1 = 0, 135             # lines of the windows of the Ferret's front cockpit (PCSHIP.V00, block 0)
SHIPS = ["SHIP.V07", "SHIP.V00", "SHIP.V01", "SHIP.V03", "SHIP.V09", "SHIP.V10"]   # (fighters : 37 views in block 0)
VIEWS = 37
STEP = 250                                # 10 s at 25 steps/s
STARS = 100


def words(*v):
    return b"".join(int(x).to_bytes(2, "big", signed=True) for x in v)


def image_segments(im, gx, gy):
    """Image (index, -1 = transparent) -> bytes in the ship image format."""
    h, l = im.shape
    lines = []
    for y in range(h):
        segs = b""
        n = 0
        x = 0
        while x < l:
            if im[y, x] < 0:
                x += 1
                continue
            x0 = x
            while x < l and im[y, x] >= 0:
                x += 1
            px = bytes(im[y, x0:x].astype(np.uint8))
            segs += words(x0, x - x0) + px + (b"\0" if len(px) & 1 else b"")
            n += 1
        lines.append(words(n) + segs)
    header = 8 + 2 * h
    table, pos = [], header
    for li in lines:
        table.append(pos)
        pos += len(li)
    assert pos < 32768
    return words(l, h, gx, gy) + words(*table) + b"".join(lines)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pal = [tuple(int(c) for c in p) for p in palette_wc2(G / "WC2PAL")]
    pal8 = b"".join((((r & 0xFC) << 24) | ((g & 0xFC) << 16) | (b & 0xFC)).to_bytes(4, "big")
                    for r, g, b in pal)
    pal16 = b"".join((((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)).to_bytes(2, "big")
                     for r, g, b in pal)

    b0 = blocks((G / "PCSHIP.V00").read_bytes())[0][3]
    cock = image(b0, collection(b0)[0])[0]
    assert cock.shape == (200, 320)
    tr = cock < 0
    assert not tr[:STRIP_Y0].any() and not tr[STRIP_Y1 + 1:].any()
    cockpit = bytes(np.where(tr, 0, cock).astype(np.uint8))
    segs, nseg = b"", 0
    for y in range(STRIP_Y0, STRIP_Y1 + 1):
        x = 0
        while x < 320:
            if tr[y, x]:
                x += 1
                continue
            x0 = x
            while x < 320 and not tr[y, x]:
                x += 1
            px = bytes(cock[y, x0:x].astype(np.uint8))
            segs += words(y, x0, x - x0) + px + (b"\0" if len(px) & 1 else b"")
            nseg += 1
    cock_strip = words(nseg) + segs

    images, sizes, images_r = [], [], []
    for f in SHIPS:
        bl = blocks((G / f).read_bytes())
        for v in range(VIEWS):
            b = bl[0][3]
            o = collection(b)[v]
            im, gx, gy, _ = image(b, o)
            images.append(image_segments(im, gx, gy))
            images_r.append(image_preparee(b, o))
            sizes.append(im.shape)

    # scenario : a ship approaching until it fills the view (worst case), five others around
    rng = np.random.default_rng(1990)
    scen, angles = b"", b""
    worst_r, s_worst_r = 0, 0
    cx, cy = 160, (STRIP_Y0 + STRIP_Y1) // 2
    for t in range(STEP):
        a = 2 * math.pi * t / STEP
        for k in range(len(SHIPS)):
            if k == 0:
                scl = 0.3 + 1.9 * (0.5 - 0.5 * math.cos(a))        # 0.3 -> 2.2 -> 0.3
                x, y = cx + 40 * math.sin(a), cy + 10 * math.sin(2 * a)
            else:
                ph = a * (1 + 0.3 * k) + k
                scl = 0.25 + 0.5 * (0.5 + 0.5 * math.sin(ph + k))
                x = cx + (60 + 15 * k) * math.cos(ph)
                y = cy + (25 + 3 * k) * math.sin(1.3 * ph)
            view = (t // 4 + 7 * k) % VIEWS
            scen += words(round(x), round(y), round(scl * 256), k * VIEWS + view)
            ang = (37 * k + 20 + t * (2 + k)) % 360        # roll (ROT=1)
            if ang % 90 == 0:
                ang += 1
            angles += words(ang)
            if k == 0 and s_worst_r < round(scl * 256) < 0x100:
                worst_r, s_worst_r = t, round(scl * 256)
    stars, n_stars = b"", 0
    for _ in range(STARS):
        x, y = rng.integers(0, 320), rng.integers(STRIP_Y0, STRIP_Y1 + 1)
        c = rng.choice([15, 14, 13, 12])
        if tr[y, x]:                    # (under the opaque cockpit : never visible, removed)
            stars += words(x, y, c)
            n_stars += 1

    # dirty rectangles (-DDIRTY=1) : per line of the strip, the windows (x, n) and the opaque
    # segments of the cockpit in RGB565 (x, n, n words) ; table of the lines (offsets in words)
    def per_line(lines):
        table, body = [], b""
        for li in lines:
            table.append(2 * NLB + len(body))
            body += li
        return words(*table) + body
    NLB = STRIP_Y1 - STRIP_Y0 + 1
    pal16_l = [int.from_bytes(pal16[2 * i:2 * i + 2], "big") for i in range(256)]
    win_l, c16_l = [], []
    for y in range(STRIP_Y0, STRIP_Y1 + 1):
        win, c16, x = [], [], 0
        while x < 320:
            x0, t0 = x, tr[y, x]
            while x < 320 and tr[y, x] == t0:
                x += 1
            if t0:
                win.append(words(x0, x - x0))
            else:
                c16.append(words(x0, x - x0) + b"".join(pal16_l[int(v)].to_bytes(2, "big")
                                                      for v in cock[y, x0:x]))
        win_l.append(words(len(win)) + b"".join(win))
        c16_l.append(words(len(c16)) + b"".join(c16))
    windows, cock16 = per_line(win_l), per_line(c16_l)
    if len(cock16) >= 32768:        # (word offsets : too big for the Ferret's strip ; only -DDIRTY=1 reads it)
        cock16 = b""

    pieces = [("PAL8", pal8), ("PAL16", pal16), ("COCKPIT", cockpit),
                ("COCK_STRIP", cock_strip), ("SCENARIO", scen), ("STARS", stars),
                ("ANGLES", angles), ("TRIG", bytes(sum(scale.tables_trigo(), []))),
                ("WINDOWS", windows), ("COCK16", cock16)]
    payload, consts, pos = b"", [], 0
    for name, m in pieces:
        consts.append(f"P_{name}\tequ\t{pos}")
        payload += m + (b"\0" if len(m) & 1 else b"")
        pos = len(payload)
    consts.append(f"P_IMAGES\tequ\t{pos}")      # table of the offsets (longs) of the images
    table = b""
    pos_im = pos + 4 * len(images)
    body = b""
    for im in images:
        table += (pos_im + len(body)).to_bytes(4, "big")
        body += im
    payload += table + body
    consts.append(f"P_IMAGES_R\tequ\t{len(payload)}")   # images in the format of src/scale.i
    table, body = b"", b""
    pos_im = len(payload) + 4 * len(images_r)
    for im in images_r:
        table += (pos_im + len(body)).to_bytes(4, "big")
        body += im
    payload += table + body
    consts += [f"P_SIZE\tequ\t{len(payload)}", f"STRIP_Y0\tequ\t{STRIP_Y0}",
               f"STRIP_Y1\tequ\t{STRIP_Y1}", f"NV\t\tequ\t{len(SHIPS)}", f"STEP\t\tequ\t{STEP}",
               f"NSTARS\tequ\t{n_stars}", f"WORST_R\t\tequ\t{worst_r}"]
    (OUTPUT / "proto.bin").write_bytes(payload)
    (OUTPUT / "proto.i").write_text("; proto.i - generated by tools-py/make_proto.py\n" +
                                    "\n".join(consts) + "\n")
    print(f"proto.bin : {len(payload)} bytes ; {len(images)} images, largest "
          f"{max(t[1] for t in sizes)}x{max(t[0] for t in sizes)} ; cockpit : {nseg} segments "
          f"in the strip ; WORST_R = {worst_r} (ship 0 reduced at its largest, s = {s_worst_r:#x})")


if __name__ == "__main__":
    main()
