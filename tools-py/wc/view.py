#!/usr/bin/env python3
# Drawing of the objects in the view of the cockpit (docs/analysis.md, "Drawing of the objects of the flight") : sort
# (0x8818), clearing at the old place (0x8897), drawing (0x8939), on the arrays of the objects of the
# DGROUP (memory of the model : ia.Mem ; words indexed by bx = 2 i, 64 objects). The drivers : scale.py
# (SUPERTM.DRV entries 0 and 1 ; TM.DRV entries 6 and 9 : images without scale).
#
# The view : descriptor A812 (segment of the buffer, table of the lines, clipping x0, y0, x1, y1 : 232 x 81
# in the TrainSim) ; scrn = numpy array of 320 x 200 whose top left corner is that of the
# buffer (the drivers do not go out of the clipping). images(p) : "collection" block (bytes) of the
# image pointer p (long : far pointer of the PC, or handle of the Falcon). state : flag
# of the rotation of SUPERTM kept from one call to the next (cs:[0x4aa]) : returned by draw().
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scale  # noqa: E402

N_OBJ = 0x40
TAKEN = 0x3C0F            # marks of the sort (words, odd address)
LIST = 0x42E8           # objects to draw (bx), from the farthest to the nearest ; end -1
PROF = 0xB862            # depth (unsigned)
X, Y = 0xACC4, 0xAD44    # position on screen relative to the centre of the view ; X = 0x7D00 : absent
TYPE = 0xBD1A
SCL = 0xB8F6             # scale (0x100 = 1)
FLAGS = 0xB7CA            # flags (0x10, 0x20 : mirrors)
VIEW = 0xBB02             # image in the block
ANGLE = 0xBEB2
EX, EY = 0xBC0E, 0xBC8E  # place on screen of the last drawing (for the clearing)
IMG = 0xC754             # pointer of the images (longs, 4 i)
IMG_SCENERY = 0x9F46       # images of the types 2 and 4 (distant objects, dust)
BG = 0x2E25            # background colour of the view (byte)
DESC = 0xA812
CURRENT = 0x3C8F         # object being drawn
CX, CY = 0x3BE4, 0x3BE6  # centre of the view


def w(m, a):
    return m.w(a) & 0xFFFF


def cut(m):
    return tuple(m.w(DESC + 4 + 2 * k) for k in range(4))


def F_8818(m):
    """Selection sort, from the deepest to the least deep (the first one when equal) ; stop at
    depth 0 ; kept : X != 0x7D00, type != 0, and type <= 4 or scale > 4 (signed)."""
    for k in range(N_OBJ):
        m.sw(TAKEN + 2 * k, 0)
    di = LIST
    while True:
        free = [bx for bx in range(0, 2 * N_OBJ, 2) if w(m, TAKEN + bx) == 0]
        if not free:
            break
        cx, dx = free[0], w(m, PROF + free[0])
        for bx in free[1:]:
            if w(m, PROF + bx) > dx:
                cx, dx = bx, w(m, PROF + bx)
        if dx == 0:
            break
        bx = cx
        t = w(m, TYPE + bx)
        if w(m, X + bx) != 0x7D00 and t != 0 and (t <= 4 or m.w(SCL + bx) > 4):
            m.sw(di, bx)
            di += 2
        m.sw(TAKEN + bx, -1)
    m.sw(di, -1)


def objects(m):
    i = LIST
    while w(m, i) != 0xFFFF:
        yield w(m, i)
        i += 2


def F_8897(m, scrn, images):
    """Clears each object of the list at the place of its last drawing (EX, EY), background colour :
    box of SUPERTM (entry 1), or rectangle of the image without scale (types 2, 4 : TM entry 9)."""
    c, col = cut(m), m.b(BG) & 0xFF
    for bx in objects(m):
        t = w(m, TYPE + bx)
        if w(m, X + bx) == 0x7D00 or t == 0:
            continue
        if t in (2, 4):
            scale.erase_tm(scrn, images(m.l(IMG_SCENERY)), w(m, VIEW + bx), m.w(EX + bx),
                               m.w(EY + bx), c, col)
        else:
            scale.erase(scrn, images(m.l(IMG + 2 * bx)), w(m, VIEW + bx), m.w(EX + bx),
                            m.w(EY + bx), w(m, SCL + bx), m.w(ANGLE + bx), w(m, FLAGS + bx), c, col)


def F_8939(m, scrn, images, state):
    """Draws the objects of the list (from the farthest to the nearest) at the centre of the view + (X, Y),
    place kept in EX, EY ; types 2, 4 : image without scale (TM entry 6). Returns the state."""
    c = cut(m)
    for bx in objects(m):
        t = w(m, TYPE + bx)
        if t == 0:
            continue
        m.sw(CURRENT, bx)
        y = (m.w(Y + bx) + m.w(CY)) & 0xFFFF
        m.sw(EY + bx, y)
        x = (m.w(X + bx) + m.w(CX)) & 0xFFFF
        m.sw(EX + bx, x)
        x, y = m.w(EX + bx), m.w(EY + bx)
        if t in (2, 4):
            scale.draw(scrn, images(m.l(IMG_SCENERY)), w(m, VIEW + bx), x, y, 0x100, 0, 0, c)
        else:
            state = scale.draw(scrn, images(m.l(IMG + 2 * bx)), w(m, VIEW + bx), x, y,
                                    w(m, SCL + bx), m.w(ANGLE + bx), w(m, FLAGS + bx), c, state)
    return state


def erase_view(m, scrn):
    """The whole view (clipping of the descriptor) in the background colour : TM entry 11 ([0x7A5E], 0x192f),
    called at the end of a turn instead of 0x8897 when [B4] is set, and at the change of wave."""
    x0, y0, x1, y1 = cut(m)
    scrn[y0:y1 + 1, x0:x1 + 1] = m.b(BG) & 0xFF


# --- same functions on the memory of the PC (pc.MemPC, pilots.py) : for the world of the Falcon -----------
def F_8897_pc(m):
    import pilots as P
    col = m.b(BG) & 0xFF
    for bx in objects(m):
        t = w(m, TYPE + bx)
        if w(m, X + bx) == 0x7D00 or t == 0:
            continue
        if t in (2, 4):
            P.tm_erase_image(m, DESC, m.w(EX + bx), m.w(EY + bx), m.l(IMG_SCENERY), w(m, VIEW + bx), col)
        else:
            P.su_erase(m, DESC, m.w(EX + bx), m.w(EY + bx), m.l(IMG + 2 * bx), w(m, VIEW + bx),
                         m.w(ANGLE + bx), w(m, SCL + bx), w(m, FLAGS + bx), col)


def F_8939_pc(m):
    import pilots as P
    for bx in objects(m):
        t = w(m, TYPE + bx)
        if t == 0:
            continue
        m.sw(CURRENT, bx)
        m.sw(EY + bx, m.w(Y + bx) + m.w(CY))
        m.sw(EX + bx, m.w(X + bx) + m.w(CX))
        x, y = m.w(EX + bx), m.w(EY + bx)
        if t in (2, 4):
            P.tm_image(m, DESC, x, y, m.l(IMG_SCENERY), w(m, VIEW + bx))
        else:
            P.su_draw(m, DESC, x, y, m.l(IMG + 2 * bx), w(m, VIEW + bx), m.w(ANGLE + bx),
                          w(m, SCL + bx), w(m, FLAGS + bx))
