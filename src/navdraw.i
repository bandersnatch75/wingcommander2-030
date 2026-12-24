; navdraw.i - TM.DRV's point, frame, segment and ellipse (WC1's pilots.i, the same driver's algorithms ; models pilots.py
; tm_point, tm_frame, tm_line with _line_clipped, tm_ellipse) on the navigation map's 8-bit pages (navmap.i). The surface :
; p_surf -> a descriptor of navmap.i (+0 the pixels, 320 bytes a line ; +4 x0, y0, x1, y1) ; arguments p_x, p_y, p_x2, p_y2, p_col.

; the descriptor p_surf -> s_base, s_clip
surface:
	move.l	a0,-(sp)
	move.l	p_surf,a0
	move.l	(a0)+,s_base
	move.l	(a0)+,s_clip
	move.l	(a0),s_clip+4
	move.l	(sp)+,a0
	rts
; d1.w = x, d2.w = y -> a0 = the pixel
pixel_addr:
	move.l	d2,-(sp)
	muls.w	#320,d2
	add.l	s_base,d2
	move.l	d2,a0
	add.w	d1,a0
	move.l	(sp)+,d2
	rts
; a0 = start, d0.w + 1 bytes (nothing if d0 < 0) of the colour d1.b
fill_bytes:
	addq.w	#1,d0
	ble.s	.f
.b:	move.b	d1,(a0)+
	subq.w	#1,d0
	bne.s	.b
.f:	rts

; Entry 12 (0x3762) : point (p_x, p_y) of colour p_col if it is inside the clipping.
tm_point:
	movem.l	d0-d2/a0-a1,-(sp)
	bsr	surface
	movem.w	p_x,d1-d2
	lea	s_clip,a1
	cmp.w	2(a1),d2
	blt.s	.f
	cmp.w	6(a1),d2
	bgt.s	.f
	cmp.w	(a1),d1
	blt.s	.f
	cmp.w	4(a1),d1
	bgt.s	.f
	bsr	pixel_addr
	move.b	p_col+1,(a0)
.f:	movem.l	(sp)+,d0-d2/a0-a1
	rts


; horizontal line d0..d2 (bounds included, inside the clipping) at y d3, colour d5.b
line_h:
	movem.w	d0-d2,-(sp)
	move.w	d0,d1
	move.w	d2,d0
	move.w	d3,d2
	bsr	pixel_addr
	movem.w	(sp)+,d0-d2
	sub.w	d0,d2
	bmi.s	.f
	movem.w	d0-d1,-(sp)
	move.w	d2,d0
	move.b	d5,d1
	bsr	fill_bytes
	movem.w	(sp)+,d0-d1
.f:	rts

; point (d1, d2) inside the clipping, colour d5.b
point_c:
	move.w	d1,d0
	bsr	pixel_addr
	move.b	d5,(a0)
	rts

; Entry 18 (0x3896) : outline (p_x, p_y) - (p_x2, p_y2), y compared doubled (16 bits).
tm_frame:
	movem.l	d2-d7/a2-a6,-(sp)
	bsr	surface
	move.b	p_col+1,d5
	lea	s_clip,a1
	move.w	p_x,d0
	cmp.w	4(a1),d0
	bgt	.f
	move.w	p_x2,d2
	cmp.w	(a1),d2
	blt	.f
	cmp.w	(a1),d0			; xs, xe
	bge.s	.a
	move.w	(a1),d0
.a:	cmp.w	4(a1),d2
	ble.s	.b
	move.w	4(a1),d2
.b:	move.w	d0,cd_xs
	move.w	d2,cd_xe
	move.w	p_y,d6
	add.w	d6,d6
	move.w	6(a1),d7
	add.w	d7,d7
	cmp.w	d7,d6
	bgt	.f			; 2 ya > 2 y1
	move.w	p_y2,d6
	add.w	d6,d6
	move.w	2(a1),d7
	add.w	d7,d7
	cmp.w	d7,d6
	blt	.f			; 2 yb < 2 y0
	move.w	p_y,d6			; top
	move.w	d6,d4
	add.w	d4,d4
	move.w	2(a1),d7
	add.w	d7,d7
	cmp.w	d7,d4
	blt.s	.h
	move.w	cd_xs,d0
	move.w	cd_xe,d2
	move.w	d6,d3
	bsr	line_h
	lea	s_clip,a1
	addq.w	#1,d6
	bra.s	.h2
.h:	move.w	2(a1),d6
.h2:	move.w	p_y2,d7			; bottom
	move.w	d7,d4
	add.w	d4,d4
	move.w	6(a1),d3
	add.w	d3,d3
	cmp.w	d3,d4
	bgt.s	.bs
	move.w	cd_xs,d0
	move.w	cd_xe,d2
	move.w	d7,d3
	bsr	line_h
	lea	s_clip,a1
	subq.w	#1,d7
	bra.s	.bs2
.bs:	move.w	6(a1),d7
.bs2:	move.w	p_x,d1			; left side
	cmp.w	(a1),d1
	blt.s	.dr
	cmp.w	d7,d6
	bgt.s	.f
	move.w	d6,d4
.cg:	move.w	d4,d2
	bsr	point_c
	addq.w	#1,d4
	cmp.w	d7,d4
	ble.s	.cg
	lea	s_clip,a1
.dr:	move.w	p_x2,d1			; right side
	cmp.w	4(a1),d1
	bgt.s	.f
	move.w	d6,d4
	cmp.w	d7,d4
	bgt.s	.f
.cd:	move.w	d4,d2
	bsr	point_c
	addq.w	#1,d4
	cmp.w	d7,d4
	ble.s	.cd
.f:	movem.l	(sp)+,d2-d7/a2-a6
	rts

; Entry 19 (0x401d) : outline of an ellipse of centre (p_x, p_y), radii p_x2, p_y2, colour p_col
; (midpoint, two regions, computations on 32 bits : like pilots.py) ; at each step, the 4 symmetric
; points, each if it is inside the clipping ; zero radius : segment (x - rx, y - ry) - (x + rx, y + ry)
tm_ellipse:
	tst.w	p_x2
	beq.s	.seg
	tst.w	p_y2
	bne.s	.e
.seg:	move.w	p_x,d0			; (entry 14)
	move.w	p_x2,d1
	sub.w	d1,p_x
	add.w	d0,d1
	move.w	d1,p_x2
	move.w	p_y,d0
	move.w	p_y2,d1
	sub.w	d1,p_y
	add.w	d0,d1
	move.w	d1,p_y2
	bra	tm_line
.e:	movem.l	d2-d7/a2-a6,-(sp)
	bsr	surface
	move.b	p_col+1,d5
	move.w	p_x2,d0
	muls	d0,d0
	move.l	d0,el_a2
	move.w	p_y2,d0
	muls	d0,d0
	move.l	d0,el_b2
	move.l	el_a2,d0
	add.l	d0,d0
	move.l	d0,el_a2x2
	move.l	el_b2,d0
	add.l	d0,d0
	move.l	d0,el_b2x2
	clr.w	el_dx
	move.w	p_y2,el_dy
	move.w	p_y2,el_bx
	clr.l	el_px
	move.w	p_y2,d1
	ext.l	d1
	move.l	el_a2x2,d0
	muls.l	d1,d0
	move.l	d0,el_py
	move.l	el_a2,d0		; p = a2 / 4 + b2 - a2 ry
	asr.l	#2,d0
	add.l	el_b2,d0
	move.l	el_a2,d2
	muls.l	d1,d2
	sub.l	d2,d0
	move.l	d0,el_p
.r1:	move.l	el_px,d0		; region 1 : while px < py
	sub.l	el_py,d0
	bpl.s	.r2
	bsr	.four
	tst.l	el_p
	bmi.s	.s1
	subq.w	#1,el_dy
	subq.w	#1,el_bx
	move.l	el_a2x2,d0
	sub.l	d0,el_py
	move.l	el_py,d0
	sub.l	d0,el_p
.s1:	addq.w	#1,el_dx
	move.l	el_b2x2,d0
	add.l	d0,el_px
	move.l	el_px,d0
	add.l	el_b2,d0
	add.l	d0,el_p
	bra.s	.r1
.r2:	move.l	el_a2,d0		; region 2
	sub.l	el_b2,d0
	move.l	d0,d1
	asr.l	#1,d1
	add.l	d1,d0
	sub.l	el_px,d0
	sub.l	el_py,d0
	asr.l	#1,d0
	add.l	d0,el_p
.l2:	bsr.s	.four
	tst.l	el_p
	bpl.s	.s2
	addq.w	#1,el_dx
	move.l	el_b2x2,d0
	add.l	d0,el_px
	move.l	el_px,d0
	add.l	d0,el_p
.s2:	subq.w	#1,el_dy
	move.l	el_a2x2,d0
	sub.l	d0,el_py
	move.l	el_py,d0
	sub.l	el_a2,d0
	sub.l	d0,el_p
	subq.w	#1,el_bx
	bpl.s	.l2
	movem.l	(sp)+,d2-d7/a2-a6
	rts
.four:				; 4 points (x +- dx, y +- dy) inside the clipping
	lea	s_clip,a1
	move.w	p_x,d6
	add.w	el_dx,d6
	bsr.s	.col
	move.w	p_x,d6
	sub.w	el_dx,d6
.col:	cmp.w	(a1),d6
	blt.s	.cf
	cmp.w	4(a1),d6
	bgt.s	.cf
	move.w	p_y,d7
	add.w	el_dy,d7
	bsr.s	.pt
	move.w	p_y,d7
	sub.w	el_dy,d7
.pt:	cmp.w	2(a1),d7
	blt.s	.cf
	cmp.w	6(a1),d7
	bgt.s	.cf
	move.w	d6,d1
	move.w	d7,d2
	move.w	d6,d0
	bsr	pixel_addr
	move.b	d5,(a0)
	lea	s_clip,a1
.cf:	rts

; Entry 14 (0x3a12) : segment (p_x, p_y) - (p_x2, p_y2) ; horizontal and vertical clipped ;
; oblique inside the clipping : steps of the original (0x3c32) ; oblique to clip : not modelled.
tm_line:
	movem.l	d2-d7/a2-a6,-(sp)
	bsr	surface
	move.b	p_col+1,d5
	lea	s_clip,a1
	movem.w	p_x,d0-d1		; xa, ya
	movem.w	p_x2,d2-d3		; xb, yb
	cmp.w	d3,d1			; ya >= yb : swap
	blt.s	.o
	exg	d0,d2
	exg	d1,d3
.o:	move.w	d1,d4
	add.w	d4,d4
	move.w	6(a1),d6
	add.w	d6,d6
	cmp.w	d6,d4
	bgt	.f
	move.w	d3,d4
	add.w	d4,d4
	move.w	2(a1),d6
	add.w	d6,d6
	cmp.w	d6,d4
	blt	.f
	move.w	d0,d6			; mi, ma
	move.w	d2,d7
	cmp.w	d7,d6
	ble.s	.m
	exg	d6,d7
.m:	cmp.w	4(a1),d6
	bgt	.f
	cmp.w	(a1),d7
	blt	.f
	cmp.w	d3,d1
	bne.s	.v
	cmp.w	(a1),d6			; horizontal
	bge.s	.h1
	move.w	(a1),d6
.h1:	cmp.w	4(a1),d7
	ble.s	.h2
	move.w	4(a1),d7
.h2:	move.w	d6,d0
	move.w	d7,d2
	move.w	d1,d3
	bsr	line_h
	bra	.f
.v:	cmp.w	d2,d0
	bne.s	.ob
	cmp.w	(a1),d0			; vertical
	blt	.f
	cmp.w	4(a1),d0
	bgt	.f
	move.w	d1,d4
	cmp.w	2(a1),d4
	bge.s	.v1
	move.w	2(a1),d4
.v1:	move.w	d3,d7
	cmp.w	6(a1),d7
	ble.s	.v2
	move.w	6(a1),d7
.v2:	move.w	d0,d1
.vl:	cmp.w	d7,d4
	bgt	.f
	move.w	d4,d2
	bsr	point_c
	addq.w	#1,d4
	bra.s	.vl
.ob:	cmp.w	(a1),d0			; oblique : entirely inside the clipping ?
	blt	.nm
	cmp.w	4(a1),d0
	bgt	.nm
	cmp.w	(a1),d2
	blt	.nm
	cmp.w	4(a1),d2
	bgt	.nm
	cmp.w	6(a1),d3
	bgt	.nm
	cmp.w	2(a1),d1
	blt	.nm
	move.w	d0,d6
	sub.w	d2,d6			; e6a = xa - xb
	moveq	#1,d7			; step in x
	tst.w	d6
	ble.s	.ps
	moveq	#-1,d7
	bra.s	.ab
.ps:	neg.w	d6
.ab:	move.w	d3,d4
	sub.w	d1,d4			; dy
	move.w	d0,cd_xs		; x
	move.w	d1,cd_xe		; y
	cmp.w	d4,d6
	bhs.s	.xm
	move.w	d4,d3			; dy > dx : n = dy, acc = dy >> 1
	move.w	d4,d0
	lsr.w	#1,d0
.yl:	movem.w	d0/d3,-(sp)
	movem.w	cd_xs,d1-d2
	bsr	point_c
	movem.w	(sp)+,d0/d3
	subq.w	#1,d3
	bmi.s	.f
	addq.w	#1,cd_xe
	add.w	d6,d0
	cmp.w	d4,d0
	blt.s	.yl
	sub.w	d4,d0
	add.w	d7,cd_xs
	bra.s	.yl
.xm:	move.w	d6,d3			; n = dx, acc = dx >> 1
	move.w	d6,d0
	lsr.w	#1,d0
.xl:	movem.w	d0/d3,-(sp)
	movem.w	cd_xs,d1-d2
	bsr	point_c
	movem.w	(sp)+,d0/d3
	subq.w	#1,d3
	bmi.s	.f
	add.w	d7,cd_xs
	add.w	d4,d0
	cmp.w	d6,d0
	blt.s	.xl
	sub.w	d6,d0
	addq.w	#1,cd_xe
	bra.s	.xl
.f:	movem.l	(sp)+,d2-d7/a2-a6
	rts
.nm:	bsr	line_clipped		; (oblique, crossing the clipping)
	bra	.f

; TM.DRV 0x3ce7 : d0-d3 = xa, ya, xb, yb (ya < yb), a1 = s_clip, d5.b = colour : an oblique segment crossing the
; clipping : steep (dy > dx : 0x3cf5) or shallow (0x3eaa) ; the part before the clipping skipped by 16-bit
; products and divisions (the accumulator of Bresenham carried on), then the steps counted to the clipping's
; edge (model : pilots._line_clipped).
line_clipped:
	movem.w	(a1),d4/d6-d7/a2	; (x0, y0, x1, y1)
	movem.w	d4/d6-d7,lc_x0
	move.w	a2,lc_y1
	movem.w	d0-d3,lc_xa		; xa, ya, xb, yb
	move.w	d0,d4
	sub.w	d2,d4
	move.w	d4,lc_sgn		; xa - xb
	moveq	#1,d6			; inc
	tst.w	d4
	ble.s	.p
	moveq	#-1,d6
	neg.w	d4
.p:	neg.w	d4
	move.w	d6,lc_inc
	move.w	d4,lc_dxa		; |xa - xb|
	move.w	d3,d6
	sub.w	d1,d6
	move.w	d6,lc_dy		; yb - ya
	cmp.w	d6,d4
	bhs	.shallow
	; --- steep
	move.w	d4,lc_cnt
	move.w	d6,lc_cx
	lsr.w	#1,d6
	move.w	d6,lc_bx
	move.w	d6,lc_b0
	move.w	d0,lc_x
	move.w	d1,lc_y
	cmp.w	lc_y0,d1
	bge	.s1
	move.w	lc_y0,d4		; a = y0 - y
	sub.w	d1,d4
	sub.w	d4,lc_cx
	bmi	.f
	mulu.w	lc_dxa,d4
	divu.w	lc_dy,d4		; q (low), r (high)
	move.w	d4,d0
	muls.w	lc_inc,d0
	add.w	d0,lc_x
	sub.w	d4,lc_cnt
	swap	d4
	add.w	d4,lc_bx
	move.w	lc_bx,d0
	cmp.w	lc_dy,d0
	blt.s	.s0
	sub.w	lc_dy,d0
	move.w	d0,lc_bx
	move.w	lc_inc,d0
	add.w	d0,lc_x
	subq.w	#1,lc_cnt
.s0:	move.w	lc_y0,lc_y
	move.w	lc_x,d0
	tst.w	lc_sgn
	ble.s	.s0b
	cmp.w	lc_x0,d0
	blt	.f
	bra	.s1
.s0b:	cmp.w	lc_x1,d0
	bgt	.f
.s1:	tst.w	lc_sgn			; x clipped at the start ?
	bmi.s	.s1n
	move.w	lc_x,d0
	sub.w	lc_x1,d0
	move.w	lc_xa,d4
	sub.w	lc_x1,d4
	bra.s	.s1c
.s1n:	move.w	lc_x0,d0
	sub.w	lc_x,d0
	move.w	lc_x0,d4
	sub.w	lc_xa,d4
.s1c:	tst.w	d0
	ble	.s2
	move.w	lc_b0,lc_bx
	move.w	lc_dy,lc_cx
	move.w	lc_ya,lc_y
	mulu.w	lc_dy,d4		; a x dy / dxa
	divu.w	lc_dxa,d4
	move.l	d4,d0
	swap	d0			; r
	add.w	lc_bx,d0
	cmp.w	lc_dy,d0
	blo.s	.s1d
	addq.w	#1,d4			; di
.s1d:	moveq	#0,d0
	move.w	d4,d0
	mulu.w	lc_dxa,d0
	moveq	#0,d1
	move.w	lc_bx,d1
	add.l	d1,d0
	divu.w	lc_dy,d0
	clr.w	d0
	swap	d0			; (di x dxa + bx) % dy
	divu.w	lc_dxa,d0
	sub.w	d0,d4			; di - q2
	swap	d0
	move.w	d0,lc_bx
	sub.w	d4,lc_cx
	bmi	.f
	add.w	d4,lc_y
	move.w	lc_y,d0
	cmp.w	lc_y1,d0
	bgt	.f
	move.w	lc_x1,lc_x
	tst.w	lc_sgn
	bge.s	.s2
	move.w	lc_x0,lc_x
.s2:	move.w	lc_cnt,d0		; the steps in x left
	move.w	lc_xb,d1
	cmp.w	lc_x0,d1
	bge.s	.s2a
	sub.w	lc_x0,d1
	add.w	d1,d0
	bra.s	.s2c
.s2a:	cmp.w	lc_x1,d1
	ble.s	.s2c
	sub.w	lc_x1,d1
	sub.w	d1,d0
.s2c:	move.w	d0,lc_lim
	move.w	lc_yb,d0
	sub.w	lc_y1,d0
	ble.s	.sl
	sub.w	d0,lc_cx
.sl:	movem.w	lc_x,d1-d2		; (x, y)
	bsr	point_c
	subq.w	#1,lc_cx
	bmi	.f
	addq.w	#1,lc_y
	move.w	lc_bx,d0
	add.w	lc_dxa,d0
	move.w	d0,lc_bx
	cmp.w	lc_dy,d0
	blt.s	.sl
	subq.w	#1,lc_lim
	bmi	.f
	sub.w	lc_dy,d0
	move.w	d0,lc_bx
	move.w	lc_inc,d0
	add.w	d0,lc_x
	bra.s	.sl
	; --- shallow
.shallow:
	move.w	d4,lc_cx
	lsr.w	#1,d4
	move.w	d4,lc_bx
	move.w	d4,lc_b0
	move.w	d0,lc_x
	move.w	d1,lc_y
	tst.w	lc_sgn
	bmi.s	.h0n
	move.w	d0,d4
	sub.w	lc_x1,d4
	bra.s	.h0c
.h0n:	move.w	lc_x0,d4
	sub.w	d0,d4
.h0c:	tst.w	d4
	ble.s	.h1
	sub.w	d4,lc_cx
	bmi	.f
	mulu.w	lc_dy,d4
	divu.w	lc_dxa,d4
	add.w	d4,lc_y
	swap	d4
	add.w	lc_bx,d4
	cmp.w	lc_dxa,d4
	blt.s	.h0d
	sub.w	lc_dxa,d4
	addq.w	#1,lc_y
.h0d:	move.w	d4,lc_bx
	move.w	lc_y,d0
	cmp.w	lc_y1,d0
	bgt	.f
	move.w	lc_x0,lc_x
	tst.w	lc_sgn
	ble.s	.h1
	move.w	lc_x1,lc_x
.h1:	move.w	lc_y,d0			; clipped at the top ?
	cmp.w	lc_y0,d0
	bge	.h2
	move.w	lc_xa,lc_x
	move.w	lc_ya,lc_y
	move.w	lc_b0,lc_bx
	move.w	lc_dxa,lc_cx
	move.w	lc_y0,d4
	sub.w	lc_ya,d4
	mulu.w	lc_dxa,d4		; a x dxa / dy
	divu.w	lc_dy,d4
	move.l	d4,d0
	swap	d0
	add.w	lc_bx,d0
	cmp.w	lc_dxa,d0
	blo.s	.h1d
	addq.w	#1,d4			; si
.h1d:	moveq	#0,d0
	move.w	d4,d0
	mulu.w	lc_dy,d0
	moveq	#0,d1
	move.w	lc_bx,d1
	add.l	d1,d0
	divu.w	lc_dxa,d0
	clr.w	d0
	swap	d0			; (si x dy + bx) % dxa
	divu.w	lc_dy,d0
	sub.w	d0,d4
	swap	d0
	move.w	d0,lc_bx
	sub.w	d4,lc_cx
	bmi	.f
	move.w	d4,d0
	muls.w	lc_inc,d0
	add.w	d0,lc_x
	move.w	lc_x,d0
	tst.w	lc_sgn
	ble.s	.h1e
	cmp.w	lc_x0,d0
	blt	.f
	bra.s	.h1f
.h1e:	cmp.w	lc_x1,d0
	bgt	.f
.h1f:	move.w	lc_y0,lc_y
.h2:	move.w	lc_x0,d0		; the columns left
	sub.w	lc_xb,d0
	ble.s	.h2a
	sub.w	d0,lc_cx
.h2a:	move.w	lc_xb,d0
	sub.w	lc_x1,d0
	ble.s	.hl
	sub.w	d0,lc_cx
.hl:	movem.w	lc_x,d1-d2
	bsr	point_c
	subq.w	#1,lc_cx
	bmi.s	.f
	move.w	lc_inc,d0
	add.w	d0,lc_x
	move.w	lc_bx,d0
	add.w	lc_dy,d0
	move.w	d0,lc_bx
	cmp.w	lc_dxa,d0
	blt.s	.hl
	sub.w	lc_dxa,d0
	move.w	d0,lc_bx
	addq.w	#1,lc_y
	move.w	lc_y,d0
	cmp.w	lc_y1,d0
	ble.s	.hl
.f:	rts

	section	bss
lc_x0:		ds.w	1		; (the clipping)
lc_y0:		ds.w	1
lc_x1:		ds.w	1
lc_y1:		ds.w	1
lc_xa:		ds.w	1		; (the segment)
lc_ya:		ds.w	1
lc_xb:		ds.w	1
lc_yb:		ds.w	1
lc_x:		ds.w	1		; (the point)
lc_y:		ds.w	1
lc_sgn:		ds.w	1
lc_inc:		ds.w	1
lc_dxa:		ds.w	1
lc_dy:		ds.w	1
lc_cx:		ds.w	1
lc_bx:		ds.w	1
lc_b0:		ds.w	1
lc_cnt:		ds.w	1
lc_lim:		ds.w	1
	section	text

; Entry 7 (0x14a0) / 8 (0x1636, p_rest <> 0) : rectangle of image p_img / p_idx at (p_x, p_y),
; clipped, copy of the screen into the far buffer p_buf (lines of the width of the image), or

	section	bss
p_surf:		ds.l	1
p_x:		ds.w	1		; (p_x, p_y consecutive)
p_y:		ds.w	1
p_x2:		ds.w	1
p_y2:		ds.w	1
p_col:		ds.w	1
s_base:		ds.l	1
s_clip:		ds.w	4
el_a2:		ds.l	1		; tm_ellipse : rx^2, ry^2, their doubles, px, py, p ; dx, dy, count
el_b2:		ds.l	1
el_a2x2:	ds.l	1
el_b2x2:	ds.l	1
el_px:		ds.l	1
el_py:		ds.l	1
el_p:		ds.l	1
el_dx:		ds.w	1
el_dy:		ds.w	1
el_bx:		ds.w	1
cd_xs:		ds.w	1
cd_xe:		ds.w	1
	section	text
