#!/usr/bin/env python3
# Memory of the PC for the models of the display (cockpit, texts, instruments) : the whole first MB
# (the DGROUP, the screen buffers, the images and fonts loaded in the heap), with the
# accesses of ia.Mem on the DGROUP. The graphics drivers (pilots.py) write into the buffers
# described by a descriptor of the DGROUP : segment, table of the lines (offsets, in the DGROUP),
# clipping x0, y0, x1, y1.
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import ia  # noqa: E402

L, H = 320, 200


class MemPC(ia.Mem):
    def __init__(self, ram, ds, tables=None):
        super().__init__(b"", tables)
        self.ram = ram if isinstance(ram, bytearray) else bytearray(ram)
        self.ds = ds
        self.d = memoryview(self.ram)[ds * 16:ds * 16 + 0x10000]

    def boundary(self, off, *args):
        """Function of the original outside the model (loading of a block 0x72db, memory 0x10612, buffer of
        the view 0xdc35 / 0xe101) : its writes into memory, recorded on the original (check_pc.py), are
        replayed ; returns dx:ax. On the Falcon : loading by handle, fixed buffers."""
        e = next(self.boundaries, None) if getattr(self, "boundaries", None) is not None else None
        if e is None or e[0] != off:
            raise ia.NotModelled("boundary 0x%x" % off)
        for a, v in e[1]:
            self.ram[a] = v
        return e[2]

    # --- far memory (pointer seg:off as a long : seg << 16 | off) ---
    def lin(self, p):
        return (((p >> 16) & 0xFFFF) * 16 + (p & 0xFFFF)) & 0xFFFFF

    def fb(self, p, k=0):
        return self.ram[(self.lin(p) + k) & 0xFFFFF]

    def fw(self, p, k=0):
        a = (self.lin(p) + k) & 0xFFFFF
        return self.ram[a] | (self.ram[a + 1] << 8)

    def byte_data(self, p, n):
        a = self.lin(p)
        return bytes(self.ram[a:a + n])

    def collection(self, p):
        """Image block (size in the header, 32 bits) pointed to by p."""
        a = self.lin(p)
        n = struct.unpack_from("<I", self.ram, a)[0]
        return bytes(self.ram[a:a + n])


class Surface:
    """Buffer described by the descriptor desc (address in the DGROUP)."""

    def __init__(self, m, desc, clip=None):
        """clip : clipping of a copy of the descriptor made by the caller (on its stack)."""
        self.m = m
        self.seg = m.w(desc) & 0xFFFF
        self.table = m.w(desc + 2) & 0xFFFF
        self.clip = tuple(clip) if clip else tuple(m.w(desc + 4 + 2 * k) for k in range(4))

    def line(self, y):
        return self.m.w(self.table + 2 * y) & 0xFFFF

    def addr(self, x, y):
        return (self.seg * 16 + ((self.line(y) + x) & 0xFFFF)) & 0xFFFFF

    def regular(self):
        """(start, step) if the lines 0..y1 are regular."""
        n = self.clip[3] + 1
        l0 = self.line(0)
        step = self.line(1) - l0 if n > 1 else L
        if any(self.line(y) != l0 + step * y for y in range(n)):
            return None
        return l0, step

    def canvas(self):
        """Canvas 320 x 200 whose top left corner is that of the buffer (for scale.py), and the
        function that copies the result back into it."""
        l0, step = self.regular()
        n = self.clip[3] + 1
        base = self.seg * 16 + l0
        view = np.frombuffer(self.m.ram, np.uint8, count=step * n, offset=base).reshape(n, step)
        t = np.zeros((H, L), np.uint8)
        k = min(step, L)
        t[:n, :k] = view[:, :k]

        def restore():
            view[:, :k] = t[:n, :k]
        return t, restore
