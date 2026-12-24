#!/usr/bin/env python3
# The bar (0x36a71):
# background (file 5 block 0), Shotglass and the two pilots of the mission at their tables (file 5
# blocks 0xB and pilot + 3), animated by scripts of bytes, stars behind the window; status line (the
# text of the zone under the mouse); a click, Enter or Space on a zone: 0-2 a conversation (talk), 3
# the killboard, 4 the door (barracks), 5 the TrainSim. The original draws into a buffer off the screen (9ED6, 0xdc35) and copies pieces of it;
# here the scene is the screen itself (same drawings, same clips: same pixels). Same conventions as
# mission.py (Mem: DGROUP little-endian; boundaries: m.display). Without a screen (bench), drawing
# is skipped.
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import briefing  # noqa: E402
import cockpit  # noqa: E402
import funeral  # noqa: E402
import ia  # noqa: E402
import images  # noqa: E402
import mission  # noqa: E402
import pilots as P  # noqa: E402
import wctext as T  # noqa: E402

BAR_FILE = 5            # BAR.VGA: block 0 background (and the seats 1-3), 0xB Shotglass, pilot + 3
SCENE = 0x9ED6
SCREEN = 0x9EA2
WINDOW = 0x9D46         # the stars behind the window: the scene cut to (54, 35)-(146, 72)
ZONES = 0x1B52          # 6 entries of 10 bytes: value, x0, y0, x1, y1; end -1
PLACES = 0x1B42         # (x, y) of Shotglass and the two pilots
SCRIPTS = 0x1B28        # script of each pilot, then Shotglass's 9-12 (bytes: image; 0xFF: end)
STATUS_CTX = 0x9900     # status line: its text context, on the screen (desc 98B8)
STATUS_DESC = 0x98B8
TALK1, TALK2 = 0x1C35, 0x1C4C            # "Talk to %s." of the two pilots
TEXTS = 0x1B9E          # text of each zone (far pointers; [1B98], [1B9A], [1B9C] for 0-2)
DEFAULT_TEXT = 0x17BA   # far pointer: " "
CLIP_A, CLIP_B = 0xFD40, 0xFD50          # (the original: descriptors on its stack)
KILLBOARD, DOOR, TRAINSIM = 3, 4, 5
ORDER = 0x1BBC          # the killboard's order: 9 pilots (8: the player), sorted each time
KB_CTX = 0xFC00         # (the original: its text context on the stack)
TALK_PARTS = (4, 8, 6)  # BRIEFING.000 part of the replies of Shotglass, pilot 1, pilot 2 (0x35f33)


def _has_screen(m):
    return hasattr(m, "ram")


def _rect(m, image, idx, x, y):
    """0xd306: rectangle of the image around (x, y) -> (x0, y0, x1, y1)."""
    b = m.collection(image)
    o = images.collection(b)[idx]
    right, left, top, bottom = (images.word(b, o + 2 * j, True) for j in range(4))
    return (x - left, y - top, x + right, y + bottom)


def _union(a, b):                        # 0xd3cc
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _clip(m, d, r):
    m.d[d:d + 0x10] = m.d[SCENE:SCENE + 0x10]
    for k, v in enumerate(r):
        m.sw(d + 4 + 2 * k, v)


def _image(m, d, x, y, img, i):
    if _has_screen(m):
        P.tm_image(m, d, x, y, img, i)


class Bar:
    pass


def pilots(m):
    """The two pilots at the bar for the mission (CAMP.000 block 2: 8 bytes a series, 2 a mission;
    0xFF: none)."""
    b = mission.block("CAMP.000", 2)
    o = (mission._s8(m.b(0xC256)) - 1) * 8 + mission._s8(m.b(0xC255)) * 2
    return [mission._s8(b[o]), mission._s8(b[o + 1])]


def start(m):
    """0x36a71 until its loop: music 0x1E; Shotglass's first idle gesture drawn (0xae23(3) + 9: a
    local, used by nothing); zones 0-2 off the screen (0x190, 0x191), Shotglass (block 0xB) and its
    zone; each pilot present and alive (C260): his images (block + 3), zone, "Talk to <callsign>.",
    else no text; seats (image 1-3 of the background: pilot 2, 1, both); scene = the whole screen;
    stars behind the window (0x3af36(9D46, -1, 6)); scripts (Shotglass 1A97, pilots [1B28 + 2 p]);
    status line (context 9900, font 0, 2E17 / FF, zones 1B52, texts 1B9E); background (block 0);
    mouse at (160, 100). -> the bar's state."""
    s = Bar()
    m.display(0x3F764, 0x1E)
    m.display(0x7EEB, 0x1E, 2, 1)
    s.idle0 = ia.F_ae23(m, 3, 0) + 9
    s.img = [0, 0, 0]
    for k, a in enumerate((0x1B54, 0x1B5E, 0x1B68)):
        for j, v in enumerate((0x190, 0x190, 0x191, 0x191)):
            m.sw(a + 2 * j, v)
    s.img[0] = m.display_l(0x72DB, BAR_FILE, 0xB, 0)
    _set_zone(m, 0, s.img[0], 0)
    s.pilot = pilots(m)
    for k in (1, 2):
        p = s.pilot[k - 1]
        if p == -1:
            continue
        buf = m.w(0x1B98 + 2 * k) & 0xFFFF
        if m.w(0xC260 + 2 * p) == 0:
            s.img[k] = m.display_l(0x72DB, BAR_FILE, p + 3, 0)
            _set_zone(m, k, s.img[k], 0)
            name = (m.w(0x98CA + 2 * p) & 0xFFFF) + 0xE
            text = b"Talk to %s." % bytes(m.d[name:m.d.index(0, name)])
            m.d[buf:buf + len(text) + 1] = text + b"\0"
        else:
            m.sb(buf, 0)
    s.seats = 0
    if s.img[2]:
        s.seats = 1
    if s.img[1]:
        s.seats = 2
    if s.img[1] and s.img[2]:
        s.seats = 3
    for k, v in enumerate((0xA000, m.w(SCREEN + 2), 0, 0, 0x13F, 0xC7, 0, 0xA000)):
        m.sw(SCENE + 2 * k, v)
    m.d[SCENE:SCENE + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    _desc_full(m, SCENE)
    m.d[STATUS_DESC:STATUS_DESC + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    m.display(0x3EEDA, 0)
    _clip(m, WINDOW, (0x36, 0x23, 0x92, 0x48))
    funeral.stars_init(m, WINDOW, -1, 6)
    s.script = [0x1A97, m.w(SCRIPTS + 2 * s.pilot[0]) & 0xFFFF, m.w(SCRIPTS + 2 * s.pilot[1]) & 0xFFFF]
    for k in range(3):                           # (texts of zones 0-2: [1B98 + 2 k], the data segment)
        m.sw(TEXTS + 4 * k, m.w(0x1B98 + 2 * k))
    m.sw(0x98F8, ZONES)
    m.sw(0x98FA, TEXTS)
    m.sw(0x98FC, m.w(DEFAULT_TEXT))
    m.sw(0x9900, STATUS_DESC)
    m.sw(0x990C, 0xA8A6)
    m.sw(0x990E, 0xA8A6)
    m.sb(0x9910, 2)
    m.sb(0xA8A6, 0)
    cockpit.F_74e5(m, STATUS_CTX, 0, m.b(0x2E17) & 0xFF, 0xFF)
    m.sw(0x98F6, 0)
    s.background = m.display_l(0x72DB, BAR_FILE, 0, 0)
    for a, v in ((0x84A4, 0xA0), (0x84A6, 0x64), (0x84EE, 0xA0), (0x84F0, 0x64)):
        m.sw(a, v)
    s.pilots_rect = None                         # (pieces redrawn each step: pilots, Shotglass)
    for k in (2, 1):
        if s.img[k]:
            r = _rect(m, s.img[k], m.b(s.script[k]) & 0xFF, m.w(PLACES + 4 * k), m.w(PLACES + 4 * k + 2))
            s.pilots_rect = r if s.pilots_rect is None else _union(s.pilots_rect, r)
    s.shotglass_rect = _rect(m, s.img[0], m.b(s.script[0]) & 0xFF, m.w(PLACES), m.w(PLACES + 2))
    s.first = True
    s.kb_time = 0
    return s


def _desc_full(m, d):
    for k, v in enumerate((0, 0, 0x13F, 0xC7)):
        m.sw(d + 4 + 2 * k, v)


def _set_zone(m, k, img, idx):
    """Zone k = the rectangle of the image at its place (0xd306)."""
    x0, y0, x1, y1 = _rect(m, img, idx, m.w(PLACES + 4 * k), m.w(PLACES + 4 * k + 2))
    e = ZONES + 10 * k + 2
    for j, v in enumerate((x0, y0, x1, y1)):
        m.sw(e + 2 * j, v)


def step(m, s):
    """A step of the animation (every 9 ticks of 60 Hz): first, the background and the seats; the
    pilots' part redrawn (background) ; each character: its script's next image (Shotglass: stars,
    background over the window and him, his image; a pilot: image 0, then his image); script ended:
    Shotglass, a gesture drawn (9 + 0xae23(3), 11 -> 10 one time in 4... : 0xae23(3)), a pilot his
    own again ; then the status line (the background's strip y 0xBB-0xC7, the text centred at y
    0xBC)."""
    if s.first:
        _image(m, SCENE, 0, 0, s.background, 0)
        if s.seats:
            _image(m, SCENE, 0x9E, 0x80, s.background, s.seats)
    if s.pilots_rect is not None:
        _clip(m, CLIP_A, s.pilots_rect)
        _image(m, CLIP_A, 0, 0, s.background, 0)
    for k in range(3):
        if not s.img[k]:
            continue
        if m.b(s.script[k]) & 0xFF == 0xFF:
            if k == 0:
                r = ia.F_ae23(m, 3, 0) + 9
                if r == 0xB and ia.F_ae23(m, 3, 0):
                    r -= 1
            else:
                r = s.pilot[k - 1]
            s.script[k] = m.w(SCRIPTS + 2 * r) & 0xFFFF
        x, y = m.w(PLACES + 4 * k), m.w(PLACES + 4 * k + 2)
        f = m.b(s.script[k]) & 0xFF
        s.script[k] += 1
        if k:
            _clip(m, CLIP_A, s.pilots_rect)
            _image(m, CLIP_A, x, y, s.img[k], 0)
            _image(m, CLIP_A, x, y, s.img[k], f)
        else:
            u = _union((0x36, 0x23, 0x92, 0x48), s.shotglass_rect)
            if _has_screen(m):
                funeral.stars(m)
            _clip(m, CLIP_B, u)
            _image(m, CLIP_B, 0, 0, s.background, 0)
            _image(m, CLIP_B, x, y, s.img[0], f)
    s.first = False
    status(m, s)


def status(m, s):
    """0x36875: the background's strip of the status line, the text of the zone under the mouse
    (0x7038: [98FC], else " ") centred at y 0xBC (context 9900, "%X%Y%s%P")."""
    _clip(m, CLIP_A, (0, 0xBB, 0x13F, 0xC7))
    _image(m, CLIP_A, 0, 0, s.background, 0)
    k = zone_at(m, m.w(0x84EE), m.w(0x84F0))
    t = m.w(TEXTS + 4 * k) & 0xFFFF if k >= 0 else 0
    if not t:
        t = m.w(DEFAULT_TEXT) & 0xFFFF
    s.cursor = m.w(ZONES + 10 * k) if k >= 0 else 0
    m.d[0x9772:0x9772 + 0x40] = (bytes(m.d[t:m.d.index(0, t) + 1]) + bytes(0x40))[:0x40]
    T.F_d820(m, STATUS_CTX)
    if _has_screen(m):
        T.F_109b2(m, cockpit.string_ds(m, 0x1C18), 0, 0xBC, 0x9772)
    else:
        m.display(0x109B2, 0x1C18, 0, 0xBC, 0x9772)


def zone_at(m, x, y):
    """The last zone holding (x, y) (0x7038 goes through all; 0xd4f6: bounds included), or -1."""
    k, found = 0, -1
    while m.w(ZONES + 10 * k) != -1:
        e = ZONES + 10 * k + 2
        if m.w(e) <= x <= m.w(e + 4) and m.w(e + 2) <= y <= m.w(e + 6):
            found = k
        k += 1
    return found


def click(m, s, x, y):
    """A click, Enter or Space at (x, y) (0x3693e: the first zone holding it) -> KILLBOARD, DOOR,
    TRAINSIM, 0-2 (a conversation: Shotglass, a pilot, if there), or None."""
    k = 0
    while m.w(ZONES + 10 * k) != -1:
        e = ZONES + 10 * k + 2
        if m.w(e) <= x <= m.w(e + 4) and m.w(e + 2) <= y <= m.w(e + 6):
            if k in (KILLBOARD, DOOR, TRAINSIM) or k < 3 and s.img[k]:
                return k
            return None
        k += 1
    return None


def _record(p):                          # a pilot's record (9912 + 0x26 p ; 8: the player, 9A42)
    return 0x9912 + 0x26 * p


def _kb_value(m, p):                     # kills x 1000 + 1 - sorties (the order's key)
    r = _record(p)
    return 1000 * m.w(r + 0x22) + 1 - m.w(r + 0x20)


def killboard(m, s):
    """0x375d5 if the double click's delay ([84C0] ticks of [84B4]) has passed since the last one
    (else False): the order sorted (kills, then sorties: each pilot swapped with any later one of a
    greater key) ; 1BB8 = the long at [9558] ; RECROOM.VGA block 2 drawn on the screen (A83C) ; a text
    context (font 3, colours 2E17 / FF, paragraph 2): "CARRIER - TIGER'S CLAW" centred at y 0xA,
    "PILOT" (0x3C, 0x18), "SORTIES KILLS" (0xB9, 0x18) ; each pilot from y 0x2E by 0x10: rank and
    name in capitals at x 0xA ; sorties at 0xE6 and kills at 0x118, or "KIA" (a dead wingman: C260) ;
    font released, context back. (Then a key: 0x79fe ; killboard_end.) -> True."""
    if ia.s32(m.l(0x84B4) - s.kb_time) <= ia.s32(m.l(0x84C0)):
        return False
    for i in range(9):
        for j in range(i, 9):
            a, b = m.w(ORDER + 2 * j), m.w(ORDER + 2 * i)
            if _kb_value(m, a) > _kb_value(m, b):
                m.sw(ORDER + 2 * j, b)
                m.sw(ORDER + 2 * i, a)
    q = m.w(0x9558) & 0xFFFF
    m.sw(0x1BB8, m.w(q))
    m.sw(0x1BBA, m.w(q + 2))
    img = m.display_l(0x72DB, BAR_FILE, 2, 0)
    ctx0 = m.w(0x80CC)
    m.sw(KB_CTX, 0xA83C)
    cockpit.F_74e5(m, KB_CTX, 3, m.b(0x2E17) & 0xFF, 0xFF)
    m.sw(KB_CTX + 0xC, 0xA8A6)
    if _has_screen(m):
        P.tm_image(m, 0xA83C, 0, 0, img, 0)
    m.sb(KB_CTX + 0x10, 2)
    T.F_d820(m, KB_CTX)
    out = T.F_109b2 if _has_screen(m) else (lambda m_, f, *a: m_.display(0x109B2, f, *a))
    put = T.F_10990 if _has_screen(m) else (lambda m_, f, *a: m_.display(0x10990, f, *a))
    out(m, cockpit.string_ds(m, 0x1CB4), 0, 0xA)
    put(m, cockpit.string_ds(m, 0x1CD1), 0x3C, 0x18)
    put(m, cockpit.string_ds(m, 0x1CDB), 0xB9, 0x18)
    y = 0x2E
    for k in range(9):
        p = m.w(ORDER + 2 * k)
        r = _record(p)
        name = T.string_near(m, r).upper()
        rank = m.w(0x17BE + 2 * m.w(r + 0x1E)) & 0xFFFF
        put(m, cockpit.string_ds(m, 0x1CED), 0xA, y, rank, name)
        if p == 8 or m.w(0xC260 + 2 * p) == 0:
            put(m, cockpit.string_ds(m, 0x1CF7), 0xE6, y, m.w(r + 0x20), 0x118, m.w(r + 0x22))
        else:
            put(m, cockpit.string_ds(m, 0x1D02), 0xE6, y, 0x1D0E)
        y += 0x10
    m.display(0x7550, 3)
    m.display(0x10612, img)
    m.sw(0x80CC, ctx0)
    return True


def killboard_end(m, s):
    """After the key: the bar's scene filled with 2E16 (the screen here), the time kept ; the next
    step redraws everything."""
    if _has_screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    s.kb_time = m.l(0x84B4) & 0xFFFFFFFF
    s.first = True


def talk_start(m, s, k):
    """Before the conversation k (0x37301): the stars' images (0x3ef82) and the background released;
    scene: the screen from line 24 (Falcon; the original: its buffer 9ED6 cut at y 0x7F, copied at
    y 0x18 : 0x542b's), screen filled with 2E16; subtitles (0x54aa); RECROOM.VGA block 1 (the
    backgrounds of the close-ups) in [988C]; 0x34b2e mode 2 ([9770]). -> the replies (BRIEFING.000
    block 4 series + mission, part TALK_PARTS[k])."""
    mission.F_3ef82(m)
    m.display(0x10612, s.background)
    m.display(0x542B)
    mission.F_54aa(m)
    m.sl(0x988C, m.display_l(0x72DB, BAR_FILE, 1, 0))
    m.sw(0x9770, 2)
    return briefing.replies(mission._s8(m.b(0xC256)), mission._s8(m.b(0xC255)), TALK_PARTS[k])


def talk_end(m, s):
    """After the replies: 0x34b2e's end (subtitle cleared, face images released ; stars' images
    released if the close-ups had stars: 165F) ; the bar back (0x3738e): [988C] released, whole
    screen, the window and its stars (6, to the left), background, screen filled with 2E16; the
    next step redraws everything."""
    funeral.eulogy_end(m)
    if m.w(0x165F) == 1:
        mission.F_3ef82(m)
        m.sw(0x165F, 0)
    m.boundary(0x70C4, 0x988C, 0)
    m.sl(0x988C, 0)
    m.sw(0x9EA8, 0)
    m.sw(0x9EAC, 0xC7)
    m.d[SCENE:SCENE + 0x10] = m.d[SCREEN:SCREEN + 0x10]
    _desc_full(m, SCENE)
    _clip(m, WINDOW, (0x36, 0x23, 0x92, 0x48))
    m.display(0x3EEDA, 0)
    funeral.stars_init(m, WINDOW, -1, 6)
    s.background = m.display_l(0x72DB, BAR_FILE, 0, 0)
    if _has_screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    s.first = True


def talk(m, s, k):
    """The conversation k, step by step (briefing.play: IMAGE or STEP)."""
    reps = talk_start(m, s, k)
    prev = None
    for j in briefing.cont(m, reps):
        yield from briefing.play(m, reps[j], prev)
        prev = briefing.scene_played(reps[j], prev)
    talk_end(m, s)


def finish(m, s):
    """End: images released, the stars' images (0x3ef82), font, screen filled with 2E16, music."""
    m.display(0x10612, s.img[0])
    m.display(0x10612, s.img[1])
    m.display(0x10612, s.img[2])
    mission.F_3ef82(m)
    m.display(0x10612, s.background)
    m.display(0x7550, 0)
    if _has_screen(m):
        P.tm_fill(m, SCREEN, m.b(0x2E16) & 0xFF)
    m.display(0x7F11)
    m.display(0x3F7B4, 0x1E)
