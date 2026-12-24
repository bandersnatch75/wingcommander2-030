#!/usr/bin/env python3
# The saved games (the barracks' 8 slots, 0x38943 ; the title menu's test 0x37c7e). SAVEGAME.WLD (the
# player's GAMEDAT folder, the PC's format : a game saved on the PC is loaded on the Falcon and back) :
# 8 slots of 0x33C bytes : +0 the name (0x11 bytes), +0x11 used, +0x12 the pilots' records (9912,
# 0x156 bytes), +0x168 the player's record and the campaign (C240, 0x44 : C255 mission, C256 series,
# C260 the wingmen alive, C280 points, C282 the campaign), +0x1AC the navigation points (D256, 0x190).
# The model holds the file's bytes in m.savegame (None : missing) ; the writes are recorded in
# m.save_writes (offset, bytes) : the Falcon writes them (flight_game.s). The original's boxes (window
# 0x379c0 : the screen under it kept, given back by 0x37b13) are drawn on the screen ; what the
# original keeps on its stack or in its far heap is here in the DGROUP (SLOT_TEXTS, NAME, MSG ; context
# and descriptor of the box : those of the pause, world._62af). Same conventions as barracks.py.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cockpit  # noqa: E402
import pilots as P  # noqa: E402
import trainsim  # noqa: E402
import wctext as T  # noqa: E402

SLOT, NSLOTS = 0x33C, 8
FILE_SIZE = SLOT * NSLOTS               # (0x19E0 : another size, the file is made again, 0x37d38)
USED = 0x11
PARTS = ((0x12, 0x9912, 0x156), (0x168, 0xC240, 0x44), (0x1AC, 0xD256, 0x190))   # (slot, DGROUP, n)
C282_AT = 0x168 + 0x42                   # (the campaign : 0 Vega, 1 SM1, 2 SM2)
SLOT_TEXTS = 0xF800                      # "Awaken %s." of each used slot (0x19 bytes ; the far heap)
TEXT_N = 0x19
NAME = 0xF8C8                            # the edited name (0x11 bytes ; the original : its stack)
MSG = 0xF8E0                             # the text of a box (0x40 ; the original : its stack)
BOX_CTX, BOX_DESC = 0xFD80, 0xFDA0       # (those of the pause)
WHOLE = 0xA83C                           # descriptor of the whole screen
GAME_N = 0x1EEA                          # "game %d"
AWAKEN = 0x1EFF                          # "Awaken %Fs."
LETTER_M = 0x1F18                        # "M"
FIRST = 0x1F1A                           # "Load a game first."
PROMPT = 0x1F2D                          # "Game Name: "
NOT_SAVED = 0x1F39                       # "Error: Game %s not saved."
LOADING = 0x1F60                         # "Loading Game..."
NOT_LOADED = 0x1F70                      # "Error: Game %d not loaded."
AWAKEN_ASK = 0x1FB6                      # "Awaken %s? (Y/N)"
FAULTY = 0x1FC7                          # "FAULTY DATA"
REPLACE = 0x1FD3                         # "Replace %s? (Y/N)"
TEXTS = 0x1E0C                           # (barracks.TEXTS)
EMPTY_SLOT, SAVE_TEXT = 0x1E04, 0x1E08   # far pointers : "Save this campaign  "
NAME_MAX = 0x10


def _s(m, a):
    return cockpit.string_ds(m, a)


def _cstr(b):
    return bytes(b[:b.index(0)]) if 0 in b else bytes(b)


def empty_file():
    """0x37cc8 : 8 slots "game n", not used (the rest : the original's stack ; here 0)."""
    f = bytearray(FILE_SIZE)
    for i in range(NSLOTS):
        n = b"game %d" % (i + 1)
        f[SLOT * i:SLOT * i + len(n)] = n
    return f


def open_file(m):
    """0x37d38 : SAVEGAME.WLD missing or of another size : made again (written whole)."""
    f = getattr(m, "savegame", None)
    if f is None or len(f) != FILE_SIZE:
        m.savegame = empty_file()
        _written(m, 0, bytes(m.savegame))


def _written(m, off, data):
    if not hasattr(m, "save_writes"):
        m.save_writes = []
    m.save_writes.append((off, data))


def slot(m, i):
    """0x381e3 : the slot's bytes and whether it is used (the file read, byte +0x11)."""
    f = getattr(m, "savegame", None)
    if f is None or len(f) < SLOT * (i + 1):
        return None, 0
    d = bytes(f[SLOT * i:SLOT * (i + 1)])
    return d, int(d[USED] != 0)


def has_game(m):
    """0x37c7e (title menu) : a used slot (the Secret Missions installed by a slot of their campaign,
    9A8A : not on the Falcon, they are not ported)."""
    return int(any(slot(m, i)[1] for i in range(NSLOTS)))


def slot_texts(m):
    """0x38385 : each slot used or not (-> the list) ; its two zones' texts : used, "Awaken %s." (in
    SLOT_TEXTS) and [1E08] ; empty, [1E04] twice."""
    used = []
    for i in range(NSLOTS):
        d, u = slot(m, i)
        used.append(u)
        if u:
            a = SLOT_TEXTS + TEXT_N * i
            t = (b"Awaken %s." % _cstr(d[:USED]))[:TEXT_N - 1]
            m.d[a:a + len(t) + 1] = t + b"\0"
            m.sw(TEXTS + 8 * i, a)
            m.sw(TEXTS + 8 * i + 2, m.w(EMPTY_SLOT + 2))
            m.sl(TEXTS + 8 * i + 4, m.l(SAVE_TEXT))
        else:
            m.sl(TEXTS + 8 * i, m.l(EMPTY_SLOT))
            m.sl(TEXTS + 8 * i + 4, m.l(EMPTY_SLOT))
    return used


# --- the boxes (0x379c0) -----------------------------------------------------------------------------
def _window(m, x0, y0, x1, y1):
    """0x379c0 (font 0, colours 2E17 / 2E18, frame 2E1A) : the screen under (x0, y0)-(x1, y1) kept ;
    context BOX_CTX (buffer 9772) on the descriptor BOX_DESC (the whole screen cut there), current ;
    filled with 2E18 (0x408c0), framed with 2E1A ([7A7A])."""
    c, d = BOX_CTX, BOX_DESC
    if bar_screen(m):
        s = P.Surface(m, WHOLE)
        m.box_saved = (x0, y0, x1, y1, [bytes(m.ram[s.addr(x0, y):s.addr(x0, y) + x1 - x0 + 1])
                                         for y in range(y0, y1 + 1)])
    m.d[d:d + 0x10] = m.d[WHOLE:WHOLE + 0x10]
    for k, v in enumerate((x0, y0, x1, y1)):
        m.sw(d + 4 + 2 * k, v)
    cockpit.F_74e5(m, c, 0, m.b(0x2E17) & 0xFF, m.b(0x2E18) & 0xFF)
    m.sw(c, d)
    m.sw(c + 0xC, 0x9772)
    m.sw(c + 0xE, 0x9772)
    m.sb(0x9772, 0)
    if bar_screen(m):
        P.tm_fill(m, d, m.b(0x2E1A) & 0xFF)
        P.tm_fill(m, d, m.b(0x2E18) & 0xFF, (x0 + 1, y0 + 1, x1 - 1, y1 - 1))


def _text(m, dx, dy, mode, text):
    """0x37ab9 : text at (x0 + dx, y0 + dy) of the box, alignment mode, as a paragraph ("%P")."""
    c = BOX_CTX
    T.F_d83e(m, m.w(BOX_DESC + 6) + dy, m.w(BOX_DESC + 4) + dx)
    m.sb(c + 0x10, mode)
    if bar_screen(m):
        T.F_109b2(m, text + b"%P")


def close(m):
    """0x37b13 / 0x37c59 : the screen under the box given back ; the current context of before (80CC)."""
    if bar_screen(m) and getattr(m, "box_saved", None):
        x0, y0, x1, y1, rows = m.box_saved
        s = P.Surface(m, WHOLE)
        for y, r in zip(range(y0, y1 + 1), rows):
            a = s.addr(x0, y)
            m.ram[a:a + len(r)] = r
    m.box_saved = None
    m.sw(0x80CC, m.box_ctx)


def box(m, text):
    """0x37b40(0, text) : a box at the lines of 1E5C (40 to 60), x 159 - w / 2 to 161 + w / 2 (w : the
    width of the text, font 0), the text centred at y0 + 6. (The original first opens and closes a box
    over the whole 1E5C : no pixel left.)"""
    m.box_ctx = m.w(0x80CC)
    m.d[MSG:MSG + len(text) + 1] = text + b"\0"
    cockpit.F_74e5(m, BOX_CTX, 0, m.b(0x2E17) & 0xFF, m.b(0x2E18) & 0xFF)
    w = trainsim._text_width(m, text)
    _window(m, 159 - w // 2, m.w(0x1E5E), 161 + w // 2, m.w(0x1E62))
    _text(m, 0, 6, 2, text)


def bar_screen(m):
    return hasattr(m, "ram")


def _key_yes(key):
    return key in (ord("y"), ord("Y"))


# --- 0x38943 : a slot's zone clicked -------------------------------------------------------------------
LOAD_ASK, REPLACE_ASK, NAME_EDIT, FIRST_BOX, DONE = 1, 2, 3, 4, 0


def begin(m, used, zone):
    """0x38943 until its first wait : zone (0-15) of slot zone / 2 ; used : an even zone loads (box
    "Awaken %s? (Y/N)" : LOAD_ASK), an odd zone saves over it ("Replace %s? (Y/N)" : REPLACE_ASK, after
    "Load a game first." without a game : FIRST_BOX) ; empty : saved (name_start). -> what is waited for."""
    m.save_slot = i = zone // 2
    if used[i] and zone % 2 == 0:
        d, u = slot(m, i)
        box(m, b"Awaken %s? (Y/N)" % _cstr(d[:USED]))
        return LOAD_ASK
    if used[i]:
        if m.w(0x300C) == 0:
            box(m, _s(m, FIRST))
            return FIRST_BOX
        d, u = slot(m, i)
        box(m, b"Replace %s? (Y/N)" % (_cstr(d[:USED]) if u else _s(m, FAULTY)))
        return REPLACE_ASK
    return name_start(m)


def load_answer(m, key):
    """The answer to "Awaken" (0x38856 : 'Y' -> 0x38263) : the box closed ; Y : "Loading Game...", the
    slot copied (0x38263), [300C] = 1 -> 1 (the box stays 60 ticks, then end) ; else -> 0. A game of the
    Secret Missions (C282 not 0 ; not ported) : not loaded, "Error: Game %d not loaded." (the original's
    text when the file cannot be read ; 0x616e : a key awaited, then the box closed) -> 2."""
    close(m)
    if not _key_yes(key):
        return 0
    box(m, _s(m, LOADING))
    load(m, m.save_slot)
    return 1


def load(m, i):
    """0x38263 (after its box) : the parts of slot i copied to the DGROUP ; 9D90 = 9D92 = C282 (the
    tables of the series : loaded before each mission, mission.campaign_state) ; 0x367a0 : the pointers
    of the pilots' records (98CA), C240 = 9A42, 9558 = C274, 9556 = C278 ; [300C] = 1."""
    d, u = slot(m, i)
    if not u:
        return 0
    for o, a, n in PARTS:
        m.d[a:a + n] = d[o:o + n]
    m.sw(0x9D90, m.w(0xC282))
    m.sw(0x9D92, m.w(0xC282))
    for k in range(8):
        m.sw(0x98CA + 2 * k, 0x9912 + 0x26 * k)
    m.sw(0xC240, 0x9A42)
    m.sw(0x9558, 0xC274)
    m.sw(0x9556, 0xC278)
    m.sw(0x300C, 1)
    return 1


def replace_answer(m, key):
    """The answer to "Replace" (0x388c2) : the box closed ; Y : the name (name_start) -> NAME_EDIT ;
    else DONE."""
    close(m)
    if not _key_yes(key):
        return DONE
    return name_start(m)


def name_start(m):
    """0x380b9 : without a game ([300C] = 0) "Load a game first." (FIRST_BOX) ; else the name : the
    slot's text ("Awaken X." -> X : after its first space, cut at its '.' ; [1E04] -> empty), then
    0x37f6c : the box (x0 0x28, y0 0x18, x1 x0 + (w("Game Name: ") + 16 w("M")) x 16 / 15, y1 y0 + 0x14),
    "Game Name: " at (x0 + 3, y0 + 6), the line editor (0x40e8a : 16 characters, upper case)."""
    if m.w(0x300C) == 0:
        box(m, _s(m, FIRST))
        return FIRST_BOX
    i = m.save_slot
    p = m.w(TEXTS + 8 * i) & 0xFFFF
    t = _s(m, p)
    if p == m.w(EMPTY_SLOT) & 0xFFFF or t == _s(m, m.w(EMPTY_SLOT)):
        t = b""
    if b" " in t:
        t = t[t.index(b" ") + 1:]
    if b"." in t:
        t = t[:t.index(b".")]
    t = t[:NAME_MAX]
    m.d[NAME:NAME + 0x12] = (t + bytes(0x12))[:0x12]
    m.box_ctx = m.w(0x80CC)
    cockpit.F_74e5(m, BOX_CTX, 0, m.b(0x2E17) & 0xFF, m.b(0x2E18) & 0xFF)
    w = trainsim._text_width(m, _s(m, PROMPT)) + trainsim._text_width(m, _s(m, LETTER_M)) * NAME_MAX
    x0, y0 = 0x28, 0x18
    x1 = x0 + int((ia_m16(w << 4)) / 15)
    _window(m, x0, y0, x1, y0 + 0x14)
    _text(m, 3, 6, 0, _s(m, PROMPT))
    return NAME_EDIT


def ia_m16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def name_keys(m, keys):
    """The line editor until Enter (-> 1 : the box closed, the slot written : save) or Escape (-> 0 :
    closed)."""
    ok = trainsim.edit(m, NAME, NAME_MAX, 1, keys)
    close(m)
    if ok:
        return save(m)
    return 0


def save(m):
    """0x380b9 (after the name) : the slot (name, used, the parts of the DGROUP) written (0x37efd : at
    slot x 0x33C) -> 1 ; failed : "Error: Game %s not saved." -> 0 (a box : the key awaited, closed)."""
    i = m.save_slot
    d = bytearray(SLOT)
    n = _cstr(bytes(m.d[NAME:NAME + 0x11]))
    d[:len(n)] = n
    d[USED] = 1
    for o, a, k in PARTS:
        d[o:o + k] = m.d[a:a + k]
    m.savegame[SLOT * i:SLOT * (i + 1)] = d
    _written(m, SLOT * i, bytes(d))
    return 1


def save_failed(m):
    box(m, b"Error: Game %s not saved." % _cstr(bytes(m.d[NAME:NAME + 0x11])))
