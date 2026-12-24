#!/usr/bin/env python3
# The scene engine (sceneeng.py) against the original, call by call : while the original plays a mission's script
# (test_scenevm.play), each call of a modelled function is a unit : the memory before it (old values of what it writes),
# the calls it makes (any call site of the overlay, and the far pointers DF16 / DEE6) masked until they return (their
# writes and ax/dx : their results for the model), its clock reads ; at its return the model runs on the memory as it was
# and its writes and calls are compared.
# test_sceneeng.py [N...] ; TICKS (default 2400), SHOW (gaps shown), ONLY=hex,... (these functions).
import collections
import os
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import test_weapons as t
import scenevm as vm
import sceneeng as eng
import sceneload as load
import sceneinput as inp
import sceneheap as heap
import scenesay as say
import scenerare as rare
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
import test_scenevm as tv
from unicorn import UC_HOOK_BLOCK, UC_HOOK_MEM_WRITE, UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.x86_const import UC_X86_REG_CS, UC_X86_REG_IP

OVERLAYS = [(0x4ab30, 0x57e0), (0x50550, 0x15bc), (0x51b70, 0x3dd)]  # (file, size) : the VM and engine's, the loader's, its readers'
EXE = open(Path(__file__).resolve().parents[2] / "orig/gog/WC2.EXE", "rb").read()


def all_sites():
    """{file offset : (target, length, words to skip)} : every call of the overlays."""
    from addrmap import Exe, EXE2
    e = Exe(EXE2)
    out = {}
    for ovl, size in OVERLAYS:
        starts = [ovl] + [x for x in range(ovl, ovl + size - 2) if e.d[x:x + 3] == b"\x55\x8b\xec"]
        code = {}
        for s0 in starts:                               # (from each function's start : tables in the code break a linear pass)
            for i in e.md.disasm(e.d[s0:ovl + size], s0):
                if i.address in code:
                    break
                code[i.address] = i
        for i in code.values():
            if i.mnemonic == "lcall" and i.bytes[0] == 0x9A:
                off, sel = struct.unpack("<HH", i.bytes[1:5])
                out[i.address] = (e.target(i.address, sel, off), i.size, 0)
            elif i.mnemonic == "lcall" and i.bytes[:2] == b"\xff\x1e":
                out[i.address] = (struct.unpack("<H", i.bytes[2:4])[0], i.size, 0)
            elif i.mnemonic == "call" and i.bytes[0] == 0xE8:
                out[i.address] = (int(i.op_str, 16), i.size, int(e.d[i.address - 1] == 0x0E))
            elif i.address in BP_CALLS:
                out[i.address] = (BP_CALLS[i.address], i.size, 0)
    return out


BP_CALLS = {0x4CB10: 0x93DC}                            # (lcall [bp-4] : named by the table of far pointers it came from)


SITES = all_sites()
RESIDENT_CODE = [(0x1206C, 0x1209E), (0x120CD, 0x12183), (0x12330, 0x12382),     # (the queue's routines, the files and the LZW,
                 (0x12F00, 0x13B00), (0x16B00, 0x18550), (0x1CD9, 0x1D28), (0x3007, 0x305A), (0x398C, 0x39D0), (0x508D, 0x523E), (0x15F10, 0x16244)]                  #  the heap : their reads and writes their units')
LIBRARY = (0x58660, 0x586D0, 0x58710, 0x58960)          # (the C library's memset, copies : called by a helper, known where they are by
                                                        #  their first bytes : their writes the unit's, not an interrupt's)
FILE_VARS = {0xA51A, 0xA51B, 0xDD34, 0xDD35, 0xDD36, 0xDD37}     # (DS : what 0x1361a leaves for the others)
RES_SITES = {0x120D4: (0x1206C, 5), 0x12106: (0xD124, 4), 0x12110: (0xD13A, 4), 0x1211A: (0xD112, 4),
             0x12139: (0xD10E, 4), 0x16189: (0xDEEA, 4)}                      # (0x120cd's calls ; its drivers named by their pointers)
SITES.update({x: (t, n, 0) for x, (t, n) in RES_SITES.items()})
HELPERS = {0x4D27C, 0x4D2CD, 0x4B300, 0x4B2C0, 0x16AC7,  # (the VM's stack and list helpers : inline in the models)
           0x588B0, 0x4FC2, 0x4F3A, 0x4E2A, 0x5022, 0x4DEF, 0x505AA, 0x505FA, 0x58990, 0x2DD5, 0x588F0,
           0x4ACCC, 0x504A, 0x757F, 0x7566, 0x58190, 0x17231, 0x58791,                 # (scenerare)
           0x4B54E, 0x18351, 0x18426, 0x589B0, 0x4FE74, 0x58960, 0x4FEBB, 0x4FF02, 0x4FF44,    # (sceneheap)
           0x58710, 0x38D5}                             # (a string copied to its end, itoa : sceneeng helpers)  # (C library, sceneload)
def helper_bodies():
    """[(start, end)] of the helpers inside the overlays (to the next function) : their own calls inline too."""
    out = []
    for h in HELPERS:
        if any(o <= h < o + n for o, n in OVERLAYS):
            o, n = next((o, n) for o, n in OVERLAYS if o <= h < o + n)
            nxt = EXE.find(b"\x55\x8b\xec", h + 1, o + n)
            out.append((h, nxt if nxt > 0 else o + n))
    return out


HUGE_CMP = {0x4E06}                                     # (lcall 0:3406 : huge pointers compared, flags : inline)


RESIDENT = {f: g for f, g in inp.FUNCS.items() if f in (0x1206C, 0x12330, 0x1168B, 0x120CD)}   # (resident code without calls : units
                                                                              #  whose writes are their own, by their place)


RESIDENT.update({f: heap.FUNCS[f] for f in (0x18351, 0x18426, 0x1361A)})
RESIDENT.update(say.NEAR)
RESIDENT.update(rare.NEAR)


def overlay_of(f):
    return next(k for k, (o, n) in enumerate(OVERLAYS) if o <= f < o + n)


BODIES = helper_bodies()


def entry_of(f):
    """The first bytes of a function (16 at most), up to the segment of its first far call (relocated when the overlay is loaded)."""
    n = 16
    for i in Cs(CS_ARCH_X86, CS_MODE_16).disasm(EXE[f:f + 24], f):
        if i.address - f >= 16:
            break
        if i.bytes[0] == 0x9A:
            n = min(n, i.address - f + 3)
            break
    e = EXE[f:f + n]
    if any(o <= f < o + k for o, k in OVERLAYS):
        if n == 16 and sum(EXE.count(e, o, o + k) for o, k in OVERLAYS) > 1:
            e = EXE[f:f + 20]                           # (two functions that start alike : 4c0ca)
        assert sum(EXE.count(e, o, o + k) for o, k in OVERLAYS) == 1, f"{f:x} : its first bytes are not its own"
    return e


class Unit:
    def __init__(self, f, sp, ret, args, back):
        self.f, self.sp, self.ret, self.args, self.back = f, sp, ret, args, back
        self.old, self.calls, self.unmasked, self.clock = {}, [], set(), []
        self.mask = None                                # (return file offset, record, sp)


class Run:
    def __init__(self, o, only=None):
        self.o, self.b, self.mu, self.ds = o, o.b, o.b.mu, o.ds
        only = {only} if isinstance(only, int) else only
        self.funcs = {k: v for k, v in {**eng.FUNCS, **load.FUNCS, **heap.FUNCS, **say.FUNCS, **rare.FUNCS, **RESIDENT, 0x4B28A: inp.wait_release}.items()
                      if only is None or k in only}
        self.inline = set()
        if os.environ.get("WHOLE"):                   # (the loader whole : its own functions inline)
            self.inline = set(load.FUNCS) - {0x5110F}
            self.funcs = {**{k: v for k, v in self.funcs.items() if k not in load.FUNCS}, 0x5110F: load.load_whole}
        self.base = [None] * len(OVERLAYS)
        self.fresh = False
        self.inside = False
        self.stack = []
        self.count, self.gaps, self.lost = collections.Counter(), collections.Counter(), collections.Counter()
        self.shown = []
        self.hooks = [[] for _ in OVERLAYS]
        self.known = {}
        self.entry_bytes = {f: entry_of(f) for f in list(self.funcs) + list(self.inline) + list(LIBRARY)}
        for f in RESIDENT:                              # (resident : relocated segments in their first bytes ; their place, fixed)
            if f in self.entry_bytes:
                self.entry_bytes[f] = bytes(o.b.mu.mem_read(o.lin(f), 16))
        self.skip = set()
        self.helper_at = set()                          # (linear starts of the helpers called inline)
        self.rnd3 = o.lin(0x16AAA)
        self.lin = o.lin
        self.resident = [(o.lin(lo), o.lin(hi)) for lo, hi in RESIDENT_CODE]     # (it does not move : once)
        for f in RESIDENT:                              # (Unicorn gives no block at their entries : a code hook instead)
            if f in self.funcs:
                self.mu.hook_add(UC_HOOK_CODE, lambda mu, a, size, _: self.block(mu, a, size, _), None, o.lin(f), o.lin(f))
        for x, (t, n) in RES_SITES.items():               # (and their returns : no block there either)
            self.mu.hook_add(UC_HOOK_CODE, self.site_res, x, o.lin(x), o.lin(x))
            self.mu.hook_add(UC_HOOK_CODE, lambda mu, a, size, _: self.block(mu, a, size, _), None, o.lin(x + n), o.lin(x + n))
        for a, n in tv.ISR:
            self.skip.update(range(self.ds + a, self.ds + a + n))
        for a, n in tv.ISR_LIN:
            self.skip.update(range(a, a + n))
        mu = self.mu
        mu.hook_add(UC_HOOK_CODE, lambda *_: setattr(self, "inside", True), None, o.lin(0x5c5d), o.lin(0x5c5d))
        mu.hook_add(UC_HOOK_CODE, lambda *_: setattr(self, "inside", False), None, o.lin(0x5c62), o.lin(0x5c62))
        mu.hook_add(UC_HOOK_BLOCK, self.block)
        mu.hook_add(UC_HOOK_MEM_WRITE, self.write)
        mu.hook_add(UC_HOOK_MEM_READ, self.read, None, self.ds + vm.CLOCK, self.ds + vm.CLOCK + 3)
        mu.ctl_remove_cache(0, 0x100000)               # (code translated before : without these hooks ; the resident code)

    def w(self, a):
        return struct.unpack("<H", self.mu.mem_read(a, 2))[0]

    def live(self, a):
        return self.mu.mem_read(a, 1)[0]

    def sp(self):
        return self.b.r("ss") * 16 + self.b.r("sp")

    def pc(self):
        return (self.mu.reg_read(UC_X86_REG_CS) * 16 + self.mu.reg_read(UC_X86_REG_IP)) & 0xFFFFF

    def in_resident(self, pc):
        return any(lo <= pc < hi for lo, hi in self.resident)

    def file_of(self, pc):
        """The file offset of a linear address in an overlay where it is now, or None."""
        for k, (o, n) in enumerate(OVERLAYS):
            if self.base[k] is not None and self.base[k] <= pc < self.base[k] + n:
                return o + pc - self.base[k]
        return None

    def write(self, mu, access, a, size, value, _):
        if not self.stack:
            return
        top = self.stack[-1]
        pc = self.pc()
        if not top.mask and self.file_of(pc) is None and not self.in_resident(pc) and not any(h <= pc < h + 0x100 for h in self.helper_at) and \
                not self.rnd3 <= pc < self.rnd3 + 0x40:         # (random3's generator : before its start)
            return                                      # (an interrupt)
        for u in self.stack:
            for k in range(size):
                x = (a + k) & 0xFFFFF
                if x not in u.old:
                    u.old[x] = self.live(x)
                if u.mask:
                    u.mask[1][2][x] = None
                else:
                    u.unmasked.add(x)

    def read(self, mu, access, a, size, value, _):
        pc = self.pc()
        own = self.file_of(pc) is not None or self.in_resident(pc)
        if self.stack and not self.stack[-1].mask and own:
            self.stack[-1].clock.append((a - self.ds, self.w(a)))

    def site(self, mu, a, size, k):
        """A call in an overlay, by the innermost unit : masked until it returns."""
        if not self.stack or not self.inside:
            return
        u = self.stack[-1]
        if u.mask:
            return
        self.site_at(mu, a, OVERLAYS[k][0] + a - self.base[k])

    def site_res(self, mu, a, size, f):
        """A call in the resident code (0x120cd's drivers)."""
        if self.stack and self.inside and not self.stack[-1].mask:
            self.site_at(mu, a, f)

    def site_at(self, mu, a, f):
        u = self.stack[-1]
        s = SITES.get(f)
        if s and any(lo <= f < hi for lo, hi in BODIES):
            return                                      # (inside a helper : its calls are its own)
        inline = s and s[0] in self.inline and u.f == 0x5110F     # (the loader's own : only in the loader itself)
        if s and (s[0] in HELPERS or s[0] in HUGE_CMP or inline):
            code = bytes(mu.mem_read(a, 5))
            if code[0] == 0x9A:                         # (where the helper is : its writes are the unit's)
                off, seg = struct.unpack("<HH", code[1:5])
                self.helper_at.add(seg * 16 + off)
            elif code[0] == 0xE8:
                self.helper_at.add((a + 3 + struct.unpack("<h", code[1:3])[0]) & 0xFFFFF)
        elif s:
            sp = self.sp()
            args = [self.w(sp + 2 * j) for j in range(s[2], s[2] + 10)]
            rec = [s[0], args, {}, 0, 0]
            u.calls.append(rec)
            u.mask = (f + s[1], rec, sp)

    def rebase(self, k, base):
        if self.base[k] == base:
            return
        self.base[k] = base
        self.fresh = True                               # (this block runs without the new hooks)
        self.known = {}
        for h in self.hooks[k]:
            self.mu.hook_del(h)
        self.hooks[k] = [self.mu.hook_add(UC_HOOK_CODE, self.site, k, base, base + OVERLAYS[k][1])]
        self.mu.ctl_remove_cache(base, base + OVERLAYS[k][1])  # (blocks translated before : without the hook)

    def block(self, mu, a, size, _):
        if not self.inside:
            return
        self.fresh = False
        sp = self.sp()
        while self.stack:
            u = self.stack[-1]
            if u.mask:
                ret, rec, msp = u.mask
                if sp >= msp and not any(o <= ret < o + n for o, n in OVERLAYS):
                    here = a == self.lin(ret)                 # (a call of the resident code : its place, fixed)
                    if here:
                        for x in rec[2]:
                            rec[2][x] = self.live(x)
                        rec[3], rec[4] = self.b.r("ax"), self.b.r("dx")
                        u.mask = None
                elif sp >= msp:
                    k = overlay_of(ret)
                    here = self.base[k] is not None and a == self.base[k] + ret - OVERLAYS[k][0]
                    if not here and bytes(mu.mem_read(a, 8)) == EXE[ret:ret + 8]:
                        self.rebase(k, a - (ret - OVERLAYS[k][0]))     # (the overlay moved meanwhile)
                        here = True
                    if here:
                        for x in rec[2]:
                            rec[2][x] = self.live(x)
                        rec[3], rec[4] = self.b.r("ax"), self.b.r("dx")
                        u.mask = None
                break
            if sp > u.sp and (a == u.ret or bytes(mu.mem_read(a, 8)) == u.back):
                self.stack.pop()
                self.close(u)
                continue
            break
        f = self.known.get(a, 0)
        if f == 0:
            f = self.known[a] = next((g for g, e in self.entry_bytes.items() if bytes(mu.mem_read(a, 24)).startswith(e)), None)
        elif f is not None and not bytes(mu.mem_read(a, 24)).startswith(self.entry_bytes[f]):
            f = self.known[a] = None
        if f is not None and self.stack and self.stack[-1].f == f and self.stack[-1].sp == sp:
            f = None                                    # (the same call : its first block again, after an interrupt)
        if f is not None:
            if f in RESIDENT or f in LIBRARY or not any(x <= f < x + n for x, n in OVERLAYS):
                self.helper_at.add(a)                   # (resident : its writes the unit's)
            else:
                k = overlay_of(f)
                self.rebase(k, a - (f - OVERLAYS[k][0]))
            if f in self.inline or f in LIBRARY:
                return
            ret = (self.w(sp + 2) * 16 + self.w(sp)) & 0xFFFFF
            self.stack.append(Unit(f, sp, ret, [self.w(sp + 4 + 2 * j) for j in range(8)], bytes(mu.mem_read(ret, 8))))
            # (a fresh block runs without the sites' hooks : lost only if it holds a call to mask)
            self.stack[-1].blind = f not in RESIDENT and self.fresh and any(f <= x < f + size and (t not in HELPERS and t not in HUGE_CMP and t not in self.inline)
                                                      for x, (t, _, _) in SITES.items())

    def ignored(self, x, u):
        if u.f == 0x120CD and x - self.ds in (0xA354, 0xA355, 0xD116, 0xD117):
            return False                                # (in the skip list for the others : the poll writes them)
        return x in self.skip or u.sp - 0x1000 <= x < u.sp + 4

    def close(self, u):
        self.count[u.f] += 1
        if u.blind:
            self.lost[u.f] += 1
            return
        m = vm.Mem(lambda a: u.old[a] if a in u.old else self.live(a), self.ds)
        m.bench_calls = [list(x) for x in u.calls]
        m.strict = True                                 # (a call past the original's : the model is lost)
        m.clock_reads = list(u.clock)
        m.sp = (u.sp - self.ds) & 0xFFFF
        fn = self.funcs[u.f]
        n = fn.__code__.co_argcount - 1
        try:
            r = fn(m, *u.args[:n])
        except RuntimeError as e:
            if not str(e).startswith("call"):
                self.lost[u.f] += 1
                return
            r = None
            m.writes = {}
        bad = []
        if r is not None and getattr(fn, "returns", None):
            got = self.b.r("ax") | self.b.r("dx") << 16
            want = r & fn.returns
            if got & fn.returns != want:
                bad.append(("return", hex(want), hex(got & fn.returns)))
        if len(m.calls) != len(u.calls) or any(x[0] != mc[0] or x[1][:len(mc[1])] != mc[1] for x, mc in zip(u.calls, m.calls)):
            bad.append(("calls", " ".join(f"{x[0]:x}{x[1]}" for x in m.calls), " ".join(f"{x[0]:x}{x[1][:9]}" for x in u.calls)))
        u.model, loose = m, []
        if u.f in heap.FUNCS:                           # (a free block holds anything ; a file's block : read through a buffer, private
            loose = heap.free_blocks(vm.Mem(self.live, self.ds))          #  variables of the files and the LZW in DS)
            if u.f == 0x1361A:                          # (the LZW's own buffer, when it has one : A524)
                work = self.w(self.ds + 0xA526) * 16 + self.w(self.ds + 0xA524)
                loose.append((work, work + 0x3430 if work else 0))
        u.loose = {x for x in u.unmasked if any(lo <= x < hi for lo, hi in loose)
                   or u.f == 0x1361A and 0 <= x - self.ds < 0x10000 and x - self.ds not in FILE_VARS and x not in m.writes}
        for x in sorted(set(m.writes) | u.unmasked):
            if self.ignored(x, u) or x in u.loose:
                continue
            want = m.writes[x] if x in m.writes else m.after.get(x, u.old.get(x))
            got = self.live(x)
            if want is not None and want != got:
                bad.append((x, want, got))
        if bad and os.environ.get("WHY"):
            print("   unit", hex(u.f), [(hex(c[0]), c[1][:6], len(c[2]), hex(c[3])) for c in u.calls], sorted(hex(x) for x in u.unmasked)[:12])
        if bad:
            self.gaps[u.f] += 1
            if len(self.shown) < int(os.environ.get("SHOW", 5)):
                self.shown.append(f"{u.f:x}{u.args} : " + " ".join(
                    f"{x} {w} / {g}" if x in ("calls", "return") else
                    f"{x:05x}{'(ds+' + format(x - self.ds, '04x') + ')' if 0 <= x - self.ds < 0x10000 else ''} {w:02x}/{g:02x}"
                    for x, w, g in bad[:8]))


def main():
    ns = [int(x, 0) for x in sys.argv[1:]] or tv.CAMPAIGN
    ticks = int(os.environ.get("TICKS", 2400))
    only = {int(x, 16) for x in os.environ["ONLY"].split(",")} if os.environ.get("ONLY") else None
    total = 0
    for n in ns:
        o = tv.start(n)
        run = Run(o, only)
        tv.play(o, run, n, ticks)
        g = sum(run.gaps.values())
        total += g
        print(f"script {n} : " + ", ".join(f"{f:x} {run.count[f]} ({run.gaps[f]} gaps, {run.lost[f]} lost)" for f in run.funcs))
        for s in run.shown:
            print("   ", s)
    print("total :", total, "gap(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
