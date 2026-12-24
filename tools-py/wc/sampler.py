#!/usr/bin/env python3
# The sampler's model : the MIDI the original sends to its Roland MT-32 (midi_capture.py's log : (tick of 60 Hz, byte)) played
# with sampled instruments from a SoundFont (tools/soundfonts/FluidR3_GM.sf2, MIT) : the MT-32's preset numbers turned into
# General MIDI's (MT32_GM), the timbres WC2 loads into the MT-32 (its sysex, by name) mapped too, or left out (the sound effects :
# the AdLib keeps them). A first step before the DSP's code : to hear what samples give.
#   render LOG.npy OUT.wav [--rate R] [--voices N] [--bits B] [--srate S] [--from T0] [--to T1] [--mono]
#     R : output rate (24 585, the DSP's OPL ; 49 170) ; N : voices at most (oldest stolen) ; B : bits of the samples kept (16 ; 8) ;
#     S : the samples resampled to S Hz at most (0 : as they are) ; T0, T1 : seconds.
#   list LOG.npy : the programs played, their GM program and SoundFont preset.
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SF2 = ROOT / "tools" / "soundfonts" / "FluidR3_GM.sf2"
MIN_RELEASE = 0.3        # s : the MT-32's notes ring on after their end (legato pieces : each note ends at the next one)
MAX_PRE, MAX_LOOP = 0.4, 0.25   # s : a looped sample's part before its loop, its loop, at most (memory)
MAX_ONESHOT = 0.8        # s : a sample without loop cut there (memory)
ONE_LAYER, LAYER_VEL = True, 100   # one velocity layer kept (memory)
MAX_SPLITS = 6           # samples a melodic instrument at most (memory)

# MT-32 preset (0-127, its capital tones) -> General MIDI program.
MT32_GM = [
    0, 1, 0, 4, 5, 4, 5, 3, 16, 17, 18, 18, 19, 19, 20, 21,              # pianos, organs
    6, 6, 6, 7, 7, 7, 8, 8, 62, 63, 62, 63, 38, 39, 38, 39,              # harpsichords, clavis, celesta, syn brass, syn bass
    88, 89, 52, 98, 97, 99, 98, 85, 10, 96, 68, 75, 80, 87, 91, 80,      # fantasy ... square wave
    48, 48, 49, 45, 40, 40, 42, 42, 43, 46, 46, 24, 25, 26, 27, 104,     # strings, harps, guitars, sitar
    32, 32, 33, 34, 36, 37, 35, 35, 73, 73, 72, 72, 74, 75, 64, 65,      # basses, flutes, piccolos, recorder, pan pipes, saxes
    66, 67, 71, 71, 68, 69, 70, 22, 56, 56, 57, 57, 60, 60, 58, 61,      # saxes, clarinets, oboe, horn, bassoon, harmonica, brass
    61, 11, 11, 12, 14, 9, 14, 13, 12, 107, 111, 77, 78, 78, 76, 76,     # brass, mallets, bells, koto, sho, shakuhachi, whistles
    47, 117, 117, 118, 118, 116, 115, 119, 115, 112, 55, 124, 123, 55, 98, 114]   # timpani ... jungle tune
# WC2's own timbres (WING2.TIM), by name : a GM program, or None (a sound effect : not the sampler's).
CUSTOM_GM = {"My piano": 0, "MSHarp2": 46, "OrchHit MS": 55, "WaterBells": 98, "Ice Rain": 96, "SquareWave": 80,
             "Chip": 13}


# --- the SoundFont ---------------------------------------------------------------------------------------------------
class SoundFont:
    def __init__(self, path=SF2):
        d = Path(path).read_bytes()
        self.chunks = {}
        self._riff(d, 12, len(d))
        self.smpl = np.frombuffer(self.chunks["smpl"], "<i2").astype(np.float32) / 32768

        def recs(name, fmt):
            s = struct.calcsize(fmt)
            b = self.chunks[name]
            return [struct.unpack_from(fmt, b, i) for i in range(0, len(b) - s + 1, s)]
        self.phdr = recs("phdr", "<20sHHHIII")
        self.pbag = recs("pbag", "<HH")
        self.pgen = recs("pgen", "<Hh")
        self.inst = recs("inst", "<20sH")
        self.ibag = recs("ibag", "<HH")
        self.igen = recs("igen", "<Hh")
        self.shdr = recs("shdr", "<20sIIIIIbbHH")
        self.presets = {(b, p): i for i, (n, p, b, *_) in enumerate(self.phdr[:-1])}

    def _riff(self, d, a, end):
        while a < end:
            cid, n = d[a:a + 4].decode("latin1"), struct.unpack_from("<I", d, a + 4)[0]
            if cid == "LIST":
                self._riff(d, a + 12, a + 8 + n)
            else:
                self.chunks[cid] = d[a + 8:a + 8 + n]
            a += 8 + n + (n & 1)

    @staticmethod
    def _zones(bags, gens, first, last):
        """The zones of a preset or instrument : lists of generators {op: amount}, the global zone first (or None)."""
        out = []
        for z in range(first, last):
            g = {}
            for k in range(bags[z][0], bags[z + 1][0]):
                op, amt = gens[k]
                g[op] = amt
            out.append(g)
        glob = None
        if out and (41 not in out[0] and 53 not in out[0]):
            glob = out.pop(0)
        return glob, out

    def regions(self, bank, prog):
        """(key lo, key hi, vel lo, vel hi, generators) of the preset : the preset's and instrument's merged (the instrument's
        absolute values, the preset's added for tuning, attenuation and envelope times)."""
        i = self.presets.get((bank, prog)) or self.presets.get((0, prog))
        if i is None:
            return []
        pg, pz = self._zones(self.pbag, self.pgen, self.phdr[i][3], self.phdr[i + 1][3])
        out = []
        for z in pz:
            p = dict(pg or {})
            p.update(z)
            if 41 not in p:
                continue
            ins = p[41]
            ig, iz = self._zones(self.ibag, self.igen, self.inst[ins][1], self.inst[ins + 1][1])
            for y in iz:
                g = dict(ig or {})
                g.update(y)
                if 53 not in g:
                    continue
                for op in (48, 51, 52, 34, 36, 38, 17):            # added by the preset
                    if op in p:
                        g[op] = g.get(op, 0) + p[op]
                klo, khi = self._range(g.get(43), p.get(43))
                vlo, vhi = self._range(g.get(44), p.get(44))
                out.append((klo, khi, vlo, vhi, g))
        return out

    @staticmethod
    def _range(a, b):
        lo, hi = 0, 127
        for r in (a, b):
            if r is not None:
                r &= 0xFFFF
                lo, hi = max(lo, r & 0xFF), min(hi, r >> 8)
        return lo, hi


def tc(v, default):
    """Timecents -> seconds."""
    return 2 ** ((default if v is None else v) / 1200)


# --- an instrument as the Falcon would hold it ----------------------------------------------------------------------
class Sample:
    """A region's sample prepared : resampled to srate at most, quantised to bits ; its loop, root, tuning, envelope."""
    cache = {}

    def __init__(self, sf, g, srate, bits):
        h = sf.shdr[g[53]]
        name, start, end, ls, le, rate, root, corr = h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]
        start += g.get(0, 0) + 32768 * g.get(4, 0)
        end += g.get(1, 0) + 32768 * g.get(12, 0)
        ls += g.get(2, 0) + 32768 * g.get(45, 0)
        le += g.get(3, 0) + 32768 * g.get(50, 0)
        self.loop = g.get(54, 0) & 1
        key = (g[53], start, end, ls, le, srate, bits)
        if key in Sample.cache:
            self.data, self.rate, self.ls, self.le = Sample.cache[key]
        else:
            x = sf.smpl[start:end]
            r = rate
            ls, le = ls - start, le - start
            if self.loop and 0 < le < len(x):              # (nothing after the loop ; a loop of MAX_LOOP at most, from MAX_PRE at most,
                pre, lp = int(MAX_PRE * rate), int(MAX_LOOP * rate)     #  its end crossfaded with what comes before its start)
                if ls > pre or le - ls > lp:
                    a = min(ls, pre)
                    b = min(le, a + lp)
                    f = min(a, (b - a) // 2, int(0.03 * rate))
                    y = x[:b].copy()
                    if f > 0:
                        w = np.linspace(0, 1, f, dtype=np.float32)
                        y[b - f:b] = x[b - f:b] * (1 - w) + x[a - f:a] * w
                    x, ls, le = y, a, b
                else:
                    x = x[:le + 1]
            elif not self.loop and len(x) > MAX_ONESHOT * rate:   # (a sound without loop : cut, faded out)
                k, f = int(MAX_ONESHOT * rate), int(0.05 * rate)
                x = x[:k].copy()
                x[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
            if srate and rate > srate:                     # (linear resampling : the model's, not a filter's)
                f = srate / rate
                n = max(2, int(len(x) * f))
                x = np.interp(np.arange(n) / f, np.arange(len(x)), x).astype(np.float32)
                ls, le, r = int(ls * f), int(le * f), srate
            if bits < 16:
                q = 2 ** (bits - 1)
                x = np.round(x * q).clip(-q, q - 1).astype(np.float32) / q
            self.data, self.rate, self.ls, self.le = x, r, ls, max(ls + 1, le)
            Sample.cache[key] = (x, r, self.ls, self.le)
        self.root = g.get(58, root) if g.get(58, -1) >= 0 else root
        self.tune = g.get(51, 0) * 100 + g.get(52, 0) + corr
        self.atten = g.get(48, 0) / 10                         # (dB ; FluidSynth's 0.4 factor left out)
        self.pan = g.get(17, 0) / 500                          # -1 .. 1
        if abs(self.pan) >= 0.99:                               # (one half of a stereo pair, the other left out : centred)
            self.pan = 0.0
        self.attack = tc(g.get(34), -12000)
        self.decay = tc(g.get(36), -12000)
        self.sustain = min(144, max(0, g.get(37, 0))) / 10     # dB below the peak
        self.release = max(MIN_RELEASE, tc(g.get(38), -12000))


class Voice:
    def __init__(self, s, ch, key, vel, t, rate):
        self.s, self.ch, self.key, self.vel, self.t0 = s, ch, key, vel, t
        self.pos = 0.0
        self.env, self.stage = 0.0, 0                          # stages : 0 attack, 1 decay, 2 sustain, 3 release
        self.off = False
        self.rate = rate

    def step(self, bend):
        cents = (self.key - self.s.root) * 100 + self.s.tune + bend
        return self.s.rate / self.rate * 2 ** (cents / 1200)


# --- the MIDI ---------------------------------------------------------------------------------------------------------
def events(log):
    """(seconds, status, data) from the log ; sysex as ('sx', bytes)."""
    t, d = log[:, 0], log[:, 1]
    out, run, i = [], 0x90, 0
    while i < len(d):
        b = int(d[i])
        if b == 0xF0:
            j = i
            while d[j] != 0xF7:
                j += 1
            out.append((t[i] / 60, "sx", [int(v) for v in d[i:j + 1]]))
            i = j + 1
            continue
        if b >= 0x80:
            run = b
            i += 1
        n = {0x80: 2, 0x90: 2, 0xA0: 2, 0xB0: 2, 0xC0: 1, 0xD0: 1, 0xE0: 2}[run & 0xF0]
        out.append((t[i] / 60, run, [int(v) for v in d[i:i + n]]))
        i += n
    return out


def smf_events(d):
    """An Origin MIDI file (MUSIC.R00's piece : MThd, MTrk ; meta FE : the game's loops and branches, skipped : each track
    played once) -> (seconds, status, data), as events()."""
    def vl(i):
        v = 0
        while True:
            b = d[i]
            i += 1
            v = v << 7 | b & 0x7F
            if b < 0x80:
                return v, i
    ppq, raw, tempo = 96, [], []
    i = 0
    while i < len(d) - 8:
        tag, n = d[i:i + 4], int.from_bytes(d[i + 4:i + 8], "big")
        if tag == b"MThd":
            ppq = int.from_bytes(d[i + 12:i + 14], "big")
        elif tag == b"MTrk":
            j, end, st, tk = i + 8, i + 8 + n, 0x90, 0
            while j < end:
                dt, j = vl(j)
                tk += dt
                b = d[j]
                if 0x80 <= b < 0xF0:
                    st = b
                    j += 1
                if b == 0xFF:
                    k = d[j + 1]
                    ln, j2 = vl(j + 2)
                    if k == 0x51:
                        tempo.append((tk, int.from_bytes(d[j2:j2 + 3], "big")))
                    j = j2 + ln
                    continue
                if b in (0xF0, 0xF7):
                    ln, j = vl(j + 1)
                    j += ln
                    continue
                if b == 0xFE:
                    j += 3 + d[j + 2]
                    continue
                k = 1 if st & 0xF0 in (0xC0, 0xD0) else 2
                raw.append((tk, st, list(d[j:j + k])))
                j += k
        i += 8 + n if tag in (b"MThd", b"MTrk") else 1
    tempo = sorted(tempo) or [(0, 500000)]
    raw.sort(key=lambda e: e[0])

    def sec(tk):
        t, last, us = 0.0, 0, 500000
        for at, u in tempo:
            if at > tk:
                break
            t += (at - last) * us / ppq / 1e6
            last, us = at, u
        return t + (tk - last) * us / ppq / 1e6
    return [(sec(tk), st, x) for tk, st, x in raw]


def patches(ev):
    """WC2's patch memory from its sysex : program -> the custom timbre's name."""
    names, prog = {}, {}
    for _, s, x in ev:
        if s != "sx" or len(x) < 10:
            continue
        a, data = x[5:8], x[8:-2]
        if a[0] == 8:
            names[a[1] >> 1] = bytes(data[:10]).decode("latin1").strip()
        elif a[0] == 5 and data[0] == 2:
            prog[(a[1] << 7 | a[2]) // 8] = data[1]
    return {p: names.get(n, "?") for p, n in prog.items()}


def reduce(sf, rs, bank):
    """The regions kept for the Falcon (memory) : one velocity layer (LAYER_VEL), one sample a key range (the strings' L and R
    zones are both "mono"), then for a melodic instrument MAX_SPLITS at most, evenly spread, each stretched to its neighbours."""
    if not ONE_LAYER:
        return rs
    kept = {}
    for r in rs:
        if r[2] <= LAYER_VEL <= r[3] and (r[0], r[1]) not in kept:
            kept[(r[0], r[1])] = r
    for r in rs:                                            # (a range without that layer : its first)
        if not any(k[0] <= r[0] and r[1] <= k[1] for k in kept):
            kept.setdefault((r[0], r[1]), r)
    rs = sorted(kept.values(), key=lambda r: r[0])
    if bank == 128 or len(rs) <= MAX_SPLITS:
        return [(lo, hi, 0, 127, g) for lo, hi, _, _, g in rs]
    pick = [rs[round(k * (len(rs) - 1) / (MAX_SPLITS - 1))] for k in range(MAX_SPLITS)]
    mid = [(a[0] + a[1] + b[0] + b[1]) // 4 for a, b in zip(pick, pick[1:])]
    lo = [0] + [m + 1 for m in mid]
    hi = mid + [127]
    return [(lo[k], hi[k], 0, 127, pick[k][4]) for k in range(len(pick))]


def gm_of(prog, custom):
    """MT-32 program -> GM program, or None (a sound effect)."""
    if prog in custom:
        return CUSTOM_GM.get(custom[prog])
    return MT32_GM[prog]


# --- the rendering --------------------------------------------------------------------------------------------------
def render(log, rate=24585, voices=24, bits=16, srate=0, t0=0.0, t1=None, mono=False, sf=None, custom=None):
    """log : midi_capture's array, or events already (smf_events) ; custom : the patch memory (patches()), else from log's sysex."""
    sf = sf or SoundFont()
    ev = events(log) if isinstance(log, np.ndarray) else log
    custom = patches(ev) if custom is None else custom
    t1 = t1 if t1 is not None else ev[-1][0] + 3
    n = int((t1 - t0) * rate)
    out = np.zeros((n, 2), np.float32)
    prog, vol, pan, bend = {c: 0 for c in range(16)}, {c: 100 for c in range(16)}, {c: 64 for c in range(16)}, {c: 0 for c in range(16)}
    regions = {}
    active = []
    left_out = set()

    def regions_of(c, key, vel):
        if c == 9:
            bank, p = 128, 0
        else:
            p = gm_of(prog[c], custom)
            if p is None:
                left_out.add((prog[c], custom.get(prog[c])))
                return []
            bank = 0
        if (bank, p) not in regions:
            regions[(bank, p)] = reduce(sf, sf.regions(bank, p), bank)
        rs = [r for r in regions[(bank, p)] if r[0] <= key <= r[1] and r[2] <= vel <= r[3]]
        return [r[4] for r in rs[:1]] if ONE_LAYER else [r[4] for r in rs]

    def mix(a, b):
        """Samples a..b of the output from the active voices."""
        if b <= a:
            return
        m = b - a
        dt = 1 / rate
        for v in list(active):
            s = v.s
            inc = v.step(bend[v.ch])
            pos = v.pos + inc * np.arange(m)
            if s.loop and s.le > s.ls:
                past = pos >= s.le
                pos = np.where(past, s.ls + np.mod(pos - s.ls, s.le - s.ls), pos)
            else:
                pos = np.minimum(pos, len(s.data) - 1.001)
            i = pos.astype(np.int64)
            fr = pos - i
            x = s.data[i] * (1 - fr) + s.data[np.minimum(i + 1, len(s.data) - 1)] * fr
            env = np.empty(m, np.float32)                      # (linear in amplitude per stage : the DSP's way)
            e, st = v.env, v.stage
            k = 0
            peak = 1.0
            sus = 10 ** (-s.sustain / 20)
            while k < m:
                if st == 0:
                    r = dt / s.attack
                    j = min(m, k + max(1, int((peak - e) / r) + 1))
                    env[k:j] = np.minimum(peak, e + r * np.arange(1, j - k + 1))
                    e = env[j - 1]
                    k = j
                    if e >= peak:
                        st = 1
                elif st == 1:
                    r = dt / s.decay * (1 - sus)
                    j = min(m, k + max(1, int((e - sus) / r) + 1)) if e > sus else k
                    env[k:j] = np.maximum(sus, e - r * np.arange(1, j - k + 1))
                    if j > k:
                        e = env[j - 1]
                    k = j
                    if e <= sus:
                        st = 2
                elif st == 2:
                    env[k:] = e
                    k = m
                else:
                    r = dt / s.release * max(e, 1e-4)
                    j = min(m, k + max(1, int(e / r) + 1))
                    env[k:j] = np.maximum(0, e - r * np.arange(1, j - k + 1))
                    env[j:] = 0
                    e = env[j - 1] if j > k else e
                    k = m
            v.env, v.stage = e, st
            g = (v.vel / 127) ** 2 * (vol[v.ch] / 127) ** 2 * 10 ** (-s.atten / 20) * 0.25
            p = min(1, max(-1, (v.pan - 64) / 63 + s.pan))      # (the pan of the note's start : the MT-32's)
            y = x * env * g
            if mono:
                out[a:b, 0] += y
                out[a:b, 1] += y
            else:
                out[a:b, 0] += y * np.cos((p + 1) * np.pi / 4)
                out[a:b, 1] += y * np.sin((p + 1) * np.pi / 4)
            v.pos = pos[-1] + inc
            if (st == 3 and e <= 1e-4) or (not s.loop and v.pos >= len(s.data) - 1):
                active.remove(v)

    cur = 0
    most = 0
    for t, s, x in ev:
        if s == "sx" or t < t0 - 5:
            if s != "sx" and (s & 0xF0) == 0xC0:
                prog[s & 15] = x[0]
            continue
        k = max(0, min(n, int((t - t0) * rate)))
        mix(cur, k)
        cur = k
        c, kind = s & 15, s & 0xF0
        if kind == 0x90 and x[1] > 0:
            for g in regions_of(c, x[0], x[1]):
                v = Voice(Sample(sf, g, srate, bits), c, x[0], x[1], t, rate)
                v.pan = pan[c]
                active.append(v)
            while len(active) > voices:                       # (the oldest stolen)
                active.pop(0)
            most = max(most, len(active))
        elif kind == 0x80 or kind == 0x90:
            for v in active:
                if v.ch == c and v.key == x[0] and not v.off:
                    v.off, v.stage = True, 3
        elif kind == 0xC0:
            prog[c] = x[0]
        elif kind == 0xB0:
            if x[0] == 7:
                vol[c] = x[1]
            elif x[0] == 10:
                pan[c] = x[1]
            elif x[0] in (0x7B, 0x78):
                for v in active:
                    if v.ch == c:
                        v.off, v.stage = True, 3
            elif x[0] == 0x79:
                bend[c] = 0
        elif kind == 0xE0:
            bend[c] = ((x[1] << 7 | x[0]) - 8192) / 8192 * 200   # (the MT-32's default range : 2 semitones... 12 on its own)
    mix(cur, n)
    return out, most, left_out, custom


def save_wav(path, out, rate):
    import wave
    peak = np.abs(out).max() or 1
    y = (out / peak * 0.9 * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(y.tobytes())
    return peak


def main():
    a = sys.argv[1:]

    def opt(name, default, kind=int):
        return kind(a[a.index(name) + 1]) if name in a else default
    log = np.load(a[1])
    if a[0] == "list":
        ev = events(log)
        custom = patches(ev)
        cur, seen = {}, {}
        for _, s, x in ev:
            if s == "sx":
                continue
            if s & 0xF0 == 0xC0:
                cur[s & 15] = x[0]
            elif s & 0xF0 == 0x90 and x[1]:
                c = s & 15
                key = "drums" if c == 9 else cur.get(c, 0)
                seen[key] = seen.get(key, 0) + 1
        for p, k in sorted(seen.items(), key=lambda kv: -kv[1]):
            if p == "drums":
                print(f"drums            {k:5d} notes")
            else:
                print(f"MT-32 {p:3d} {custom.get(p, ''):12s} -> GM {gm_of(p, custom)}  {k:5d} notes")
        return
    rate = opt("--rate", 24585)
    out, most, left_out, _ = render(log, rate, opt("--voices", 24), opt("--bits", 16), opt("--srate", 0),
                                    opt("--from", 0.0, float), opt("--to", None, float), "--mono" in a)
    peak = save_wav(a[2], out, rate)
    print(f"{a[2]} : {len(out) / rate:.1f} s at {rate} Hz, {most} voices at most, peak {peak:.2f}")
    if left_out:
        print("left out (sound effects) :", sorted(left_out, key=str))


if __name__ == "__main__":
    main()
