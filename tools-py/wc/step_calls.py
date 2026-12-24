#!/usr/bin/env python3
# Tree of the calls of a flight step of the original (bench.py) : function entries (55 8B EC)
# executed during a step, nested according to the stack pointer ; offsets in WC.EXE (overlays
# found by their bytes, see writers.py). Usage : step_calls.py SCRIPT [DEPTH]
import sys
from collections import OrderedDict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
from writers import fname
from unicorn import UC_HOOK_CODE


def main():
    b = bench.Bench()
    b.play(Path(sys.argv[1]).read_text())
    prof_max = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    p0 = b.step                  # traced step : the next one, from the entry of the update
    stack, tree, cache = [], OrderedDict(), {}
    active = [True]

    def code(mu, address, size, _):
        if b.step != p0 + 1 or not active[0]:
            return
        if mu.mem_read(address, 3) != b"\x55\x8b\xec":
            return
        sp = b.r('ss') * 16 + b.r('sp')
        while stack and stack[-1][0] <= sp:
            stack.pop()
        if address not in cache:
            off = fname(b, address)
            cache[address] = f"{off:06x}" if off is not None else f"?{address:05x}"
        path = tuple(x[1] for x in stack) + (cache[address],)
        tree[path] = tree.get(path, 0) + 1
        stack.append((sp, cache[address]))
    h = b.mu.hook_add(UC_HOOK_CODE, code)
    while b.step <= p0 + 1:
        b.tick()
    b.mu.hook_del(h)
    for path, n in tree.items():
        if len(path) <= prof_max:
            print("  " * (len(path) - 1) + path[-1] + (f"  x{n}" if n > 1 else ""))


if __name__ == "__main__":
    main()
