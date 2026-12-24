#!/usr/bin/env python3
# The MIDI bytes the original sends to a Roland MT-32 (WC2.CFG "v r904"), timed : the bench's MPU-401 log -> a .npy of
# (tick of 60 Hz, byte) ; for the sampler's model (sampler.py). Usage : midi_capture.py OUT.npy TICKS [-s SCRIPT]
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("BENCH_CFG", "v r904")
import bench  # noqa: E402


def main():
    out, ticks = sys.argv[1], int(sys.argv[2])
    b = bench.Bench()
    if "-s" in sys.argv:
        b.play(Path(sys.argv[sys.argv.index("-s") + 1]).read_text())
    for _ in range(ticks):
        if b.done is not None:
            break
        b.tick()
    np.save(out, np.array(b.mpu, dtype=np.int32).reshape(-1, 2))
    print(f"{len(b.mpu)} MIDI bytes, {b.ticks} ticks -> {out}")


if __name__ == "__main__":
    main()
