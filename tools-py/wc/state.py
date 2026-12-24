#!/usr/bin/env python3
# Flight state of the original, read in the data segment (DGROUP, 64 KB) saved by the bench
# (bench.py -p states.npz : a copy at the entry of each step). Known fields : docs/analysis.md
# ("Drawing of the objects of the flight", "Bench of the original") ; to enrich along the analysis.
# Usage : state.py states.npz [STEP...]   (default : the last step) ; --follow FIELD OBJECT : value
# of a field at each step.
import struct
import sys
import numpy as np

NOBJ = 61
# arrays of words per object (bx = 2 i) : DGROUP + address + 2 i
WORDS = {
    "type": 0xBD1A,         # [bx-0x42E6] : dispatch of the update (12 : ship, ...)
    "pitch": 0xBF42,      # rotation speeds, degrees per step (damped by 1 per step)
    "yaw": 0xBD9A,
    "roll": 0xD1AC,
    "state": 0xCA56,         # [bx-0x35AA] : flight state (-1 normal ; 1, 3, 5, 6, 9 : to study)
    "screen_x": 0xACC4,      # [bx-0x533C] (+ half width of the view ; 0x8001 : not drawn)
    "screen_y": 0xAD44,      # [bx-0x52BC]
    "depth": 0xB862,   # [bx-0x479E]
    "scale": 0xB8F6,      # [bx-0x470A] (8.8)
    "flags": 0xB7CA,     # [bx-0x4836]
    "view": 0xBB02,          # [bx-0x44FE]
    "angle": 0xBEB2,        # [bx-0x414E] (roll, degrees)
    "ship_class": 0xBFF8,       # [bx-0x4008]
    "radius": 0xC3B0,        # [bx-0x3C50]
    "size": 0xC6D2,       # [bx-0x392E]
}
CAMERA = 0xCE9A             # 3 longs per object (vx, vy, vz) in the frame of the camera
# vectors of 3 longs (24.8) per object, 12 bytes : world
VECTORS = {"position": 0xA9C2, "speed": 0xCAE2, "right_axis": 0xAEB6, "top_axis": 0xB1B6,
            "front_axis": 0xB4B6}   # axes : length 256
SETPOINT = 0xB9F6           # set point speed, long 24.8 per object (4 bytes)
SIMU_TIME = 0x9D96          # counter Time of the TrainSim (loses 1 per step)


def word(d, a):
    return struct.unpack_from("<h", d, a)[0]


def objects(d):
    """List of dicts (one per object) of the known fields."""
    res = []
    for i in range(NOBJ):
        o = {"i": i}
        for name, a in WORDS.items():
            o[name] = word(d, a + 2 * i)
        o["camera"] = struct.unpack_from("<3i", d, CAMERA + 12 * i)
        for name, a in VECTORS.items():
            o[name] = struct.unpack_from("<3i", d, a + 12 * i)
        o["setpoint"] = struct.unpack_from("<i", d, SETPOINT + 4 * i)[0]
        res.append(o)
    return res


def active(d):
    """Objects present (type not zero)."""
    return [o for o in objects(d) if o["type"] != 0]


def show(d, step=None):
    print(f"step {step} : Time {word(d, SIMU_TIME)}")
    v = lambda t: "(" + ", ".join(f"{x / 256:8.1f}" for x in t) + ")"
    for o in active(d):
        if o["type"] <= 4:
            continue                    # (stars, dust : types 2 and 4)
        print(f"  {o['i']:2d} type {o['type']:2d} ship_class {o['ship_class']:3d} pos {v(o['position'])} "
              f"speed {v(o['speed'])} setpoint {o['setpoint'] / 256:5.1f}")
        print(f"     front {o['front_axis']} top {o['top_axis']} rotation ({o['pitch']}, "
              f"{o['yaw']}, {o['roll']}) screen ({o['screen_x']}, {o['screen_y']}) "
              f"scl {o['scale']} view {o['view']} angle {o['angle']}")


def main():
    z = np.load(sys.argv[1])
    d, step = z["dgroup"], z["step"]
    args = sys.argv[2:]
    if args and args[0] == "--follow":
        field, i = args[1], int(args[2])
        a = WORDS[field] + 2 * i
        print(" ".join(str(word(bytes(x), a)) for x in d))
        return
    for p in [int(a) for a in args] or [int(step[-1])]:
        k = int(np.nonzero(step == p)[0][0])
        show(bytes(d[k]), p)


if __name__ == "__main__":
    main()
