#!/usr/bin/env python3
# The flight of the TrainSim as the Falcon will do it (VOL.PRG), in Python : starting state built
# from the player's WC.EXE (start_state.state_falcon), logic (ia.py, mission.py) and display
# (view.py, cockpit.py, instruments.py, wctext.py, pilots.py) on a memory of the PC (pc.MemPC) where
# the boundaries are done the Falcon's way :
# - images and fonts : handles (file | 0x100, block + 1) ; the block is read from the player's
#   copy (mission.block) and stored outside the first MB ;
# - buffer of the view : fixed segment VIEW_SEG, table of the lines in the DGROUP (like 0xdc35) ;
#   VGA screen at A000 (descriptors 9EA2, A83C : 320 x 200, table of the lines TABLE_VGA) ;
# - heap : fixed allocations (table of the views of the cockpit, save buffers) ;
# - sounds, music, texts of the communications : without effect.
# Reference of the 68030 port (same state, same inputs -> same DGROUP, same screen in index).
# Usage : world.py [OPPONENT] [TURNS] [-i FOLDER] : PNG images of the screen (OPPONENT : 0 to 3,
# or c : first mission of the campaign).
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import cockpit  # noqa: E402
import start_state  # noqa: E402
import boundaries  # noqa: E402
import ia  # noqa: E402
import instruments  # noqa: E402
import mission  # noqa: E402
import pc  # noqa: E402
import pilots as P  # noqa: E402
import radio  # noqa: E402
import wctext as T  # noqa: E402
import flight  # noqa: E402
import view  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DS = 0x1231                  # segment of the DGROUP : that of WC.EXE without relocation (far pointers of the DGROUP)
VIEW_SEG = 0x9000             # buffer of the view (232 x 81, lines of STEP_VIEW bytes)
STEP_VIEW = 320                # (like the screen : same 68030 drivers for both buffers)
TABLE_VIEW = 0xFE70           # table of the lines of the view (DGROUP, outside the near heap : the table
                             #  of the views of the Hornet takes E464-F2DC ; up to 200 lines : view 9
                             #  of the death, full screen)
TM_SEG = 0x3DD4              # driver TM.DRV (recolouring table of the characters)
TABLE_VGA = 0x830C           # table of the lines of the screen (DGROUP, 200 words)
HEAP_NEAR = 0xE464          # allocations in the DGROUP (table of the views, saves)
HEAP_FAR = 0x8000            # segments of the far buffers (saves of the cockpit)
OUT = 0x100000              # blocks of the handles, beyond the first MB
SIZE_BLOCKS = 0x800000


class World(boundaries.Falcon, pc.MemPC):
    ems = True              # features of a PC with EMS : the faces of the radio (AE0), the pilot's hands ; the
                            #  68030's ems_on (68040 / 68060 ; aff68 : EMS=0 / 1)

    def __init__(self, dgroup, tables):
        pc.MemPC.__init__(self, bytearray(OUT + SIZE_BLOCKS), DS, tables)
        self.end_blocks = OUT
        self.ram[DS * 16:DS * 16 + 0x10000] = dgroup
        self.blocks = {}                       # handle -> address in self.ram
        self.state_rot = 0
        self.dac = palette()
        self.near = HEAP_NEAR
        self.far = HEAP_FAR
        self.musics = []
        self.snd_log = []                      # sound effects (record, flags, volume, pan, id, priority)

    def map_request(self):                     # (key N : the caller plays the map, navmap.flight_*)
        self.map_pending = 1

    # --- handles --------------------------------------------------------------------------------------
    def block(self, p):
        p &= 0xFFFF0000 | 0xFFFF
        if p not in self.blocks:
            f, b = ((p >> 16) & 0xFF), (p & 0xFFFF) - 1
            d = mission.block(mission.fname(self, f), b)
            a = self.end_blocks
            assert a + len(d) + 16 <= len(self.ram), "area of the blocks full"
            self.ram[a:a + len(d)] = d
            self.blocks[p] = a
            self.end_blocks = (a + len(d) + 16 + 15) & ~15
        return self.blocks[p]

    def lin(self, p):
        if 0x100 <= (p >> 16) & 0xFFFF < 0x200:
            return self.block(p)
        return super().lin(p)

    def fb(self, p, k=0):
        return self.ram[self.lin(p) + k]

    def fw(self, p, k=0):
        a = self.lin(p) + k
        return self.ram[a] | (self.ram[a + 1] << 8)

    def raw(self, p, n):
        a = self.lin(p)
        return bytes(self.ram[a:a + n])

    def collection(self, p):
        a = self.lin(p)
        n = struct.unpack_from("<I", self.ram, a)[0]
        return bytes(self.ram[a:a + n])

    # --- boundaries -----------------------------------------------------------------------------------
    def boundary(self, off, *args):
        if off == 0x72DB:                     # loading of the block (file, block)
            return boundaries.handle(args[0], args[1])
        if off == 0x10612:                    # memory freed
            return 0
        if off == 0x3118D:
            texts_radio(self)
            return 0
        if off == 0x70C4:                     # pointer freed and set to zero
            self.sl(args[0], 0)
            return 0
        if off == 0x724C:                     # table of the views of the cockpit in the DGROUP
            d = mission.block(mission.fname(self, args[0]), args[1])
            return self.alloc_near(len(d), d)
        if off == 0x4ADF:
            return self.alloc_near(args[0])
        if off == 0x1058D:
            n = args[0] & 0xFFFF
            seg = self.far
            self.far += (n + 15) >> 4
            return seg << 16
        if off == 0xDC35:                     # buffer of the view
            desc, col = args[0], args[1]
            x0, y0, x1, y1 = (self.w(desc + 4 + 2 * k) for k in range(4))
            width = x1 - x0 + 1
            self.sw(desc, VIEW_SEG)
            self.sw(desc + 2, TABLE_VIEW)
            self.sw(desc + 0xC, 0)
            self.sw(desc + 0xE, VIEW_SEG)
            for y in range(y1 + 1):
                self.sw(TABLE_VIEW + 2 * y, STEP_VIEW * y)
                a = VIEW_SEG * 16 + STEP_VIEW * y
                self.ram[a:a + width] = bytes([col & 0xFF]) * width
            return 1
        if off == 0xE101:                     # buffer of the view freed
            self.sw(args[0], 0)
            return 0
        if off in (0xEC9D, 0xEC5F):           # mouse cursor of the original (the Falcon's : drawn apart)
            return 0
        raise ia.NotModelled("boundary 0x%x (world)" % off)

    def alloc_near(self, n, d=None):
        a = self.near
        if d is not None:
            self.d[a:a + len(d)] = d
        self.near = (a + n + 3) & ~1
        assert self.near < TABLE_VIEW, "tas near full"
        return a

    def sound(self, *args):
        """The Falcon's sound effects : handle 0 ; logged (aff68 : against the 68030's calls)."""
        if args:
            self.snd_log.append((0x8465,) + tuple(x & 0xFFFF for x in args))
        return 0

    def turn(self, inputs_):
        """Inputs of a loop turn (test_ia68.script_inputs : keyboard, peek, states, events)."""
        keyboard, peek, states, evs = inputs_
        self.file = [("keyboard", keyboard, None), ("peek", peek[0], peek)] + [
            ("state", e, None) for e in states] + [("poll", e[0], e) for e in evs]

    def read_input(self, kind):
        if kind in ("d8d", "cursor"):
            return 0, None
        if not getattr(self, "file", None) or self.file[0][0] != kind:
            raise ia.NotModelled("input %s (script)" % kind)
        _, v, ev = self.file.pop(0)
        return v, ev

    def display(self, off, *args):
        if off in SOUND_CALLS:                    # (the sound's calls : logged, aff68 against the 68030's)
            self.snd_log.append((off,) + tuple(x & 0xFFFF for x in args))
        if getattr(self, "skip", False):        # turn without a frame (VOL.PRG : catching up)
            if off == 0x24BBA:                   # instruments : what changes the state of the game
                instruments.F_24bba_logic(self, self.si_6e29)
                return 0
            if off == 0x23C9E:                   # locking (timer 6638) only
                cockpit.F_234a7(self, self.b(0xC284) & 0xFF)
                return 0
            if off in SKIPPED:
                return 0
        f = DISPLAYS.get(off)
        if f is not None:
            return f(self, *args) or 0
        return super().display(off, *args)

    def display_l(self, off, *args):
        f = DISPLAYS.get(off)
        if f is not None:
            return f(self, *args) or 0
        return super().display_l(off, *args)


SOUND_CALLS = (0x7EEB, 0x8494, 0xB4CE, 0xC9CF)          # (logged with their arguments ; and 0x8465 : sound)


def _key_left(m):
    n = getattr(m, "key_left", 0)
    if n:
        m.key_left = n - 1
        return 1 if n == 1 else 0
    return 0


def _542b(m):
    """0x542b : screen cleared (2E16), clipping of the screen lines 24 to 151 ; scene (9ED6) : the screen from
    line 24, 320 x 128."""
    import briefing
    P.tm_fill(m, 0xA83C, m.b(0x2E16) & 0xFF)
    m.sw(0x9EA8, 0x18)
    m.sw(0x9EAC, 0x97)
    for k, v in enumerate((0xA000, briefing.TABLE_SCENE, 0, 0, 319, 127, 0, 0xA000)):
        m.sw(0x9ED6 + 2 * k, v)


def _5490(m):                                # 0x5490 : scene freed, clipping of the whole screen
    m.boundary(0xE101, 0x9ED6)
    m.sw(0x9EA8, 0)
    m.sw(0x9EAC, 0xC7)


def _71f0(m, f, b, p):
    """Block b of file f read at DGROUP:p (the table of the views of the pod : words, in the order
    of the 68030 on the Falcon : m.views_capsule, for the comparison)."""
    d = mission.block(mission.fname(m, f), b)
    m.d[p:p + len(d)] = d
    m.views_capsule = (p, len(d))
    return 0


def load_texts(m, p):
    """0x3107a : the 11 radio texts of speaker p (COMMUNIC.DAT : 80 bytes per text, 11 per
    speaker), each in the far heap (its length + 1), pointers at 8ED6 + 0x2C p + 4 k ;
    a speaker already loaded : texts copied to the same place (the original frees and reallocates them)."""
    d = (mission.GAMEDAT / "COMMUNIC.DAT").read_bytes()
    for k in range(11):
        t = d[p * 0x370 + k * 0x50:][:0x50].split(b"\0")[0] + b"\0"
        a = 0x8ED6 + 0x2C * p + 4 * k
        if m.l(a) == 0:
            seg = m.far
            m.far += (len(t) + 15) >> 4
            m.sl(a, seg << 16)
        x = m.lin(m.l(a))
        m.ram[x:x + len(t)] = t


def texts_radio(m):
    """0x3118d (preparation of the mission) : radio texts of the named pilots of the 32 records (ship_class
    6EA0 - 5 : 0-7, and from 8 on : speaker - 1 and flags of the pilot 0x44dc4), then of the speakers
    13 and 12 (Kilrathi, Confederation). Faces (0x258f4) : not loaded (like the original without
    paged memory : AE0 = 0)."""
    for di in range(32):
        si = s16(m.w(0x6EA0 + 0x2A * di) - 5)
        if 0 <= si < 8:
            load_texts(m, cockpit.F_258c0(si, 0))
        if si > 8:
            load_texts(m, cockpit.F_258c0(si, 1))
            ia.F_44d2b(m, si - 9, 0x1A)                 # 0x44dc4
            ia.F_44d44(m, si - 9, 0x20)
    load_texts(m, cockpit.F_258c0(-1, 1))
    load_texts(m, cockpit.F_258c0(-1, 0))


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def palette():
    """Starting DAC : GAME.PAL (IFF ILBM : CMAP, 8 bits -> 6 bits of the VGA)."""
    d = (mission.GAMEDAT / "GAME.PAL").read_bytes()
    k = d.index(b"CMAP") + 8
    return [v >> 2 for v in d[k:k + 768]]


def init_screen(m):
    """VGA screen (set by the game at startup) : descriptor 9EA2 (A000, table of the lines, 0, 0,
    319, 199) ; driver TM.DRV at TM_SEG (its recolouring table of the characters, [7A4C]) ; text
    contexts (0x3fd1b)."""
    import container
    for y in range(200):
        m.sw(TABLE_VGA + 2 * y, 320 * y)
    for k, v in enumerate((0xA000, TABLE_VGA, 0, 0, 319, 199, 0, 0)):
        m.sw(0x9EA2 + 2 * k, v)
    tm = container.blocks((mission.GAMEDAT / "TM.DRV").read_bytes())[0][3]
    m.ram[TM_SEG * 16:TM_SEG * 16 + len(tm)] = tm
    m.sw(0x7A4C, TM_SEG)
    cockpit.F_3fd1b(m)
    cockpit.F_e3cb(m, boundaries.handle(14, 0))         # (file 14 : ARROW.VGA)


def _d820(m, *a):
    T.F_d820(m, 0x9EE6)


def _6bae(m, *a):
    cockpit.F_6bae(m, 10, 10)


def _pause(m, *a):                           # 0x109b2 of the pause (0x6c3e) : position and text
    buf = T.sprintf(m, None, cockpit.string_ds(m, 0x2E8), m.w(0x9D9C), m.w(0x9D9E))
    T.F_d83e(m, int((m.w(0xA81C) + m.w(0xA818)) / 2) - 5, m.w(0xA816))
    if m.w(0x660B) != -1:
        T.F_109b2(m, cockpit.string_ds(m, 0x2ED), m.w(0x307B) + 1, buf)
    else:
        T.F_109b2(m, cockpit.string_ds(m, 0x314), m.w(0x3079) + 1, buf)


def _83f6(m, *a):
    for x in (0x9152, 0x9154, 0x8D98, 0x8D9A):
        m.sw(x, 0)


def _get_ready(m, e):                        # (0x3b4ee : scale 0xc800 / size)
    cockpit.F_3e516(m, 0x2514, m.w(0x3BE4), m.w(0x3BE6), e)


# Turn without a frame (catching up of VOL.PRG when the drawing does not fit in the time of a turn) :
# displays that only draw, skipped ; 0x24bba and 0x23c9e reduced to what they change
# of the state of the game (World.display). Checked : 1 000 turns, 4 opponents, one frame in 2, 3 or
# 4 : state of the game identical to that of the turns all drawn.
SKIPPED = {0x8818, 0x8939, 0x6BAE, 0x23DCC, 0x53BB, 0x23DE7, 0x7A76, 0x8897}

def _7a46(m, a=None, c=None):
    """[7A46] (TM.DRV entry 5 : a DAC register) : colour c from the 3 words at a (6 bits)."""
    if a is None:
        return
    for k in range(3):
        m.dac[3 * c + k] = m.w(a + 2 * k) & 0x3F


VERSION_TEXT = 0xF8E0                    # (Ctrl V : the version's text ; the original : on its stack)


def _62cf(m):
    """0x62cf (Ctrl V) : 0x61db(9999, "WING COMMANDER VER. %s" (DGROUP:22D), [A8]) : the box of the pause
    (0x37b40(1, text)) with this text (in VERSION_TEXT), a key."""
    t = T_string(m, 0x22D).replace(b"%s", T_string(m, m.w(0xA8) & 0xFFFF)) + b"\0"
    m.d[VERSION_TEXT:VERSION_TEXT + len(t)] = t
    _62af(m, 1, VERSION_TEXT)


def T_string(m, a):
    import wctext as T
    return T.string_near(m, a)


def _62af(m, msg=1, text=0x221):
    """0x62af (P : pause ; msg 0 : Ctrl P, the wait only) : the box of 0x37b40 on the screen (frame 2E1A, inside
    2E18, "GAME PAUSED" (DGROUP:221) centred, font 1, colours 2E17 / 2E18 ; x 159 - w / 2 to 161 + w / 2, w its
    width ; lines of 1E5C : 40 to 60), a key awaited (0x6137 ; VOL.PRG : hook_pause), the screen given back
    (0x37c59). What stays : the context and the descriptor of the box (FD80, FDA0 : like the 68030 ; the
    original's window is elsewhere), the variables of the paragraph (80E2...)."""
    if not msg:
        return
    import wctext as T
    scr = bytes(self_screen(m))
    old = m.w(0x80CC)
    c, d = 0xFD80, 0xFDA0
    mission.F_74e5(m, c, 1, m.b(0x2E17) & 0xFF, m.b(0x2E18) & 0xFF)
    f = m.lin(m.l(c + 6))
    w = sum(m.ram[f + 4 + ch] for ch in T_string(m, text))
    x0, x1 = 159 - w // 2, 161 + w // 2
    y0, y1 = m.w(0x1E5E), m.w(0x1E62)
    for k in range(16):
        m.sb(d + k, m.b(0x9EA2 + k))
    for k, v in enumerate((x0, y0, x1, y1)):
        m.sw(d + 4 + 2 * k, v)
    P.tm_fill(m, d, m.b(0x2E1A) & 0xFF)
    P.tm_fill(m, d, m.b(0x2E18) & 0xFF, (x0 + 1, y0 + 1, x1 - 1, y1 - 1))
    m.sw(c, d)
    m.sw(c + 2, x0)
    m.sw(c + 4, y0 + 6)
    m.sb(c + 0x10, 2)
    T.paragraph(m, (DS << 16) | text)
    self_screen(m)[:] = scr
    m.sw(0x80CC, old)


def self_screen(m):                        # (the VGA screen : A000:0000, 64 000 bytes)
    return memoryview(m.ram)[0xA0000:0xA0000 + 64000]


def _48610(m, k):
    """0x48610 : object k on the view ? Not projected, or its box (SUPERTM entry 2) outside the clipping of A812 : 0."""
    sx = struct.unpack("<h", struct.pack("<H", m.w(ia.SCREEN_X + 2 * k) & 0xFFFF))[0]
    if sx == -0x7FFF:
        return 0
    s = P.Surface(m, 0xA812)
    b = P.scale.box(m.collection(m.l(0xC754 + 4 * k)), m.w(0xBB02 + 2 * k) & 0xFFFF, sx + m.w(0x3BE4),
                    m.w(0xAD44 + 2 * k) + m.w(0x3BE6), m.w(0xB8F6 + 2 * k) & 0xFFFF, m.w(0xBEB2 + 2 * k),
                    m.w(0xB7CA + 2 * k) & 0xFFFF, s.clip)
    return 0 if b is None else 1


DISPLAYS = {
    0x48610: _48610,
    0x62AF: _62af,
    0x62CF: _62cf,
    0x4843D: lambda m: 0,
    0x247FE: lambda m, si: __import__("instruments").F_247fe(m, si),   # (a crack of the cockpit)                     # (F12 : frozen until F9 ; VOL.PRG : hook_freeze)
    0x7A46: _7a46,
    0x3F068: lambda m, c: cockpit.F_3f068(m, c),
    0x3EA73: lambda m, v: instruments.F_3ea73(m, v),
    0x5415: lambda m: P.tm_fill(m, 0xA812, m.b(0x2E25) & 0xFF),
    0x7A5E: lambda m, *a: P.tm_fill(m, a[0] if a else 0xA812, (a[1] if a else m.b(0x2E25)) & 0xFF),
    0x8818: lambda m: view.F_8818(m),
    0x8939: lambda m: view.F_8939_pc(m),
    0x8897: lambda m: view.F_8897_pc(m),
    0x23C9E: cockpit.F_23c9e,
    0x221E2: cockpit.F_221e2,
    0xD820: _d820,
    0x6BAE: _6bae,
    0x2746: lambda m: 0,
    0xD83E: lambda m: 0,
    0x109B2: _pause,
    0x23DCC: cockpit.F_23dcc,
    0x53BB: cockpit.F_53bb,
    0x23DE7: cockpit.F_23de7,
    0x7A76: cockpit.strip_trainsim,
    0x24BBA: lambda m: instruments.F_24bba(m, m.si_6e29),
    0x3E516: _get_ready,
    0x83F6: _83f6,
    0x10612: lambda m, *a: 0,
    0x2F8EA: lambda m: 0,                     # flames of the engines : R4
    0x2FAB7: lambda m: 0,
    0x221A9: lambda m, *a: (m.sw(0xCA46, 0), m.sw(0xCA48, 0)),   # (0x221a9 (0) then (1))
    0x3C000: lambda m, n: cockpit.F_3c000(m, n),                 # (campaign : launch tube)
    0x5363: lambda m: m.boundary(0xE101, 0xA812),               # (buffer of the view freed)
    0x5386: lambda m: instruments.F_5386(m),
    # ejection : table of the views of the pod (COCKPIT.VGA, block 8) in the near heap
    0x76E1: lambda m, *a: 0,
    0x113E1: lambda m, b, f: len(mission.block(mission.fname(m, f), b)),
    0x4ADF: lambda m, n: m.boundary(0x4ADF, n),
    0x71F0: lambda m, f, b, p: _71f0(m, f, b, p),
    0x3E665: cockpit.F_3e665,                 # (pilot lost : text centred)
    # scenes of the hangar (debriefing) : buffer of the scene = the screen from line 24 (like the
    # briefing ; the original : 9ED6 off screen, copied by 0x54f8)
    0x542B: lambda m: _542b(m),
    0x54F8: lambda m: 0,
    0x5490: lambda m: _5490(m),
    0x7ADB: lambda m, *a: 0,                  # (wait : VOL.PRG)
    0x7F4F: lambda m: 0,
    0x7F2E: lambda m: 1 if m.w(0x772C) not in (0, 3) else 0,   # (a card : the piece over at once ; aff68's)
    0xEA79: lambda m, *a: 0,
    # the screens' modes (radio.py : W, T, D, G, C, N, A, the fire on a target)
    0x24C6D: lambda m, *a: radio.F_24c6d(m, *a),
    0x21AA4: lambda m, si: cockpit.F_21aa4(m, si),
    0x21BAC: lambda m, *a: cockpit.F_21bac(m, *a),
    # keys V, F8 (0x23ee1 : text of the DGROUP) and M (0x61db) of the campaign : message in the view
    0x23EE1: lambda m, off, _, col, d: cockpit.F_23ee1(m, off, m.ds, col, d),
    0x61DB: lambda m, d, fmt, *a: cockpit.F_61db(m, d, fmt, *a),
    0x106BD: lambda m, *a: 0x20000,
    0x7944: lambda m: _key_left(m),           # (a key : aff68 DEMO=n, after n checks)           # (free memory : enough -> F6 full screen 320 x 200)
}


def scrn(m):
    """VGA screen (index) and PNG image (palette of the DAC)."""
    from PIL import Image
    im = Image.frombytes("P", (320, 200), bytes(m.ram[0xA0000:0xA0000 + 64000]))
    im.putpalette(bytes(min(255, v * 4 + v // 16) for v in m.dac))
    return im


CAMPAIGN = (int(__import__("os").environ.get("SERIES", "1")),      # campaign mission played (series :
             int(__import__("os").environ.get("MISSION", "0")))     #  SERIES=s, number : MISSION=n ; Enyo 1)


def opponent(x):
    """Argument : 0 to 3 (opponent of the TrainSim), or c (campaign mission) -> None."""
    return None if x in ("c", "campaign") else int(x)


def departure(m, opp):
    """TrainSim stage (opponent 0 to 3) or campaign mission (None), up to the first turn."""
    if opp is None:
        mission.F_mission(m, *CAMPAIGN)
    else:
        mission.F_stage_trainsim(m)


def main():
    a = sys.argv[1:]
    folder = None
    if "-i" in a:
        k = a.index("-i")
        folder = Path(a[k + 1])
        folder.mkdir(parents=True, exist_ok=True)
        del a[k:k + 2]
    opp = opponent(a[0]) if a else 0
    turns = int(a[1]) if len(a) > 1 else 100
    exe = (ROOT / "orig/gog/WC.EXE").read_bytes()
    m = World(start_state.state_falcon(exe, opp), flight.Tables.from_exe(exe))
    init_screen(m)
    m.si_6e29 = m.w(0x8501) & 0xFFFF
    departure(m, opp)
    import random
    import test_ia68
    script = test_ia68.script_inputs(random.Random(1), turns)
    for t in range(turns):
        m.turn(script[t])
        r = ia.loop_turn(m)
        if folder and t % 10 == 0:
            scrn(m).resize((640, 400)).save(folder / f"turn_{t:04d}.png")
        if r:
            print("end of the flight, AE =", r)
            break
    print(f"{t + 1} turns")


if __name__ == "__main__":
    main()
