#!/usr/bin/env python3
# Flight state of WC2 in 68000 order (src/flight.i, controls.i) : same layout as the data segment of WC2.EXE (DGROUP),
# big-endian words and longs. Raw copy of the segment, then the words and longs of the map below are swapped (a field
# missing from the map stays little-endian, wrong for the 68030 : to complete with each function ported).
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import flight as f

NOBJ, NSHIPS, NCLASSES = f.NOBJ, 10, 40
# (address, number, size in bytes)
TABLES = ((0x0BD4, 91, 2),          # cosine
          (0x0F4A, 0x5A, 2),        # keys of the tree of the hypotenuses
          (0x0FFE, 0x5A, 2))        # factors (10B0 : the last one)
VECTORS = (f.POS, f.SPEED, f.RIGHT, f.TOP, f.FRONT)
WORDS_OBJ = (f.TYPE, f.PITCH, f.YAW, f.ROLL, f.W641E, f.SPIN)
WORDS_SHIPS = (f.STATE, f.TIMER, f.SIDE, f.FLAGS, f.VMAX, f.HELD, f.SKILL, f.AIM_PITCH, f.AIM_YAW, f.AIM_ROLL)
OBJECTS = (tuple((a, 3 * NOBJ, 4) for a in VECTORS) + tuple((a, NOBJ, 2) for a in WORDS_OBJ)
           + tuple((a, NSHIPS, 2) for a in WORDS_SHIPS) + ((f.SETPOINT, NOBJ, 4), (f.FUEL, NSHIPS, 4)))
CLASSES = tuple((f.CLASSES + f.RECORD * c + o, n, size) for c in range(NCLASSES)
                for o, n, size in ((f.C_SPEED, 1, 2), (f.C_ACC, 1, 4), (f.C_YAW, 3, 2)))
GLOBALS = ((f.RANDOM, 2, 2), (f.RANDOM3, 2, 2), (f.ACC, 3, 4), (0xC41A, 1, 4),
           (0x4338, 48, 2), (0xAE00, 1, 2), (0xADA0, 1, 2), (0xC52C, 1, 2),       # difficulty
           (0xEE, 6, 2), (0xFA, 6, 2),                                         # thresholds of the mouse
           (0xDC, 1, 2), (0xEC, 1, 2), (0x10C, 2, 2), (0xD0F0, 2, 2), (0xCFDE, 2, 2), (0xD0FF, 1, 2),
           (f.STICK_P, 3, 2), (0x43C3, 1, 2), (f.SHIFTS, 1, 2), (0xBD38, 4, 2))
# flight loop (src/loop.i) ; 6300 (nearest distance) = radius of object 67
LOOP = (((0x0C8A, 257, 2), (0x0E94, 1, 2), (0x0ADC, 9, 4), (0x0AB4, 20, 2), (0x0B16, 4, 2), (0xB0, 3, 2), (0xBA, 1, 2),
         (0x43C5, 1, 2), (0x43D4, 3, 4), (0x43E0, 3, 4), (0x440C, 1, 2), (0x4414, 3, 2), (0x441A, 1, 2), (0x74A, 1, 2),
         (0x7D50, 1, 2), (0x9123, 1, 2), (0x9389, 1, 2), (0x9391, 3, 4), (0xADB2, 1, 2), (0xADB8, 1, 2), (0xCCAC, 1, 2),
         (0x468B, 1, 2), (0xCDF0, 1, 2), (0xCDF4, 1, 2), (0xB47C, 3 * 62, 4), (0xB764, 3 * 62, 4), (0xCD6C, 30, 2), (0x6658, 40, 2),
         (0x6E32, 30, 2))
        + tuple((a, NOBJ, 2) for a in (0x4768, 0x47F4, 0x4880, 0x4B82, 0x4C0E, 0x4C9A, 0x46DC, 0x627A, 0x5F32, 0xC432))
        + tuple((a, NSHIPS, 2) for a in (0x70A8, 0x70BC, 0x70D0, 0x70F8, 0x7152, 0xC9B2, 0xC9DA, 0xC406, 0x66F8))
        + tuple((0x44F9 + 26 * k, 3, 4) for k in range(8))
        + tuple((f.CLASSES + f.RECORD * c + o, 1, 2) for c in range(NCLASSES) for o in (0x16, 0x20))
        + tuple((f.CLASSES + f.RECORD * 0x2B + o, 1, 2) for o in (0x14, 0x18, 0x1A)))     # (engine flames)
# instruments (src/instr.i, instr_draw.i)
INSTRUMENTS = (((0x768, 14, 2), (0x792, 64, 2), (0x832, 6, 2), (0x8F1, 1, 2), (0x909, 1, 2), (0x441C, 1, 2), (0x4422, 1, 4),
                (0x44C9, 1, 2), (0x46A6, 8, 2), (0x46CF, 1, 2), (0x46D8, 1, 2), (0x66A8, 40, 2), (0x6568, 30, 4),
                (0x6E1E, 10, 2), (0x6EA0, 10, 2), (0x6EC8, 10, 2), (0x6EDC, 10, 2), (0x70E4, 10, 2), (0x71C7, 9, 2),
                (0x7AD8, 16, 2), (0x8A80, 1, 2), (0xB1A6, 11, 2), (0xB1BC, 11, 2), (0xB1D4, 1, 2), (0xB346, 16, 2),
                (0xB470, 4, 2))
               + tuple((a + 26 * k, 1, 2) for k in range(8) for a in (0x44F5, 0x44F7))
               + tuple((f.CLASSES + f.RECORD * c + o, n, 2) for c in range(NCLASSES) for o, n in ((0x26, 1), (0xDF, 6))))
# weapons (src/weapons.i) ; the far pointers (+2E, +EB of the classes, 6536, 89C5...) stay as they are
SLOTS, SLOT, RECORDS = 0x67D4, 0xA1, 48
WEAPONS = (((0xAE, 1, 2), (0xC0, 2, 2), (0x110, 39, 2), (0x92C, 1, 2), (0xAB0, 1, 4), (0x10B2, 2, 2), (0x12C2, 0xFD, 2),
            (0x43EC, 3, 4), (0x43F8, 3, 4), (0x4404, 4, 2), (0x4683, 1, 2), (0x4689, 1, 2), (0x46C1, 1, 2), (0x46C7, 2, 2),
            (0x7C6A, 2, 2), (0x7C72, 1, 2), (0x7C74, 50, 2), (0x7CD8, 28, 2), (0x7D10, 3, 2), (0x7D16, 1, 2), (0x7D52, 1, 2),
            (0x86E6, 1, 2), (0x8FCB, 1, 2), (0x9129, 10, 2), (0x939D, 2, 2), (0xABBA, 1, 4), (0xADBC, 1, 2), (0xB17A, 1, 2),
            (0xB39A, 3, 4), (0xB41E, 3, 2), (0xBD7E, 18, 2), (0xC1B6, 8, 2), (0xCC90, 1, 2), (0xCC9E, 1, 2))
           + tuple((a, NOBJ, 2) for a in (0x5E1A, 0x6306))
           + tuple((a, NSHIPS, 2) for a in (0x6E46, 0x6E5A, 0x6FE0, 0x7012, 0x7062, 0x708A, 0xC41E, 0xC4BE, 0xC518, 0xC53E))
           + tuple((0x44F0 + 26 * k, 1, 2) for k in range(8)) + tuple((0x45BB + 22 * k, 1, 2) for k in range(5))
           + tuple((f.CLASSES + f.RECORD * c + o, 1, 4 if o == 0x22 else 2) for c in range(RECORDS)
                   for o in (0x14, 0x18, 0x1A, 0x1C, 0x1E, 0x20, 0x22, 0x26, 0x28, 0x2A, 0x38, 0x3C))
           + tuple((a + 1 + 10 * j, 4, 2) for j in range(16) for a in [SLOTS + SLOT * i for i in range(NSHIPS)]
                   + [f.CLASSES + f.RECORD * c + 0x3E for c in range(RECORDS)]))

# AI of the ships (src/ai.i) ; sectors (71DC, 101 bytes), pilots (75CE, 60 bytes)
AI = (((0xBC, 1, 2), (0x441E, 1, 2), (0x65E0, 30, 2), (0x6EF0, 30, 4), (0x717A, 2, 2), (0x7184, 1, 2), (0x719C, 11, 2),
       (0x7C68, 1, 2), (0x8E12, 2, 2), (0x8E66, 5, 2), (0x8E7C, 2, 2), (0x90F7, 21, 2), (0xC1B2, 2, 2), (0xC5F8, 1, 2),
       (0xCC9C, 1, 2), (0xCCA2, 1, 2), (0xCD6A, 1, 2))
      + tuple((a, NSHIPS, 2) for a in (0x673E, 0x6EB4, 0x8E2A, 0xC9C6))
      + tuple((0x71DC + 101 * k + o, n, size) for k in range(10) for o, n, size in ((0x1F, 3, 4), (0x2B, 1, 2), (0x51, 10, 2)))
      + tuple((0x75CE + 60 * k + o, n, size) for k in range(17) for o, n, size in ((0x17, 1, 2), (0x1E, 3, 4)))   # (17 pilots : the names of the systems at 79D6)
      + tuple((f.CLASSES + f.RECORD * c + 0x2C, 1, 2) for c in range(RECORDS)))

# lock of the missiles (src/lock.i)
LOCK = (tuple((a, 1, 2) for a in (0x46CD, 0x46D1, 0x46D6, 0xB19A, 0x91A, 0xB180, 0x892, 0xB1D2, 0x46CB))
        # weapons screen, missile leaving, numbers of the shields
        + ((0x750, 2, 2), (0xB132, 32, 2), (0xB182, 1, 2), (0xB1A0, 2, 2), (0xB45C, 4, 2), (0xC234, 2, 2), (0xB366, 8, 2)))

# sounds (src/sounds.i) ; the records of the effects (540-6FF) stay as the original's bytes
SOUNDS = ((0x70E, 4, 2), (0x718, 2, 2), (0x718A, 1, 2), (0xA801, 1, 2), (0x88E, 2, 2), (0x8F7, 1, 2), (0xAE4E, 1, 2), (0xB17C, 1, 4))

# radio and message line (src/radio.i)
RADIO = ((0x730, 2, 2), (0x738, 1, 2), (0x74C, 2, 2), (0x894, 4, 2), (0x916, 2, 2), (0x4420, 1, 2), (0x4668, 1, 2),
         (0x46C3, 1, 2), (0x6E6E, 10, 2), (0x7B78, 4, 2), (0x7B81, 4, 2), (0xA51A, 1, 2), (0xA92A, 1, 2), (0xB18C, 1, 2),
         (0xB376, 1, 2), (0xC9A8, 1, 2), (0x754, 2, 2), (0xB1E, 2, 2),
         (0x819C, 10, 2),                                   # (the ranks' names)
         (0xB200, 5, 2), (0xB20B, 2, 2), (0xB20F, 5, 2), (0xB21A, 2, 2), (0xD130, 1, 4), (0x79D6, 9, 2))     # (the screens' messages)

# missions (src/mission.i) : the sectors' and pilots' records, the class slots, the pending event, the areas, the formations ;
# the far pointers that the original allocates (class slots + 6 to + 12, records + 2E, + EB, + EF) stay in the PC's order
# (mission.fake : the 68030 writes the same bytes)
MISSION = (((0x7D9B, 5, 2), (0x4427, 1, 2), (0x8FB2, 1, 2), (0x7D8C, 2, 2), (0x7D4E, 1, 2), (0x9180, 2, 2), (0x4685, 1, 2),
            (0x86E4, 1, 2), (0xCF98, 1, 2), (0xE56A, 32, 2), (0x7DA7, 192, 2), (0xC53C, 1, 2), (0xC552, 1, 2), (0xC99C, 1, 2),
            (0xADAE, 1, 2), (0xBDA2, 1, 2), (0x8FB0, 1, 2), (0x44CB, 1, 2))
           + tuple((a, NSHIPS, 2) for a in (0xCFAA, 0x8E16))
           + tuple((0x4429 + 20 * k + o, n, size) for k in range(7) for o, n, size in ((0, 1, 2), (2, 3, 4), (0xE, 3, 2)))
           + tuple((0x45BB + 22 * k + 2, 2, 2) for k in range(5))
           + tuple((0x71DC + 101 * k + o, 3, 2) for k in range(10) for o in (0x3F, 0x45, 0x4B))
           + tuple((0x75CE + 60 * k + o, 1, 2) for k in range(17) for o in (0x15, 0x1B, 0x2A, 0x2C, 0x2E, 0x31, 0x35)))

# the VID-COM and the landing (src/vidcom.i) : the menu's words, its texts (offsets) and the far pointers of COMMUNIC.YOU's texts
# (tokens : vidcom.FAKE + k), the wingman's tasks, the landing's words
JUMPS = ((0xB8, 1, 2), (0x7D54, 1, 2), (0xC52E, 2, 2), (0xC538, 2, 2), (0x8F3, 1, 2), (0x79A0, 1, 2), (0x9020, 1, 2),
         (0x90C5, 4, 2), (0x90D1, 2, 2), (0x9125, 2, 2))     # (the flash, the player's jump ; 7012, 7D4E, 44F0 : already)
VIDCOM = ((0x7B6E, 3, 2), (0xC298, 1, 2), (0xC3A6, 7, 2), (0xC2DE, 64, 2), (0x717E, 2, 2), (0x7C5A, 1, 2), (0x4696, 2, 2),
          (0xBE, 1, 2), (0xC1AE, 2, 2))

# the autopilot (src/autopilot.i) : its words, the speed of the classes (record + 2Ch)
AUTOPILOT = (((0x799E, 1, 2), (0x7DA3, 1, 2), (0x7D9F, 1, 2), (0xC1B4, 1, 2), (0x717C, 1, 2),
              (0xB20B, 2, 2), (0xB21A, 2, 2), (0x65E0, 30, 2))
             + tuple((f.CLASSES + f.RECORD * c + 0x2C, 1, 2) for c in range(NCLASSES)))

# the player's death (src/death.i) : the view 5's camera (its slowness, longest move, angles left and maxima), the window's bottom
EJECT = ((0xCDAA, 1, 2), (0xCFBE, 1, 2))           # (+ the carriers launching fighters, ai.i a_launch : CFBE)
DEATH = ((0x938B, 1, 2), (0x938D, 1, 4), (0x43C8, 6, 2), (0xB3CC, 1, 2), (0xB3D0, 1, 2))


def add(fields, more):
    """fields + what more has and they do not : the same word may be used by two parts."""
    size = {a + k * n: n for a, c, n in fields for k in range(c)}
    out = []
    for a, c, n in more:
        for k in range(c):
            if size.get(a + k * n) != n:
                size[a + k * n] = n
                out.append((a + k * n, 1, n))
    return fields + tuple(out)


# navmap.i (the navigation map) : the points' places on the map, its scale and centre, the shapes by type, the missions' types,
# the names and boxes of the labels, the extent, the sector shown
NAVMAP = tuple((0x44EB + 26 * k, 2, 2) for k in range(8)) + ((0x7F4E, 2, 2), (0x7F52, 35, 2), (0x7FCE, 2, 2), (0x7FD4, 13, 2),
                                                           (0xC554, 80, 2), (0xC5F4, 2, 2), (0xC5FA, 12, 2), (0xC612, 80, 2),
                                                           (0xC6B2, 1, 2))
MAP = add(TABLES + OBJECTS + CLASSES + GLOBALS + LOOP + INSTRUMENTS, WEAPONS + AI + LOCK + SOUNDS + RADIO + MISSION + VIDCOM + JUMPS + AUTOPILOT + DEATH + EJECT + NAVMAP)


def pc_order(a):
    """The word at a is not one of the map's : in the PC's order in the 68030's memory."""
    return not any(b <= a < b + n * size and (a - b) % size == 0 and size == 2 for b, n, size in MAP)


# weapons.i, w_bounce .slow1 : the words after the table of maximum speeds (7030, 10 ships) read for objects 10 to 66 : bit
# j - 10 set : in the PC's order
VMAX_PC = sum(1 << (j - 10) for j in range(10, 0x43) if pc_order(0x7030 + 2 * j))
assert VMAX_PC == 0x3E007FE007C00, f"weapons.i .slow1 : the mask is now {VMAX_PC:#x}"




def convert(d, fields=MAP):
    """Data segment (bytes) : little-endian <-> 68000 order (its own inverse)."""
    out, seen = bytearray(d), set()
    for a, n, size in fields:
        for k in range(a, a + n * size, size):
            assert k not in seen, f"{k:04x} twice in the map"
            seen.update(range(k, k + size))
            out[k:k + size] = d[k:k + size][::-1]
    return bytes(out)


def flames(tables):
    """flames_data of src/loop.i : a long per class (48), then per ship file (64 : the fighters', loop.FIGHTERS) : offset of its table,
    0 : none ; the tables (start_state.flame_tables, loop.ship_flames)."""
    import loop
    head, body = [0] * (48 + 64), b""
    for k, t in sorted(tables.items()) + [(48 + nn, loop.ship_flames(nn)) for nn in loop.FIGHTERS]:
        head[k] = 4 * len(head) + len(body)
        body += struct.pack(f">{len(t)}h", *t)
    return struct.pack(f">{len(head)}I", *head) + body


if __name__ == "__main__":
    d = f.Tables.from_exe((Path(__file__).resolve().parents[2] / "orig/gog/WC2.EXE").read_bytes()).d
    assert convert(convert(d)) == d
    print(len(MAP), "fields,", sum(n * s for _, n, s in MAP), "bytes swapped")


def state_pc_layout():
    """Where the PC's bytes of STATE + 2 i (i 10 to 69, beyond its 10 words) are in the 68030's state : weapons.i w_state_pc's cases
    (the bytes of 6766 to 6779 and 67A2 to 67D4 as they are ; FUEL's longs, 677A, in the 68000's order ; the words at 67D5, 67D7,
    67D9, 67DB too)."""
    d = bytearray(range(256)) * 256
    c = convert(bytes(d))
    w = {a: next(x for x in range(a - 3, a + 4) if c[x] == d[a] and d[x] != d[a] or x == a and c[x] == d[a]) for a in range(0x6766, 0x67DE)}
    fuel = {0x677A + 4 * k + o: 0x677A + 4 * k + 3 - o for k in range(10) for o in range(4)}
    odd = {a: a + 1 if a % 2 else a - 1 for a in range(0x67D5, 0x67DD)}
    return all(w[a] == fuel.get(a, odd.get(a, a)) for a in w)


assert state_pc_layout(), "weapons.i w_state_pc : the layout beyond STATE changed"
