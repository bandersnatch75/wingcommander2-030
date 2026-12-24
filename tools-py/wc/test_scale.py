#!/usr/bin/env python3
# Test of src/scale.i (68030) against the model scale.py (itself checked against the original) :
#   test_scale.py case [N] [SEED] [SMIN SMAX [STRAIGHT]] : draws N cases (scales from SMIN to SMAX - 1 ;
#     STRAIGHT = 1 : 30 % of angles 0, 90, 180, 270) of turned reduction (images of the GOG copy,
#     scales, angles, mirrors, clippings, state) -> build/data/echt.bin (included by ECHT.PRG,
#     never distributed) and build/data/scale_t_cases.json ;
#   test_scale.py compare [BPP] : reads emu/hd/ECHT.BIN (written by ECHT.PRG : per case, the buffer
#     then the state) and compares case by case with the model.
# Format of echt.bin (big-endian) : number of cases (word), |cos| then |sin| (2 x 360 bytes),
# cases (24 bytes : offset of the image (long), x, y, s, angle, flags, x0, y0, x1, y1, state),
# images in the prepared format of scale.i (extents right, left, top, bottom ; segments n, x, y,
# pixels rounded up to even ; 0).
import json
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import scale
from container import blocks
from images import collection, image, word

ROOT = scale._ROOT
G = ROOT / "orig/gog/GAMEDAT"
DATA = ROOT / "build/data"
L, H = 320, 200


def words(*v):
    return b"".join(int(x).to_bytes(2, "big", signed=x < 0) for x in v)


def image_preparee(block, o):
    """Prepared format (scale.i) : segments in the order of the lines, without RLE."""
    segs = scale.lines(block, o)
    ys = [y for y, _, _ in segs]
    assert ys == sorted(ys), "segments out of the order of the lines"
    out = words(*(word(block, o + 2 * j, True) for j in range(4)))
    for y, x, px in segs:
        out += words(len(px), x, y) + px + (b"\0" if len(px) & 1 else b"")
    return out + words(0)


def images():
    bls = []
    for f in ["SHIP.V00", "SHIP.V07", "SHIP.V18", "SHIP.V20", "OBJECTS.VGA"]:
        for _, _, _, b, _ in blocks((G / f).read_bytes()):
            if b and collection(b) and all(image(b, o)[0].shape[1] < 256 for o in collection(b)):
                bls.append((f, b))
    return bls


def shoot(n, seed, smin=2, smax=256, rights=0):
    rng = np.random.default_rng(seed)
    bls = images()
    case = []
    for k in range(n):
        j = int(rng.integers(len(bls)))
        idx = int(rng.integers(len(collection(bls[j][1]))))
        a = int(rng.choice([a for a in range(1, 360) if a % 90]))
        if rights and rng.random() < 0.3:      # angles 0, 90, 180, 270
            a = int(rng.choice([0, 90, 180, 270]))
        c = dict(block=j, index=idx, s=int(rng.integers(smin, smax)), angle=a,
                 flags=int(rng.choice([0, 0x10, 0x20, 0x30])), state=int(rng.choice([0, 2])))
        r = rng.random()
        if r < 0.3:                             # without clipping (full screen)
            c["clip"] = [0, 0, L - 1, H - 1]
            c["x"], c["y"] = int(rng.integers(40, 280)), int(rng.integers(30, 170))
        else:                                   # any rectangle, position near an edge
            cl = [int(rng.integers(20, 150)), int(rng.integers(10, 90)), int(rng.integers(160, 300)),
                  int(rng.integers(100, 190))]
            c["clip"] = cl
            c["x"] = int(rng.choice([cl[0], cl[2]]) + rng.integers(-40, 40))
            c["y"] = int(rng.choice([cl[1], cl[3]]) + rng.integers(-40, 40))
        case.append(c)
    return case


def write_case(n, seed, smin=2, smax=256, rights=0):
    case = shoot(n, seed, smin, smax, rights)
    bls = images()
    COS, SIN = scale.tables_trigo()
    head = words(len(case)) + bytes(COS) + bytes(SIN)
    imgs, offs = b"", {}
    for c in case:
        key = (c["block"], c["index"])
        if key not in offs:
            offs[key] = len(imgs)
            b = bls[c["block"]][1]
            imgs += image_preparee(b, collection(b)[c["index"]])
    base = len(head) + 24 * len(case)
    body = b""
    for c in case:
        body += (base + offs[(c["block"], c["index"])]).to_bytes(4, "big")
        body += words(c["x"], c["y"], c["s"], c["angle"], c["flags"], *c["clip"], c["state"])
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "echt.bin").write_bytes(head + body + imgs)
    (DATA / "scale_t_cases.json").write_text(json.dumps(case))
    print(f"{len(case)} cases, {len(offs)} images, {len(head + body + imgs)} bytes")


def expected(c, bls):
    b = bls[c["block"]][1]
    scrn = np.full((H, L), 0xFF, np.uint8)
    e = scale.draw(scrn, b, c["index"], c["x"], c["y"], c["s"], c["angle"], c["flags"],
                         tuple(c["clip"]), c["state"])
    return scrn, e


def compare(bpp=1):
    case = json.loads((DATA / "scale_t_cases.json").read_text())
    bls = images()
    raw = (ROOT / "emu/hd/ECHT.BIN").read_bytes()
    size = L * H * bpp + 2
    if len(raw) != size * len(case):
        print(f"ECHT.BIN : {len(raw)} bytes, {size * len(case)} expected (program interrupted ?)")
    wrong = 0
    n = min(len(case), len(raw) // size)
    for k in range(n):
        block = raw[k * size:(k + 1) * size]
        if bpp == 1:
            me = np.frombuffer(block[:-2], np.uint8).reshape(H, L)
        else:
            me = np.frombuffer(block[:-2], ">u2").reshape(H, L).astype(np.int32)
        e68 = int.from_bytes(block[-2:], "big")
        ref, e = expected(case[k], bls)
        d = int((me != ref).sum())
        if d or e68 != e:
            wrong += 1
            if wrong <= 5:
                ys, xs = np.nonzero(me != ref)
                c = case[k]
                print(f"  case {k} : {d} pixels, state {e68} (expected {e}) ; {c}" +
                      (f" ; zone x {xs.min()}-{xs.max()} y {ys.min()}-{ys.max()}" if d else ""))
    print(f"{n} cases compared, {wrong} with a gap")
    return wrong


if __name__ == "__main__":
    if sys.argv[1] == "case":
        a = [int(v) for v in sys.argv[2:]]
        write_case(*(a + [200, 1][len(a):]))
    else:
        sys.exit(1 if compare(int(sys.argv[2]) if len(sys.argv) > 2 else 1) else 0)
