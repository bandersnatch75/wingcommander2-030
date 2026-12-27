#!/usr/bin/env python3
# The campaign's flight data, split (docs/decisions.md 2026-12-23) : DATA\FLIGHT.DAT, what all the missions share (make_fly.py's head and
# pieces : the image sets of all of them, the cockpits (COCKPITS : each PCSHIP.Vnn's views, lights, the pilot's death, its instruments'
# sets), the fonts, the radio (no speech : FLIGHT reads that of the pilots
# here from COMMUNIC.Snn, fly.s gd_speech), the map, the missions' files ; SETDIR : each set's file and block), and per mission
# DATA\CPITnn.DAT, each cockpit's views, lights and pilot (PCSHIP.Vnn : made as if read right after FLIGHT.DAT, FLIGHT reads it there), and
# DATA\Mssm.DAT, its own pieces (make_fly.MISSION_PIECES : state and tables) : "WC2M", the version, flags (bit 2 : the state at the top of the
# original's loop), the cockpit's number (PCSHIP.Vnn), then the pieces' offsets (longs, from the start of the file, in MISSION_PIECES's order).
# FLIGHT.PRG (fly.s -DCAMP_CHILD : pp_init, pp_mission) reads both. The missions' starts : mstate.py (states "xSSM" of start_state.py).
# Data of the player's copy : never distributed. Usage : make_flight.py [FOLDER] (default : build/campaign/hd/DATA).
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "wc"))
import make_fly as mf
from make_fly import G, words, longs, even
from container import blocks
import flight as f
import mstart
import scale
import start_state
import state68
from test_scale import image_preparee

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "pieces" else ROOT / "build/campaign/hd/DATA"
REF = ROOT / "build/campaign/ref"


FIXED = {"scenery": ("PLANETS.V00", 0), "cross": ("COCKPIT.VGA", 0), "flame": ("OBJECTS.VGA", 0), "static": ("VDU.V00", 0x1C),
         "hand": ("PILOTANM.VGA", 3)}
OUTSIDE = [0x140, 0x80, 0, 0x18]                            # (0B25's 4 words : the view from outside's window, WC2.EXE's)


def palette():
    """The flight's 256 colours (6 bits) : BRIEF.PAL block 0 / 4, colour 248 (0, 0, 8) (mstate.palette : B420 after the start)."""
    import mission as ms
    b = bytearray(x >> 2 for x in ms.block("brief.pal", 0))
    b[3 * 248:3 * 249] = bytes((0, 0, 8))
    return bytes(b)


def present(pattern):
    return sorted(p.name for p in G.glob(pattern))


def is_images(b):
    try:
        return bool(len(b)) and bool(mf.collection(b))
    except Exception:
        return False


def recipe():
    """Every image set FLIGHT.DAT holds, in its order (the installer : the same, src/install.i) : OBJECTS.VGA's and PLANETS.Vnn's blocks
    of images ; per SHIP.Vnn : a fighter's (5 blocks) blocks 0, 1 (SHIP.V00 : 4 too, the fighter's wreck), a big ship's file (the first
    image of each block) and its block 37 ; MISSILE.Vnn block 0 ; PILOTANM.VGA block 2 ; COCKPIT.VGA block 4 ; PCSHIP.Vnn (the
    cockpits : cockpit_files) blocks 10 and 12 (if images)."""
    out = []
    for name in ["OBJECTS.VGA"] + present("PLANETS.V[0-9][0-9]"):
        out += [(name, k) for k, b in enumerate(blocks((G / name).read_bytes())) if is_images(b[3])]
    for name in present("SHIP.V[0-9][0-9]"):
        bl = blocks((G / name).read_bytes())
        if len(bl) == 5:
            out += [(name, 0), (name, 1)] + ([(name, 4)] if name == "SHIP.V00" else [])
        else:
            out += [(name, None), (name, 37)]
    out += [(name, 0) for name in present("MISSILE.V[0-9][0-9]")]
    out += [("PILOTANM.VGA", 2), ("COCKPIT.VGA", 4)]
    for name in cockpit_files():
        bl = blocks((G / name).read_bytes())
        out += [(name, k) for k in (10, 12) if is_images(bl[k][3])]
    return out


def cockpit_files():
    """The cockpits (PCSHIP.Vnn, nn < mstart68.COCKPITS)."""
    import mstart68
    return [n for n in present("PCSHIP.V[0-9][0-9]") if int(n[8:]) < mstart68.COCKPITS]


def cockpit_info(ship, image_set, empty):
    """A cockpit's windows (blocks 4 to 7 : width, height, left, top), the outside view's window, its sets (gauges : block 10 ; outline :
    block 12 and arcs : COCKPIT.VGA block 4, if it has a block 12), its flags (bit 0 : outline, 1 : arcs)."""
    bl = blocks((G / ship).read_bytes())
    windows = []
    for b in [x[3] for x in bl[4:8]]:
        at = int.from_bytes(b[2:4], "little")
        windows.append(tuple(int.from_bytes(b[at + 2 * k:at + 2 * k + 2], "little") for k in range(4)))
    outline = is_images(bl[12][3])
    own = [image_set(ship, 10), image_set(ship, 12) if outline else empty, image_set("COCKPIT.VGA", 4) if outline else empty]
    return windows, OUTSIDE, own, 3 if outline else 0


def pieces(out):
    """The pieces the installer makes so far (src/install.i, scripts/install_test.sh) -> out/NAME.BIN, as FLIGHT.DAT holds them (not padded)."""
    import mstart68
    fonts = blocks((G / "FONTS.FNT").read_bytes())
    for name, b in (("PAL16", struct.pack(">256H", *start_state.rgb565(palette()))), ("TRIG", bytes(sum(scale.tables_trigo(), []))),
                    ("FONT", mf.font(fonts[2][3])), ("VFONT", mf.font(fonts[1][3])), ("MISSION", mf.mission_data()),
                    ("BASE", mstart68.base_piece())):
        (Path(out) / f"{name}.BIN").write_bytes(b)
    data, known = bytearray(), {}                           # SETS.BIN : the recipe's sets alone, from offset 0
    for name, which in recipe():
        if (name, which) in known:
            continue
        known[name, which] = len(data)
        data += set_bytes(len(data), set_images(name, which))
    (Path(out) / "SETS.BIN").write_bytes(data)


def set_images(name, which):
    """A set's images : a block's, or a big ship's file (the first image of each of its first whole_blocks)."""
    bl = blocks((G / name).read_bytes())
    if which is None:
        pairs = [(x[3], mf.collection(x[3])[0]) for x in bl[:mf.whole_blocks(name)]]
    else:
        pairs = [(bl[which][3], o) for o in mf.collection(bl[which][3])]
    return [image_preparee(b, o) for b, o in pairs]


def set_bytes(at, images):
    """A set as FLIGHT.DAT holds it, at offset at : its table first (count, the images' offsets : longs), then its images (each
    even) ; a set's bytes run from its table to the next set's (FLIGHT reads only the sets its mission uses : flycamp.i camp_sets)."""
    out, p = [], at + 4 + 4 * len(images)
    for b in images:
        out.append(p)
        p += len(even(b))
    return longs(len(images), *out) + b"".join(even(b) for b in images)


def recipe_count():
    """The recipe's new sets (not FIXED's) : install.i's IN_NRECIPE (make_insttab.py)."""
    seen, fixed = set(), set(FIXED.values())
    for k in recipe():
        if k not in fixed:
            seen.add(k)
    return len(seen)


def main():
    if sys.argv[1:2] == ["pieces"]:
        return pieces(sys.argv[2])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    data, at_piece = bytearray(mf.HEAD), {}

    def piece(name, b):
        at = len(data)
        if name:
            at_piece[name] = at
        data.extend(even(b))
        return at
    known, sets, area, in_area = {}, [], [], [False]

    def image_set(name, which):
        if (name, which) not in known:
            images = set_images(name, which)
            known[name, which] = len(sets)
            if in_area[0]:                                  # (the recipe's : in the area at the end, IMAGES)
                sets.append(None)
                area.append((len(sets) - 1, images))
            else:
                sets.append(piece(None, set_bytes(len(data), images)))
        return known[name, which]

    missions = {}
    for name in mstart.ALL:
        start_state.use(f"x{name}")
        missions[name] = (start_state.cockpit(), start_state.palette16(), start_state.images(), start_state.state(),
                          start_state.flame_tables())
    pal16 = start_state.rgb565(palette())
    assert all(v[1] == pal16 for v in missions.values()), "the flight's palette differs from the missions'"
    piece("PAL16", struct.pack(">256H", *pal16))
    piece("TRIG", bytes(sum(scale.tables_trigo(), [])))
    # the fixed sets ; gauges, outline, arcs : empty here, each cockpit's in COCKPITS
    for k, n in enumerate(mf.FIXED_SETS):
        if k in mf.VARIABLE_SETS:
            sets.append(piece(None, longs(0)))
            got = len(sets) - 1
        else:
            got = image_set(*FIXED[n])
            assert all(list(v[2].get(n, FIXED[n])) == list(FIXED[n]) for v in missions.values()), n
        assert got == k, (n, got)
    empty = mf.VARIABLE_SETS[1]                             # (an empty set : a cockpit without outline or arcs)
    piece("COCKPITS", bytes(mf.COCKPIT_SIZE * 64))          # (filled at the end : the cockpits' files after FLIGHT.DAT)
    in_area[0] = True
    for name, which in recipe():                            # every image set a flight may use, in a fixed order : at the end
        image_set(name, which)
    in_area[0] = False
    assert len(area) == recipe_count()
    done = {}
    for ship in cockpit_files():
        done[ship] = cockpit_info(ship, image_set, empty)
    for name, ((ship, windows), _, pointed, state, _) in sorted(missions.items()):
        m = f.Mem(state, None)
        outside = [m.w(0xB25 + 2 * k) for k in range(4)]
        own = [image_set(*pointed[n]) if n in pointed else empty for n in ("gauges", "outline", "arcs")]
        flags = (1 if "outline" in pointed else 0) | (2 if "arcs" in pointed else 0)
        assert done[ship] == (windows, outside, own, flags), f"{name} : {ship} differs"
    n_sets = len(sets)
    # each mission's own file ; its sets in the shared ones
    sizes, sizes_c = [], []
    for name, ((ship, _), _, pointed, state, flames) in sorted(missions.items()):
        m = f.Mem(state, None)
        mine, at_mine = bytearray(8 + 4 * len(mf.MISSION_PIECES)), {}

        def put(n, b):
            at_mine[n] = len(mine)
            mine.extend(even(b))
            return at_mine[n]
        objects = mf.mission_tables(m, pointed, image_set, put)
        put("OBJECTS", objects)
        put("FLAMES", state68.flames(flames))
        put("STATE", mf.state_of(m))
        assert sorted(at_mine) == sorted(mf.MISSION_PIECES)
        mine[:8 + 4 * len(mf.MISSION_PIECES)] = (b"WC2M" + words(mf.VERSION) + bytes([4, int(ship[8:])])
                                                 + longs(*(at_mine[n] for n in mf.MISSION_PIECES)))
        REF.mkdir(parents=True, exist_ok=True)              # (no longer read by FLIGHT : the 68030 makes them, src/mstart.i ; the
        (REF / f"M{name}.DAT").write_bytes(mine)            #  tests' reference, mstart68.py)
        sizes.append(len(mine))
    assert len(sets) == n_sets, "a mission's set missing from the recipe"
    b = blocks((G / "FONTS.FNT").read_bytes())[2][3]
    piece("FONT", mf.font(b))
    piece("VFONT", mf.font(blocks((G / "FONTS.FNT").read_bytes())[1][3]))
    mf.radio_data(f.Mem(missions[mstart.ALL[0]][3], None), piece, image_set, [], here=set())
    mf.navmap_data(piece)
    piece("SETS", bytes(4 * len(sets)))                    # (filled at the end : the area's sets)
    piece("MISSION", mf.mission_data())
    piece("SETDIR", mf.set_dir(known, len(sets)))
    import mstart68
    piece("BASE", mstart68.base_piece())
    piece("START", mstart68.start_piece())
    piece("BASE1", mstart68.base_piece(1))                  # (Special Operations 1's : SO1.EXE's segment in WC2's layout, MODULE.001)
    piece("START1", mstart68.start_piece(1))
    piece("BASE2", mstart68.base_piece(2))                  # (Special Operations 2's : SO2.EXE's segment, MODULE.002)
    piece("START2", mstart68.start_piece(2))
    import loop
    piece("SO2VIEWS", loop.so2_views())
    # each cockpit : DATA\CPITnn.DAT, made as if read right after FLIGHT.DAT (its offsets from FLIGHT.DAT's start)
    base, cockpits = len(data), bytearray(mf.COCKPIT_SIZE * 64)   # (FLIGHT : the cockpit right after what it reads whole)
    for ship, (windows, outside, own, flags) in sorted(done.items()):
        mine = bytearray()

        def put(n, b):
            at = base + len(mine)
            mine.extend(even(b))
            return at
        at = mf.cockpit_data(ship, windows, pal16, outside, lambda n, b: put(n, b), put)
        nn = int(ship[8:])
        cockpits[mf.COCKPIT_SIZE * nn:mf.COCKPIT_SIZE * (nn + 1)] = mf.cockpit_entry(at, own, flags)
        (OUTPUT / f"CPIT{nn:02d}.DAT").write_bytes(bytes(mine))
        sizes_c.append(len(mine))
    data[at_piece["COCKPITS"]:at_piece["COCKPITS"] + len(cockpits)] = cockpits
    at_piece["IMAGES"] = base                               # the recipe's sets, from base to the end (table first)
    for k, images in area:
        sets[k] = len(data)
        data.extend(set_bytes(len(data), images))
    data[at_piece["SETS"]:at_piece["SETS"] + 4 * len(sets)] = longs(*sets)
    head = b"WC2F" + words(mf.VERSION, 0) + longs(*(at_piece.get(n, 0) for n in mf.PIECES))
    data[:mf.HEAD] = head
    (OUTPUT / "FLIGHT.DAT").write_bytes(bytes(data))
    print(f"FLIGHT.DAT : {len(data)} bytes, {len(sets)} image sets, cockpits {', '.join(sorted(done))} ; "
          f"{len(sizes)} missions : {min(sizes)} to {max(sizes)} bytes ; CPITnn.DAT : {min(sizes_c)} to {max(sizes_c)} bytes")


if __name__ == "__main__":
    main()
