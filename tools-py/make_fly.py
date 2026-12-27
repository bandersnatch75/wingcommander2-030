#!/usr/bin/env python3
# Data of the flight program (src/fly.s), from the player's copy (orig/gog) : build/data/fly.bin, included by incbin (NEVER
# distributed ; to become files written by the installer), and build/data/fly.i (offsets, constants) ; make_fly.py FOLDER fight :
# flyf.bin, flyf.i : the same from the first fight (start_state.py fight : -DFIGHT) ; lock : flyl.bin, flyl.i (-DLOCKF) ; jump : flyj.bin,
# flyj.i (-DJUMPF : the player in a Broadsword, the jump).
#   FONT_TWO : pixels of the widest number of two digits ; INS_... : sets of the instruments (-1 : none)
#   STATE : data segment at the start of the first flight (tools-py/wc/start_state.py), 68000 order
#   PAL16 : 256 RGB565 words (the screen's, at the start of the flight) ; TRIG : |cos|, |sin| of SUPERTM.DRV (src/scale.i)
#   VIEWS : per view (0 front, 1 right, 2 left, 3 rear, 4 outside : 320 x 128 at line 24, 5 the whole screen : view 15), words : lines
#     of the windows (last + 1), centre x,
#     y on the screen, first line ; longs : cockpit
#     (320 x 200 indexes), its tiles, its windows (src/tiles.i) ; words : the original's B16 to B20 (0x1018d : width, height, half
#     of each, left, top), written by fly.s's loop_cockpit at each change of view
#   SETS : NSETS longs, image sets (number of images, then their offsets : longs) ; images : prepared format of src/scale.i
#   FONT : height (word), 256 widths (bytes), 256 offsets (words), glyphs (a byte per pixel : 0 nothing, 1 ink, 2 black)
#   CLASSES : per class (bytes), set of its picture on the target screen ($FF none) ; POINTS : in_points of src/instr.i
#   FLAMES : flames_data of src/loop.i
#   OBJECTS : per object (bytes), set of the planets, of the cross (type 3), $FF none
#   KINDS : per class (48) : set (byte, $FF none), 1 if its image number is the one in memory (big ships : one block per image)
#   HITS : lights of the hits around the radar (6 : colours F9 to FE of the cockpit) : number of runs, then per run : its first pixel
#     (y x 320 + x), its length (words)
#   PILOT : the player's death, the pictures of the pilot (pilot_data)
#   COCKPITS : per PCSHIP.Vnn (64) : offsets of its VIEWS, HITS, PILOT (longs, 0 : none), its sets of FIXED_SETS 1, 4, 5 (gauges, outline,
#     arcs : words), its flags (word : bits 0 and 1 of the head's) ; SETDIR : number of sets (word), per set : its file (12 bytes, 0 after ; none : an empty
#     set), its block (word, -1 : the first image of each block)
import struct
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent / "wc"))
from container import blocks
from images import collection, image
import flight as f
import scale
import start_state
import state68
from test_scale import image_preparee

ROOT = Path(__file__).resolve().parents[1]
G = ROOT / "orig/gog/GAMEDAT"


def whole_blocks(name):
    """A big ship's file as one set : the first image of its first 17 blocks (type 14 : loop.i's views + 7Ch, 0 to 16) ; 37 when its
    block 17 holds images (types 13 and 12 take the fighters' views, 0 to 36 : mission 020's Concordia, a Broadsword ; 2026-12-27, a
    tester saw only the Broadsword's flames from behind, and no Concordia at the return). src/install.i in_set : the same."""
    bl = blocks((G / name).read_bytes())
    return 37 if len(bl) >= 37 and len(bl[17][3]) > 0 else 17


OUTPUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build/data")
# The data's head (the flight reads them from a file : fly.s pp_init) : "WC2F", a version, flags (bit 0 : the weapons screen's outline,
# bit 1 : the target's shield arcs, bit 2 : the state at the top of the original's loop, 0x7343 : mstate.py's "xSSM", no image before
# the first step ; the bench's states are after one), the pieces' offsets in this order (P_name in fly.i : its long in the head, from pp_tab) ; the image
# sets of the instruments first, at fixed numbers (an empty set for one the cockpit has not).
PIECES = ("STATE", "PAL16", "TRIG", "VIEWS", "HITS", "PILOT", "KINDS", "SHIPS", "CLASSES", "POINTS", "FLAMES", "FONT", "VFONT", "RADIO",
          "MAPFRAME", "MAPBACK", "ARROW", "SECTORS", "SETS", "OBJECTS", "MISSION", "COCKPITS", "SETDIR",
          "BASE", "START", "BASE1", "START1", "BASE2", "START2", "SO2VIEWS", "IMAGES")    # (BASE, START : the mission's start on the
                    #  68030, mstart68.py ; 1 : SO1's, 2 : SO2's ; SO2VIEWS : SO2.EXE's fourth part of the views' images, loop.so2_views ;
                    #  IMAGES : FLIGHT.DAT's area of the recipe's sets, at its end (make_flight.py ; 0 : none, the sets where they are)
# A mission's own pieces (make_flight.py : DATA\Mssm.DAT, the rest in DATA\FLIGHT.DAT ; fly.s pp_mission)
MISSION_PIECES = ("STATE", "KINDS", "SHIPS", "CLASSES", "OBJECTS", "POINTS", "FLAMES")
VARIABLE_SETS = (1, 4, 5)                                   # (FIXED_SETS : those of the cockpit, COCKPITS)
COCKPIT_SIZE = 20
HEAD = 8 + 4 * len(PIECES)
FIXED_SETS = ("scenery", "gauges", "cross", "flame", "outline", "arcs", "static", "hand")   # (hand : PILOTANM.VGA block 3, hand.py)
VERSION = 5
PROGRAMS = {"start": "fly", "fight": "flyf", "lock": "flyl", "jump": "flyj"}
TL_ROWS = 25                                                # rows of 8 lines of the tiles (src/tiles.i) : the wing's view, 200 lines
# Images that the original only has in memory when it finds EMS (GOG's DOSBox : it does) : great explosions, wrecks ; the pieces
# that share the images of another class. (The bench has no EMS : start_state.py does not see them.)
LARGE = {0x25: ("OBJECTS.VGA", 2), 0x26: ("OBJECTS.VGA", 3), 0x20: ("SHIP.V00", 4),
         0x2C: ("PILOTANM.VGA", 2)}                     # (2Ch : a pilot's pod, eject.py : its 10 images)
SAME = {13: 8, 14: 10, 0x1D: 0x23, 0x1E: 0x23, 0x21: 0x23, 0x22: 0x23}
# Classes of the areas of asteroids (16h to 1Bh : OBJECTS.VGA 10h, the larger 11h) and mines (15h : Fh), loaded as the player enters
# a sector with one (mission.load_class). The asteroids' splinters (1Ch) : the images of 16h (2A89 : its record + EBh ; none : not
# drawn).
AREAS = {0x15: 0xF, 0x16: 0x10, 0x18: 0x10, 0x1A: 0x10, 0x17: 0x11, 0x19: 0x11, 0x1B: 0x11, 0x1C: 0x10}
# Fighters of the later waves (0x312fd loads them into a class when they arrive), seen in the original : their images and target
# pictures carried too (SHIPS : by file). The missions will give them.


def words(*v):
    return struct.pack(f">{len(v)}h", *v)


def longs(*v):
    return struct.pack(f">{len(v)}I", *v)


def even(b):
    return b + b"\0" * (len(b) & 1)


def runs(solid):
    """Runs of True : (start, length)."""
    d = np.diff(np.concatenate(([0], solid.astype(int), [0])))
    return [(int(a), int(z - a)) for a, z in zip(np.where(d == 1)[0], np.where(d == -1)[0])]


def windows_runs(img, height):
    """Windows : pixels skipped, length ; 0, 0 at the end."""
    out, at = b"", 0
    for a, n in runs(img[:height].ravel() < 0):
        while n:                                            # (pieces of 0x4000 at most : the outside view's one run of 40960)
            k = min(n, 0x4000)
            assert a - at < 0x4000
            out += words(a - at, k)
            a, n, at = a + k, n - k, a + k
    return out + words(0, 0)


def tiles(img, height, pal16, piece):
    """Cockpit on the lines of the windows in tiles of 16 x 8 (src/tiles.i) ; the last row, if not whole, is never opaque."""
    ROWS = TL_ROWS
    assert height <= 8 * ROWS
    opaque, mixed, where = [0] * ROWS, [0] * ROWS, [0] * (20 * ROWS)
    pixels = lambda p: b"".join(struct.pack(">H", pal16[v]) for v in p)
    for r in range((height + 7) // 8):
        for c in range(20):
            t = img[8 * r:min(height, 8 * r + 8), 16 * c:16 * c + 16]
            if not (t >= 0).any():
                continue
            if (t >= 0).all() and t.shape[0] == 8:
                opaque[r] |= 0x80000000 >> c
                where[20 * r + c] = piece(None, pixels(t.ravel())) + 1
            else:
                mixed[r] |= 0x80000000 >> c
                parts = [(y, x, n) for y in range(t.shape[0]) for x, n in runs(t[y] >= 0)]
                where[20 * r + c] = piece(None, words(len(parts) - 1) + b"".join(
                    words(640 * y + 2 * x, n) + pixels(t[y, x:x + n]) for y, x, n in parts))
    return piece(None, longs(*opaque, *mixed, *where))


def font(b):
    high = b[0] | b[1] << 8
    widths, offsets, glyphs = b[4:260], [], b""
    for c in range(256):
        at = b[0x104 + c] | b[0x204 + c] << 8
        g = b[at:at + high * widths[c]]
        offsets.append(2 + 256 + 512 + len(glyphs))
        glyphs += bytes({b[2]: 1, b[3]: 2, 0xFF: 0}.get(v, 1) for v in g)
        assert not 0x20 <= c < 0x7F or set(g) <= {b[2], b[3], 0xFF}, f"character {c} : colours"
    return words(high) + bytes(widths) + words(*offsets) + glyphs


def picture(b, n):
    """A picture of an image block for the navigation map (navmap.i nm_image) : -left, -top, width, height, the colour standing for
    transparent (one the picture does not use), the pixels."""
    img, left, top, _ = image(b, collection(b)[n])
    used = set(np.unique(img[img >= 0]).tolist())
    key = next(c for c in range(256) if c not in used)
    h, w = img.shape
    return words(-left, -top, w, h, key) + np.where(img < 0, key, img).astype(np.uint8).tobytes()


def navmap_data(piece):
    """The navigation map (navmap.i) : COCKPIT.VGA's frame (block 1) and the map's (block 2), ARROW.VGA block 0's pictures (count, offsets),
    the systems' sector files (10 offsets, 0 : none ; their texts, a 0 after)."""
    cockpit = blocks((G / "COCKPIT.VGA").read_bytes())
    piece("MAPFRAME", picture(cockpit[1][3], 0))
    piece("MAPBACK", picture(cockpit[2][3], 0))
    b = blocks((G / "ARROW.VGA").read_bytes())[0][3]
    pics = [picture(b, k) for k in range(len(collection(b)))]
    at, body = [], b""
    for p in pics:
        at.append(2 + 4 * len(pics) + len(body))
        body += even(p)
    piece("ARROW", words(len(pics)) + longs(*at) + body)
    at, body = [], b""
    for k in range(10):
        p = G / f"SECTOR.00{k}"
        at.append(40 + len(body) if p.exists() else 0)
        if p.exists():
            body += even(p.read_bytes() + b"\0")
    piece("SECTORS", longs(*at) + body)


PILOTS = 40                                                 # COMMUNIC.Snn, Tnn ; VDU.V00 block nn : the face of pilot nn


def speakers(m):
    """The pilots whose speech the flight carries : those of the ships (6E8C) and of the pilots' records (7609 + 60 k)."""
    return {m.b(0x6E8C + i) for i in range(10)} | {m.b(0x7609 + 60 * k) for k in range(16)}


def radio_data(m, piece, image_set, consts, here=None):
    """RADIO (src/radio.i) : per pilot (PILOTS x 16 bytes) : number of blocks of COMMUNIC.Snn (word, -1 : no file), of COMMUNIC.Tnn,
    set of its face (-1 : none), 0 ; offsets of its tables (longs) : speech (per block : size, offset of its bytes, 0 : not
    here) and texts (per block : size, offset). The speech of the pilots of the ships and of the pilots' records (7609 + 60 k)
    only. Then the 32 texts of COMMUNIC.YOU (offsets, longs : 0 none : vidcom.i), the static's set (RD_STATIC)."""
    if here is None:                                        # (make_flight.py : none, FLIGHT reads the speech of those here : fly.s)
        here = speakers(m)
    faces = blocks((G / "VDU.V00").read_bytes())
    head, tables = b"", []
    for p in range(PILOTS):
        row = []
        for kind in "ST":
            path = G / f"COMMUNIC.{kind}{p:02d}"
            if not path.exists():
                row.append((-1, 0))
                continue
            bl = [x[3] for x in blocks(path.read_bytes())]
            table = b"".join(longs(len(x), piece(None, x) if x and (kind == "T" or p in here) else 0) for x in bl)
            row.append((len(bl), piece(None, table) if table else 0))
        face = image_set("VDU.V00", p) if p < len(faces) and len(faces[p][3]) else -1
        head += words(row[0][0], row[1][0], face, 0) + longs(row[0][1], row[1][1])
    you = blocks((G / "COMMUNIC.YOU").read_bytes())         # the VID-COM's messages (src/vidcom.i) : 32 longs, offsets of the texts
    head += longs(*[piece(None, you[k][3].split(b"\0")[0] + b"\0") if k < len(you) and you[k][3] else 0 for k in range(32)])
    piece("RADIO", head)
    assert image_set("VDU.V00", 0x1C) == FIXED_SETS.index("static")
    consts.append(("RD_NPILOTS", PILOTS))


def pilot_data(cockpits, piece):
    """PILOT (src/death.i, fly.s de_pilot) : the 8 pictures of the pilot burning (0x37fe0 : PILOTANM.VGA block 0, its hot spot at 160,
    199, over block 3 of the cockpit's file, the rear view, on colour 248 ; the 8th on white, colour 15) : longs : offset of the base
    (320 x 200 indexes : the rear view on 248), then of each picture : words x, y, width, height of its box, its indexes (the base or
    white under it)."""
    b = cockpits[3][3]
    bg = image(b, collection(b)[0])[0]
    base = np.where(bg < 0, 248, bg).astype(np.uint8)
    pb = blocks((G / "PILOTANM.VGA").read_bytes())[0][3]
    at = []
    for k, o in enumerate(collection(pb)[:8]):
        img, hx, hy, _ = image(pb, o)
        canvas = (base if k != 7 else np.full((200, 320), 15, np.uint8)).copy()
        x0, y0 = 160 - hx, 199 - hy
        x1, y1 = max(0, x0), max(0, y0)
        x2, y2 = min(320, x0 + img.shape[1]), min(200, y0 + img.shape[0])
        part = img[y1 - y0:y2 - y0, x1 - x0:x2 - x0]
        box = canvas[y1:y2, x1:x2]
        box[part >= 0] = part[part >= 0]
        at.append(piece(None, words(x1, y1, x2 - x1, y2 - y1) + box.tobytes()))
    return longs(piece(None, base.tobytes()), *at)


ALT_STRIDE = 16                                             # (ALTSHIPS.00n's blocks at 16n on : src/mission.i ms_own_file)
MS_TABLES = ("record", "big record", "intel", "intelshp", "altint", "altships")      # (src/mission.i : MS_REC, MS_BIG, MS_INTEL...)


def record68(b, at):
    """Bytes b put at the address at of a data segment, in the 68030's order (state68's map)."""
    d = bytearray(0x10000)
    d[at:at + len(b)] = b
    return state68.convert(bytes(d))[at:at + len(b)]


def mission_files(m):
    """The ship files that the flight may need : those of the classes now (0-6), those of the sectors of the mission (their
    classes, +3F : files, +45 : types, +4B : kinds) -> {file : type (12 a fighter, 13 and more a big ship)}."""
    out = {}
    for c in range(7):
        r = f.CLASSES + f.RECORD * c
        if m.w(r + 0x14) >= 12:
            out[m.w(r + 0x16)] = m.w(r + 0x14)
    for k in range(10):
        r = 0x71DC + 101 * k
        for j in range(3):
            nn, t, kind = m.w(r + 0x3F + 2 * j), m.w(r + 0x45 + 2 * j), m.w(r + 0x4B + 2 * j)
            if 0 <= nn < 64 and t >= 12 and kind not in (5, 6, 0x3D, 0x2C) and (G / f"SHIP.V{nn:02d}").exists():
                out[nn] = t
    return out


def mission_data():
    """The files a mission reads (src/mission.i) : 5 tables of 64 longs (offsets from the start, 0 : none) : SHIP.Vnn's class
    record (block 3 of a fighter's file ; block 26h of a big ship's), INTEL.nnn, INTELSHP.nnn, ALTINT.nnn : the AI record
    (block 0, 81 bytes), 1 if a block 1, then it at 717E in the 68030's order (12 bytes), its words 8 and 10 (big-endian) ; ALTSHIPS.000's
    blocks (a class record)."""
    head, body = [[0] * 64 for _ in MS_TABLES], bytearray()

    def add(t, nn, b):
        assert nn < 64, nn
        head[t][nn] = 4 * 64 * len(MS_TABLES) + len(body)
        body.extend(b + b"\0" * (len(b) & 1))
    for p in sorted(G.glob("SHIP.V[0-9][0-9]")):
        bl = blocks(p.read_bytes())
        if len(bl) == 5:
            add(0, int(p.name[6:]), record68(bl[3][3], f.CLASSES))
        elif len(bl) > 0x26:
            add(1, int(p.name[6:]), record68(bl[0x26][3], f.CLASSES))
    for t, pattern in ((2, "INTEL.[0-9]*"), (3, "INTELSHP.[0-9]*"), (4, "ALTINT.[0-9]*")):
        for p in sorted(G.glob(pattern)):
            bl = [bytes(x[3]) for x in blocks(p.read_bytes())]
            assert len(bl[0]) == 81
            one = bl[1] if len(bl) > 1 else bytes(12)
            add(t, int(p.name.split(".")[1]), bl[0] + bytes([len(bl) > 1]) + record68(one, 0x717E)
                + struct.pack(">2H", *struct.unpack_from("<2H", one, 8)))
    for n in range(3):                                      # (a pilot's own ship : mission.own_file ; ALTSHIPS.00n : block k at 16n + k)
        for k, b in enumerate(blocks((G / f"ALTSHIPS.00{n}").read_bytes())):
            if len(b[3]):
                add(5, ALT_STRIDE * n + k, record68(bytes(b[3]), f.CLASSES))
    return b"".join(struct.pack(">64I", *h) for h in head) + bytes(body)



def loaded(m):
    """The images of LARGE, SAME are there : pointers not zero."""
    for c in set(LARGE) | {c for c in SAME if c >= 0x1D}:
        m.sl(f.CLASSES + f.RECORD * c + 0xEB, c)
    m.sl(0x45CD, 0x20)                                      # (wreck of the fighter : first record of the images of the ships)
    return m


def cockpit_data(ship, windows, pal16, outside, piece, put):
    """A cockpit (PCSHIP.Vnn, the windows of its views) : VIEWS, HITS, PILOT through put(name, bytes) -> their offsets (their parts through
    piece) ; outside : 0B25's 4 words (the outside view's window)."""
    cockpits = blocks((G / ship).read_bytes())
    views = b""

    def view(w, h, x, y):
        """The words of a view : last line of its window + 1, its centre on the screen, its top ; the 6 words of the original (0x1018d :
        B16 to B20 : width, height, centre in the window, left, top)."""
        return words(y + h, x + w // 2, y + h // 2, y), words(w, h, w >> 1, h >> 1, x, y)
    for v, (w, h, x, y) in enumerate(windows):
        height = y + h
        head, orig = view(w, h, x, y)
        b = cockpits[v][3]
        img = image(b, collection(b)[0])[0]
        assert img.shape == (200, 320) and not (img[height:] < 0).any()
        whole = piece(None, np.where(img < 0, 0, img).astype(np.uint8).tobytes())
        views += head + longs(whole, tiles(img, height, pal16, piece), piece(None, windows_runs(img, height))) + orig
    w, h, x, y = outside                                    # (the outside view, 4 : 0x1018d, mode 4 : the window of 0B25 (320 x 128 at
    assert (w, x) == (320, 0) and y % 8 == 0 and pal16[0] == 0  # 0, 24), black around it ; no cockpit)
    img = np.zeros((200, 320), int)
    img[y:y + h] = -1
    whole = piece(None, img.astype(np.uint8).tobytes())
    head, orig = view(w, h, x, y)
    views += head + longs(whole, tiles(img, y + h, pal16, piece), piece(None, windows_runs(img, y + h))) + orig
    img = np.full((200, 320), -1)                           # (the wing's view, 5 : 0x1018d(5), the whole screen (0B35) ; no cockpit : the
    head, orig = view(320, 200, 0, 0)                       #  outside view's picture, never read : all its tiles are windows)
    views += head + longs(whole, tiles(img, 200, pal16, piece), piece(None, windows_runs(img, 200))) + orig
    at = [put("VIEWS", views)]
    b = cockpits[0][3]
    front, hits = image(b, collection(b)[0])[0].ravel(), b""
    for c in range(0xF9, 0xFF):
        solid = np.concatenate(([0], (front == c).astype(int), [0]))
        rs = list(zip(np.where(np.diff(solid) == 1)[0], np.where(np.diff(solid) == -1)[0]))
        hits += struct.pack(f">{1 + 2 * len(rs)}H", len(rs), *(int(x) for a, z in rs for x in (a, z - a)))
    at.append(put("HITS", hits))
    at.append(put("PILOT", pilot_data(cockpits, piece)))
    return at


def mission_tables(m, pointed, image_set, put):
    """A mission's tables from its state and pointers (start_state.images) : OBJECTS (returned), KINDS, SHIPS, CLASSES, POINTS (through
    put), image sets through image_set(file, block)."""
    objects = bytearray(b"\xff" * f.NOBJ)
    for i in range(f.NOBJ):
        if m.w(f.TYPE + 2 * i) == 3 and str(i) in pointed:
            objects[i] = image_set(*pointed[str(i)])
    kinds = bytearray(b"\xff\0" * 48)
    for c in range(48):
        r = f.CLASSES + f.RECORD * c
        big = c < 7 and m.w(r + 0x14) == 12 and len(blocks((G / f"SHIP.V{m.w(r + 0x16):02d}").read_bytes())) != 5
        if c < 7 and (m.w(r + 0x14) >= 13 or big):         # (big ship : SHIP.Vnn, nn = word + 0x16 of its class ; a Broadsword too)
            kinds[2 * c:2 * c + 2] = bytes([image_set(f"SHIP.V{m.w(r + 0x16):02d}", None), 1])
        elif c < 7 and m.w(r + 0x14) == 12:
            kinds[2 * c] = image_set(f"SHIP.V{m.w(r + 0x16):02d}", 0)
        elif c in LARGE or f"image {SAME.get(c, c)}" in pointed:
            kinds[2 * c] = image_set(*LARGE.get(c) or pointed[f"image {SAME.get(c, c)}"])
    for c, k in AREAS.items():                              # (the areas of asteroids and mines : fields.py)
        if kinds[2 * c] == 0xFF:
            kinds[2 * c] = image_set("OBJECTS.VGA", k)
    put("KINDS", bytes(kinds))
    ships = bytearray(b"\xff" * 128)                         # per SHIP.Vnn (64) : set of its images, of its target picture ($FF : none)
    for nn, t in sorted(mission_files(m).items()):           # (a big ship : the first image of each block, no picture)
        fighter = len(blocks((G / f"SHIP.V{nn:02d}").read_bytes())) == 5   # (a fighter's file : 5 blocks ; a Broadsword's, type 12 too :
        ships[2 * nn:2 * nn + 2] = bytes([image_set(f"SHIP.V{nn:02d}", 0), image_set(f"SHIP.V{nn:02d}", 1)] if fighter  # a big ship's)
                                         else [image_set(f"SHIP.V{nn:02d}", None), 0xFF])
    put("SHIPS", bytes(ships))
    put("CLASSES", bytes(image_set(*pointed[f"class {c}"]) if f"class {c}" in pointed else 0xFF for c in range(256)))
    put("POINTS", bytes(pointed["skip"] + pointed["out"]))
    return bytes(objects)


def state_of(m):
    """The flight's state (STATE) from a model's state m, changed here : images there, expanded memory."""
    loaded(m)
    m.sw(0xA92A, 1)                                         # expanded memory and speech, as the GOG copy (DOSBox) : the
    m.sw(0xC9A8, 1)                                         #  talking pilots' faces, their voices (src/radio.i)
    m.sw(0x730, 0xFFFA)
    m.sw(0x732, 4000)
    m.sw(0x4420, -1)                                        # (no face loaded yet : the original without EMS has set 4420)
    return state68.convert(bytes(m.d))


def cockpit_entry(at, sets, flags):
    """COCKPITS's entry : the offsets of VIEWS, HITS, PILOT, the sets of VARIABLE_SETS, the flags."""
    return longs(*at) + words(*sets, flags)


def set_dir(known, count):
    """SETDIR from image_set's known : {(file, block) : set} ; count sets (an empty one : no file)."""
    out = [bytes(12) + words(-1)] * count
    for (name, which), k in known.items():
        out[k] = name.encode().ljust(12, b"\0") + words(-1 if which is None else which)
    return words(len(out)) + b"".join(out)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "start"
    start_state.use(name)
    src = start_state
    program = PROGRAMS.get(name, "fly")                     # ("mSSM", "xSSM" : a mission of the campaign, make_missions.py)
    ship, windows = src.cockpit()                   # (block of the file = view ; B16, B18, B1E, B20 of the original per view)
    pal16 = src.palette16()
    state = src.state()
    m = f.Mem(state, None)
    data, consts, at_piece = bytes(HEAD), [], {}

    def piece(name, b):
        nonlocal data
        if name:
            at_piece[name] = len(data)
        at = len(data)
        data += even(b)
        return at
    piece("STATE", state_of(m))
    piece("PAL16", struct.pack(">256H", *pal16))
    piece("TRIG", bytes(sum(scale.tables_trigo(), [])))

    at_cockpit = cockpit_data(ship, windows, pal16, [m.w(0xB25 + 2 * k) for k in range(4)], piece, piece)
    consts.append(("TL_ROWS", TL_ROWS))

    known, sets = {}, []

    def image_set(name, which):
        """Set of a block (its images), or of a whole file (the first image of each block)."""
        if (name, which) not in known:
            bl = blocks((G / name).read_bytes())
            if which is None:
                pairs = [(x[3], collection(x[3])[0]) for x in bl[:whole_blocks(name)]]
            else:
                pairs = [(bl[which][3], o) for o in collection(bl[which][3])]
            at = [piece(None, image_preparee(b, o)) for b, o in pairs]
            known[name, which] = len(sets)
            sets.append(piece(None, longs(len(at), *at)))
        return known[name, which]
    pointed = src.images()
    flags = 4 if name[0] == "x" else 0
    for k, name in enumerate(FIXED_SETS):                    # (their numbers : fly.i INS_*, RD_STATIC_SET)
        if name == "static":
            got = image_set("VDU.V00", 0x1C)
        elif name == "hand":
            got = image_set("PILOTANM.VGA", 3)
        elif name in pointed:
            got = image_set(*pointed[name])
            flags |= {"outline": 1, "arcs": 2}.get(name, 0)
        else:
            sets.append(piece(None, longs(0)))
            got = len(sets) - 1
        assert got == k, (name, got)
    for k, name in enumerate(FIXED_SETS[1:6]):
        consts.append((f"INS_{name.upper()}", k + 1))
    consts.append(("RD_STATIC_SET", FIXED_SETS.index("static")))
    consts.append(("HAND_SET", FIXED_SETS.index("hand")))
    objects = mission_tables(m, pointed, image_set, piece)
    piece("FLAMES", state68.flames(src.flame_tables()))
    b = blocks((G / "FONTS.FNT").read_bytes())[2][3]
    piece("FONT", font(b))
    consts.append(("FONT_TWO", 2 * max(b[4 + 0x30:4 + 0x3A])))
    piece("VFONT", font(blocks((G / "FONTS.FNT").read_bytes())[1][3]))       # (the message line's)
    radio_data(m, piece, image_set, consts)
    navmap_data(piece)
    piece("SETS", longs(*sets))
    piece("OBJECTS", objects)
    piece("MISSION", mission_data())
    cockpits = bytearray(COCKPIT_SIZE * 64)
    nn = int(ship[8:])
    cockpits[COCKPIT_SIZE * nn:COCKPIT_SIZE * (nn + 1)] = cockpit_entry(at_cockpit, VARIABLE_SETS, flags & 3)
    piece("COCKPITS", bytes(cockpits))
    piece("SETDIR", set_dir(known, len(sets)))
    import loop
    piece("SO2VIEWS", loop.so2_views())                     # (SO2's own views : loop.i ship_view, w_campaign 2)
    assert set(at_piece) == set(PIECES) - {"BASE", "START", "BASE1", "START1", "BASE2", "START2", "IMAGES"}     # (those : FLIGHT.DAT's only, make_flight.py)
    data = (b"WC2F" + words(VERSION, flags) + longs(*(at_piece.get(n, 0) for n in PIECES))) + data[HEAD:]
    consts += [(f"P_{n}", 4 * k) for k, n in enumerate(PIECES)]
    consts += [("P_COUNT", len(PIECES)), ("P_VERSION", VERSION)]
    consts += [(f"MP_{k}", 4 * PIECES.index(n)) for k, n in enumerate(MISSION_PIECES)] + [("MP_COUNT", len(MISSION_PIECES)),
                                                                                       ("COCKPIT_SIZE", COCKPIT_SIZE)]
    (OUTPUT / f"{program}.bin").write_bytes(data)
    (OUTPUT / f"{program}.i").write_text(f"; {program}.i - generated by tools-py/make_fly.py\n"
                                  + "".join(f"{n}\tequ\t{v}\n" for n, v in consts))
    print(f"{program}.bin : {len(data)} bytes ; image sets : " + ", ".join(f"{n}{'' if w is None else f' block {w}'}" for n, w in known))


if __name__ == "__main__":
    main()
