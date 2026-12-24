#!/usr/bin/env python3
# Entries of the graphics drivers (TM.DRV, SUPERTM.DRV, block 0 : VGA) used by the display of the
# flight, on the memory of the PC (pc.MemPC) : each function takes the descriptor of the buffer (address in
# the DGROUP) and the original's arguments. Image pointers : longs seg:off. Entry k of
# TM.DRV = word k + 1 of its table ; table of the pointers of WC.EXE : [0x7A4A] = entry 6, + 4 per
# entry (docs/analysis.md). Checked against the original code : scale.check_erasures, and
# check_pc.py (in the bench).
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scale  # noqa: E402
from collections import Counter  # noqa: E402
from pc import Surface  # noqa: E402

COUNT = Counter()          # calls of each entry (coverage of the checks)


def _count(f):
    def g(*a, **k):
        COUNT[f.__name__] += 1
        return f(*a, **k)
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


def _canvas(m, desc, clip=None):
    s = Surface(m, desc, clip)
    t, restore = s.canvas()
    return s, t, restore


# --- SUPERTM.DRV ----------------------------------------------------------------------------------
def su_draw(m, desc, x, y, img, index, angle, scl, flags):
    """Entry 0 (0x15e9) : image scaled and turned ; m.state_rot : cs:[0x4aa]."""
    if (img >> 16) & 0xFFFF == 0:       # (null segment : no image, like TM.DRV)
        return
    s, t, restore = _canvas(m, desc)
    m.state_rot = scale.draw(t, m.collection(img), index & 0xFFFF, x, y, scl & 0xFFFF, angle,
                                  flags & 0xFFFF, s.clip, getattr(m, "state_rot", 0))
    restore()


def su_erase(m, desc, x, y, img, index, angle, scl, flags, colour):
    """Entry 1 (0x1532) : bounding box of the drawing filled with the colour."""
    if (img >> 16) & 0xFFFF == 0:
        return
    s, t, restore = _canvas(m, desc)
    scale.erase(t, m.collection(img), index & 0xFFFF, x, y, scl & 0xFFFF, angle, flags & 0xFFFF,
                    s.clip, colour & 0xFF)
    restore()


def su_copy(m, src, dst, entry):
    """Entry 3 (0x7454) : copies the view (descriptor src) to the screen (dst) by segments : entry of
    the table of the views of the cockpit (entry + 4 : origin x, + 6 : origin y of the view on the screen ; then
    (x, y, length) in screen coordinates, end -1)."""
    a, b = Surface(m, src), Surface(m, dst)
    ox, oy = m.w(entry + 4), m.w(entry + 6)
    k = entry + 8
    while m.w(k) & 0xFFFF != 0xFFFF:
        x, y, n = m.w(k), m.w(k + 2), m.w(k + 4) & 0xFFFF
        o = a.addr(x - ox, y - oy)
        d = b.addr(x, y)
        m.ram[d:d + n] = m.ram[o:o + n]
        k += 6


# --- TM.DRV ---------------------------------------------------------------------------------------
def tm_image(m, desc, x, y, img, index, clip=None):
    """Entry 6 (0xe86) : image without scale (same rule as SUPERTM at scale 1) ; null segment
    pointer (block not loaded) : nothing."""
    if (img >> 16) & 0xFFFF == 0:
        return
    from images import collection
    if (index & 0xFFFF) >= len(collection(m.collection(img))):
        return                           # (image beyond the block: nothing, as image_addr, pilots.i)
    s, t, restore = _canvas(m, desc, clip)
    scale.draw(t, m.collection(img), index & 0xFFFF, x, y, 0x100, 0, 0, s.clip)
    restore()


def tm_erase_image(m, desc, x, y, img, index, colour):
    """Entry 9 (0x17cc) : rectangle of the extents of the image, clipped, filled with the colour."""
    s, t, restore = _canvas(m, desc)
    scale.erase_tm(t, m.collection(img), index & 0xFFFF, x, y, s.clip, colour & 0xFF)
    restore()


_NOISE = [0]                             # (state of su_noise's generator : like the 68030's noise_state)


def su_noise(m, desc, n, colour):
    """[7A9E] (SUPERTM entry 5 ; a damaged screen) : the clipping filled n times with noise : the colour where a
    bit is 1, else 0. The original reads its bits in the PC's BIOS ROM (segment F000) : not reproducible ; here
    bit 16 of a generator s = s x 0x41C64E6D + 0x3039 (32 bits), the same in the 68030 (cockpit.i su_noise)."""
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    for _ in range(n):
        for y in range(y0, y1 + 1):
            a = s.addr(x0, y)
            for x in range(x1 - x0 + 1):
                _NOISE[0] = (_NOISE[0] * 0x41C64E6D + 0x3039) & 0xFFFFFFFF
                m.ram[a + x] = colour & 0xFF if (_NOISE[0] >> 16) & 1 else 0


def tm_fill(m, desc, colour, clip=None):
    """Entry 11 (0x192f) : the whole clipping filled with the colour."""
    s = Surface(m, desc, clip)
    x0, y0, x1, y1 = s.clip
    for y in range(y0, y1 + 1):
        a = s.addr(x0, y)
        m.ram[a:a + x1 - x0 + 1] = bytes([colour & 0xFF]) * (x1 - x0 + 1)


def tm_copy(m, src, dst):
    """Entry 10 ([7A5A]) : the clipping of src copied into dst from the origin of its
    clipping (dst + 4, + 6 ; full screen view : y = 24, scene of the briefing), clipped to dst."""
    a, b = Surface(m, src), Surface(m, dst)
    sx0, sy0, sx1, sy1 = a.clip
    dx0, dy0, dx1, dy1 = b.clip
    n = min(sx1 - sx0, dx1 - dx0) + 1
    for y in range(sy1 - sy0 + 1):
        if dy0 + y > dy1:
            break
        o, d = a.addr(sx0, sy0 + y), b.addr(dx0, dy0 + y)
        m.ram[d:d + n] = m.ram[o:o + n]


def tm_read_point(m, desc, x, y):
    """Entry 13 (0x37b4) : 0xFF00 + colour of the point, or 0xFFFF outside the clipping."""
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    if y0 <= y <= y1 and x0 <= x <= x1:
        return 0xFF00 | m.ram[s.addr(x, y)]
    return 0xFFFF


def tm_point(m, desc, x, y, colour):
    """Entry 12 (0x3762) : a point, if it is inside the clipping."""
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    if y0 <= y <= y1 and x0 <= x <= x1:
        m.ram[s.addr(x, y)] = colour & 0xFF


def tm_rectangle(m, desc, xa, ya, xb, yb, colour):
    """Entry 17 (0x37f2) : filled rectangle ; x clipped (nothing if xa > x1 or xb < x0) ; lines ya to
    yb (only one, ya, if yb < ya), skipped above y0, stop below y1."""
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    if xa > x1 or xb < x0:
        return
    xa, xb = max(xa, x0), min(xb, x1)
    n = ((xb - xa + 1) & 0xFFFF)
    y, k = ya, yb - ya
    while True:
        if y > y1:
            break
        if y >= y0:
            a = s.addr(xa, y)
            m.ram[a:a + n] = bytes([colour & 0xFF]) * n
        y += 1
        k -= 1
        if k < 0:
            break


def su_box(m, desc, x, y, img, index, angle, scl, flags, rect):
    """Entry 2 (0x14ec) : bounding box of the drawing (0x708, not clipped) stored in rect (4 words :
    x0, y0, x1, y1) ; 0 if it is outside the clipping (rect unchanged)."""
    s = Surface(m, desc)
    b = scale.box(m.collection(img), index & 0xFFFF, x, y, scl & 0xFFFF, angle, flags & 0xFFFF,
                      s.clip)
    if b is None:
        return 0
    for k, v in enumerate(b):
        m.sw(rect + 2 * k, v)
    return 1


def _rect_image(m, s, x, y, img, index):
    """Rectangle of the image without scale clipped (like 0x14a0 / 0x1636 / 0x17cc) : (x0, y0 of
    the image, xs, ys, width and height copied, width of the image) or None."""
    from images import collection, word
    block = m.collection(img)
    oi = collection(block)[index & 0xFFFF]
    dr, ga, ha, ba = (word(block, oi + 2 * k, True) for k in range(4))
    x0c, y0c, x1c, y1c = s.clip
    W, Hh = (dr + ga + 1) & 0xFFFF, (ba + ha + 1) & 0xFFFF
    w_, h_ = W, Hh
    x0 = x - ga
    if x0 > x1c:
        return None
    xs = x0
    if x0c - x0 >= 0:
        w_ -= x0c - x0
        xs = x0c
    y0 = y - ha
    if y0 > y1c:
        return None
    ys = y0
    if y0c - y0 >= 0:
        h_ -= y0c - y0
        ys = y0c
    if x + dr < x0c:
        return None
    if x + dr - x1c > 0:
        w_ -= x + dr - x1c
    if y + ba < y0c:
        return None
    if y + ba - y1c > 0:
        h_ -= y + ba - y1c
    return x0, y0, xs, ys, w_, h_, W


def tm_save(m, desc, bufp, x, y, img, index, put_back=False):
    """Entry 7 (0x14a0) : the rectangle of the image (without scale, clipped) copied from the screen into the
    buffer bufp (far pointer ; lines of the width of the image) ; entry 8 (0x1636,
    restore) : the reverse."""
    buf, bufseg = bufp & 0xFFFF, (bufp >> 16) & 0xFFFF
    s = Surface(m, desc)
    r = _rect_image(m, s, x, y, img, index)
    if r is None:
        return
    x0, y0, xs, ys, w_, h_, W = r
    t = bufseg * 16 + ((((ys - y0) * W) & 0xFFFF) + (xs - x0) + buf & 0xFFFF)
    for k in range(h_ & 0xFFFF or 0x10000):
        e = s.addr(xs, ys + k)
        if put_back:
            m.ram[e:e + w_] = m.ram[t:t + w_]
        else:
            m.ram[t:t + w_] = m.ram[e:e + w_]
        t += W


def tm_restore(m, desc, bufp, x, y, img, index):
    tm_save(m, desc, bufp, x, y, img, index, put_back=True)


def _s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def tm_frame(m, desc, xa, ya, xb, yb, colour):
    """Entry 18 (0x3896) : outline of a rectangle (top and bottom lines clipped in x, sides
    between both) ; y compared doubled (16 bits, like the original)."""
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    c = colour & 0xFF
    if xa > x1 or xb < x0:
        return
    xs, xe = max(xa, x0), min(xb, x1)
    if _s16(2 * ya) > _s16(2 * y1) or _s16(2 * yb) < _s16(2 * y0):
        return
    top, bottom = ya, yb
    if _s16(2 * ya) >= _s16(2 * y0):
        a = s.addr(xs, ya)
        m.ram[a:a + xe - xs + 1] = bytes([c]) * (xe - xs + 1)
        top = ya + 1
    else:
        top = y0
    if _s16(2 * yb) <= _s16(2 * y1):
        a = s.addr(xs, yb)
        m.ram[a:a + xe - xs + 1] = bytes([c]) * (xe - xs + 1)
        bottom = yb - 1
    else:
        bottom = y1
    if xa >= x0:
        if top > bottom:
            return
        for y in range(top, bottom + 1):
            m.ram[s.addr(xa, y)] = c
    if xb <= x1:
        for y in range(top, bottom + 1):
            m.ram[s.addr(xb, y)] = c


def _line_clipped(m, s, xa, ya, xb, yb, c):
    """TM.DRV 0x3ce7 : an oblique segment crossing the clipping (ya < yb) : steep (dy > dx : 0x3cf5) or
    shallow (0x3eaa) ; the part before the clipping skipped by 16-bit products and divisions (the
    accumulator of Bresenham carried on), then the steps counted to the clipping's edge."""
    X0, Y0, X1, Y1 = s.clip
    sgn = _s16(xa - xb)
    dxa, dy = abs(sgn), (yb - ya) & 0xFFFF
    inc = -1 if sgn > 0 else 1

    def plot(x, y):
        m.ram[s.addr(x, y)] = c
    if dxa < dy:                                  # steep : one point per line
        cnt, cx, bx = dxa, dy, dy >> 1
        b0, x, y = bx, xa, ya
        if y < Y0:
            a = Y0 - y
            cx = _s16(cx - a)
            if cx < 0:
                return
            q, r = divmod(a * dxa, dy)
            x = _s16(x + inc * q)
            cnt = _s16(cnt - q)
            bx = bx + r
            if bx >= dy:
                bx -= dy
                x += inc
                cnt -= 1
            y = Y0
            if (sgn > 0 and x < X0) or (sgn <= 0 and x > X1):
                return
        d = _s16(x - X1) if sgn >= 0 else _s16(X0 - x)
        if d > 0:
            a = (_s16(xa - X1) if sgn >= 0 else _s16(X0 - xa)) & 0xFFFF
            bx, cx, y = b0, dy, ya
            q, r = divmod(a * dy, dxa)
            di = q + (1 if r + bx >= dy else 0)
            r2 = (di * dxa + bx) % dy
            q2, bx = divmod(r2, dxa)
            di -= q2
            cx = _s16(cx - di)
            if cx < 0:
                return
            y += di
            if y > Y1:
                return
            x = X0 if sgn < 0 else X1
        if xb < X0:
            lim = _s16(xb - X0) + cnt
        elif xb > X1:
            lim = _s16(X1 - xb) + cnt
        else:
            lim = cnt
        if yb > Y1:
            cx -= yb - Y1
        while True:
            plot(x, y)
            cx -= 1
            if cx < 0:
                return
            y += 1
            bx += dxa
            if bx >= dy:
                lim -= 1
                if lim < 0:
                    return
                bx -= dy
                x += inc
    cx, bx = dxa, dxa >> 1                        # shallow : one point per column
    b0, x, y = bx, xa, ya
    a = _s16(x - X1) if sgn >= 0 else _s16(X0 - x)
    if a > 0:
        cx = _s16(cx - a)
        if cx < 0:
            return
        q, r = divmod(a * dy, dxa)
        y += q
        bx += r
        if bx >= dxa:
            bx -= dxa
            y += 1
        if y > Y1:
            return
        x = X1 if sgn > 0 else X0
    if y < Y0:
        x, y, bx, cx = xa, ya, b0, dxa
        a = Y0 - y
        q, r = divmod(a * dxa, dy)
        si = q + (1 if r + bx >= dxa else 0)
        r2 = (si * dy + bx) % dxa
        q2, bx = divmod(r2, dy)
        si -= q2
        cx = _s16(cx - si)
        if cx < 0:
            return
        x = _s16(x + inc * si)
        if (sgn > 0 and x < X0) or (sgn <= 0 and x > X1):
            return
        y = Y0
    if X0 - xb > 0:
        cx -= X0 - xb
    if xb - X1 > 0:
        cx -= xb - X1
    while True:
        plot(x, y)
        cx -= 1
        if cx < 0:
            return
        x += inc
        bx += dy
        if bx >= dxa:
            bx -= dxa
            y += 1
            if y > Y1:
                return


def tm_line(m, desc, xa, ya, xb, yb, colour):
    """Entry 14 (0x3a12) : segment ; horizontal and vertical clipped ; oblique entirely inside the
    clipping : Bresenham steps of the original (0x3c32) ; oblique to clip : _line_clipped (0x3ce7)."""
    import ia
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    c = colour & 0xFF
    if ya >= yb:
        xa, xb, ya, yb = xb, xa, yb, ya
    if _s16(2 * ya) > _s16(2 * y1) or _s16(2 * yb) < _s16(2 * y0):
        return
    mi, ma = min(xa, xb), max(xa, xb)
    if mi > x1 or ma < x0:
        return
    if ya == yb:
        mi, ma = max(mi, x0), min(ma, x1)
        a = s.addr(mi, ya)
        m.ram[a:a + ma - mi + 1] = bytes([c]) * (ma - mi + 1)
        return
    if xa == xb:
        if xa < x0 or xa > x1:
            return
        for y in range(max(ya, y0), min(yb, y1) + 1):
            m.ram[s.addr(xa, y)] = c
        return
    e6a = _s16(xa - xb)
    dx, dy = abs(e6a), (yb - ya) & 0xFFFF
    if not (x0 <= xa <= x1 and x0 <= xb <= x1 and yb <= y1 and ya >= y0):
        _line_clipped(m, s, xa, ya, xb, yb, c)
        return
    step = -1 if e6a > 0 else 1
    x, y = xa, ya
    if dx < dy:
        n, acc = dy, dy >> 1
        while True:
            m.ram[s.addr(x, y)] = c
            n -= 1
            if n < 0:
                return
            y += 1
            acc += dx
            if acc >= dy:
                acc -= dy
                x += step
    else:
        n, acc = dx, dx >> 1
        while True:
            m.ram[s.addr(x, y)] = c
            n -= 1
            if n < 0:
                return
            x += step
            acc += dy
            if acc >= dx:
                acc -= dx
                y += 1


def _l32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def tm_ellipse(m, desc, xc, yc, rx, ry, colour):
    """Entry 19 (0x401d) : outline of an ellipse (midpoint, two regions, computations on 32 bits) :
    at each step, the 4 symmetric points, each if it is inside the clipping ; zero radius : segment
    (xc - rx, yc - ry) - (xc + rx, yc + ry) (entry 14)."""
    if rx == 0 or ry == 0:
        tm_line(m, desc, xc - rx, yc - ry, xc + rx, yc + ry, colour)
        return
    s = Surface(m, desc)
    x0, y0, x1, y1 = s.clip
    c = colour & 0xFF
    a2, b2 = _l32(rx * rx), _l32(ry * ry)
    a2x2, b2x2 = _l32(2 * a2), _l32(2 * b2)
    dx, dy = 0, ry
    px, py = 0, _l32(a2x2 * ry)
    p = _l32((a2 >> 2) + b2 - _l32(a2 * ry))
    bx = ry

    def four():
        for x in (xc + dx, xc - dx):
            if not x0 <= x <= x1:
                continue
            for y in (yc + dy, yc - dy):
                if y0 <= y <= y1:
                    m.ram[s.addr(x, y)] = c
    while _l32(px - py) < 0:                     # region 1
        four()
        if p >= 0:
            dy -= 1
            bx -= 1
            py = _l32(py - a2x2)
            p = _l32(p - py)
        dx += 1
        px = _l32(px + b2x2)
        p = _l32(p + px + b2)
    t = _l32(a2 - b2)                            # region 2
    t = _l32(t + (t >> 1) - px - py)
    p = _l32(p + (t >> 1))
    while True:
        four()
        if p < 0:
            dx += 1
            px = _l32(px + b2x2)
            p = _l32(p + px)
        dy -= 1
        py = _l32(py - a2x2)
        p = _l32(p - _l32(py - a2))
        bx -= 1
        if bx < 0:
            return


for _n in [n for n in list(globals()) if n.startswith(("su_", "tm_"))]:
    globals()[_n] = _count(globals()[_n])
