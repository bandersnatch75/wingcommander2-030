#!/usr/bin/env python3
# Copyright (C) 2026 plageman75. Licence : GNU LGPL, version 2.1 or later (LICENSE-LGPL), not the MIT licence of the rest.
# The envelope was written after reading Nuked OPL3 (Copyright (C) 2013-2020 Nuke.YKT, LGPL 2.1 or later,
# https://github.com/nukeykt/Nuked-OPL3) : its structure and constant tables are close to it.
# The OPL2 (the AdLib's YM3812) as the AdLib driver uses it (adlib.py : 9 melodic channels of 2 operators, waveforms
# 0-3, register BD at 0 : no rhythm mode, no deep vibrato / tremolo) : a model written from the chip's documented
# behaviour, to prepare the synthesis on the Falcon's DSP. Tables from their formulas. One step of the chip (49 716
# per second) : its timers, each operator's envelope and phase ; the sound is computed once per output sample, so
# the same code renders at the chip's rate (the reference) and at the codec's (RATE_DSP : what the DSP will do).
# Usage : opl2.py capture TICKS OUT.pkl [SCRIPT] (the AdLib's writes in the bench) | opl2.py test | opl2.py render WRITES.pkl OUT.wav [RATE [FIRST_TICK [LAST_TICK [EG_EVERY]]]]
#   EG_EVERY : the lighter synthesis (class Light).
#   WRITES.pkl : bench.opl, a list of (tick of 60 Hz, register, value).
import math
import pickle
import sys
import wave

RATE_CHIP = 49716
RATE_DSP = 24585                # 25.175 MHz / 256 / 4
OUT_KNEE = 0x6000                # (output : opl.a56 OUTK, 75 % of the DAC's range)

MULT = (1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 20, 24, 24, 30, 30)
KSL = (0, 32, 40, 45, 48, 51, 53, 55, 56, 58, 59, 60, 61, 62, 63, 64)
KSL_SHIFT = (8, 1, 2, 0)
STEP = ((0, 0, 0, 0), (1, 0, 0, 0), (1, 0, 1, 0), (1, 1, 1, 0))
LOGSIN = [round(-math.log2(math.sin((i + 0.5) * math.pi / 512)) * 256) for i in range(256)]
EXP = [round(1024 * 2 ** ((255 - i) / 256)) for i in range(256)]
ATTACK, DECAY, SUSTAIN, RELEASE = 0, 1, 2, 3
# the operators' offsets in the registers -> (channel, 0 modulator / 1 carrier)
OPERATOR = {}
for _c, _o in enumerate((0, 1, 2, 8, 9, 10, 16, 17, 18)):
    OPERATOR[_o] = (_c, 0)
    OPERATOR[_o + 3] = (_c, 1)


class Op:
    __slots__ = ("am", "vib", "egt", "ksr", "mult", "ksl", "tl", "ar", "dr", "sl", "rr", "wf", "key", "gen", "rout",
                 "att", "phase", "pout", "reset", "out", "prev", "ksl_val")

    def __init__(self):
        self.am = self.vib = self.egt = self.ksr = self.ksl = self.tl = 0
        self.ar = self.dr = self.sl = self.rr = self.wf = self.key = 0
        self.mult = 1
        self.gen = RELEASE
        self.rout = 0x1FF
        self.att = 0x1FF
        self.phase = self.pout = self.reset = self.out = self.prev = self.ksl_val = 0


class Channel:
    __slots__ = ("fnum", "block", "ksv", "fb", "conn", "ops")

    def __init__(self):
        self.fnum = self.block = self.ksv = self.fb = self.conn = 0
        self.ops = (Op(), Op())


def sample(phase, wf, att):
    """Operator : phase (10 bits), waveform, attenuation (units of 0.1875 dB) -> signed output."""
    phase &= 0x3FF
    neg = 0
    if wf == 0:
        neg = phase & 0x200
        log = LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    elif wf == 1:
        log = 0x1000 if phase & 0x200 else LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    elif wf == 2:
        log = LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    else:
        log = 0x1000 if phase & 0x100 else LOGSIN[phase & 0xFF]
    level = log + (att << 3)
    if level > 0x1FFF:
        level = 0x1FFF
    v = (EXP[level & 0xFF] << 1) >> (level >> 8)
    return ~v if neg else v


class Opl2:
    def __init__(self, rate=RATE_CHIP, exact=False):
        self.rate = rate
        self.exact = exact          # (the silent channels computed too : their 0 / -1 seed the feedback)
        self.ch = [Channel() for _ in range(9)]
        self.wse = 0
        self.timer = self.eg_timer = self.eg_state = self.eg_add = self.eg_lo = 0
        self.trem_pos = self.vib_pos = self.trem = 0
        self.acc = 0                # chip steps owed, in 1 / rate

    def write(self, reg, val):
        hi = reg & 0xE0
        if reg == 1:
            self.wse = val & 0x20
        elif 0x20 <= reg < 0xA0 or hi == 0xE0:
            o = OPERATOR.get(reg & 0x1F)
            if o is None:
                return
            c = self.ch[o[0]]
            op = c.ops[o[1]]
            if hi == 0x20:
                op.am, op.vib, op.egt, op.ksr = val >> 7, (val >> 6) & 1, (val >> 5) & 1, (val >> 4) & 1
                op.mult = MULT[val & 15]
            elif hi == 0x40:
                op.ksl, op.tl = val >> 6, val & 0x3F
            elif hi == 0x60:
                op.ar, op.dr = val >> 4, val & 15
            elif hi == 0x80:
                op.sl, op.rr = 31 if val >> 4 == 15 else val >> 4, val & 15
            elif self.wse:
                op.wf = val & 3
        elif 0xA0 <= reg <= 0xA8:
            c = self.ch[reg - 0xA0]
            c.fnum = (c.fnum & 0x300) | val
            self.frequency(c)
        elif 0xB0 <= reg <= 0xB8:
            c = self.ch[reg - 0xB0]
            c.fnum = (c.fnum & 0xFF) | ((val & 3) << 8)
            c.block = (val >> 2) & 7
            self.frequency(c)
            key = (val >> 5) & 1
            c.ops[0].key = c.ops[1].key = key
        elif 0xC0 <= reg <= 0xC8:
            c = self.ch[reg - 0xC0]
            c.fb, c.conn = (val >> 1) & 7, val & 1

    def frequency(self, c):
        c.ksv = (c.block << 1) | ((c.fnum >> 9) & 1)
        k = max(0, (KSL[c.fnum >> 6] << 2) - ((8 - c.block) << 5))
        c.ops[0].ksl_val = c.ops[1].ksl_val = k

    def envelope(self, op, c):
        op.att = op.rout + (op.tl << 2) + (op.ksl_val >> KSL_SHIFT[op.ksl]) + (self.trem if op.am else 0)
        reset = op.key and op.gen == RELEASE
        if reset or op.gen == ATTACK:
            r = op.ar
        elif op.gen == DECAY:
            r = op.dr
        elif op.gen == SUSTAIN:
            r = 0 if op.egt else op.rr
        else:
            r = op.rr
        op.reset = reset
        rate = (c.ksv >> (0 if op.ksr else 2)) + (r << 2)
        hi, lo = min(rate >> 2, 15), rate & 3
        shift = 0
        if r:
            if hi < 12:
                if self.eg_state:
                    n = hi + self.eg_add
                    shift = 1 if n == 12 else (lo >> 1) & 1 if n == 13 else lo & 1 if n == 14 else 0
            else:
                shift = (hi & 3) + STEP[lo][self.eg_lo]
                if shift & 4:
                    shift = 3
                if not shift:
                    shift = self.eg_state
        rout = op.rout
        if reset and hi == 15:
            rout = 0
        off = (op.rout & 0x1F8) == 0x1F8
        if op.gen != ATTACK and not reset and off:
            rout = 0x1FF
        inc = 0
        if op.gen == ATTACK:
            if not op.rout:
                op.gen = DECAY
            elif op.key and shift and hi != 15:
                inc = ~op.rout >> (4 - shift)
        elif op.gen == DECAY:
            if op.rout >> 4 == op.sl:
                op.gen = SUSTAIN
            elif not off and not reset and shift:
                inc = 1 << (shift - 1)
        elif not off and not reset and shift:
            inc = 1 << (shift - 1)
        op.rout = (rout + inc) & 0x1FF
        if reset:
            op.gen = ATTACK
        if not op.key:
            op.gen = RELEASE

    def advance(self, op, c):
        f = c.fnum
        if op.vib:
            r = (f >> 7) & 7
            p = self.vib_pos
            r = 0 if not p & 3 else r >> 1 if p & 1 else r
            r >>= 1                 # (register BD 0 : the shallow vibrato)
            f += -r if p & 4 else r
        op.pout = op.phase >> 9             # (the phase of this step : before its increment ; a key on : from 0)
        op.phase = ((0 if op.reset else op.phase) + ((((f << c.block) >> 1) * op.mult) >> 1)) & 0xFFFFF

    def chip_step(self):
        for c in self.ch:
            m, k = c.ops
            if not self.exact and m.gen == RELEASE and k.gen == RELEASE and not m.key and m.rout == 0x1FF \
                    and k.rout == 0x1FF:
                continue            # (silent : only the envelope's end, nothing to do)
            self.envelope(m, c)
            self.advance(m, c)
            self.envelope(k, c)
            self.advance(k, c)
        if self.timer & 0x3F == 0x3F:
            self.trem_pos = (self.trem_pos + 1) % 210
        self.trem = (self.trem_pos if self.trem_pos < 105 else 210 - self.trem_pos) >> 4
        if self.timer & 0x3FF == 0x3FF:
            self.vib_pos = (self.vib_pos + 1) & 7
        self.timer += 1
        if self.eg_state:
            t, n = self.eg_timer, 0
            while n < 13 and not (t >> n) & 1:
                n += 1
            self.eg_add = 0 if n > 12 else n + 1
            self.eg_lo = t & 3
            self.eg_timer = (t + 1) & 0xFFFFFFFFF
        self.eg_state ^= 1

    def next(self):
        """One output sample : the chip's steps it covers, then the sound."""
        self.acc += RATE_CHIP
        while self.acc >= self.rate:
            self.acc -= self.rate
            self.chip_step()
        s = 0
        for c in self.ch:
            m, k = c.ops
            if not self.exact and m.rout == 0x1FF and k.rout == 0x1FF:
                m.prev = m.out = k.out = 0
                continue
            fb = (m.prev + m.out) >> (9 - c.fb) if c.fb else 0
            m.prev = m.out
            m.out = sample(m.pout + fb, m.wf, m.att)
            if c.conn:
                k.out = sample(k.pout, k.wf, k.att)
                s += m.out + k.out
            else:
                k.out = sample(k.pout + m.out, k.wf, k.att)
                s += k.out
        return max(-32768, min(32767, s))


# --- the lighter synthesis, what the DSP can afford ------------------------------------------------------------------
# Once per output sample, for each operator : the phase (24 bits : 10 of index, 14 of fraction), a table per waveform (1
# 024 words), a multiplication by the gain. Every EG_EVERY samples only : the envelopes, the tremolo, the vibrato, the
# key ons (averages of the chip's increments, tables of 64 rates ; the level in 9.12 bits), the gain (table of the
# attenuation), the phase's increment. All integers, as the DSP's.
WAVES = []
for _w in range(4):
    _t = []
    for _i in range(1024):
        _v = math.sin((_i + 0.5) * math.pi / 512)
        if _w == 1 and _i >= 512:
            _v = 0.0
        elif _w == 2:
            _v = abs(_v)
        elif _w == 3:
            _v = 0.0 if _i & 0x100 else abs(_v)
        _t.append(round(_v * 32767))
    WAVES.append(_t)
GAIN = [round(4084 * 2 ** (-a / 32)) for a in range(1024)]


def rate_delta(rate):
    """The chip's mean increment of the level per chip step, at a rate (0-63)."""
    hi, lo = min(rate >> 2, 15), rate & 3
    return 4.0 if hi == 15 else 2.0 ** (hi - 13) * (4 + lo) / 4


class Light(Opl2):
    """All integers, as src/opl.a56 (to the bit, test_opl.py) : everything a write changes is taken at the next update
    of the envelopes (the block of EG_EVERY samples the DSP computes in one go) ; no shortcut for a silent channel."""

    def __init__(self, rate=RATE_DSP, eg_every=16):
        super().__init__(rate)
        self.eg_every = eg_every
        self.left = 0
        steps = eg_every * RATE_CHIP / rate
        self.stepq = round(steps * 256)                       # (the chip's steps per update, 8 bits of fraction)
        self.clock = self.tq = 0
        self.scale = round(RATE_CHIP / rate * 32 * 256)       # (the increment : chip's 9 bits of fraction -> 14, / 256)
        self.decay = [round(rate_delta(r) * steps * 4096) for r in range(64)]
        self.attack = [min(32767, round(rate_delta(r) * steps / 8 * 32768)) for r in range(64)]
        self.gains = [[0, 0] for _ in range(9)]
        self.incs = [[0, 0] for _ in range(9)]
        self.lev = [[0x1FF << 12, 0x1FF << 12] for _ in range(9)]
        self.pha = [[0, 0] for _ in range(9)]
        self.wfs = [[0, 0] for _ in range(9)]
        self.conns = [0] * 9
        self.fbs = [0] * 9                                    # (latched feedback)
        self.fbv = [0] * 9                                    # (the next sample's)
        self.prevs = [0] * 9

    def eg_update(self):
        self.clock = (self.clock + self.stepq) & 0xFFFFFF
        self.tq += self.stepq
        if self.tq >= 210 << 14:
            self.tq -= 210 << 14
        pos = self.tq >> 14
        trem = (pos if pos < 105 else 210 - pos) >> 4
        vib = (self.clock >> 18) & 7
        for k, c in enumerate(self.ch):
            self.conns[k], self.fbs[k] = c.conn, c.fb
            for n, op in enumerate(c.ops):
                lev = self.lev[k][n]
                if op.key and op.gen == RELEASE:
                    op.gen = ATTACK
                    self.pha[k][n] = 0
                    if op.ar == 15:
                        lev = 0
                elif not op.key:
                    op.gen = RELEASE
                r = op.ar if op.gen == ATTACK else op.dr if op.gen == DECAY else op.rr
                if op.gen == SUSTAIN and op.egt:
                    r = 0
                rate = min((c.ksv >> (0 if op.ksr else 2)) + (r << 2), 63)
                if op.gen == ATTACK:
                    if r:
                        lev -= (lev * self.attack[rate]) >> 15
                    if lev < 4096:
                        lev = 0
                        op.gen = DECAY
                elif r:
                    lev += self.decay[rate]
                    if op.gen == DECAY and lev >> 16 >= op.sl:
                        op.gen = SUSTAIN
                    if lev >= 0x1F8 << 12:
                        lev = 0x1FF << 12
                self.lev[k][n] = lev
                att = (lev >> 12) + (op.tl << 2) + (op.ksl_val >> KSL_SHIFT[op.ksl]) + (trem if op.am else 0)
                self.gains[k][n] = GAIN[min(att, 1023)]
                self.wfs[k][n] = op.wf
                f = c.fnum
                if op.vib:
                    d = (f >> 7) & 7
                    d = 0 if not vib & 3 else d >> 1 if vib & 1 else d
                    d >>= 1
                    f += -d if vib & 4 else d
                self.incs[k][n] = ((((((f << c.block) >> 1) * op.mult) >> 1) * self.scale) >> 8) & 0xFFFFFF

    def next(self):
        if self.left == 0:
            self.left = self.eg_every
            self.eg_update()
        self.left -= 1
        s = 0
        for k in range(9):
            gm, gk = self.gains[k]
            pm, pk = self.pha[k]
            im, ik = self.incs[k]
            pm = (pm + im) & 0xFFFFFF
            pk = (pk + ik) & 0xFFFFFF
            self.pha[k][0], self.pha[k][1] = pm, pk
            wm, wk = self.wfs[k]
            out = (gm * WAVES[wm][((pm >> 14) + self.fbv[k]) & 0x3FF]) >> 15
            fb = self.fbs[k]
            self.fbv[k] = (out + self.prevs[k]) >> (9 - fb) if fb else 0
            self.prevs[k] = out
            if self.conns[k]:
                s += out + ((gk * WAVES[wk][pk >> 14]) >> 15)
            else:
                s += (gk * WAVES[wk][((pk >> 14) + out) & 0x3FF]) >> 15
        return s


RATE_TT = 12517                 # the TT's DMA sound (50 066 Hz / 4)
TT_SILENT = 384                 # (an attenuation from which sample() gives 0 or -1 whatever the phase)


class Tt(Light):
    """The TT's synthesis on the 68030 (src/opl68.i, to the bit : test_opl68.py) : Light's envelopes, but the operator as the
    chip's, sample() (a log-sine table, the attenuation added, an exponential table : no multiplication) ; a channel whose
    two operators are at TT_SILENT or more is not computed : 0 to the sum, its phases advanced, its feedback cleared."""

    def __init__(self, rate=RATE_TT, eg_every=16):
        super().__init__(rate, eg_every)
        self.atts = [[1023, 1023] for _ in range(9)]

    def eg_update(self):
        """Light's, the attenuation kept instead of the gain."""
        self.clock = (self.clock + self.stepq) & 0xFFFFFF
        self.tq += self.stepq
        if self.tq >= 210 << 14:
            self.tq -= 210 << 14
        pos = self.tq >> 14
        trem = (pos if pos < 105 else 210 - pos) >> 4
        vib = (self.clock >> 18) & 7
        for k, c in enumerate(self.ch):
            self.conns[k], self.fbs[k] = c.conn, c.fb
            for n, op in enumerate(c.ops):
                lev = self.lev[k][n]
                if op.key and op.gen == RELEASE:
                    op.gen = ATTACK
                    self.pha[k][n] = 0
                    if op.ar == 15:
                        lev = 0
                elif not op.key:
                    op.gen = RELEASE
                r = op.ar if op.gen == ATTACK else op.dr if op.gen == DECAY else op.rr
                if op.gen == SUSTAIN and op.egt:
                    r = 0
                rate = min((c.ksv >> (0 if op.ksr else 2)) + (r << 2), 63)
                if op.gen == ATTACK:
                    if r:
                        lev -= (lev * self.attack[rate]) >> 15
                    if lev < 4096:
                        lev = 0
                        op.gen = DECAY
                elif r:
                    lev += self.decay[rate]
                    if op.gen == DECAY and lev >> 16 >= op.sl:
                        op.gen = SUSTAIN
                    if lev >= 0x1F8 << 12:
                        lev = 0x1FF << 12
                self.lev[k][n] = lev
                att = (lev >> 12) + (op.tl << 2) + (op.ksl_val >> KSL_SHIFT[op.ksl]) + (trem if op.am else 0)
                self.atts[k][n] = min(att, 1023)
                self.wfs[k][n] = op.wf
                f = c.fnum
                if op.vib:
                    d = (f >> 7) & 7
                    d = 0 if not vib & 3 else d >> 1 if vib & 1 else d
                    d >>= 1
                    f += -d if vib & 4 else d
                self.incs[k][n] = ((((((f << c.block) >> 1) * op.mult) >> 1) * self.scale) >> 8) & 0xFFFFFF

    def next(self):
        if self.left == 0:
            self.left = self.eg_every
            self.eg_update()
        self.left -= 1
        s = 0
        for k in range(9):
            am, ak = self.atts[k]
            im, ik = self.incs[k]
            pm = (self.pha[k][0] + im) & 0xFFFFFF
            pk = (self.pha[k][1] + ik) & 0xFFFFFF
            self.pha[k][0], self.pha[k][1] = pm, pk
            if am >= TT_SILENT and ak >= TT_SILENT:
                self.fbv[k] = self.prevs[k] = 0
                continue
            wm, wk = self.wfs[k]
            out = sample((pm >> 14) + self.fbv[k], wm, am)
            fb = self.fbs[k]
            self.fbv[k] = (out + self.prevs[k]) >> (9 - fb) if fb else 0
            self.prevs[k] = out
            if self.conns[k]:
                s += out + sample(pk >> 14, wk, ak)
            else:
                s += sample((pk >> 14) + out, wk, ak)
        return s


def output(s):
    """What src/opl.a56 sends to the DAC for a sample of Light : x 3, above OUT_KNEE 1/8 of the rest, saturated (its
    16 bits on top of a word : the fraction of the 1/8 cut towards minus infinity, after the sign)."""
    y = abs(s) * 3
    q = y << 3 if y < OUT_KNEE else (OUT_KNEE << 3) + y - OUT_KNEE
    return max(-32768, min(32767, (-q if s < 0 else q) >> 3))


def render(writes, rate=RATE_CHIP, first=0, last=None, progress=None, chip=None):
    """The writes (tick, register, value) -> samples (ints), from tick first to tick last ; the writes before first
    are played without sound."""
    o = chip or Opl2(rate)
    last = writes[-1][0] + 60 if last is None else last
    out, i = [], 0
    for t in range(first, last):
        while i < len(writes) and writes[i][0] <= t:
            o.write(writes[i][1], writes[i][2])
            i += 1
        n = ((t + 1 - first) * rate // 60) - ((t - first) * rate // 60)
        for _ in range(n):
            out.append(max(-32768, min(32767, o.next())))
        if progress and t % 60 == 0:
            progress(t)
    return out


def save_wav(path, samples, rate):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(int(s).to_bytes(2, "little", signed=True) for s in samples))


def tone(rate=RATE_CHIP, seconds=1.0, regs=()):
    """A note : channel 0, carrier alone audible -> samples."""
    o = Opl2(rate)
    for r, v in ((1, 0x20), (0x20, 0x01), (0x23, 0x01), (0x40, 0x3F), (0x43, 0x00), (0x60, 0xF0), (0x63, 0xF0),
                 (0x80, 0x00), (0x83, 0x00), (0xE0, 0), (0xE3, 0), (0xC0, 0)) + tuple(regs):
        o.write(r, v)
    return o


def test():
    """Checks with known results : the note's frequency, the output's peak, a decay's duration (Yamaha's table : 96
    dB in ~39 to 42 s at rate 1), feedback and FM really change the sound."""
    fails = 0

    def check(name, ok, detail):
        nonlocal fails
        print(f"{'ok  ' if ok else 'FAIL'} {name} : {detail}")
        fails += 0 if ok else 1

    for rate in (RATE_CHIP, RATE_DSP):
        o = tone(rate)
        fnum, block = 0x244, 4              # 440 Hz : fnum x 49716 / 2^(20 - block) = 442 Hz
        o.write(0xA0, fnum & 0xFF)
        o.write(0xB0, 0x20 | (block << 2) | (fnum >> 8))
        s = [o.next() for _ in range(rate)]
        s = s[rate // 4:]
        cross = sum(1 for a, b in zip(s, s[1:]) if a < 0 <= b)
        f = cross / (len(s) / rate)
        want = fnum * RATE_CHIP / 2 ** (20 - block)
        check(f"frequency at {rate} Hz", abs(f - want) < 2.0, f"{f:.1f} Hz, expected {want:.1f}")
        peak = max(abs(x) for x in s)
        check(f"peak at {rate} Hz", 3900 < peak <= 4096, f"{peak}")
    o = Light(RATE_DSP, 16)
    for r, v in ((1, 0x20), (0x20, 0x01), (0x23, 0x01), (0x40, 0x3F), (0x43, 0x00), (0x60, 0xF0), (0x63, 0xF0),
                 (0x80, 0x00), (0x83, 0x00), (0xC0, 0), (0xA0, 0x44), (0xB0, 0x20 | (4 << 2) | 2)):
        o.write(r, v)
    s = [o.next() for _ in range(RATE_DSP * 4)]
    s = s[RATE_DSP // 4:]
    f = sum(1 for a, b in zip(s, s[1:]) if a < 0 <= b) / (len(s) / RATE_DSP)
    want = 0x244 * RATE_CHIP / 2 ** 16
    check("frequency of the lighter synthesis", abs(f - want) < 0.5, f"{f:.2f} Hz, expected {want:.2f}")
    o = tone(regs=((0x83, 0x01),))
    o.write(0xA0, 0x44)
    o.write(0xB0, 0x20 | (1 << 2) | 1)      # (block 1, F-number < 0x200 : no key scaling of the rate)
    o.next()
    o.write(0xB0, (1 << 2) | 1)             # key off : release at rate 1
    n = 0
    while o.ch[0].ops[1].rout < 0x1F8 and n < 3_000_000:
        o.chip_step()
        n += 1
    check("release at rate 1", 35 < n / RATE_CHIP < 45, f"{n / RATE_CHIP:.1f} s for 96 dB (expected ~39-42 s)")

    def spectrum_lines(regs):
        o = tone(regs=regs)
        o.write(0xA0, 0x44)
        o.write(0xB0, 0x20 | (4 << 2) | 2)
        s = [o.next() for _ in range(RATE_CHIP // 2)]
        return sum(abs(a - b) for a, b in zip(s, s[1:]))     # (brightness : the sum of the steps)

    plain = spectrum_lines(())
    fm = spectrum_lines(((0x40, 0x10),))
    fb = spectrum_lines(((0x40, 0x10), (0xC0, 0x0E)))
    check("FM brightens", fm > plain * 1.2, f"{plain} -> {fm}")
    check("feedback brightens", fb > fm, f"{fm} -> {fb}")
    return 1 if fails else 0


def main():
    if sys.argv[1] == "test":
        return test()
    if sys.argv[1] == "capture":
        import os
        os.environ["BENCH_CFG"] = "v a904 z"
        import bench
        b = bench.Bench()
        if len(sys.argv) > 4:
            b.play(open(sys.argv[4]).read())
        while b.ticks < int(sys.argv[2]) and b.done is None:
            b.tick()
        pickle.dump(b.opl, open(sys.argv[3], "wb"))
        print(f"{sys.argv[3]} : {len(b.opl)} writes, {b.ticks} ticks")
        return 0
    writes = pickle.load(open(sys.argv[2], "rb"))
    rate = int(sys.argv[4]) if len(sys.argv) > 4 else RATE_CHIP
    first = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    last = int(sys.argv[6]) if len(sys.argv) > 6 else None
    chip = Light(rate, int(sys.argv[7])) if len(sys.argv) > 7 else None
    s = render(writes, rate, first, last, chip=chip)
    save_wav(sys.argv[3], s, rate)
    print(f"{sys.argv[3]} : {len(s) / rate:.1f} s at {rate} Hz, peak {max(abs(x) for x in s)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
