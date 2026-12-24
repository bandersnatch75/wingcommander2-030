#!/usr/bin/env python3
# Data of the preparation of a mission (TrainSim, campaign) for the 68030 (src/mission.i), taken from the
# player's copy (never distributed) : build/data/mission.bin.
# Three campaigns (Vega, SM1, SM2) in one file :
#   +0 : 3 longs, offsets to each campaign's section ;
#   each section :
#     +0 : 15 longs, offsets of the parts : missions, cockpits, sizes of the blocks, scenery,
#       radio texts, briefings, debriefings, eulogies, pilots of the bar, conversations of the bar (3), office,
#       medal, cinematics ;
#     missions : count (word), then per mission : series, number (words), 6 blocks (destination,
#       size : words ; bytes, even) = what 0x3601a copies from MODULE.00p into the DGROUP ;
#     cockpits : count, then per cockpit : ship_class, destination (E464), size (bytes), words :
#       table of the views (file ship_class + 0x11 : PCSHIP.V04, PCSHIP.V00 ; block 6) ; then the ejection
#       pod (ship_class 0x108 : COCKPIT.VGA, block 8) ; the table of the series of the campaign (key 0x200 :
#       CAMP.00p block 1, at DFCE, already in 68000 order) ;
#     sizes : count, then (file, block : words ; size : long) of the images of the lists (2D22, 27BF) ;
#     scenery : scenery objects of the series (CAMP.00p, block 0 : 13 x 4 x (image, yaw, pitch, roll)) ;
#     radio texts : COMMUNIC.DAT or COMMSM2.DAT as it is (14 speakers x 11 texts of 80 bytes) ;
#     briefings, debriefings, eulogies, bar, office, medal : from BRIEFING.00p ;
#     cinematics : from MIDGAME.V0c (systems used by the campaign).
# The blocks are in 68000 order (map of the state, state68.py), at their place in the DGROUP.
# Usage : make_mission.py [OUTPUT]
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bar  # noqa: E402
import state68  # noqa: E402
import start_state  # noqa: E402
import boundaries  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import briefing  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
NUM_CAMPAIGNS = 3
CAMP_FILES = ['CAMP.000', 'CAMP.001', 'CAMP.002']
MODULE_FILES = ['MODULE.000', 'MODULE.001', 'MODULE.002']
BRIEFING_FILES = ['BRIEFING.000', 'BRIEFING.001', 'BRIEFING.002']
RADIO_FILES = ['COMMUNIC.DAT', 'COMMUNIC.DAT', 'COMMSM2.DAT']
COCKPIT_CLASSES = [
    (4, 0, 1, 2, 3),           # Vega : TrainSim (PCSHIP.V04), Hornet, Rapier, Scimitar, Raptor
    (4, 0, 1, 2, 3, 5),        # SM1 : + Scimitar SM variant (PCSHIP.V05)
    (4, 0, 1, 2, 3, 5),        # SM2 : same
]
SERIES_MISSIONS = (2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4)  # Vega (used by make_convtab)
MISSIONS = [(0, b) for b in range(4)] + \
    [(a + 1, b) for a, n in enumerate(SERIES_MISSIONS) if n > 0 for b in range(n)]
CAPSULE = 0x108                 # ejection pod : COCKPIT.VGA (file 8), block 8 (0x3b960)
EULOGIES = 7                    # lists of the eulogies of the funeral (BRIEFING.00p block 0)
OFFICE = "office"
MEDAL = "medal"
CINE = "cine"
TABLE_SERIES = 0x200            # table of the series of the campaign : CAMP.00p block 1 (at DFCE, 9A88)


def cuts(a, b):
    """Mission b of series a : the part of each of the 6 blocks of the missions file (offset, length,
    destination in the DGROUP), as 0x3601a copies them."""
    return (((4 * a + b) * 0x18, 0x18, 0x955C), ((64 * a + 16 * b) * 0x4D, 0x4D0, 0x687C),
            ((a << 12) + (b << 10), 0x400, 0x9156), ((128 * a + 32 * b) * 0x2A, 0x540, 0x6E80),
            ((4 * a + b) * 0x28, 0x28, 0x959C), (a * 0x28, 0x28, 0x9574))


def converted(dest, byte_data):
    """Bytes placed at dest in a DGROUP, in 68000 order."""
    d = bytearray(0x10000)
    d[dest:dest + len(byte_data)] = byte_data
    return state68.convert(bytes(d))[dest:dest + len(byte_data)]


def block_data(dest, byte_data):
    o = converted(dest, byte_data)
    return struct.pack(">HH", dest, len(o)) + o + (b"\0" if len(o) & 1 else b"")


def campaign_series(p):
    """Mission counts per series for campaign p, from CAMP.00p block 1 (byte +2 of each 0x5A record)."""
    t = mission.block(CAMP_FILES[p], 1)
    return tuple(t[0x5A * a + 2] for a in range(len(t) // 0x5A))


def campaign_midgame(p):
    """MIDGAME file indices used by campaign p (high byte of the word at +4 of each CAMP series record ;
    0xFF = no transition cinematic ; ending series have non-file values like 0x40)."""
    t = mission.block(CAMP_FILES[p], 1)
    systems = set()
    for a in range(len(t) // 0x5A):
        if t[0x5A * a + 2] == 0:
            continue
        hi = t[0x5A * a + 5]
        if hi != 0xFF and (mission.GAMEDAT / ("MIDGAME.V%02d" % hi)).exists():
            systems.add(hi)
    return sorted(systems)


def build_sizes(m):
    """Image block sizes from the DGROUP lists at 2D22, 27BF (shared across campaigns)."""
    sizes, n, seen = b"", 0, set()
    for si in (0x2D22, 0x27BF):
        while m.w(si):
            f, b = m.w(si + 2), m.w(si + 4)
            if (f, b) not in seen:
                seen.add((f, b))
                sizes += struct.pack(">HHi", f, b, boundaries.size_block(m, f, b))
                n += 1
            si += 6
    return struct.pack(">H", n) + sizes, n


def pack_replies(reps):
    """Pack a list of reply tuples into the binary format (records + string pool)."""
    pool, recs = b"", b""
    for r in reps:
        o = []
        for t in r[4:8]:
            o.append(len(pool))
            pool += t + b"\0"
        recs += struct.pack(">BBBBH4H", r[0], r[1], r[2], 0, r[3], *o)
    pool += b"\0" * (len(pool) & 1)
    return recs, pool


def build_campaign(p, m, sizes_data):
    """Build the 15-part mission data for campaign p. Returns (section_bytes, missions_list, cockpits)."""
    camp_file = CAMP_FILES[p]
    module_file = MODULE_FILES[p]
    brief_file = BRIEFING_FILES[p]
    radio_file = RADIO_FILES[p]
    cockpits = COCKPIT_CLASSES[p]

    series_missions = campaign_series(p)
    t = mission.block(camp_file, 1)
    assert tuple(t[0x5A * a + 2] for a in range(len(t) // 0x5A)) == series_missions, \
        f"table of the series of {camp_file}"

    active = [(a, n) for a, n in enumerate(series_missions) if n > 0]
    missions_list = [(0, b) for b in range(4)] + \
        [(a + 1, b) for a, n in active for b in range(n)]

    # missions
    missions = struct.pack(">H", len(missions_list))
    for a, b in missions_list:
        missions += struct.pack(">HH", a, b)
        for k, (off, n, dest) in enumerate(cuts(a, b)):
            missions += block_data(dest, mission.block(module_file, k)[off:off + n])

    # cockpits (+ series table from CAMP)
    t = mission.block(camp_file, 1)
    cockpit = struct.pack(">H", len(cockpits) + 2)
    cockpit += struct.pack(">HHH", TABLE_SERIES, mission.TABLE_SERIES, len(t)) + \
        converted(mission.TABLE_SERIES, t)
    for cls in cockpits + (CAPSULE,):
        if cls == CAPSULE:
            views = mission.block(mission.fname(m, 8), 8)
        else:
            views = mission.block("PCSHIP.V%02d" % cls, 6)
        words = struct.unpack(f"<{len(views) // 2}H", views)
        cockpit += struct.pack(">HHH", cls, 0xE464, len(views)) + struct.pack(f">{len(words)}H", *words)

    # scenery (CAMP block 0)
    t = mission.block(camp_file, 0)
    scenery = struct.pack(f">{len(t) // 2}h", *struct.unpack(f"<{len(t) // 2}h", t))

    # radio
    radio = (mission.GAMEDAT / radio_file).read_bytes()

    # campaign missions (series > 0)
    camp_missions = [x for x in missions_list if x[0] > 0]

    # MIDGAME systems for cinematics
    midgame_systems = campaign_midgame(p)

    def replies(part):
        if part not in (None, OFFICE, MEDAL, CINE):
            keys = camp_missions
        elif part is None:
            keys = [(0, i) for i in range(EULOGIES)]
        elif part in (OFFICE, MEDAL):
            keys = [(0, 0)]
        else:
            keys = [(c, v) for c in midgame_systems for v in range(2)]
        out = struct.pack(">H", len(keys))
        for a, b in keys:
            if part == OFFICE:
                reps = briefing.replies_block(mission.block(brief_file, briefing.FILE_OFFICE), 0, 4)
            elif part == MEDAL:
                reps = briefing.replies_block(mission.block(brief_file, briefing.FILE_MEDAL), 0, 4)
            elif part == CINE:
                blk = mission.block("MIDGAME.V%02d" % a, 5 + b)
                if len(blk) < 8:
                    reps = [(254, 0, 0, 0, b"", b"", b"", b"")]
                else:
                    reps = briefing.replies_block(blk, 0, 4)
            elif part is None:
                reps = briefing.replies_block(mission.block(brief_file, 0), 8 * b, 8 * b + 4)
            else:
                reps = briefing.replies_block(
                    mission.block(brief_file, 4 * a + b), 4 * part, 4 * part + 4)
            recs, pool = pack_replies(reps)
            out += struct.pack(">HHHH", a, b, len(reps), len(pool)) + recs + pool
        return out

    parts = [missions, cockpit, sizes_data, scenery, radio,
             replies(briefing.BRIEFING), replies(briefing.DEBRIEFING),
             replies(None), mission.block(camp_file, 2)] + \
        [replies(part) for part in bar.TALK_PARTS] + \
        [replies(OFFICE), replies(MEDAL), replies(CINE)]

    head = 4 * len(parts)
    offs, o = [], head
    for x in parts:
        offs.append(o)
        o += len(x) + (len(x) & 1)
    section = struct.pack(f">{len(parts)}I", *offs) + \
        b"".join(x + b"\0" * (len(x) & 1) for x in parts)
    return section, missions_list, cockpits


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/data/mission.bin"
    exe = (ROOT / "orig/gog/WC.EXE").read_bytes()
    m = ia.Mem(start_state.state_falcon(exe, 0), None)
    sizes_data, n_sizes = build_sizes(m)

    campaign_header = 4 * NUM_CAMPAIGNS
    sections = []
    campaign_offsets = []
    off = campaign_header
    for p in range(NUM_CAMPAIGNS):
        section, missions_list, cockpits = build_campaign(p, m, sizes_data)
        sections.append(section)
        campaign_offsets.append(off)
        off += len(section)
        print(f"  campaign {p} ({CAMP_FILES[p]}) : {len(section)} bytes "
              f"({len(missions_list)} missions, {len(cockpits)} cockpits)")

    data = struct.pack(f">{NUM_CAMPAIGNS}I", *campaign_offsets) + b"".join(sections)
    output.write_bytes(data)
    try:
        name = output.relative_to(ROOT)
    except ValueError:
        name = output
    print(f"{name} : {len(data)} bytes ({n_sizes} sizes)")


if __name__ == "__main__":
    main()
