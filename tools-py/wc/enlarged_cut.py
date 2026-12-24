# Rotation in enlargement clipped to the rectangle (SUPERTM.DRV, block 0) : Python model of the 8
# clipped drawings (4 families of heads x segments / columns), at the level of the registers of
# the original : carries, borrows, signed jumps, byte counters. Used by scale.py when the
# box of the turned image overflows the clipping rectangle ; checked against the original (supertm.py).
#
# Families (common head, then segments routine if |cos| < |sin| bytes, columns else) :
#   41 : 0x4424 + 0x4514 / 0x4877 (x and y advance)     42 : 0x4c0e + 0x4cfa / 0x5038 (x and y go back)
#   5c : 0x61f0 + 0x62e1 / 0x65d2 (x goes back, y advances)  5e : 0x696c + 0x69e2 / 0x6db7
# A clipped routine enters by an edge (jump of a whole number of steps along the line, then
# of the pixels of the image it covers), draws in phases (entry edge, middle, exit edge) and
# takes back the unclipped routine of scale.py when no edge is to be feared any more (dra & 9 or
# dra & 6 zero according to the direction). Names : cs:[0x5xx] of the original (c559 : pixels left of the current
# pixel, c56f / c571 : room left in x / y, dra : edges crossed 1 left 2 top 4 right
# 8 bottom, x565 / y567 : steps skipped at the entry).


def s8(v):
    v &= 0xFF
    return v - 256 if v >= 128 else v


def chr_(v):
    """carry (addition) or borrow (subtraction) of an 8-bit operation"""
    return 1 if (v >> 8) or v < 0 else 0

class Seg41D:
    """0x4424 (common head) + 0x4514 (segments routine, clipped)."""

    def __init__(s, write, clip):
        s.write, s.clip = write, clip

    def trace(s, px, c0, sc, bl, bh, Cp, Sp, p548, p54a, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        u = ((c0 * sc) >> 8) & 0xFFFF
        t = u * bh
        f4a7 = t & 0xFF
        a = f4a7 + (Sp & 0xFF)
        c559 = ((Sp >> 8) + (a >> 8)) & 0xFF
        f55f = a & 0xFF
        Y = p54a + ((t >> 8) & 0xFFFF)
        Y0 = Y                                   # di (y before the jumps)
        t2 = u * bl
        f4a6 = t2 & 0xFF
        f55e = f4a6
        X = p548 + ((t2 >> 8) & 0xFFFF)
        X0 = X                                   # bp
        y567 = 0
        dra = 0
        if X > cx1:
            return
        d = Y - cy0
        if d < 0:                                # entry by the top : jump along the line
            d = -d
            num = (d << 8) - f4a7
            k = num // bh + (1 if num % bh else 0)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            y567 += (v >> 8) & 0xFFFF
            Y += (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            dra |= 2
        return s.r4514(px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, c559, y567, dra, bl, bh, Cp, Sp, xs, ys)

    def r4514(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, c559, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        width = xs                                # width of the first segment
        ch_ = ys
        dl = dh = 0
        if ch_:
            while True:
                v = dl + bl
                dl = v & 0xFF
                width = (width + chr_(v)) & 0xFFFF
                v = dh + bh
                dh = v & 0xFF
                c = chr_(v)
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        width = (width + 1) & 0xFFFF
        a = X + width - cx0
        if a < 0:                                # entry by the left
            d = -a
            num = (d << 8) - f4a6
            k = num // bl + (1 if num % bl else 0)
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y += (v >> 8) & 0xFFFF
            y567 += (v >> 8) & 0xFFFF
            dra |= 1
        c56f = cx1 + 1 - X
        if c56f <= 0:
            return
        fx = X0 + ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF) + width
        if fx < cx0:
            return
        if fx > cx1:
            dra |= 4
        c571 = cy1 + 1 - Y
        if c571 <= 0:
            return
        fy = Y0 + ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
        if fy < cy0:
            return
        if fy > cy1:
            dra |= 8
        if (dra & 3) and y567:
            num = ((y567 & 0xFFFF) << 8) + f4a7 - f55f
            q = num // Sp
            i += q
            n -= q
            if n <= 0:
                return
            t = q * Sp
            v = f55f + (t & 0xFF)
            f55f = v & 0xFF
            t = t + (v >> 8 << 8)
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            chv = ((Sp >> 8) + (v >> 8)) & 0xFF
            A = ((t >> 8) & 0xFFFF) + chv
            A = (A - y567) & 0xFFFF
            c559 = A & 0xFF
        else:
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            c559 = ((Sp >> 8) + (v >> 8)) & 0xFF
        # 0x469c
        Xd, Yd = X, Y
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        cl = xs
        al = ys
        if al:
            while True:
                v = dh + bl
                dh = v & 0xFF
                cl = (cl + chr_(v)) & 0xFF
                v = ah + bh
                ah = v & 0xFF
                c = chr_(v)
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        c56f -= cl
        phase = 1 if c56f > 0 else 3
        new_pixel = False
        while True:
            if phase == 1:
                if new_pixel or s8(c559) > 0:
                    new_pixel = False
                    output = None
                    while True:                  # 0x46ef
                        v_px = px[i]
                        dxv = cx0 - X
                        if dxv <= 0:
                            output = 2
                            break
                        cnt = cl - dxv
                        for kk in range(max(cnt, 0)):
                            s.write(Xd + dxv + kk, Yd, v_px)
                        Yd += 1
                        while True:
                            v = dl + bl
                            dl = v & 0xFF
                            if v >> 8:
                                cl = (cl - 1) & 0xFF
                                Xd += 1
                                X += 1
                            v = ch + bh
                            ch = v & 0xFF
                            if v >> 8:
                                break
                        while True:
                            v = dh + bl
                            dh = v & 0xFF
                            if v >> 8:
                                c56f -= 1
                                cl = (cl + 1) & 0xFF
                            v = ah + bh
                            ah = v & 0xFF
                            if v >> 8:
                                break
                        c571 -= 1
                        if c571 <= 0:
                            return
                        if c56f <= 0:
                            c559 = (c559 - 1) & 0xFF
                            output = 3
                            break
                        old = s8(c559)
                        c559 = (c559 - 1) & 0xFF
                        if not (old - 1 > 0):
                            break
                    if output == 2:
                        if not (dra & 0xC):
                            return s.rest_4172(px, i, n, Xd, Yd, cl, ch, dl, dh, ah, c559, f55f, bl, bh, Sp)
                        phase = 2
                        continue
                    if output == 3:
                        phase = 3
                        continue
                # 0x4745 : next pixel (phase 1)
                while True:
                    i += 1
                    v = f55f + (Sp & 0xFF)
                    f55f = v & 0xFF
                    chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                    n -= 1
                    if n <= 0:
                        return
                    if chv != 0:
                        break
                c559 = chv
                new_pixel = True
                continue
            if phase == 2:                       # 0x477b
                if not (s8(c559) > 0):
                    phase = 1
                    # (the code goes on with the next pixel of phase 1)
                    while True:
                        i += 1
                        v = f55f + (Sp & 0xFF)
                        f55f = v & 0xFF
                        chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                        n -= 1
                        if n <= 0:
                            return
                        if chv != 0:
                            break
                    c559 = chv
                    new_pixel = True
                    continue
                vers3 = False
                while True:                      # 0x4783 / 0x4785
                    v_px = px[i]
                    while True:
                        for kk in range(cl):
                            s.write(Xd + kk, Yd, v_px)
                        Yd += 1
                        while True:
                            v = dl + bl
                            dl = v & 0xFF
                            if v >> 8:
                                cl = (cl - 1) & 0xFF
                                Xd += 1
                                X += 1
                            v = ch + bh
                            ch = v & 0xFF
                            if v >> 8:
                                break
                        while True:
                            v = dh + bl
                            dh = v & 0xFF
                            if v >> 8:
                                c56f -= 1
                                cl = (cl + 1) & 0xFF
                            v = ah + bh
                            ah = v & 0xFF
                            if v >> 8:
                                break
                        c571 -= 1
                        if c571 <= 0:
                            return
                        if c56f <= 0:
                            c559 = (c559 - 1) & 0xFF
                            vers3 = True
                            break
                        old = s8(c559)
                        c559 = (c559 - 1) & 0xFF
                        if not (old - 1 > 0):
                            break
                    if vers3:
                        break
                    while True:                  # 0x47cd
                        i += 1
                        v = f55f + (Sp & 0xFF)
                        f55f = v & 0xFF
                        chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                        n -= 1
                        if n <= 0:
                            return
                        if chv != 0:
                            break
                    c559 = chv
                phase = 3
                continue
            if phase == 3:                       # 0x47f7
                if not (s8(c559) > 0):
                    while True:                  # 0x4852 directement
                        i += 1
                        v = f55f + (Sp & 0xFF)
                        f55f = v & 0xFF
                        chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                        n -= 1
                        if n <= 0:
                            return
                        if chv != 0:
                            break
                    c559 = chv
                while True:                      # 0x47ff
                    v_px = px[i]
                    while True:                  # 0x4801
                        cnt = cl
                        exceeds = X + cl - cx1 - 1
                        if exceeds > 0:
                            cnt = cl - exceeds
                        for kk in range(max(cnt, 0)):
                            s.write(Xd + kk, Yd, v_px)
                        Yd += 1
                        while True:
                            v = dl + bl
                            dl = v & 0xFF
                            if v >> 8:
                                cl = (cl - 1) & 0xFF
                                Xd += 1
                                X += 1
                                if X > cx1:
                                    return
                            v = ch + bh
                            ch = v & 0xFF
                            if v >> 8:
                                break
                        while True:
                            v = dh + bl
                            dh = v & 0xFF
                            cl = (cl + (v >> 8)) & 0xFF
                            v = ah + bh
                            ah = v & 0xFF
                            if v >> 8:
                                break
                        c571 -= 1
                        if c571 <= 0:
                            return
                        old = s8(c559)
                        c559 = (c559 - 1) & 0xFF
                        if not (old - 1 > 0):
                            break
                    while True:                  # 0x4852
                        i += 1
                        v = f55f + (Sp & 0xFF)
                        f55f = v & 0xFF
                        chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                        n -= 1
                        if n <= 0:
                            return
                        if chv != 0:
                            break
                    c559 = chv

    def rest_4172(s, px, i, n, Xd, Yd, cl, ch, dl, dh, ah, c559, f55f, bl, bh, Sp):
        """Return into the unclipped routine 0x4172 at 0x41a1 (current registers)."""
        first = True
        while True:
            if not first or s8(c559) > 0:
                while True:
                    v_px = px[i]
                    for k in range(cl):
                        s.write(Xd + k, Yd, v_px)
                    Yd += 1
                    while True:
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            cl = (cl - 1) & 0xFF
                            Xd += 1
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = dh + bl
                        dh = v & 0xFF
                        cl = (cl + (v >> 8)) & 0xFF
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
                v = f55f + (Sp & 0xFF)
                f55f = v & 0xFF
                chv = ((Sp >> 8) + (v >> 8)) & 0xFF
                n -= 1
                if n <= 0:
                    return
                if chv != 0:
                    break
            c559 = chv


class Col41D(Seg41D):
    """0x4424 (common head) + 0x4877 (columns routine, clipped)."""

    def trace(s, px, c0, sc, bl, bh, Cp, Sp, p548, p54a, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        u = ((c0 * sc) >> 8) & 0xFFFF
        t = u * bh
        f4a7 = t & 0xFF
        a = f4a7 + (Sp & 0xFF)
        f55f = a & 0xFF
        Y = p54a + ((t >> 8) & 0xFFFF)
        Y0 = Y
        t2 = u * bl
        f4a6 = t2 & 0xFF
        f55e = f4a6
        X = p548 + ((t2 >> 8) & 0xFFFF)
        X0 = X
        x565 = 0
        dra = 0
        if X > cx1:
            return
        d = Y - cy0
        if d < 0:
            d = -d
            num = (d << 8) - f4a7
            k = num // bh + (1 if num % bh else 0)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y += (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            x565 += (v >> 8) & 0xFFFF
            dra |= 2
        return s.r4877(px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, dra, bl, bh, Cp, Sp, xs, ys)

    def r4877(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        height = ys
        ch_ = xs
        dl = dh = 0
        if ch_:
            while True:
                v = dh - bh
                dh = v & 0xFF
                height = (height + chr_(v)) & 0xFFFF
                v = dl - bl
                dl = v & 0xFF
                c = chr_(v)
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        height = (height + 1) & 0xFFFF
        a = X - cx0
        if a < 0:
            d = -a
            num = (d << 8) - f4a6
            k = num // bl + (1 if num % bl else 0)
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            x565 += (v >> 8) & 0xFFFF
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y += (v >> 8) & 0xFFFF
            dra |= 1
        c56f = cx1 + 1 - X
        if c56f <= 0:
            return
        fx = X0 + ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
        if fx < cx0:
            return
        if fx > cx1:
            dra |= 4
        c571 = cy1 + 1 - Y
        if c571 > 0:
            fy = Y0 + ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
            if fy < cy0:
                return
            if not fy < cy1:
                dra |= 8
        else:
            if c571 + height <= 0:
                return
            dra |= 8
        if dra & 3:
            num = ((x565 & 0xFFFF) << 8) + f4a6 - f55e
            q = num // Cp
            i += q
            n -= q
            if n <= 0:
                return
            t = q * Cp
            v = f55e + (t & 0xFF)
            f55e = v & 0xFF
            t = t + (v >> 8 << 8)
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            chv = ((Cp >> 8) + (v >> 8)) & 0xFF
            A = ((t >> 8) & 0xFFFF) + chv
            c558 = (A - x565) & 0xFF
        else:
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            c558 = ((Cp >> 8) + (v >> 8)) & 0xFF
        # 0x49fb
        Xd, Yd = X, Y
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        cl = ys
        al = xs
        if al:
            while True:
                v = ah - bh
                ah = v & 0xFF
                cl = (cl + chr_(v)) & 0xFF
                v = dh - bl
                dh = v & 0xFF
                c = chr_(v)
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        bp = Y
        if bp >= cy1:
            if bp != cy1:
                t = cl - (bp - cy1)
                if t <= 0:
                    return
                cl = t & 0xFF
                Yd = cy1
            return s.p3(px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, bl, bh, Cp, False)
        bp = Y - (cl - 1)
        if bp >= cy0:
            return s.p2(px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, c56f, c571, dra, bl, bh, Cp)
        # phase 1 : columns crossing the top edge
        if c558 == 0:
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r
        while True:                              # 0x4a86
            v_px = px[i]
            while True:                          # 0x4a88
                if bp >= cy0:
                    return s.p2(px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, c56f, c571, dra, bl, bh, Cp)
                k = (cl + (bp - cy0)) & 0xFFFF
                YY = Yd
                while True:
                    s.write(Xd, YY, v_px)
                    YY -= 1
                    k8 = k & 0xFF
                    old = s8(k8)
                    k = (k & 0xFF00) | ((k8 - 1) & 0xFF)
                    if not (old - 1 > 0):
                        break
                Xd += 1
                X += 1
                while True:                      # 0x4ab2
                    v = ch + bh
                    ch = v & 0xFF
                    if v >> 8:
                        cl = (cl + 1) & 0xFF
                        Yd += 1
                        c571 -= 1
                    v = dl + bl
                    dl = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x4ac6
                    v = ah + bh
                    ah = v & 0xFF
                    if v >> 8:
                        bp += 1
                        cl = (cl - 1) & 0xFF
                    v = dh + bl
                    dh = v & 0xFF
                    if v >> 8:
                        break
                c56f -= 1
                if c56f == 0:
                    return
                if X > cx1:
                    return
                c558 = (c558 - 1) & 0xFF
                if c558 == 0:
                    break
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r

    def following(s, px, i, n, f55e, Cp, sign):
        while True:
            i += 1
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            chv = ((Cp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return None
            if (s8(chv) > 0) if sign else (chv != 0):
                return i, n, f55e, chv

    def p2(s, px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, c56f, c571, dra, bl, bh, Cp):
        cx0, cy0, cx1, cy1 = s.clip
        if not (dra & 0xC):
            return s.rest_41fe(px, i, n, Xd, Yd, cl, ch, dl, dh, ah, c558, f55e, bl, bh, Cp)
        if c558 == 0:
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r
        while True:                              # 0x4b2b
            v_px = px[i]
            while True:                          # 0x4b2d
                YY = Yd
                k = cl
                while True:
                    s.write(Xd, YY, v_px)
                    YY -= 1
                    old = s8(k)
                    k = (k - 1) & 0xFF
                    if not (old - 1 > 0):
                        break
                Xd += 1
                while True:                      # 0x4b3b
                    v = ch + bh
                    ch = v & 0xFF
                    if v >> 8:
                        c571 -= 1
                        if c571 > 0:
                            cl = (cl + 1) & 0xFF
                            Yd += 1
                    v = dl + bl
                    dl = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x4b4e
                    v = ah + bh
                    ah = v & 0xFF
                    cl = (cl - (v >> 8)) & 0xFF
                    v = dh + bl
                    dh = v & 0xFF
                    if v >> 8:
                        break
                X += 1
                c56f -= 1
                if c56f == 0 or c571 <= 0:
                    if not (dra & 8):
                        return
                    c558 = (c558 - 1) & 0xFF
                    return s.p3(px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, bl, bh, Cp, False)
                c558 = (c558 - 1) & 0xFF
                if c558 == 0:
                    break
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r

    def p3(s, px, i, n, Xd, Yd, X, cl, ch, dl, dh, ah, c558, f55e, bl, bh, Cp, _):
        cx0, cy0, cx1, cy1 = s.clip
        bp = X
        if bp > cx1:
            return
        if not (s8(c558) > 0):
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r
        while True:                              # 0x4bbd
            v_px = px[i]
            while True:                          # 0x4bbf
                YY = Yd
                k = cl
                while True:
                    s.write(Xd, YY, v_px)
                    YY -= 1
                    old = s8(k)
                    k = (k - 1) & 0xFF
                    if not (old - 1 > 0):
                        break
                Xd += 1
                bp += 1
                if bp > cx1:
                    return
                while True:                      # 0x4bd8
                    v = ah + bh
                    ah = v & 0xFF
                    c = v >> 8
                    old = s8(cl)
                    cl = (cl - c) & 0xFF
                    if not (old - c > 0):
                        return
                    v = dh + bl
                    dh = v & 0xFF
                    if v >> 8:
                        break
                c558 = (c558 - 1) & 0xFF
                if c558 == 0:
                    break
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r

    def rest_41fe(s, px, i, n, Xd, Yd, cl, ch, dl, dh, ah, c558, f55e, bl, bh, Cp):
        """Return into the unclipped routine 0x41fe at 0x4233."""
        X, Y = Xd, Yd
        while True:
            if c558 != 0:
                while True:
                    al = px[i]
                    k, YY = cl, Y
                    while True:
                        s.write(X, YY, al)
                        YY -= 1
                        k = (k - 1) & 0xFF
                        if not s8(k) > 0:
                            break
                    X += 1
                    while True:
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            cl = (cl + 1) & 0xFF
                            Y += 1
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = ah + bh
                        ah = v & 0xFF
                        cl = (cl - (v >> 8)) & 0xFF
                        v = dh + bl
                        dh = v & 0xFF
                        if v >> 8:
                            break
                    c558 = (c558 - 1) & 0xFF
                    if c558 == 0:
                        break
            r = s.following(px, i, n, f55e, Cp, True)
            if r is None:
                return
            i, n, f55e, c558 = r


def ceil_div(num, div):
    return num // div + (1 if num % div else 0)


class Tete42:
    """0x4c0e : head of the mirrored clipped drawing (x and y go back ; entry by the right)."""

    def __init__(s, write, clip):
        s.write, s.clip = write, clip

    def trace(s, px, c0, sc, bl, bh, Cp, Sp, p548, p54a, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        u = ((c0 * sc) >> 8) & 0xFFFF
        t = u * bh
        f4a7 = t & 0xFF
        a = f4a7 + (Sp & 0xFF)
        c559 = ((Sp >> 8) + (a >> 8)) & 0xFF
        f55f = a & 0xFF
        Y = p54a - ((t >> 8) & 0xFFFF)
        Y0 = Y
        t2 = u * bl
        f4a6 = t2 & 0xFF
        f55e = f4a6
        X = p548 - ((t2 >> 8) & 0xFFFF)
        X0 = X
        x565 = y567 = 0
        dra = 0
        if X < cx0:
            return
        if X - cx1 > 0:
            k = ceil_div(((X - cx1) << 8) - f4a6, bl)
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X -= (v >> 8) & 0xFFFF
            x565 += (v >> 8) & 0xFFFF
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y -= (v >> 8) & 0xFFFF
            y567 += (v >> 8) & 0xFFFF
            dra |= 4
        return s.routine(px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, c559, x565, y567, dra, bl, bh, Cp, Sp, xs, ys)


class Seg42D(Tete42):
    """0x4c0e + 0x4cfa (segments, mirror, clipped)."""

    def following(s, i, n, f55f, Sp):
        while True:
            i += 1
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            chv = ((Sp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return None
            if chv != 0:
                return i, n, f55f, chv

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, c559, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        width = xs
        ch_ = ys
        dl = dh = 0
        if ch_:
            while True:
                v = dl - bl
                dl = v & 0xFF
                width = (width + chr_(v)) & 0xFFFF
                v = dh - bh
                dh = v & 0xFF
                c = chr_(v)
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        width = (width + 1) & 0xFFFF
        d = Y - cy1
        if d > 0:                                # entry by the bottom
            k = ceil_div((d << 8) - f4a7, bh)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            y567 += (v >> 8) & 0xFFFF
            Y -= (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X -= (v >> 8) & 0xFFFF
            dra |= 8
        c56f = None
        a = X + 1 - cx0
        if a > 0:
            c56f = a
            fx = X0 - ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
            if fx > cx1:
                return
            if fx < cx0:
                dra |= 1
        else:
            if a + width <= 0:
                return
            dra |= 1
        c571 = Y + 1 - cy0
        if c571 <= 0:
            return
        fy = Y0 - ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
        if fy > cy1:
            return
        if fy < cy0:
            dra |= 2
        if (dra & 0xC) and y567:
            num = ((y567 & 0xFFFF) << 8) + f4a7 - f55f
            q = num // Sp
            i += q
            n -= q
            if n <= 0:
                return
            t = q * Sp
            v = f55f + (t & 0xFF)
            f55f = v & 0xFF
            t = t + (v >> 8 << 8)
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            chv = ((Sp >> 8) + (v >> 8)) & 0xFF
            c559 = ((((t >> 8) & 0xFFFF) + chv) - y567) & 0xFF
        else:
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            c559 = ((Sp >> 8) + (v >> 8)) & 0xFF
        Xd, Yd = X, Y
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        cl = xs
        al = ys
        if al:
            while True:
                v = dh - bl
                dh = v & 0xFF
                cl = (cl + chr_(v)) & 0xFF
                v = ah - bh
                ah = v & 0xFF
                c = chr_(v)
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        state = dict(i=i, n=n, f55f=f55f, c559=c559, Xd=Xd, Yd=Yd, X=X, cl=cl, ch=ch, dl=dl, dh=dh, ah=ah,
                    c56f=c56f, c571=c571, dra=dra)
        if dra & 1:
            bpv = X - cx0
            if bpv <= 0:
                b_ = -bpv
                state['Xd'] += b_
                cx16 = ((ch << 8) | cl) - b_
                state['cl'], state['ch'] = cx16 & 0xFF, (cx16 >> 8) & 0xFF
                return s.p3(state, bl, bh, Sp, px)
        return s.p1(state, bl, bh, Sp, px)

    def p1(s, e, bl, bh, Sp, px, test=True):
        cx0, cy0, cx1, cy1 = s.clip
        if test and not (s8(e['c559']) > 0):
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r
        while True:                              # 0x4ede
            v_px = px[e['i']]
            while True:                          # 0x4ee0
                dxv = cx1 + 1 - e['X']
                if e['cl'] <= dxv:
                    if not (e['dra'] & 3):
                        return s.rest_42ef(e, bl, bh, Sp, px)
                    return s.p2(e, bl, bh, Sp, px)
                for kk in range(dxv):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] -= 1
                while True:                      # 0x4f00
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] + 1) & 0xFF
                        e['X'] -= 1
                        e['Xd'] -= 1
                        e['c56f'] -= 1
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x4f15
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    e['cl'] = (e['cl'] - (v >> 8)) & 0xFF
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    return s.p3_dec(e, bl, bh, Sp, px)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r

    def p2(s, e, bl, bh, Sp, px):
        if not (s8(e['c559']) > 0):
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r
            return s.p1(e, bl, bh, Sp, px, test=False)
        while True:                              # 0x4f72
            v_px = px[e['i']]
            while True:                          # 0x4f74
                for kk in range(e['cl']):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] -= 1
                while True:                      # 0x4f87
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        e['c56f'] -= 1
                        if e['c56f'] > 0:
                            e['cl'] = (e['cl'] + 1) & 0xFF
                            e['Xd'] -= 1
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x4f99
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    c = v >> 8
                    old = s8(e['cl'])
                    e['cl'] = (e['cl'] - c) & 0xFF
                    if not (old - c > 0):
                        return
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    return s.p3_dec(e, bl, bh, Sp, px)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r

    def p3_dec(s, e, bl, bh, Sp, px):
        old = s8(e['c559'])
        e['c559'] = (e['c559'] - 1) & 0xFF
        if not (old - 1 > 0):
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r
        return s.p3(e, bl, bh, Sp, px)

    def p3(s, e, bl, bh, Sp, px):
        while True:                              # 0x4fe6
            if not (s8(e['cl']) > 0):
                return
            v_px = px[e['i']]
            while True:                          # 0x4fed
                for kk in range(e['cl']):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] -= 1
                while True:                      # 0x4ffa
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    c = v >> 8
                    old = s8(e['cl'])
                    e['cl'] = (e['cl'] - c) & 0xFF
                    if not (old - c > 0):
                        return
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            r = s.following(e['i'], e['n'], e['f55f'], Sp)
            if r is None:
                return
            e['i'], e['n'], e['f55f'], e['c559'] = r

    def rest_42ef(s, e, bl, bh, Sp, px):
        """return into 0x42ef at 0x432d (unclipped, current registers)"""
        i, n, f55f, c559 = e['i'], e['n'], e['f55f'], e['c559']
        X, Y, cl, ch, dl, dh, ah = e['Xd'], e['Yd'], e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        first = True
        while True:
            if not first or s8(c559) > 0:
                while True:
                    v_px = px[i]
                    for k in range(cl):
                        s.write(X + k, Y, v_px)
                    Y -= 1
                    while True:
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            cl = (cl + 1) & 0xFF
                            X -= 1
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = dh + bl
                        dh = v & 0xFF
                        cl = (cl - (v >> 8)) & 0xFF
                        v = ah + bh
                        ah = v & 0xFF
                        if v >> 8:
                            break
                    c559 = (c559 - 1) & 0xFF
                    if c559 == 0:
                        break
            first = False
            r = s.following(i, n, f55f, Sp)
            if r is None:
                return
            i, n, f55f, c559 = r


class Col42D(Tete42):
    """0x4c0e + 0x5038 (columns, mirror, clipped)."""

    def following(s, e, Cp):
        i, n, f55e = e['i'], e['n'], e['f55e']
        while True:
            i += 1
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            chv = ((Cp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return False
            if s8(chv) > 0:
                e['i'], e['n'], e['f55e'], e['c558'] = i, n, f55e, chv
                return True

    def column(s, X, Y, k, v):
        while True:
            s.write(X, Y, v)
            Y -= 1
            old = s8(k)
            k = (k - 1) & 0xFF
            if not (old - 1 > 0):
                break

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, c559, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        height = ys
        ch_ = xs
        dl = dh = 0
        if ch_:
            while True:
                v = dh + bh
                dh = v & 0xFF
                height = (height + (v >> 8)) & 0xFFFF
                v = dl + bl
                dl = v & 0xFF
                c = v >> 8
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        height = (height + 1) & 0xFFFF
        d = Y - cy1
        if d > 0 and d - height > 0:              # column entirely below the bottom edge
            d2 = d - height
            k = ceil_div((d2 << 8) - f4a7, bh)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y -= (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X -= (v >> 8) & 0xFFFF
            x565 += (v >> 8) & 0xFFFF
            dra |= 8
        c56f = X + 1 - cx0
        if c56f <= 0:
            return
        fx = X0 - ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
        if fx > cx1:
            return
        if fx < cx0:
            dra |= 1
        c571 = Y + 1 - cy0
        if c571 <= 0:
            return
        fy = Y0 - (((((n & 0xFFFF) * Sp + f55f) >> 8) + height) & 0xFFFF)
        if fy > cy1:
            return
        if fy < cy0:
            dra |= 2
        if dra & 0xC:
            num = ((x565 & 0xFFFF) << 8) + f4a6 - f55e
            q = num // Cp
            i += q
            n -= q
            if n <= 0:
                return
            t = q * Cp
            v = f55e + (t & 0xFF)
            f55e = v & 0xFF
            t = t + (v >> 8 << 8)
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            chv = ((Cp >> 8) + (v >> 8)) & 0xFF
            c558 = ((((t >> 8) & 0xFFFF) + chv) - x565) & 0xFF
        else:
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            c558 = ((Cp >> 8) + (v >> 8)) & 0xFF
        cl = ys
        al = xs
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        if al:
            while True:
                v = ah + bh
                ah = v & 0xFF
                cl = (cl + (v >> 8)) & 0xFF
                v = dh + bl
                dh = v & 0xFF
                c = v >> 8
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        e = dict(px=px, i=i, n=n, f55e=f55e, c558=c558, Xd=X, Yd=Y, Ycur=Y, cl=cl, ch=ch, dl=dl, dh=dh,
                 ah=ah, c56f=c56f, c571=c571, dra=dra, bl=bl, bh=bh, Cp=Cp)
        if dra & 2:
            e['c571'] -= cl + 1
            if e['c571'] < 0:
                return s.p3(e)
        if Y <= cy1:
            return s.p2(e)
        e['Yd'] = cy1
        return s.p1(e)

    def p1(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        bp = e['Ycur']
        if e['c558'] == 0:
            if not s.following(e, e['Cp']):
                return
        while True:                              # 0x523f
            v_px = px[e['i']]
            while True:                          # 0x5241
                if bp <= cy1:
                    e['Ycur'] = bp
                    return s.p2(e)
                cnt = e['cl'] - (bp - cy1)
                if cnt > 0:
                    s.column(e['Xd'], e['Yd'], cnt & 0xFF, v_px)
                e['Xd'] -= 1
                while True:                      # 0x5268
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['c571'] -= 1
                        bp -= 1
                        if bp < cy1:
                            e['Yd'] -= 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x5284
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] == 0:
                    return
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e, e['Cp']):
                return

    def p2(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        if not (e['dra'] & 3):
            return s.rest_438a(e)
        if e['c558'] == 0:
            if not s.following(e, e['Cp']):
                return
        while True:                              # 0x52de
            v_px = px[e['i']]
            while True:                          # 0x52e0
                s.column(e['Xd'], e['Yd'], e['cl'], v_px)
                e['Xd'] -= 1
                while True:                      # 0x52ee
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['c571'] -= 1
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['Yd'] -= 1
                        e['Ycur'] -= 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x5304
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                if e['c571'] <= 0:
                    if not (e['dra'] & 2):
                        return
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    return s.p3(e)
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e, e['Cp']):
                return

    def p3(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        bp = e['Ycur']
        if not (s8(e['c558']) > 0):
            if not s.following(e, e['Cp']):
                return
        while True:                              # 0x5368
            v_px = px[e['i']]
            while True:                          # 0x536a
                YY, b2, k = e['Yd'], bp, e['cl']
                while b2 >= cy0:
                    s.write(e['Xd'], YY, v_px)
                    YY -= 1
                    b2 -= 1
                    old = s8(k)
                    k = (k - 1) & 0xFF
                    if not (old - 1 > 0):
                        break
                e['Xd'] -= 1
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                while True:                      # 0x538c
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['Yd'] -= 1
                        bp -= 1
                        if bp < cy0:
                            return
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:                      # 0x53a3
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e, e['Cp']):
                return

    def rest_438a(s, e):
        """return into 0x438a at 0x43bf (unclipped, current registers)"""
        bl, bh, px = e['bl'], e['bh'], e['px']
        X, Y = e['Xd'], e['Yd']
        cl, ch, dl, dh, ah = e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        while True:
            if e['c558'] != 0:
                while True:
                    al = px[e['i']]
                    s.column(X, Y, cl, al)
                    X -= 1
                    while True:
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            cl = (cl - 1) & 0xFF
                            Y -= 1
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = ah + bh
                        ah = v & 0xFF
                        cl = (cl + (v >> 8)) & 0xFF
                        v = dh + bl
                        dh = v & 0xFF
                        if v >> 8:
                            break
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    if e['c558'] == 0:
                        break
            if not s.following(e, e['Cp']):
                return


def skip_x_right(X, Y, f4a6, f4a7, cx1, bl, bh):
    k = ceil_div(((X - cx1) << 8) - f4a6, bl)
    v = k * bl + f4a6
    f4a6 = v & 0xFF
    dx = (v >> 8) & 0xFFFF
    v = k * bh + f4a7
    f4a7 = v & 0xFF
    dy = (v >> 8) & 0xFFFF
    return dx, dy, f4a6, f4a7


def skip_pixels(cpt, frac0, f55, P):
    """jump of pixels of the image after an entry : (q, new f55, counter of lines/columns)"""
    num = ((cpt & 0xFFFF) << 8) + frac0 - f55
    q = num // P
    t = q * P
    v = f55 + (t & 0xFF)
    f55 = v & 0xFF
    t = t + (v >> 8 << 8)
    v = f55 + (P & 0xFF)
    f55 = v & 0xFF
    chv = ((P >> 8) + (v >> 8)) & 0xFF
    return q, f55, ((((t >> 8) & 0xFFFF) + chv) - cpt) & 0xFF


class Tete5c:
    """0x61f0 : x goes back, y advances ; entry by the top."""

    def __init__(s, write, clip):
        s.write, s.clip = write, clip

    def trace(s, px, c0, sc, bl, bh, Cp, Sp, p548, p54a, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        u = ((c0 * sc) >> 8) & 0xFFFF
        t = u * bh
        f4a7 = t & 0xFF
        a = f4a7 + (Sp & 0xFF)
        f55f = a & 0xFF
        Y = p54a + ((t >> 8) & 0xFFFF)
        Y0 = Y
        t2 = u * bl
        f4a6 = t2 & 0xFF
        f55e = f4a6
        X = p548 - ((t2 >> 8) & 0xFFFF)
        X0 = X
        x565 = y567 = 0
        dra = 0
        if X < cx0:
            return
        if Y - cy0 < 0:
            k = ceil_div(((cy0 - Y) << 8) - f4a7, bh)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            y567 += (v >> 8) & 0xFFFF
            Y += (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X -= (v >> 8) & 0xFFFF
            x565 += (v >> 8) & 0xFFFF
            dra |= 2
        return s.routine(px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, y567, dra, bl, bh, Cp, Sp, xs, ys)


class Seg5cD(Tete5c):
    """0x61f0 + 0x62e1 (segments)."""

    def following(s, e, Sp):
        i, n, f55f = e['i'], e['n'], e['f55f']
        while True:
            i += 1
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            chv = ((Sp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return False
            if chv != 0:
                e['i'], e['n'], e['f55f'], e['c559'] = i, n, f55f, chv
                return True

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        if X - cx1 > 0:
            dx, dy, f4a6, f4a7 = skip_x_right(X, Y, f4a6, f4a7, cx1, bl, bh)
            X -= dx
            Y += dy
            y567 += dy
            dra |= 4
        c56f = X + 1 - cx0
        if c56f <= 0:
            return
        fx = X0 - ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
        if fx > cx1:
            return
        if fx < cx0:
            dra |= 1
        c571 = cy1 + 1 - Y
        if c571 <= 0:
            return
        fy = Y0 + ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
        if fy < cy0:
            return
        if fy > cy1:
            dra |= 8
        if dra & 6:
            if not y567:
                return
            q, f55f, c559 = skip_pixels(y567, f4a7, f55f, Sp)
            i += q
            n -= q
            if n <= 0:
                return
        else:
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            c559 = ((Sp >> 8) + (v >> 8)) & 0xFF
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        cl = xs
        al = ys
        if al:
            while True:
                v = dh - bl
                dh = v & 0xFF
                cl = (cl + chr_(v)) & 0xFF
                v = ah - bh
                ah = v & 0xFF
                c = chr_(v)
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        e = dict(px=px, i=i, n=n, f55f=f55f, c559=c559, Xd=X, Yd=Y, X=X, cl=cl, ch=ch, dl=dl, dh=dh, ah=ah,
                 c56f=c56f, c571=c571, dra=dra, bl=bl, bh=bh, Sp=Sp)
        return s.p1(e, True)

    def p1(s, e, test):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px, Sp = e['bl'], e['bh'], e['px'], e['Sp']
        if test and not (s8(e['c559']) > 0):
            if not s.following(e, Sp):
                return
        while True:                              # 0x647b
            v_px = px[e['i']]
            while True:                          # 0x647d
                dxv = cx1 + 1 - e['X']
                if e['cl'] <= dxv:
                    if not (e['dra'] & 9):
                        return s.rest_5d16(e)
                    return s.p2(e)
                for kk in range(dxv):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] += 1
                while True:
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] + 1) & 0xFF
                        e['X'] -= 1
                        e['Xd'] -= 1
                        e['c56f'] -= 1
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    e['cl'] = (e['cl'] - (v >> 8)) & 0xFF
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    return s.p3(e)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e, Sp):
                return

    def p2(s, e):
        bl, bh, px, Sp = e['bl'], e['bh'], e['px'], e['Sp']
        if not (s8(e['c559']) > 0):
            if not s.following(e, Sp):
                return
            return s.p1(e, False)
        while True:                              # 0x650f
            v_px = px[e['i']]
            while True:                          # 0x6511
                for kk in range(e['cl']):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] += 1
                while True:
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        e['c56f'] -= 1
                        if e['c56f'] > 0:
                            e['cl'] = (e['cl'] + 1) & 0xFF
                            e['Xd'] -= 1
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    e['cl'] = (e['cl'] - (v >> 8)) & 0xFF
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    return s.p3(e)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e, Sp):
                return

    def p3(s, e):
        bl, bh, px, Sp = e['bl'], e['bh'], e['px'], e['Sp']
        if not (s8(e['cl']) > 0):
            return
        old = s8(e['c559'])
        e['c559'] = (e['c559'] - 1) & 0xFF
        if not (old - 1 > 0):
            if not s.following(e, Sp):
                return
        while True:                              # 0x6585
            v_px = px[e['i']]
            while True:                          # 0x6587
                for kk in range(e['cl']):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] += 1
                while True:
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    e['cl'] = (e['cl'] - (v >> 8)) & 0xFF
                    if e['cl'] == 0:
                        return
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e, Sp):
                return

    def rest_5d16(s, e):
        bl, bh, px, Sp = e['bl'], e['bh'], e['px'], e['Sp']
        X, Y, cl, ch, dl, dh, ah = e['Xd'], e['Yd'], e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        first = True
        while True:
            if not first or s8(e['c559']) > 0:
                while True:
                    v_px = px[e['i']]
                    for k in range(cl):
                        s.write(X + k, Y, v_px)
                    Y += 1
                    while True:
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            cl = (cl + 1) & 0xFF
                            X -= 1
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = dh + bl
                        dh = v & 0xFF
                        cl = (cl - (v >> 8)) & 0xFF
                        v = ah + bh
                        ah = v & 0xFF
                        if v >> 8:
                            break
                    e['c559'] = (e['c559'] - 1) & 0xFF
                    if e['c559'] == 0:
                        break
            first = False
            if not s.following(e, Sp):
                return


class Col5cD(Tete5c):
    """0x61f0 + 0x65d2 (columns)."""

    def following(s, e):
        Cp = e['Cp']
        i, n, f55e = e['i'], e['n'], e['f55e']
        while True:
            i += 1
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            chv = ((Cp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return False
            if s8(chv) > 0:
                e['i'], e['n'], e['f55e'], e['c558'] = i, n, f55e, chv
                return True

    def column(s, X, Y, k, v):
        while True:
            s.write(X, Y, v)
            Y -= 1
            old = s8(k)
            k = (k - 1) & 0xFF
            if not (old - 1 > 0):
                break

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        height = ys
        ch_ = xs
        dl = dh = 0
        if ch_:
            while True:
                v = dh - bh
                dh = v & 0xFF
                height = (height + chr_(v)) & 0xFFFF
                v = dl - bl
                dl = v & 0xFF
                c = chr_(v)
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        height = (height + 1) & 0xFFFF
        if X - cx1 > 0:
            dx, dy, f4a6, f4a7 = skip_x_right(X, Y, f4a6, f4a7, cx1, bl, bh)
            X -= dx
            x565 += dx
            Y += dy
            dra |= 4
        c56f = X + 1 - cx0
        if c56f <= 0:
            return
        fx = X0 - ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
        if fx > cx1:
            return
        if fx < cx0:
            dra |= 1
        c571 = cy1 + 1 - Y
        if c571 > 0:
            fy = Y0 + ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
            if fy < cy0:
                return
            if not fy < cy1:
                dra |= 8
        else:
            if c571 + height <= 0:
                return
            dra |= 8
        if dra & 6:
            q, f55e, c558 = skip_pixels(x565, f4a6, f55e, Cp)
            i += q
            n -= q
            if n <= 0:
                return
        else:
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            c558 = ((Cp >> 8) + (v >> 8)) & 0xFF
        cl = ys
        al = xs
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        if al:
            while True:
                v = ah - bh
                ah = v & 0xFF
                cl = (cl + chr_(v)) & 0xFF
                v = dh - bl
                dh = v & 0xFF
                c = chr_(v)
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        e = dict(px=px, i=i, n=n, f55e=f55e, c558=c558, Xd=X, Yd=Y, X=X, cl=cl, ch=ch, dl=dl, dh=dh, ah=ah,
                 c56f=c56f, c571=c571, dra=dra, bl=bl, bh=bh, Cp=Cp)
        if Y >= cy1:
            if Y != cy1:
                t = cl - (Y - cy1)
                if t <= 0:
                    return
                e['cl'] = t & 0xFF
                e['Yd'] = cy1
            return s.p3(e)
        bp = Y - (cl - 1)
        if bp >= cy0:
            return s.p2(e)
        if e['c558'] == 0:
            if not s.following(e):
                return
        while True:                              # 0x67dd
            v_px = px[e['i']]
            while True:                          # 0x67df
                if bp >= cy0:
                    return s.p2(e)
                cnt = (e['cl'] + (bp - cy0)) & 0xFF
                s.column(e['Xd'], e['Yd'], cnt, v_px)
                e['Xd'] -= 1
                e['X'] -= 1
                while True:
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] + 1) & 0xFF
                        e['Yd'] += 1
                        e['c571'] -= 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        bp += 1
                        e['cl'] = (e['cl'] - 1) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] == 0:
                    return
                if e['X'] < cx0:
                    return
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def p2(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        if not (e['dra'] & 9):
            return s.rest_5da4(e)
        if e['c558'] == 0:
            if not s.following(e):
                return
        while True:                              # 0x6882
            v_px = px[e['i']]
            while True:                          # 0x6884
                s.column(e['Xd'], e['Yd'], e['cl'], v_px)
                e['Xd'] -= 1
                while True:
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['c571'] -= 1
                        if e['c571'] > 0:
                            e['cl'] = (e['cl'] + 1) & 0xFF
                            e['Yd'] += 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] - (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['X'] -= 1
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                if e['c571'] <= 0:
                    if not (e['dra'] & 8):
                        return
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    return s.p3(e)
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def p3(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        bp = e['X']
        if bp > cx1:
            return
        if not (s8(e['c558']) > 0):
            if not s.following(e):
                return
        while True:                              # 0x6914
            v_px = px[e['i']]
            while True:                          # 0x6916
                s.column(e['Xd'], e['Yd'], e['cl'], v_px)
                e['Xd'] -= 1
                bp -= 1
                if bp < cx0:
                    return
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    c = v >> 8
                    old = s8(e['cl'])
                    e['cl'] = (e['cl'] - c) & 0xFF
                    if not (old - c > 0):
                        return
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def rest_5da4(s, e):
        bl, bh, px = e['bl'], e['bh'], e['px']
        X, Y, cl, ch, dl, dh, ah = e['Xd'], e['Yd'], e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        while True:
            if e['c558'] != 0:
                while True:
                    al = px[e['i']]
                    s.column(X, Y, cl, al)
                    X -= 1
                    while True:
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            cl = (cl + 1) & 0xFF
                            Y += 1
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = ah + bh
                        ah = v & 0xFF
                        cl = (cl - (v >> 8)) & 0xFF
                        v = dh + bl
                        dh = v & 0xFF
                        if v >> 8:
                            break
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    if e['c558'] == 0:
                        break
            if not s.following(e):
                return


class Tete5e:
    """0x696c : x advances, y goes back ; clipping step in the head."""

    def __init__(s, write, clip):
        s.write, s.clip = write, clip

    def trace(s, px, c0, sc, bl, bh, Cp, Sp, p548, p54a, xs, ys):
        u = ((c0 * sc) >> 8) & 0xFFFF
        t = u * bh
        f4a7 = t & 0xFF
        f55f = (f4a7 + (Sp & 0xFF)) & 0xFF
        Y = p54a - ((t >> 8) & 0xFFFF)
        t2 = u * bl
        f4a6 = t2 & 0xFF
        X = p548 + ((t2 >> 8) & 0xFFFF)
        return s.routine(px, X, Y, X, Y, f4a6, f4a7, f4a6, f55f, 0, 0, 0, bl, bh, Cp, Sp, xs, ys)


class Seg5eD(Tete5e):
    """0x696c + 0x69e2 (segments)."""

    def following(s, e):
        Sp = e['Sp']
        i, n, f55f = e['i'], e['n'], e['f55f']
        while True:
            i += 1
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            chv = ((Sp >> 8) + (v >> 8)) & 0xFF
            n -= 1
            if n <= 0:
                return False
            if chv != 0:
                e['i'], e['n'], e['f55f'], e['c559'] = i, n, f55f, chv
                return True

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        height = xs
        ch_ = ys
        dl = dh = 0
        if ch_:
            while True:
                v = dl + bl
                dl = v & 0xFF
                height = (height + (v >> 8)) & 0xFFFF
                v = dh + bh
                dh = v & 0xFF
                c = v >> 8
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        height = (height + 1) & 0xFFFF
        a = X + height - cx0
        if a < 0:
            k = ceil_div(((-a) << 8) - f4a6, bl)
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            d = (v >> 8) & 0xFFFF
            Y -= d
            y567 += d
            dra |= 1
        if Y - cy1 > 0:
            k = ceil_div(((Y - cy1) << 8) - f4a7, bh)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            d = (v >> 8) & 0xFFFF
            y567 += d
            Y -= d
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            X += (v >> 8) & 0xFFFF
            dra |= 8
        c56f = cx1 + 1 - X
        if c56f <= 0:
            return
        fx = (X0 + ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF) + xs + 1) & 0xFFFF
        fx = fx - 0x10000 if fx & 0x8000 else fx
        if fx < cx0:
            return
        if fx > cx1:
            dra |= 4
        c571 = Y + 1 - cy0
        if c571 <= 0:
            return
        fy = Y0 - ((((n & 0xFFFF) * Sp + f55f) >> 8) & 0xFFFF)
        if fy > cy1:
            return
        if fy < cy0:
            dra |= 2
        if (dra & 9) and y567:
            q, f55f, c559 = skip_pixels(y567, f4a7, f55f, Sp)
            i += q
            n -= q
            if n <= 0:
                return
        else:
            v = f55f + (Sp & 0xFF)
            f55f = v & 0xFF
            c559 = ((Sp >> 8) + (v >> 8)) & 0xFF
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        cl = xs
        al = ys
        if al:
            while True:
                v = dh + bl
                dh = v & 0xFF
                cl = (cl + (v >> 8)) & 0xFF
                v = ah + bh
                ah = v & 0xFF
                c = v >> 8
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        c56f -= cl
        e = dict(px=px, i=i, n=n, f55f=f55f, c559=c559, Xd=X, Yd=Y, X=X, cl=cl, ch=ch, dl=dl, dh=dh, ah=ah,
                 c56f=c56f, c571=c571, dra=dra, bl=bl, bh=bh, Sp=Sp)
        if not c56f > 0:
            return s.p3(e)
        return s.p1(e, True)

    def advance(s, e):
        """loops A and B shared (next line)"""
        bl, bh = e['bl'], e['bh']
        e['Yd'] -= 1
        while True:
            v = e['dl'] + bl
            e['dl'] = v & 0xFF
            if v >> 8:
                e['cl'] = (e['cl'] - 1) & 0xFF
                e['Xd'] += 1
                e['X'] += 1
            v = e['ch'] + bh
            e['ch'] = v & 0xFF
            if v >> 8:
                break
        while True:
            v = e['dh'] + bl
            e['dh'] = v & 0xFF
            if v >> 8:
                e['c56f'] -= 1
                e['cl'] = (e['cl'] + 1) & 0xFF
            v = e['ah'] + bh
            e['ah'] = v & 0xFF
            if v >> 8:
                break

    def p1(s, e, test):
        cx0, cy0, cx1, cy1 = s.clip
        px = e['px']
        if test and not (s8(e['c559']) > 0):
            if not s.following(e):
                return
        while True:                              # 0x6c28
            v_px = px[e['i']]
            while True:                          # 0x6c2a
                dxv = cx0 - e['X']
                if dxv <= 0:
                    if not (e['dra'] & 6):
                        return s.rest_5ec6(e)
                    return s.p2(e)
                cnt = e['cl'] - dxv
                for kk in range(max(cnt, 0)):
                    s.write(e['Xd'] + dxv + kk, e['Yd'], v_px)
                s.advance(e)
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    e['c559'] = (e['c559'] - 1) & 0xFF
                    return s.p3(e)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e):
                return

    def p2(s, e):
        px = e['px']
        if not (s8(e['c559']) > 0):
            if not s.following(e):
                return
            return s.p1(e, False)
        while True:                              # 0x6cc3
            v_px = px[e['i']]
            while True:                          # 0x6cc5
                for kk in range(e['cl']):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                s.advance(e)
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                if e['c56f'] <= 0:
                    e['c559'] = (e['c559'] - 1) & 0xFF
                    return s.p3(e)
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e):
                return

    def p3(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        if not (s8(e['c559']) > 0):
            if not s.following(e):
                return
        while True:                              # 0x6d3f
            v_px = px[e['i']]
            while True:                          # 0x6d41
                cnt = e['cl']
                t = e['X'] + cnt - 1 - cx1
                if t > 0:
                    cnt -= t
                for kk in range(cnt & 0xFFFF):
                    s.write(e['Xd'] + kk, e['Yd'], v_px)
                e['Yd'] -= 1
                while True:
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['Xd'] += 1
                        e['X'] += 1
                        if e['X'] > cx1:
                            return
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    if v >> 8:
                        break
                e['c571'] -= 1
                if e['c571'] <= 0:
                    return
                old = s8(e['c559'])
                e['c559'] = (e['c559'] - 1) & 0xFF
                if not (old - 1 > 0):
                    break
            if not s.following(e):
                return

    def rest_5ec6(s, e):
        bl, bh, px = e['bl'], e['bh'], e['px']
        X, Y, cl, ch, dl, dh, ah = e['Xd'], e['Yd'], e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        first = True
        while True:
            if not first or s8(e['c559']) > 0:
                while True:
                    v_px = px[e['i']]
                    for k in range(cl):
                        s.write(X + k, Y, v_px)
                    Y -= 1
                    while True:
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            cl = (cl - 1) & 0xFF
                            X += 1
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = dh + bl
                        dh = v & 0xFF
                        cl = (cl + (v >> 8)) & 0xFF
                        v = ah + bh
                        ah = v & 0xFF
                        if v >> 8:
                            break
                    e['c559'] = (e['c559'] - 1) & 0xFF
                    if e['c559'] == 0:
                        break
            first = False
            if not s.following(e):
                return


class Col5eD(Tete5e):
    """0x696c + 0x6db7 (columns)."""

    following = Col5cD.following
    column = Col5cD.column

    def routine(s, px, X, Y, X0, Y0, f4a6, f4a7, f55e, f55f, x565, y567, dra, bl, bh, Cp, Sp, xs, ys):
        cx0, cy0, cx1, cy1 = s.clip
        n = len(px)
        i = 0
        height = ys
        ch_ = xs
        dl = dh = 0
        if ch_:
            while True:
                v = dh + bh
                dh = v & 0xFF
                height = (height + (v >> 8)) & 0xFFFF
                v = dl + bl
                dl = v & 0xFF
                c = v >> 8
                old = s8(ch_)
                ch_ = (ch_ - c) & 0xFF
                if not (old - c > 0):
                    break
        height = (height + 1) & 0xFFFF
        if X - cx0 < 0:
            k = ceil_div(((cx0 - X) << 8) - f4a6, bl)
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            d = (v >> 8) & 0xFFFF
            X += d
            x565 += d
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y -= (v >> 8) & 0xFFFF
            dra |= 1
        a = Y - cy1
        if a > 0 and a - height > 0:
            k = ceil_div(((a - height) << 8) - f4a7, bh)
            v = k * bh + f4a7
            f4a7 = v & 0xFF
            Y -= (v >> 8) & 0xFFFF
            v = k * bl + f4a6
            f4a6 = v & 0xFF
            d = (v >> 8) & 0xFFFF
            X += d
            x565 += d
            dra |= 8
        c56f = cx1 + 1 - X
        if c56f <= 0:
            return
        fx = X0 + ((((n & 0xFFFF) * Cp + f55e) >> 8) & 0xFFFF)
        if fx < cx0:
            return
        if fx > cx1:
            dra |= 4
        c571 = Y + 1 - cy0
        if c571 <= 0:
            return
        fy = Y0 - (((((n & 0xFFFF) * Sp + f55f) >> 8) + height) & 0xFFFF)
        if fy > cy1:
            return
        if fy < cy0:
            dra |= 2
        if dra & 9:
            q, f55e, c558 = skip_pixels(x565, f4a6, f55e, Cp)
            i += q
            n -= q
            if n <= 0:
                return
        else:
            v = f55e + (Cp & 0xFF)
            f55e = v & 0xFF
            c558 = ((Cp >> 8) + (v >> 8)) & 0xFF
        cl = ys
        al = xs
        ah = f4a7
        ch = ah
        dl = f4a6
        dh = dl
        if al:
            while True:
                v = ah + bh
                ah = v & 0xFF
                cl = (cl + (v >> 8)) & 0xFF
                v = dh + bl
                dh = v & 0xFF
                c = v >> 8
                old = s8(al)
                al = (al - c) & 0xFF
                if not (old - c > 0):
                    break
        e = dict(px=px, i=i, n=n, f55e=f55e, c558=c558, Xd=X, Yd=Y, Y=Y, cl=cl, ch=ch, dl=dl, dh=dh, ah=ah,
                 c56f=c56f, c571=c571, dra=dra, bl=bl, bh=bh, Cp=Cp)
        if dra & 2:
            c571 -= cl + 1
            e['c571'] = c571
            if c571 < 0:
                return s.p3(e)
        if Y > cy1:
            return s.p1(e)
        return s.p2(e)

    def p1(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        e['Yd'] = cy1
        if e['c558'] == 0:
            if not s.following(e):
                return
        while True:                              # 0x7026
            v_px = px[e['i']]
            while True:                          # 0x7028
                if e['Y'] <= cy1:
                    return s.p2(e)
                cnt = e['cl'] - (e['Y'] - cy1)
                if cnt > 0:
                    s.column(e['Xd'], e['Yd'], cnt & 0xFF, v_px)
                e['Xd'] += 1
                while True:
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['c571'] -= 1
                        e['Y'] -= 1
                        if e['Y'] < cy1:
                            e['Yd'] -= 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] == 0:
                    return
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def p2(s, e):
        bl, bh, px = e['bl'], e['bh'], e['px']
        if not (e['dra'] & 6):
            return s.rest_5f5a(e)
        if e['c558'] == 0:
            if not s.following(e):
                return
        while True:                              # 0x70c5
            v_px = px[e['i']]
            while True:                          # 0x70c7
                s.column(e['Xd'], e['Yd'], e['cl'], v_px)
                e['Xd'] += 1
                while True:
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['c571'] -= 1
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['Yd'] -= 1
                        e['Y'] -= 1
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                if e['c571'] <= 0:
                    if not (e['dra'] & 2):
                        return
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    return s.p3(e)
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def p3(s, e):
        cx0, cy0, cx1, cy1 = s.clip
        bl, bh, px = e['bl'], e['bh'], e['px']
        bp = e['Y']
        if not (s8(e['c558']) > 0):
            if not s.following(e):
                return
        while True:                              # 0x714f
            v_px = px[e['i']]
            while True:                          # 0x7151
                b, y, k = bp, e['Yd'], e['cl']
                while b >= cy0:
                    s.write(e['Xd'], y, v_px)
                    y -= 1
                    b -= 1
                    old = s8(k)
                    k = (k - 1) & 0xFF
                    if not (old - 1 > 0):
                        break
                e['Xd'] += 1
                e['c56f'] -= 1
                if e['c56f'] <= 0:
                    return
                while True:
                    v = e['ch'] + bh
                    e['ch'] = v & 0xFF
                    if v >> 8:
                        e['cl'] = (e['cl'] - 1) & 0xFF
                        e['Yd'] -= 1
                        bp -= 1
                        if bp < cy0:
                            return
                    v = e['dl'] + bl
                    e['dl'] = v & 0xFF
                    if v >> 8:
                        break
                while True:
                    v = e['ah'] + bh
                    e['ah'] = v & 0xFF
                    e['cl'] = (e['cl'] + (v >> 8)) & 0xFF
                    v = e['dh'] + bl
                    e['dh'] = v & 0xFF
                    if v >> 8:
                        break
                e['c558'] = (e['c558'] - 1) & 0xFF
                if e['c558'] == 0:
                    break
            if not s.following(e):
                return

    def rest_5f5a(s, e):
        bl, bh, px = e['bl'], e['bh'], e['px']
        X, Y, cl, ch, dl, dh, ah = e['Xd'], e['Yd'], e['cl'], e['ch'], e['dl'], e['dh'], e['ah']
        while True:
            if e['c558'] != 0:
                while True:
                    v_px = px[e['i']]
                    s.column(X, Y, cl, v_px)
                    X += 1
                    while True:
                        v = ch + bh
                        ch = v & 0xFF
                        if v >> 8:
                            cl = (cl - 1) & 0xFF
                            Y -= 1
                        v = dl + bl
                        dl = v & 0xFF
                        if v >> 8:
                            break
                    while True:
                        v = ah + bh
                        ah = v & 0xFF
                        cl = (cl + (v >> 8)) & 0xFF
                        v = dh + bl
                        dh = v & 0xFF
                        if v >> 8:
                            break
                    e['c558'] = (e['c558'] - 1) & 0xFF
                    if e['c558'] == 0:
                        break
            if not s.following(e):
                return


# (drawing, segments ?) -> class
TRACES = {("41", True): Seg41D, ("41", False): Col41D, ("42", True): Seg42D, ("42", False): Col42D,
          ("5c", True): Seg5cD, ("5c", False): Col5cD, ("5e", True): Seg5eD, ("5e", False): Col5eD}
