#!/usr/bin/env python3
# The scene file loader of WC2.EXE (the overlay at file 0x50550, its chunk readers at 0x51b70) : an IFF CSCP file in memory
# -> the lists of resources (9D22-9D3E), the kinds' records (9D0E sprites, 9D12 planes, 9D16 sequences, 9D1A scenes) and
# the objects their symbols name (new ones made and run once). docs/analysis.md, "The scene loader".
# Each function takes the original's arguments (words, as pushed) and works on a scenevm.Mem ; the calls it makes are
# asked (Mem.call) : 0x5081e (alloc : name, 0, size, count long), 0x50550 (free : near pointer to a far pointer), the
# loader's own functions (each is modelled here too), the objects' turns (0x4c9ee, 0x4c8e1, 0x4c704, 0x4c023).
# Inline here : the C library's huge pointers (0x4e06 compare, 0x4fc2 / 0x4f3a add, 0x5022 difference, 0x588b0
# normalise), 0x4e2a (long division), 0x505aa (a long's bytes reversed), 0x505fa (names compared, case ignored :
# 0x58990 strlen, 0x2dd5 toupper), 0x588f0 (strchr).
#
# A kind's record (5168f, 0x32 bytes ; two halves of 0x16 : +0 DATA, +16 SCRP) :
#   +0 first object number (byte), +1 next, +2 STRC table (far), +6 numbers (far, words), +A STRC count, +C SYMB names
#   (far), +10 objects' numbers (far, words), +14 SYMB count ; +18 OFST table (the scripts), +1C, +20 OFST count, +22 SYMB
#   names, +26 objects' numbers, +2A count ; +2C level, +2E the previous record (far, the list).
# A resource record (51024, 0x18 bytes) : +0 level, +2 count, +4 data (far), +8 data + count, +C data + 2 count,
#   +10 a table (far, count longs), +14 the previous record.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from scenevm import M16

LEVEL = 0x9509
KINDS = {0x9D0E: b"SPRT", 0x9D12: b"PLNE", 0x9D16: b"SEQU", 0x9D1A: b"SCNE"}
LISTS = {b"FX  ": 0x9D3A, b"MUS ": 0x9D3E, b"MOUS": 0x9D2E, b"SHAP": 0x9D2A, b"FILM": 0x9D36, b"FONT": 0x9D22,
         b"SPCH": 0x9D26, b"PAL ": 0x9D32}
TEXTS = 0x9D1E                                          # (far) the list of TEXT records (0xA bytes : level, table, next)
GLOBALS = 0xCF3A                                        # (far) the globals' words, allocated by the first GLOB
# Objects by kind : table, slots, size, alloc's name, message when full, (ip, saved ip) offsets, level offset, turn
OBJECTS = {
    b"SPRT": (0x93C6, 0x80, 0x4B, 0x9D45, 0x9D61, 0x14, 0x18, 0x47, 0x4C9EE),
    b"PLNE": (0x93CA, 0x40, 0x2B, 0x9D76, 0x9DAF, 0x02, 0x06, 0x23, 0x4C8E1),
    b"SEQU": (0x93CE, 0x100, 0x1F, 0x9DC3, 0x9DFE, 0x0B, 0x0F, 0x1D, 0x4C704),
    b"SCNE": (0x93D2, 0x20, 0x19, 0x9E15, 0x9E51, 0x0B, 0x0F, 0x17, 0x4C023),
}
BUFFER = {b"PLNE": 0x9D91, b"SEQU": 0x9DE1, b"SCNE": 0x9E31}  # (their 16 bytes : alloc's name ; at +10 / +3 / +3)
BUFFER_AT = {b"PLNE": 0x10, b"SEQU": 0x03, b"SCNE": 0x03}
FAIL = 0x4B381                                          # (a fatal message)


def lin(off, seg):
    return (seg * 16 + off) & 0xFFFFF


def tag(lo, hi):
    return (lo | hi << 16).to_bytes(4, "little")


def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


# ---- the C library's huge pointers (far pointers as (off, seg)) ----

def norm(off, seg):
    """0x588b0 : normalised (offset 0-15)."""
    a = seg * 16 + off
    return a & 0xF, (a >> 4) & M16


def hadd(off, seg, n):
    """0x4fc2 / 0x4f3a : a huge pointer plus a long, normalised."""
    a = seg * 16 + off + s32(n)
    return a & 0xF, (a >> 4) & M16


def hkey(off, seg):
    """0x4e06 : the order of huge pointers (segment then offset, after normalising each)."""
    return ((seg + (off >> 4)) & M16, off & 0xF)


def hdiff(a, b):
    """0x5022 : a - b in bytes."""
    return (a[1] * 16 + a[0]) - (b[1] * 16 + b[0])


def at(p, k):
    """A far pointer's offset plus k (16 bits), as a linear address."""
    return lin((p[0] + k) & M16, p[1])


def far(m, a):
    return m.w(a), m.w(a + 2)


def setfar(m, a, p):
    m.sw(a, p[0])
    m.sw(a + 2, p[1])


def nonzero(p):
    return (p[0] | p[1]) != 0


def be32(m, a):
    """A long read (two words) then its bytes reversed (0x505aa) : the IFF's big-endian size."""
    return int.from_bytes(bytes(m.b(a + k) for k in range(4)), "big")


def even(n):
    return (n + 1) & 0xFFFFFFFE


def strchr(m, c, p):
    """0x588f0 : the first byte c from p (its offset wraps in 16 bits) ; 0:0 if a 0 comes first."""
    off, seg = p
    while True:
        x = m.b(lin(off, seg))
        off = (off + 1) & M16
        if x == c:
            return (off - 1) & M16, seg
        if x == 0:
            return 0, 0


def strlen(m, p):
    n = 0
    while m.b(at(p, n)):
        n += 1
    return n & M16


def toupper(m, c):
    """0x2dd5 (c : a signed byte, as cbw gives it) : the C library's ctype table (DS -56C5), bit 8 = lower case."""
    if c == M16:
        return M16
    x = c & 0xFF
    return (x - 0x20) & M16 if m.b(m.ds + ((x - 0x56C5) & M16)) & 8 else x


def same_name(m, a, b):
    """0x505fa : names compared, case ignored (equal pointers : the same)."""
    if a == b:
        return True
    n = strlen(m, b)
    if strlen(m, a) != n:
        return False
    for k in range(n - 1, -1, -1):
        sx = lambda v: (v - 0x100) & M16 if v & 0x80 else v
        if toupper(m, sx(m.b(at(b, k)))) != toupper(m, sx(m.b(at(a, k)))):
            return False
    return True


def alloc(m, name, size, count):
    """0x5081e : (name, 0, size, count as a long) -> (off, seg)."""
    ax, dx = m.call(0x5081E, name, 0, size, count & M16, M16 if count & 0x8000 else 0)
    return ax & M16, dx & M16


# ---- the IFF ----

def form_open(m, endp, curp):
    """0x50668 : at *curp a FORM : its end -> *endp, the cursor past its type (normalised) ; its type (long) ; else 0."""
    p = far(m, m.ds + curp)
    a = lin(*p)
    if m.w(a + 2) != 0x4D52 or m.w(a) != 0x4F46:
        return 0
    off, seg = (p[0] + 4) & M16, p[1]
    size = be32(m, lin(off, seg))
    off = (off + 4) & M16
    setfar(m, m.ds + endp, hadd(off, seg, even(size)))
    kind = m.l(lin(off, seg))
    setfar(m, m.ds + curp, norm((off + 4) & M16, seg))
    return kind


form_open.returns = 0xFFFFFFFF


def chunk_skip(m, curp):
    """0x50712 : the cursor at a chunk's size : past the chunk (normalised)."""
    p = far(m, m.ds + curp)
    size = be32(m, lin(*p))
    setfar(m, m.ds + curp, hadd((p[0] + 4) & M16, p[1], even(size)))


def chunk_read(m, out_off, out_seg, curp):
    """0x50f6d : the chunk at *curp read by its reader (SYMB, STRC, FILE, OFST) into the record *out ; the cursor
    normalised ; the reader's result (0 : another chunk, the cursor where it was)."""
    sp = m.sp
    p = far(m, m.ds + curp)
    m.sw(m.ds + sp - 6, p[0])
    m.sw(m.ds + sp - 4, p[1])
    r = 0
    t = bytes(m.b(lin(*p) + k) for k in range(4))
    f = READERS_BY_TAG.get(t)
    if f:
        r = m.call(f, sp + 4, sp - 6)[0] & 0xFF
    setfar(m, m.ds + curp, norm(*far(m, m.ds + sp - 6)))
    return r


chunk_read.returns = 0xFF


def _chunk_end(m, curp, start, size):
    """The readers' end : the caller's cursor (as it was) past the chunk (8 + the size, even), normalised."""
    setfar(m, m.ds + curp, hadd(start[0], start[1], even(size) + 8))


def read_strc(m, outp, curp):
    """0x51b70 (STRC) : a word (an entry's size), then entries : record 0, count, a table of pointers to them."""
    start = far(m, m.ds + curp)
    off, seg = (start[0] + 4) & M16, start[1]
    size = be32(m, lin(off, seg))
    off = (off + 4) & M16
    each = m.w(lin(off, seg))
    off = (off + 2) & M16
    n = int(s32(size - 2) / each) & M16                 # (0x4e2a : a signed division)
    rec = lin(*far(m, m.ds + outp))
    m.sw(rec, 0)
    m.sw(rec + 6, n)
    t = alloc(m, 0x9F72, 4, n)
    rec = lin(*far(m, m.ds + outp))
    setfar(m, rec + 2, t)
    p = (off, seg)
    for i in range(n):
        setfar(m, at(t, 4 * i), norm(*p))
        p = hadd(p[0], p[1], each)
    _chunk_end(m, curp, start, size)
    return 1


def read_ofst(m, outp, curp):
    """0x51c6c (OFST) : a count, then longs : offsets from each long (-1 : none) ; record 1, count, the pointers."""
    start = far(m, m.ds + curp)
    off, seg = (start[0] + 4) & M16, start[1]
    size = be32(m, lin(off, seg))
    off = (off + 4) & M16
    n = m.w(lin(off, seg))
    off = (off + 2) & M16
    rec = lin(*far(m, m.ds + outp))
    m.sw(rec, 1)
    m.sw(rec + 6, n)
    t = alloc(m, 0x9F8D, 4, n)
    rec = lin(*far(m, m.ds + outp))
    setfar(m, rec + 2, t)
    for i in range(n):
        v = m.l(lin(off, seg))
        setfar(m, at(t, 4 * i), (0, 0) if v == 0xFFFFFFFF else hadd(off, seg, v))
        off = (off + 4) & M16
    _chunk_end(m, curp, start, size)
    return 1


def read_symb(m, outp, curp):
    """0x51d76 (SYMB) : names (0 ended) : record 2, count, a table of pointers to them."""
    start = far(m, m.ds + curp)
    off, seg = (start[0] + 4) & M16, start[1]
    size = s32(be32(m, lin(off, seg)))
    first = ((off + 4) & M16, seg)
    p, n = first, 0
    while True:
        q = strchr(m, 0, p)
        p = ((q[0] + 1) & M16, q[1])
        n = (n + 1) & M16
        if not hdiff(p, first) < size:
            break
    rec = lin(*far(m, m.ds + outp))
    m.sw(rec, 2)
    m.sw(rec + 6, n)
    t = alloc(m, 0x9FA5, 4, n)
    rec = lin(*far(m, m.ds + outp))
    setfar(m, rec + 2, t)
    p = first
    for i in range(n):
        setfar(m, at(t, 4 * i), norm(*p))
        q = strchr(m, 0, p)
        p = ((q[0] + 1) & M16, q[1])
    _chunk_end(m, curp, start, size)
    return 1


def read_file(m, outp, curp):
    """0x51eb9 (FILE) : a word, then the data : record 3, the word, a pointer to the data."""
    start = far(m, m.ds + curp)
    off, seg = (start[0] + 4) & M16, start[1]
    size = be32(m, lin(off, seg))
    off = (off + 4) & M16
    rec = lin(*far(m, m.ds + outp))
    m.sw(rec + 6, m.w(lin(off, seg)))
    setfar(m, rec + 2, ((off + 2) & M16, seg))
    m.sw(rec, 3)
    _chunk_end(m, curp, start, size)
    return 1


for f in (read_strc, read_ofst, read_symb, read_file):
    f.returns = 0xFF
READERS = {0x51B70: read_strc, 0x51C6C: read_ofst, 0x51D76: read_symb, 0x51EB9: read_file}
READERS_BY_TAG = {b"STRC": 0x51B70, b"OFST": 0x51C6C, b"SYMB": 0x51D76, b"FILE": 0x51EB9}


# ---- records ----

def resource_list(m, head):
    """0x51024 : a resource record (0x18 bytes) at the head of the list *head (DS) : its level, the old head after it."""
    p = alloc(m, 0x9E66, 0x18, 1)
    if nonzero(p):
        r = lin(*p)
        m.sw(r, m.dw(LEVEL))
        setfar(m, r + 0x14, far(m, m.ds + head))
        setfar(m, m.ds + head, p)
    return p[0] | p[1] << 16


resource_list.returns = 0xFFFFFFFF


def kind_list(m, head):
    """0x5168f : a kind's record (0x32 bytes) at the head of *head ; after an old one : the level, the first numbers
    (+0 / +1, +16 / +17) are the old one's next ones."""
    p = alloc(m, 0x9F50, 0x32, 1)
    if nonzero(p):
        r = lin(*p)
        old = far(m, m.ds + head)
        setfar(m, r + 0x2E, old)
        if nonzero(old):
            m.sw(r + 0x2C, m.dw(LEVEL))
            o = lin(*old)
            v = m.b(o + 1)
            m.sb(r + 1, v)
            m.sb(r, v)
            v = m.b(o + 0x17)
            m.sb(r + 0x17, v)
            m.sb(r + 0x16, v)
        setfar(m, m.ds + head, p)
    return p[0] | p[1] << 16


kind_list.returns = 0xFFFFFFFF


def resource(m, curp, roff, rseg):
    """0x51074 : the chunk at *curp (0x50f6d) into the resource record (roff, rseg) : its level, count, data and the
    two ends ; a table of count longs (none : the record freed)."""
    sp = m.sp
    m.call(0x50F6D, sp - 10, m.ds >> 4, curp)
    n = m.w(m.ds + sp - 4)
    data = (m.w(m.ds + sp - 8), m.w(m.ds + sp - 6))
    r = lin(roff, rseg)
    m.sw(r + 2, n)
    m.sw(r, m.dw(LEVEL))
    setfar(m, r + 4, data)
    setfar(m, r + 8, ((data[0] + n) & M16, data[1]))
    setfar(m, r + 0xC, ((data[0] + 2 * n) & M16, data[1]))
    setfar(m, r + 0x10, alloc(m, 0x9E80, 4, n))
    if not nonzero(far(m, r + 0x10)):
        m.call(0x50550, sp + 6, m.ds >> 4)


def kind_read(m, tlo, thi, eoff, eseg, curp, roff, rseg):
    """0x51412 : a kind's FORM (SPRT, PLNE, SEQU, SCNE) up to its end : its DATA (STRC, SYMB) and SCRP (OFST, SYMB)
    into the record ; each SYMB's names linked to objects (0x50c92). 0 : a link failed."""
    sp = m.sp
    cur, sub, rec8 = sp - 6, sp - 10, sp - 0x12                # (DS : the cursor, the inner FORM's end, the chunk's record)
    setfar(m, m.ds + cur, far(m, m.ds + curp))
    r = lin(roff, rseg)
    end = hkey(eoff, eseg)
    ds = m.ds
    while hkey(*far(m, ds + cur)) < end:
        ax, dx = m.call(0x50668, sub, cur)
        t = tag(ax, dx)
        if t not in (b"DATA", b"SCRP"):
            m.call(0x50712, cur)
            continue
        while hkey(*far(m, ds + cur)) < hkey(*far(m, ds + sub)):
            while m.call(0x50F6D, rec8, ds >> 4, cur)[0] & 0xFF:
                kind, p, n = m.w(ds + rec8), far(m, ds + rec8 + 2), m.w(ds + rec8 + 6)
                h = 0 if t == b"DATA" else 0x16
                if (t, kind) in ((b"DATA", 0), (b"SCRP", 1)):
                    setfar(m, r + h + 2, p)
                    m.sw(r + h + 0xA, n)
                    setfar(m, r + h + 6, alloc(m, 0x9ED2 if h == 0 else 0x9F11, 2, n))
                elif kind == 2:
                    setfar(m, r + h + 0xC, p)
                    m.sw(r + h + 0x14, n)
                    setfar(m, r + h + 0x10, alloc(m, 0x9EEE if h == 0 else 0x9F2D, 2, n))
                    if m.call(0x50C92, tlo, thi, h // 0x16, roff, rseg)[0] & 0xFF == 0:
                        return 0
    setfar(m, ds + curp, far(m, ds + cur))
    return 1


kind_read.returns = 0xFF


def link(m, tlo, thi, kind, roff, rseg):
    """0x50c92 : the names of the record's SYMB (kind 0 : DATA's, 1 : SCRP's), last first : without a previous record :
    new objects ; else each name looked for in the older records (0x50777) : found : that object, its script set (and
    run) if it has none ; else a new one. The objects' numbers into the record's table."""
    t = tag(tlo, thi)
    r = lin(roff, rseg)
    if kind not in (0, 1):
        raise RuntimeError("0x50c92 : kind %d" % kind)
    sub = ((roff + 0x16 * kind) & M16, rseg)
    s = lin(*sub)
    n = m.w(s + 0x14)
    prev = far(m, r + 0x2E)
    if not nonzero(prev):
        i = n
        while i:
            i -= 1
            ax = m.call(0x50883, i, roff, rseg, tlo, thi)[0]
            m.sw(at(far(m, s + 0x10), 2 * i), ax)
        m.sb(s + 1, m.b(s + 0x14))
        return 1
    m.sb(s + 1, m.b(s) + n)
    i = n
    while i:
        i -= 1
        name = far(m, at(far(m, s + 0xC), 4 * i))
        k = m.call(0x50777, name[0], name[1], kind, prev[0], prev[1])[0] & M16
        if k == M16:
            ax = m.call(0x50883, i, roff, rseg, tlo, thi)[0]
            m.sw(at(far(m, s + 0x10), 2 * i), ax)
            continue
        m.sw(at(far(m, s + 0x10), 2 * i), k)
        if t not in OBJECTS:
            continue
        table, _, _, _, _, ip, saved, _, run = OBJECTS[t]
        op = far(m, at(far(m, m.ds + table), 4 * k))
        o = lin(*op)
        if nonzero(far(m, o + saved)):
            continue
        script = far(m, at(far(m, r + 0x18), 4 * i))
        setfar(m, o + ip, script)
        setfar(m, o + saved, script)
        _run(m, t, run, op)
    return 1


link.returns = 0xFF


def _run(m, t, run, op):
    if t == b"PLNE":
        m.call(run, 0, op[0], op[1])
    elif t == b"SEQU":
        m.call(run, 0, 0, 0, op[0], op[1])
    else:
        m.call(run, op[0], op[1])


def new_object(m, i, roff, rseg, tlo, thi):
    """0x50883 : a new object of the kind in its table's first free slot : its level, flags, the record's script i
    (SCRP's OFST) : run once, then its ip back at the script's start. The slot's number (full : a fatal message)."""
    t = tag(tlo, thi)
    if t not in OBJECTS:
        return 0
    table, slots, size, name, full, ip, saved, level, run = OBJECTS[t]
    r = lin(roff, rseg)
    for si in range(slots):
        slot = at(far(m, m.ds + table), 4 * si)
        if nonzero(far(m, slot)):
            continue
        op = alloc(m, name, size, 1)
        setfar(m, at(far(m, m.ds + table), 4 * si), op)
        op = far(m, at(far(m, m.ds + table), 4 * si))
        o = lin(*op)
        m.sw(o + level, m.dw(LEVEL))
        if t == b"SPRT":
            m.sb(o + 3, 0xFF)
        m.sb(o, 1)
        if t in (b"SPRT", b"PLNE"):
            m.sb(o + 1, 1)
        if t == b"SPRT":
            m.sw(o + 0x33, 0x100)
        script = far(m, at(far(m, r + 0x18), 4 * i))
        setfar(m, o + ip, script)
        setfar(m, o + saved, script)
        if t in BUFFER:
            setfar(m, o + BUFFER_AT[t], alloc(m, BUFFER[t], 1, 0x10))
        if nonzero(far(m, o + saved)):
            _run(m, t, run, op)
        setfar(m, o + ip, far(m, o + saved))
        return si
    m.call(FAIL, full)
    return slots


new_object.returns = 0xFFFF


def find(m, noff, nseg, kind, roff, rseg):
    """0x50777 : the object a name (noff, nseg) gives in the record (roff, rseg) (kind 0 : DATA's names, 1 : SCRP's),
    else in the older ones (+2E) ; FFFF : none."""
    if roff | rseg == 0:
        return M16
    sub = ((roff + 0x16 * kind) & M16, rseg) if kind in (0, 1) else None
    if sub is None:
        raise RuntimeError("0x50777 : kind %d" % kind)
    s = lin(*sub)
    n = m.w(s + 0x14)
    n = n - 0x10000 if n & 0x8000 else n
    names = far(m, s + 0xC)
    for si in range(max(n, 0)):
        if same_name(m, (noff, nseg), far(m, at(names, 4 * si))):
            return m.w(at(far(m, s + 0x10), 2 * si))
    prev = far(m, lin(roff, rseg) + 0x2E)
    return m.call(0x50777, noff, nseg, kind, prev[0], prev[1])[0] & M16


find.returns = 0xFFFF


def load(m, off, seg):
    """0x5110f : a scene file (CSCP) in memory : the kinds' and resources' records made, each FORM read (SPRT, PLNE,
    SEQU, SCNE : 0x51412 ; FX, MUS, PAL, FONT, SPCH, FILM, SHAP, MOUS : 0x51074 ; GLOB : the globals' table allocated ;
    TEXT : a record at the head of 9D1E ; another : skipped). 0 : not a CSCP."""
    sp = m.sp
    ds = m.ds
    cur, end, cend, rec8 = sp - 0xE, sp - 0x12, sp - 0x16, sp - 10
    setfar(m, ds + cur, norm(off, seg))
    m.call(0x4BBBC)
    ax, dx = m.call(0x50668, end, cur)
    if tag(ax, dx) != b"CSCP":
        return 0
    for h in KINDS:
        m.call(0x5168F, h)
    for h in (0x9D3A, 0x9D3E, 0x9D2E, 0x9D2A, 0x9D36, 0x9D22, 0x9D26, 0x9D32):
        m.call(0x51024, h)
    while hkey(*far(m, ds + cur)) < hkey(*far(m, ds + end)):
        ax, dx = m.call(0x50668, cend, cur)
        t = tag(ax, dx)
        head = next((h for h, k in KINDS.items() if k == t), None)
        if head:
            m.call(0x51412, ax, dx, m.w(ds + cend), m.w(ds + cend + 2), cur, m.dw(head), m.dw(head + 2))
        elif t in LISTS:
            h = LISTS[t]
            m.call(0x51074, cur, m.dw(h), m.dw(h + 2))
        elif t == b"GLOB":
            m.call(0x50F6D, rec8, ds >> 4, cur)
            n = m.w(lin(*far(m, lin(*far(m, ds + rec8 + 2)))))
            if not nonzero(far(m, m.ds + GLOBALS)):
                setfar(m, ds + GLOBALS, alloc(m, 0x9E9E, 2, n))
            m.call(0x50550, rec8 + 2, ds >> 4)
        elif t == b"TEXT":
            m.call(0x50F6D, rec8, ds >> 4, cur)
            p = alloc(m, 0x9EB8, 0xA, 1)
            r = lin(*p)
            setfar(m, r + 6, far(m, ds + TEXTS))
            m.sw(r, m.dw(LEVEL))
            setfar(m, r + 2, far(m, ds + rec8 + 2))
            setfar(m, ds + TEXTS, p)
        else:
            setfar(m, ds + cur, far(m, ds + cend))
    return 1


load.returns = 0xFF

FUNCS = {0x5110F: load, 0x50668: form_open, 0x50712: chunk_skip, 0x50F6D: chunk_read, 0x51024: resource_list,
         0x5168F: kind_list, 0x51074: resource, 0x51412: kind_read, 0x50C92: link, 0x50883: new_object, 0x50777: find}
FUNCS.update(READERS)


def chained(m):
    """The loader's functions call each other here (the rest still asked) : the whole load as one function."""
    ask = m.call
    top = m.ds + m.sp                                   # (below : the frames, the model's and the original's callees')

    def call(f, *args):
        if f in FUNCS:
            sp = m.sp
            m.sp = (sp - 0x100) & M16                   # (its frame below the caller's ; its arguments on it, as pushed)
            for k, v in enumerate(args):
                m.sw(m.ds + ((m.sp + 4 + 2 * k) & M16), v)
            try:
                r = FUNCS[f](m, *args) or 0
            finally:
                m.sp = sp
            return r & M16, (r >> 16) & M16
        mine = {x: v for x, v in m.writes.items() if top - 0x1000 <= x < top}
        r = ask(f, *args)
        for x in [x for x in m.after if top - 0x1000 <= x < top]:
            del m.after[x]
        m.writes.update(mine)
        return r
    m.call = call
    return m


def load_whole(m, off, seg):
    """0x5110f with its own functions chained (the test : test_sceneeng.py WHOLE=1)."""
    return load(chained(m), off, seg)


load_whole.returns = 0xFF
