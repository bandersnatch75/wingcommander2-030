#!/usr/bin/env python3
# Model of the scene VM of WC2.EXE (docs/analysis.md, "Scenes") : 0x4d320 (overlay 0x4ab30) runs the script of an object
# (si : 0 a sprite, 1 a plane, 2 a sequence, 3 a scene) one op at a time (dispatch 0x4d5f4, handlers at cs:51D0) until a
# yield. Checked op by op against the original by test_scenevm.py.
# Memory : linear (the scripts, the objects and the variables are far memory) ; unsigned words, m16 to sign them.
# The frame of 0x4d320 (bp) : -2/-4 the ip (segment, offset), -0B a flag (1 : jz/jnz as written), -0C the value returned
# at a yield, -0E the expression stack's pointer (near, SS = DS) ; the stack : words from bp-1E down to bp-30 (push
# limit bp-30, pop limit bp-1C) ; +6 the kind (si), +8 a far pointer to where the object's ip is kept.
import struct

M16 = 0xFFFF
# the engine's variables (DS)
OBJ = {0: 0x93F5, 1: 0x93F9, 2: 0x93FD}                 # far pointers : the current sprite, plane, sequence
LISTS = {0: (0x9D0E, 0x93C6), 1: (0x9D12, 0x93CA), 2: (0x9D16, 0x93CE)}   # files list (kind) ; table of the objects
LEVEL = 0x950B                                          # the level of the scene playing (its files carry it)
SKIP, SKIPPING, DONE = 0x93DA, 0x93D7, 0x93DB           # a key skips ; (other) ; the end asked
VARS = 0xCF3A                                           # far pointer : the variables (the gameflow's globals)
CLOCK = 0xD130                                          # long : the clock (ticks of the timer)
JUMP = 0xCF0A                                           # the last relative jump read (a global the original writes)
RANDOM3 = 0xA904


class NotModelled(Exception):
    pass


class Return(int):
    """What an op returns when the call of 0x4d320 ends (a yield) : the value in al."""


def sbyte(v):
    return v - 0x100 if v & 0x80 else v


def m16(v):
    v &= M16
    return v - 0x10000 if v & 0x8000 else v


class LowByte(int):
    """An argument pushed as a word whose high byte is the caller's leftover (al pushed with ax) : compared on its low byte."""
    def __new__(cls, v):
        return super().__new__(cls, v & 0xFF)

    def __eq__(self, other):
        return (int(other) & 0xFF) == int(self)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = int.__hash__


class Mem:
    """Linear memory : get(a) gives a byte (the test : the original's memory before the op) ; writes kept in w."""

    def __init__(self, get, ds):
        self.get, self.ds, self.writes = get, ds, {}
        self.calls = []                                 # the engine's functions called : [file offset, [args]]
        self.bench_calls = []                           # (the test : the original's calls, their writes and results)
        self.after = {}                                 # memory as the engine's calls left it
        self.now = None                                 # (the test : the clock after a wait, the original's)
        self.clock_reads = None                         # (the test : [(address, word)] the clock as the original read it)

    def b(self, a):
        a &= 0xFFFFF
        if a in self.writes:
            return self.writes[a]
        return self.after[a] if a in self.after else self.get(a)

    def more(self, f):
        """The original's next engine call is f (the test ; else : no)."""
        return len(self.bench_calls) > len(self.calls) and self.bench_calls[len(self.calls)][0] == f

    def call(self, f, *args):
        """An engine function (not modelled here) : asked ; the test gives back what the original's did : (ax, dx)."""
        self.calls.append([f, [LowByte(x) if isinstance(x, LowByte) else x & M16 for x in args]])
        if getattr(self, "strict", False) and (len(self.bench_calls) < len(self.calls) or self.bench_calls[len(self.calls) - 1][0] != f):
            raise RuntimeError("call %x : not the original's" % f)
        if len(self.bench_calls) >= len(self.calls):
            rec = self.bench_calls[len(self.calls) - 1]
            if rec[0] == f:
                for x, v in rec[2].items():
                    self.writes.pop(x, None)
                    self.after[x] = v
                return rec[3], rec[4]
        return 0, 0

    def w(self, a):
        return self.b(a) | self.b(a + 1) << 8

    def l(self, a):
        return self.w(a) | self.w(a + 2) << 16

    def sb(self, a, v):
        self.writes[a & 0xFFFFF] = v & 0xFF

    def sw(self, a, v):
        self.sb(a, v)
        self.sb(a + 1, v >> 8)

    def sl(self, a, v):
        self.sw(a, v)
        self.sw(a + 2, v >> 16)

    def clock(self, waited=False):
        """The clock (long D130) ; after a wait : as it was then (the test : as the original read it, its words in turn ;
        after a wait : its last reads)."""
        if self.clock_reads:
            if waited:
                got = dict(self.clock_reads[-2:])
                self.clock_reads.clear()
            else:
                got = dict(self.clock_reads[:2])
                del self.clock_reads[:2]
            return got.get(CLOCK, self.dw(CLOCK)) | got.get(CLOCK + 2, self.dw(CLOCK + 2)) << 16
        if waited and self.now:
            return int.from_bytes(bytes(self.now()), "little")
        return self.dw(CLOCK) | self.dw(CLOCK + 2) << 16

    def clock_word(self, a):
        """A word of the clock (DS a) read alone : the test : the next one the original read, if it is that one."""
        if self.clock_reads and self.clock_reads[0][0] == a:
            return self.clock_reads.pop(0)[1]
        return self.dw(a)

    # DS
    def dw(self, a):
        return self.w(self.ds + a)

    def db(self, a):
        return self.b(self.ds + a)

    def dsw(self, a, v):
        self.sw(self.ds + a, v)

    def dsb(self, a, v):
        self.sb(self.ds + a, v)

    def far(self, a):
        """The far pointer at a (linear) -> linear address."""
        return ((self.w(a + 2) << 4) + self.w(a)) & 0xFFFFF

    def dfar(self, a):
        return self.far(self.ds + a)


class Frame:
    """One call of 0x4d320 : bp linear (SS = DS)."""

    def __init__(self, m, bp):
        self.m, self.bp = m, bp
        self.kind = m.w(bp + 6)

    def ip(self):
        return ((self.m.w(self.bp - 2) << 4) + self.m.w(self.bp - 4)) & 0xFFFFF

    def advance(self, n):
        self.m.sw(self.bp - 4, self.m.w(self.bp - 4) + n)

    def fetch(self):
        v = self.m.b(self.ip())
        self.advance(1)
        return v

    def fetchw(self):
        v = self.m.w(self.ip())
        self.advance(2)
        return v

    def var_index(self):
        """Bytes FFh added, then one more."""
        n = 0
        while True:
            c = self.fetch()
            n += c
            if c != 0xFF:
                return n & M16

    # the expression stack (near pointers in DS)
    def sp(self):
        return self.m.w(self.bp - 0xE)

    def pop(self):
        s = self.sp()
        if s >= (self.bp - 0x1C - self.m.ds) & M16:
            raise NotModelled("pop : the stack empty (an error)")
        self.m.sw(self.bp - 0xE, s + 2)
        v = self.m.dw(s)
        return v

    def push(self, v):
        s = self.sp()
        if s <= (self.bp - 0x30 - self.m.ds) & M16:
            raise NotModelled("push : the stack full (an error)")
        s = (s - 2) & M16
        self.m.dsw(s, v)
        self.m.sw(self.bp - 0xE, s)

    def top(self):
        return self.m.dw(self.sp())

    def set_top(self, v):
        self.m.dsw(self.sp(), v)

    def jump(self):
        """ip += the word at ip (from the operand) ; CF0A = that word."""
        rel = self.m.w(self.ip())
        self.m.dsw(JUMP, rel)
        self.advance(rel)

    def cond(self, forced):
        """jz / jnz : the popped value, forced when skipping (93DA) and the flag (bp-0B) is clear ; 0 when done (93DB)."""
        m = self.m
        v = self.pop()
        if m.b(self.bp - 0xB) == 0 and m.db(SKIP) and m.db(SKIPPING) == 0:
            v = forced
        if m.db(DONE):
            v = 0
        return v


def obj(m, k):
    return m.dfar(OBJ[k])


def files(m, k):
    """0x4b300 : the files of kind k loaded at the current level (list at 9D0E, 9D12 ... ; +2C the level, +2E the next)."""
    head = LISTS[k][0] if k in LISTS else k
    a = m.dfar(head)
    p = m.w(m.ds + head) | m.w(m.ds + head + 2)
    while p:
        if m.w(a + 0x2C) == m.dw(LEVEL):
            return a
        nxt = m.far(a + 0x2E)
        p = m.w(a + 0x2E) | m.w(a + 0x30)
        a = nxt
    raise NotModelled("4b300 : no file of the level (an error)")


def files2_ptr(m, head):
    """0x4b2c0 as the original returns it : (offset, segment) of the record."""
    a = m.dfar(head)
    off, seg = m.w(m.ds + head), m.w(m.ds + head + 2)
    while off | seg:
        if m.w(a) == m.dw(LEVEL):
            return off, seg
        off, seg = m.w(a + 0x14), m.w(a + 0x16)
        a = m.far(a + 0x14)
    raise NotModelled("4b2c0 : no record of the level (an error)")


def entry(m, k, n):
    """The far pointer (offset, segment) of object n of the file's table (k : 0 sprites, 1 planes, 2 sequences)."""
    f = files(m, LISTS[k][0])
    i = m.w(m.far(f + 0x26) + 2 * n)
    a = m.dfar(LISTS[k][1]) + 4 * i
    return m.w(a), m.w(a + 2), i


def random3(m, lo, hi):
    """0x16ac7 (flight.random3) on linear memory."""
    lo, hi = sorted((lo & M16, hi & M16))
    a = m.ds + RANDOM3
    e = m.l(a)
    e = (3 * e + ((e & 0xFFFF) << 16)) & 0xFFFFFFFF
    m.sl(a, e)
    return (((e >> 16) % (hi - lo + 1) if hi - lo < 0xFFFF else 0) + lo) & M16


# --- the ops ------------------------------------------------------------------------------------------------------
def binary(f):
    def op(fr):
        v = fr.pop()
        fr.set_top(f(fr.top(), v))
    return op


def idiv(a, b, rem):
    a, b = m16(a), m16(b)
    if b == 0:
        raise NotModelled("division by zero")
    q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
    return a - q * b if rem else q


def compare(f):
    return binary(lambda a, b: int(f(m16(a), m16(b))))


def op_random(fr):
    hi = fr.pop()
    lo = fr.pop()
    fr.m.sw(fr.bp - 0x10, lo)
    fr.push(random3(fr.m, hi, lo))


def op_jz(fr):
    if fr.cond(0) == 0:
        fr.jump()
    else:
        fr.advance(2)


def op_jnz(fr):
    if fr.cond(1) == 1:
        fr.jump()
    else:
        fr.advance(2)


def op_object(k, error):
    """1F-21 : the current sprite, plane, sequence : the file's entry (byte) -> the table of the objects."""
    def op(fr):
        m = fr.m
        f = files(m, LISTS[k][0])
        tab = m.far(f + 0x26)
        n = m.w(tab + 2 * m.b(fr.ip()))
        a = m.dfar(LISTS[k][1]) + 4 * n
        m.dsw(OBJ[k], m.w(a))
        m.dsw(OBJ[k] + 2, m.w(a + 2))
        fr.advance(1)
        test = OBJ[1] if k == 2 else OBJ[k]                 # (the sequence's : the plane tested, as written)
        if m.dw(test) | m.dw(test + 2) == 0:
            raise NotModelled(f"{error} : no object (an error message)")
    return op


def op_yield(fr):
    m = fr.m
    a = m.far(fr.bp + 8)
    m.sw(a, m.w(fr.bp - 4))
    m.sw(a + 2, m.w(fr.bp - 2))
    return Return(0)


def op_load(fr):
    m = fr.m
    n = fr.var_index()
    fr.push(m.w(m.dfar(VARS) + 2 * n))


def op_store(fr):
    m = fr.m
    n = fr.var_index()
    v = fr.pop()
    m.sw(m.dfar(VARS) + 2 * n, v)


def op_loadi(fr):
    m = fr.m
    n = fr.fetchw()
    n = (n + fr.pop()) & M16
    fr.push(m.w(m.dfar(VARS) + 2 * n))


def op_storei(fr):
    m = fr.m
    n = fr.fetchw()
    n = (n + fr.pop()) & M16
    v = fr.pop()
    m.sw(m.dfar(VARS) + 2 * n, v)


def op_frame_next(fr):
    a = obj(fr.m, 0)
    m = fr.m
    m.sw(a + 0xE, m.w(a + 0xE) + 1 if m16(m.w(a + 0xE)) < m16(m.w(a + 0xC) - 1) else 0)


def op_frame_prev(fr):
    a = obj(fr.m, 0)
    m = fr.m
    m.sw(a + 0xE, m.w(a + 0xE) - 1 if m.w(a + 0xE) else m.w(a + 0xC) - 1)


def field_push(k, size, off):
    def op(fr):
        a = obj(fr.m, k) + off
        fr.push(sbyte(fr.m.b(a)) if size == "b" else fr.m.w(a))
    return op


def field_set(k, size, off):
    def op(fr):
        v = fr.pop()
        a = obj(fr.m, k) + off
        (fr.m.sb if size == "b" else fr.m.sw)(a, v)
    return op


def sl32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def seq_local(fr):
    """The sequence's locals : far pointer at +13, a byte operand the index."""
    m = fr.m
    return m.far(obj(m, 2) + 0x13) + 2 * fr.fetch()


def op_seq_load(fr):
    a = seq_local(fr)
    fr.push(fr.m.w(a))


def op_seq_store(fr):
    v = fr.pop()
    fr.m.sw(seq_local(fr), v)


def clock_pair(m):
    """The clock as the original reads it : D132, then D130 (the test : its reads in turn, Mem.clock_word)."""
    hi = m.clock_word(CLOCK + 2)
    return m.clock_word(CLOCK) | hi << 16


def clock_cmp(m, end):
    """end against the clock (-1, 0, 1) : D132 read, D130 only when the high words are equal."""
    hi, eh = m16(m.clock_word(CLOCK + 2)), m16(end >> 16)
    if eh != hi:
        return 1 if eh > hi else -1
    lo, el = m.clock_word(CLOCK), end & M16
    return (el > lo) - (el < lo)


def spent(m):
    """A wait of the test : the original's reads all used (the model elsewhere : NotModelled, not a loop for ever)."""
    if m.clock_reads is not None and not m.clock_reads:
        raise NotModelled("a wait : the original's clock reads all used")


def seq_end(m):
    """The end of the sequence's wait : +19 (long) + +17 (signed)."""
    s = obj(m, 2)
    return sl32((m.w(s + 0x19) | m.w(s + 0x1B) << 16) + m16(m.w(s + 0x17)))


def op_seq_wait(fr):
    """6B : the sequence waits n ticks : first the end of the last wait (n not 0, no skip) ; +17 = n, +19 = now."""
    m = fr.m
    v = fr.pop()
    if v and m.db(SKIP) == 0:
        while clock_cmp(m, seq_end(m)) > 0:            # (the end of the last wait)
            spent(m)
    s = obj(m, 2)
    m.sw(s + 0x17, v)
    c = clock_pair(m)
    m.sw(s + 0x19, c)
    m.sw(s + 0x1B, c >> 16)


NEXT_FRAME = 0xCE04                                     # long : when the next image may be shown
RATE = 0x9407                                           # ticks between the images (0 : no wait)


def op_show(fr):
    """7C : waits for the time of the next image, shows it (0x4b3ea : the scene drawn, 0x4ae66 if 9512, 0x4c517), the next
    image's time."""
    m = fr.m
    if m.db(SKIPPING) or m.db(SKIP):
        return
    while sl32(clock_pair(m)) < sl32(m.dw(NEXT_FRAME) | m.dw(NEXT_FRAME + 2) << 16):
        spent(m)
    m.call(0x4B3EA, 0xCE08, 0xB3F8)
    if m.dw(0x9512):
        m.call(0x4AE66)
    m.call(0x4C517)
    m.dsb(0xCE3E, 1)
    if m.dw(RATE):
        c = clock_pair(m) + m.dw(RATE)
        m.dsw(NEXT_FRAME, c)
        m.dsw(NEXT_FRAME + 2, c >> 16)


def op_flag(fr):
    """B8 : a value popped (lost) ; the flag bp-0B set (jz / jnz as written even when skipping)."""
    fr.pop()
    fr.m.sb(fr.bp - 0xB, 1)


def text_of(fr):
    """The far pointer of text n (word operand) of the scene's file (9D1E : +2 the table) -> CF30 ; CF0C = n."""
    m = fr.m
    n = fr.fetchw()
    m.dsw(0xCF0C, n)
    a = m.far(m.dfar(0x9D1E) + 2) + 4 * n
    m.dsw(0xCF30, m.w(a))
    m.dsw(0xCF32, m.w(a + 2))


def op_log(fr):
    """B9 : a value and a text to the log (9512 : its handle ; none here)."""
    m = fr.m
    v = fr.pop()
    text_of(fr)
    if m.dw(0x9512):
        m.call(0x23B6, m.dw(0x9512), 0x9BC2, m.dw(0xCF30), m.dw(0xCF32), v)


def op_sequence(fr):
    """88 : runs sequence n (0x4c704(1, 0, 0, its pointer)) ; skipped in a scene (si 3) : the skip over."""
    m = fr.m
    off, seg, _ = entry(m, 2, fr.fetch())
    m.call(0x4C704, 1, 0, 0, off, seg)
    if m.db(SKIP) and fr.kind == 3:
        m.dsb(SKIP, 0)


def op_sprite_show(fr):
    """6D : sprite n (FF : the current one) shown : 0x4c9ee, 0x4c24f ; 963C = the current plane."""
    m = fr.m
    if m.db(0x93E0) == 0 and (m.db(SKIP) or m.db(SKIPPING)):
        fr.advance(1)
        return
    n = fr.fetch()
    m.dsw(0x963C, 0)
    m.dsw(0x963E, 0)
    if n != 0xFF:
        off, seg, _ = entry(m, 0, n)
    else:
        off, seg = m.dw(OBJ[0]), m.dw(OBJ[0] + 2)
    if n != 0xFF or off | seg:
        m.call(0x4C9EE, off, seg)
        m.call(0x4C24F, off, seg)
    m.dsw(0x963C, m.dw(OBJ[1]))
    m.dsw(0x963E, m.dw(OBJ[1] + 2))


def op_file(fr):
    """77 : a file of shapes (0x5081e(9B8A, 0, 2, n) -> CED4) for the current object (si 0-2) : if it had one, CED4's freed
    (0x50550(&CED4), as written) ; a sprite with +10 (a scene's own) : freed too, kept otherwise."""
    m = fr.m
    n = fr.fetch()
    off, seg = m.call(0x5081E, 0x9B8A, 0, 2, n, 0)
    m.dsw(0xCED4, off)
    m.dsw(0xCED6, seg)
    if fr.kind > 2:
        return
    if m.dw(OBJ[fr.kind]) | m.dw(OBJ[fr.kind] + 2) == 0:
        raise NotModelled("77 : no object (an error message)")
    o = obj(m, fr.kind)
    at = (0x24, 0xA, 0x13)[fr.kind]
    if m.w(o + at) | m.w(o + at + 2):
        m.call(0x50550, 0xCED4, m.ds >> 4)
    if fr.kind == 0 and m.w(o + 0x10) | m.w(o + 0x12):
        m.call(0x50550, 0xCED4, m.ds >> 4)
        return
    m.sw(o + at, m.dw(0xCED4))
    m.sw(o + at + 2, m.dw(0xCED6))


SOUND_CARD = 0xA52C                                     # 1, 2 : a card that plays the voices


def op_append(fr):
    """79 : a byte of the file's table (k : 0 the plane's buffer +10/+E, 1 the sequence's +3/+1, 2 9401's ; 3 none)."""
    m = fr.m
    if m.db(SKIPPING):
        fr.advance(2)
        return
    k = sbyte(fr.fetch())
    if not 0 <= k <= 3:
        return
    if k == 3:
        fr.advance(1)
        return
    holder, err = ((OBJ[1], "9C15"), (OBJ[2], "9C19"), (0x9401, "9C1D"))[k]
    if m.dw(holder) | m.dw(holder + 2) == 0:
        raise NotModelled(f"79 : {err} (an error message)")
    f = files(m, LISTS[k][0])
    v = m.b(m.far(f + 0x26) + 2 * m.b(fr.ip()))
    o = m.dfar(holder)
    buf, count = (0x10, 0xE) if k == 0 else (3, 1)
    n = m.w(o + count)
    m.sw(o + count, n + 1)
    m.sb(m.far(o + buf) + n, v)
    fr.advance(1)


def op_sprite_set(fr):
    """78 : the current sprite (none : the first) : +4 kind, +A, +C count, +E 0 ; its images (n) : 0x4ff76(1, n, the
    level's record) -> +6, or (kind 4) 0x4cb1a ; a scene's own sprite (+10) : at its level (+47)."""
    m = fr.m
    o = obj(m, 0)
    if m.w(o + 0x10) | m.w(o + 0x12):
        m.dsw(0xCED8, m.dw(LEVEL))
    if m.dw(OBJ[0]) | m.dw(OBJ[0] + 2) == 0:
        a = m.dfar(0x93C6)
        m.dsw(OBJ[0], m.w(a))
        m.dsw(OBJ[0] + 2, m.w(a + 2))
    if m.dw(OBJ[0]) | m.dw(OBJ[0] + 2) == 0:
        raise NotModelled("78 : no sprite (an error message)")
    o = obj(m, 0)
    m.sw(o + 4, fr.fetch())
    m.sw(o + 0xA, fr.fetch())
    m.sw(o + 0xC, fr.fetch())
    m.sw(o + 0xE, 0)
    n = fr.var_index()
    if m.w(o + 0x10) | m.w(o + 0x12):
        m.dsw(LEVEL, m.w(o + 0x47))
    rec = files2_ptr(m, 0x9D2A)
    if m.w(o + 4) != 4:
        off, seg = m.call(0x4FF76, 1, n, *rec)
        m.sw(o + 6, off)
        m.sw(o + 8, seg)
    else:
        m.call(0x4CB1A, m.dw(OBJ[0]), m.dw(OBJ[0] + 2), n, *rec)
    if m.w(o + 0x10) | m.w(o + 0x12):
        m.dsw(LEVEL, m.dw(0xCED8))


def op_window(fr):
    """7F : the picture's window from line n : CE0C-CE12, CF12-CF18 ; B3F8 and CF5E (screens) set up (0x4d0bb,
    0x4d09b, 0x4aee4)."""
    m = fr.m
    n = sbyte(fr.fetch())
    m.dsw(0xCE52, n)
    if m.dw(0xCF5E) == m.dw(0xB3F8):
        m.dsw(0xCF5E, 0)
    for a, v in ((0xCE0C, 0), (0xCE0E, n), (0xCE10, 0x13F), (0xCE12, n + 0x7D), (0xCF12, 0x10), (0xCF14, n + 0x7E),
                 (0xCF16, 0x12F), (0xCF18, 0xC7)):
        m.dsw(a, v)
    m.call(0x4D0BB, 0xB3F8)
    for a, v in ((0xB3FC, 0), (0xB3FE, 0), (0xB400, 0x13F), (0xB402, 0x7D)):
        m.dsw(a, v)
    m.call(0x4D09B, 0xB3F8, 0, 0)
    m.call(0x4AEE4)
    m.call(0x4D0BB, 0xCF5E)
    for a, v in ((0xCF62, 0), (0xCF64, 0), (0xCF66, 0x11F), (0xCF68, 0x24)):
        m.dsw(a, v)
    m.call(0x4D09B, 0xCF5E, 0, 0)


def op_colour(fr):
    """81 : CEEA = a colour (93D6 = 0Dh : through the table 9409)."""
    m = fr.m
    v = fr.pop()
    if m.db(0x93D6) == 0xD:
        v = m.db((v + 0x9409) & M16)
    m.dsb(0xCEEA, v)


def op_font(fr):
    """82 : a font (0x4ff76(1, n, the level's record at 9D22) -> CEE6) ; A866 = a byte ; CED0 = the level."""
    m = fr.m
    n = fr.fetch()
    off, seg = m.call(0x4FF76, 1, n, *files2_ptr(m, 0x9D22))
    m.dsw(0xCEE6, off)
    m.dsw(0xCEE8, seg)
    m.dsb(0xA866, fr.fetch())
    m.dsw(0xCED0, m.dw(LEVEL))


def op_palette_fade(fr):
    """83 : a palette n (0x4ff76(1, n, 9D32's record) -> CF72), faded (0x4b4aa(0, steps + 1, first)), freed (0x5024d)."""
    m = fr.m
    if m.db(SKIPPING):
        raise NotModelled("83 : while skipping (0x35c2)")
    n = fr.fetch()
    rec = files2_ptr(m, 0x9D32)
    m.dsw(0xCDFE, rec[0])
    m.dsw(0xCE00, rec[1])
    off, seg = m.call(0x4FF76, 1, n, *rec)
    m.dsw(0xCF72, off)
    m.dsw(0xCF74, seg)
    a = fr.fetch()
    b = fr.fetch() + 1
    m.call(0x4B4AA, 0, b, a)
    m.call(0x5024D, n, m.dw(0xCDFE), m.dw(0xCE00))
    m.dsw(0xCF72, 0)
    m.dsw(0xCF74, 0)


def op_speech_file(fr):
    """84 : the voices' file n (a card that plays them, not skipping) : 0x143ff, 93BE freed (0x50550), 0x4ff76(3, n)."""
    m = fr.m
    n = fr.fetch()
    if m.dw(SOUND_CARD) not in (1, 2) or m.db(SKIPPING):
        return
    m.call(0x1436F)
    m.call(0x50550, 0x93BE, m.ds >> 4)
    off, seg = m.call(0x4FF76, 3, n, *files2_ptr(m, 0x9D3A))
    m.dsw(0x93BE, off)
    m.dsw(0x93C0, seg)


def op_scene(fr):
    """89 : plays scene n (its file : 0x4ff76(0, n), the level + 1 (9509, 950B), 0x50fd2 (load), 0x4acf2, 0x586d0, 0x4c57b,
    0x4c4ed, 0x4c023 (runs its scene), 0x51a7c, back to this level, 0x5024d (freed))."""
    m = fr.m
    m.dsw(0x93D8, 0x40)
    n = fr.fetch()
    if m.db(SKIPPING):
        return
    off, seg = m.call(0x4FF76, 0, n, *files2_ptr(m, 0x9D36))
    saved = m.dw(0x9D36), m.dw(0x9D38)
    m.dsb(0x93E0, 0)
    m.dsb(SKIP, 0)
    m.dsw(0x9509, m.dw(0x9509) + 1)
    m.dsw(LEVEL, m.dw(0x9509))
    m.call(0x5110F, off, seg)
    m.call(0x4ACF2)
    m.call(0x586D0, 0, 2, m.dw(0xCED2), m.ds >> 4)
    m.call(0x4C57B)
    m.call(0x4C4ED, 0xCF0E, 0)
    f = files(m, 0x9D1A)
    i = m.w(m.far(f + 0x26))
    a = m.dfar(0x93D2) + 4 * i
    m.call(0x4C023, m.w(a), m.w(a + 2))
    m.call(0x51A7C, m.dw(0x9509))
    m.dsw(0x9D36, saved[0])
    m.dsw(0x9D38, saved[1])
    m.dsw(0x9509, m.dw(0x9509) - 1)
    m.dsw(LEVEL, m.dw(0x9509))
    m.dsb(SKIP, 0)
    m.call(0x5024D, n, *files2_ptr(m, 0x9D36))
    m.dsb(0x93E0, 0)


def op_say(fr):
    """91 : voice n (not skipping) : 0x13f4d(93BE + 8 n, 93C0, 0, the volume popped, 93BD, n, 1), 0x4b587(n, its handle)."""
    m = fr.m
    n = fr.fetch()
    if m.db(SKIP) or m.db(SKIPPING):
        fr.pop()
        return
    v = fr.pop()
    h = m.call(0x13F4D, m.dw(0x93BE) + 8 * n, m.dw(0x93C0), 0, v, m.db(0x93BD), n, 1)
    m.call(0x4B587, n, *h)


def op_free_images(fr):
    """9A : the images of the level's record at 9D2A freed, all (0x5024d(k), k = its count down to 1)."""
    m = fr.m
    rec = files2_ptr(m, 0x9D2A)
    m.dsw(0xCDFE, rec[0])
    m.dsw(0xCE00, rec[1])
    m.dsw(0xCE52, m.w(m.far(m.ds + 0xCDFE) + 2))
    while True:
        k = m.dw(0xCE52)
        m.dsw(0xCE52, k - 1)
        if k == 0:
            break
        m.call(0x5024D, (k - 1) & M16, m.dw(0xCDFE), m.dw(0xCE00))


def op_card(fr, f, *more):
    """B2, 85 : a byte to a function of the sound card (1, 2), not skipping."""
    m = fr.m
    n = fr.fetch()
    if m.dw(SOUND_CARD) in (1, 2) and m.db(SKIPPING) == 0:
        m.call(f, n, *more)


def op_draw_at(fr):
    """6E : the shape n (byte) drawn at x, y popped (0x4afb7(x, y, n, CEDC))."""
    m = fr.m
    y = fr.pop()
    x = fr.pop()
    n = fr.fetch()
    m.call(0x4AFB7, x, y, n, m.dw(0xCEDC))


def op_free_image(fr):
    """99 : image n of the level's record at 9D2A freed (0x5024d)."""
    m = fr.m
    n = fr.var_index()
    m.call(0x5024D, n, *files2_ptr(m, 0x9D2A))


def op_sprite_free(fr):
    """AD : sprite n's images freed (0x501a5)."""
    off, seg, _ = entry(fr.m, 0, fr.fetch())
    fr.m.call(0x501A5, off, seg)


def obj_wait(k, at, clock_at):
    """44 (sprite) / AA (plane) : its wait (0 when skipping) and the clock now ; the object's own script : a yield that
    returns the flag bp-0C."""
    def op(fr):
        m = fr.m
        v = fr.pop()
        if m.db(SKIP):
            v = 0
        o = obj(m, k)
        m.sw(o + at, v)
        c = clock_pair(m)
        m.sw(o + clock_at, c)
        m.sw(o + clock_at + 2, c >> 16)
        if fr.kind == k:
            op_yield(fr)
            return Return(m.b(fr.bp - 0xC))
    return op


def obj_local(k, at):
    """The object's array (far pointer at +at), a byte index : its address."""
    def addr(fr):
        m = fr.m
        return m.far(obj(m, k) + at) + 2 * fr.fetch()
    return addr


def local_push(addr):
    def op(fr):
        fr.push(fr.m.w(addr(fr)))
    return op


def local_set(addr):
    def op(fr):
        v = fr.pop()
        fr.m.sw(addr(fr), v)
    return op


def op_seq_wait_left(fr):
    """6A : the sequence's wait left (+17 ; 0 when skipping)."""
    m = fr.m
    if m.db(SKIP):
        m.sw(obj(m, 2) + 0x17, 0)
    fr.push(m.w(obj(m, 2) + 0x17))


def op_plane_show(fr):
    """6C : plane n (FF : the current one) shown : 0x4c8e1(1, it), 0x4c470(it)."""
    m = fr.m
    if m.db(0x93E0) == 0 and (m.db(SKIP) or m.db(SKIPPING)):
        fr.advance(1)
        return
    n = fr.fetch()
    if n != 0xFF:
        off, seg, _ = entry(m, 1, n)
    else:
        off, seg = m.dw(OBJ[1]), m.dw(OBJ[1] + 2)
        if off | seg == 0:
            return
    m.call(0x4C8E1, 1, off, seg)
    m.call(0x4C470, off, seg)


def op_text(fr):
    """6F : text n of the scene's file printed (0x4c5b1(its far pointer, CEDC, ds)) ; 950E = CEDC."""
    m = fr.m
    text_of(fr)
    m.call(0x4C5B1, m.dw(0xCF30), m.dw(0xCF32), m.dw(0xCEDC), m.ds >> 4)
    m.dsw(0x950E, m.dw(0xCEDC))
    m.dsw(0x9510, m.ds >> 4)


def op_seq_with_text(fr):
    """87 : sequence n run with text t (0x4c704(1, the text's far pointer, the sequence)) ; skipped (si 2, 3) : the skip over."""
    m = fr.m
    text_of(fr)
    off, seg, _ = entry(m, 2, fr.fetch())
    m.call(0x4C704, 1, m.dw(0xCF30), m.dw(0xCF32), off, seg)
    if m.db(SKIP) and fr.kind in (2, 3):
        m.dsb(SKIP, 0)


MUSIC = 0x93A9                                          # far pointer : the piece playing


def op_music(fr):
    """90 : piece n (the one playing stopped : 0x14e8b(0)) ; not skipping : 0x4bb30(n) -> 93A9, 0x153f0(it)."""
    m = fr.m
    if m.dw(MUSIC) | m.dw(MUSIC + 2):
        m.call(0x14E8B, 0)
    n = fr.fetch()
    if m.db(SKIP) or m.db(SKIPPING):
        return
    off, seg = m.call(0x4BB30, n)
    m.dsw(MUSIC, off)
    m.dsw(MUSIC + 2, seg)
    m.call(0x153F0, off, seg)


def op_music_stop(fr):
    """92 : the music stopped (0x14e8b(w)) ; 93A9 = 0."""
    m = fr.m
    m.call(0x14E8B, fr.fetchw())
    m.dsw(MUSIC, 0)
    m.dsw(MUSIC + 2, 0)


SCREENS = (0xCE08, 0xB3F8, 0xCF0E, 0xCF5E, 0xBD56)


def op_screen_colour(fr):
    """94 : a value to one of the screens (0x4c4ed(screen, v) ; byte k : CE08, B3F8, CF0E, CF5E, BD56)."""
    v = fr.pop()
    k = fr.fetch()
    if k <= 4:
        fr.m.call(0x4C4ED, SCREENS[k], v)


def op_skipping(fr):
    """9D : 0, 1 skipping (93DA), 2 the end asked (93DB)."""
    m = fr.m
    fr.push(2 if m.db(DONE) else 1 if m.db(SKIP) else 0)


COPY = 0xDEE6                                           # (a far pointer : the function copying a screen to another)


def op_fill(fr):
    """8B : the picture (CE08) cleared to colour v (0x4c4ed), 0x400f0(CE08, B3F8), copied (DEE6(B3F8, CE08))."""
    m = fr.m
    v = fr.pop()
    if m.db(SKIP) or m.db(SKIPPING):
        return
    m.call(0x4C4ED, 0xCE08, v)
    m.call(0x400F0, 0xCE08, 0xB3F8)
    m.call(COPY, 0xB3F8, 0xCE08)


def op_palette(fr):
    """8C : palette v (0x578e0, 0x40220(1, v, BD56), 0x4c4ed(BD56, v), 0x5790f)."""
    m = fr.m
    v = fr.pop()
    m.call(0x578E0)
    m.call(0x40220, 1, v, 0xBD56)
    m.call(0x4C4ED, 0xBD56, v)
    m.call(0x5790F)


def op_a2(fr):
    v = fr.pop()
    fr.m.call(0x4B6CE, fr.fetch(), v)
    fr.m.call(COPY, 0xCE08, 0xB3F8)


def op_skip_set(fr):
    """A4 : -2 the end (93DB, 93DA), -1 skip, 0 neither (the input flushed : 0x120cd, 0x1206c), 1 no skip (flushed)."""
    m = fr.m
    v = m16(fr.pop())
    if v == -2:
        m.dsb(DONE, 1)
        m.dsb(SKIP, 1)
    elif v == -1:
        m.dsb(SKIP, 1)
    elif v in (0, 1):
        if v == 0:
            m.dsb(DONE, 0)
        m.dsb(SKIP, 0)
        m.call(0x120CD, -1)
        m.call(0x1206C)


def op_a5(fr):
    n = sbyte(fr.fetch())
    v = fr.pop()
    fr.m.call(0x4B1BB, v, n, 0xB3F8, 0xCE08)


def op_a7(fr):
    a = fr.pop()
    b = fr.pop()
    if fr.m.db(SKIP) == 0:
        fr.m.call(0x4B161, a, b)


def op_a8_like(fr, f):
    """A8, AC : two bytes n, k : f(k, n)."""
    n = fr.fetch()
    k = fr.fetch()
    fr.m.call(f, k, n)


def op_ae(fr):
    """AE : k (byte) 0-3 : 9631 + 2 k = a value popped ; 9630 = 1."""
    m = fr.m
    k = fr.fetch()
    if k <= 3:
        m.dsw(0x9631 + 2 * k, fr.pop())
    m.dsb(0x9630, 1)


def op_wait(fr):
    """7E : waits n ticks (till the clock passes now + n), ended by skipping or by an input event of kind 2 or 5 (0x120cd,
    0x1168b, 0x12330)."""
    m = fr.m
    v = m16(fr.pop())
    end = sl32(clock_pair(m) + v)
    while sl32(clock_pair(m)) < end and not (m.db(SKIP) or m.db(SKIPPING)):
        if m.call(0x120CD, -1)[0]:
            m.call(0x1168B)
            if m.call(0x12330, 2)[0] or m.call(0x12330, 5)[0]:
                return
        spent(m)


def op_window_full(fr):
    """80 : the picture's window whole (from line CE52) : B3F8 set up again, CF5E a copy of it (16 bytes)."""
    m = fr.m
    n = m.dw(0xCE52)
    for a, v in ((0xCE0C, 0), (0xCE0E, n), (0xCE10, 0x13F), (0xCE12, 0xC7), (0xCF12, 0), (0xCF14, 0), (0xCF16, 0x13F),
                 (0xCF18, 0xC7)):
        m.dsw(a, v)
    m.call(0x4D0BB, 0xB3F8)
    for a, v in ((0xB3FC, 0), (0xB3FE, 0), (0xB400, 0x13F), (0xB402, 0xC7)):
        m.dsw(a, v)
    m.call(0x4D09B, 0xB3F8, 0, 0)
    m.call(0x4AEE4)
    m.call(0x4D0BB, 0xCF5E)
    m.call(0x504A, 0xB3F8, m.ds >> 4, 0xCF5E, m.ds >> 4)


def op_sprite_reset(fr):
    """8A : CF86 = 1 ; 93E1 = sprite n ; its +3 = 0."""
    m = fr.m
    m.dsw(0xCF86, 1)
    off, seg, _ = entry(m, 0, m.b(fr.ip()))
    m.dsw(0x93E1, off)
    m.dsw(0x93E3, seg)
    fr.advance(1)
    if off | seg == 0:
        raise NotModelled("8A : no sprite (an error message)")
    m.sb((seg * 16 + off + 3) & 0xFFFFF, 0)


def op_rate(fr):
    """8F : images per second w : 9407 = 59 / w ticks."""
    m = fr.m
    w = fr.fetchw()
    m.dsw(0xCE52, w)
    m.dsw(RATE, idiv(0x3B, w, False))


def scene_local(fr):
    """74 / 75 : the scene object's (9401) array of longs (far pointer +13), a byte index (0x4f3a : the huge pointer's add)."""
    m = fr.m
    o = m.dfar(0x9401)
    m.call(0x4F3A)
    a = (m.far(o + 0x13) + 4 * fr.fetch()) & 0xFFFFF
    return a


def op_voice_end(fr):
    """B0 : the line of slot n said (read ahead, CE1E : 0x8746 ; else from its file, CF3E : 0x88c2, the screen copied) ; its slot emptied."""
    m = fr.m
    if m.dw(0x738):                                     # (the speech before : to its end, 738 cleared by the interrupt)
        m.dsw(0x738, 0)
    n = fr.pop()
    face, sound = 0xCE1E + 4 * n, 0xCF3E + 4 * n
    if (m.dw(face) | m.dw(face + 2)) and (m.dw(sound) | m.dw(sound + 2)):
        m.call(0x8746, m.dw(face), m.dw(face + 2), m.dw(0xCF88 + 2 * n))
    elif m.dw(sound) | m.dw(sound + 2):
        m.call(0x88C2, m.dw(sound), m.dw(sound + 2), m.dw(0xCF76 + 2 * n))
        m.call(COPY, 0xCE08, 0xB3F8)
        m.dsw(face, 0)
        m.dsw(face + 2, 0)
        m.dsw(0xCF88 + 2 * n, 0)
    m.dsw(sound, 0)
    m.dsw(sound + 2, 0)
    m.dsw(0xCF76 + 2 * n, 0)


def op_damaged(fr):
    """A9 : 1 if the player's ship (468B) has more than half its class's hull (+26h) - 1, else 0."""
    m = fr.m
    p = m.dw(0x468B)
    c = sbyte(m.db((0x4B3C + p) & M16))
    full = m16(m.dw((0x14E2 + 0xF3 * c) & M16)) >> 1
    fr.push(int(m16(m.dw((0x6306 + 2 * p) & M16)) >= full - 1))


def op_text_at(fr):
    """B3 : text n printed at x, y (0x4c5b1 into CEDE, 0x4afb7(x, y, 4, CEDE)) ; CEDA = a value."""
    m = fr.m
    y = fr.pop()
    x = fr.pop()
    m.dsw(0xCEDA, fr.pop())
    text_of(fr)
    m.call(0x4C5B1, m.dw(0xCF30), m.dw(0xCF32), m.dw(0xCEDE), m.ds >> 4)
    m.call(0x4AFB7, x, y, 4, m.dw(0xCEDE))


def op_a6(fr):
    m = fr.m
    n = fr.fetch()
    text_of(fr)
    if m.db(SKIP) == 0:
        m.call(0x4CF93, n, m.dw(0xCF30), m.dw(0xCF32))


def op_log_text(fr):
    """B1 : a text to the log (9512)."""
    m = fr.m
    w = fr.fetchw()
    if m.dw(0x9512):
        m.call(0x23B6, m.dw(0x9512), 0x9BD9, w)
        m.call(0x4ADB6)


def op_restart(fr):
    """7A : object n's script started again (k : 0 a sprite : its scene's script +10 -> +14 (none : 0 ; the current sprite's own
    : an error), +18 = +14, +1C / +22 = 0, 0x501a5, +47 = +49 ; 1 a plane : +6 = +2 ; 2 a sequence : +F = +B ; the current one
    of that kind running (as written : si 1 for both) : the ip too ; 3 : a byte skipped)."""
    m = fr.m
    k = sbyte(fr.fetch())
    if k == 3:
        fr.advance(1)
        return
    if not 0 <= k <= 2:
        return
    off, seg, _ = entry(m, k, m.b(fr.ip()))
    hold = (0x93E1, 0x93E5, 0x93E9)[k]
    m.dsw(hold, off)
    m.dsw(hold + 2, seg)
    fr.advance(1)
    if off | seg == 0:
        raise NotModelled("7A : no object (an error message)")
    o = (seg * 16 + off) & 0xFFFFF
    current = (off, seg) == (m.dw(OBJ[k]), m.dw(OBJ[k] + 2))
    if k == 0:
        if m.w(o + 0x10) | m.w(o + 0x12):
            m.sw(o + 0x14, m.w(o + 0x10))
            m.sw(o + 0x16, m.w(o + 0x12))
            if current and fr.kind == 0:
                raise NotModelled("7A : the sprite's own script (an error message)")
            m.sw(o + 0x10, 0)
            m.sw(o + 0x12, 0)
        if current and fr.kind == 0:
            m.sw(fr.bp - 4, m.w(obj(m, 0) + 0x14))
            m.sw(fr.bp - 2, m.w(obj(m, 0) + 0x16))
        m.sw(o + 0x18, m.w(o + 0x14))
        m.sw(o + 0x1A, m.w(o + 0x16))
        m.sw(o + 0x22, 0)
        m.sw(o + 0x1C, 0)
        m.call(0x501A5, off, seg)
        m.sw(o + 0x47, m.w(o + 0x49))
        return
    src, dst = ((2, 6), (0xB, 0xF))[k - 1]
    if current and fr.kind == 1:
        m.sw(fr.bp - 4, m.w(obj(m, k) + src))
        m.sw(fr.bp - 2, m.w(obj(m, k) + src + 2))
    m.sw(o + dst, m.w(o + src))
    m.sw(o + dst + 2, m.w(o + src + 2))


def op_counter(fr):
    """7B : k 0 / 1 : the plane's (+E, buffer +10) / the sequence's (+1, buffer +3) count from a byte of the file's table
    (0x4b341) ; 4 / 5 / 6 : the plane's / sequence's / 9401's count = 0 ; 2, 3 : a byte skipped."""
    m = fr.m
    if m.db(SKIPPING):
        fr.advance(2)
        return
    k = sbyte(fr.fetch())
    if not 0 <= k <= 6:
        return
    if k in (2, 3):
        fr.advance(1)
        return
    if k >= 4:
        hold = (OBJ[1], OBJ[2], 0x9401)[k - 4]
        if m.dw(hold) | m.dw(hold + 2) == 0:
            raise NotModelled("7B : no object (an error message)")
        m.sw(m.dfar(hold) + (0xE if k == 4 else 1), 0)
        return
    hold = OBJ[1 + k]
    if m.dw(hold) | m.dw(hold + 2) == 0:
        raise NotModelled("7B : no object (an error message)")
    f = files(m, LISTS[k][0])
    v = m.w(m.far(f + 0x26) + 2 * m.b(fr.ip()))
    m.dsw(0xCE52, v)
    fr.advance(1)
    o = m.dfar(hold)
    count, buf = (0xE, 0x10) if k == 0 else (1, 3)
    r = m.call(0x4B341, v & 0xFF, m.w(o + buf), m.w(o + buf + 2), m.w(o + count))[0]
    m.sw(o + count, r)


OPS = {
    0x00: binary(lambda a, b: a + b), 0x01: binary(lambda a, b: a - b), 0x02: binary(lambda a, b: m16(a) * m16(b)),
    0x03: binary(lambda a, b: idiv(a, b, False)), 0x04: binary(lambda a, b: idiv(a, b, True)),
    0x05: binary(lambda a, b: int(bool(a) and bool(b))), 0x06: binary(lambda a, b: int(bool(a) or bool(b))),
    0x07: lambda fr: fr.set_top(int(fr.top() == 0)), 0x08: op_random,
    0x09: binary(lambda a, b: a << (b & 0xFF) if (b & 0xFF) < 32 else 0),
    0x0A: binary(lambda a, b: m16(a) >> min(b & 0x1F, 15)),
    0x0B: binary(lambda a, b: a & b), 0x0C: binary(lambda a, b: a | b), 0x0D: binary(lambda a, b: a ^ b),
    0x0E: lambda fr: fr.jump(), 0x0F: op_jz, **{k: op_jnz for k in range(0x10, 0x17)},
    0x17: compare(lambda a, b: a < b), 0x18: compare(lambda a, b: a > b), 0x19: compare(lambda a, b: a <= b),
    0x1A: compare(lambda a, b: a >= b), 0x1B: compare(lambda a, b: a == b), 0x1C: compare(lambda a, b: a != b),
    0x1D: lambda fr: fr.set_top(int(fr.top() == 0)), 0x1E: lambda fr: fr.set_top(int(fr.top() != 0)),
    0x1F: op_object(0, "9B7A"), 0x20: op_object(1, "9B7E"), 0x21: op_object(2, "9B82"),
    0x22: lambda fr: fr.m.sb(fr.bp - 0xC, 0), 0x23: op_yield,
    0x24: lambda fr: fr.push(sbyte(fr.fetch())), 0x25: lambda fr: fr.push(fr.fetchw()),
    0x79: op_append, 0x78: op_sprite_set, 0x7F: op_window, 0x81: op_colour, 0x82: op_font, 0x83: op_palette_fade,
    0x84: op_speech_file, 0x89: op_scene, 0x91: op_say, 0x93: lambda fr: fr.m.call(0x4B626, sbyte(fr.fetch())),
    0x9A: op_free_images, 0xB2: lambda fr: op_card(fr, 0x154CC),
    0x6E: op_draw_at, 0x99: op_free_image, 0xAD: op_sprite_free, 0x96: lambda fr: fr.m.call(0x4CF5A),
    0x98: lambda fr: (fr.m.call(0x1436F), fr.m.call(0x50550, 0x93BE, fr.m.ds >> 4)),
    0x3D: local_push(obj_local(0, 0x24)), 0x4F: local_set(obj_local(0, 0x24)), 0x57: local_push(obj_local(1, 0xA)),
    0x63: local_set(obj_local(1, 0xA)), 0x6A: op_seq_wait_left, 0x6C: op_plane_show, 0x6F: op_text,
    0x85: lambda fr: op_card(fr, 0x4B7FC, 0x93C2), 0x86: lambda fr: fr.m.dsb(0x93E0, fr.pop()), 0x87: op_seq_with_text,
    0x90: op_music, 0x92: op_music_stop, 0x94: op_screen_colour, 0x97: lambda fr: fr.m.call(0x4B9BE, fr.fetch(), 0x93C2),
    0x9D: op_skipping,
    0x8B: op_fill, 0x8C: op_palette, 0xA2: op_a2, 0xA4: op_skip_set, 0xA5: op_a5, 0xA7: op_a7, 0xAE: op_ae,
    0xAF: lambda fr: fr.m.dsb(fr.m.dw(0xA83A) + 0x10, fr.fetch()), 0xB4: lambda fr: fr.m.dsw(0xA532, fr.pop()),
    0xB7: lambda fr: fr.m.call(COPY, 0xCE08, 0xB3F8),
    0x7D: lambda fr: fr.m.call(0x4B28A), 0x7E: op_wait, 0x80: op_window_full, 0x8A: op_sprite_reset,
    0x8D: lambda fr: fr.m.dsw(RATE, fr.pop()), 0x8E: lambda fr: fr.m.dsw(0x9405, fr.pop()), 0x8F: op_rate,
    0x95: lambda fr: fr.m.dsb(0x9688, fr.fetch()), 0x9C: lambda fr: fr.push(fr.m.dw(0xCF86)),
    0x9F: lambda fr: fr.m.dsb(0x93BD, fr.pop()), 0xA1: lambda fr: (fr.m.call(0x4D22F, 0x9BF6), fr.m.call(0x4ADB6)) and None,
    0xA3: lambda fr: fr.push(sbyte(fr.m.db(0xBC))),
    0x74: lambda fr: fr.push(fr.m.w(scene_local(fr))), 0x75: lambda fr: fr.m.sw(scene_local(fr), fr.pop()),
    0xB0: op_voice_end, 0xA9: op_damaged, 0xB3: op_text_at, 0xA6: op_a6, 0xB1: op_log_text,
    0xAC: lambda fr: op_a8_like(fr, 0x4C0CA), 0xA8: lambda fr: op_a8_like(fr, 0x4C199),
    0xB5: lambda fr: fr.m.call(0x4B135, fr.pop()) and None, 0xB6: lambda fr: fr.m.call(0x50550, 0x93A5, fr.m.ds >> 4) and None,
    0x7A: op_restart, 0x7B: op_counter,
    0x44: obj_wait(0, 0x1C, 0x1E), 0xAA: obj_wait(1, 0x25, 0x27),
    0x88: op_sequence, 0x6D: op_sprite_show, 0x77: op_file,
    0x6B: op_seq_wait, 0x70: op_seq_load, 0x71: op_seq_store, 0x7C: op_show, 0xB8: op_flag, 0xB9: op_log,
    0x9B: lambda fr: fr.push(fr.m.dw(0xB402) + 1), 0x9E: lambda fr: fr.m.dsw(0x93D8, fr.fetch()),
    0x26: op_load, 0x27: op_loadi, 0x28: op_store, 0x29: op_storei, 0x2A: op_frame_next, 0x2B: op_frame_prev,
}
for _k, (_o, _s, _f) in {
        0x2C: (0, "b", 0), 0x2D: (0, "b", 1), 0x2E: (0, "w", 4), 0x2F: (0, "w", 0xA), 0x30: (0, "w", 0xE),
        0x31: (0, "w", 0xC), 0x32: (0, "w", 0x1C), 0x33: (0, "w", 0x22), 0x34: (0, "w", 0x2B), 0x35: (0, "w", 0x2D),
        0x36: (0, "w", 0x2F), 0x37: (0, "w", 0x31), 0x38: (0, "w", 0x33), 0x39: (0, "w", 0x35), 0x3A: (0, "b", 0x28),
        0x3B: (0, "b", 0x29), 0x3C: (0, "b", 0x2A), 0x50: (1, "b", 0), 0x51: (1, "b", 1), 0x52: (1, "w", 0x17),
        0x53: (1, "w", 0x19), 0x54: (1, "w", 0x1B), 0x55: (1, "w", 0x1D), 0x56: (1, "w", 0x1F), 0x58: (1, "w", 0x21),
        0x59: (1, "b", 0x14), 0x5A: (1, "b", 0x15), 0x5B: (1, "b", 0x16), 0x68: (2, "b", 0), 0xAB: (1, "w", 0x25)}.items():
    OPS[_k] = field_push(_o, _s, _f)
for _k, (_o, _s, _f) in {
        0x3E: (0, "b", 0), 0x3F: (0, "b", 1), 0x40: (0, "w", 4), 0x41: (0, "w", 0xA), 0x42: (0, "w", 0xE),
        0x43: (0, "w", 0xC), 0x45: (0, "w", 0x22), 0x46: (0, "w", 0x2B), 0x47: (0, "w", 0x2D), 0x48: (0, "w", 0x2F),
        0x49: (0, "w", 0x31), 0x4A: (0, "w", 0x33), 0x4B: (0, "w", 0x35), 0x4C: (0, "b", 0x28), 0x4D: (0, "b", 0x29),
        0x4E: (0, "b", 0x2A), 0x5C: (1, "b", 0), 0x5D: (1, "b", 1), 0x5E: (1, "w", 0x17), 0x5F: (1, "w", 0x19),
        0x60: (1, "w", 0x1B), 0x61: (1, "w", 0x1D), 0x62: (1, "w", 0x1F), 0x64: (1, "w", 0x21), 0x65: (1, "b", 0x14),
        0x66: (1, "b", 0x15), 0x67: (1, "b", 0x16), 0x69: (2, "b", 0)}.items():
    OPS[_k] = field_set(_o, _s, _f)


EVENT_BUTTON = {2: 0, 3: 2, 4: 4, 5: 6, 6: 8}             # event kinds -> 9618


INPUT_FLAG = 0x181CA                                    # (linear : 1801:1BA, by the timer's variables) : a key ends the scene


def events(m):
    """0x4d43c : an input event waiting (0x120cd) : 0x1168b, the next event (0x12330(4) -> CF34 : +4 its kind) ; kinds 2-6 :
    9618 ; 19h, 11h : (the debug keys) ; else, W[738] 0 : a key down or a button (0x12330(4), (1)) : the scene skipped (0x4cb80,
    0x4b626(-1)) : the flag 1801:1BA (181CA) : 0x4bdc8, 9619 0, skip and end, the flag 0, the run returns 0 (Return) ; else 0x4b28a,
    CF86, 9616, 9614 0, skip, the next image now (CE04 : the clock)."""
    m.call(0x1168B)
    e = m.call(0x12330, 4)[0]
    m.dsw(0xCF34, e)
    if e:
        kind = m.dw(e + 4)
        if kind in EVENT_BUTTON:
            m.dsb(0x9618, EVENT_BUTTON[kind])
            return None
        if kind in (0x11, 0x19):
            raise NotModelled(f"head : event {kind:x}")
    if m.dw(0x738):
        return None
    if not (m.call(0x12330, 4)[0] or m.call(0x12330, 1)[0]):
        return None
    m.call(0x4CB80)
    m.call(0x4B626, -1)
    if m.b(INPUT_FLAG):
        m.call(0x4BDC8)
        m.dsb(0x9619, 0)
        m.dsb(SKIP, 1)
        m.dsb(DONE, 1)
        m.sb(INPUT_FLAG, 0)
        return Return(0)
    m.call(0x4B28A)
    m.dsw(0xCF86, 0)
    m.dsw(0x9616, 0)
    m.dsw(0x9614, 0)
    m.dsb(SKIP, 1)
    hi = m.clock_word(CLOCK + 2)
    lo = m.clock_word(CLOCK)
    m.dsw(0xCE06, hi)
    m.dsw(0xCE04, lo)
    return None


def head(fr):
    """0x4d408 : before each op. Skipping (93DA) : an input event (0x120cd) : 0x1168b, a key or a button released (0x12330(5),
    (2)) : no more skipping. Else : the events (a key skips the scene : `events`) ; a sequence (si 2) : its wait (+17) over when
    the clock is past +19 (long) + the wait, or when skipping. Returns a Return (the run ends : 0) or None."""
    m = fr.m
    if m.db(DONE):
        m.dsb(SKIP, 1)
    if m.db(SKIP) or m.db(SKIPPING):
        if m.db(SKIP) and m.call(0x120CD, -1)[0]:
            m.call(0x1168B)
            if m.call(0x12330, 5)[0] or m.call(0x12330, 2)[0]:
                m.dsb(SKIP, 0)
        return None
    if m.call(0x120CD, -1)[0]:
        r = events(m)
        if r is not None:
            return r
    if fr.kind == 2:
        if clock_cmp(m, seq_end(m)) < 0:
            m.sw(obj(m, 2) + 0x17, 0)
        if m.db(SKIP):
            m.sw(obj(m, 2) + 0x17, 0)
    return None


def step(m, bp):
    """One op from the dispatch (0x4d5f4) : None (back to the dispatch) or the value returned (a yield)."""
    fr = Frame(m, bp)
    op = fr.fetch()
    m.sw(bp - 6, op)
    if op not in OPS:
        raise NotModelled(f"op {op:02x}")
    r = OPS[op](fr)
    if isinstance(r, Return):
        return int(r)
    r = head(fr)
    return None if r is None else int(r)
