#!/usr/bin/env python3
# Images of Wing Commander II (the format of Wing Commander : blocks "C1" of the .VGA / .Vnn containers, see docs/analysis.md) :
# a block = collection : size (32 bits), table of 32-bit offsets (up to the first offset) ;
# an image = 4 words (right, left, top, bottom : extent around the hot spot), then
# lines : key (16 bits ; 0 = end ; length = key >> 1 ; bit 0 = RLE line), x, y (16 bits
# signed, relative to the hot spot), then the pixels : raw (length bytes), or RLE : byte b,
# b odd -> b >> 1 times the next byte, b even -> b >> 1 literal bytes.
# Usage : images.py FILE [output.png] : sheet of all the images (palette WC2PAL).
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from container import blocks

def word(d, i, sign=False):
    return int.from_bytes(d[i:i + 2], "little", signed=sign)

def collection(b):
    """Offsets of the elements of a collection block, or None if it is not one."""
    if len(b) < 8 or int.from_bytes(b[:4], "little") != len(b):
        return None
    first = int.from_bytes(b[4:8], "little")
    if first < 8 or first > len(b) or first % 4:
        return None
    offs = [int.from_bytes(b[i:i + 4], "little") for i in range(4, first, 4)]
    return offs if all(o <= len(b) for o in offs) else None

def image(b, o):
    """Decodes the image at offset o : (index array, -1 = transparent ; hot spot x, y)."""
    dr, ga, ha, ba = (word(b, o + 2 * k, True) for k in range(4))
    l, h = ga + dr + 1, ha + ba + 1
    if not (0 < l <= 640 and 0 < h <= 480):
        raise ValueError(f"etendue {dr},{ga},{ha},{ba}")
    img = np.full((h, l), -1, np.int16)
    i = o + 8
    while True:
        key = word(b, i)
        if key == 0:
            break
        x, y = word(b, i + 2, True), word(b, i + 4, True)
        i += 6
        n = key >> 1
        if key & 1:
            px = bytearray()
            while len(px) < n:
                c = b[i]; i += 1
                if c & 1:
                    px += bytes([b[i]]) * (c >> 1); i += 1
                else:
                    px += b[i:i + (c >> 1)]; i += c >> 1
        else:
            px = b[i:i + n]; i += n
        img[y + ha, x + ga:x + ga + n] = np.frombuffer(bytes(px[:n]), np.uint8)
    return img, ga, ha, i

def palette_ilbm(path):
    d = Path(path).read_bytes()
    i = d.index(b"CMAP")
    n = int.from_bytes(d[i + 4:i + 8], "big")
    return np.frombuffer(d[i + 8:i + 8 + n], np.uint8).reshape(-1, 3)

def palette_wc2(path):
    """WC2PAL : 256 RGB colours of 8 bits, then a table of 256 bytes (role to find)."""
    return np.frombuffer(Path(path).read_bytes()[:768], np.uint8).reshape(-1, 3)

def sheet(imgs, pal, span=640):
    from PIL import Image
    x = y = hl = 0
    places = []
    for im in imgs:
        h, l = im.shape
        if x + l > span:
            x, y, hl = 0, y + hl + 2, 0
        places.append((x, y)); x += l + 2; hl = max(hl, h)
    H = y + hl
    rgb = np.zeros((max(H, 1), span, 3), np.uint8); rgb[:] = (40, 0, 40)
    for im, (x, y) in zip(imgs, places):
        m = im >= 0
        zone = rgb[y:y + im.shape[0], x:x + im.shape[1]]
        zone[m] = pal[im[m]]
    return Image.fromarray(rgb)

if __name__ == "__main__":
    f = Path(sys.argv[1])
    pal = palette_wc2(f.parent / "WC2PAL")
    imgs, err = [], 0
    for n, (off, ind, lb, b, ok) in enumerate(blocks(f.read_bytes())):
        offs = collection(b) if b else None
        if not offs:
            print(f"block {n}: not a collection ({len(b)} bytes, start {b[:12].hex()})"); continue
        for o in offs:
            try:
                imgs.append(image(b, o)[0])
            except Exception as e:
                err += 1
                if err < 4: print(f"block {n} image a {o:#x}: {e}")
    print(f"{len(imgs)} images, {err} errors")
    if len(sys.argv) > 2 and imgs:
        sheet(imgs, pal).save(sys.argv[2])
