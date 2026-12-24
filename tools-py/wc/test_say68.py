#!/usr/bin/env python3
# The scenes' speech and effects through the Falcon's player (src/say_t.s) : make : C:\SAYT.IN, the PC's memory made here ; compare :
# C:\SAYT.OUT (the lines read against the player's files, the effects' slots, the times) and the sound recorded (a line found in it at
# its place, at its speed). Usage : test_say68.py make|compare FOLDER [WAV] (scripts/say_test.sh). Data of the copy : never distributed.
import os
import struct
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import container

RATE = 10752.7
LINES = [("speech.s00", 0), ("speech.s10", 3), ("speech.s00", 17), ("speech.s00", 9)]
DS = 0x20000
ORIG = container.GAMEDAT


def data(name, n):
    return container.block(ORIG / name.upper(), n)


def make(folder):
    m = bytearray(0x100000)

    def put(a, *v):
        struct.pack_into(f"<{len(v)}H", m, a, *v)

    rec, seg = 0x90000, 0x9000
    put(rec, 1, 8, 0x20, seg, 0x30, seg, 0x40, seg, 0, 0, 0, 0)
    names = sorted({x for x, _ in LINES})
    m[rec + 0x20:rec + 0x24] = bytes(names.index(x) for x, _ in LINES)
    m[rec + 0x30:rec + 0x34] = bytes(n for _, n in LINES)
    t = b"".join(x.encode() + b"\0" for x in names)
    m[rec + 0x40:rec + 0x40 + len(t)] = t
    fx = data("fx.000", 0)
    m[0x91000:0x91000 + len(fx)] = fx
    from scenevm import LEVEL
    put(DS + LEVEL, 1)
    put(DS + 0x9D26, 0, seg)
    put(DS + 0xC9A8, 1)
    put(DS + 0xA52C, 2)
    put(DS + 0x9C, 0xE000)
    (folder / "SAYT.IN").write_bytes(m)
    print("effects 3, 8 :", fx[24:32].hex(), fx[64:72].hex())


def compare(folder, wav):
    d = (folder / "SAYT.OUT").read_bytes()
    bad = []

    def check(what, ok, more=""):
        print(f"   {'ok ' if ok else 'BAD'} {what} {more}")
        if not ok:
            bad.append(what)

    missing, left = struct.unpack_from(">IH", d)
    check("no function missing", missing == 0, hex(missing))
    check("the list of effects empty at the end", left == 0)
    times = struct.unpack_from(f">{2 * len(LINES) + 2}I", d, 6)
    at = 6 + 8 * len(LINES) + 8
    recs, slots = d[at:at + 8 * 38], d[at + 8 * 38:at + 8 * 38 + 3 * 14 * 32]
    bufs = d[at + 8 * 38 + 3 * 14 * 32:]
    for k, (name, n) in enumerate(LINES):
        want = data(name, n)
        b, size = struct.unpack_from(">HI", recs, 38 * k)
        check(f"line {k} ({name} {n}) read", (b, size) == (n, len(want)) and bufs[k << 16:(k << 16) + size] == want, f"{size} bytes, {(times[k + 1] - times[k]) * 5} ms")
    said = times[len(LINES) + 1:]
    for k, (name, n) in enumerate(LINES):
        last, want = (said[k + 1] - said[k]) / 200, len(data(name, n)) / RATE
        check(f"line {k} said in {last:.2f} s", abs(last - want) < 0.06 + (0.6 if k == 3 else 0), f"(its samples : {want:.2f} s)")
    used = [{struct.unpack_from(">H", slots, 448 * j + 14 * k + 6)[0] for k in range(32) if slots[448 * j + 14 * k + 1]} for j in range(3)]
    print("   effects playing : after the two, after line 1 and the stop of 8, at the end :", used)
    check("effect 8 stopped by its number", 8 not in used[1])
    check("none at the end", not used[2])
    if wav:
        w = wave.open(wav)
        rate, ch = w.getframerate(), w.getnchannels()
        s = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, ch).astype(float).mean(1)
        starts = []                                     # (line 0 : under the two effects)
        for k, (name, n) in enumerate(LINES):
            x = np.frombuffer(data(name, n), np.uint8).astype(float) - 128
            y = np.interp(np.arange(int(len(x) * rate / RATE)) * RATE / rate, np.arange(len(x)), x)
            N = 1 << int(np.ceil(np.log2(len(s) + len(y))))
            c = np.fft.irfft(np.fft.rfft(s, N) * np.conj(np.fft.rfft(y, N)), N)[:len(s)]
            i = int(np.argmax(np.abs(c)))
            piece = s[i:i + len(y)]
            r = np.corrcoef(piece, y[:len(piece)])[0, 1]
            tt = os.environ.get("MACHINE") == "tt"      # (the TT's DMA sound comes out inverted in Hatari : not heard ; its breathy
            if tt:                                      #  parts correlate less : 0.937 for line 1, no sample lost)
                r = abs(r)
            starts.append(i / rate)
            check(f"line {k} heard at {i / rate:.2f} s", r > (0.4 if used[0] and k == 0 else 0.9 if tt else 0.95), f"correlation {r:.3f}")
        check("in their order", starts == sorted(starts))
    print("ALL OK" if not bad else f"{len(bad)} BAD")
    return 1 if bad else 0


if __name__ == "__main__":
    f = Path(sys.argv[2])
    sys.exit(make(f) if sys.argv[1] == "make" else compare(f, sys.argv[3] if len(sys.argv) > 3 else None))
