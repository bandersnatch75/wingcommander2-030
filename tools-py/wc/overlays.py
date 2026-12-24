#!/usr/bin/env python3
# VROOMM overlays of WC.EXE (Turbo C++) : stubs in the image (paragraph starting with
# int 3Fh) : +0 CD 3F, +2 (word), +4 offset of the code in the overlay area (32 bits), +8 size of the
# code, +A size of the relocations, +C number of entry points ; entry points at +0x20, 5
# bytes each : CD 3F, offset of the function in the code of the overlay, 00.
# Code of the overlay : file = start FBOV + 0x10 + offset (checked by the prologues 55 8B EC).
# Relocations of an overlay : 'rel' bytes after its code, words = offsets of the segments to relocate.
# These raw segments are selectors : selector / 8 = index into the table of the segments
# (header FBOV : +8 file offset of the table, +C number of entries ; 8 bytes per entry, +0
# paragraph in the image). A stub paragraph = call of the overlay by its entry point.
# Usage : overlays.py [WC.EXE] : list (segment of the stub, file offset, size, entries).
#         overlays.py WC.EXE calls ADR : far calls of the overlay that contains ADR.
import re, struct, sys

HDR = 0x1A00        # header of WC2.EXE, SO1.EXE, SO2.EXE (WC.EXE : 0x1200)

def overlays(d):
    F = d.index(b"FBOV", HDR)
    img = d[HDR:F]
    res = []
    for m in re.finditer(re.escape(b"\xcd\x3f"), img):
        a = m.start()
        if a % 16:
            continue
        off, size, rel, n = struct.unpack("<IHHH", img[a + 4:a + 14])
        if size == 0 or F + 0x10 + off + size > len(d) or img[a + 0x20:a + 0x22] != b"\xcd\x3f":
            continue  # wrong stub (entry points of another stub)
        entries = []
        for k in range(n):
            e = a + 0x20 + 5 * k
            if img[e:e + 2] != b"\xcd\x3f":
                break
            entries.append(struct.unpack("<H", img[e + 2:e + 4])[0])
        res.append(dict(seg=a // 16, file_off=F + 0x10 + off, size=size, rel=rel, entries=entries))
    return res

def find(ovs, file_addr):
    for o in ovs:
        if o["file_off"] <= file_addr < o["file_off"] + o["size"]:
            return o
    return None

def segments(d):
    F = d.index(b"FBOV", HDR)
    table, n = struct.unpack("<II", d[F + 8:F + 16])
    return [struct.unpack("<H", d[table + 8 * i:table + 8 * i + 2])[0] for i in range(n)]

def target(d, sel, off, ovs=None, segs=None):
    # file offset of the far call sel:off written in the code of an overlay
    ovs = ovs or overlays(d)
    p = (segs or segments(d))[sel // 8]
    for o in ovs:
        if o["seg"] == p:
            return o["file_off"] + o["entries"][(off - 0x20) // 5]
    return HDR + p * 16 + off

def calls(d, o):
    # [(file offset of the instruction, sel, off, target)] of the relocated lcalls of overlay o
    ovs, segs = overlays(d), segments(d)
    c = d[o["file_off"]:o["file_off"] + o["size"]]
    over = o["file_off"] + o["size"]
    res = []
    for x in sorted(struct.unpack(f"<{o['rel'] // 2}H", d[over:over + o["rel"]])):
        if x >= 3 and c[x - 3] == 0x9A:
            off, sel = struct.unpack("<HH", c[x - 2:x + 2])
            res.append((o["file_off"] + x - 3, sel, off, target(d, sel, off, ovs, segs)))
    return res

if __name__ == "__main__":
    d = open(sys.argv[1] if len(sys.argv) > 1 else "orig/gog/WC2.EXE", "rb").read()
    if len(sys.argv) > 3 and sys.argv[2] == "calls":
        for a, sel, off, c in calls(d, find(overlays(d), int(sys.argv[3], 16))):
            print(f"{a:06x}  lcall {sel:#x}:{off:#x} -> {c:06x}")
        sys.exit()
    ovs = overlays(d)
    for o in ovs:
        begin = d[o["file_off"]:o["file_off"] + 3].hex()
        print(f"seg {o['seg']:04x} file {o['file_off']:06x} code {o['size']:5d} rel {o['rel']:4d} "
              f"entries {len(o['entries']):3d} begin {begin}")
    print(len(ovs), "overlays,", sum(o["size"] for o in ovs), "bytes of code")
