#!/usr/bin/env python3
# Images, fonts and tables of the display of the flight for the 68030, taken from the player's copy (never
# distributed) : build/data/images.bin.
#   +0 : number of entries (word), then per entry : file, block, kind (words), 0 (word), offset
#        from the start of the file (long), size (long) ;
#   kind 0 : image block in the prepared format of scale.i (long : number of images, then their
#        offsets from the start of the block (longs), then the images : words extents right,
#        left, top, bottom, segments (n, x, y, n pixels rounded up to even), n = 0 : end) ;
#   kind 1 : block as it is (fonts : bytes of the PC) ;
#   file 0xFFFF : block 0 = recolouring table of the characters of TM.DRV (256 bytes, cs:0x4819),
#        block 1 = starting palette (GAME.PAL, 768 bytes of 6 bits), block 2 = map of the 68000 state
#        (state68.state_map : address, number, size in words ; end 0), block 3 = |cos| then |sin| of
#        SUPERTM.DRV (2 x 360 bytes, 255 = 1).
# Blocks : those the display of the TrainSim and of the campaign uses (recorded on the world of the Falcon, world.py ; the
# series after Enyo : every cockpit and ship file) ;
# a missing handle is a branch not modelled for the 68030.
# Usage : make_images.py [OUTPUT]
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import container  # noqa: E402
import scale  # noqa: E402
import start_state  # noqa: E402
import mission  # noqa: E402
from images import collection, word  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

# files (numbers of the table of the files) : blocks (None : all)
BLOCKS = {
    0: None,             # FONTS.FNT
    3: None,             # OBJECTS.VGA (scenery, fragments)
    8: None,             # COCKPIT.VGA
    9: list(range(0, 0x12)),   # TITLE.VGA : WING COMMANDER (the attract demo), letters of
                         #  "Get Ready", the OriginFX logo's top (3), buttons of the menu (title_menu.py), the introduction (intro.py : 6-17), fire
                         #  works of "Victory" (trainsim.py, 0x11), the end of the campaign (ending.py : 2, 3, 5)
    12: None,            # PLANETS.VGA
    14: [0],             # ARROW.VGA : cursor
    21: None,            # PCSHIP.V04 : cockpit of the TrainSim
    31: [0, 1, 2], 32: [0, 1, 2], 33: [0, 1, 2], 34: [0, 1, 2],   # SHIPTYPE.V09 to V12
    51: None,            # SHIPTYPE.V29
    # campaign (mission 1 : recorded on the world of the Falcon, world.py c)
    1: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],   # SCRAMBLE.VGA : corridor (take-off), hangar, pilot, support, sprites,
                                   #  mechanic, mouth, tube, deck, damage (take-off, landing, debriefing)
    17: None,            # PCSHIP.V00 : cockpit of the Hornet
    22: [0, 1, 2], 23: [0, 1, 2], 24: [0, 1, 2], 25: [0, 1, 2],   # SHIPTYPE.V00 to V03
    30: None,            # SHIP.V08 : Tiger's Claw
    28: None,            # SHIP.V06 : Drayman (transport of Enyo 2)
    # the next series (2 to 13) : cockpits of the Rapier, Scimitar, Raptor ; the other ships (fighters, big ships)
    18: None, 19: None, 20: None,                      # PCSHIP.V01 to V03
    35: [0, 1, 2],                                     # SHIPTYPE.V13
    26: None, 27: None, 29: None,                      # SHIP.V04, V05, V07
    37: None, 38: None, 39: None, 40: None, 42: None, 43: None,   # SHIP.V15 to V18, V20, V21
    # briefing (scenes : briefing.py)
    63: list(range(7)), 64: list(range(7)), 65: list(range(7)), 66: list(range(7)),   # MIDGAME.V00 to V03 : the
                         #  cinematics (briefing.cinematic : images 0, 3, 4 ; objects 1, 2, lines 5, 6 as they are)
    4: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],   # BRIEFING.VGA : backgrounds, wall screen, commander, gestures,
                         #  audience (bodies, heads), debriefing room, the colonel's office (briefing.office), the
                         #  medal ceremony (8, 10 : briefing.medal), funeral (funeral.py)
    6: None,             # TALKING.VGA : faces (commander, pilots, player, Shotglass ; block 0xB :
                         #  accessories)
    5: list(range(0, 13)),         # RECROOM.VGA : bar (scenery ; backgrounds of the close-ups 1 ; board 2 ; pilots
                                      #  0-7 : blocks 3-10 ; Shotglass 0xB), barracks 0xC
    11: None,            # WINGMEN.VGA : faces of the radio messages (cockpit.F_26230 ; with EMS)
    # death of the player (0x3b300 : mission.F_3b300), ejection (0x3b960 : mission.F_3b960)
    2: [0, 1, 2, 3],     # PILOTANM.VGA : explosion of the cockpit, pilot ejecting, pod, the hands
}

# Secret Missions files not in INSTALL.DAT : (file number, name) -> blocks
SM_BLOCKS = {
    (mission.FILE_PCSHIP_V05, "PCSHIP.V05"): None,   # SM cockpit class 5 (Scimitar SM variant)
    (41, "SHIP.V19"): None,                   # SM2 ship class 19
    (36, "SHIPTYPE.V14"): [0, 1, 2],          # SM2 ship type class 14 (SHIP.V14 does not exist)
    (67, "MIDGAME.V04"): list(range(7)),       # SM1 cinematics
    (68, "MIDGAME.V05"): list(range(7)),
    (69, "MIDGAME.V06"): list(range(7)),       # SM2 cinematics
    (70, "MIDGAME.V07"): list(range(7)),
    (71, "MIDGAME.V08"): list(range(7)),
}


RECOLOUR = 0x4819                        # recolouring table of the characters in TM.DRV block 0 (cs:0x4819)
CMAP_SKIP = 8                            # the palette : 8 bytes after "CMAP" in GAME.PAL


def words(*v):
    return struct.pack(f">{len(v)}h", *v)


def image_preparee(block, o):
    """Prepared format (scale.i) : segments in the order of the lines, without RLE."""
    segs = scale.lines(block, o)
    ext = [word(block, o + 2 * j, True) for j in range(4)]
    out = words(*ext)
    dr, ga, ha, ba = ext
    # increasing lines : tm_image stops at the first segment below the clipping
    for y, x, px in sorted(segs, key=lambda s: s[0]):
        if not (px and -ga <= x and x + len(px) - 1 <= dr and -ha <= y <= ba):
            # tm_image (pilots.i) does not clip an image whose extents are inside the clipping
            sys.exit(f"image {o:#x} : segment ({x}, {y}, {len(px)}) outside the extents {ext}")
        out += words(len(px), x, y) + px + (b"\0" if len(px) & 1 else b"")
    return out + words(0)


def prepare(b):
    """Prepared image block, or None if it is not an image block."""
    offs = collection(b)
    if not offs:
        return None
    try:
        ims = [image_preparee(b, o) for o in offs]
    except Exception:
        return None
    head = 4 + 4 * len(ims)
    out, pos = struct.pack(">I", len(ims)), head
    for im in ims:
        out += struct.pack(">I", pos)
        pos += len(im)
    return out + b"".join(ims)


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/data/images.bin"
    names = {n: r[:13].split(b"\0")[0].decode() for n, r in start_state.table_files().items()}
    entries = []
    for f, lst in BLOCKS.items():
        every = container.blocks((mission.GAMEDAT / names[f].upper()).read_bytes())
        for k in (range(len(every)) if lst is None else lst):
            b = mission.block(names[f], k)
            if not b:
                continue
            p = prepare(b) if f != 0 else None
            entries.append((f, k, 0 if p else 1, p or b))
    for (f, fname), lst in SM_BLOCKS.items():
        path = mission.GAMEDAT / fname
        if not path.exists():
            continue
        every = container.blocks(path.read_bytes())
        for k in (range(len(every)) if lst is None else lst):
            b = mission.block(fname, k)
            if not b:
                continue
            p = prepare(b)
            entries.append((f, k, 0 if p else 1, p or b))
    tm = container.blocks((mission.GAMEDAT / "TM.DRV").read_bytes())[0][3]   # (offsets : RECOLOUR, CMAP_SKIP)
    d = (mission.GAMEDAT / "GAME.PAL").read_bytes()
    k = d.index(b"CMAP") + CMAP_SKIP
    entries.append((0xFFFF, 0, 1, tm[RECOLOUR:RECOLOUR + 256]))
    entries.append((0xFFFF, 1, 1, bytes(v >> 2 for v in d[k:k + 768])))
    import state68
    entries.append((0xFFFF, 2, 1, b"".join(struct.pack(">3H", a, n, t) for a, n, t in state68.map_runs())
                    + struct.pack(">H", 0)))
    cos, sin = scale.tables_trigo()
    entries.append((0xFFFF, 3, 1, bytes(cos) + bytes(sin)))
    head = 2 + 16 * len(entries)
    out, data = struct.pack(">H", len(entries)), b""
    for f, b, g, content in entries:
        out += struct.pack(">HHHHII", f, b, g, 0, head + len(data), len(content))
        data += content + bytes(-len(content) % 4)
    total = len(out + data)
    output.write_bytes(out + data)
    print(f"{output.relative_to(ROOT)} : {len(entries)} blocks, {total} bytes")
    disk_dir = ROOT / "orig/disk/GAMEDAT"
    if disk_dir.exists():
        delta = 0
        for (f, fname), lst in SM_BLOCKS.items():
            disk_path = disk_dir / fname
            gog_path = mission.GAMEDAT / fname
            if not disk_path.exists() or not gog_path.exists():
                continue
            gog_raw = [b[3] for b in container.blocks(gog_path.read_bytes())]
            disk_raw = [b[3] for b in container.blocks(disk_path.read_bytes())]
            for k in (range(len(gog_raw)) if lst is None else lst):
                if k >= len(gog_raw) or k >= len(disk_raw):
                    continue
                gp = prepare(gog_raw[k])
                dp = prepare(disk_raw[k])
                gs = len(gp) if gp else len(gog_raw[k])
                ds = len(dp) if dp else len(disk_raw[k])
                delta += (ds + (-ds % 4)) - (gs + (-gs % 4))
        if delta > 0:
            max_size = total + delta
            (output.parent / "images_maxsize").write_text(str(max_size))
            print(f"  disk variant: {max_size} bytes (delta +{delta})")
        else:
            (output.parent / "images_maxsize").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
