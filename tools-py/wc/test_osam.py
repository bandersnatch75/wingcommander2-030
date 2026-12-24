#!/usr/bin/env python3
"""src/osam.a56 (the OPL2 and the sampler on one DSP) against its model : the frames OSAMT.PRG (src/osamb.s -DOSAMT) got back
from the DSP, tick by tick (C:\\OSAMT.BIN : per tick N, then 2 N words, left and right), against opl2.Light for the OPL2's
part (the channels with no gain skipped by the DSP : the same bits, the model computes them) and a model of the mixer's
arithmetic (sam.a56's, the slope fixed) for the voices ; the 68030's side (osamb.s's notes and voices) remade here.
scripts/osam_test.sh."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opl2  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
NV = 4                       # (OSAMT : -DNV=4)
OUT_RATE = 24585
LOOP, TAIL = 4096, 2048
OUTK = 0x6000
M24 = 0xFFFFFF


def s24(v):
    v &= M24
    return v - (1 << 24) if v & 0x800000 else v


def sat24(v):
    return max(-(1 << 23), min((1 << 23) - 1, v))


def notes():
    """osamb.s's w_on : 4 channels, then the ticks' writes (OSAMT : 20 off, 40 on again)."""
    on = [(1, 0x20)]
    for c in range(4):
        m = c % 3 + 8 * (c // 3)
        k = m + 3
        on += [(0x20 + m, 0x21), (0x20 + k, 0x21), (0x40 + m, 0x10), (0x40 + k, 0x00), (0x60 + m, 0xF2), (0x60 + k, 0xF2),
               (0x80 + m, 0x1F), (0x80 + k, 0x1F), (0xE0 + m, 0), (0xE0 + k, 1), (0xC0 + c, 6)]
    on += [(0xA0, 0x57), (0xB0, 0x31), (0xA1, 0x81), (0xB1, 0x31), (0xA2, 0xB0), (0xB2, 0x31), (0xA3, 0x02), (0xB3, 0x32)]
    return {0: on, 20: [(0xB0, 0x11), (0xB1, 0x11)], 40: [(0xB0, 0x31)]}


class Voice:
    """osamb.s's make_voices and its tick's records."""

    def __init__(self, k):
        self.pos = self.frac = 0
        self.step = ((k + 2 * NV) * (12500 * 65536 // OUT_RATE) & 0xFFFFFFFF) // (2 * NV)
        self.vl = (NV - 1 - k) * (0x80000 // NV)
        self.vr = (k + 1) * (0x80000 // NV)
        period = 32 + 8 * k
        data, ph = [], 0
        for _ in range(LOOP + TAIL):
            d = (ph * 400 // period) - 200
            data.append(abs(d) - 100)
            ph = ph + 1 if ph + 1 < period else 0
        self.data = data

    def record(self, n):
        si, sf, fr = self.step >> 16, (self.step << 8) & M24, (self.frac << 8) & M24
        d1 = (self.step * n + self.frac) & 0xFFFFFFFF
        self.frac = d1 & 0xFFFF
        c = d1 >> 16
        d2 = self.pos
        self.pos = d2 + c - (LOOP if d2 + c >= LOOP else 0)
        ph = d2 & 1
        w = (c + ph + 3) >> 1
        return si, sf, fr, c, ph, self.data[d2 - ph: d2 - ph + 2 * w]


def mix(ring, voice, n):
    """The DSP's voice routine : the frames ring[i] = [left, right] += its samples."""
    si, sf, fr, c, ph, b = voice.record(n)
    s = [(((x if x < 128 else x - 256) & 0xFF) << 16) for x in b]          # (the byte on top of a 24-bit word)
    s = [s24(x) >> 2 for x in s]
    y = {j: s24(s[j + 1] - s[j]) for j in range(ph, ph + c + 1)}
    a = fr                                                                # integer : fraction (24 bits)
    out = []
    for _ in range(n):
        i, f = a >> 24, a & M24
        v = s[ph + i] + ((2 * y[ph + i] * (f >> 1)) >> 24)
        out.append(sat24(v))
        a += (si << 24) | sf
    for k, v in enumerate(out):
        for side, vol in ((0, voice.vl), (1, voice.vr)):
            ring[k][side] = sat24((ring[k][side] * (1 << 24) + 2 * v * vol) >> 24)


def opl_word(s):
    """opl.a56's running loop : x 3, the knee, << 8 into a 24-bit word (saturated)."""
    b = 3 * s
    if abs(b) >= OUTK:                                    # (the 1/8's fraction kept : asr into the low word)
        a = (OUTK << 8) + ((abs(b) - OUTK) << 5)
        return sat24(-a if b < 0 else a)
    return sat24(b << 8)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "emu/hd/OSAMT.BIN"
    raw = path.read_bytes()
    words = struct.unpack(">%dI" % (len(raw) // 4), raw)
    chip = opl2.Light()
    voices = [Voice(k) for k in range(NV)]
    ticks = notes()
    p = t = frames = bad = bad_opl = 0
    first = None
    while p < len(words):
        n = words[p]
        got = [s24(w) for w in words[p + 1: p + 1 + 2 * n]]
        p += 1 + 2 * n
        for r, v in ticks.get(t, []):
            chip.write(r, v)
        ring = []
        for _ in range(n):
            w = opl_word(chip.next())
            ring.append([w, w])
        for vc in voices:
            mix(ring, vc, n)
        for i in range(n):
            for side in (0, 1):
                if ring[i][side] != got[2 * i + side]:
                    bad += 1
                    if first is None:
                        first = (t, i, side, ring[i][side], got[2 * i + side])
        frames += n
        t += 1
    print(f"{t} ticks, {frames} frames : {bad} words different")
    if first:
        print("first : tick %d frame %d side %d : model %d, DSP %d" % first)
    return 1 if bad or not frames else 0


if __name__ == "__main__":
    sys.exit(main())
