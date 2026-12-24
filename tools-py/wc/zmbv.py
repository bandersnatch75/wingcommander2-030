#!/usr/bin/env python3
# Reading of the DOSBox videos (AVI, codec ZMBV, 8 bits per pixel) and measure of the frame rate of a
# game : DOSBox records each VGA frame (70 Hz) ; we count the frames where the image has changed.
# ZMBV (dosbox zmbv.cpp) : flags byte (bit 0 = key frame, bit 1 = palette changed) ;
# key frame : 6 bytes (version, compression 1 = zlib, format 4 = 8 bits, width and height of the
# blocks), then zlib stream (a single stream, reset at each key frame) : palette 768 bytes +
# pixels. Delta frame : [palette XOR 768 bytes], table of 2 bytes per block (dx, dy : vector =
# signed byte >> 1 ; bit 0 of dx = XOR data present), aligned on 4, then the XORs of the blocks.
# Usage : zmbv.py FILE.avi [-p FOLDER] (one PNG image per second, to spot the passages)
import struct, sys, zlib
from pathlib import Path
import numpy as np

def chunks_video(d):
    """Data of the video frames ('00dc') of the list 'movi', in order, and duration of a frame."""
    us = struct.unpack("<I", d[0x20:0x24])[0]
    i = d.index(b"movi") + 4
    out = []
    while i + 8 <= len(d):
        cid, size = d[i:i + 4], struct.unpack("<I", d[i + 4:i + 8])[0]
        if cid == b"LIST":
            i += 12; continue
        if cid == b"idx1":
            break
        if cid[2:] == b"dc":
            out.append(d[i + 8:i + 8 + size])
        i += 8 + size + (size & 1)
    return out, us

def decode(frames, l=320, h=200):
    image = np.zeros((h, l), np.uint8)
    pal = np.zeros(768, np.uint8)
    z = None; bl = bh = 16
    for t in frames:
        if not t:
            yield image, pal; continue
        ind = t[0]
        if ind & 1:
            _, _, comp, fmt, bl, bh = t[1:7]
            assert comp == 1 and fmt == 4, (comp, fmt)
            z = zlib.decompressobj()
            raw = z.decompress(t[7:])
            pal = np.frombuffer(raw[:768], np.uint8).copy()
            image = np.frombuffer(raw[768:768 + l * h], np.uint8).reshape(h, l).copy()
            yield image, pal; continue
        raw = z.decompress(t[1:])
        p = 0
        if ind & 2:
            pal ^= np.frombuffer(raw[:768], np.uint8); p = 768
        nx, ny = (l + bl - 1) // bl, (h + bh - 1) // bh
        n = nx * ny
        vec = np.frombuffer(raw[p:p + 2 * n], np.int8).reshape(n, 2)
        p += (2 * n + 3) & ~3
        M = 16  # margin of zeros around the previous image (the vectors may go out of it)
        prev = np.zeros((h + 2 * M, l + 2 * M), np.uint8); prev[M:M + h, M:M + l] = image
        image = image.copy()
        for k in range(n):
            by, bx = divmod(k, nx)
            x0, y0 = bx * bl, by * bh
            w, hh = min(bl, l - x0), min(bh, h - y0)
            dx, dy = int(vec[k, 0]), int(vec[k, 1])
            vx, vy = dx >> 1, dy >> 1
            if vx or vy:
                image[y0:y0 + hh, x0:x0 + w] = prev[M + y0 + vy:M + y0 + vy + hh, M + x0 + vx:M + x0 + vx + w]
            if dx & 1:
                block = np.frombuffer(raw[p:p + w * hh], np.uint8).reshape(hh, w)
                image[y0:y0 + hh, x0:x0 + w] ^= block
                p += w * hh
        yield image, pal

if __name__ == "__main__":
    f = Path(sys.argv[1])
    folder = Path(sys.argv[sys.argv.index("-p") + 1]) if "-p" in sys.argv else None
    frames, us = chunks_video(f.read_bytes())
    hz = 1e6 / us
    print(f"{f.name} : {len(frames)} frames a {hz:.2f} Hz ({len(frames) / hz:.1f} s)")
    prev = None; changes = []
    for n, (im, pal) in enumerate(decode(frames)):
        if prev is not None and not np.array_equal(im, prev):
            changes.append(n)
        if folder and n % round(hz) == 0:
            from PIL import Image
            folder.mkdir(parents=True, exist_ok=True)
            rgb = pal.reshape(256, 3)[im]
            rgb = (rgb.astype(np.uint16) * 255 // 63).astype(np.uint8) if pal.max() < 64 else rgb
            Image.fromarray(rgb).save(folder / f"{f.stem}_{n // round(hz):03d}s.png")
        prev = im
    ch = np.array(changes)
    print("seconde : frames changees")
    sec = np.bincount((ch / hz).astype(int), minlength=int(len(frames) / hz) + 1)
    print(" ".join(f"{s}:{c}" for s, c in enumerate(sec)))
    if len(ch) > 1:
        gaps = np.diff(ch)
        v, c = np.unique(gaps, return_counts=True)
        print("gaps between changes (frames of 70 Hz) :", dict(zip(v.tolist(), c.tolist())))
