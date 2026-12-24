#!/usr/bin/env python3
# Executes the original code of scaling / rotation of the images (SUPERTM.DRV of the player's
# copy, block 0 = VGA chunky, entry 0x15e9) in a 16-bit x86 emulator (Unicorn), on our
# own calls : exact reference for the reimplementation (docs/analysis.md, "Scaling of the images").
#
# Call (C convention, far return) : f(desc, x, y, image_off, image_seg, index, angle,
# scale, flags). desc (near, in DS) : segment of the buffer, table of the lines (offsets in
# the buffer, read through SS:BP), clip x0, y0, x1, y1. image : "collection" block (see images.py),
# index : number of the image in the block. scale : 0x100 = 1. angle : degrees.
# The callback cs:[0xc] (locking of a resource : pointer -> pointer) is replaced by a
# stub that returns the pointer received.
import struct
import sys
from pathlib import Path
import numpy as np
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS,
                               UC_X86_REG_SP, UC_X86_REG_IP, UC_X86_REG_BP)

sys.path.insert(0, str(Path(__file__).parent))
from container import blocks

SEG_PILOT = 0x1000      # code of the driver
SEG_STUB = 0x3000       # stub of the callback, return address
SEG_DATA = 0x4000     # DS = SS : descriptor, table of the lines, stack
SEG_IMAGE = 0x5000       # image block (64 KB at most)
SEG_SCREEN = 0xA000       # buffer 320x200
L, H = 320, 200


class Pilot:
    def __init__(self, path_drv, block=0, recall=0xC):
        """recall : place of the pointer of the locking callback (SUPERTM : cs:[0xC], TM : cs:[0x2E])."""
        self.code = blocks(Path(path_drv).read_bytes())[block][3]
        self.mu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.mu.mem_map(0, 0x100000)
        self.mu.mem_write(SEG_PILOT * 16, self.code)
        # stub : push bp / mov bp,sp / mov ax,[bp+6] / mov dx,[bp+8] / pop bp / retf ; then hlt
        stub = bytes.fromhex("55 8b ec 8b 46 06 8b 56 08 5d cb".replace(" ", "")) + b"\xf4"
        self.mu.mem_write(SEG_STUB * 16, stub)
        self.mu.mem_write(SEG_PILOT * 16 + recall, struct.pack("<HH", 0, SEG_STUB))
        self.over = SEG_STUB * 16 + len(stub) - 1      # hlt = return address
        # descriptor and table of the lines
        self.desc = 0x100
        self.table = 0x200
        self.mu.mem_write(SEG_DATA * 16 + self.table, struct.pack(f"<{H}H", *[L * y for y in range(H)]))

    def draw(self, block_images, index, x, y, scale=0x100, angle=0, flag_bits=0,
                 clip=(0, 0, L - 1, H - 1), bg=0xFF, scrn=None, state=None, colour=None, tm=None):
        """state : value to put into cs:[0x4aa] before the call (flag of secondary step of the
        rotation, kept from one call to the next by the original) ; self.state : its value after.
        colour : clearing entry ; tm : address of an entry of TM.DRV (driver built with
        recall=0x2E) : image without scale (0xe86) or clearing of its rectangle (0x17cc)."""
        mu = self.mu
        assert len(block_images) < 0x10000
        mu.mem_write(SEG_IMAGE * 16, bytes(block_images))
        mu.mem_write(SEG_SCREEN * 16, bytes([bg]) * (L * H) if scrn is None else
                     bytes(np.asarray(scrn, np.uint8)))
        mu.mem_write(SEG_DATA * 16 + self.desc,
                     struct.pack("<6H", SEG_SCREEN, self.table, *[c & 0xFFFF for c in clip]))
        mu.mem_write(SEG_PILOT * 16, b"\0\0")                  # cs:[0] : driver free
        if state is not None:
            mu.mem_write(SEG_PILOT * 16 + 0x4AA, struct.pack("<H", state))
        args = [self.desc, x, y, 0, SEG_IMAGE, index, angle, scale, flag_bits]
        if colour is not None:             # entry 1 (0x1532) : clearing of the box
            args.append(colour)
        entry = 0x15E9 if colour is None else 0x1532
        if tm is not None:                  # driver TM.DRV : (desc, x, y, image, index[, colour])
            entry = tm
            args = args[:6] + ([] if colour is None else [colour])
        sp = 0xFF00
        self._args = args
        stack = struct.pack("<HH", (self.over - SEG_STUB * 16), SEG_STUB) + \
            struct.pack(f"<{len(args)}H", *[a & 0xFFFF for a in args])
        sp -= len(stack)
        mu.mem_write(SEG_DATA * 16 + sp, stack)
        for r, v in ((UC_X86_REG_CS, SEG_PILOT), (UC_X86_REG_DS, SEG_DATA),
                     (UC_X86_REG_ES, SEG_DATA), (UC_X86_REG_SS, SEG_DATA),
                     (UC_X86_REG_SP, sp), (UC_X86_REG_BP, 0)):
            mu.reg_write(r, v)
        mu.emu_start(SEG_PILOT * 16 + entry, self.over, count=20_000_000)
        self.state = struct.unpack("<H", mu.mem_read(SEG_PILOT * 16 + 0x4AA, 2))[0]
        return np.frombuffer(mu.mem_read(SEG_SCREEN * 16, L * H), np.uint8).reshape(H, L).copy()


if __name__ == "__main__":
    # trial : view 0 of SHIP.V04 at a few scales -> PNG sheet
    from PIL import Image
    root = Path(__file__).resolve().parents[2]
    p = Pilot(root / "orig/gog/GAMEDAT/SUPERTM.DRV")
    b = blocks((root / "orig/gog/GAMEDAT/SHIP.V04").read_bytes())[0][3]
    output = []
    for e in (0x100, 0xC0, 0x80, 0x40, 0x180):
        output.append(p.draw(b, 0, 160, 100, scale=e))
    im = np.vstack(output)
    Image.fromarray(np.where(im == 0xFF, 40, im).astype(np.uint8)).save(sys.argv[1] if len(sys.argv) > 1 else "supertm.png")
    print("ok")
