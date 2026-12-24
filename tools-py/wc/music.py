#!/usr/bin/env python3
# Music and sound effects of the original on the Roland MT-32 (A52C = 1) : the sequencer of WC2.EXE (segment
# 0x9c5, file 0xae50-0xcb00 : Origin's MIDI files of MUSIC.A00, 60 Hz interrupt 0x14ccc ; the sound
# effects : 32 slots of envelopes on channels 2-9) and the Roland driver (STRAX.DRV block 0 : MIDI bytes
# to the MPU-401, 330h ; its MPU commands, D0h before each message, are not MIDI). Model of the original,
# function by function (names : file offsets) ; checked against the bench by check_music.py.
# State : DGROUP (Mem.d, little-endian), the same addresses as the original :
#   A52C card, A52E sound effects free (a mutex), A530 position (Origin event FE 3), A532 branch chosen
#   by the game (FE 4 / 5), A534 ending allowed, A536 music on (Ctrl S), A538 volume, A53A volume
#   target, A53C fade step, A53E fade level, A540 no stop after the fade, A542 queue (FE 0 / 2 / 1),
#   A544 next piece (far), A548 piece (far), A54C 32 slots of 0xE bytes (sound effects), A70C program
#   sent per channel, A717 volume (CC 7), A722 pan (CC 10), A72D program of the music, A738 lists of the
#   channels 2-9 (13 bytes : next ; heads 11 free, 12 in use), A745 priority, A752 owner (0 none, 1 the
#   music, 2 a sound effect), A75F time per MIDI tick (1/65536 of a 60 Hz tick), A763 time (32 bits),
#   A801 piece over, A803 flags (1 changed, 2 playing, 4 the previous piece again), DD58 tracks (far
#   pointers), DDD8 running status, DDF8 delta of each track (32 bits), DE78 track over, DEB8 format,
#   DEBA tracks, DEBC ticks per quarter note.
# Far pointers : (segment << 16) | offset ; m.fb(p) reads a byte of the data (MIDI block, envelopes) ;
# only the offset moves (the original's 16-bit arithmetic). The MIDI bytes : m.out (list).
import struct

CARD, FREE, POS, BRANCH, ENDING, ON, VOL, VOL_T, FADE, FADE_L, NO_STOP, QUEUE = (
    0xA52C, 0xA52E, 0xA530, 0xA532, 0xA534, 0xA536, 0xA538, 0xA53A, 0xA53C, 0xA53E, 0xA540, 0xA542)
NEXT, PIECE, SLOTS = 0xA544, 0xA548, 0xA54C
PROG_SENT, CH_VOL, CH_PAN, PROG, LINKS, PRIO, OWNER = 0xA70C, 0xA717, 0xA722, 0xA72D, 0xA738, 0xA745, 0xA752
TICK_T, TIME, OVER, FLAGS = 0xA75F, 0xA763, 0xA801, 0xA803
TRACK, STATUS, DELTA, T_OVER, FORMAT, NTRACKS, PPQ = 0xDD58, 0xDDD8, 0xDDF8, 0xDE78, 0xDEB8, 0xDEBA, 0xDEBC
SLOT = 0xE
M32 = 0xFFFFFFFF


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def s32(v):
    v &= M32
    return v - 0x100000000 if v & 0x80000000 else v


class Mem:
    """DGROUP of the original (bytearray, little-endian) ; far data read by fb (callback)."""

    def __init__(self, d, fb):
        self.d = bytearray(d)
        self.fb = fb
        self.out = []
        self.calls = []                     # the driver's calls : (name, arguments) ; MIDI bytes (m.out) on the MT-32

    def ub(self, a):
        return self.d[a & 0xFFFF]

    def b(self, a):
        v = self.d[a & 0xFFFF]
        return v - 0x100 if v & 0x80 else v

    def sb(self, a, v):
        self.d[a & 0xFFFF] = v & 0xFF

    def uw(self, a):
        return struct.unpack_from("<H", self.d, a & 0xFFFF)[0]

    def w(self, a):
        return s16(self.uw(a))

    def sw(self, a, v):
        struct.pack_into("<H", self.d, a & 0xFFFF, v & 0xFFFF)

    def ul(self, a):
        return struct.unpack_from("<I", self.d, a & 0xFFFF)[0]

    def l(self, a):
        return s32(self.ul(a))

    def sl(self, a, v):
        struct.pack_into("<I", self.d, a & 0xFFFF, v & M32)


# --- the Roland driver (STRAX.DRV block 0) : channel c from 1 -------------------------------------------
def note(m, c, n, v):                       # entry 5 (Roland 0x38c, AdLib 0x6b5)
    m.calls.append(("note", (c, n, v)))
    if m.w(CARD) == 1:
        m.out += [0x90 + ((c - 1) & 0xF), n & 0x7F, v & 0x7F]


def control(m, c, n, v):                    # entry 6 (0x3c6, 0xac6)
    m.calls.append(("control", (c, n, v)))
    if m.w(CARD) == 1:
        m.out += [0xB0 + ((c - 1) & 0xF), n & 0x7F, v & 0x7F]


def bend(m, c, lo, hi):                     # entry 7 (0x437, 0x9dd)
    m.calls.append(("bend", (c, lo, hi)))
    if m.w(CARD) == 1:
        m.out += [0xE0 + ((c - 1) & 0xF), lo & 0x7F, hi & 0x7F]


def program(m, c, p):                       # entry 8 (0x471, 0xc16)
    m.calls.append(("program", (c, p)))
    if m.w(CARD) == 1:
        m.out += [0xC0 + ((c - 1) & 0xF), p & 0x7F]


def notes_off(m):                           # entry 3 (Roland 0x400 : CC 7B on channels 2-10, then MPU command B9h ;
    m.calls.append(("silence", ()))         #  AdLib 0x2e1 : the silence)
    if m.w(CARD) == 1:
        for c in range(2, 11):
            m.out += [0xB0 + ((c - 1) & 0xF), 0x7B, 0]


# The AdLib's drums (0x15041 after the driver's start) : channels 10 to 26, one drum timbre each ; a note of
# channel 10 is played on the channel [A767 + n], note [A7B4 + n] (0x3bbba, 0x3bc25).
ADLIB_DRUMS = (0x80, 0x72, 0x83, 0x71, 0x86, 0x87, 0x85, 0x84, 0x81, 0x88, 0x8D, 0x8F, 0x90, 0x91, 0x93, 0x8C, 0x8B)
DRUM_CHAN, DRUM_NOTE = 0xA767, 0xA7B4


def adlib_drums(m):
    for k, p in enumerate(ADLIB_DRUMS):
        program(m, 0xA + k, p)


def far_add(p, n):
    return (p & 0xFFFF0000) | ((p + n) & 0xFFFF)


def track_byte(m, t):
    """The byte at the track's pointer, then the pointer + 1."""
    p = m.ul(TRACK + 4 * t)
    m.sl(TRACK + 4 * t, far_add(p, 1))
    return m.fb(p)


def track_move(m, t, n):
    m.sl(TRACK + 4 * t, far_add(m.ul(TRACK + 4 * t), n))


def scaled(m, c):
    """Volume of channel c scaled by the general volume (imul, sar 8)."""
    return s16((m.ub(CH_VOL + c) * m.w(VOL)) & 0xFFFF) >> 8


# --- the channels 2-9 (lists of A738) ----------------------------------------------------------------
def F_13a72(m, a, b):
    """a inserted before b (the node whose next is b)."""
    for s in range(13):
        if m.ub(LINKS + s) == b:
            m.sb(LINKS + s, a)
            m.sb(LINKS + a, b)
            return


def F_13aa6(m, c, prio):
    """Channel c used : at the end of the list in use (12), priority prio ; the slots on c forgotten."""
    if not 2 <= c <= 9:
        return
    for s in range(13):
        if m.ub(LINKS + s) == c:
            m.sb(LINKS + s, m.ub(LINKS + c))
            m.sb(LINKS + c, c)
            F_13a72(m, c, 0xC)
            m.sb(PRIO + c, prio)
            break
    if m.w(FREE):
        m.sw(FREE, 0)
        for s in range(0x20):
            if m.ub(SLOTS + SLOT * s + 1) == c:
                m.sb(SLOTS + SLOT * s + 1, 0)
        m.sw(FREE, 1)


def F_13b40(m, c):
    """Channel c free : notes off, no owner, in the free list (11)."""
    if not 2 <= c <= 9:
        return
    control(m, c, 0x7B, 0)
    m.sb(OWNER + c, 0)
    for s in range(13):
        if m.ub(LINKS + s) == c:
            m.sb(LINKS + s, m.ub(LINKS + c))
            m.sb(LINKS + c, c)
            F_13a72(m, c, 0xB)
            return


def F_13b9e(m, prio):
    """A channel for a sound effect of priority prio : a free one, else the first in use of priority
    <= prio -> channel (0 : none)."""
    c = 0
    if m.ub(0xA743) != 0xB:
        c = m.ub(0xA743)
    else:
        s = m.ub(0xA744)
        while s != 0xC:
            if m.b(PRIO + s) <= prio:
                c = s
                break
            s = m.ub(LINKS + s)
    F_13aa6(m, c, prio)
    return c


# --- sound effects (slots A54C : flags, channel, second channel, note, volume, pan, id, -, time, record) -
def F_13be9(m, k):
    """Slot k : its record (8 bytes : flags, program + 1, note, velocity, time, target note) started."""
    if not m.w(CARD):
        return
    si = SLOTS + SLOT * k
    rec = m.ul(si + 0xA)
    prog = m.fb(rec + 1)
    if prog and m.ub(si + 1):
        n = m.fb(rec + 2)
        vel = m.fb(rec + 3)
        t = m.fb(rec + 4) | (m.fb(rec + 5) << 8)
        vol, pan = m.ub(si + 4), m.ub(si + 5)
        if m.ub(si) & 1:                    # stereo : two channels, the pan split
            pan1, pan2 = 0, 0x7F
            v1 = s16(((0x7F if pan < 0x20 else 0x9F - pan) * vol) & 0xFFFF) >> 7
            v2 = s16(((0x7F if pan > 0x5F else pan + 0x20) * vol) & 0xFFFF) >> 7
        else:
            v1 = v2 = vol
            pan1 = pan2 = pan
        chans = [(m.ub(si + 1), v1, pan1)]
        if m.ub(si) & 1 and m.ub(si + 2):
            chans.append((m.ub(si + 2), v2, pan2))
        for c, v, p in chans:
            if m.ub(OWNER + c) != 2:
                control(m, c, 0x7B, 0)
                m.sb(OWNER + c, 2)
            program(m, c, prog - 1)
            m.sb(PROG_SENT + c, prog - 1)
            control(m, c, 7, v)
            control(m, c, 0xA, p)
            note(m, c, n, vel)
        m.sb(si + 3, n)
        m.sw(si + 8, t)
        return
    F_13b40(m, m.ub(si + 1))
    if m.ub(si) & 1:
        F_13b40(m, m.ub(si + 2))
    if not m.ub(si) & 2:
        m.sb(si + 1, 0)


def F_13df4(m):
    """Each tick : the envelopes of the sound effects (record flags : 1 next record, 2 note towards the
    target, 4 held, 8 note again)."""
    if not m.w(CARD) or not m.w(FREE):
        return
    for k in range(0x20):
        si = SLOTS + SLOT * k
        if not m.ul(si + 0xA) or not m.ub(si + 1):
            continue
        rec = m.ul(si + 0xA)
        fl = m.fb(rec)
        if fl & 4:
            continue
        m.sw(si + 8, m.w(si + 8) - 1)
        if m.w(si + 8):
            continue
        again = 0
        note(m, m.ub(si + 1), m.ub(si + 3), 0)
        if m.ub(si) & 1:
            note(m, m.ub(si + 2), m.ub(si + 3), 0)
        if fl & 2:
            target = m.fb(rec + 6)
            if target > m.ub(si + 3):
                m.sb(si + 3, m.ub(si + 3) + 1)
                again = 1
            elif target < m.ub(si + 3):
                m.sb(si + 3, m.ub(si + 3) - 1)
                again = 1
            else:
                m.sb(si + 3, m.fb(rec + 2))
        if fl & 8:
            again = 1
        if again:
            note(m, m.ub(si + 1), m.ub(si + 3), m.fb(rec + 3))
            m.sw(si + 8, m.fb(rec + 4) | (m.fb(rec + 5) << 8))
        elif fl & 1:
            m.sl(si + 0xA, far_add(rec, 8))
            F_13be9(m, k)
        else:
            F_13b40(m, m.ub(si + 1))
            if m.ub(si) & 1:
                F_13b40(m, m.ub(si + 2))
            if not m.ub(si) & 2:
                m.sb(si + 1, 0)


def F_13f4d(m, rec, flags, vol, pan, ident, prio):
    """A sound effect (0x13f4d) : record rec (far), flags (1 stereo : two channels, 2 slot kept), volume,
    pan, id, priority -> the slot (far pointer DGROUP:A54C + 0xE k) or 0. The slot of the same id
    stopped (its notes off) ; else a free slot ; the channels (0x13b9e)."""
    c1 = c2 = 0
    free = -1
    if not m.w(CARD):
        return 0
    k = 0
    while k < 0x20:
        si = SLOTS + SLOT * k
        if m.ub(si + 1) and m.uw(si + 6) == ident & 0xFFFF:
            c1, c2 = m.ub(si + 1), m.ub(si + 2)
            note(m, c1, m.ub(si + 3), 0)
            if m.ub(si) & 1:
                note(m, c2, m.ub(si + 3), 0)
            m.sb(si + 1, 0)
            break
        if not m.ub(si + 1):
            free = k
        k += 1
    if not c1 and free >= 0:
        k = free
        c1 = F_13b9e(m, prio)
        if c1 and flags & 1:
            c2 = F_13b9e(m, prio)
    if not c1 or (not c2 and flags & 1):
        return 0
    si = SLOTS + SLOT * k
    m.sb(si, flags)
    m.sb(si + 1, c1)
    m.sb(si + 2, c2)
    m.sb(si + 4, vol)
    m.sb(si + 5, pan)
    m.sw(si + 6, ident)
    m.sl(si + 0xA, rec)
    F_13be9(m, k)
    return si


def F_140d5(m, slot, ctl, val, ident):
    """Controller ctl of a sound effect (slot : DGROUP offset ; 7 volume, 0xA pan, else sent)."""
    if not m.w(CARD) or not slot:
        return
    if ident and m.uw(slot + 6) != ident & 0xFFFF:
        return
    if not m.ub(slot + 1):
        return
    if ctl == 7:
        m.sb(slot + 4, val)
    if ctl == 0xA:
        m.sb(slot + 5, val)
    c1, c2 = m.ub(slot + 1), m.ub(slot + 2)
    if m.ub(slot) & 1 and ctl == 0xA:
        pan, vol = m.ub(slot + 5), m.ub(slot + 4)
        v1 = s16(((0x7F if pan < 0x20 else 0x9F - pan) * vol) & 0xFFFF) >> 7
        v2 = s16(((0x7F if pan > 0x5F else pan + 0x20) * vol) & 0xFFFF) >> 7
        if m.ub(OWNER + c1) == 2:
            control(m, c1, 7, v1)
        if m.ub(OWNER + c2) == 2:
            control(m, c2, 7, v2)
        return
    if m.ub(OWNER + c1) == 2:
        control(m, c1, ctl, val)
    if m.ub(slot) & 1 and m.ub(OWNER + c2) == 2:
        control(m, c2, ctl, val)


def F_1424b(m, c):
    """Channel c given back to the music (if a sound effect has it) : its program, volume, pan."""
    if not m.w(CARD) or m.ub(OWNER + c) != 2:
        return
    F_13b40(m, c)
    control(m, c, 0x7B, 0)
    program(m, c, m.ub(PROG + c))
    m.sb(PROG_SENT + c, m.ub(PROG + c))
    control(m, c, 7, scaled(m, c))
    control(m, c, 0xA, m.ub(CH_PAN + c))
    m.sb(OWNER + c, 1)


def F_142b2(m, slot, ident):
    """A sound effect stopped (slot : DGROUP offset)."""
    if not m.w(CARD) or not m.w(FREE):
        return
    m.sw(FREE, 0)
    if slot and (not ident or m.uw(slot + 6) == ident & 0xFFFF) and m.ub(slot + 1):
        F_1424b(m, m.ub(slot + 1))
        if m.ub(slot) & 1:
            F_1424b(m, m.ub(slot + 2))
        m.sb(slot + 1, 0)
    m.sw(FREE, 1)


def F_14324(m, slot, ident):
    """A sound effect stopped (0 : all, of this id if ident)."""
    if not m.w(CARD):
        return
    if not slot:
        for k in range(0x20):
            F_142b2(m, SLOTS + SLOT * k, ident)
    else:
        F_142b2(m, slot, ident)


def F_1436f(m):
    """All the sound effects stopped, channels 2-9 given back to the music."""
    if not m.w(CARD) or not m.w(FREE):
        return
    m.sw(FREE, 0)
    for k in range(0x20):
        m.sb(SLOTS + SLOT * k + 1, 0)
    for c in range(2, 0xA):
        F_1424b(m, c)
    m.sw(FREE, 1)


# --- the sequencer ------------------------------------------------------------------------------------
def F_143ba(m, t):
    """Variable length number of track t -> 32 bits."""
    v = 0
    while True:
        b = track_byte(m, t)
        if not b & 0x80:
            return ((v << 7) + b) & M32
        v = ((v << 7) + (b & 0x7F)) & M32


def ldiv(a, b):
    """Borland LDIV (signed, towards 0)."""
    a, b = s32(a), s32(b)
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def F_144b4(m, t, kind, n):
    """Meta event kind of n bytes : 0x51 tempo (us per quarter note) -> A75F = us per MIDI tick x
    0x1317 / 0x4DB (1/65536 of a 60 Hz tick) ; skipped."""
    if kind == 0x51:
        v = 0
        p = m.ul(TRACK + 4 * t)
        for i in range(n):
            v = ((v << 8) + m.fb(far_add(p, i))) & M32
        r = ldiv(v, m.w(PPQ)) & M32
        r = (r * 0x1317) & M32
        r = r // 0x4DB
        m.sl(TICK_T, r)
    track_move(m, t, n)


def F_14575(m):
    """The track whose next event is the closest -> track ; its delta added to the time (x A75F), taken
    from all the tracks."""
    t, best = -1, 0x7FFFFFFF
    for s in range(m.w(NTRACKS)):
        if not m.w(T_OVER + 2 * s) and m.l(DELTA + 4 * s) < best:
            t, best = s, m.l(DELTA + 4 * s)
    if best:
        m.sl(TIME, m.l(TIME) + best * m.l(TICK_T))
    for s in range(m.w(NTRACKS)):
        m.sl(DELTA + 4 * s, m.l(DELTA + 4 * s) - best)
    return t


def take(m, c):
    """Channel c to the music (a sound effect lost it, or no owner) : notes off, program, volume, pan."""
    control(m, c, 0x7B, 0)
    if m.ub(PROG_SENT + c) != m.ub(PROG + c):
        if c != 0xA:
            program(m, c, m.ub(PROG + c))
        m.sb(PROG_SENT + c, m.ub(PROG + c))
    control(m, c, 7, scaled(m, c))
    control(m, c, 0xA, m.ub(CH_PAN + c))
    m.sb(OWNER + c, 1)


def jump_back(m, t, c):
    """Origin event FE : the pointer back by the word that follows (notes of channel c off)."""
    m.sw(FLAGS, m.w(FLAGS) | 1)
    control(m, c, 0x7B, 0)
    p = m.ul(TRACK + 4 * t)
    m.sl(TRACK + 4 * t, far_add(p, -(m.fb(p) | (m.fb(far_add(p, 1)) << 8))))


def F_14614(m):
    """The events due (time < 1 tick) -> 1 at the piece's end."""
    done = 0
    while not done:
        t = F_14575(m)
        if m.l(TIME) >= 0x10000:
            return 0
        b = track_byte(m, t)
        if 0x80 <= b < 0xF0:
            m.sb(STATUS + t, b)
            b = track_byte(m, t)
        st = m.ub(STATUS + t)
        if b < 0xF0:
            c = (st & 0xF) + 1
            if not m.ub(OWNER + c) or m.b(PRIO + c) < 0:
                take(m, c)
            if m.ub(OWNER + c) == 1:
                F_13aa6(m, c, 0)
            ev = st & 0xF0
            mine = m.w(ON) and m.ub(OWNER + c) == 1
            if ev in (0x80, 0x90):
                v = track_byte(m, t)
                if mine and c == 0xA and m.w(CARD) == 2:
                    note(m, m.ub(DRUM_CHAN + b), m.ub(DRUM_NOTE + b), v if ev == 0x90 else 0)
                elif mine:
                    note(m, c, b, v if ev == 0x90 else 0)
            elif ev == 0xA0:
                track_byte(m, t)
            elif ev == 0xB0:
                v = track_byte(m, t)
                if mine:
                    control(m, c, b, s16((v * m.w(VOL)) & 0xFFFF) >> 8 if b == 7 else v)
                if b == 7:
                    m.sb(CH_VOL + c, v)
                if b == 0xA:
                    m.sb(CH_PAN + c, v)
            elif ev == 0xC0:
                if mine:
                    program(m, c, b)
                    m.sb(PROG_SENT + c, b)
                m.sb(PROG + c, b)
            elif ev == 0xE0:
                v = track_byte(m, t)
                if mine:
                    bend(m, c, b, v)
        elif b in (0xF0, 0xF7):
            track_move(m, t, F_143ba(m, t))
        elif b == 0xFE:
            c = (st & 0xF) + 1
            kind = track_byte(m, t)
            n = track_byte(m, t)
            p = m.ul(TRACK + 4 * t)
            if kind == 0:                     # loop (no piece queued)
                if m.w(QUEUE):
                    track_move(m, t, n)
                else:
                    jump_back(m, t, c)
            elif kind == 1:                   # end (a piece queued)
                if m.w(QUEUE):
                    m.sw(FLAGS, m.w(FLAGS) | 1)
                    for k in range(2, 0xB):
                        if m.w(ON) and m.ub(OWNER + k) == 1:
                            control(m, k, 0x7B, 0)
                    return 1
            elif kind == 2:                   # jump (a piece queued)
                if m.w(QUEUE):
                    jump_back(m, t, c)
                else:
                    track_move(m, t, n)
            elif kind == 3:                   # position
                m.sw(POS, m.fb(p))
                track_move(m, t, n)
            elif kind in (4, 5):              # branch : jump if A532 differs (4) / equals (5)
                if (m.fb(far_add(p, 2)) != m.uw(BRANCH)) == (kind == 4):
                    jump_back(m, t, c)
                else:
                    track_move(m, t, n)
            else:
                track_move(m, t, n)
        elif b == 0xFF:
            kind = track_byte(m, t)
            n = F_143ba(m, t) & 0xFFFF
            F_144b4(m, t, kind, n)
            if kind == 0x2F:
                m.sw(T_OVER + 2 * t, 1)
                if all(m.w(T_OVER + 2 * s) for s in range(m.w(NTRACKS))):
                    done = 1
        if not done:
            d = F_143ba(m, t)
            m.sl(DELTA + 4 * t, m.l(DELTA + 4 * t) + s32(d))
    return done


def F_14c5e(m):
    """The piece stopped."""
    m.sw(OVER, 1)
    m.sl(PIECE, 0)
    m.sw(FLAGS, m.w(FLAGS) | 1)
    for c in range(1, 0x11):
        if m.ub(OWNER + c) == 1:
            control(m, c, 0x7B, 0)


def F_14c98(m, v):
    """Volume v (256 : full) to the music's channels."""
    m.sw(VOL, v)
    for c in range(2, 0xB):
        if m.ub(OWNER + c) == 1:
            control(m, c, 7, scaled(m, c))


def F_14ccc(m):
    """The 60 Hz interrupt : the fade, the events due, the next piece ; the envelopes."""
    if not m.w(CARD):
        return
    if m.w(FADE) and not m.w(OVER):
        m.sw(FADE_L, m.w(FADE_L) + m.w(FADE))
        if m.w(FADE_L) < 0:
            m.sw(FADE, 0)
        else:
            F_14c98(m, s16(((m.w(FADE_L) >> 8) * m.w(VOL_T)) & 0xFFFF) >> 7)
        if not m.w(FADE):
            if not m.w(NO_STOP):
                F_14c5e(m)
            F_14c98(m, m.w(VOL_T))
    if not m.w(OVER):
        assert not m.w(0xA92A), "EMS"
        m.sw(OVER, F_14614(m))
        if m.w(OVER):
            m.sw(FLAGS, m.w(FLAGS) | 1)
            m.sl(PIECE, 0)
        m.sl(TIME, m.l(TIME) - 0x10000)
    elif m.ul(NEXT):
        cur = m.ul(PIECE)
        F_153f0(m, m.ul(NEXT))
        if m.w(FLAGS) & 4:
            m.sl(NEXT, cur)
            m.sw(FLAGS, m.w(FLAGS) & ~4)
    F_13df4(m)


def F_14dec(m, only):
    """Tracks to their start (only : the single track played, -1 all) ; controllers reset."""
    for c in range(2, 0xB):
        control(m, c, 0x79, 0)
    for s in range(m.w(NTRACKS)):
        m.sl(DELTA + 4 * s, 0)
        m.sw(T_OVER + 2 * s, 0 if only in (-1, s) else 1)
        track_move(m, s, 8)
        m.sl(DELTA + 4 * s, m.l(DELTA + 4 * s) + s32(F_143ba(m, s)))
    for a in (POS, QUEUE, OVER):
        m.sw(a, 0)
    m.sw(ENDING, 1)
    m.sw(FLAGS, (m.w(FLAGS) & ~1) | 2)
    m.sl(NEXT, 0)


def fade_step(n):
    return -((0x8000 // (n & 0xFFFF)) & 0xFFFF)


def F_14e8b(m, n):
    """The piece stopped (0x149e) : at once, or faded out in n ticks."""
    m.sw(FLAGS, m.w(FLAGS) & ~2)
    if not m.w(CARD):
        return
    if not m.w(FADE):
        m.sw(FADE_L, 0x7FFF)
    m.sl(NEXT, 0)
    if n:
        m.sw(FADE, fade_step(n))
        m.sw(NO_STOP, 0)
    else:
        m.sw(FADE, 0)
        F_14c5e(m)
        F_14c98(m, m.w(VOL_T))


def F_151f1(m, p):
    """Piece p (far : an Origin MIDI file, MThd then MTrk) started -> 1 (0 : not a MIDI file)."""
    m.sw(OVER, 1)
    m.sl(PIECE, p)
    assert not m.w(0xA92A), "EMS"
    if p == 0:                          # (no piece : the game without expanded memory asks for one not loaded ; 0x15241)
        return 0

    def tag(o, s):
        return all(m.fb(far_add(p, o + i)) == ord(s[i]) for i in range(4))

    def length(o):                      # (0x1447b : 16 bits, sign-extended)
        return s16((m.fb(far_add(p, o + 6)) << 8) | m.fb(far_add(p, o + 7)))

    def word(o):
        return (m.fb(far_add(p, o)) << 8) | m.fb(far_add(p, o + 1))

    ok = 1
    si = 0
    while not tag(si, "MThd"):
        if tag(si, "MTrk"):
            ok = 0
            break
        si = (si + length(si) + 8) & 0xFFFF
    if length(si) != 6:
        ok = 0
    if ok:
        m.sw(FORMAT, word(si + 8))
        m.sw(NTRACKS, word(si + 0xA))
        m.sw(PPQ, word(si + 0xC))
        if not 0 <= m.w(FORMAT) <= 2 or not 0 <= m.w(NTRACKS) <= 0x20:
            ok = 0
    if ok:
        for k in range(m.w(NTRACKS)):
            while not tag(si + 0xE, "MTrk"):
                si = (si + length(si + 0xE) + 8) & 0xFFFF
            m.sl(TRACK + 4 * k, far_add(p, si + 0xE))
            si = (si + length(si + 0xE) + 8) & 0xFFFF
        F_14dec(m, -1)
    return ok


def F_153f0(m, p):
    """Piece p at once (0x1a5a) -> 1 if started."""
    if not m.w(CARD):
        return 0
    F_14e8b(m, 0)
    m.sw(FADE, 0)
    return F_151f1(m, p)


def F_1541b(m, p, n, flags):
    """Piece p after a fade of n ticks of the current one (0x1a86 ; 0 : at once)."""
    m.sw(FLAGS, flags)
    if not m.w(CARD):
        return
    if not m.w(FADE):
        m.sw(FADE_L, 0x7FFF)
    if n:
        m.sw(FADE, fade_step(n))
        m.sl(NEXT, p)
        m.sw(NO_STOP, 0)
        m.sw(ENDING, 0)
    else:
        m.sw(FADE, 0)
        m.sl(NEXT, 0)
        F_151f1(m, p)


def F_15489(m, p, flags):
    """Piece p at the end of the current one (0x1af2 ; flags 4 : the current one again after it)."""
    m.sl(NEXT, p)
    m.sw(QUEUE, 1)
    m.sw(ENDING, 0)
    m.sw(FLAGS, flags)


def F_154cc(m, v):
    """General volume v (256 : full)."""
    if not m.w(CARD):
        return
    m.sw(VOL_T, v)
    if not m.w(FADE):
        m.sw(VOL, v)
    for c in range(2, 0xB):
        if m.ub(OWNER + c) == 1:
            control(m, c, 7, s16((m.ub(CH_VOL + c) * v) & 0xFFFF) >> 8)


def F_15516(m, on):
    """Music on / off (Ctrl S : A536)."""
    if not m.w(CARD) or (1 if on else 0) == m.w(ON):
        return
    m.sw(ON, on)
    for c in range(2, 0xB):
        if m.ub(OWNER + c) != 1:
            continue
        if on:
            if c != 0xA:
                program(m, c, m.ub(PROG + c))
            m.sb(PROG_SENT + c, m.ub(PROG + c))
            control(m, c, 7, scaled(m, c))
            control(m, c, 0xA, m.ub(CH_PAN + c))
        else:
            control(m, c, 0x7B, 0)


def F_15172(m):
    """The sound stopped (end of the game) : slots, channels 2-9, notes off ; the driver's entry 3."""
    if not m.w(CARD):
        return
    m.sw(FREE, 0)
    m.sw(OVER, 1)
    m.sl(PIECE, 0)
    m.sl(NEXT, 0)
    m.sw(FLAGS, 0)
    for k in range(0x20):
        m.sb(SLOTS + SLOT * k + 1, 0)
    for c in range(2, 0xA):
        F_1424b(m, c)
    for c in range(1, 0x11):
        control(m, c, 0x7B, 0)
    notes_off(m)


# --- the driver's start (STRAX.DRV block 0, entry 2 : 0x2c5) : the MT-32's memory ----------------------
def sysex(addr, data):
    """A Roland DT1 message (0x161 : one message, the data <= 256 bytes) : address (3 bytes), data,
    checksum."""
    a = [addr[0] & 0x7F, addr[1] & 0x7F, addr[2] & 0x7F]
    return [0xF0, 0x41, 0x10, 0x16, 0x12] + a + list(data) + [-(sum(a) + sum(data)) & 0x7F, 0xF7]


def start_messages(drv, tim):
    """The messages sent at the start : the driver's byte 1 to 7F007F (sic), its text to the display
    (200000 ; WC2's block : the text at 2Bh, the patch at 3Fh, WC1's + 2), then each timbre of WING2.TIM (block 0 : a count, then 247 bytes : the timbre 246, its
    program + 1) to the timbre memory (08 2i 00) and a patch (05 : the driver's template, timbre i)
    -> list of (bytes, wait after it in PIT units of 1 193 182 Hz : 0x17318 after the message, 0x2E630
    at the end of 0x161, 240 ms)."""
    w = 0x17318 + 0x2E630
    r = [(sysex((0x7F, 0x00, 0x7F), drv[1:2]), w), (sysex((0x20, 0, 0), drv[0x2B:0x3F]), w)]
    k = 1
    for i in range(tim[0]):
        rec = tim[k:k + 0xF7]
        n = i & 0x3F
        p = ((rec[0xF6] - 1) & 0x7F) << 4
        r.append((sysex((8, n << 1, 0), rec[:0xF6]), w))
        patch = bytearray(drv[0x3F:0x47])
        patch[1] = n
        r.append((sysex((5, p >> 8, (p & 0xFF) >> 1), patch), w))
        k += 0xF7
    return r
