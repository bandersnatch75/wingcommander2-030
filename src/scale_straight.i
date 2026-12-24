; scale_straight.i - angles 0, 90, 180, 270 of SUPERTM.DRV (all scales, four mirrors), to the
; pixel (included by scale.i). Specification : tools-py/wc/scale.py (axis, axis_90_enlarged,
; _Q_REDUC, _Q_ENL, _fill, _quarter_enlarged_cut).
; Each axis is a table of screen intervals [a, b[ by index in the image (dr_tx : screen
; columns, dr_ty : lines) ; at 0 degree, column c of the image goes to x, line r to y ; at 90,
; transposed (line r -> x, column c -> y). The drawing fills the rectangles, limited to the clip
; rectangle. At 90 degrees enlarged, an image that overflows : number of pixels left in a
; segment tested as a signed byte (the original does not draw segments of 128 pixels or more,
; except the pixel cut by the arrival edge, with the first one's value : _quarter_enlarged_cut).

	section	text

rot_straight:
	clr.w	scl_nboite
	move.l	a0,ev_img
	move.w	scl_angle,d0
	move.w	scl_flags,d1
	and.w	#$30,d1
	cmp.w	#180,d0
	blo.s	.a
	sub.w	#180,d0
	eor.w	#$30,d1
.a:	move.w	d1,dr_f
	move.w	(a0),d2			; right
	move.w	2(a0),d3		; left
	move.w	4(a0),d4		; top
	move.w	6(a0),d5		; bottom
	move.w	d3,dr_W
	add.w	d2,dr_W
	addq.w	#1,dr_W			; width = left + right + 1
	move.w	d4,dr_H
	add.w	d5,dr_H
	addq.w	#1,dr_H			; height = top + bottom + 1
	clr.w	dr_quarter
	tst.w	d0
	bne	.q90
	; 0 degree : columns in x (left / right, mirror $10), lines in y (top / bottom, $20)
	clr.w	dr_tr
	move.w	scl_x,d0
	move.w	d3,d1			; (front : left, back : right)
	moveq	#$10,d7
	and.w	dr_f,d7
	beq.s	.x0
	move.w	d2,d1
.x0:	move.w	dr_W,d6
	lea	dr_tx,a1
	movem.l	d2-d5,-(sp)
	bsr	dr_axis
	movem.l	(sp)+,d2-d5
	move.w	scl_y,d0
	move.w	d4,d1
	moveq	#$20,d7
	and.w	dr_f,d7
	beq.s	.y0
	move.w	d5,d1
.y0:	move.w	dr_H,d6
	lea	dr_ty,a1
	bsr	dr_axis
	bra	.tables
.q90:	move.w	#1,dr_tr		; 90 degrees : lines of the image in x, columns in y
	move.w	dr_f,d0
	lsr.w	#2,d0			; (flags / $10 x 4 : entry of the tables of 4 bytes)
	cmp.w	#$100,scl_s
	bhs	.q90a
	lea	dr_qreduc,a2		; reduction : _Q_REDUC (ex, mx, ey, my)
	add.w	d0,a2
	move.w	scl_x,d0		; x : (top, bottom) or (bottom, top), mirror
	move.w	d4,d1
	tst.b	(a2)
	beq.s	.r1
	move.w	d5,d1
.r1:	move.w	d5,dr_e2
	tst.b	(a2)
	beq.s	.r1b
	move.w	d4,dr_e2
.r1b:	moveq	#0,d7
	move.b	1(a2),d7
	beq.s	.r2
	move.w	dr_e2,d1		; (mirror : the back extent)
.r2:	move.w	dr_H,d6
	lea	dr_tx,a1
	movem.l	d2-d5/a2,-(sp)
	bsr	dr_axis
	movem.l	(sp)+,d2-d5/a2
	move.w	scl_y,d0		; y : (left, right) or (right, left), mirror
	move.w	d3,d1
	tst.b	2(a2)
	beq.s	.r3
	move.w	d2,d1
.r3:	move.w	d2,dr_e2
	tst.b	2(a2)
	beq.s	.r3b
	move.w	d3,dr_e2
.r3b:	moveq	#0,d7
	move.b	3(a2),d7
	beq.s	.r4
	move.w	dr_e2,d1
.r4:	move.w	dr_W,d6
	lea	dr_ty,a1
	bsr	dr_axis
	bra	.tables
.q90a:	lea	dr_qagr,a2		; enlargement : _Q_ENL (ex, rx, ey, ry)
	add.w	d0,a2
	move.w	scl_x,d0		; x : (top, bottom)[ex] + 1, back rx
	move.w	d4,d1
	tst.b	(a2)
	beq.s	.g1
	move.w	d5,d1
.g1:	addq.w	#1,d1
	move.w	dr_H,d6
	moveq	#0,d7
	move.b	1(a2),d7
	lea	dr_tx,a1
	movem.l	d2-d5/a2,-(sp)
	bsr	dr_axe90
	movem.l	(sp)+,d2-d5/a2
	move.w	scl_y,d0		; y : (left, right)[ey], back ry
	move.w	d3,d1
	tst.b	2(a2)
	beq.s	.g2
	move.w	d2,d1
.g2:	move.w	d1,d5
	mulu	scl_s,d5
	and.w	#$ff,d5
	move.w	d5,dr_acc		; starting fraction (for the overflow case)
	move.w	dr_W,d6
	moveq	#0,d7
	move.b	3(a2),d7
	move.w	d7,dr_back
	lea	dr_ty,a1
	bsr	dr_axe90
	move.w	#1,dr_quarter
	; box (monotonic intervals : first and last) ; reject ; tables limited to the rectangle
.tables:
	lea	dr_tx,a1
	move.w	dr_tr,d0
	move.w	dr_W,d6			; (x : columns at 0 degree, lines at 90)
	tst.w	d0
	beq.s	.t1
	move.w	dr_H,d6
.t1:	bsr	dr_bounds
	move.w	d0,dr_bx0
	move.w	d1,dr_bx1
	lea	dr_ty,a1
	move.w	dr_H,d6
	tst.w	dr_tr
	beq.s	.t2
	move.w	dr_W,d6
.t2:	bsr	dr_bounds
	move.w	d0,d2
	move.w	d1,d3
	move.w	dr_bx0,d0
	move.w	dr_bx1,d1
	exg	d1,d2			; (d0, d1) - (d2, d3)
	bsr	scl_box_rect
	bne	.over
	tst.w	dr_quarter		; 90 degrees enlarged : overflows ?
	beq.s	.tr
	move.w	d4,dr_quarter
.tr:	lea	dr_tx,a1
	lea	dr_txc,a2
	move.w	dr_W,d6
	tst.w	dr_tr
	beq.s	.t3
	move.w	dr_H,d6
.t3:	move.w	scl_clip,d0
	move.w	scl_clip+4,d1
	addq.w	#1,d1
	bsr	dr_clamp
	lea	dr_ty,a1
	lea	dr_tyc,a2
	move.w	dr_H,d6
	tst.w	dr_tr
	beq.s	.t4
	move.w	dr_W,d6
.t4:	move.w	scl_clip+2,d0
	move.w	scl_clip+6,d1
	addq.w	#1,d1
	bsr	dr_clamp
	; segments
	move.l	ev_img,a0
	lea	8(a0),a6
	ifeq	SCL_BPP-2
	move.l	scl_palette,a3
	endc
.seg:	move.w	(a6),d7			; n
	beq	.over
	lea	6(a6),a1		; pixels
	move.w	4(a6),d0
	move.l	ev_img,a0
	add.w	4(a0),d0		; r = y + top
	move.w	2(a6),d1
	add.w	2(a0),d1		; c0 = x + left
	tst.w	dr_tr
	bne.s	.t90
	bsr	dr_seg0
	bra.s	.next
.t90:	tst.w	dr_quarter
	beq.s	.t90n
	bsr	dr_seg90d
	bra.s	.next
.t90n:	bsr	dr_seg90
.next:	move.w	(a6),d0
	addq.w	#1,d0
	and.w	#-2,d0
	lea	6(a6,d0.w),a6
	bra	.seg
.over:	rts

; Axis at 0 degree (and 90 in reduction) : d0 = p, d1 = extent E (front, or back if mirror),
; d6 = n, d7 <> 0 : mirror, a1 = table (n pairs of words a, b). P = E x s ; start d0 - (P >> 8),
; fraction -P & $ff ; index i : [(i x s + acc) >> 8, ((i + 1) x s + acc) >> 8[ ; mirror : from
; the bound rb = start + ((n x s + acc) >> 8) + 1 (reduction) or - 1 (enlargement), backwards.
dr_axis:
	moveq	#0,d3
	move.w	scl_s,d3
	ext.l	d1
	muls	d3,d1			; P
	move.l	d1,d2
	asr.l	#8,d2
	sub.w	d2,d0			; start
	neg.l	d1
	and.l	#$ff,d1			; acc
	tst.w	d7
	bne.s	.m
	subq.w	#1,d6
	bmi.s	.f
.l:	move.l	d1,d2
	lsr.l	#8,d2
	add.w	d0,d2
	move.w	d2,(a1)+
	add.l	d3,d1
	move.l	d1,d2
	lsr.l	#8,d2
	add.w	d0,d2
	move.w	d2,(a1)+
	dbra	d6,.l
.f:	rts
.m:	moveq	#0,d2			; rb
	move.w	d6,d2
	mulu	d3,d2
	add.l	d1,d2
	lsr.l	#8,d2
	add.w	d0,d2
	addq.w	#1,d2
	cmp.w	#$100,d3
	blo.s	.m1
	subq.w	#2,d2
.m1:	addq.w	#1,d2			; rb + 1
	subq.w	#1,d6
	bmi.s	.f
.ml:	move.l	d1,d4			; (rb + 1 - b, rb + 1 - a)
	add.l	d3,d4
	lsr.l	#8,d4
	move.w	d2,d5
	sub.w	d4,d5
	move.w	d5,(a1)+
	move.l	d1,d4
	lsr.l	#8,d4
	move.w	d2,d5
	sub.w	d4,d5
	move.w	d5,(a1)+
	add.l	d3,d1
	dbra	d6,.ml
	rts

; Axis at 90 degrees in enlargement : d0 = p, d1 = E + plus1, d6 = n, d7 <> 0 : back, a1 =
; table. P = (E + plus1) x s ; start d0 - (P >> 8), fraction P & $ff (not inverted) ; A(i) =
; (i x s + acc) >> 8 ; [d + A(i), d + A(i+1)[, or going back [S - A(i+1), S - A(i)[, S = d + A(n).
dr_axe90:
	moveq	#0,d3
	move.w	scl_s,d3
	ext.l	d1
	muls	d3,d1
	move.l	d1,d2
	asr.l	#8,d2
	sub.w	d2,d0			; start
	and.l	#$ff,d1			; acc
	tst.w	d7
	beq.s	.n
	moveq	#0,d2			; S = start + A(n)
	move.w	d6,d2
	mulu	d3,d2
	add.l	d1,d2
	lsr.l	#8,d2
	add.w	d2,d0
.n:	subq.w	#1,d6
	bmi.s	.f
.l:	move.l	d1,d2
	lsr.l	#8,d2			; A(i)
	move.l	d1,d4
	add.l	d3,d4
	lsr.l	#8,d4			; A(i+1)
	tst.w	d7
	bne.s	.r
	add.w	d0,d2
	add.w	d0,d4
	move.w	d2,(a1)+
	move.w	d4,(a1)+
	bra.s	.s
.r:	move.w	d0,d5
	sub.w	d4,d5
	move.w	d5,(a1)+
	move.w	d0,d5
	sub.w	d2,d5
	move.w	d5,(a1)+
.s:	add.l	d3,d1
	dbra	d6,.l
.f:	rts

; table a1 (d6 pairs) -> d0 = min of the a, d1 = max of the b - 1 (first and last pairs)
dr_bounds:
	move.w	(a1),d0
	move.w	2(a1),d1
	subq.w	#1,d6
	lsl.w	#2,d6
	move.w	(a1,d6.w),d2
	move.w	2(a1,d6.w),d3
	cmp.w	d2,d0
	ble.s	.a
	move.w	d2,d0
.a:	cmp.w	d3,d1
	bge.s	.b
	move.w	d3,d1
.b:	subq.w	#1,d1
	rts

; table a1 (d6 pairs) -> a2 : intervals limited to [d0, d1[ (empty : a >= b)
dr_clamp:
	subq.w	#1,d6
	bmi.s	.f
.l:	move.w	(a1)+,d2
	move.w	(a1)+,d3
	cmp.w	d0,d2
	bge.s	.a
	move.w	d0,d2
.a:	cmp.w	d1,d3
	ble.s	.b
	move.w	d1,d3
.b:	move.w	d2,(a2)+
	move.w	d3,(a2)+
	dbra	d6,.l
.f:	rts

; fill [d2, d3[ of screen line d4 with colour d5 (index ; 16 bits : through the palette).
; Modifies d2, d3, a4.
DR_LINE	macro
	move.w	d4,d3
	muls	#SCL_LINE,d3
	move.l	scl_target,a4
	add.l	d3,a4
	ifeq	SCL_BPP-2
	add.w	d2,a4
	endc
	add.w	d2,a4
	endm

SEG_FILL	set	0		; (dr_seg0 : the pixels' columns in longs ; 8 bits, -DNO_SEG_FILL : bytes)
	ifnd	NO_SEG_FILL
	ifeq	SCL_BPP-1
SEG_FILL	set	1
	endc
	endc
; Segment at 0 degree : d0 = r, d1 = c0, d7 = n, a1 = pixels. Screen lines of line r, then
; for each pixel its columns.
dr_seg0:
	lsl.w	#2,d0
	lea	dr_tyc,a0
	move.w	(a0,d0.w),d4		; ya
	move.w	2(a0,d0.w),d6		; yb
	cmp.w	d6,d4
	bge	.f
	lsl.w	#2,d1
	lea	dr_txc,a5
	add.w	d1,a5			; intervals of the segment's columns
	ifeq	SCL_BPP-1		; (bytes, scale 1, no mirror, nothing cut : the pixels copied by longs)
	cmp.w	#$100,scl_s
	bne.s	.slow
	move.w	d7,d3
	lsl.w	#2,d3
	move.w	-2(a5,d3.w),d3		; the last xb - the first xa = n : each column once
	sub.w	(a5),d3
	cmp.w	d7,d3
	bne.s	.slow
	move.w	d4,d3
	muls	#SCL_LINE,d3
	move.l	scl_target,a2
	add.l	d3,a2
	add.w	(a5),a2
	move.l	a1,a6
	move.l	a2,d3
	btst	#0,d3
	beq.s	.even
	move.b	(a6)+,(a2)+
	subq.w	#1,d7
.even:	move.w	d7,d3
	lsr.w	#2,d3
	bra.s	.cl1
.cl:	move.l	(a6)+,(a2)+
.cl1:	dbra	d3,.cl
	and.w	#3,d7
	bra.s	.cb1
.cb:	move.b	(a6)+,(a2)+
.cb1:	dbra	d7,.cb
	bra	.f
.slow:
	endc
	subq.w	#1,d7
	ifne	SEG_FILL		; (8 bits : a pixel's columns in longs, 4 bytes per write : the bus of the
.y:	move.w	d4,d3			;  ST-RAM is 16 bits, a byte costs a whole access ; enlargement : a pixel
	muls	#SCL_LINE,d3		;  on several columns and lines)
	move.l	scl_target,a2
	add.l	d3,a2
	move.l	a5,a0
	move.l	a1,a6
	move.w	d7,d1
.p:	moveq	#0,d5
	move.b	(a6)+,d5
	move.w	(a0)+,d2		; xa
	move.w	(a0)+,d3		; xb
	sub.w	d2,d3
	ble.s	.v
	lea	(a2,d2.w),a4
	cmp.w	#4,d3
	bhs.s	.lg
	subq.w	#1,d3
.w1:	move.b	d5,(a4)+
	dbra	d3,.w1
.v:	dbra	d1,.p
	addq.w	#1,d4
	cmp.w	d6,d4
	blt.s	.y
	bra.s	.f
.lg:	move.b	d5,d0			; (4 bytes or more : the colour in the 4 bytes of a long)
	lsl.w	#8,d5
	move.b	d0,d5
	move.w	d5,d0
	swap	d5
	move.w	d0,d5
	move.l	a4,d0			; (even address first)
	btst	#0,d0
	beq.s	.al
	move.b	d5,(a4)+
	subq.w	#1,d3
.al:	move.w	d3,d0
	lsr.w	#2,d0
	bra.s	.ll2
.ll:	move.l	d5,(a4)+
.ll2:	dbra	d0,.ll
	and.w	#3,d3
	bra.s	.lb2
.lb:	move.b	d5,(a4)+
.lb2:	dbra	d3,.lb
	bra.s	.v
	else
.y:	move.w	d4,d3			; line d4
	muls	#SCL_LINE,d3
	move.l	scl_target,a2
	add.l	d3,a2
	move.l	a5,a0
	move.l	a1,a6
	move.w	d7,d1
.p:	moveq	#0,d5
	move.b	(a6)+,d5
	move.w	(a0)+,d2		; xa
	move.w	(a0)+,d3		; xb
	sub.w	d2,d3
	ble.s	.v
	ifeq	SCL_BPP-2
	add.w	d2,d2
	move.w	(a3,d5.w*2),d5
	lea	(a2,d2.w),a4
	subq.w	#1,d3
.w2:	move.w	d5,(a4)+
	dbra	d3,.w2
	else
	lea	(a2,d2.w),a4
	subq.w	#1,d3
.w1:	move.b	d5,(a4)+
	dbra	d3,.w1
	endc
.v:	dbra	d1,.p
	addq.w	#1,d4
	cmp.w	d6,d4
	blt.s	.y
	endc
.f:	move.l	a1,a6			; (a6 : restored by the caller)
	lea	-6(a1),a6
	rts

; Segment at 90 degrees : d0 = r (screen columns), d1 = c0 (lines : one pixel per interval).
dr_seg90:
	lsl.w	#2,d0
	lea	dr_txc,a0
	move.w	(a0,d0.w),d2		; xa
	move.w	2(a0,d0.w),d3		; xb
	sub.w	d2,d3
	ble.s	.f
	move.w	d2,dr_xa
	move.w	d3,dr_nx
	lsl.w	#2,d1
	lea	dr_tyc,a5
	add.w	d1,a5
	subq.w	#1,d7
.p:	moveq	#0,d5
	move.b	(a1)+,d5
	ifeq	SCL_BPP-2
	move.w	(a3,d5.w*2),d5
	endc
	move.w	(a5)+,d4		; ya
	move.w	(a5)+,d6		; yb
	bsr	dr_rect
	dbra	d7,.p
.f:	rts

; rectangle [dr_xa, dr_xa + dr_nx[ x [d4, d6[ in colour d5 (already converted to 16 bits)
dr_rect:
	cmp.w	d6,d4
	bge.s	.f
	move.w	d4,d0
	muls	#SCL_LINE,d0
	move.l	scl_target,a2
	add.l	d0,a2
	move.w	dr_xa,d0
	ifeq	SCL_BPP-2
	add.w	d0,d0
	endc
	add.w	d0,a2
.y:	move.l	a2,a4
	move.w	dr_nx,d0
	subq.w	#1,d0
.w:
	ifeq	SCL_BPP-2
	move.w	d5,(a4)+
	else
	move.b	d5,(a4)+
	endc
	dbra	d0,.w
	lea	SCL_LINE(a2),a2
	addq.w	#1,d4
	cmp.w	d6,d4
	blt.s	.y
.f:	rts

; Segment at 90 degrees in enlargement, image that overflows (_quarter_enlarged_cut) : computations
; in the drawing's direction (t = y, or -y going back : near / far) on the tables not limited.
dr_seg90d:
	move.w	d0,d2
	lsl.w	#2,d2
	lea	dr_txc,a0
	move.w	(a0,d2.w),d3		; xa
	move.w	2(a0,d2.w),d4		; xb
	sub.w	d3,d4
	ble	.f
	move.w	d3,dr_xa
	move.w	d4,dr_nx
	move.w	d1,dr_c0
	move.w	d7,dr_n
	move.l	a1,dr_px
	lea	scl_clip,a0
	move.w	2(a0),d2		; near, far = y0, y1 (or -y1, -y0 going back)
	move.w	6(a0),d3
	tst.w	dr_back
	beq.s	.pl
	exg	d2,d3
	neg.w	d2
	neg.w	d3
.pl:	move.w	d2,dr_near
	move.w	d3,dr_far
	moveq	#0,d0			; st(0) and st(n)
	bsr	dr_st
	move.w	d0,dr_y0
	move.w	dr_n,d0
	bsr	dr_st
	move.w	d0,dr_stn
	move.w	dr_y0,d0
	cmp.w	dr_far,d0
	bgt	.f
	move.w	dr_stn,d0
	cmp.w	dr_near,d0
	blt	.f
	move.w	dr_c0,d0		; cl = (c0 x s + acc) & $ff
	mulu	scl_s,d0
	add.w	dr_acc,d0
	and.l	#$ff,d0
	move.l	d0,dr_cl
	moveq	#0,d6
	move.w	scl_s,d6		; (s)
	move.w	dr_n,dr_k		; k = n, no pixel cut
	clr.w	dr_part
	move.w	dr_stn,d0
	cmp.w	dr_far,d0
	ble.s	.k
	move.w	dr_far,d0		; k, rest = ((far + 1 - y0) x 256 - cl) / s
	addq.w	#1,d0
	sub.w	dr_y0,d0
	ext.l	d0
	lsl.l	#8,d0
	sub.l	dr_cl,d0
	divul.l	d6,d1:d0
	move.w	d0,dr_k
	tst.l	d1
	sne	d1
	and.w	#1,d1
	move.w	d1,dr_part
.k:	clr.w	dr_q			; q = ((near - y0) x 256 - cl) / s if y0 < near
	move.w	dr_y0,d0
	cmp.w	dr_near,d0
	bge.s	.q
	move.w	dr_near,d0
	sub.w	dr_y0,d0
	ext.l	d0
	lsl.l	#8,d0
	sub.l	dr_cl,d0
	divul.l	d6,d1:d0
	move.w	d0,dr_q
.q:	move.w	dr_k,d0			; pixels left (signed byte)
	sub.w	dr_q,d0
	tst.b	d0
	beq.s	.coupe
	bmi.s	.coupe
	move.w	dr_c0,d1		; 1 to 127 : as without overflow
	move.w	dr_n,d7
	subq.w	#1,d7
	move.l	dr_px,a1
	lsl.w	#2,d1
	lea	dr_tyc,a5
	add.w	d1,a5
.p:	moveq	#0,d5
	move.b	(a1)+,d5
	ifeq	SCL_BPP-2
	move.w	(a3,d5.w*2),d5
	endc
	move.w	(a5)+,d4
	move.w	(a5)+,d6
	bsr	dr_rect
	dbra	d7,.p
	bra.s	.f
.coupe:	tst.w	dr_part			; else : only the pixel cut by the arrival edge
	beq.s	.f
	move.w	dr_k,d0
	bsr	dr_st
	move.w	dr_far,d1		; nb = ((far + 1 - st(k)) & $ff) or 256
	addq.w	#1,d1
	sub.w	d0,d1
	and.w	#$ff,d1
	bne.s	.nb
	move.w	#256,d1
.nb:	move.w	dr_y0,d4		; t0 = max(y0, near)
	cmp.w	dr_near,d4
	bge.s	.t0
	move.w	dr_near,d4
.t0:	move.l	dr_px,a1		; value : pixel q
	add.w	dr_q,a1
	moveq	#0,d5
	move.b	(a1),d5
	ifeq	SCL_BPP-2
	move.w	(a3,d5.w*2),d5
	endc
	subq.w	#1,d1
.t:	move.w	d4,d0			; y = t, or -t going back ; on the screen only
	tst.w	dr_back
	beq.s	.t1
	neg.w	d0
.t1:	cmp.w	#200,d0
	bhs.s	.t2
	movem.l	d1/d4,-(sp)
	move.w	d0,d4
	move.w	d0,d6
	addq.w	#1,d6
	bsr	dr_rect
	movem.l	(sp)+,d1/d4
.t2:	addq.w	#1,d4
	dbra	d1,.t
.f:	rts

; d0.w = j -> d0.w = st(j) : start of pixel c0 + j in the drawing's direction (j = n : end of the last)
dr_st:
	move.w	dr_c0,d1
	cmp.w	dr_n,d0
	bne.s	.j
	add.w	d0,d1			; st(n) : on pixel n - 1, the other bound
	subq.w	#1,d1
	lsl.w	#2,d1
	lea	dr_ty,a0
	tst.w	dr_back
	bne.s	.rn
	move.w	2(a0,d1.w),d0		; b
	rts
.rn:	moveq	#1,d0			; 1 - a
	sub.w	(a0,d1.w),d0
	rts
.j:	add.w	d0,d1
	lsl.w	#2,d1
	lea	dr_ty,a0
	tst.w	dr_back
	bne.s	.rj
	move.w	(a0,d1.w),d0		; a
	rts
.rj:	moveq	#1,d0			; 1 - b
	sub.w	2(a0,d1.w),d0
	rts

	section	data
; quarter turn : (x extent : 0 top / 1 bottom, mirror or back, y extent : 0 left / 1 right,
; mirror or back) by flags / $10
dr_qreduc:	dc.b	0,1,0,0, 1,1,1,1, 1,0,1,0, 0,0,0,1
dr_qagr:	dc.b	1,1,0,0, 0,1,0,1, 1,0,1,0, 0,0,1,1

	section	bss
dr_tx:		ds.w	2*512		; (512 indexes : images of more than 256 pixels, like the
dr_ty:		ds.w	2*512		;  carrier's deck at the landing, SCRAMBLE.VGA block 8 : 296 and 320)
dr_txc:		ds.w	2*512
dr_tyc:		ds.w	2*512
dr_cl:		ds.l	1
dr_px:		ds.l	1
dr_f:		ds.w	1
dr_W:		ds.w	1
dr_H:		ds.w	1
dr_tr:		ds.w	1
dr_quarter:	ds.w	1
dr_e2:		ds.w	1
dr_acc:		ds.w	1
dr_back:	ds.w	1
dr_bx0:		ds.w	1
dr_bx1:		ds.w	1
dr_xa:		ds.w	1
dr_nx:		ds.w	1
dr_c0:		ds.w	1
dr_n:		ds.w	1
dr_near:	ds.w	1
dr_far:	ds.w	1
dr_y0:		ds.w	1
dr_stn:		ds.w	1
dr_k:		ds.w	1
dr_q:		ds.w	1
dr_part:	ds.w	1
	section	text
