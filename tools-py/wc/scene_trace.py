"""scene_trace.py N : the original (bench) plays incident N (0x52fc3, from the pending event) ; each op of the scene VM
(0x4d5f4) : (tick, script kind si, segment, ip, op, stack depth, stack) -> build/scene_trace_N.pkl."""
import sys, os, collections, pickle
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import test_weapons as t, flight as f
from unicorn import UC_HOOK_CODE, UC_HOOK_BLOCK

EXE = (Path(__file__).resolve().parents[2] / "orig/gog/WC2.EXE").read_bytes()
n = int(sys.argv[1], 0)
o = t.start(); b = o.b
inside = [False]
SIG = EXE[0x4d5f4:0x4d5f4 + 10]
known = {}
trace = []
def h(*_): inside[0] = True
def r(*_): inside[0] = False
def blk(mu, a, size, _):
    if not inside[0]:
        return
    k = known.get(a)
    if k is None:
        k = known[a] = bytes(mu.mem_read(a, 10)) == SIG
    if k:
        ss = b.r('ss') * 16; bp = b.r('bp')
        rd = lambda x: int.from_bytes(mu.mem_read(ss + ((bp + x) & 0xFFFF), 2), "little")
        off, seg = rd(-4), rd(-2)
        op = mu.mem_read(seg * 16 + off, 1)[0]
        sp = rd(-0xe)
        stk = [int.from_bytes(mu.mem_read(ss + ((bp - 0x1c + 2 * i) & 0xFFFF), 2), "little") for i in range(7)]
        trace.append((b.ticks, rd(6), seg, off, op, (sp - ((bp - 0x1c) & 0xFFFF)) // 2, stk))
b.mu.hook_add(UC_HOOK_CODE, h, None, o.lin(0x5c5d), o.lin(0x5c5d))
b.mu.hook_add(UC_HOOK_CODE, r, None, o.lin(0x5c62), o.lin(0x5c62))
b.mu.hook_add(UC_HOOK_BLOCK, blk)
m = f.Mem(b.dgroup(), None)
m.sb(0x7D9A, n); m.sw(0x7D9F, 1); m.sw(0x7DA3, 38)
b.mu.mem_write(o.ds, bytes(m.d))
t0 = b.ticks
while b.ticks < t0 + 3000 and not (b.ticks > t0 + 50 and not inside[0]):
    b.tick()
pickle.dump(trace, open(f"build/scene_trace_{n}.pkl", "wb"))
print(len(trace), "ops", collections.Counter(x[1] for x in trace))
