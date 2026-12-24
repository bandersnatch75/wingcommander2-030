#!/usr/bin/env python3
"""The bank of sampled instruments for the music with samples (src/sampler.i, docs/decisions.md 2026-12-24) : the instruments of
FluidR3_GM (tools/soundfonts, MIT : its samples only, nothing of the game) for the MT-32 programs the Roland's pieces play
(MUSIC.R00 : the program numbers and the keys they use, and the custom timbres' names of WING2.TIM, are read from the player's copy :
facts, not data), prepared by sampler.py's Sample (one velocity layer, short loops, resampled, 8 bits), only the regions the pieces
reach. -> DATA\\SAMPLES.DAT (big-endian) :
  "WC2B", version (word), instruments (word), samples (word), the drums' instrument (word, 255 : none), the records' offset (long) ;
  the MT-32 programs : 128 bytes, an instrument or 255 ;
  the instruments' offsets (longs, from the file's start) ; an instrument : splits (word), then per split lo, hi (bytes), sample (word) ;
  the samples' records (SR bytes each, from REC_AT) : data (long, from the file's start), end (long : the bytes it plays, its tail
  after), loop start (long), loop length (long, 0 : none), step (long : its rate / 24 585 at its root, tuned, 16.16), root (word),
  gain (word : 32767 = 0 dB, the velocity and volume apart), pan (word, -64 .. 63), attack, decay (words : envelope steps a tick,
  of 32767), sustain (word, of 32767), release (word : ticks) ;
  the data : signed bytes, each sample at an even offset, followed by its tail (its loop repeated, or zeros : what a tick may read
  past its end at the highest key it serves, a bend of 2 semitones up, NMAX frames).
Also build/data/smtab.i : the 68030's tables (sm_pow : 2^(r / 768) x 32768, r = 0..767 ; sm_sq : (v / 127)^2 x 32767 ; sm_panl,
sm_panr : the pan's law, sampler.py's).
Usage : make_bank.py [OUT] [--srate S]"""
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_music  # noqa: E402
import music  # noqa: E402
import sampler  # noqa: E402
from container import block  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VERSION = 1
OUT_RATE = 24585
TICK = 1 / 59.94
NMAX = 432
SR = 34
SRATE = 12500


def usage():
    """{MT-32 program or 'drum': the keys played} over MUSIC.R00's pieces, and the patch memory (program -> custom timbre)."""
    msgs = music.start_messages(block("STRAX.DRV", 0), block("WING2.TIM", 0))
    custom = sampler.patches([(0, "sx", list(m)) for m, _ in msgs])
    use = {}
    for p in make_music.blocks("MUSIC.R00"):
        if not p:
            continue
        prog = {c: 0 for c in range(16)}
        for _, s, x in sampler.smf_events(p):
            c, kind = s & 15, s & 0xF0
            if kind == 0xC0:
                prog[c] = x[0]
            elif kind == 0x90 and x[1]:
                use.setdefault("drum" if c == 9 else prog[c], set()).add(x[0])
    return use, custom


def word(v):
    return max(0, min(32767, int(round(v))))


def build(srate=SRATE):
    sf = sampler.SoundFont()
    use, custom = usage()
    prog_tab = [255] * 128
    instruments, samples, keyof = [], [], {}
    data = bytearray()

    def sample_of(g, keys):
        s = sampler.Sample(sf, g, srate, 8)
        key = (g[53], max(keys), s.root, s.tune, s.atten, s.pan, s.attack, s.decay, s.sustain, s.release, len(s.data), s.ls, s.le)
        if key in keyof:
            return keyof[key]
        x = np.round(s.data * 128).clip(-128, 127).astype(np.int8)
        step = s.rate / OUT_RATE * 2 ** (s.tune / 1200)
        top = step * 2 ** ((max(keys) - s.root + 2) / 12)
        tail_n = int(math.ceil(top * NMAX)) + 8
        if s.loop and s.le > s.ls:
            body, ls, ll = x[:s.le], s.ls, s.le - s.ls
            tail = np.resize(x[s.ls:s.le], tail_n)
        else:
            body, ls, ll = x, 0, 0
            tail = np.zeros(tail_n, np.int8)
        at = len(data)
        data.extend(body.tobytes() + tail.tobytes())
        if len(data) & 1:
            data.append(0)
        step *= 65536
        sus = 10 ** (-s.sustain / 20)
        rec = dict(at=at, end=len(body), ls=ls, ll=ll, step=int(round(step)), root=s.root,
                   gain=word(32767 * 10 ** (-s.atten / 20)), pan=max(-64, min(63, int(round(s.pan * 64)))),
                   attack=word(32767 * TICK / s.attack) or 1, decay=word(32767 * (1 - sus) * TICK / s.decay) or 1,
                   sustain=word(32767 * sus), release=max(1, min(65535, int(round(s.release / TICK)))))
        samples.append(rec)
        keyof[key] = len(samples) - 1
        return keyof[key]

    by_gm = {}
    drum = 255
    for p, keys in sorted(use.items(), key=lambda kv: (kv[0] == "drum", str(kv[0]))):
        if p == "drum":
            bank, gm = 128, 0
        else:
            gm = sampler.gm_of(p, custom)
            if gm is None:
                continue
            bank = 0
        lo_k, hi_k = min(keys), max(keys)
        if (bank, gm) in by_gm:
            inst = by_gm[(bank, gm)]
            inst["keys"] |= keys
        else:
            inst = {"bank": bank, "gm": gm, "keys": set(keys)}
            by_gm[(bank, gm)] = inst
            instruments.append(inst)
        if p == "drum":
            drum = instruments.index(inst)
        else:
            prog_tab[p] = instruments.index(inst)
    for inst in instruments:
        rs = sampler.reduce(sf, sf.regions(inst["bank"], inst["gm"]), inst["bank"])
        keys = inst["keys"]
        inst["splits"] = [(lo, hi, sample_of(g, [k for k in keys if lo <= k <= hi])) for lo, hi, _, _, g in rs
                          if any(lo <= k <= hi for k in keys)]
    head = struct.pack(">4sHHHHI", b"WC2B", VERSION, len(instruments), len(samples), drum, 0) + bytes(prog_tab)
    offs_at = len(head)
    body = bytearray()
    offs = []
    for inst in instruments:
        offs.append(len(body))
        body += struct.pack(">H", len(inst["splits"]))
        for lo, hi, k in inst["splits"]:
            body += struct.pack(">BBH", lo, hi, k)
    rec_at = offs_at + 4 * len(instruments) + len(body)
    rec_at += rec_at & 1
    data_at = rec_at + SR * len(samples)
    out = bytearray(head)
    out += b"".join(struct.pack(">I", offs_at + 4 * len(instruments) + o) for o in offs)
    out += body
    if len(out) & 1:
        out.append(0)
    assert len(out) == rec_at
    struct.pack_into(">I", out, 12, rec_at)
    for r in samples:
        out += struct.pack(">IIIIIHHhHHHH", data_at + r["at"], r["end"], r["ls"], r["ll"], r["step"], r["root"], r["gain"],
                           r["pan"], r["attack"], r["decay"], r["sustain"], r["release"])
    out += data
    return bytes(out), instruments, samples, rec_at


def tables(path):
    """build/data/smtab.i : the 68030's tables."""
    pw = [round(2 ** (r / 768) * 32768) for r in range(768)]
    sq = [round((v / 127) ** 2 * 32767) for v in range(128)]
    pl, pr = [], []
    for i in range(128):
        p = max(-1.0, min(1.0, (i - 64) / 63))
        pl.append(round(math.cos((p + 1) * math.pi / 4) * 32767))
        pr.append(round(math.sin((p + 1) * math.pi / 4) * 32767))
    lines = ["; smtab.i - made by tools-py/wc/make_bank.py : the sampler's tables (src/sampler.i)"]
    for name, v in (("sm_pow", pw), ("sm_sq", sq), ("sm_panl", pl), ("sm_panr", pr)):
        lines.append(name + ":")
        for k in range(0, len(v), 16):
            lines.append("\tdc.w\t" + ",".join(str(min(65535, x)) for x in v[k:k + 16]))
    Path(path).write_text("\n".join(lines) + "\n")


def main():
    a = sys.argv[1:]
    srate = int(a[a.index("--srate") + 1]) if "--srate" in a else SRATE
    path = Path([x for x in a if not x.startswith("--") and not x.isdigit()][0]) if [x for x in a if not x.startswith("--") and not x.isdigit()] else ROOT / "build/data/SAMPLES.DAT"
    if "tables" in a:
        tables(a[a.index("tables") + 1])
        return
    out, inst, smp, rec_at = build(srate)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(out)
    print(f"{path} : {len(inst)} instruments, {len(smp)} samples, {len(out)} bytes ({srate} Hz, records at {rec_at})")


if __name__ == "__main__":
    main()
