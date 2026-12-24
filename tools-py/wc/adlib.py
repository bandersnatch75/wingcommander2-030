#!/usr/bin/env python3
# The AdLib driver of the original (STRAX.DRV block 1, 3 986 bytes ; WC2.CFG "a" : A52C = 2) : model,
# function by function (names : offsets in the block), checked against the bench by check_adlib.py.
# Entries (the table at 2, as the Roland driver's) : 1 0x287 (info), 2 0x28d start (the timbres), 3 0x379
# silence, 4 0xddd the 60 Hz interrupt (pitch envelopes, vibrato ; chains the previous vector), 5 0x74d note,
# 6 0xb61 control, 7 0xa75 bend, 8 0xcac program, 9 0x2df port (388h).
# State : the block itself (Drv.d, little-endian, the original's offsets) :
#   2E timbres (far : offset 2E, segment 30 ; a record of 48 bytes = 3 paragraphs, its program at +2F), 32 their
#   count, 33 port, 35 voices (9 ; 6 in the rhythm mode, 0 after the silence), 36 register BD, 37 note per voice,
#   42 key-tracked pitch per voice (words), 58 timbre per voice (segment ; FFFF none), 6E stage per voice (0
#   released, 1 done, 2-5 the pitch envelope's segments), 79 lists of the voices (13 bytes : next ; heads 11 free,
#   12 in use), 86 MIDI channel per voice (FF none), 91 timbre per channel (segments, 32 words), D1 pitch
#   envelope per voice, E7 bend per channel, 127 vibrato per voice, 13D its phase, 148 vibrato speed per channel,
#   168 vibrato depth per channel, 1A8 volume per channel (CC 7 + 0x80), 1E2 rhythm bits, 1ED / 201 carrier /
#   modulator operator of each voice (+ 9 : the rhythm mode's), 215 F-numbers (13 words from B), 22F envelope
#   segment of each stage.
# Against WC1's driver (3 838 bytes) : six more bytes before the variables, interrupts masked in each entry, two
# more entries (0x2f4, 0x349 : a voice taken from / given back to the driver, not called by the game), and the rhythm
# mode switched off (0x577, 0xd43 : the test of the timbre's rhythm voice, then a jump in all cases) : 9 melodic
# voices always ; a rhythm timbre plays only if its voice happens to be 6 (0x9ca-0x9d3), as the original.
# Timbre (48 bytes) : 0-4 modulator 20 40 60 80 E0, 5-9 carrier, A C0, B rhythm voice (0 melodic), C / D the
#   carrier's / modulator's velocity sensitivity, E bend range, F mod wheel depth, 10 vibrato speed, 11
#   vibrato depth, 12 pitch envelope start, 14-23 its segments (rate, target), 24 detune, 26 the next record too
#   (layer), 27 key tracking (shift ; negative : inverted), 2F program.
# Pitch : (note << 8) + fraction, 60 << 8 = middle C. The OPL's writes : Drv.out, (register, value).
import struct


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s8(v):
    v &= 0xFF
    return v - 0x100 if v & 0x80 else v


def idiv(a, b):
    """x86 idiv : quotient towards 0, remainder of the dividend's sign."""
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q, a - q * b


class Drv:
    """The driver's block (bytearray) ; the timbres read by fb(segment, offset)."""

    def __init__(self, d, fb):
        self.d = bytearray(d)
        self.fb = fb
        self.out = []

    def ub(self, a):
        return self.d[a]

    def sb(self, a, v):
        self.d[a] = v & 0xFF

    def uw(self, a):
        return struct.unpack_from("<H", self.d, a & 0xFFFF)[0]

    def w(self, a):
        return s16(self.uw(a))

    def sw(self, a, v):
        struct.pack_into("<H", self.d, a, v & 0xFFFF)

    def t(self, seg, k):                    # byte k of the timbre at seg
        return self.fb(seg, (self.uw(0x2E) + k) & 0xFFFF)

    def tw(self, seg, k):
        return self.t(seg, k) | (self.t(seg, k + 1) << 8)

    def opl(self, reg, val):                # 0x26a
        self.out.append((reg & 0xFF, val & 0xFF))


VOICES, BD, NOTE, KEY, TIMBRE, STAGE, LINKS, CHAN = 0x35, 0x36, 0x37, 0x42, 0x58, 0x6E, 0x79, 0x86
PROG, ENV, BEND, VIB, PHASE, SPEED, DEPTH, VOL = 0x91, 0xD1, 0xE7, 0x127, 0x13D, 0x148, 0x168, 0x1A8
RHYTHM, CARRIER, MODULATOR, FNUM, SEGMENT = 0x1E2, 0x1ED, 0x201, 0x215, 0x22F
FREE, USED = 11, 12


def carrier(m, v):                          # 0x3b0
    return m.ub(CARRIER + v + (9 if m.ub(VOICES) < 9 else 0))


def modulator(m, v):                        # 0x3cc
    return m.ub(MODULATOR + v + (9 if m.ub(VOICES) < 9 else 0))


def load(m, v, seg):                        # 0x3e8 : timbre seg into voice v
    op = modulator(m, v)
    for k, r in enumerate((0x20, 0x40, 0x60, 0x80, 0xE0)):
        m.opl(op + r, m.t(seg, k))
    if m.ub(VOICES) == 9 or m.t(seg, 0xB) < 7:
        op = carrier(m, v)
        for k, r in enumerate((0x20, 0x40, 0x60, 0x80, 0xE0)):
            m.opl(op + r, m.t(seg, 5 + k))
        m.opl(0xC0 + v, m.t(seg, 0xA))


def unlink(m, v):                           # 0x4f9 : v out of its list
    for i in range(13):
        if m.ub(LINKS + i) == v:
            m.sb(LINKS + i, m.ub(LINKS + v))
            m.sb(LINKS + v, v)


def link(m, v, head):                       # 0x529 : v at the end of the list of head
    for i in range(13):
        if m.ub(LINKS + i) == head:
            m.sb(LINKS + i, v)
            m.sb(LINKS + v, head)
            return


def voice(m, seg, vel, n, c):               # 0x55a : the voice of a note (on : allocated, off : found) ; -1 none
    v = -1
    if vel:
        if m.ub(LINKS + FREE) != FREE:
            v = m.ub(LINKS + FREE)
            m.sb(LINKS + FREE, m.ub(LINKS + v))
            link(m, v, USED)
        elif m.uw(PROG + 2 * c) == seg:     # (none free : the oldest taken, not for a layer)
            v = m.ub(LINKS + USED)
            m.sb(LINKS + USED, m.ub(LINKS + v))
            link(m, v, USED)
            m.opl(0xA0 + v, 0)
            m.opl(0xB0 + v, 0)
        if v >= 0:
            m.sb(STAGE + v, 2)
            m.sb(NOTE + v, n)
    else:
        v = 0
        while m.ub(VOICES) > v:
            if (m.ub(STAGE + v) > 1 and m.ub(NOTE + v) == n and m.ub(CHAN + v) == c
                    and m.uw(TIMBRE + 2 * v) == seg):
                m.sb(STAGE + v, 0)
                unlink(m, v)
                link(m, v, FREE)
                break
            v += 1
        if m.ub(VOICES) <= v:
            v = -1
    return v


def voice_end(m, v, seg, c):                # 0x668
    if v >= 0 and (m.ub(CHAN + v) != c or m.uw(TIMBRE + 2 * v) != seg):
        load(m, v, seg)
        m.sb(CHAN + v, c)
        m.sw(TIMBRE + 2 * v, seg)
    return v


def pitch(m, x):                            # 0x6a5 : pitch -> block and F-number (B0 << 8 | A0)
    x = s16(x)
    hi = x >> 8
    o, r = idiv(hi + 6, 12)
    o = min(7, max(0, o - 2))
    f = m.uw(FNUM + 2 * r)
    if x & 0xFF:
        _, r2 = idiv(hi - 18, 12)
        p = s16((m.uw(FNUM + 2 + 2 * r2) - f) * (x & 0xFF))
        f += p >> 8
    return ((o << 10) + f) & 0xFFFF


def note(m, c, n, vel):                     # entry 5 (0x74d) : channel c from 1 ; vel 0 : off
    c -= 1
    seg = m.uw(PROG + 2 * c)
    while seg != 0xFFFF:
        v = voice_end(m, voice(m, seg, vel, n, c), seg, c)
        ch = 0x11 - v if v > 8 else v
        if v >= 0:
            note_voice(m, seg, v, ch, vel, n, c)
        seg = (seg + 3) & 0xFFFF if m.t(seg, 0x26) else 0xFFFF


def note_voice(m, seg, v, ch, vel, n, c):   # 0x7a1-0xa3f
    det = m.tw(seg, 0x24)
    if vel:
        m.sw(VIB + 2 * v, 0)
        m.sb(PHASE + v, 0)
        m.sw(ENV + 2 * v, m.tw(seg, 0x12))
    k = ((n - 0x3C) << 8) & 0xFFFF
    cl = m.t(seg, 0x27)
    if cl & 0x80:
        k = -k & 0xFFFF
        cl = ~cl & 0xFF
    k = (s16(k) >> cl) & 0xFFFF
    k = (k & 0xFF) | ((((k >> 8) + 0x3C) & 0xFF) << 8)
    m.sw(KEY + 2 * v, k)
    f = pitch(m, k + m.uw(BEND + 2 * c) + m.uw(ENV + 2 * v) + m.uw(VIB + 2 * v) + det)
    rhythm = m.t(seg, 0xB)
    if not vel:
        if m.ub(VOICES) < v and v > 6:
            m.sb(BD, m.ub(BD) & ~m.ub(RHYTHM + v))
        else:
            m.opl(0xA0 + ch, f)
            m.opl(0xB0 + ch, f >> 8)
    else:
        if m.t(seg, 0xC) or m.w(VOL + 2 * c) < 0x100:
            tl = m.t(seg, 6)
            x = ((0x3F - vel) >> (7 - m.t(seg, 0xC))) + (tl & 0x3F)
            x = 0x3F - (s16(m.w(VOL + 2 * c) * (0x3F - x)) >> 8)
            x = min(0x3F, max(0, x))
            m.opl(carrier(m, v) + 0x40, (tl & 0xC0) + x)
        tl = m.t(seg, 1)
        if m.t(seg, 0xD):
            x = ((0x3F - vel) >> (7 - m.t(seg, 0xD))) + (tl & 0x3F)
            x = min(0x3F, max(0, x))
            m.opl(modulator(m, v) + 0x40, (tl & 0xC0) + x)
        if not rhythm or v == 6:
            if not rhythm:
                f += 0x2000
            m.opl(0xA0 + ch, f)
            m.opl(0xB0 + ch, f >> 8)
        if rhythm:
            m.sb(BD, m.ub(BD) | m.ub(RHYTHM + v))


def bend(m, c, lo, hi):                     # entry 7 (0xa75)
    c -= 1
    r = m.t(m.uw(PROG + 2 * c), 0xE)
    p = ((hi << 7) + lo + 0xE000) & 0xFFFF
    p = s16(p) * r
    m.sw(BEND + 2 * c, p >> 8)
    for v in range(m.ub(VOICES)):
        if m.ub(STAGE + v) > 1 and m.ub(CHAN + v) == c:
            seg = m.uw(TIMBRE + 2 * v)
            det = m.tw(seg, 0x24) if seg != 0xFFFF else 0
            f = pitch(m, m.uw(KEY + 2 * v) + m.uw(BEND + 2 * c) + m.uw(ENV + 2 * v) + m.uw(VIB + 2 * v)
                      + det) + 0x2000
            m.opl(0xA0 + v, f)
            m.opl(0xB0 + v, f >> 8)


def control(m, c, n, val):                  # entry 6 (0xb61)
    if c == 10:                             # (channel 10 : also 11 to 26)
        for k in range(11, 0x1B):
            control(m, k, n, val)
    c0 = c
    c -= 1
    if n == 1:                              # modulation : the vibrato's depth
        seg = m.uw(PROG + 2 * c)
        m.sw(DEPTH + 2 * c, (s16(m.t(seg, 0xF) * val) >> 7) + m.t(seg, 0x11))
    elif n == 7:
        m.sw(VOL + 2 * c, val + 0x80)
    elif n == 0x79:                         # controllers reset
        control(m, c0, 1, 0)
        control(m, c0, 7, 0x7F)
        bend(m, c0, 0, 0x40)
    elif n == 0x7B:                         # notes off
        for v in range(11):
            if m.ub(STAGE + v) > 1 and m.ub(CHAN + v) == c:
                note(m, c + 1, m.ub(NOTE + v), 0)


def find(m, p):                             # 0x726 : the timbre of program p (else the first)
    seg = m.uw(0x30)
    for k in range(m.ub(0x32)):
        if m.fb(seg + 3 * k, (m.uw(0x2E) + 0x2F) & 0xFFFF) == p:
            return (seg + 3 * k) & 0xFFFF
    return seg


def program(m, c, p):                       # entry 8 (0xcac)
    seg = find(m, p)
    c -= 1
    for v in range(11):
        if m.ub(CHAN + v) == c:
            note(m, c + 1, m.ub(NOTE + v), 0)
            m.sb(CHAN + v, 0xFF)
            m.sw(TIMBRE + 2 * v, 0xFFFF)
    m.sw(PROG + 2 * c, seg)
    m.sb(SPEED + c, m.t(seg, 0x10))
    m.sw(DEPTH + 2 * c, m.t(seg, 0x11))


def start(m, seg, off):                     # entry 2 (0x28d) : the timbres at seg:off (count, then records)
    m.sb(VOICES, 9)
    m.opl(1, 0x20)
    m.opl(0xBD, 0)
    m.opl(8, 0)
    n = m.fb(seg, off)
    m.sb(0x32, n)
    m.sw(0x30, seg)
    m.sw(0x2E, off + 1)
    for c in range(32):                     # (ax as the routine leaves it : the count)
        m.sw(PROG + 2 * c, n)


def silence(m):                             # entry 3 (0x379)
    m.sb(VOICES, 0)
    m.opl(0xBD, 0)
    for v in range(9):
        m.opl(0xA0 + v, 0)
        m.opl(0xB0 + v, 0)


def tick(m):                                # entry 4 (0xddd) : the 60 Hz interrupt
    for v in range(m.ub(VOICES)):
        changed = 0
        c = m.ub(CHAN + v)
        e = m.ub(SEGMENT + m.ub(STAGE + v))
        seg = m.uw(TIMBRE + 2 * v)
        if seg != 0xFFFF:
            det = m.tw(seg, 0x24)
        else:
            seg, det = m.uw(0x30), 0
        if e:
            rate = m.tw(seg, 2 * e - 0x10)
            target = m.tw(seg, 2 * e + 2 - 0x10)
            cur = m.uw(ENV + 2 * v)
            gap = (target - cur if s16(target) > s16(cur) else cur - target) & 0xFFFF
            if gap < rate:
                m.sw(ENV + 2 * v, target)
                m.sb(STAGE + v, m.ub(STAGE + v) + 1)
            elif s16(cur) < s16(target):
                m.sw(ENV + 2 * v, cur + rate)
            else:
                m.sw(ENV + 2 * v, cur - rate)
            changed = 1
        if c < 0x20 and m.ub(SPEED + c):
            m.sb(PHASE + v, m.ub(PHASE + v) + m.ub(SPEED + c))
            ph = s8(m.ub(PHASE + v))
            if ph > 0x3F or ph < -0x40:
                ph = s8(0x80 - ph)
            m.sw(VIB + 2 * v, s16(m.w(DEPTH + 2 * c) * ph) >> 4)
            changed = 1
        if changed or det:
            f = pitch(m, m.uw(KEY + 2 * v) + m.uw(BEND + 2 * c) + m.uw(ENV + 2 * v) + m.uw(VIB + 2 * v) + det)
            if m.ub(STAGE + v) > 1:
                f += 0x2000
            m.opl(0xA0 + v, f)
            m.opl(0xB0 + v, f >> 8)
