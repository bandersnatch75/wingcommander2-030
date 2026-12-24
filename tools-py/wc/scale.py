#!/usr/bin/env python3
# Reimplementation of the scaling, of the mirrors and of the rotation of the images of Wing
# Commander (SUPERTM.DRV, block 0, entry 0x15e9), compared pixel by pixel with the original code executed
# by supertm.py (Unicorn). Description : docs/analysis.md, "Scaling of the images".
#
# Domains checked (0 gap) : angle 0 and 180 (all flags, all scales), angle 90 and 270
# (all flags, all scales), rotation of any angle in reduction (all flags, exact clipped
# drawing included), rotation in enlargement (all flags, clipped drawings included :
# enlarged_cut.py). State kept from one call to the next included.
#
# Dispatch of the original : angle >= 180 -> angle - 180 and flags ^ 0x30 (half turn = two
# mirrors) ; flags 0x10 = horizontal mirror, 0x20 = vertical ; s < 0x100 : reduction (one pixel
# written per carry of an 8-bit accumulator), else enlargement ; s = 0x100 without angle or
# flag : direct copy (same result as the rule).
#
# Clearing (entry 1, 0x1532) : bounding box of 0x708 (box()) filled ; TM.DRV (images without
# scale of the dust and of the distant objects) : entry 6 = draw() at s = 0x100, entry 9 =
# erase_tm() (check_erasures : 0 gap).
#
# State : the rotation keeps from one call to the next a flag (cs:[0x4aa] : secondary step of the
# previous line) ; draw() takes it and returns it (state).
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from container import blocks
from images import collection, image, word
from enlarged_cut import TRACES as TRACES_CUTS

L, H = 320, 200
_ROOT = Path(__file__).resolve().parents[2]
_TABLES = None


TRIG_COS, TRIG_SIN = 0x10, 0x6A           # |cos| and |sin| in SUPERTM.DRV block 0


def tables_trigo():
    """|cos| and |sin| of the original (bytes, 255 = 1), read in the player's SUPERTM.DRV."""
    global _TABLES
    if _TABLES is None:
        c = blocks((_ROOT / "orig/gog/GAMEDAT/SUPERTM.DRV").read_bytes())[0][3]
        _TABLES = ([c[TRIG_COS + a] for a in range(360)], [c[TRIG_SIN + a] for a in range(360)])
    return _TABLES


# --- axes (angles 0 and 90) ---------------------------------------------------------------------------

def axis(p, e_front, e_back, n, s, mirror):
    """Screen intervals [a, b[ of the indices 0..n-1 of an axis at 0 degree (reduction and enlargement ;
    mirror : starts from the opposite extent, written from the bound, +1 in reduction, -1 in enlargement)."""
    E = e_back if mirror else e_front
    P = E * s
    d0, acc = p - (P >> 8), (-P) & 0xFF
    u = [((i * s + acc) >> 8, ((i + 1) * s + acc) >> 8) for i in range(n)]
    if not mirror:
        return [(d0 + a, d0 + b) for a, b in u]
    rb = d0 + ((n * s + acc) >> 8) + (1 if s < 0x100 else -1)
    return [(rb - b + 1, rb - a + 1) for a, b in u]


def axis_90_enlarged(p, E, n, s, plus1, back):
    """Axis of a quarter turn in enlargement (preparation 0x11b5 and variants : fraction not
    inverted, extent + 1 for x ; back : drawn from the bound backwards)."""
    P = (E + plus1) * s
    d0, acc = p - (P >> 8), P & 0xFF
    A = [(i * s + acc) >> 8 for i in range(n + 1)]
    if not back:
        return [(d0 + A[i], d0 + A[i + 1]) for i in range(n)]
    S = d0 + ((n * s + acc) >> 8)
    return [(S - A[i + 1], S - A[i]) for i in range(n)]


# combinations found by systematic search, checked against the original
# reduction : (x : extents (top,bottom) or (bottom,top), mirror ; y : (left,right) or reverse, mirror)
_Q_REDUC = {0x00: (0, 1, 0, 0), 0x10: (1, 1, 1, 1), 0x20: (1, 0, 1, 0), 0x30: (0, 0, 0, 1)}
# enlargement : (x : extent top/bottom, back ; y : extent left/right, back)
_Q_ENL = {0x00: (1, 1, 0, 0), 0x10: (0, 1, 0, 1), 0x20: (1, 0, 1, 0), 0x30: (0, 0, 1, 1)}


def _fill(scrn, im, px, py, clip, transpose):
    cx0, cy0, cx1, cy1 = clip
    for r in range(im.shape[0]):
        for c in range(im.shape[1]):
            v = im[r, c]
            if v < 0:
                continue
            (xa, xb), (ya, yb) = (px[r], py[c]) if transpose else (px[c], py[r])
            xa, xb, ya, yb = max(xa, cx0), min(xb, cx1 + 1), max(ya, cy0), min(yb, cy1 + 1)
            if xa < xb and ya < yb:
                scrn[ya:yb, xa:xb] = v


def _quarter_enlarged_cut(scrn, block, o, px, py, acc, s, back, clip):
    """Quarter turn in enlargement, image outside the rectangle (drawings 0x5860, downwards, and
    0x5a02, upwards) : like _fill, except that the number of pixels of a segment left after
    the clipping is tested as a signed byte (or ah,ah / jle) : at 128 and more, the segment is not
    drawn ; only the pixel cut by the arrival edge is (if there is one), with the value of the
    first pixel, from the start of the segment. Computations in the direction of the drawing (t = y or -y)."""
    cx0, cy0, cx1, cy1 = clip
    ga, ha = word(block, o + 2, True), word(block, o + 4, True)
    near, far = (-cy1, -cy0) if back else (cy0, cy1)
    for yy, xx, pix in lines(block, o):
        r, c0, n = yy + ha, xx + ga, len(pix)
        xa, xb = max(px[r][0], cx0), min(px[r][1], cx1 + 1)
        if xa >= xb:
            continue
        if back:
            st = [1 - py[c0 + j][1] for j in range(n)] + [1 - py[c0 + n - 1][0]]
        else:
            st = [py[c0 + j][0] for j in range(n)] + [py[c0 + n - 1][1]]
        y0, cl = st[0], (c0 * s + acc) & 0xFF
        if y0 > far or st[n] < near:
            continue
        k, partial = n, False
        if st[n] > far:
            k, rest = divmod(((far + 1 - y0) << 8) - cl, s)
            partial = rest != 0
        q = ((near - y0) << 8) - cl
        q = q // s if y0 < near else 0
        rest_px = (k - q) & 0xFF
        if rest_px and rest_px < 128:
            j0, j1 = q, k + (1 if partial else 0)
            for j in range(j0, j1):
                a, b = max(st[j], near), min(st[j + 1], far + 1)
                for t in range(a, b):
                    scrn[-t if back else t, xa:xb] = pix[j]
        elif partial:
            nb = ((far + 1 - st[k]) & 0xFF) or 256
            t0 = max(y0, near)
            for t in range(t0, t0 + nb):
                yv = -t if back else t
                if 0 <= yv < H:
                    scrn[yv, xa:xb] = pix[q]


# --- rotation in reduction ----------------------------------------------------------------------------

def lines(block, o):
    """Segments of the image in the order of the file : (y, x, pixels)."""
    i = o + 8
    out = []
    while True:
        key = word(block, i)
        if key == 0:
            break
        x, y = word(block, i + 2, True), word(block, i + 4, True)
        i += 6
        n = key >> 1
        if key & 1:
            px = bytearray()
            while len(px) < n:
                c = block[i]
                i += 1
                if c & 1:
                    px += bytes([block[i]]) * (c >> 1)
                    i += 1
                else:
                    px += block[i:i + (c >> 1)]
                    i += c >> 1
        else:
            px = block[i:i + n]
            i += n
        out.append((y, x, bytes(px[:n])))
    return out


# Handlers of the rotation in reduction (table cs:0x4ac) : per (quadrant, flags) :
# preparation, loop of the lines of the image (step in x, step in y, choice of the flag), direction of the
# drawing in a line (sx, sy).
#   quadrant 1 = 1..89 (0x1d55, 0x1d7f, 0x1e46, 0x1e70), 2 = 91..179 (0x3403, 0x342d, 0x3506, 0x3530)
_ROT = {
    (1, 0x00): ("9f8", (-1, +1, "cmp"), (+1, +1)),
    (1, 0x10): ("a76", (-1, +1, "cmp"), (-1, -1)),
    (1, 0x20): ("af6", (+1, -1, "anticipe"), (+1, +1)),
    (1, 0x30): ("b74", (+1, -1, "anticipe"), (-1, -1)),
    (2, 0x00): ("bf2", (-1, -1, "anticipe"), (-1, +1)),
    (2, 0x10): ("c72", (-1, -1, "anticipe"), (+1, -1)),
    (2, 0x20): ("cf0", (+1, +1, "cmp"), (-1, +1)),
    (2, 0x30): ("d6c", (+1, +1, "cmp"), (+1, -1)),
}


def _rotation_reduced(scrn, block, o, x, y, s, angle, f, clip, state, box_single=False):
    """Angle 1..89 or 91..179, s < 0x100, flags f. Drawn forwards by 8-bit accumulators,
    cos' = |cos|*s >> 8, sin' the same :
    - preparation (0x9f8 ... 0xd6c) : starting corner = hot spot +- top*sin' +- left*cos' (x),
      +- top*cos' +- left*sin' (y), products truncated one by one, signs specific to each one ; bounding
      box and rejection (state unchanged) ;
    - lines of the image : at the carry of dl += sin', x advances by rx ; at that of dh += cos', y by
      ry ; line skipped without carry ; secondary step flag (cs:[0x4aa]) : "cmp" =
      SIGNED comparison of the bytes cos' and sin' (cmp cl,ch / jl), "anticipated" = which of the next two
      carries comes first ;
    - inside a line : _line_turned (direction sx, sy).
    Box inside the clipping rectangle : direct drawing ; else clipped drawing."""
    COS, SIN = tables_trigo()
    dr, ga, ha, ba = (word(block, o + 2 * j, True) for j in range(4))
    cl, ch = (COS[angle] * s) >> 8, (SIN[angle] * s) >> 8
    T, G = ha & 0xFF, ga & 0xFF
    tch, tcl, gcl, gch = (T * ch) >> 8, (T * cl) >> 8, (G * cl) >> 8, (G * ch) >> 8
    hn, wn = (ha + ba + 1) & 0xFF, (ga + dr + 1) & 0xFF

    def ceiling(v):
        v &= 0xFFFF
        ah = v >> 8
        if v & 0xFF:
            ah = (ah + 1) & 0xFF
        return ah + 1

    def m8(a, b):
        return ((a * b) & 0xFFFF) >> 8
    hb, lb = ceiling(hn * cl + wn * ch), ceiling(hn * ch + wn * cl)
    cx0, cy0, cx1, cy1 = clip
    prep, (rx, ry, mode), (sx, sy) = _ROT[(1 if angle < 90 else 2, f)]
    if prep == "9f8":
        bx, bp = x + tch - gcl, y - tcl - gch
        g = bx - m8(hn, ch) - 1
        box = (g, bp, g + lb, bp + hb)
        reject = bp > cy1 or bp + hb < cy0 or g > cx1 or g + lb < cx0
    elif prep == "a76":
        bx, bp = x + tch + gcl, y - tcl + gch
        hh = bp - m8(wn, ch) - 1
        box = (bx - lb, hh, bx, hh + hb)
        reject = bx < cx0 or bx - lb > cx1 or hh > cy1 or hh + hb < cy0
    elif prep == "af6":
        bx, bp = x - tch - gcl, y + tcl - gch
        hh = bp - m8(hn, cl) - 1
        box = (bx, hh, bx + lb, hh + hb)
        reject = bx > cx1 or bx + lb < cx0 or hh > cy1 or hh + hb < cy0
    elif prep == "b74":
        bx, bp = x - tch + gcl, y + tcl + gch
        dd = bx + m8(hn, ch) + 1
        box = (dd - lb, bp - hb, dd, bp)
        reject = bp < cy0 or bp - hb > cy1 or dd < cx0 or dd - lb > cx1
    elif prep == "bf2":
        bx, bp = x + tch + gcl, y + tcl - gch
        hh = bp - m8(hn, cl) - 1
        box = (bx - lb, hh, bx, hh + hb)
        reject = bx < cx0 or bx - lb > cx1 or hh > cy1 or hh + hb < cy0
    elif prep == "c72":
        bx, bp = x + tch - gcl, y + tcl + gch
        dd = bx + m8(wn, cl) + 1
        box = (dd - lb, bp - hb, dd, bp)
        reject = bp < cy0 or bp - hb > cy1 or dd < cx0 or dd - lb > cx1
    elif prep == "cf0":
        bx, bp = x - tch + gcl, y - tcl - gch
        dd = bx + m8(hn, ch) + 1
        box = (dd - lb, bp, dd, bp + hb)
        reject = bp > cy1 or bp + hb < cy0 or dd < cx0 or dd - lb > cx1
    else:                                                   # d6c
        bx, bp = x - tch - gcl, y - tcl + gch
        hh = bp - m8(wn, ch) - 1
        box = (bx, hh, bx + lb, hh + hb)
        reject = bx > cx1 or bx + lb < cx0 or hh > cy1 or hh + hb < cy0
    if box_single:
        return None if reject else box
    if reject:
        return state
    cut = not (box[0] >= cx0 and box[2] <= cx1 and box[1] >= cy0 and box[3] <= cy1)
    sb = lambda v: v - 256 if v >= 128 else v
    cl_lt_ch = sb(cl) < sb(ch)
    segs = lines(block, o)
    dl = dh = 0
    r, nlig, e = -ha, ha + ba + 1, state
    while True:
        for (yy, xx, px) in segs:
            if yy == r:
                _line_turned(scrn, px, (xx + ga) & 0xFFFF, bx, bp, cl, ch, sx, sy, e, cut, clip)
        while True:                       # next line of the image
            r += 1
            nlig -= 1
            if nlig == 0:
                return e
            ax = 0
            dl += ch
            cx, dl = dl >> 8, dl & 0xFF
            step = False
            if cx:
                bx += rx
                if mode == "cmp" and not cl_lt_ch:
                    ax = 2
                dh += cl
                cy, dh = dh >> 8, dh & 0xFF
                if cy:
                    bp += ry
                    if mode == "cmp" and cl_lt_ch:
                        ax = 2
                step = True
            else:
                dh += cl
                cy, dh = dh >> 8, dh & 0xFF
                if cy:
                    bp += ry
                    if mode == "cmp" and cl_lt_ch:
                        ax = 2
                    step = True
            if not step:
                continue
            if mode == "anticipe":
                a, b = dl, dh
                while True:
                    if not cl_lt_ch:              # cl >= ch (signed) : dh first
                        b += cl
                        if b >> 8:
                            ax = 2
                            break
                        b &= 0xFF
                        a += ch
                        if a >> 8:
                            break
                        a &= 0xFF
                    else:
                        a += ch
                        if a >> 8:
                            ax = 2
                            break
                        a &= 0xFF
                        b += cl
                        if b >> 8:
                            break
                        b &= 0xFF
            break
        e = ax


def _line_turned(scrn, px, c0, bx, bp, cl, ch, sx, sy, e, cut, clip):
    """A line of the turned image, in the direction (sx, sy) : drawings 0x1f49 (+,+), 0x21e4 (-,-),
    0x2479 (-,+), 0x2713 (+,-), clipped 0x1fe3, 0x227e, 0x2515, 0x27af ; pixel routines
    (0x29a7/0x2a09, 0x2cab/0x2d0d, 0x2bb4/0x2c16, 0x2aa4/0x2b05 and their clipped versions).
    First pixel written, then one pixel per step (x : carry of dl += cos', y : of dh += sin').
    With the flag (e = 2), the previous pixel is also written at the corner of a diagonal step : step in
    x first if sy = +1, in y first if sy = -1.
    Clipping (sides : 1 left, 2 top, 4 right, 8 bottom) : entry by the starting side of each
    axis : jump of k pixels, k = ceiling((d*256 - fraction) / max(step, 1)) ; exit by the arrival
    side : counters of columns / lines left that stop the line ; with the flag,
    entry by the side of the axis that moves first : we go back over the skipped pixels to fill the
    entry corner (except at the edge : Y = top for sy = +1 ; X = left (+,-) ; X >= right (-,-))."""
    p, q = (c0 & 0xFF) * cl, (c0 & 0xFF) * ch
    X, fx, Y, fy = bx + sx * (p >> 8), p & 0xFF, bp + sy * (q >> 8), q & 0xFF
    n = len(px)
    i0 = 0
    cpt = None
    retro = False
    xd = sy == 1                                 # filling : step in x first
    if cut:
        cx0, cy0, cx1, cy1 = clip
        dra = 0

        def jump(d, f_, div):
            num = (d << 8) - f_
            return num // div + (1 if num % div else 0)
        # axis x
        if sx > 0:
            if X > cx1:
                return
            dx_ent = cx0 - X if X < cx0 else 0
        else:
            if X < cx0:
                return
            dx_ent = X - cx1 if X > cx1 else 0
        if dx_ent > 0:
            dra |= 1 if sx > 0 else 4
            k = jump(dx_ent, fx, max(cl, 1))
            i0 += k
            n -= k
            if n <= 0:
                return
            a, b = (k & 0xFF) * cl + fx, (k & 0xFF) * ch + fy
            X, fx, Y, fy = X + sx * (a >> 8), a & 0xFF, Y + sy * (b >> 8), b & 0xFF
        # axis y
        if sy > 0:
            if Y > cy1:
                return
            dy_ent = cy0 - Y if Y < cy0 else 0
        else:
            if Y < cy0:
                return
            dy_ent = Y - cy1 if Y > cy1 else 0
        if dy_ent > 0:
            k = jump(dy_ent, fy, max(ch, 1))
            i0 += k
            n -= k
            if n <= 0:
                return
            b = (k & 0xFF) * ch + fy
            Y, fy = Y + sy * (b >> 8), b & 0xFF
            a = (k & 0xFF) * cl + fx
            X, fx = X + sx * (a >> 8), a & 0xFF
            dra |= 2 if sy > 0 else 8
        # exits
        c56f = cx1 + 1 - X if sx > 0 else X + 1 - cx0
        if c56f <= 0:
            return
        end_x = X + sx * ((((n & 0xFF) * cl + fx) & 0xFFFF) >> 8)
        if (sx > 0 and end_x < cx0) or (sx < 0 and end_x > cx1):
            return
        if sx > 0 and end_x > cx1:
            dra |= 4
        if sx < 0 and end_x < cx0:
            dra |= 1
        c571 = cy1 + 1 - Y if sy > 0 else Y + 1 - cy0
        if c571 <= 0:
            return
        end_y = Y + sy * ((((n & 0xFF) * ch + fy) & 0xFFFF) >> 8)
        if (sy > 0 and end_y < cy0) or (sy < 0 and end_y > cy1):
            return
        if sy > 0 and end_y > cy1:
            dra |= 8
        if sy < 0 and end_y < cy0:
            dra |= 2
        output = dra & ((4 if sx > 0 else 1) | (8 if sy > 0 else 2))
        if e == 2:
            ent = (1 if sx > 0 else 4) if xd else 8
            if dra & ent:
                if (sx, sy) in ((1, 1), (-1, 1)):
                    retro = Y != cy0
                elif (sx, sy) == (1, -1):
                    retro = X != cx0
                else:
                    retro = X < cx1
                cpt = [c56f, c571]
            elif output:
                cpt = [c56f, c571]
        elif output:
            cpt = [c56f, c571]
    n &= 0xFF
    if n == 0:
        return
    if retro:                                    # was the entry step diagonal ?
        a, b, j = fx, fy, i0
        while True:
            j -= 1
            a -= cl
            if a < 0:
                a &= 0xFF
                b -= ch
                if b < 0:
                    if xd:
                        scrn[Y - sy, X] = px[j]
                    else:
                        scrn[Y, X - sx] = px[j]
                break
            b -= ch
            if b < 0:
                break
    scrn[Y, X] = px[i0]
    al = px[i0]
    for i in range(i0 + 1, i0 + n):
        fx += cl
        cx, fx = fx >> 8, fx & 0xFF
        if cx:
            fy += ch
            cy, fy = fy >> 8, fy & 0xFF
            if xd or e != 2:
                if cpt is not None:
                    cpt[0] -= 1
                    if cpt[0] <= 0:
                        return
                X += sx
                if cy:
                    if e == 2:
                        scrn[Y, X] = al
                    if cpt is not None:
                        cpt[1] -= 1
                        if cpt[1] <= 0:
                            return
                    Y += sy
            else:                                # step in y first
                if cy:
                    if cpt is not None:
                        cpt[1] -= 1
                        if cpt[1] <= 0:
                            return
                    Y += sy
                    scrn[Y, X] = al
                if cpt is not None:
                    cpt[0] -= 1
                    if cpt[0] <= 0:
                        return
                X += sx
            scrn[Y, X] = px[i]
            al = px[i]
        else:
            fy += ch
            cy, fy = fy >> 8, fy & 0xFF
            if cy:
                if cpt is not None:
                    cpt[1] -= 1
                    if cpt[1] <= 0:
                        return
                Y += sy
                scrn[Y, X] = px[i]
                al = px[i]
            elif e == 2:
                al = px[i]


# --- rotation in enlargement --------------------------------------------------------------------------
# s >= 0x100 with an angle (s = 0x100 included) : another algorithm (preparation 0xeb4 + 0xf43 ...
# 0x1450 ; loops 0x3ea3, 0x4023, 0x5fbf, 0x60d3 ; drawings 0x411f, 0x4298, 0x5cc1, 0x5e40) :
# cos' = |cos|*s >> 8 and sin' on 16 bits ; each line of the image moves the start by a whole number
# of steps (integer part + carry of the fraction, before or after its drawing according to the
# loop) ; inside a line, each pixel becomes a small parallelogram : horizontal segments
# (|cos| < |sin| bytes) or vertical columns upwards (else), whose length and start
# advance by the raw bytes |cos| and |sin| (step scaled). Transcription at the level of the
# registers : carries, borrows, signed jumps (jg, jle) and an inherited register value (high byte
# of x in 0x4172) included. Checked on ~440 cases (16 handlers) without clipping.
# Box outside the rectangle : clipped drawings (enlarged_cut.py), which are not "the whole drawing
# restricted to the rectangle" (entry by an edge along the line, specific stops).


def _s8(v):
    v &= 0xFF
    return v - 256 if v >= 128 else v


# (quadrant, flags) -> (preparation, loop, drawing)
ENL = {
    (1, 0x00): ("f43", "A", "41"), (1, 0x10): ("fdf", "A", "42"),
    (1, 0x20): ("107d", "B", "41"), (1, 0x30): ("1119", "B", "42"),
    (2, 0x00): ("127c", "C", "5c"), (2, 0x10): ("131a", "C", "5e"),
    (2, 0x20): ("13b6", "D", "5c"), (2, 0x30): ("1450", "D", "5e"),
}
# drawing : (sign of x, sign of y of the starting offset), segments routine (bl < bh), columns
TRACES = {"41": ((+1, +1), "4172", "41fe"), "42": ((-1, -1), "42ef", "438a"),
          "5c": ((-1, +1), "5d16", "5da4"), "5e": ((+1, -1), "5e95", "5f23")}
# "segments" routines (horizontal to the right, one screen line after the other) :
#   ah0 : 'X' (high byte of x : rest of a register) or 'f' (fraction y) ;
#   ini : (sign of the operations, counter 'ch' or 'al', stop 'jne' or 'jg', starting ch 'f' or 'al')
#   dy : next line ; dx : direction of the shift of the start (carry of dl) ; cl in loop B : +1/-1
SEG = {
    "4172": dict(ah0="X", ops=+1, cpt="ch", stop="jne", ch0="f", dy=+1, dx=+1, clB=+1),
    "42ef": dict(ah0="f", ops=-1, cpt="al", stop="jg", ch0="al", dy=-1, dx=-1, clB=-1),
    "5d16": dict(ah0="f", ops=-1, cpt="ch", stop="jg", ch0="f", dy=+1, dx=-1, clB=-1),
    "5e95": dict(ah0="f", ops=+1, cpt="ch", stop="jg", ch0="f", dy=-1, dx=+1, clB=+1),
}
# "columns" routines (vertical upwards, one column after the other) :
#   ops : sign of the initialisation operations ; stop ; dx : next column ; dyA : on the
#   carry of ch (cl += dyA, y += dyA) ; clB
COL = {
    "41fe": dict(ops=-1, stop="jne", dx=+1, dyA=+1, clB=-1),
    "438a": dict(ops=+1, stop="jg", dx=-1, dyA=-1, clB=+1),
    "5da4": dict(ops=-1, stop="jne", dx=-1, dyA=+1, clB=-1),
    "5f23": dict(ops=+1, stop="jne", dx=+1, dyA=-1, clB=+1),
}


def _rotation_enlarged(scrn, block, o, x, y, s, angle, f, clip, state, box_single=False):
    """Angle 1..89 or 91..179, s >= 0x100 : see the header of the section."""
    COS, SIN = tables_trigo()
    dr, ga, ha, ba = (word(block, o + 2 * j, True) for j in range(4))
    bl, bh = COS[angle], SIN[angle]
    Cp, Sp = ((bl * s) >> 8) & 0xFFFF, ((bh * s) >> 8) & 0xFFFF
    T, G = ha & 0xFFFF, ga & 0xFFFF
    m16 = lambda a_, b_: ((a_ * b_) >> 8) & 0xFFFF
    tS, tC, gC, gS = m16(T, Sp), m16(T, Cp), m16(G, Cp), m16(G, Sp)
    Hn, Wn = (ha + ba + 1) & 0xFFFF, (ga + dr + 1) & 0xFFFF
    plaf = lambda v: ((v + 0xFF) >> 8) & 0xFFFF
    hb, lb = plaf(Hn * Cp + Wn * Sp), plaf(Hn * Sp + Wn * Cp)
    cx0, cy0, cx1, cy1 = clip
    prep, loop, trace = ENL[(1 if angle < 90 else 2, f)]
    if prep == "f43":
        bx, bp = x + tS - gC, y - tC - gS
        g = bx - m16(Hn, Sp) - 1
        box = (g, bp, g + lb, bp + hb)
    elif prep == "fdf":
        bx, bp = x + tS + gC, y - tC + gS
        hh = bp - m16(Wn, Sp) - 1
        box = (bx - lb, hh, bx, hh + hb)
    elif prep == "107d":
        bx, bp = x - tS - gC, y + tC - gS
        hh = bp - m16(Hn, Cp) - 1
        box = (bx, hh, bx + lb, hh + hb)
    elif prep == "1119":
        bx, bp = x - tS + gC, y + tC + gS
        dd = bx + m16(Hn, Sp) + 1
        box = (dd - lb, bp - hb, dd, bp)
    elif prep == "127c":
        bx, bp = x + tS + gC, y + tC - gS
        hh = bp - m16(Hn, Cp) - 1
        box = (bx - lb, hh, bx, hh + hb)
    elif prep == "131a":
        bx, bp = x + tS - gC, y + tC + gS
        dd = bx + m16(Wn, Cp) + 1
        box = (dd - lb, bp - hb, dd, bp)
    elif prep == "13b6":
        bx, bp = x - tS + gC, y - tC - gS
        dd = bx + m16(Hn, Sp) + 1
        box = (dd - lb, bp, dd, bp + hb)
    else:                                       # 1450
        bx, bp = x - tS - gC, y - tC + gS
        hh = bp - m16(Wn, Sp) - 1
        box = (bx, hh, bx + lb, hh + hb)
    # rejection : the box is entirely outside the rectangle (same test as each preparation)
    reject = box[0] > cx1 or box[2] < cx0 or box[1] > cy1 or box[3] < cy0
    if box_single:
        return None if reject else box
    if reject:
        return state
    cut = not (box[0] >= cx0 and box[2] <= cx1 and box[1] >= cy0 and box[3] <= cy1)
    (sgx, sgy), rseg, rcol = TRACES[trace]
    segs = lines(block, o)
    p548, p54a = bx, bp
    acc_x = acc_y = 0
    r, nlig = -ha, ha + ba + 1
    before = {"A": True, "B": False, "C": bl < bh, "D": bl >= bh}[loop]
    mvx, mvy = {"A": (-1, +1), "B": (+1, -1), "C": (-1, -1), "D": (+1, +1)}[loop]
    if loop == "D" and bl >= bh:
        p54a -= 1

    plat = scrn.reshape(-1)

    def write(X, Y, v):            # linear address, like the original (x = -1 : end of the previous
        a = Y * L + X               #  line ; outside the buffer : ignored)
        if 0 <= a < L * H:
            plat[a] = v
    while True:
        a = acc_x + (Sp & 0xFF)
        xs = ((Sp >> 8) + (a >> 8)) & 0xFF
        acc_x = a & 0xFF
        b = acc_y + (Cp & 0xFF)
        ys = ((Cp >> 8) + (b >> 8)) & 0xFF
        acc_y = b & 0xFF
        if before:
            p548 += mvx * xs
            p54a += mvy * ys
        if xs or ys:
            for (yy, xx, px) in segs:
                if yy != r:
                    continue
                c0 = (xx + ga) & 0xFFFF
                u = ((c0 * s) >> 8) & 0xFFFF
                t = u * bh
                f4a7 = t & 0xFF
                Y = p54a + sgy * ((t >> 8) & 0xFFFF)
                t = u * bl
                f4a6 = t & 0xFF
                X = p548 + sgx * ((t >> 8) & 0xFFFF)
                if cut:
                    TRACES_CUTS[(trace, bl < bh)](write, clip).trace(
                        px, c0, s, bl, bh, Cp, Sp, p548, p54a, xs, ys)
                elif bl < bh:
                    _segments(write, px, X, Y, f4a6, f4a7, bl, bh, Sp, xs, ys, SEG[rseg])
                else:
                    _columns(write, px, X, Y, f4a6, f4a7, bl, bh, Cp, xs, ys, COL[rcol])
        r += 1
        nlig -= 1
        if nlig == 0:
            return state
        if not before:
            p548 += mvx * xs
            p54a += mvy * ys


def _ini(cl, ch_or_al, reg_a, reg_d, bl, bh, ops, stop, order):
    """Initialisation loop : order 'dh' (segments : dh then ah) or 'ah' (columns)."""
    cpt = ch_or_al
    a, d = reg_a, reg_d
    while True:
        if order == "dh":
            v = d + ops * bl
            d = v & 0xFF
            cl = (cl + (1 if (v >> 8) or v < 0 else 0)) & 0xFF
            v = a + ops * bh
            a = v & 0xFF
            c = 1 if (v >> 8) or v < 0 else 0
        else:
            v = a + ops * bh
            a = v & 0xFF
            cl = (cl + (1 if (v >> 8) or v < 0 else 0)) & 0xFF
            v = d + ops * bl
            d = v & 0xFF
            c = 1 if (v >> 8) or v < 0 else 0
        former = cpt
        cpt = (cpt - c) & 0xFF
        if stop == "jne":
            if cpt == 0:
                break
        else:
            if not (_s8(former) - c > 0):
                break
    return cl, cpt, a, d


def _segments(write, px, X, Y, dl, f4a7, bl, bh, Sp, xs, ys, R):
    n = len(px)
    i = 0
    f55f = f4a7
    a = f55f + (Sp & 0xFF)
    f55f = a & 0xFF
    c559 = ((Sp >> 8) + (a >> 8)) & 0xFF
    ah = ((X >> 8) & 0xFF) if R["ah0"] == "X" else f4a7
    dh = dl
    cl = xs
    cpt = ys
    if cpt:
        cl, cpt, ah, dh = _ini(cl, cpt, ah, dh, bl, bh, R["ops"], R["stop"], "dh")
    ch = f4a7 if R["ch0"] == "f" else cpt
    first = True
    while True:
        if not first or _s8(c559) > 0:
            while True:
                v_px = px[i]
                for k in range(cl):
                    write(X + k, Y, v_px)
                Y += R["dy"]
                while True:
                    v = dl + bl
                    dl = v & 0xFF
                    if v >> 8:
                        cl = (cl - R["dx"]) & 0xFF
                        X += R["dx"]
                    v = ch + bh
                    ch = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = dh + bl
                    dh = v & 0xFF
                    cl = (cl + R["clB"] * (v >> 8)) & 0xFF
                    v = ah + bh
                    ah = v & 0xFF
                    if v >> 8:
                        break
                c559 = (c559 - 1) & 0xFF
                if c559 == 0:
                    break
        first = False
        while True:
            i += 1
            a = f55f + (Sp & 0xFF)
            f55f = a & 0xFF
            chv = ((Sp >> 8) + (a >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return
            if chv != 0:
                break
        c559 = chv


def _columns(write, px, X, Y, dl, f4a7, bl, bh, Cp, xs, ys, R):
    n = len(px)
    i = 0
    f55e = dl
    a = f55e + (Cp & 0xFF)
    f55e = a & 0xFF
    c558 = ((Cp >> 8) + (a >> 8)) & 0xFF
    cl, ch = ys, xs
    ah = f4a7
    dh = dl
    if ch:
        cl, ch, ah, dh = _ini(cl, ch, ah, dh, bl, bh, R["ops"], R["stop"], "ah")
    ch = f4a7
    while True:
        if c558 != 0:
            while True:
                al = px[i]
                k, YY = cl, Y
                while True:
                    write(X, YY, al)
                    YY -= 1
                    k = (k - 1) & 0xFF
                    if not _s8(k) > 0:
                        break
                X += R["dx"]
                while True:
                    v = ch + bh
                    ch = v & 0xFF
                    if v >> 8:
                        cl = (cl + R["dyA"]) & 0xFF
                        Y += R["dyA"]
                    v = dl + bl
                    dl = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = ah + bh
                    ah = v & 0xFF
                    cl = (cl + R["clB"] * (v >> 8)) & 0xFF
                    v = dh + bl
                    dh = v & 0xFF
                    if v >> 8:
                        break
                c558 = (c558 - 1) & 0xFF
                if c558 == 0:
                    break
        while True:
            i += 1
            a = f55e + (Cp & 0xFF)
            f55e = a & 0xFF
            chv = ((Cp >> 8) + (a >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return
            if _s8(chv) > 0:
                break
        c558 = chv


# --- entry point --------------------------------------------------------------------------------------

def draw(scrn, block, index, x, y, s, angle=0, flag_bits=0, clip=(0, 0, L - 1, H - 1), state=0):
    """Like entry 0x15e9 of SUPERTM.DRV. Returns the state (flag of the rotation)."""
    o = collection(block)[index]
    dr, ga, ha, ba = (word(block, o + 2 * k, True) for k in range(4))
    a = angle + 360 if angle < 0 else angle
    if a >= 360:                         # (360 : tables of the original read beyond, cos 255, sin 0,
        a -= 360                         #  quadrant 0 : like 0 ; angle of a planet of the campaign)
    f = flag_bits & 0x30
    if a >= 180:
        a -= 180
        f ^= 0x30
    if a == 0 or a == 90:
        im = image(block, o)[0]
        if a == 0:
            px = axis(x, ga, dr, im.shape[1], s, bool(f & 0x10))
            py = axis(y, ha, ba, im.shape[0], s, bool(f & 0x20))
            _fill(scrn, im, px, py, clip, False)
        elif s < 0x100:
            ex, mx, ey, my = _Q_REDUC[f]
            A, B = (ha, ba) if ex == 0 else (ba, ha)
            C, D = (ga, dr) if ey == 0 else (dr, ga)
            px = axis(x, A, B, im.shape[0], s, bool(mx))
            py = axis(y, C, D, im.shape[1], s, bool(my))
            _fill(scrn, im, px, py, clip, True)
        else:
            ex, rx, ey, ry = _Q_ENL[f]
            px = axis_90_enlarged(x, (ha, ba)[ex], im.shape[0], s, 1, rx)
            py = axis_90_enlarged(y, (ga, dr)[ey], im.shape[1], s, 0, ry)
            cx0, cy0, cx1, cy1 = clip
            if (min(u for u, _ in px) >= cx0 and max(v for _, v in px) - 1 <= cx1 and
                    min(u for u, _ in py) >= cy0 and max(v for _, v in py) - 1 <= cy1):
                _fill(scrn, im, px, py, clip, True)
            else:
                _quarter_enlarged_cut(scrn, block, o, px, py, ((ga, dr)[ey] * s) & 0xFF, s, ry, clip)
        return state
    if s < 0x100:
        return _rotation_reduced(scrn, block, o, x, y, s, a, f, clip, state)
    return _rotation_enlarged(scrn, block, o, x, y, s, a, f, clip, state)


def box(block, index, x, y, s, angle=0, flag_bits=0, clip=(0, 0, L - 1, H - 1)):
    """Bounding box (x0, y0, x1, y1, bounds included) computed by 0x708 of SUPERTM.DRV (table
    cs:0x4ec), or None if it is outside the clipping rectangle (rejection). Angles 0 and 90 : 0x7f8,
    0x8be (reduction : 8-bit products), 0xdea, 0x11b5 (enlargement) ; rotations : the
    preparations of the drawing (_rotation_reduced, _rotation_enlarged)."""
    o = collection(block)[index]
    dr, ga, ha, ba = (word(block, o + 2 * k, True) for k in range(4))
    a = angle + 360 if angle < 0 else angle
    if a >= 360:                         # (360 : tables of the original read beyond, cos 255, sin 0,
        a -= 360                         #  quadrant 0 : like 0 ; angle of a planet of the campaign)
    f = flag_bits & 0x30
    if a >= 180:
        a -= 180
        f ^= 0x30
    if a not in (0, 90):
        r = _rotation_reduced if s < 0x100 else _rotation_enlarged
        return r(None, block, o, x, y, s, a, f, clip, 0, box_single=True)
    cx0, cy0, cx1, cy1 = clip
    W, Hh = (dr + ga + 1) & 0xFFFF, (ha + ba + 1) & 0xFFFF
    s16 = lambda v: (v & 0xFFFF) - 0x10000 if v & 0x8000 else v & 0xFFFF
    if a == 0:      # (extent x, extent y, length x, length y)
        ex, ey = (dr if f & 0x10 else ga), (ba if f & 0x20 else ha)
        lx, ly = W, Hh
    else:
        ex = {0: ba, 0x10: ha, 0x20: ba, 0x30: ha}[f]
        ey = {0: ga, 0x10: ga, 0x20: dr, 0x30: dr}[f]
        lx, ly = Hh, W
    if s < 0x100:
        def border(p, e):
            m = (e & 0xFF) * s
            return s16(p - (m >> 8)), (-m) & 0xFF

        def long_(n, fr):
            v = (n & 0xFF) * s
            ah = ((v >> 8) + (((v & 0xFF) + fr) >> 8)) & 0xFF
            return ah + 1
        x0, fx = border(x, ex)
        if x0 > cx1:
            return None
        y0, fy = border(y, ey)
        if y0 > cy1:
            return None
        if a == 0:
            x1 = s16(x0 + long_(lx, fx))
            if x1 < cx0:
                return None
            y1 = s16(y0 + long_(ly, fy))
            if y1 < cy0:
                return None
        else:       # 0x8be : y first, with the fraction of x (4a7 comes from y : see 0x940)
            y1 = s16(y0 + long_(ly, fy))
            if y1 < cy0:
                return None
            x1 = s16(x0 + long_(lx, fx))
            if x1 < cx0:
                return None
        return (x0, y0, x1, y1)
    if a == 0:      # 0xdea
        def border(p, e):
            m = (e & 0xFFFF) * s
            return s16(p - ((m >> 8) & 0xFFFF)), (-m) & 0xFF
    else:           # 0x11b5 : extent x + 1, fraction not inverted
        def border(p, e):
            m = (e & 0xFFFF) * s
            return s16(p - ((m >> 8) & 0xFFFF)), m & 0xFF
        ex += 1

    def long_(n, fr):
        return s16((((n & 0xFFFF) * s + fr) >> 8) - 1)
    x0, fx = border(x, ex)
    if x0 > cx1:
        return None
    y0, fy = border(y, ey)
    if y0 > cy1:
        return None
    n = long_(lx, fx)
    if n < 0:
        return None
    x1 = s16(x0 + n)
    if x1 < cx0:
        return None
    n = long_(ly, fy)
    if n < 0:
        return None
    y1 = s16(y0 + n)
    if y1 < cy0:
        return None
    return (x0, y0, x1, y1)


def erase(scrn, block, index, x, y, s, angle=0, flag_bits=0, clip=(0, 0, L - 1, H - 1), colour=0):
    """Like entry 0x1532 of SUPERTM.DRV : the bounding box, clipped, filled with the colour."""
    b = box(block, index, x, y, s, angle, flag_bits, clip)
    if b is None:
        return
    x0, y0, x1, y1 = b
    x0, x1 = max(x0, clip[0]), min(x1, clip[2])
    y0, y1 = max(y0, clip[1]), min(y1, clip[3])
    scrn[y0:y1 + 1, x0:x1 + 1] = colour


def erase_tm(scrn, block, index, x, y, clip=(0, 0, L - 1, H - 1), colour=0):
    """Like entry 9 of TM.DRV (0x17cc) : rectangle of the image without scale (extents of its
    header around the hot spot), clipped, filled with the colour. (The image without scale, entry 6,
    0xe86 : draw() with s = 0x100, angle 0, flags 0.)"""
    o = collection(block)[index]
    dr, ga, ha, ba = (word(block, o + 2 * k, True) for k in range(4))
    x0, y0, x1, y1 = max(x - ga, clip[0]), max(y - ha, clip[1]), min(x + dr, clip[2]), min(y + ba, clip[3])
    if x0 <= x1 and y0 <= y1:
        scrn[y0:y1 + 1, x0:x1 + 1] = colour


# --- check --------------------------------------------------------------------------------------------

DOMAINS = {   # name : (scales, angles, flags) ; "edges" : rectangle and position near an edge
    "0 degree": ((1, 1024), [0], [0]),
    "mirrors at 0 degree": ((1, 1024), [0], [0x10, 0x20, 0x30]),
    "180 degrees": ((1, 1024), [180], [0, 0x10, 0x20, 0x30]),
    "90 and 270 degrees": ((1, 1024), [90, 270], [0, 0x10, 0x20, 0x30]),
    "reduced rotation 1-89": ((1, 256), list(range(1, 90)), [0]),
    "reduced rotation 1-89, mirrors": ((2, 256), list(range(1, 90)) + list(range(181, 270)), [0, 0x10, 0x20, 0x30]),
    "reduced rotation 91-179, mirrors": ((2, 256), list(range(91, 180)) + list(range(271, 360)), [0, 0x10, 0x20, 0x30]),
    "enlarged rotation, mirrors": ((0x100, 0x1c0), [a for a in range(1, 360) if a % 90], [0, 0x10, 0x20, 0x30]),
    "all angles near the edges": ((2, 0x400), list(range(360)), [0, 0x10, 0x20, 0x30]),
}


def check(name, n=100, seed=1, cut=True):
    from supertm import Pilot
    pil = Pilot(_ROOT / "orig/gog/GAMEDAT/SUPERTM.DRV")
    G = _ROOT / "orig/gog/GAMEDAT"
    bls = []
    for f in ["SHIP.V00", "SHIP.V07", "SHIP.V18", "SHIP.V20", "OBJECTS.VGA"]:
        for _, _, _, b, _ in blocks((G / f).read_bytes()):
            # less than 256 pixels wide : the driver counts the pixels of a line on 8 bits
            if b and collection(b) and all(image(b, o)[0].shape[1] < 256 for o in collection(b)):
                bls.append(b)
    scales, angles, flag_bits = DOMAINS[name]
    rng = np.random.default_rng(seed)
    wrong = []
    outside = 0
    for k in range(n):
        b = bls[rng.integers(len(bls))]
        idx = int(rng.integers(len(collection(b))))
        s = int(rng.integers(*scales))
        a = int(angles[rng.integers(len(angles))])
        f = int(flag_bits[rng.integers(len(flag_bits))])
        e = int(rng.choice([0, 2]))
        x, y = int(rng.integers(40, 280)), int(rng.integers(30, 170))
        clip = (int(rng.integers(0, 100)), int(rng.integers(0, 60)), int(rng.integers(200, 320)),
                int(rng.integers(120, 200))) if cut and rng.random() < 0.5 else (0, 0, L - 1, H - 1)
        if "edges" in name:
            clip = (int(rng.integers(20, 150)), int(rng.integers(10, 90)), int(rng.integers(160, 300)),
                    int(rng.integers(100, 190)))
            x = int(rng.choice([clip[0], clip[2]]) + rng.integers(-40, 40))
            y = int(rng.choice([clip[1], clip[3]]) + rng.integers(-40, 40))
        ref = pil.draw(b, idx, x, y, scale=s, angle=a, flag_bits=f, clip=clip, state=e)
        me = np.full((H, L), 0xFF, np.uint8)
        try:
            e2 = draw(me, b, idx, x, y, s, a, f, clip, e)
        except NotImplementedError:
            outside += 1
            continue
        d = int((ref != me).sum())
        if d or e2 != pil.state:
            wrong.append((s, a, f, x, y, clip, d))
    print(f"{name} : {n} cases, {outside} outside the domain, {len(wrong)} with a gap" + (f" (ex. {wrong[0]})" if wrong else ""))
    return wrong


def check_erasures(n=100, seed=1):
    """erase() against SUPERTM entry 1 (0x1532), draw() (s = 0x100) and erase_tm() against
    TM.DRV entries 6 (0xe86) and 9 (0x17cc) : random draws, positions outside the view included."""
    from supertm import Pilot
    G = _ROOT / "orig/gog/GAMEDAT"
    sup, tm = Pilot(G / "SUPERTM.DRV"), Pilot(G / "TM.DRV", recall=0x2E)
    bls = [b for f in ["SHIP.V00", "SHIP.V07", "SHIP.V18", "SHIP.V20", "OBJECTS.VGA", "PLANETS.V00"]
           for _, _, _, b, _ in blocks((G / f).read_bytes())
           if b and collection(b) and all(image(b, o)[0].shape[1] < 256 for o in collection(b))]
    rng = np.random.default_rng(seed)
    wrong = [0, 0, 0]
    for k in range(n):
        b = bls[rng.integers(len(bls))]
        idx = int(rng.integers(len(collection(b))))
        s = int(rng.choice([rng.integers(1, 256), rng.integers(256, 0x600)]))
        a = int(rng.choice([0, 90, 180, 270, int(rng.integers(0, 360))]))
        f = int(rng.choice([0, 0x10, 0x20, 0x30]))
        clip = (int(rng.integers(0, 100)), int(rng.integers(0, 60)), int(rng.integers(200, 320)),
                int(rng.integers(120, 200)))
        x, y = int(rng.integers(-60, 380)), int(rng.integers(-60, 260))
        case = ((sup.draw(b, idx, x, y, scale=s, angle=a, flag_bits=f, clip=clip, bg=0, colour=7),
                lambda e: erase(e, b, idx, x, y, s, a, f, clip, 7)),
               (tm.draw(b, idx, x, y, clip=clip, bg=0, tm=0xE86),
                lambda e: draw(e, b, idx, x, y, 0x100, 0, 0, clip)),
               (tm.draw(b, idx, x, y, clip=clip, bg=0, tm=0x17CC, colour=9),
                lambda e: erase_tm(e, b, idx, x, y, clip, 9)))
        for j, (ref, me) in enumerate(case):
            e = np.zeros((H, L), np.uint8)
            me(e)
            wrong[j] += bool((ref != e).any())
    print(f"erasures and images without scale : {n} cases, gaps : SUPERTM 1 {wrong[0]}, "
          f"TM 6 {wrong[1]}, TM 9 {wrong[2]}")
    return wrong


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    for name in DOMAINS:
        check(name, n=n)
    check_erasures(n)
