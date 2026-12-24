#!/usr/bin/env python3
# SCENE.IN (make_scene.py : the PC's memory at a scene's start, from the bench) as a recipe the installer can follow (src/install.i) :
# the memory 0-A0000 covered by pieces of the player's copy (WC2.EXE's image relocated at the bench's segment, WC2.EXE's bytes (overlays),
# GAMEDAT's blocks and files), the rest literal bytes (the whole file : DS, sp, the DAC too).
# Usage : scene_recipe.py IN OUT.json (stats printed ; apply() rebuilds the file from it, checked).
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from container import blocks

ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "orig/gog/GAMEDAT"
EXE = (ROOT / "orig/gog/WC2.EXE").read_bytes()
BASE = 0x830                                            # (bench.SEG_PSP + 10h : the image's segment)
K = 12                                                  # (a piece : 12 bytes at least : audit_release's window)


def image():
    sig, last, pages, nrel, hdr = struct.unpack_from("<5H", EXE)
    img = bytearray(EXE[hdr * 16:(pages - 1) * 512 + last if last else pages * 512])
    relo = struct.unpack_from("<H", EXE, 0x18)[0]
    for k in range(nrel):
        o, sg = struct.unpack_from("<HH", EXE, relo + 4 * k)
        a = sg * 16 + o
        struct.pack_into("<H", img, a, (struct.unpack_from("<H", img, a)[0] + BASE) & 0xFFFF)
    return bytes(img)


def sources():
    """[(name, bytes)] : the image, WC2.EXE, each GAMEDAT file's blocks (decompressed) and the file."""
    out = [("image", image()), ("exe", EXE)] + [(n, (ROOT / "orig/gog" / n).read_bytes()) for n in ("SO1.EXE", "SO2.EXE")]
    for p in sorted(G.iterdir()):
        raw = p.read_bytes()
        try:
            bl = blocks(raw)
        except Exception:
            bl = None
        for k, x in enumerate(bl or []):
            if len(x[3]) >= K and x[1] in (0x01, 0x20):
                out.append((f"{p.name}:{k}", bytes(x[3])))
        out.append((p.name, raw))
    return out


def cover(mem, srcs):
    """Greedy : at each byte not zero, the longest piece of a source (K bytes at least) -> [(at, n, src, offset)], the literal bytes."""
    blob, starts = b"".join(s for _, s in srcs), []
    at = 0
    for n, s in srcs:
        starts.append(at)
        at += len(s)
    import bisect
    pieces, lit, i = [], [], 0
    hint = {}
    while i < len(mem):
        if mem[i] == 0:
            i += 1
            continue
        key = bytes(mem[i:i + K])
        best = None
        if len(key) == K and len(set(key)) > 1:
            j = blob.find(key)
            tries = 0
            while j >= 0 and tries < 64:
                k = bisect.bisect_right(starts, j) - 1
                lim = starts[k] + len(srcs[k][1])
                n, gaps = K, []
                while i + n < len(mem) and j + n < lim:
                    if mem[i + n] == blob[j + n]:
                        n += 1
                        continue
                    for g in (1, 2):                    # (a fixup : 1 or 2 bytes changed, 8 the same after them)
                        e = n + g
                        if j + e + 8 <= lim and mem[i + e:i + e + 8] == blob[j + e:j + e + 8]:
                            gaps.append((i + n, g))
                            n = e + 8
                            break
                    else:
                        break
                if best is None or n > best[0]:
                    best = (n, k, j - starts[k], gaps)
                if n > 4096:
                    break
                j = blob.find(key, j + 1)
                tries += 1
        if best:
            pieces.append((i, best[0], srcs[best[1]][0], best[2]))
            for a, g in best[3]:
                lit += range(a, a + g)
            i += best[0]
        else:
            lit.append(i)
            i += 1
    return pieces, lit


def apply(recipe, srcs=None):
    """The file from a recipe : zeros, the pieces, the literal bytes."""
    srcs = dict(srcs or sources())
    out = bytearray(recipe["size"])
    for at, n, name, off in recipe["pieces"]:
        out[at:at + n] = srcs[name][off:off + n]
    for at, hx in recipe["literal"]:
        b = bytes.fromhex(hx)
        out[at:at + len(b)] = b
    return bytes(out)


def main():
    import json
    d = Path(sys.argv[1]).read_bytes()
    srcs = sources()
    pieces, lit = cover(d, srcs)
    blob, starts, at = b"".join(x for _, x in srcs), [], 0
    for _, x in srcs:
        starts.append(at)
        at += len(x)
    import bisect
    ls, lit = set(lit), sorted(lit)
    for a in lit:                                       # (any window of 12 bytes left that the original has, zeros included : a piece too)
        if a in ls and all(x in ls or d[x] == 0 for x in range(a, a + K)) and a + K <= len(d):
            w = d[a:a + K]
            if len(set(w)) >= 8:
                j = blob.find(w)
                if j >= 0:
                    k = bisect.bisect_right(starts, j) - 1
                    pieces.append((a, K, srcs[k][0], j - starts[k]))
                    ls -= set(range(a, a + K))
    lit = sorted(ls)
    runs, s0 = [], None
    lit.sort()
    for a in lit:
        if s0 is None or a != e + 1:
            if s0 is not None:
                runs.append((s0, e + 1))
            s0 = a
        e = a
    if s0 is not None:
        runs.append((s0, e + 1))
    recipe = {"size": len(d), "pieces": pieces, "literal": [(a, d[a:b].hex()) for a, b in runs]}
    assert apply(recipe, srcs) == d
    Path(sys.argv[2]).write_text(json.dumps(recipe))
    by = {}
    for at, n, name, off in pieces:
        by[name.split(":")[0]] = by.get(name.split(":")[0], 0) + n
    print(f"{sys.argv[1]} : {len(pieces)} pieces, {sum(p[1] for p in pieces):#x} bytes ; literal {len(lit):#x} bytes in {len(runs)} runs")


if __name__ == "__main__":
    main()
