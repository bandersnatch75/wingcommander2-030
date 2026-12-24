#!/usr/bin/env python3
# The Paula / MOD sound data for the 68030 (src/paula.i), taken from the Amiga version's
# ProTracker modules (not distributed : the player brings them) : build/data/paula.bin.
#
#   +0 : number of pieces (long : 41)
#   +4 : offsets of each piece from the start of the file (41 longs)
#   +4+41*4 : the pieces, each at an even offset : the raw MOD file
#
# The MODs come from a folder (default : the folder given as the first argument, or
# orig/amiga/mods if it exists). The piece order matches MUSIC.MID's blocks (0x00 to 0x28),
# mapped by PIECE_TO_MOD below.
#
# Usage : make_paula.py MOD_FOLDER [OUTPUT]

import struct
import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Piece number -> Amiga MOD filename (41 pieces, 0x00 to 0x28)
# Mapping established from:
# - analysis of the game code (ia.py, briefing.py, bar.py, etc.) to find which piece number
#   is played in which context
# - matching those contexts to the Amiga MOD filenames (which describe their purpose)
# - cross-validated with the CD32 COMP sequence data which references MOD names
PIECE_TO_MOD = {
    0x00: "mod.w.c.flyingtobattle",        # flight, no enemies
    0x01: "mod.w.c.beingtailed",            # being tailed
    0x02: "mod.w.c.tailingenemy",           # tailing enemy
    0x03: "mod.w.c.missiletracking",        # big ship targeting (missile lock)
    0x04: "mod.w.c.intensecombat",          # intense combat (2+ enemies)
    0x05: "mod.w.c.regularcombat",          # regular combat (1 enemy)
    0x06: "mod.w.c.enemyacekilled",         # enemy ace killed
    0x07: "mod.w.c.targethit",              # target hit
    0x08: "mod.w.c.allykilled",             # ally/wingman killed
    0x09: "mod.w.c.yourwingmankill",        # your wingman's kill
    0x0A: "mod.w.c.overallvictory",         # overall victory
    0x0B: "mod.w.c.majorbravory",           # major bravery
    0x0C: "mod.w.c.goalline",              # goal line / nav point
    0x0D: "mod.w.c.grimorescort",           # escort objective done
    0x0E: "mod.w.c.strikemission",          # strike mission done
    0x0F: "mod.w.c.floundering",            # default flight
    0x10: "mod.w.c.mediumdamage",           # patrol flight
    0x11: "mod.w.c.returning0",             # escort flight
    0x12: "mod.w.c.returning1",             # strike flight
    0x13: "mod.originfx",                   # introduction (Origin FX)
    0x14: "mod.wing.c.scrambleii",          # TrainSim combat
    0x15: "mod.w.c.eject-lost",             # death/ejection lost
    0x16: "mod.w.c.eject-rescue",           # ejection rescue / TrainSim start
    0x17: "mod.w.c.fanfare4",              # attract demo / ending fanfare
    0x18: "mod.w.c.briefing1+2+3",          # briefing scenes
    0x19: "mod.w.c.gooddamageasses",        # briefing after map
    0x1A: "mod.w.c.returningdefeat",        # briefing end
    0x1B: "mod.w.c.landing",               # scramble / take-off
    0x1C: "mod.w.c.ex-longvictory",         # launch tube
    0x1D: "mod.w.c.debrief0",              # debriefing
    0x1E: "mod.wing.c.recroom",             # bar (rec room)
    0x1F: "mod.w.c.minorbravory",           # landing
    0x20: "mod.w.c.funeral",               # funeral
    0x21: "mod.w.c.overalldefeat",          # ending: overall defeat
    0x22: "mod.wing.c.arcthemedevi",        # ending: arc theme
    0x23: "mod.wing.c.barracks",            # barracks
    0x24: "mod.w.c.commanderoffice",        # commander's office
    0x25: "mod.w.c.medalceremony",          # medal ceremony
    0x26: "mod.w.c.medalceremony0",         # medal ceremony variant 0
    0x27: "mod.w.c.medalceremony1",         # medal ceremony variant 1
    0x28: "mod.w.c.debrief1",              # debrief variant 1
}

N_PIECES = 0x29  # 41


def validate_mod(data, name):
    """Basic ProTracker MOD validation."""
    if len(data) < 1084:
        raise ValueError(f"{name}: too small ({len(data)} bytes)")
    tag = data[1080:1084]
    if tag not in (b"M.K.", b"M!K!", b"FLT4", b"4CHN"):
        raise ValueError(f"{name}: not a 4-channel MOD (tag {tag!r})")
    return tag.decode("ascii")


def build(mod_dir):
    mod_dir = Path(mod_dir)
    pieces = []
    for i in range(N_PIECES):
        name = PIECE_TO_MOD[i]
        path = mod_dir / name
        if not path.exists():
            raise FileNotFoundError(f"piece 0x{i:02x}: {path} not found")
        data = path.read_bytes()
        tag = validate_mod(data, name)
        pieces.append(data)

    head_size = 4 + N_PIECES * 4
    out = bytearray(head_size)
    struct.pack_into(">I", out, 0, N_PIECES)
    for k, p in enumerate(pieces):
        if len(out) & 1:
            out.append(0)
        struct.pack_into(">I", out, 4 + 4 * k, len(out))
        out += p
    return bytes(out), pieces


def main():
    if len(sys.argv) < 2:
        mod_dir = ROOT / "orig" / "amiga" / "mods"
        if not mod_dir.exists():
            print(f"Usage: {sys.argv[0]} MOD_FOLDER [OUTPUT]", file=sys.stderr)
            print(f"  MOD_FOLDER: folder with the 41 Amiga ProTracker MOD files", file=sys.stderr)
            sys.exit(1)
    else:
        mod_dir = Path(sys.argv[1])

    output = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "build" / "data" / "paula.bin"

    data, pieces = build(mod_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    total_samples = 0
    for i, p in enumerate(pieces):
        name = PIECE_TO_MOD[i]
        total_samples += len(p)
    print(f"{output.name} : {N_PIECES} pieces, {len(data)} bytes "
          f"({len(data) / 1024:.0f}K)")
    print(f"  MODs from {mod_dir}")


if __name__ == "__main__":
    main()
