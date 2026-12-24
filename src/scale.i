; scale.i - images turned and scaled like SUPERTM.DRV (Wing Commander) :
; turned reduction (scale < $100, angle other than 0/90/180/270, four mirrors), reproduced to the
; pixel. Specification : tools-py/wc/scale.py (_rotation_reduced, _line_turned), checked
; against the original code ; this code is checked against it (scripts/scale_test.sh).
;
; To define before including : SCL_BPP (1 : index in a chunky buffer ; 2 : 16-bit true colour,
; colour read from the table scl_palette of 256 words), SCL_LINE (bytes per line of the target).
;
; rot_reduced : a0 = image in the prepared format (words : extents right, left, top, bottom, then the
; segments in the order of the lines : n, x, y (words), n pixels (bytes, length rounded up to even) ;
; n = 0 : end). Variables : scl_x, scl_y (hot spot), scl_s (scale 8.8, < $100), scl_angle
; (0-359, except 0, 90, 180, 270), scl_flags (0, $10 horizontal mirror, $20 vertical, $30),
; scl_clip (x0, y0, x1, y1 included), scl_state (flag kept from one call to the next, like
; the original : a global variable), scl_target (address of pixel (0, 0)), scl_trig (|cos| then
; |sin|, 2 x 360 bytes, 255 = 1 : tables of the player's driver), scl_palette (SCL_BPP = 2).
; Output : scl_nboite = 1 and scl_box (x0, y0, x1, y1, inside scl_clip) : the original's box,
; which contains all the pixels written ; 0 if the image is rejected. Modifies all the registers
; (except sp).
;
; Principle (docs/analysis.md, "Scaling of the images") : cos' = |cos| x s >> 8, sin' the
; same ; eight handlers (quadrant x flags) that only differ by signs, described by
; the table scl_gest ; from one line of the image to the next, 8-bit accumulators (line skipped without
; carry) ; inside a line, one pixel per carry (loops SCL_LOOP) ; image overflowing the
; rectangle : clipped drawing (entry by an edge, exit counters).
; Organisation (docs/prototype.md) : the code executed per line and per segment is read in ST-RAM
; (outside the 256-byte cache) : it is short, in registers, one version per handler
; (SCL_ROWS : 16 versions, signs and mode fixed at assembly time) ; a segment that crosses
; no edge takes the simple drawing, even when the image overflows (scl_inside) ; the others, the
; general clipped drawing (scl_line_dec, variables in memory).

; write the pixel of index \1 (byte, high bits zero) at (a2)
SCL_PIX	macro
	ifeq	SCL_BPP-1
	move.b	\1,(a2)
	else
	move.w	(a3,\1.w*2),(a2)
	endc
	endm

; turned enlargement (scale_enl.i, scale_dec.i) : colour of the current pixel (index d0.w) in
; a6 (16 bits), or stored in the byte (a3) = ea_col (8 bits : a3 is not used for the palette) ; writes
; at (a4) ; second addition of x to the address (16 bits : 2 bytes per pixel).
SCL_COUL6	macro
	ifeq	SCL_BPP-1
	move.b	d0,(a3)
	else
	move.w	(a3,d0.w*2),a6
	endc
	endm
SCL_ECRP	macro
	ifeq	SCL_BPP-1
	move.b	(a3),(a4)+
	else
	move.w	a6,(a4)+
	endc
	endm
SCL_SCR	macro
	ifeq	SCL_BPP-1
	move.b	(a3),(a4)
	else
	move.w	a6,(a4)
	endc
	endm
SCL_X2	macro
	ifeq	SCL_BPP-2
	add.l	\1,a2
	endc
	endm

	section	text

; Entry point : like entry 0x15e9 of SUPERTM.DRV (scale < $100 : rot_reduced ; else
; rot_enlarged, 16 bits ; angles 0, 90, 180, 270 : rot_straight).
scl_draw:
	clr.w	scl_missing
	moveq	#0,d0
	move.w	scl_angle,d0
	divu	#90,d0
	swap	d0
	tst.w	d0
	beq	rot_straight		; 0, 90, 180, 270
	cmp.w	#$100,scl_s
	bhs	rot_enlarged
	bra	rot_reduced

; Box (d0, d1) - (d2, d3) against scl_clip : Z = 0 if entirely outside (nothing to draw) ;
; else Z = 1, d4 = 1 if it overflows, scl_box / scl_nboite (box limited to the rectangle).
scl_box_rect:
	lea	scl_clip,a1
	cmp.w	4(a1),d0
	bgt.s	.dehors
	cmp.w	(a1),d2
	blt.s	.dehors
	cmp.w	6(a1),d1
	bgt.s	.dehors
	cmp.w	2(a1),d3
	blt.s	.dehors
	moveq	#1,d4
	cmp.w	(a1),d0
	blt.s	.dec
	cmp.w	4(a1),d2
	bgt.s	.dec
	cmp.w	2(a1),d1
	blt.s	.dec
	cmp.w	6(a1),d3
	bgt.s	.dec
	moveq	#0,d4
.dec:	lea	scl_box,a2
	cmp.w	(a1),d0
	bge.s	.b0
	move.w	(a1),d0
.b0:	move.w	d0,(a2)+
	cmp.w	2(a1),d1
	bge.s	.b1
	move.w	2(a1),d1
.b1:	move.w	d1,(a2)+
	cmp.w	4(a1),d2
	ble.s	.b2
	move.w	4(a1),d2
.b2:	move.w	d2,(a2)+
	cmp.w	6(a1),d3
	ble.s	.b3
	move.w	6(a1),d3
.b3:	move.w	d3,(a2)
	move.w	#1,scl_nboite
	cmp.w	d0,d0			; Z = 1
	rts
.dehors:
	moveq	#1,d0			; Z = 0
	rts

; "Box only" mode (scl_single <> 0, SUPERTM entries 1 and 2) : box (d0, d1) - (d2, d3) not
; clipped -> scl_raw, scl_nboite = 0 if it is entirely outside the rectangle, 1 else ; nothing
; is drawn.
scl_raw_restore:
	lea	scl_raw,a1
	movem.w	d0-d3,(a1)
	clr.w	scl_nboite
	lea	scl_clip,a1
	cmp.w	4(a1),d0
	bgt.s	.f
	cmp.w	(a1),d2
	blt.s	.f
	cmp.w	6(a1),d1
	bgt.s	.f
	cmp.w	2(a1),d3
	blt.s	.f
	move.w	#1,scl_nboite
.f:	rts

; scl_angle, scl_flags -> d0 = angle (0-179 : half turn = two mirrors), d1 = handler
; (quadrant 91-179 : +4, + flags / $10).
scl_handler:
	move.w	scl_angle,d0
	move.w	scl_flags,d1
	and.w	#$30,d1
	cmp.w	#180,d0
	blt.s	.a
	sub.w	#180,d0
	eor.w	#$30,d1
.a:	lsr.w	#4,d1
	cmp.w	#90,d0
	blt.s	.q1
	addq.w	#4,d1
.q1:	rts

rot_reduced:
	clr.w	scl_nboite
	move.l	a0,ev_img
	bsr	scl_handler
	move.w	d1,ev_h
	mulu	#SCL_GEST_T,d1
	lea	scl_gest,a5
	add.l	d1,a5			; a5 = description of the handler
	move.l	scl_trig,a1
	moveq	#0,d1
	move.b	(a1,d0.w),d1		; |cos|
	moveq	#0,d2
	move.b	360(a1,d0.w),d2		; |sin|
	move.w	scl_s,d3
	mulu	d3,d1
	lsr.w	#8,d1			; cl = cos'
	mulu	d3,d2
	lsr.w	#8,d2			; ch = sin'
	move.w	d1,ev_cl
	move.w	d2,ev_ch
	move.b	d1,d0			; signed comparison of the bytes cos' and sin' (cmp cl,ch / jl)
	cmp.b	d2,d0
	slt	d0
	ext.w	d0
	move.w	d0,ev_cllt
	moveq	#0,d3
	move.b	5(a0),d3		; T = top & $ff
	move.w	d3,d4
	mulu	d2,d4
	lsr.w	#8,d4			; tch
	move.w	d3,d5
	mulu	d1,d5
	lsr.w	#8,d5			; tcl
	move.b	3(a0),d3		; G = left & $ff
	move.w	d3,d6
	mulu	d1,d6
	lsr.w	#8,d6			; gcl
	move.w	d3,d7
	mulu	d2,d7
	lsr.w	#8,d7			; gch
	move.w	2(a0),d3
	move.w	d3,ev_ga
	add.w	(a0),d3
	addq.w	#1,d3
	and.w	#$ff,d3
	move.w	d3,ev_wn		; wn = (left + right + 1) & $ff
	move.w	4(a0),d0
	add.w	6(a0),d0
	addq.w	#1,d0
	and.w	#$ff,d0
	move.w	d0,ev_hn		; hn = (top + bottom + 1) & $ff
	mulu	d1,d0			; hb = ceiling(hn x cl + wn x ch)
	move.w	d3,d1
	mulu	d2,d1
	add.l	d1,d0
	bsr	scl_ceiling
	move.w	d0,ev_hb
	move.w	ev_hn,d0		; lb = ceiling(hn x ch + wn x cl)
	mulu	ev_ch,d0
	move.w	ev_wn,d1
	mulu	ev_cl,d1
	add.l	d1,d0
	bsr	scl_ceiling
	move.w	d0,ev_lb
	; starting corner : bx = x +- tch +- gcl, bp = y +- tcl +- gch (signs of the table)
	move.b	(a5)+,d0
	ext.w	d0
	muls	d0,d4
	move.b	(a5)+,d0
	ext.w	d0
	muls	d0,d6
	move.w	scl_x,d0
	add.w	d4,d0
	add.w	d6,d0
	move.w	d0,ev_bx
	move.b	(a5)+,d1
	ext.w	d1
	muls	d1,d5
	move.b	(a5)+,d1
	ext.w	d1
	muls	d1,d7
	move.w	scl_y,d1
	add.w	d5,d1
	add.w	d7,d1
	move.w	d1,ev_bp
	; bounding box : anchor x = bx, y = bp, one of them shifted by +- (m8(P, Q) + 1)
	move.b	(a5)+,d4		; shift on x (1) or y (0)
	move.b	(a5)+,d5		; sign
	ext.w	d5
	move.w	ev_hn,d2		; P : hn (0) or wn (1)
	tst.b	(a5)+
	beq.s	.p
	move.w	ev_wn,d2
.p:	move.w	ev_cl,d3		; Q : cl (0) or ch (1)
	tst.b	(a5)+
	beq.s	.q
	move.w	ev_ch,d3
.q:	mulu	d3,d2
	lsr.l	#8,d2
	addq.w	#1,d2
	muls	d5,d2
	tst.b	d4
	beq.s	.dy
	add.w	d2,d0
	bra.s	.bo
.dy:	add.w	d2,d1
.bo:	move.w	d0,d2			; x : [anchor, anchor + lb] (direction +) or [anchor - lb, anchor]
	tst.b	(a5)+
	bpl.s	.bx
	sub.w	ev_lb,d0
	bra.s	.bx2
.bx:	add.w	ev_lb,d2
.bx2:	move.w	d1,d3			; y, the same with hb
	tst.b	(a5)+
	bpl.s	.by
	sub.w	ev_hb,d1
	bra.s	.by2
.by:	add.w	ev_hb,d3
.by2:	; (d0, d1) - (d2, d3) : rejected if outside the rectangle, clipped if it overflows
	tst.w	scl_single
	bne	scl_raw_restore
	lea	scl_clip,a1
	cmp.w	4(a1),d0
	bgt	.over
	cmp.w	(a1),d2
	blt	.over
	cmp.w	6(a1),d1
	bgt	.over
	cmp.w	2(a1),d3
	blt	.over
	moveq	#1,d4
	cmp.w	(a1),d0
	blt.s	.dec
	cmp.w	4(a1),d2
	bgt.s	.dec
	cmp.w	2(a1),d1
	blt.s	.dec
	cmp.w	6(a1),d3
	bgt.s	.dec
	moveq	#0,d4
.dec:	move.w	d4,ev_dec
	lea	scl_box,a2		; box of the image, limited to the rectangle (all the pixels written
	cmp.w	(a1),d0			;  are inside : dirty rectangles of the rendering)
	bge.s	.b0
	move.w	(a1),d0
.b0:	move.w	d0,(a2)+
	cmp.w	2(a1),d1
	bge.s	.b1
	move.w	2(a1),d1
.b1:	move.w	d1,(a2)+
	cmp.w	4(a1),d2
	ble.s	.b2
	move.w	4(a1),d2
.b2:	move.w	d2,(a2)+
	cmp.w	6(a1),d3
	ble.s	.b3
	move.w	6(a1),d3
.b3:	move.w	d3,(a2)
	move.w	#1,scl_nboite
	; step of one line of the image (rx, ry), mode of the flag, direction of the drawing (sx, sy)
	move.b	(a5)+,d0
	ext.w	d0
	move.w	d0,ev_rx
	move.b	(a5)+,d0
	ext.w	d0
	move.w	d0,ev_ry
	move.b	(a5)+,d0
	ext.w	d0
	move.w	d0,ev_mode
	move.b	(a5)+,d0
	ext.w	d0
	move.w	d0,ev_sx
	muls	#SCL_BPP,d0
	move.l	d0,ev_pasx
	move.b	(a5)+,d0
	ext.w	d0
	move.w	d0,ev_sy
	muls	#SCL_LINE,d0
	move.l	d0,ev_pasy
	; registers of the lines of the image (SCL_ROWS)
	move.l	ev_img,a0
	lea	8(a0),a6		; segments
	move.w	4(a0),d5
	neg.w	d5			; r = -top
	move.w	6(a0),d0
	addq.w	#1,d0
	move.w	d0,ev_rfin		; end r : bottom + 1 (top + bottom + 1 lines)
	moveq	#0,d1
	move.w	ev_cl,d1
	moveq	#0,d2
	move.w	ev_ch,d2
	moveq	#0,d3			; dl
	moveq	#0,d4			; dh
	move.w	ev_bx,d6
	move.w	ev_bp,d7
	move.w	scl_state,a0
	ifeq	SCL_BPP-2
	move.l	scl_palette,a3
	endc
	move.l	ev_pasx,a4
	move.l	ev_pasy,a5
	move.w	ev_h,d0			; version : handler x 2 + (cos' < sin', sign)
	add.w	d0,d0
	sub.w	ev_cllt,d0		; (ev_cllt : 0 or -1)
	lea	scl_versions,a1
	move.l	(a1,d0.w*4),a1
	jmp	(a1)
.over:	rts

; d0.l (16 useful bits) -> d0.w = the original's ceiling : high byte, + 1 if low byte not zero
; (on 8 bits), + 1. Modifies d3.
scl_ceiling:
	move.w	d0,d3
	lsr.w	#8,d0
	tst.b	d3
	beq.s	.z
	addq.b	#1,d0
.z:	and.w	#$ff,d0
	addq.w	#1,d0
	rts

; Segment with clipping (edge crossed or possible), general drawing : d5 = X, d6 = Y, d3 = fx,
; d4 = fy, d7 = n, a1 = pixels ; ev_e = flag ; variables ev_*. Modifies d0-d7, a0-a5.
scl_line_dec:
	clr.w	ev_cpt
	clr.w	ev_retro
	; --- clipping : entry by the starting side of each axis, then exit counters ---
	lea	scl_clip,a0
	moveq	#0,d2			; sides crossed : 1 left, 2 top, 4 right, 8 bottom
	tst.w	ev_sx
	bmi.s	.xm
	cmp.w	4(a0),d5
	bgt	.ret			; X > x1
	move.w	(a0),d0
	sub.w	d5,d0			; x0 - X
	ble.s	.ydeb
	moveq	#1,d1
	bra.s	.xent
.xm:	cmp.w	(a0),d5
	blt	.ret			; X < x0
	move.w	d5,d0
	sub.w	4(a0),d0		; X - x1
	ble.s	.ydeb
	moveq	#4,d1
.xent:	or.w	d1,d2
	move.w	ev_cl,d1
	bsr	scl_skip		; d0 = k pixels skipped
	add.l	d0,a1
	ext.l	d7
	sub.l	d0,d7
	ble	.ret
	and.w	#$ff,d0
	move.w	d0,d1
	mulu	ev_cl,d1
	add.w	d3,d1			; a = k x cos' + fx
	mulu	ev_ch,d0
	add.w	d4,d0			; b = k x sin' + fy
	move.w	d1,d3
	and.w	#$ff,d3
	lsr.w	#8,d1
	muls	ev_sx,d1
	add.w	d1,d5
	move.w	d0,d4
	and.w	#$ff,d4
	lsr.w	#8,d0
	muls	ev_sy,d0
	add.w	d0,d6
.ydeb:	tst.w	ev_sy
	bmi.s	.ym
	cmp.w	6(a0),d6
	bgt	.ret			; Y > y1
	move.w	2(a0),d0
	sub.w	d6,d0			; y0 - Y
	ble.s	.sorties
	moveq	#2,d1
	bra.s	.yent
.ym:	cmp.w	2(a0),d6
	blt	.ret			; Y < y0
	move.w	d6,d0
	sub.w	6(a0),d0		; Y - y1
	ble.s	.sorties
	moveq	#8,d1
.yent:	or.w	d1,d2
	exg	d3,d4			; (scl_skip reads the fraction in d3)
	move.w	ev_ch,d1
	bsr	scl_skip
	exg	d3,d4
	add.l	d0,a1
	ext.l	d7
	sub.l	d0,d7
	ble	.ret
	and.w	#$ff,d0
	move.w	d0,d1
	mulu	ev_ch,d1
	add.w	d4,d1			; b
	mulu	ev_cl,d0
	add.w	d3,d0			; a
	move.w	d1,d4
	and.w	#$ff,d4
	lsr.w	#8,d1
	muls	ev_sy,d1
	add.w	d1,d6
	move.w	d0,d3
	and.w	#$ff,d3
	lsr.w	#8,d0
	muls	ev_sx,d0
	add.w	d0,d5
.sorties:
	; columns left (c56f) and end of the segment in x
	tst.w	ev_sx
	bmi.s	.cxm
	move.w	4(a0),d0
	addq.w	#1,d0
	sub.w	d5,d0			; x1 + 1 - X
	ble	.ret
	move.w	d0,ev_c56f
	move.w	d7,d0
	and.w	#$ff,d0
	mulu	ev_cl,d0
	add.w	d3,d0
	lsr.w	#8,d0
	add.w	d5,d0			; end_x
	cmp.w	(a0),d0
	blt	.ret
	cmp.w	4(a0),d0
	ble.s	.cy
	or.w	#4,d2
	bra.s	.cy
.cxm:	move.w	d5,d0
	addq.w	#1,d0
	sub.w	(a0),d0			; X + 1 - x0
	ble	.ret
	move.w	d0,ev_c56f
	move.w	d7,d0
	and.w	#$ff,d0
	mulu	ev_cl,d0
	add.w	d3,d0
	lsr.w	#8,d0
	neg.w	d0
	add.w	d5,d0			; end_x
	cmp.w	4(a0),d0
	bgt	.ret
	cmp.w	(a0),d0
	bge.s	.cy
	or.w	#1,d2
.cy:	; lines left (c571) and end of the segment in y
	tst.w	ev_sy
	bmi.s	.cym
	move.w	6(a0),d0
	addq.w	#1,d0
	sub.w	d6,d0			; y1 + 1 - Y
	ble	.ret
	move.w	d0,ev_c571
	move.w	d7,d0
	and.w	#$ff,d0
	mulu	ev_ch,d0
	add.w	d4,d0
	lsr.w	#8,d0
	add.w	d6,d0			; end_y
	cmp.w	2(a0),d0
	blt	.ret
	cmp.w	6(a0),d0
	ble.s	.cpt
	or.w	#8,d2
	bra.s	.cpt
.cym:	move.w	d6,d0
	addq.w	#1,d0
	sub.w	2(a0),d0		; Y + 1 - y0
	ble	.ret
	move.w	d0,ev_c571
	move.w	d7,d0
	and.w	#$ff,d0
	mulu	ev_ch,d0
	add.w	d4,d0
	lsr.w	#8,d0
	neg.w	d0
	add.w	d6,d0			; end_y
	cmp.w	6(a0),d0
	bgt	.ret
	cmp.w	2(a0),d0
	bge.s	.cpt
	or.w	#2,d2
.cpt:	; possible exit : arrival sides crossed
	tst.w	d2			; no side crossed : like without clipping
	beq	.trace
	moveq	#4,d0
	tst.w	ev_sx
	bpl.s	.s1
	moveq	#1,d0
.s1:	tst.w	ev_sy
	bpl.s	.s2
	addq.w	#2,d0
	bra.s	.s3
.s2:	addq.w	#8,d0
.s3:	and.w	d2,d0			; d0 = exit
	cmp.w	#2,ev_e
	bne.s	.no_e
	moveq	#8,d1			; flag : entry side of the axis that moves first
	tst.w	ev_sy
	bmi.s	.ent
	moveq	#1,d1
	tst.w	ev_sx
	bpl.s	.ent
	moveq	#4,d1
.ent:	and.w	d2,d1
	beq.s	.no_e
	move.w	#1,ev_cpt		; entry : filling of the corner, except at the edge
	tst.w	ev_sy
	bmi.s	.r2
	cmp.w	2(a0),d6		; sy = +1 : Y <> y0
	sne	d0
	bra.s	.r4
.r2:	tst.w	ev_sx
	bmi.s	.r3
	cmp.w	(a0),d5			; (+1, -1) : X <> x0
	sne	d0
	bra.s	.r4
.r3:	cmp.w	4(a0),d5		; (-1, -1) : X < x1
	slt	d0
.r4:	ext.w	d0
	move.w	d0,ev_retro
	bra.s	.trace
.no_e:
	tst.w	d0
	beq.s	.trace
	move.w	#1,ev_cpt
	; --- drawing ---
.trace:	and.w	#$ff,d7			; n & $ff
	beq	.ret
	move.l	scl_target,a2
	move.w	d6,d0
	muls	#SCL_LINE,d0
	add.l	d0,a2
	move.w	d5,d0
	ext.l	d0
	ifeq	SCL_BPP-2
	add.l	d0,d0
	move.l	scl_palette,a3
	endc
	add.l	d0,a2
	move.l	ev_pasx,a4
	move.l	ev_pasy,a5
	moveq	#0,d0
	tst.w	ev_retro
	beq.s	.first
	; was the entry step diagonal ? we go back over the skipped pixels
	move.w	d3,d1			; a = fx
	move.w	d4,d2			; b = fy
	move.l	a1,a0
.rb:	subq.l	#1,a0
	sub.w	ev_cl,d1
	bpl.s	.rb1
	sub.w	ev_ch,d2
	bpl.s	.first
	move.l	a2,d1			; previous pixel, beside the entry point
	tst.w	ev_sy
	bmi.s	.rbx
	sub.l	a5,d1			; (X, Y - sy)
	bra.s	.rbw
.rbx:	sub.l	a4,d1			; (X - sx, Y)
.rbw:	exg	d1,a2
	move.b	(a0),d0
	SCL_PIX	d0
	exg	d1,a2
	bra.s	.first
.rb1:	sub.w	ev_ch,d2
	bpl.s	.rb
.first:
	move.b	(a1),d0			; first pixel
	SCL_PIX	d0
	ifd	SCL_PROFILE		; (measure : without the pixel loops)
	rts
	endc
	subq.w	#2,d7			; n - 1 steps
	bmi.s	.ret
	move.w	ev_cl,d1
	move.w	ev_ch,d2
	move.w	ev_c571,d6
	swap	d6
	move.w	ev_c56f,d6
	tst.w	ev_cpt
	bne.s	.avec
	cmp.w	#2,ev_e
	bne	scl_bA
	tst.w	ev_sy
	bpl	scl_bB
	bra	scl_bC
.avec:	cmp.w	#2,ev_e
	bne	scl_bAc
	tst.w	ev_sy
	bpl	scl_bBc
	bra	scl_bCc
.ret:	rts

; d0.w = distance d (> 0) to the edge, d3.w = fraction, d1.w = step -> d0.l = k = ceiling((d x 256 -
; fraction) / max(step, 1)). Modifies d1.
scl_skip:
	ext.l	d0
	lsl.l	#8,d0
	sub.l	d3,d0			; (d3 : fraction, high bits zero)
	and.l	#$ffff,d1
	bne.s	.d
	moveq	#1,d1
.d:	add.l	d1,d0
	subq.l	#1,d0
	divu.l	d1,d0
	rts

; Loops of the pixels of a segment (a1 : current pixel, a2 : its place ; d1 = cos', d2 = sin',
; d3 = fx, d4 = fy, d7 = step - 1 ; a4, a5 : step of x, of y ; d6 : columns (low) and lines (high)
; left). \1 : 0 = without flag, 1 = flag with step in x first (sy = +1 : the
; previous pixel also at (X + sx, Y)), 2 = in y first (sy = -1 : at (X, Y + sy)) ;
; \2 : exit counters (clipped drawing).
SCL_LOOP	macro
.l\@:	add.b	d1,d3			; fx += cos'
	bcs.s	.x\@
	add.b	d2,d4			; fy += sin'
	bcs.s	.y\@
	addq.l	#1,a1			; neither one nor the other (the most frequent : without a jump)
	dbra	d7,.l\@
	rts
.y\@:	addq.l	#1,a1			; y only
	ifne	\2
	swap	d6
	subq.w	#1,d6
	ble.s	.f\@
	swap	d6
	endc
	add.l	a5,a2
	move.b	(a1),d0
	SCL_PIX	d0
	dbra	d7,.l\@
	rts
.x\@:
	ifne	\1-2
	ifne	\2
	subq.w	#1,d6
	ble.s	.f\@
	endc
	add.l	a4,a2			; X += sx
	add.b	d2,d4			; fy += sin'
	bcc.s	.w\@
	ifeq	\1-1
	move.b	(a1),d0			; previous pixel at (X + sx, Y)
	SCL_PIX	d0
	endc
	ifne	\2
	swap	d6
	subq.w	#1,d6
	ble.s	.f\@
	swap	d6
	endc
	add.l	a5,a2			; Y += sy
	else
	add.b	d2,d4
	bcc.s	.c\@
	ifne	\2
	swap	d6
	subq.w	#1,d6
	ble.s	.f\@
	swap	d6
	endc
	add.l	a5,a2			; Y += sy
	move.b	(a1),d0			; previous pixel at (X, Y + sy)
	SCL_PIX	d0
.c\@:
	ifne	\2
	subq.w	#1,d6
	ble.s	.f\@
	endc
	add.l	a4,a2			; X += sx
	endc
.w\@:	addq.l	#1,a1
	move.b	(a1),d0
	SCL_PIX	d0
	dbra	d7,.l\@
.f\@:	rts
	endm

scl_bA:	SCL_LOOP	0,0
scl_bB:	SCL_LOOP	1,0
scl_bC:	SCL_LOOP	2,0
scl_bAc:	SCL_LOOP	0,1
scl_bBc:	SCL_LOOP	1,1
scl_bCc:	SCL_LOOP	2,1

; Lines of the image, one version per handler (\1 rx, \2 ry, \3 mode : 0 comparison,
; 1 anticipated, \4 : cos' < sin' (sign), \5 sx, \6 sy : constants of the assembly).
; Registers : a6 current segment, d1 = cos', d2 = sin', d3.b = dl, d4.b = dh, d5 = r, d6 = bx,
; d7 = bp, a0 = flag ; a3 palette, a4 / a5 step of x / y (kept by the pixel loops).
SCL_ROWS	macro
.rank\@:
	move.w	(a6),d0			; segments of line r (in the order of the lines)
	beq	.step\@
	cmp.w	4(a6),d5
	blt	.step\@			; segment of a following line
	bgt	.saute\@
	SCL_SEG	\5,\6
	move.w	(a6),d0
.saute\@:
	addq.w	#1,d0
	and.w	#-2,d0
	lea	6(a6,d0.w),a6
	bra	.rank\@
.step\@:	addq.w	#1,d5			; next line
	cmp.w	ev_rfin,d5
	beq.s	.done\@
	moveq	#0,d0			; flag
	add.b	d2,d3			; dl += sin'
	bcc.s	.sx\@
	ifgt	\1
	addq.w	#1,d6			; x advances
	else
	subq.w	#1,d6
	endc
	ifeq	\3+\4
	moveq	#2,d0
	endc
	add.b	d1,d4			; dh += cos'
	bcc.s	.ok\@
	bra.s	.y\@
.sx\@:	add.b	d1,d4
	bcc.s	.step\@			; neither x nor y : line of the image skipped
.y\@:
	ifgt	\2
	addq.w	#1,d7			; y advances
	else
	subq.w	#1,d7
	endc
	ifeq	\3
	ifne	\4
	moveq	#2,d0
	endc
	endc
.ok\@:
	ifne	\3			; anticipated : which of the next two carries first ?
	move.l	d3,a1
	move.l	d4,a2
	ifeq	\4
.a\@:	add.b	d1,d4
	bcs.s	.a2\@
	add.b	d2,d3
	bcs.s	.a3\@
	bra.s	.a\@
	else
.a\@:	add.b	d2,d3
	bcs.s	.a2\@
	add.b	d1,d4
	bcs.s	.a3\@
	bra.s	.a\@
	endc
.a2\@:	moveq	#2,d0
.a3\@:	move.l	a1,d3
	move.l	a2,d4
	endc
	move.w	d0,a0
	bra	.rank\@
.done\@:
	move.w	a0,scl_state
	rts
	endm

; A segment (a6 : n, x, y, pixels) in the direction (\1 sx, \2 sy), registers of SCL_ROWS (kept).
SCL_SEG	macro
	movem.l	d3-d4/d6-d7,-(sp)
	lea	6(a6),a1		; pixels
	move.w	2(a6),d0
	add.w	ev_ga,d0
	and.w	#$ff,d0			; c0 & $ff
	move.w	d0,d3
	mulu	d1,d3			; p = c0 x cos'
	mulu	d2,d0			; q = c0 x sin'
	move.w	d3,d4
	lsr.w	#8,d4
	ifgt	\1
	add.w	d4,d6			; X = bx + sx x (p >> 8)
	else
	sub.w	d4,d6
	endc
	and.w	#$ff,d3			; fx
	move.w	d0,d4
	lsr.w	#8,d0
	ifgt	\2
	add.w	d0,d7			; Y
	else
	sub.w	d0,d7
	endc
	and.w	#$ff,d4			; fy
	tst.w	ev_dec
	bne.s	.dec\@
.dedans\@:
	move.w	d7,d0
	muls	#SCL_LINE,d0
	move.l	scl_target,a2
	add.l	d0,a2
	add.w	d6,a2
	ifeq	SCL_BPP-2
	add.w	d6,a2
	endc
	move.w	(a6),d7
	moveq	#0,d0
	move.b	(a1),d0			; first pixel
	SCL_PIX	d0
	ifnd	SCL_PROFILE
	subq.w	#2,d7			; n - 1 steps
	bmi.s	.f\@
	cmp.w	#2,a0
	beq.s	.e2\@
	bsr	scl_bA
	bra.s	.f\@
.e2\@:
	ifgt	\2
	bsr	scl_bB
	else
	bsr	scl_bC
	endc
	endc
	bra.s	.f\@
.dec\@:	bsr	scl_inside		; whole segment inside the rectangle : like without clipping
	beq.s	.dedans\@
	move.w	a0,ev_e
	movem.l	d1-d2/d5/a0/a3-a5,-(sp)
	move.w	d6,d5
	move.w	d7,d6
	move.w	(a6),d7
	bsr	scl_line_dec
	movem.l	(sp)+,d1-d2/d5/a0/a3-a5
.f\@:	movem.l	(sp)+,d3-d4/d6-d7
	endm

; Image that overflows : is the segment (d6 = X, d7 = Y, d3 = fx, d4 = fy, a6) entirely inside the
; rectangle, start and end (exactly as the clipped drawing computes it) ? Z = 1 : yes (the clipped
; drawing would cross no edge there, and would do the simple drawing). Modifies d0, a2.
scl_inside:
	move.l	d5,-(sp)
	lea	scl_clip,a2
	move.w	(a6),d0
	and.w	#$ff,d0
	mulu	d1,d0
	add.w	d3,d0
	lsr.w	#8,d0			; extent in x
	move.w	d6,d5
	tst.w	ev_sx
	bpl.s	.xp
	sub.w	d0,d5			; end_x (on the left)
	cmp.w	(a2),d5
	blt.s	.non
	cmp.w	4(a2),d6
	bgt.s	.non
	bra.s	.y
.xp:	add.w	d0,d5
	cmp.w	(a2),d6
	blt.s	.non
	cmp.w	4(a2),d5
	bgt.s	.non
.y:	move.w	(a6),d0
	and.w	#$ff,d0
	mulu	d2,d0
	add.w	d4,d0
	lsr.w	#8,d0			; extent in y
	move.w	d7,d5
	tst.w	ev_sy
	bpl.s	.yp
	sub.w	d0,d5
	cmp.w	2(a2),d5
	blt.s	.non
	cmp.w	6(a2),d7
	bgt.s	.non
	bra.s	.aye
.yp:	add.w	d0,d5
	cmp.w	2(a2),d7
	blt.s	.non
	cmp.w	6(a2),d5
	bgt.s	.non
.aye:	move.l	(sp)+,d5
	cmp.w	d0,d0
	rts
.non:	move.l	(sp)+,d5
	moveq	#1,d0
	rts

; the 16 versions (handler 0 to 7, then cos' < sin')
scl_v0:		SCL_ROWS	-1,1,0,0,1,1
scl_v0l:	SCL_ROWS	-1,1,0,1,1,1
scl_v1:		SCL_ROWS	-1,1,0,0,-1,-1
scl_v1l:	SCL_ROWS	-1,1,0,1,-1,-1
scl_v2:		SCL_ROWS	1,-1,1,0,1,1
scl_v2l:	SCL_ROWS	1,-1,1,1,1,1
scl_v3:		SCL_ROWS	1,-1,1,0,-1,-1
scl_v3l:	SCL_ROWS	1,-1,1,1,-1,-1
scl_v4:		SCL_ROWS	-1,-1,1,0,-1,1
scl_v4l:	SCL_ROWS	-1,-1,1,1,-1,1
scl_v5:		SCL_ROWS	-1,-1,1,0,1,-1
scl_v5l:	SCL_ROWS	-1,-1,1,1,1,-1
scl_v6:		SCL_ROWS	1,1,0,0,-1,1
scl_v6l:	SCL_ROWS	1,1,0,1,-1,1
scl_v7:		SCL_ROWS	1,1,0,0,1,-1
scl_v7l:	SCL_ROWS	1,1,0,1,1,-1

	section	data
scl_versions:
	dc.l	scl_v0,scl_v0l,scl_v1,scl_v1l,scl_v2,scl_v2l,scl_v3,scl_v3l
	dc.l	scl_v4,scl_v4l,scl_v5,scl_v5l,scl_v6,scl_v6l,scl_v7,scl_v7l
; Handlers (quadrant 1-89 : 0 to 3, 91-179 : 4 to 7 ; then flags / $10) : signs of tch,
; gcl (bx), tcl, gch (bp) ; box : shift on x (1) / y (0), its sign, P (0 : hn, 1 : wn),
; Q (0 : cos', 1 : sin'), direction in x and in y ; step of a line rx, ry ; mode of the flag
; (0 : comparison, 1 : anticipated) ; direction of the drawing sx, sy.
SCL_GEST_T	equ	15
scl_gest:
	dc.b	1,-1,-1,-1,	1,-1,0,1,	1,1,	-1,1,0,	1,1	; 0x9f8
	dc.b	1,1,-1,1,	0,-1,1,1,	-1,1,	-1,1,0,	-1,-1	; 0xa76
	dc.b	-1,-1,1,-1,	0,-1,0,0,	1,1,	1,-1,1,	1,1	; 0xaf6
	dc.b	-1,1,1,1,	1,1,0,1,	-1,-1,	1,-1,1,	-1,-1	; 0xb74
	dc.b	1,1,1,-1,	0,-1,0,0,	-1,1,	-1,-1,1,	-1,1	; 0xbf2
	dc.b	1,-1,1,1,	1,1,1,0,	-1,-1,	-1,-1,1,	1,-1	; 0xc72
	dc.b	-1,1,-1,-1,	1,1,0,1,	-1,1,	1,1,0,	-1,1	; 0xcf0
	dc.b	-1,-1,-1,1,	0,-1,1,1,	1,1,	1,1,0,	1,-1	; 0xd6c
	even

	section	bss
scl_vars:				; (base of the variables : addressing d16(a5))
scl_x:		ds.w	1
scl_y:		ds.w	1
scl_s:		ds.w	1
scl_angle:	ds.w	1
scl_flags:	ds.w	1
scl_clip:	ds.w	4
scl_state:	ds.w	1
scl_target:	ds.l	1
scl_trig:	ds.l	1
scl_palette:	ds.l	1
scl_single:	ds.w	1		; box only (scl_raw_restore)
scl_raw:	ds.w	4		; unclipped box
scl_nboite:	ds.w	1
scl_missing:	ds.w	1
scl_box:	ds.w	4
ev_img:		ds.l	1
ev_pasx:	ds.l	1
ev_pasy:	ds.l	1
ev_cl:		ds.w	1
ev_ch:		ds.w	1
ev_cllt:	ds.w	1
ev_ga:		ds.w	1
ev_hn:		ds.w	1
ev_wn:		ds.w	1
ev_hb:		ds.w	1
ev_lb:		ds.w	1
ev_bx:		ds.w	1
ev_bp:		ds.w	1
ev_dec:		ds.w	1
ev_rx:		ds.w	1
ev_ry:		ds.w	1
ev_mode:	ds.w	1
ev_sx:		ds.w	1
ev_sy:		ds.w	1
ev_r:		ds.w	1
ev_nlig:	ds.w	1
ev_e:		ds.w	1
ev_cpt:		ds.w	1
ev_retro:	ds.w	1
ev_c56f:	ds.w	1
ev_c571:	ds.w	1
ev_h:		ds.w	1
ev_rfin:	ds.w	1
ev_dl:		ds.b	1		; accumulators of the lines (bytes)
ev_dh:		ds.b	1
	section	text

	include	"scale_straight.i"
	include	"scale_enl.i"
