; scale_dec.i - turned enlargement, clipped drawings (image overflowing the rectangle), to the
; pixel (included by scale_enl.i). Specification : tools-py/wc/enlarged_cut.py (one
; class per drawing : head, routine, phases ; names of the original's variables : c559 / c558
; screen pixels left of the current pixel, c56f / c571 room left in x / y, dra edges
; crossed 1 left 2 top 4 right 8 bottom, x565 / y567 steps skipped at the entry).
; Entry (enl_segment) : d0 = offset in y, d1 = offset in x (signs by the family), d3 =
; f4a6, d4 = f4a7, a6 = segment. Phases in registers : d1 = bl, d2 = bh, d3 = dl, d4 = ch,
; d5 = dh, d6 = ah, d7 = cl, a0 = scl_clip, a1 = pixel, a2 = (Xd, Yd), a3 = palette, a5 = X,
; a6 = colour ; high words : d5 = -c56f, d6 = -c571, d7 = -c559 / -c558 (d5 to d7 only used
; as bytes there ; countdown add.l #$10000, still > 0 : bmi), d1 to d3 : next pixel (DC_PREP).
; Back into the unclipped routine (routine + 4) when no edge is to be feared any more.

	section	text

; d0.w = d (> 0), d1.w = fA, d2.w = step A, d3.w = fB, d4.w = step B : entry jump of k =
; ceiling((d x 256 - fA) / step A) steps -> d1 = fA', d2 = advance A, d3 = fB', d4 = advance B
; ((k x step + f) : fraction, then >> 8 on 16 bits). Modifies d0.
dc_skip:
	and.l	#$ffff,d0
	lsl.l	#8,d0
	and.l	#$ff,d1
	sub.l	d1,d0
	and.l	#$ffff,d2
	add.l	d2,d0
	subq.l	#1,d0
	divu.l	d2,d0			; k
	mulu.l	d0,d2
	add.l	d1,d2
	moveq	#0,d1
	move.b	d2,d1
	lsr.l	#8,d2
	and.l	#$ffff,d2
	and.l	#$ffff,d4
	mulu.l	d0,d4
	and.l	#$ff,d3
	add.l	d3,d4
	moveq	#0,d3
	move.b	d4,d3
	lsr.l	#8,d4
	and.l	#$ffff,d4
	rts

; Pixels of the image skipped after an entry : d0.w = steps skipped (cpt), d1.w = starting
; fraction, d2.w = f55 (byte), d3.w = P (Sp or Cp) -> d0.l = q (pixels skipped), d2 = f55',
; d1 = counter of the current pixel. Modifies d4, d5.
dc_sautpx:
	and.l	#$ffff,d0
	move.l	d0,d4			; cpt
	lsl.l	#8,d0
	and.l	#$ff,d1
	add.l	d1,d0
	and.l	#$ff,d2
	sub.l	d2,d0
	and.l	#$ffff,d3
	divs.l	d3,d0			; q = (cpt x 256 + fraction - f55) / P
	move.l	d0,d1
	mulu.l	d3,d1			; t = q x P
	moveq	#0,d5
	move.b	d1,d5
	add.w	d2,d5			; v = f55 + (t & $ff)
	move.b	d5,d2
	lsr.w	#8,d5
	lsl.l	#8,d5
	add.l	d5,d1			; t += carry << 8
	moveq	#0,d5
	move.b	d3,d5
	add.w	d2,d5			; v = f55 + (P & $ff)
	move.b	d5,d2
	lsr.w	#8,d5			; carry
	move.w	d3,-(sp)
	lsr.w	#8,d3
	add.w	d3,d5			; chv = P >> 8 + carry
	move.w	(sp)+,d3
	lsr.l	#8,d1
	add.w	d5,d1
	sub.w	d4,d1			; (t >> 8) + chv - cpt
	and.w	#$ff,d1
	and.w	#$ff,d2
	rts

; next pixel, inline in the phases (a far call takes the loop out of the 256-byte
; instruction cache : two cache misses per pixel) : \1 = Sp / Cp, \2 = f55f / f55e,
; \3 : 0 segments (chv <> 0), 1 columns (chv > 0, signed) ; end of the segment : rts ; else -chv in
; the high word of d7.
DC_NEXT	macro
.s\@:	DC_STEP				; (\1, \2 : in registers, DC_PREP)
	bmi.s	.n\@
	rts
.n\@:	tst.b	d0
	ifeq	\3
	beq.s	.s\@
	else
	ble.s	.s\@
	endc
	ext.w	d0
	neg.w	d0
	swap	d7
	move.w	d0,d7
	swap	d7
	endm

; colour of the current pixel -> a6
DC_COL	macro
	moveq	#0,d0
	move.b	(a1),d0
	SCL_COUL6
	endm

; column upwards from (a2) : \1 = register of the count (byte : 1 to 128 pixels, else 1,
; like dec / jg of the original). Modifies d0, a4.
DC_COLUMN	macro
	move.l	a2,a4
	moveq	#0,d0
	move.b	\1,d0
	beq.s	.u\@
	cmp.w	#128,d0
	bls.s	.n\@
.u\@:	moveq	#1,d0
.n\@:	subq.w	#1,d0
.w\@:	SCL_SCR
	lea	-SCL_LINE(a4),a4
	dbra	d0,.w\@
	endm

; d0.w pixels (0 or negative : none) to the right from (a4). Modifies d0, a4.
DC_LINE	macro
	subq.w	#1,d0
	bmi.s	.f\@
.w\@:	SCL_ECRP
	dbra	d0,.w\@
.f\@:
	endm

; Preparation of the clipped drawings in registers (executed once per segment, outside the instruction
; cache : its cost follows the number of code bytes). During the preparation : a1 = X,
; a2 = Y, a3 = y567 (segments) or x565 (columns), a4 = dra, d6 = f4a6, d7 = f4a7.

; dra -> dc_dra ; a4 = n, a6 = pixels ; pixels of the image skipped by the entry (dra & \1, a3) or
; current pixel -> d2.b = f55x, d1.b = c55x. \2 = ea_f55f / ea_f55e, \3 = ea_Sp / ea_Cp, \4 = 1 :
; a3 = 0 without jump, 2 : a3 = 0 nothing, \5 = starting fraction (d7 : f4a7, d6 : f4a6).
DC_PIX	macro
	move.w	a4,d0
	move.w	d0,dc_dra-scl_vars(a5)
	move.w	(a6),a4			; n
	addq.l	#6,a6			; pixels
	and.w	#\1,d0
	beq.s	.c1\@
	move.w	a3,d0
	ifeq	\4-1
	beq.s	.c1\@
	endc
	ifeq	\4-2
	beq	dc_ret
	endc
	move.w	\5,d1
	moveq	#0,d2
	move.b	\2-scl_vars(a5),d2
	move.w	\3-scl_vars(a5),d3
	bsr	dc_sautpx
	add.l	d0,a6
	move.w	a4,d4
	sub.w	d0,d4
	ble	dc_ret
	move.w	d4,a4
	bra.s	.c2\@
.c1\@:	move.w	\3-scl_vars(a5),d0
	move.b	\2-scl_vars(a5),d2
	add.b	d0,d2
	scs	d1
	neg.b	d1
	lsr.w	#8,d0
	add.b	d0,d1
.c2\@:
	endm

; registers of the phases from DC_PIX ; \1 = ea_Sp / ea_Cp, \2 = 0
; segments (cl = xs, ys steps : dh then ah), 1 columns (cl = ys, xs steps : ah then dh ; high word
; of d6 and address by dc_reg_c), \3 = add / sub.
DC_REGS	macro
	ext.w	d1
	neg.w	d1
	move.w	d1,a3			; -c55x
	move.w	\1-scl_vars(a5),d0
	move.w	d0,d3			; high word of d3 : fraction << 8 ; dl = f4a6
	lsl.w	#8,d3
	swap	d3
	move.w	d6,d3
	move.b	d2,d1			; high word of d1 : f55x : integer part ; bl
	lsl.w	#8,d1
	lsr.w	#8,d0
	move.b	d0,d1
	swap	d1
	move.b	ea_bl-scl_vars(a5),d1
	move.w	a4,d2			; high word of d2 : -n ; bh
	neg.w	d2
	swap	d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	dc_c56f-scl_vars(a5),d5	; high word of d5 : -c56f ; dh = dl
	neg.w	d5
	swap	d5
	move.b	d3,d5
	ifeq	\2
	move.w	dc_c571-scl_vars(a5),d6	; high word of d6 : -c571
	neg.w	d6
	swap	d6
	endc
	move.w	d7,d6			; ah = ch = f4a7
	move.b	d6,d4
	move.w	a3,d7			; high word of d7 : -c55x ; cl
	swap	d7
	clr.w	d7
	ifeq	\2
	move.b	ea_xs-scl_vars(a5),d7
	move.b	ea_ys-scl_vars(a5),d0
	else
	move.b	ea_ys-scl_vars(a5),d7
	move.b	ea_xs-scl_vars(a5),d0
	endc
	beq.s	.i1\@
.i\@:
	ifeq	\2
	\3.b	d1,d5
	else
	\3.b	d2,d6
	endc
	bcc.s	.ia\@
	addq.b	#1,d7
.ia\@:
	ifeq	\2
	\3.b	d2,d6
	else
	\3.b	d1,d5
	endc
	bcc.s	.ib\@
	subq.b	#1,d0
	bgt.s	.i\@
	bra.s	.i1\@
.ib\@:	tst.b	d0
	bgt.s	.i\@
.i1\@:
	ifeq	\2
	move.w	a2,d0			; a2 = (X, Y), a5 = X, a1 = pixels, a3 = palette
	muls	#SCL_LINE,d0
	move.l	scl_target-scl_vars(a5),a2
	add.l	d0,a2
	move.l	scl_palette-scl_vars(a5),a3
	move.w	a1,d0
	move.l	a6,a1
	move.w	d0,a5
	ext.l	d0
	add.l	d0,a2
	SCL_X2	d0
	endc
	endm

; columns : d0.w = c571, a2 = Y of the address -> high word of d6, a2 = (X, Y), a5 = X, a1 =
; pixels, a3 = palette (a5 = scl_vars at the entry)
dc_reg_c:
	neg.w	d0
	swap	d6
	move.w	d0,d6
	swap	d6
	move.w	a2,d0
	muls	#SCL_LINE,d0
	move.l	scl_target-scl_vars(a5),a2
	add.l	d0,a2
	move.l	scl_palette-scl_vars(a5),a3
	move.w	a1,d0
	move.l	a6,a1
	move.w	d0,a5
	ext.l	d0
	add.l	d0,a2
	SCL_X2	d0
	rts

; head 5c in registers : \1 = 0 segments (a3 = y567), 1 columns (a3 = x565)
DC_TETE5C	macro
	lea	scl_clip,a0
	move.w	ea_x-scl_vars(a5),a1
	sub.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	add.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	cmp.w	(a0),a1
	blt	dc_ret			; X < x0
	move.w	2(a0),d0
	sub.w	a2,d0			; y0 - Y > 0 : entry by the top
	ble.s	.ok
	move.w	d7,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	ifeq	\1
	add.w	d2,a3			; y567
	endc
	add.w	d2,a2
	move.w	d3,d6
	sub.w	d4,a1
	ifne	\1
	add.w	d4,a3			; x565
	endc
	addq.w	#2,a4
.ok:	move.w	a1,d0			; X > x1 : entry by the right (x by bl, y by bh)
	sub.w	4(a0),d0
	ble.s	.d
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	sub.w	d2,a1
	move.w	d3,d7
	addq.w	#4,a4
	add.w	d4,a2
	ifeq	\1
	add.w	d4,a3			; y567
	else
	add.w	d2,a3			; x565
	endc
.d:
	endm

; head 42 in registers : \1 = 0 segments (a3 = y567), 1 columns (a3 = x565)
DC_TETE42	macro
	lea	scl_clip,a0		; head 42 (in registers)
	move.w	ea_x-scl_vars(a5),a1
	sub.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	sub.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	cmp.w	(a0),a1
	blt	dc_ret			; X < x0
	move.w	a1,d0
	sub.w	4(a0),d0		; X - x1 > 0 : entry by the right
	ble.s	.ok
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	sub.w	d2,a1
	ifne	\1
	add.w	d2,a3			; x565
	endc
	move.w	d3,d7
	sub.w	d4,a2
	ifeq	\1
	add.w	d4,a3			; y567
	endc
	addq.w	#4,a4
.ok:
	endm

dc_ret:	rts

; ---------------------------------------------------------------------------------------------
; Family 41 (x and y advance) : head 0x4424 ; segments 0x4514, columns 0x4877.

; --- segments (Seg41D.r4514) ---
dec_s41:
	lea	scl_clip,a0		; head 41 (in registers)
	move.w	ea_x-scl_vars(a5),a1
	add.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	add.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	cmp.w	4(a0),a1
	bgt	dc_ret			; X > x1
	move.w	2(a0),d0
	sub.w	a2,d0			; y0 - Y
	ble.s	.ok
	move.w	d7,d1			; high : y (f4a7, bh), then x (f4a6, bl)
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	add.w	d2,a3
	add.w	d2,a2
	move.w	d3,d6
	add.w	d4,a1
	addq.w	#2,a4
.ok:	moveq	#0,d5			; width = xs (+ carries of dl during ys steps) + 1
	move.b	ea_xs-scl_vars(a5),d5
	move.b	ea_ys-scl_vars(a5),d0
	beq.s	.l1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.l:	add.b	d1,d3
	bcc.s	.l2
	addq.w	#1,d5
.l2:	add.b	d2,d4
	bcc.s	.l3
	subq.b	#1,d0
	bgt.s	.l
	bra.s	.l1
.l3:	tst.b	d0
	bgt.s	.l
.l1:	addq.w	#1,d5
	move.w	a1,d0			; X + width < x0 : entry by the left
	add.w	d5,d0
	sub.w	(a0),d0
	bge.s	.g
	neg.w	d0
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	add.w	d2,a1
	move.w	d3,d7
	add.w	d4,a2
	add.w	d4,a3
	addq.w	#1,a4
.g:	move.w	4(a0),d0		; c56f = x1 + 1 - X
	addq.w	#1,d0
	sub.w	a1,d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 + ((n x Cp + f55e) >> 8) + width
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_X0-scl_vars(a5),d0
	add.w	d5,d0
	cmp.w	(a0),d0
	blt	dc_ret
	cmp.w	4(a0),d0
	ble.s	.fx
	addq.w	#4,a4
.fx:	move.w	6(a0),d0		; c571 = y1 + 1 - Y
	addq.w	#1,d0
	sub.w	a2,d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 + ((n x Sp + f55f) >> 8)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	2(a0),d0
	blt	dc_ret
	cmp.w	6(a0),d0
	ble.s	.fy
	addq.w	#8,a4
.fy:	DC_PIX	3,ea_f55f,ea_Sp,1,d7
	DC_REGS	ea_Sp,0,add
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	swap	d5			; c56f -= cl (high word of d5 : -c56f)
	add.w	d0,d5
	swap	d5
	tst.l	d5
	bpl	.p3t
	; phase 1 : segments cut by the left edge
	tst.l	d7
	bmi	.p1px
	bra	.p1n
.p1px:	DC_COL
.p1r:	move.w	(a0),d0
	sub.w	a5,d0			; x0 - X
	ble	.p1s2
	lea	(a2,d0.w*SCL_BPP),a4
	sub.w	d7,d0
	neg.w	d0			; cl - (x0 - X) pixels from x0
	DC_LINE
	lea	SCL_LINE(a2),a2
.p1a:	add.b	d1,d3
	bcc	.p1a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
.p1a1:	add.b	d2,d4
	bcc	.p1a
.p1b:	add.b	d1,d5
	bcc	.p1b1
	add.l	#$10000,d5
	addq.b	#1,d7
.p1b1:	add.b	d2,d6
	bcc	.p1b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bmi	.p1c
	add.l	#$10000,d7
	bra	.p3t
.p1c:	add.l	#$10000,d7
	bmi	.p1r
.p1n:	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p1s2:	move.w	dc_dra,d0		; no more left edge : without right or bottom edge, simple drawing
	and.w	#$c,d0
	beq	enl_s41+4
	; phase 2 : whole segments
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p2px:	DC_COL
.p2r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	SCL_LINE(a2),a2
.p2a:	add.b	d1,d3
	bcc	.p2a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
.p2a1:	add.b	d2,d4
	bcc	.p2a
.p2b:	add.b	d1,d5
	bcc	.p2b1
	add.l	#$10000,d5
	addq.b	#1,d7
.p2b1:	add.b	d2,d6
	bcc	.p2b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bmi	.p2c
	add.l	#$10000,d7
	bra	.p3t
.p2c:	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p2px
	; phase 3 : segments cut by the right edge
.p3t:	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Sp,ea_f55f,0
.p3px:	DC_COL
.p3r:	move.w	a5,d0			; overflow : X + cl - x1 - 1
	add.w	d7,d0
	sub.w	4(a0),d0
	subq.w	#1,d0
	ble	.p3k
	neg.w	d0
	add.w	d7,d0
	bra	.p3k2
.p3k:	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
.p3k2:	move.l	a2,a4
	DC_LINE
	lea	SCL_LINE(a2),a2
.p3a:	add.b	d1,d3
	bcc	.p3a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
	cmp.w	4(a0),a5
	bgt	dc_ret			; X > x1
.p3a1:	add.b	d2,d4
	bcc	.p3a
.p3b:	add.b	d1,d5
	bcc	.p3b1
	addq.b	#1,d7
.p3b1:	add.b	d2,d6
	bcc	.p3b
	add.l	#$10000,d6
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p3px

; --- columns (Col41D.r4877) ---
dec_c41:
	lea	scl_clip,a0		; head 41 (in registers)
	move.w	ea_x-scl_vars(a5),a1
	add.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	add.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	cmp.w	4(a0),a1
	bgt	dc_ret			; X > x1
	move.w	2(a0),d0
	sub.w	a2,d0			; y0 - Y
	ble.s	.ok
	move.w	d7,d1			; high : y (f4a7, bh), then x (f4a6, bl)
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	add.w	d2,a2
	move.w	d3,d6
	add.w	d4,a1
	add.w	d4,a3
	addq.w	#2,a4
.ok:	moveq	#0,d5			; height = ys (+ borrows of dh during xs steps) + 1
	move.b	ea_ys-scl_vars(a5),d5
	move.b	ea_xs-scl_vars(a5),d0
	beq.s	.h1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.h:	sub.b	d2,d4
	bcc.s	.h2
	addq.w	#1,d5
.h2:	sub.b	d1,d3
	bcc.s	.h3
	subq.b	#1,d0
	bgt.s	.h
	bra.s	.h1
.h3:	tst.b	d0
	bgt.s	.h
.h1:	addq.w	#1,d5
	move.w	a1,d0			; X < x0 : entry by the left
	sub.w	(a0),d0
	bge.s	.g
	neg.w	d0
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	add.w	d2,a1
	add.w	d2,a3
	move.w	d3,d7
	add.w	d4,a2
	addq.w	#1,a4
.g:	move.w	4(a0),d0
	addq.w	#1,d0
	sub.w	a1,d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 + ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	(a0),d0
	blt	dc_ret
	cmp.w	4(a0),d0
	ble.s	.fx
	addq.w	#4,a4
.fx:	move.w	6(a0),d0
	addq.w	#1,d0
	sub.w	a2,d0
	move.w	d0,dc_c571-scl_vars(a5)
	ble.s	.fy0
	moveq	#0,d0			; end in y
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	2(a0),d0
	blt	dc_ret
	cmp.w	6(a0),d0
	blt.s	.fy
	addq.w	#8,a4
	bra.s	.fy
.fy0:	add.w	d5,d0			; c571 + height <= 0 : nothing
	ble	dc_ret
	addq.w	#8,a4
.fy:	DC_PIX	3,ea_f55e,ea_Cp,0,d6
	DC_REGS	ea_Cp,1,sub
	move.w	a2,dc_Y-scl_vars(a5)
	move.w	dc_c571-scl_vars(a5),d0
	bsr	dc_reg_c
	move.w	dc_Y,d0			; bp = Y
	cmp.w	6(a0),d0
	blt	.p_
	beq	.p3e			; bp = y1 : phase 3
	sub.w	6(a0),d0		; bp > y1 : cl - (bp - y1) pixels, from y1
	neg.w	d0
	add.w	d7,d0
	ble	dc_ret
	move.b	d0,d7
	move.w	6(a0),d0		; address from y1
	muls	#SCL_LINE,d0
	move.l	scl_target,a2
	add.l	d0,a2
	move.w	a5,d0
	ext.l	d0
	add.l	d0,a2
	SCL_X2	d0
	bra	.p3e
.p_:	sub.w	d7,d0			; bp = Y - (cl - 1)
	addq.w	#1,d0
	move.w	d0,dc_bp
	cmp.w	2(a0),d0
	bge	.p2e
	; phase 1 : columns crossing the top edge
	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Cp,ea_f55e,1
.p1px:	DC_COL
.p1r:	move.w	dc_bp,d0
	cmp.w	2(a0),d0
	bge	.p2e
	sub.w	2(a0),d0		; cl + (bp - y0) pixels
	add.w	d7,d0
	move.b	d0,dc_k
	DC_COLUMN	dc_k
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
.p1a:	add.b	d2,d4
	bcc	.p1a1
	addq.b	#1,d7
	lea	SCL_LINE(a2),a2
	add.l	#$10000,d6
.p1a1:	add.b	d1,d3
	bcc	.p1a
.p1b:	add.b	d2,d6
	bcc	.p1b1
	addq.w	#1,dc_bp
	subq.b	#1,d7
.p1b1:	add.b	d1,d5
	bcc	.p1b
	add.l	#$10000,d5
	bpl	dc_ret
	cmp.w	4(a0),a5
	bgt	dc_ret
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p1px
	; phase 2 : whole columns
.p2e:	move.w	dc_dra,d0
	and.w	#$c,d0
	beq	enl_c41+4
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Cp,ea_f55e,1
.p2px:	DC_COL
.p2r:	DC_COLUMN	d7
	addq.l	#SCL_BPP,a2
.p2a:	add.b	d2,d4
	bcc	.p2a1
	add.l	#$10000,d6
	bpl	.p2a1
	addq.b	#1,d7
	lea	SCL_LINE(a2),a2
.p2a1:	add.b	d1,d3
	bcc	.p2a
.p2b:	add.b	d2,d6
	bcc	.p2b1
	subq.b	#1,d7
.p2b1:	add.b	d1,d5
	bcc	.p2b
	addq.w	#1,a5
	add.l	#$10000,d5
	bpl	.p2x
	tst.l	d6
	bpl	.p2x
	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p2px
.p2x:	move.w	dc_dra,d0		; end of the room : phase 3 if bottom edge
	and.w	#8,d0
	beq	dc_ret
	add.l	#$10000,d7
	; phase 3 : columns cut by the bottom
.p3e:	cmp.w	4(a0),a5
	bgt	dc_ret
	move.w	a5,dc_bp
	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Cp,ea_f55e,1
.p3px:	DC_COL
.p3r:	DC_COLUMN	d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	4(a0),d0
	bgt	dc_ret
.p3b:	add.b	d2,d6
	bcc	.p3nc
	subq.b	#1,d7
	ble	dc_ret
	bra	.p3c
.p3nc:	tst.b	d7
	ble	dc_ret
.p3c:	add.b	d1,d5
	bcc	.p3b
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p3px

; ---------------------------------------------------------------------------------------------
; Family 42 (x and y go back) : head 0x4c0e (entry by the right) ; segments 0x4cfa, columns
; 0x5038.

; --- segments (Seg42D) ---
dec_s42:
	DC_TETE42	0
	moveq	#0,d5			; width = xs (+ borrows of dl during ys steps) + 1
	move.b	ea_xs-scl_vars(a5),d5
	move.b	ea_ys-scl_vars(a5),d0
	beq.s	.l1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.l:	sub.b	d1,d3
	bcc.s	.l2
	addq.w	#1,d5
.l2:	sub.b	d2,d4
	bcc.s	.l3
	subq.b	#1,d0
	bgt.s	.l
	bra.s	.l1
.l3:	tst.b	d0
	bgt.s	.l
.l1:	addq.w	#1,d5
	move.w	a2,d0			; Y > y1 : entry by the bottom
	sub.w	6(a0),d0
	ble.s	.b
	move.w	d7,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	add.w	d2,a3
	sub.w	d2,a2
	move.w	d3,d6
	sub.w	d4,a1
	addq.w	#8,a4
.b:	move.w	a1,d0			; a = X + 1 - x0
	addq.w	#1,d0
	sub.w	(a0),d0
	ble.s	.a0
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 - ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	4(a0),d0
	bgt	dc_ret
	cmp.w	(a0),d0
	bge.s	.fx
	addq.w	#1,a4
	bra.s	.fx
.a0:	add.w	d5,d0			; a + width <= 0 : nothing
	ble	dc_ret
	addq.w	#1,a4
.fx:	move.w	a2,d0			; c571 = Y + 1 - y0
	addq.w	#1,d0
	sub.w	2(a0),d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 - ((n x Sp + f55f) >> 8)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	6(a0),d0
	bgt	dc_ret
	cmp.w	2(a0),d0
	bge.s	.fy
	addq.w	#2,a4
.fy:	move.w	a1,dc_X-scl_vars(a5)	; (read by the phases)
	DC_PIX	$c,ea_f55f,ea_Sp,1,d7
	DC_REGS	ea_Sp,0,sub
	move.w	dc_dra,d0
	and.w	#1,d0
	beq	.p1e
	move.w	dc_X,d0			; X <= x0 : we start from x0, ch:cl -= x0 - X (on 16 bits)
	sub.w	(a0),d0
	bgt	.p1e
	neg.w	d0
	lea	(a2,d0.w*SCL_BPP),a2
	move.b	d4,-(sp)
	move.w	(sp)+,d1		; (d1 = ch:cl)
	move.b	d7,d1
	sub.w	d0,d1
	move.b	d1,d7
	lsr.w	#8,d1
	move.b	d1,d4
	move.b	ea_bl,d1
	bra	.p3
	; phase 1 : segments cut by the right edge (x goes back)
.p1e:	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Sp,ea_f55f,0
.p1px:	DC_COL
.p1r:	move.w	4(a0),d0		; dxv = x1 + 1 - X
	addq.w	#1,d0
	sub.w	a5,d0
	cmp.w	d0,d7
	ble	.p1s2			; cl <= dxv
	move.l	a2,a4
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p1a:	add.b	d1,d3
	bcc	.p1a1
	addq.b	#1,d7
	subq.w	#1,a5
	subq.l	#SCL_BPP,a2
	add.l	#$10000,d5
.p1a1:	add.b	d2,d4
	bcc	.p1a
.p1b:	add.b	d1,d5
	bcc	.p1b1
	subq.b	#1,d7
.p1b1:	add.b	d2,d6
	bcc	.p1b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bpl	.p3d
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p1s2:	move.w	dc_dra,d0		; no more right edge : without left or top edge, simple drawing
	and.w	#3,d0
	beq	enl_s42+4
	; phase 2 : whole segments
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p2px:	DC_COL
.p2r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p2a:	add.b	d1,d3
	bcc	.p2a1
	add.l	#$10000,d5
	bpl	.p2a1
	addq.b	#1,d7
	subq.l	#SCL_BPP,a2
.p2a1:	add.b	d2,d4
	bcc	.p2a
.p2b:	add.b	d1,d5
	bcc	.p2nc
	subq.b	#1,d7
	ble	dc_ret
	bra	.p2b1
.p2nc:	tst.b	d7
	ble	dc_ret
.p2b1:	add.b	d2,d6
	bcc	.p2b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bpl	.p3d
	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p2px
	; phase 3 : segments cut by the left edge
.p3d:	add.l	#$10000,d7
	bmi	.p3
	DC_NEXT	ea_Sp,ea_f55f,0
.p3:	tst.b	d7
	ble	dc_ret
	DC_COL
.p3r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p3b:	add.b	d1,d5
	bcc	.p3nc
	subq.b	#1,d7
	ble	dc_ret
	bra	.p3b1
.p3nc:	tst.b	d7
	ble	dc_ret
.p3b1:	add.b	d2,d6
	bcc	.p3b
	add.l	#$10000,d6
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p3

; --- columns (Col42D) ---
dec_c42:
	DC_TETE42	1
	moveq	#0,d5			; height = ys (+ carries of dh during xs steps) + 1
	move.b	ea_ys-scl_vars(a5),d5
	move.b	ea_xs-scl_vars(a5),d0
	beq.s	.h1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.h:	add.b	d2,d4
	bcc.s	.h2
	addq.w	#1,d5
.h2:	add.b	d1,d3
	bcc.s	.h3
	subq.b	#1,d0
	bgt.s	.h
	bra.s	.h1
.h3:	tst.b	d0
	bgt.s	.h
.h1:	addq.w	#1,d5
	move.w	a2,d0			; column entirely below the bottom : Y - y1 - height > 0
	sub.w	6(a0),d0
	ble.s	.b
	sub.w	d5,d0
	ble.s	.b
	move.w	d7,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	sub.w	d2,a2
	move.w	d3,d6
	sub.w	d4,a1
	add.w	d4,a3
	addq.w	#8,a4
.b:	move.w	a1,d0			; c56f = X + 1 - x0
	addq.w	#1,d0
	sub.w	(a0),d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 - ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	4(a0),d0
	bgt	dc_ret
	cmp.w	(a0),d0
	bge.s	.fx
	addq.w	#1,a4
.fx:	move.w	a2,d0			; c571 = Y + 1 - y0
	addq.w	#1,d0
	sub.w	2(a0),d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 - (((n x Sp + f55f) >> 8) + height)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	d5,d0
	neg.w	d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	6(a0),d0
	bgt	dc_ret
	cmp.w	2(a0),d0
	bge.s	.fy
	addq.w	#2,a4
.fy:	DC_PIX	$c,ea_f55e,ea_Cp,0,d6
	DC_REGS	ea_Cp,1,add
	move.w	a2,dc_bp-scl_vars(a5)	; (Ycur)
	move.w	dc_c571-scl_vars(a5),d0
	btst	#1,dc_dra+1-scl_vars(a5)
	beq.s	.n2
	sub.w	d7,d0			; top edge : c571 -= cl + 1
	subq.w	#1,d0
	move.w	d0,dc_c571-scl_vars(a5)
	bge.s	.n2
	bsr	dc_reg_c
	bra	.p3e
.n2:	cmp.w	6(a0),a2
	bgt.s	.n3
	bsr	dc_reg_c
	bra	.p2e
.n3:	move.w	6(a0),a2		; Yd = y1
	bsr	dc_reg_c
	; phase 1 : columns cut by the bottom
	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Cp,ea_f55e,1
.p1px:	DC_COL
.p1r:	move.w	dc_bp,d0
	cmp.w	6(a0),d0
	ble	.p2e			; bp <= y1
	sub.w	6(a0),d0		; cl - (bp - y1) pixels
	neg.w	d0
	add.w	d7,d0
	ble	.p1v
	move.b	d0,dc_k
	DC_COLUMN	dc_k
.p1v:	subq.l	#SCL_BPP,a2
.p1a:	add.b	d2,d4
	bcc	.p1a1
	subq.b	#1,d7
	add.l	#$10000,d6
	subq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	6(a0),d0
	bge	.p1a1
	lea	-SCL_LINE(a2),a2
.p1a1:	add.b	d1,d3
	bcc	.p1a
.p1b:	add.b	d2,d6
	bcc	.p1b1
	addq.b	#1,d7
.p1b1:	add.b	d1,d5
	bcc	.p1b
	add.l	#$10000,d5
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p1px
	; phase 2 : whole columns
.p2e:	move.w	dc_dra,d0
	and.w	#3,d0
	beq	enl_c42+4
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Cp,ea_f55e,1
.p2px:	DC_COL
.p2r:	DC_COLUMN	d7
	subq.l	#SCL_BPP,a2
.p2a:	add.b	d2,d4
	bcc	.p2a1
	add.l	#$10000,d6
	subq.b	#1,d7
	lea	-SCL_LINE(a2),a2
	subq.w	#1,dc_bp
.p2a1:	add.b	d1,d3
	bcc	.p2a
.p2b:	add.b	d2,d6
	bcc	.p2b1
	addq.b	#1,d7
.p2b1:	add.b	d1,d5
	bcc	.p2b
	add.l	#$10000,d5
	bpl	dc_ret
	tst.l	d6
	bmi	.p2c
	move.w	dc_dra,d0
	and.w	#2,d0
	beq	dc_ret
	add.l	#$10000,d7
	bra	.p3e
.p2c:	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p2px
	; phase 3 : columns cut by the top
.p3e:	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Cp,ea_f55e,1
.p3px:	DC_COL
.p3r:	moveq	#0,d0			; min(cl (1 to 128, else 1), bp - y0 + 1) pixels
	move.b	d7,d0
	beq	.p3u
	cmp.w	#128,d0
	bls	.p3n
.p3u:	moveq	#1,d0
.p3n:	move.w	dc_bp,a4		; limit : bp - y0 + 1
	sub.w	2(a0),a4
	addq.w	#1,a4
	cmp.w	a4,d0
	ble	.p3m
	move.w	a4,d0
.p3m:	move.l	a2,a4
	subq.w	#1,d0
	bmi	.p3v
.p3w:	SCL_SCR
	lea	-SCL_LINE(a4),a4
	dbra	d0,.p3w
.p3v:	subq.l	#SCL_BPP,a2
	add.l	#$10000,d5
	bpl	dc_ret
.p3a:	add.b	d2,d4
	bcc	.p3a1
	subq.b	#1,d7
	lea	-SCL_LINE(a2),a2
	subq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	2(a0),d0
	blt	dc_ret
.p3a1:	add.b	d1,d3
	bcc	.p3a
.p3b:	add.b	d2,d6
	bcc	.p3b1
	addq.b	#1,d7
.p3b1:	add.b	d1,d5
	bcc	.p3b
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p3px

; ---------------------------------------------------------------------------------------------
; Family 5c (x goes back, y advances) : head 0x61f0 (entry by the top) ; segments 0x62e1,
; columns 0x65d2.

; --- segments (Seg5cD) ---
dec_s5c:
	DC_TETE5C	0
	move.w	a1,d0			; c56f = X + 1 - x0
	addq.w	#1,d0
	sub.w	(a0),d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 - ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	4(a0),d0
	bgt	dc_ret
	cmp.w	(a0),d0
	bge.s	.fx
	addq.w	#1,a4
.fx:	move.w	6(a0),d0		; c571 = y1 + 1 - Y
	addq.w	#1,d0
	sub.w	a2,d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 + ((n x Sp + f55f) >> 8)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	2(a0),d0
	blt	dc_ret
	cmp.w	6(a0),d0
	ble.s	.fy
	addq.w	#8,a4
.fy:	DC_PIX	6,ea_f55f,ea_Sp,2,d7
	DC_REGS	ea_Sp,0,sub
	; phase 1 : segments cut by the right edge
	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Sp,ea_f55f,0
.p1px:	DC_COL
.p1r:	move.w	4(a0),d0		; dxv = x1 + 1 - X
	addq.w	#1,d0
	sub.w	a5,d0
	cmp.w	d0,d7
	ble	.p1s2			; cl <= dxv
	move.l	a2,a4
	DC_LINE
	lea	SCL_LINE(a2),a2
.p1a:	add.b	d1,d3
	bcc	.p1a1
	addq.b	#1,d7
	subq.w	#1,a5
	subq.l	#SCL_BPP,a2
	add.l	#$10000,d5
.p1a1:	add.b	d2,d4
	bcc	.p1a
.p1b:	add.b	d1,d5
	bcc	.p1b1
	subq.b	#1,d7
.p1b1:	add.b	d2,d6
	bcc	.p1b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bpl	.p3
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p1s2:	move.w	dc_dra,d0		; no more right edge : without left or bottom edge, simple drawing
	and.w	#9,d0
	beq	enl_s5c+4
	; phase 2 : whole segments
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p2px:	DC_COL
.p2r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	SCL_LINE(a2),a2
.p2a:	add.b	d1,d3
	bcc	.p2a1
	add.l	#$10000,d5
	bpl	.p2a1
	addq.b	#1,d7
	subq.l	#SCL_BPP,a2
.p2a1:	add.b	d2,d4
	bcc	.p2a
.p2b:	add.b	d1,d5
	bcc	.p2b1
	subq.b	#1,d7
.p2b1:	add.b	d2,d6
	bcc	.p2b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bpl	.p3
	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p2px
	; phase 3 : segments cut by the left edge
.p3:	tst.b	d7
	ble	dc_ret
	add.l	#$10000,d7
	bmi	.p3px
	DC_NEXT	ea_Sp,ea_f55f,0
.p3px:	DC_COL
.p3r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	SCL_LINE(a2),a2
.p3b:	add.b	d1,d5
	bcc	.p3b1
	subq.b	#1,d7
	beq	dc_ret
.p3b1:	add.b	d2,d6
	bcc	.p3b
	add.l	#$10000,d6
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p3px

; --- columns (Col5cD) ---
dec_c5c:
	DC_TETE5C	1
	moveq	#0,d5			; height = ys (+ borrows of dh during xs steps) + 1
	move.b	ea_ys-scl_vars(a5),d5
	move.b	ea_xs-scl_vars(a5),d0
	beq.s	.h1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.h:	sub.b	d2,d4
	bcc.s	.h2
	addq.w	#1,d5
.h2:	sub.b	d1,d3
	bcc.s	.h3
	subq.b	#1,d0
	bgt.s	.h
	bra.s	.h1
.h3:	tst.b	d0
	bgt.s	.h
.h1:
	move.w	a1,d0			; c56f = X + 1 - x0
	addq.w	#1,d0
	sub.w	(a0),d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 - ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	4(a0),d0
	bgt	dc_ret
	cmp.w	(a0),d0
	bge.s	.fx
	addq.w	#1,a4
.fx:	move.w	6(a0),d0		; c571 = y1 + 1 - Y
	addq.w	#1,d0
	sub.w	a2,d0
	move.w	d0,dc_c571-scl_vars(a5)
	ble.s	.fy0
	moveq	#0,d0			; end in y : Y0 + ((n x Sp + f55f) >> 8)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	2(a0),d0
	blt	dc_ret
	cmp.w	6(a0),d0
	blt.s	.fy
	addq.w	#8,a4
	bra.s	.fy
.fy0:	add.w	d5,d0
	ble	dc_ret
	addq.w	#8,a4
.fy:	DC_PIX	6,ea_f55e,ea_Cp,0,d6
	DC_REGS	ea_Cp,1,sub
	move.w	a2,dc_Y-scl_vars(a5)
	move.w	dc_c571-scl_vars(a5),d0
	bsr	dc_reg_c
	move.w	dc_Y,d0
	cmp.w	6(a0),d0
	blt	.p_
	beq	.p3e			; Y = y1 : phase 3
	sub.w	6(a0),d0		; Y > y1 : cl - (Y - y1) pixels, from y1
	neg.w	d0
	add.w	d7,d0
	ble	dc_ret
	move.b	d0,d7
	move.w	6(a0),d0		; address from y1
	muls	#SCL_LINE,d0
	move.l	scl_target,a2
	add.l	d0,a2
	move.w	a5,d0
	ext.l	d0
	add.l	d0,a2
	SCL_X2	d0
	bra	.p3e
.p_:	sub.w	d7,d0			; bp = Y - (cl - 1)
	addq.w	#1,d0
	move.w	d0,dc_bp
	cmp.w	2(a0),d0
	bge	.p2e
	; phase 1 : columns crossing the top edge
	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Cp,ea_f55e,1
.p1px:	DC_COL
.p1r:	move.w	dc_bp,d0
	cmp.w	2(a0),d0
	bge	.p2e
	sub.w	2(a0),d0
	add.w	d7,d0
	move.b	d0,dc_k
	DC_COLUMN	dc_k
	subq.l	#SCL_BPP,a2
	subq.w	#1,a5
.p1a:	add.b	d2,d4
	bcc	.p1a1
	addq.b	#1,d7
	lea	SCL_LINE(a2),a2
	add.l	#$10000,d6
.p1a1:	add.b	d1,d3
	bcc	.p1a
.p1b:	add.b	d2,d6
	bcc	.p1b1
	addq.w	#1,dc_bp
	subq.b	#1,d7
.p1b1:	add.b	d1,d5
	bcc	.p1b
	add.l	#$10000,d5
	bpl	dc_ret
	cmp.w	(a0),a5
	blt	dc_ret			; X < x0
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p1px
	; phase 2 : whole columns
.p2e:	move.w	dc_dra,d0
	and.w	#9,d0
	beq	enl_c5c+4
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Cp,ea_f55e,1
.p2px:	DC_COL
.p2r:	DC_COLUMN	d7
	subq.l	#SCL_BPP,a2
.p2a:	add.b	d2,d4
	bcc	.p2a1
	add.l	#$10000,d6
	bpl	.p2a1
	addq.b	#1,d7
	lea	SCL_LINE(a2),a2
.p2a1:	add.b	d1,d3
	bcc	.p2a
.p2b:	add.b	d2,d6
	bcc	.p2b1
	subq.b	#1,d7
.p2b1:	add.b	d1,d5
	bcc	.p2b
	subq.w	#1,a5
	add.l	#$10000,d5
	bpl	dc_ret
	tst.l	d6
	bmi	.p2c
	move.w	dc_dra,d0
	and.w	#8,d0
	beq	dc_ret
	add.l	#$10000,d7
	bra	.p3e
.p2c:	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p2px
	; phase 3 : columns cut by the bottom
.p3e:	cmp.w	4(a0),a5
	bgt	dc_ret
	move.w	a5,dc_bp
	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Cp,ea_f55e,1
.p3px:	DC_COL
.p3r:	DC_COLUMN	d7
	subq.l	#SCL_BPP,a2
	subq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	(a0),d0
	blt	dc_ret
.p3b:	add.b	d2,d6
	bcc	.p3nc
	subq.b	#1,d7
	ble	dc_ret
	bra	.p3c
.p3nc:	tst.b	d7
	ble	dc_ret
.p3c:	add.b	d1,d5
	bcc	.p3b
	add.l	#$10000,d5
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p3px

; ---------------------------------------------------------------------------------------------
; Family 5e (x advances, y goes back) : head 0x696c (without clipping) ; segments 0x69e2 (phases of the
; segments 41, y goes back), columns 0x6db7 (phases of the columns 42, x advances).

; --- segments (Seg5eD) ---
dec_s5e:
	lea	scl_clip,a0		; head 5e (in registers)
	move.w	ea_x-scl_vars(a5),a1
	add.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	sub.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	moveq	#0,d5			; width = xs (+ carries of dl during ys steps) + 1
	move.b	ea_xs-scl_vars(a5),d5
	move.b	ea_ys-scl_vars(a5),d0
	beq.s	.l1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.l:	add.b	d1,d3
	bcc.s	.l2
	addq.w	#1,d5
.l2:	add.b	d2,d4
	bcc.s	.l3
	subq.b	#1,d0
	bgt.s	.l
	bra.s	.l1
.l3:	tst.b	d0
	bgt.s	.l
.l1:	addq.w	#1,d5
	move.w	a1,d0			; X + width < x0 : entry by the left
	add.w	d5,d0
	sub.w	(a0),d0
	bge.s	.g
	neg.w	d0
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	add.w	d2,a1
	move.w	d3,d7
	sub.w	d4,a2
	add.w	d4,a3
	addq.w	#1,a4
.g:	move.w	a2,d0			; Y > y1 : entry by the bottom
	sub.w	6(a0),d0
	ble.s	.b
	move.w	d7,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	add.w	d2,a3
	sub.w	d2,a2
	move.w	d3,d6
	add.w	d4,a1
	addq.w	#8,a4
.b:	move.w	4(a0),d0		; c56f = x1 + 1 - X
	addq.w	#1,d0
	sub.w	a1,d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 + ((n x Cp + f55e) >> 8) + xs + 1 (16 bits)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_X0-scl_vars(a5),d0
	move.b	ea_xs-scl_vars(a5),d1
	add.w	d1,d0
	addq.w	#1,d0
	cmp.w	(a0),d0
	blt	dc_ret
	cmp.w	4(a0),d0
	ble.s	.fx
	addq.w	#4,a4
.fx:	move.w	a2,d0			; c571 = Y + 1 - y0
	addq.w	#1,d0
	sub.w	2(a0),d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 - ((n x Sp + f55f) >> 8)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	neg.w	d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	6(a0),d0
	bgt	dc_ret
	cmp.w	2(a0),d0
	bge.s	.fy
	addq.w	#2,a4
.fy:	DC_PIX	9,ea_f55f,ea_Sp,1,d7
	DC_REGS	ea_Sp,0,add
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	swap	d5			; c56f -= cl (high word of d5 : -c56f)
	add.w	d0,d5
	swap	d5
	tst.l	d5
	bpl	.p3t
	; phase 1 : segments cut by the left edge
	tst.l	d7
	bmi	.p1px
	bra	.p1n
.p1px:	DC_COL
.p1r:	move.w	(a0),d0
	sub.w	a5,d0			; x0 - X
	ble	.p1s2
	lea	(a2,d0.w*SCL_BPP),a4
	sub.w	d7,d0
	neg.w	d0			; cl - (x0 - X) pixels from x0
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p1a:	add.b	d1,d3
	bcc	.p1a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
.p1a1:	add.b	d2,d4
	bcc	.p1a
.p1b:	add.b	d1,d5
	bcc	.p1b1
	add.l	#$10000,d5
	addq.b	#1,d7
.p1b1:	add.b	d2,d6
	bcc	.p1b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bmi	.p1c
	add.l	#$10000,d7
	bra	.p3t
.p1c:	add.l	#$10000,d7
	bmi	.p1r
.p1n:	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p1s2:	move.w	dc_dra,d0		; no more left edge : without top or right edge, simple drawing
	and.w	#6,d0
	beq	enl_s5e+4
	; phase 2 : whole segments
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p1px
.p2px:	DC_COL
.p2r:	move.l	a2,a4
	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p2a:	add.b	d1,d3
	bcc	.p2a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
.p2a1:	add.b	d2,d4
	bcc	.p2a
.p2b:	add.b	d1,d5
	bcc	.p2b1
	add.l	#$10000,d5
	addq.b	#1,d7
.p2b1:	add.b	d2,d6
	bcc	.p2b
	add.l	#$10000,d6
	bpl	dc_ret
	tst.l	d5
	bmi	.p2c
	add.l	#$10000,d7
	bra	.p3t
.p2c:	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p2px
	; phase 3 : segments cut by the right edge
.p3t:	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Sp,ea_f55f,0
.p3px:	DC_COL
.p3r:	move.w	a5,d0			; overflow : X + cl - x1 - 1
	add.w	d7,d0
	sub.w	4(a0),d0
	subq.w	#1,d0
	ble	.p3k
	neg.w	d0
	add.w	d7,d0
	bra	.p3k2
.p3k:	move.w	d7,d0			; (cl : bits 8 to 15 of d7 zero)
.p3k2:	move.l	a2,a4
	DC_LINE
	lea	-SCL_LINE(a2),a2
.p3a:	add.b	d1,d3
	bcc	.p3a1
	subq.b	#1,d7
	addq.l	#SCL_BPP,a2
	addq.w	#1,a5
	cmp.w	4(a0),a5
	bgt	dc_ret			; X > x1
.p3a1:	add.b	d2,d4
	bcc	.p3a
.p3b:	add.b	d1,d5
	bcc	.p3b1
	addq.b	#1,d7
.p3b1:	add.b	d2,d6
	bcc	.p3b
	add.l	#$10000,d6
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Sp,ea_f55f,0
	bra	.p3px


; --- columns (Col5eD) ---
dec_c5e:
	lea	scl_clip,a0		; head 5e (in registers)
	move.w	ea_x-scl_vars(a5),a1
	add.w	d1,a1			; X
	move.w	ea_y-scl_vars(a5),a2
	sub.w	d0,a2			; Y
	move.w	a1,dc_X0-scl_vars(a5)
	move.w	a2,dc_Y0-scl_vars(a5)
	move.w	d3,d6
	move.w	d4,d7
	move.b	d3,ea_f55e-scl_vars(a5)	; f55e = f4a6
	move.w	ea_Sp-scl_vars(a5),d0
	add.b	d4,d0
	move.b	d0,ea_f55f-scl_vars(a5)	; f55f = f4a7 + Sp & $ff
	sub.l	a3,a3
	sub.l	a4,a4
	moveq	#0,d5			; height = ys (+ carries of dh during xs steps) + 1
	move.b	ea_ys-scl_vars(a5),d5
	move.b	ea_xs-scl_vars(a5),d0
	beq.s	.h1
	moveq	#0,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
.h:	add.b	d2,d4
	bcc.s	.h2
	addq.w	#1,d5
.h2:	add.b	d1,d3
	bcc.s	.h3
	subq.b	#1,d0
	bgt.s	.h
	bra.s	.h1
.h3:	tst.b	d0
	bgt.s	.h
.h1:	addq.w	#1,d5
	move.w	(a0),d0			; X < x0 : entry by the left
	sub.w	a1,d0
	ble.s	.g
	move.w	d6,d1
	moveq	#0,d2
	move.b	ea_bl-scl_vars(a5),d2
	move.w	d7,d3
	moveq	#0,d4
	move.b	ea_bh-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d6
	add.w	d2,a1
	add.w	d2,a3
	move.w	d3,d7
	sub.w	d4,a2
	addq.w	#1,a4
.g:	move.w	a2,d0			; column entirely below the bottom : Y - y1 - height > 0
	sub.w	6(a0),d0
	ble.s	.b
	sub.w	d5,d0
	ble.s	.b
	move.w	d7,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	move.w	d6,d3
	moveq	#0,d4
	move.b	ea_bl-scl_vars(a5),d4
	bsr	dc_skip
	move.w	d1,d7
	sub.w	d2,a2
	move.w	d3,d6
	add.w	d4,a1
	add.w	d4,a3
	addq.w	#8,a4
.b:	move.w	4(a0),d0		; c56f = x1 + 1 - X
	addq.w	#1,d0
	sub.w	a1,d0
	ble	dc_ret
	move.w	d0,dc_c56f-scl_vars(a5)
	moveq	#0,d0			; end in x : X0 + ((n x Cp + f55e) >> 8)
	move.w	(a6),d0
	mulu	ea_Cp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55e-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	dc_X0-scl_vars(a5),d0
	cmp.w	(a0),d0
	blt	dc_ret
	cmp.w	4(a0),d0
	ble.s	.fx
	addq.w	#4,a4
.fx:	move.w	a2,d0			; c571 = Y + 1 - y0
	addq.w	#1,d0
	sub.w	2(a0),d0
	ble	dc_ret
	move.w	d0,dc_c571-scl_vars(a5)
	moveq	#0,d0			; end in y : Y0 - (((n x Sp + f55f) >> 8) + height)
	move.w	(a6),d0
	mulu	ea_Sp-scl_vars(a5),d0
	moveq	#0,d1
	move.b	ea_f55f-scl_vars(a5),d1
	add.l	d1,d0
	lsr.l	#8,d0
	add.w	d5,d0
	neg.w	d0
	add.w	dc_Y0-scl_vars(a5),d0
	cmp.w	6(a0),d0
	bgt	dc_ret
	cmp.w	2(a0),d0
	bge.s	.fy
	addq.w	#2,a4
.fy:	DC_PIX	9,ea_f55e,ea_Cp,0,d6
	DC_REGS	ea_Cp,1,add
	move.w	a2,dc_bp-scl_vars(a5)	; (Ycur)
	move.w	dc_c571-scl_vars(a5),d0
	btst	#1,dc_dra+1-scl_vars(a5)
	beq.s	.n2
	sub.w	d7,d0			; top edge : c571 -= cl + 1
	subq.w	#1,d0
	move.w	d0,dc_c571-scl_vars(a5)
	bge.s	.n2
	bsr	dc_reg_c
	bra	.p3e
.n2:	cmp.w	6(a0),a2
	bgt.s	.n3
	bsr	dc_reg_c
	bra	.p2e
.n3:	move.w	6(a0),a2		; Yd = y1
	bsr	dc_reg_c
	; phase 1 : columns cut by the bottom
	tst.l	d7
	bmi	.p1px
	DC_NEXT	ea_Cp,ea_f55e,1
.p1px:	DC_COL
.p1r:	move.w	dc_bp,d0
	cmp.w	6(a0),d0
	ble	.p2e			; bp <= y1
	sub.w	6(a0),d0		; cl - (bp - y1) pixels
	neg.w	d0
	add.w	d7,d0
	ble	.p1v
	move.b	d0,dc_k
	DC_COLUMN	dc_k
.p1v:	addq.l	#SCL_BPP,a2
.p1a:	add.b	d2,d4
	bcc	.p1a1
	subq.b	#1,d7
	add.l	#$10000,d6
	subq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	6(a0),d0
	bge	.p1a1
	lea	-SCL_LINE(a2),a2
.p1a1:	add.b	d1,d3
	bcc	.p1a
.p1b:	add.b	d2,d6
	bcc	.p1b1
	addq.b	#1,d7
.p1b1:	add.b	d1,d5
	bcc	.p1b
	add.l	#$10000,d5
	bpl	dc_ret
	add.l	#$10000,d7
	bmi	.p1r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p1px
	; phase 2 : whole columns
.p2e:	move.w	dc_dra,d0
	and.w	#6,d0
	beq	enl_c5e+4
	tst.l	d7
	bmi	.p2px
	DC_NEXT	ea_Cp,ea_f55e,1
.p2px:	DC_COL
.p2r:	DC_COLUMN	d7
	addq.l	#SCL_BPP,a2
.p2a:	add.b	d2,d4
	bcc	.p2a1
	add.l	#$10000,d6
	subq.b	#1,d7
	lea	-SCL_LINE(a2),a2
	subq.w	#1,dc_bp
.p2a1:	add.b	d1,d3
	bcc	.p2a
.p2b:	add.b	d2,d6
	bcc	.p2b1
	addq.b	#1,d7
.p2b1:	add.b	d1,d5
	bcc	.p2b
	add.l	#$10000,d5
	bpl	dc_ret
	tst.l	d6
	bmi	.p2c
	move.w	dc_dra,d0
	and.w	#2,d0
	beq	dc_ret
	add.l	#$10000,d7
	bra	.p3e
.p2c:	add.l	#$10000,d7
	bmi	.p2r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p2px
	; phase 3 : columns cut by the top
.p3e:	tst.l	d7
	bmi	.p3px
	DC_NEXT	ea_Cp,ea_f55e,1
.p3px:	DC_COL
.p3r:	moveq	#0,d0			; min(cl (1 to 128, else 1), bp - y0 + 1) pixels
	move.b	d7,d0
	beq	.p3u
	cmp.w	#128,d0
	bls	.p3n
.p3u:	moveq	#1,d0
.p3n:	move.w	dc_bp,a4		; limit : bp - y0 + 1
	sub.w	2(a0),a4
	addq.w	#1,a4
	cmp.w	a4,d0
	ble	.p3m
	move.w	a4,d0
.p3m:	move.l	a2,a4
	subq.w	#1,d0
	bmi	.p3v
.p3w:	SCL_SCR
	lea	-SCL_LINE(a4),a4
	dbra	d0,.p3w
.p3v:	addq.l	#SCL_BPP,a2
	add.l	#$10000,d5
	bpl	dc_ret
.p3a:	add.b	d2,d4
	bcc	.p3a1
	subq.b	#1,d7
	lea	-SCL_LINE(a2),a2
	subq.w	#1,dc_bp
	move.w	dc_bp,d0
	cmp.w	2(a0),d0
	blt	dc_ret
.p3a1:	add.b	d1,d3
	bcc	.p3a
.p3b:	add.b	d2,d6
	bcc	.p3b1
	addq.b	#1,d7
.p3b1:	add.b	d1,d5
	bcc	.p3b
	add.l	#$10000,d7
	bmi	.p3r
	DC_NEXT	ea_Cp,ea_f55e,1
	bra	.p3px


	section	data
; clipped drawings : family x 2 + columns (0 : not written yet)
dec_routines:
	dc.l	dec_s41,dec_c41,dec_s42,dec_c42,dec_s5c,dec_c5c,dec_s5e,dec_c5e

	section	bss
dc_X:		ds.w	1
dc_Y:		ds.w	1
dc_X0:		ds.w	1
dc_Y0:		ds.w	1
dc_dra:		ds.w	1
dc_c56f:	ds.w	1
dc_c571:	ds.w	1
dc_bp:		ds.w	1
dc_k:		ds.b	1
	even
	section	text
