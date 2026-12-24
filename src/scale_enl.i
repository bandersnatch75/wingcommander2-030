; scale_enl.i - rotated enlargement of SUPERTM.DRV (scale >= $100, angle other than 0/90/180/270,
; four mirrors), to the pixel (included by scale.i ; 16 bits : a pixel's colour is kept
; in a6 ; 8 bits : its index in byte ea_col, pointed to by a3). Specification : tools-py/wc/scale.py
; (_rotation_enlarged, _segments, _columns) and enlarged_cut.py (cut drawings).
;
; rot_enlarged : same variables and same image format as rot_reduced. Each pixel of the image
; becomes a small parallelogram : horizontal segments (raw |cos| < |sin|) or upward columns
; (else), whose length and start advance by the raw bytes |cos| and |sin| ;
; from a line of the image to the next, the start advances by xs, ys steps (8-bit accumulators of
; sin' and cos' = |sin| x s >> 8 and |cos| x s >> 8, on 16 bits). Eight handlers (table
; scl_enl : signs, box, loop A to D, drawing family 41, 42, 5c, 5e) ; eight drawing
; routines (ENL_SEG, ENL_COL : parameters fixed at assembly).
; Output : scl_nboite / scl_box like rot_reduced ; image that overflows the rectangle : cut
; drawings (scale_dec.i).

	section	text

rot_enlarged:
	ifeq	SCL_BPP-1
	move.l	#ea_col,scl_palette	; (a3 -> index of the current pixel)
	endc
	clr.w	scl_nboite
	clr.w	scl_missing
	move.l	a0,ev_img
	bsr	scl_handler	; d0 = angle (0-179), d1 = handler
	mulu	#SCL_ENL_T,d1
	lea	scl_enl,a5
	add.l	d1,a5
	move.l	scl_trig,a1
	moveq	#0,d1
	move.b	(a1,d0.w),d1		; bl = raw |cos|
	moveq	#0,d2
	move.b	360(a1,d0.w),d2		; bh = raw |sin|
	move.b	d1,ea_bl
	move.b	d2,ea_bh
	cmp.b	d2,d1
	scs	ea_seg			; segments if bl < bh (unsigned), columns else
	move.w	scl_s,d3
	mulu	d3,d1
	lsr.l	#8,d1			; Cp = bl x s >> 8 (16 bits)
	mulu	d3,d2
	lsr.l	#8,d2			; Sp
	move.w	d1,ea_Cp
	move.w	d2,ea_Sp
	move.w	4(a0),d3		; T = top
	move.w	d3,d4
	mulu	d2,d4
	lsr.l	#8,d4			; tS = T x Sp >> 8
	move.w	d3,d5
	mulu	d1,d5
	lsr.l	#8,d5			; tC
	move.w	2(a0),d3		; G = left
	move.w	d3,ev_ga
	move.w	d3,d6
	mulu	d1,d6
	lsr.l	#8,d6			; gC
	move.w	d3,d7
	mulu	d2,d7
	lsr.l	#8,d7			; gS
	move.w	2(a0),d3
	add.w	(a0),d3
	addq.w	#1,d3
	move.w	d3,ea_Wn		; Wn = left + right + 1
	move.w	4(a0),d0
	add.w	6(a0),d0
	addq.w	#1,d0
	move.w	d0,ea_Hn		; Hn = top + bottom + 1
	mulu	d1,d0			; hb = (Hn x Cp + Wn x Sp + 255) >> 8
	move.w	d3,d1
	mulu	d2,d1
	add.l	d1,d0
	add.l	#255,d0
	lsr.l	#8,d0
	move.w	d0,ev_hb
	move.w	ea_Hn,d0		; lb = (Hn x Sp + Wn x Cp + 255) >> 8
	mulu	ea_Sp,d0
	move.w	ea_Wn,d1
	mulu	ea_Cp,d1
	add.l	d1,d0
	add.l	#255,d0
	lsr.l	#8,d0
	move.w	d0,ev_lb
	; starting corner : bx = x +- tS +- gC, bp = y +- tC +- gS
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
	; box : anchor shifted by +- (m16(P, Q) + 1) on x or y
	move.b	(a5)+,d4		; on x (1) / y (0)
	move.b	(a5)+,d5		; sign
	ext.w	d5
	move.w	ea_Hn,d2		; P : Hn (0) / Wn (1)
	tst.b	(a5)+
	beq.s	.p
	move.w	ea_Wn,d2
.p:	move.w	ea_Cp,d3		; Q : Cp (0) / Sp (1)
	tst.b	(a5)+
	beq.s	.q
	move.w	ea_Sp,d3
.q:	mulu	d3,d2
	lsr.l	#8,d2
	addq.w	#1,d2
	muls	d5,d2
	tst.b	d4
	beq.s	.dy
	add.w	d2,d0
	bra.s	.bo
.dy:	add.w	d2,d1
.bo:	move.w	d0,d2
	tst.b	(a5)+
	bpl.s	.bx
	sub.w	ev_lb,d0
	bra.s	.bx2
.bx:	add.w	ev_lb,d2
.bx2:	move.w	d1,d3
	tst.b	(a5)+
	bpl.s	.by
	sub.w	ev_hb,d1
	bra.s	.by2
.by:	add.w	ev_hb,d3
.by2:	tst.w	scl_single
	bne	scl_raw_restore
	bsr	scl_box_rect		; reject (Z = 0 : nothing) / cut (d4) / scl_box
	bne	.over
	move.b	(a5)+,d0		; loop of the lines (0 to 3 : A to D)
	ext.w	d0
	move.b	(a5)+,d1		; drawing family (0 to 3 : 41, 42, 5c, 5e)
	ext.w	d1
	add.w	d1,d1			; routine : family x 2 + columns
	tst.b	ea_seg
	bne.s	.r
	addq.w	#1,d1
.r:	lea	enl_routines,a1
	tst.w	d4
	beq.s	.r2
	lea	dec_routines,a1		; image that overflows : cut drawing
.r2:	move.l	(a1,d1.w*4),d1
	bne.s	.r3
	move.w	#1,scl_missing		; (cut drawing not written yet)
	bra	.over
.r3:	move.l	d1,ea_rout
	; loop A (before, -1, +1), B (after, +1, -1), C (before if bl < bh, -1, -1), D (before if
	; bl >= bh, +1, +1 ; and starting y - 1 if bl >= bh)
	lea	enl_loops,a1
	lsl.w	#2,d0
	add.w	d0,a1
	move.b	(a1)+,d2		; before : 1 yes, 2 if bl < bh, 3 if bl >= bh, 0 no
	move.b	(a1)+,d3
	ext.w	d3
	move.w	d3,ea_mvx
	move.b	(a1)+,d3
	ext.w	d3
	move.w	d3,ea_mvy
	move.w	ev_bp,d3
	cmp.b	#3,d2
	bne.s	.av
	tst.b	ea_seg
	bne.s	.av
	subq.w	#1,d3			; (D, bl >= bh)
.av:	move.w	d3,ea_y
	move.w	ev_bx,ea_x
	moveq	#1,d3
	cmp.b	#1,d2
	beq.s	.av2
	moveq	#0,d3
	cmp.b	#2,d2
	bne.s	.av1
	tst.b	ea_seg
	sne	d3
	bra.s	.av2
.av1:	cmp.b	#3,d2
	bne.s	.av2
	tst.b	ea_seg
	seq	d3
.av2:	move.b	d3,ea_front
	; lines of the image (variables through a5)
	lea	scl_vars,a5
	move.l	ev_img-scl_vars(a5),a0
	lea	8(a0),a1
	move.l	a1,ea_segp-scl_vars(a5)
	move.w	4(a0),d0
	neg.w	d0
	move.w	d0,ea_r-scl_vars(a5)			; r = -top
	move.w	4(a0),d0
	add.w	6(a0),d0
	addq.w	#1,d0
	move.w	d0,ea_nlig-scl_vars(a5)
	clr.b	ea_accx-scl_vars(a5)
	clr.b	ea_accy-scl_vars(a5)
.rank:	move.w	ea_Sp-scl_vars(a5),d0		; xs = (Sp >> 8) + carry of accx += Sp & $ff
	add.b	d0,ea_accx-scl_vars(a5)
	scs	d1
	neg.b	d1
	lsr.w	#8,d0
	add.b	d1,d0
	move.b	d0,ea_xs-scl_vars(a5)
	move.w	ea_Cp-scl_vars(a5),d0		; ys likewise with Cp
	add.b	d0,ea_accy-scl_vars(a5)
	scs	d1
	neg.b	d1
	lsr.w	#8,d0
	add.b	d1,d0
	move.b	d0,ea_ys-scl_vars(a5)
	tst.b	ea_front-scl_vars(a5)
	beq.s	.tr
	bsr	enl_advance
.tr:	move.b	ea_xs-scl_vars(a5),d0
	or.b	ea_ys-scl_vars(a5),d0
	beq.s	.lsuiv			; xs = ys = 0 : line not drawn
.sg:	move.l	ea_segp-scl_vars(a5),a6		; segments of line r
	move.w	(a6),d0
	beq.s	.lsuiv
	move.w	4(a6),d1
	cmp.w	ea_r-scl_vars(a5),d1
	bgt.s	.lsuiv
	blt.s	.saute
	bsr	enl_segment
	lea	scl_vars,a5
	move.l	ea_segp-scl_vars(a5),a6
	move.w	(a6),d0
.saute:	addq.w	#1,d0
	and.w	#-2,d0
	lea	6(a6,d0.w),a6
	move.l	a6,ea_segp-scl_vars(a5)
	bra.s	.sg
.lsuiv:	addq.w	#1,ea_r-scl_vars(a5)
	subq.w	#1,ea_nlig-scl_vars(a5)
	beq.s	.over
	tst.b	ea_front-scl_vars(a5)
	bne	.rank
	bsr	enl_advance
	bra	.rank
.over:	rts

; start of the line : x += mvx x xs, y += mvy x ys
enl_advance:
	moveq	#0,d0
	move.b	ea_xs-scl_vars(a5),d0
	tst.w	ea_mvx-scl_vars(a5)
	bpl.s	.x
	neg.w	d0
.x:	add.w	d0,ea_x-scl_vars(a5)
	moveq	#0,d0
	move.b	ea_ys-scl_vars(a5),d0
	tst.w	ea_mvy-scl_vars(a5)
	bpl.s	.y
	neg.w	d0
.y:	add.w	d0,ea_y-scl_vars(a5)
	rts

; A segment of the image (a6) : start X, Y, fractions, then the drawing routine (ea_rout).
enl_segment:
	move.w	2(a6),d0
	add.w	ev_ga-scl_vars(a5),d0		; c0 (16 bits)
	mulu	scl_s-scl_vars(a5),d0
	lsr.l	#8,d0			; u = c0 x s >> 8 (16 bits)
	move.w	d0,d1
	moveq	#0,d2
	move.b	ea_bh-scl_vars(a5),d2
	mulu	d2,d0			; t = u x bh
	moveq	#0,d4
	move.b	d0,d4			; f4a7
	lsr.l	#8,d0			; (16 bits)
	move.b	ea_bl-scl_vars(a5),d2
	mulu	d2,d1			; t = u x bl
	moveq	#0,d3
	move.b	d1,d3			; f4a6 (dl)
	lsr.l	#8,d1
	move.l	ea_rout-scl_vars(a5),a0
	jmp	(a0)			; (d0, d1 : shifts in y, in x ; signs by the routine)

; Routine "segments" (horizontal to the right, one screen line after the other) : \1 sgx,
; \2 sgy (starting shift), \3 starting ah (1 : high byte of X, 0 : f4a7), \4 ops of the
; initialisation (+1 / -1), \5 stop (0 : jne, 1 : jg), \6 starting ch (0 : f4a7, 1 : the
; counter), \7 dy, \8 dx, \9 cl in loop B.
; Registers : d1 = bl, d2 = bh, d3 = dl, d4 = ch, d5 = dh, d6 = ah, d7 = cl, a1 = pixels,
; a2 = (X, Y), a3 = palette, a6 = colour.
; Next pixel in registers (the phases only use the low bytes of d1, d2, d3) : high word
; of d1 = f55x (high byte) : integer part of Sp / Cp (low byte) ; high word of d3 = fractional
; part << 8 ; high word of d2 = -n. \1 = ea_Sp / ea_Cp, \2 = ea_f55f / ea_f55e (a5 = base).
; Modifies d0.
DC_PREP	macro
	move.w	\1-scl_vars(a5),d0
	swap	d3
	move.w	d0,d3
	lsl.w	#8,d3
	swap	d3
	swap	d1
	move.b	\2-scl_vars(a5),d1
	lsl.w	#8,d1
	lsr.w	#8,d0
	move.b	d0,d1
	swap	d1
	swap	d2
	move.w	ea_n-scl_vars(a5),d2
	neg.w	d2
	swap	d2
	endm

; f55x += fraction ; d0.b = integer part + carry ; n -= 1 (N = 1 : still > 0)
DC_STEP	macro
	addq.l	#1,a1
	swap	d1
	swap	d3
	add.w	d3,d1
	scs	d0
	swap	d3
	neg.b	d0
	add.b	d1,d0
	swap	d1
	add.l	#$10000,d2
	endm

ENL_SEG	macro
	dc.w	$6000,.de\@-*		; bra.w .de (size imposed : routine + 4 = resumed by a cut
	dc.w	$6000,.re\@-*		; drawing, current registers) ; bra.w .re
.de\@:	move.w	ea_x-scl_vars(a5),d5
	ifgt	\1
	add.w	d1,d5			; X
	else
	sub.w	d1,d5
	endc
	move.w	ea_y-scl_vars(a5),d6
	ifgt	\2
	add.w	d0,d6			; Y
	else
	sub.w	d0,d6
	endc
	lea	6(a6),a1
	move.w	(a6),ea_n-scl_vars(a5)
	move.w	d6,d7
	muls	#SCL_LINE,d7
	move.l	scl_target-scl_vars(a5),a2
	add.l	d7,a2
	move.w	d5,d7
	ext.l	d7
	add.l	d7,a2
	SCL_X2	d7			; (X, Y)
	move.l	scl_palette-scl_vars(a5),a3
	move.w	ea_Sp-scl_vars(a5),d0		; f55f = f4a7 + Sp & $ff, c559 = Sp >> 8 + carry
	move.b	d4,ea_f55f-scl_vars(a5)
	add.b	d0,ea_f55f-scl_vars(a5)
	scs	d7
	neg.b	d7
	lsr.w	#8,d0
	add.b	d0,d7
	move.b	d7,ea_c559-scl_vars(a5)
	ifne	\3
	move.w	d5,d6
	lsr.w	#8,d6			; ah = high byte of X (register leftover of the original)
	else
	move.b	d4,d6			; ah = f4a7
	endc
	move.b	d3,d5			; dh = dl
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
	moveq	#0,d7
	move.b	ea_xs-scl_vars(a5),d7		; cl
	move.b	ea_ys-scl_vars(a5),d0		; counter
	beq.s	.ii\@
.i\@:
	ifgt	\4
	add.b	d1,d5			; dh += bl
	else
	sub.b	d1,d5
	endc
	bcc.s	.i1\@
	addq.b	#1,d7
.i1\@:
	ifgt	\4
	add.b	d2,d6			; ah += bh
	else
	sub.b	d2,d6
	endc
	bcc.s	.i2\@
	subq.b	#1,d0
	ifeq	\5
	bne.s	.i\@
	else
	bgt.s	.i\@
	endc
	bra.s	.ii\@
.i2\@:
	ifne	\5
	tst.b	d0
	bgt.s	.i\@
	else
	bra.s	.i\@
	endc
.ii\@:
	ifne	\6
	move.b	d0,d4			; ch = counter
	endc
	move.b	ea_c559-scl_vars(a5),d0
	ext.w	d0			; -c55x in the high word of d7 (cl only uses its low byte there)
	neg.w	d0
	swap	d7
	move.w	d0,d7
	swap	d7
	DC_PREP	ea_Sp,ea_f55f
.re\@:	tst.l	d7
	bmi.s	.px\@
	bra.s	.su\@
.px\@:	moveq	#0,d0
	move.b	(a1),d0
	SCL_COUL6		; colour
.li\@:	move.l	a2,a4			; cl pixels to the right
	moveq	#0,d0
	move.b	d7,d0
	subq.w	#1,d0
	bmi.s	.v\@
.w\@:	SCL_ECRP
	dbra	d0,.w\@
.v\@:	lea	\7*SCL_LINE(a2),a2	; Y += dy
.a\@:	add.b	d1,d3			; dl += bl
	bcc.s	.a1\@
	ifgt	\8
	subq.b	#1,d7			; cl -= dx, X += dx
	addq.l	#SCL_BPP,a2
	else
	addq.b	#1,d7
	subq.l	#SCL_BPP,a2
	endc
.a1\@:	add.b	d2,d4			; ch += bh
	bcc.s	.a\@
.b\@:	add.b	d1,d5			; dh += bl
	bcc.s	.b1\@
	ifgt	\9
	addq.b	#1,d7
	else
	subq.b	#1,d7
	endc
.b1\@:	add.b	d2,d6			; ah += bh
	bcc.s	.b\@
	add.l	#$10000,d7		; c559 -= 1
	bmi.s	.li\@
.su\@:	DC_STEP				; next pixel (c559 = Sp >> 8 + carry)
	bpl.s	.f\@
	tst.b	d0
	beq.s	.su\@
	ext.w	d0			; -c55x in the high word of d7 (cl only uses its low byte there)
	neg.w	d0
	swap	d7
	move.w	d0,d7
	swap	d7
	bra.s	.px\@
.f\@:	rts
	endm

; Routine "columns" (vertical upwards, one column after the other) : \1 sgx, \2 sgy, \3 ops
; of the initialisation, \4 stop (0 : jne, 1 : jg), \5 dx, \6 dyA (carry of ch : cl and y),
; \7 cl in loop B. Registers as ENL_SEG.
ENL_COL	macro
	dc.w	$6000,.de\@-*		; bra.w .de (size imposed : routine + 4 = resumed by a cut
	dc.w	$6000,.re\@-*		; drawing, current registers) ; bra.w .re
.de\@:	move.w	ea_x-scl_vars(a5),d5
	ifgt	\1
	add.w	d1,d5
	else
	sub.w	d1,d5
	endc
	move.w	ea_y-scl_vars(a5),d6
	ifgt	\2
	add.w	d0,d6
	else
	sub.w	d0,d6
	endc
	lea	6(a6),a1
	move.w	(a6),ea_n-scl_vars(a5)
	move.w	d6,d7
	muls	#SCL_LINE,d7
	move.l	scl_target-scl_vars(a5),a2
	add.l	d7,a2
	move.w	d5,d7
	ext.l	d7
	add.l	d7,a2
	SCL_X2	d7
	move.l	scl_palette-scl_vars(a5),a3
	move.w	ea_Cp-scl_vars(a5),d0		; f55e = dl + Cp & $ff, c558 = Cp >> 8 + carry
	move.b	d3,ea_f55e-scl_vars(a5)
	add.b	d0,ea_f55e-scl_vars(a5)
	scs	d7
	neg.b	d7
	lsr.w	#8,d0
	add.b	d0,d7
	move.b	d7,ea_c558-scl_vars(a5)
	move.b	d4,d6			; ah = f4a7
	move.b	d3,d5			; dh = dl
	move.b	ea_bl-scl_vars(a5),d1
	move.b	ea_bh-scl_vars(a5),d2
	moveq	#0,d7
	move.b	ea_ys-scl_vars(a5),d7		; cl
	move.b	ea_xs-scl_vars(a5),d0		; counter
	beq.s	.ii\@
.i\@:
	ifgt	\3
	add.b	d2,d6			; ah += bh
	else
	sub.b	d2,d6
	endc
	bcc.s	.i1\@
	addq.b	#1,d7
.i1\@:
	ifgt	\3
	add.b	d1,d5			; dh += bl
	else
	sub.b	d1,d5
	endc
	bcc.s	.i2\@
	subq.b	#1,d0
	ifeq	\4
	bne.s	.i\@
	else
	bgt.s	.i\@
	endc
	bra.s	.ii\@
.i2\@:
	ifne	\4
	tst.b	d0
	bgt.s	.i\@
	else
	bra.s	.i\@
	endc
.ii\@:	move.b	ea_c558-scl_vars(a5),d0		; (ch = f4a7 : d4)
	ext.w	d0			; -c55x in the high word of d7 (cl only uses its low byte there)
	neg.w	d0
	swap	d7
	move.w	d0,d7
	swap	d7
	DC_PREP	ea_Cp,ea_f55e
.re\@:	tst.l	d7
	bmi.s	.px\@
	bra.s	.su\@
.px\@:	moveq	#0,d0
	move.b	(a1),d0
	SCL_COUL6
.co\@:	move.l	a2,a4			; upward column : cl pixels (at least 1)
	moveq	#0,d0
	move.b	d7,d0
	beq.s	.un\@
	cmp.w	#128,d0			; (the original's dec / jg : cl pixels for 1 to 128, else 1)
	bls.s	.n\@
.un\@:	moveq	#1,d0
.n\@:	subq.w	#1,d0
.w\@:	SCL_SCR
	lea	-SCL_LINE(a4),a4
	dbra	d0,.w\@
	ifgt	\5
	addq.l	#SCL_BPP,a2			; X += dx
	else
	subq.l	#SCL_BPP,a2
	endc
.a\@:	add.b	d2,d4			; ch += bh
	bcc.s	.a1\@
	ifgt	\6
	addq.b	#1,d7			; cl += dyA, Y += dyA
	lea	SCL_LINE(a2),a2
	else
	subq.b	#1,d7
	lea	-SCL_LINE(a2),a2
	endc
.a1\@:	add.b	d1,d3			; dl += bl
	bcc.s	.a\@
.b\@:	add.b	d2,d6			; ah += bh
	bcc.s	.b1\@
	ifgt	\7
	addq.b	#1,d7
	else
	subq.b	#1,d7
	endc
.b1\@:	add.b	d1,d5			; dh += bl
	bcc.s	.b\@
	add.l	#$10000,d7		; c558 -= 1
	bmi.s	.co\@
.su\@:	DC_STEP
	bpl.s	.f\@
	tst.b	d0
	ble.s	.su\@
	ext.w	d0			; -c55x in the high word of d7 (cl only uses its low byte there)
	neg.w	d0
	swap	d7
	move.w	d0,d7
	swap	d7
	bra.s	.px\@
.f\@:	rts
	endm

enl_s41:	ENL_SEG	1,1,1,1,0,0,1,1,1
enl_c41:	ENL_COL	1,1,-1,0,1,1,-1
enl_s42:	ENL_SEG	-1,-1,0,-1,1,1,-1,-1,-1
enl_c42:	ENL_COL	-1,-1,1,1,-1,-1,1
enl_s5c:	ENL_SEG	-1,1,0,-1,1,0,1,-1,-1
enl_c5c:	ENL_COL	-1,1,-1,0,-1,1,-1
enl_s5e:	ENL_SEG	1,-1,0,1,1,0,-1,1,1
enl_c5e:	ENL_COL	1,-1,1,0,1,-1,1

	section	data
enl_routines:
	dc.l	enl_s41,enl_c41,enl_s42,enl_c42,enl_s5c,enl_c5c,enl_s5e,enl_c5e
; loops A to D : before (1 yes, 0 no, 2 if bl < bh, 3 if bl >= bh), mvx, mvy, (padding)
enl_loops:
	dc.b	1,-1,1,0, 0,1,-1,0, 2,-1,-1,0, 3,1,1,0
; handlers (like scl_gest, with tS, gC, tC, gS, Hn / Wn, Cp / Sp) ; loop ; family
SCL_ENL_T	equ	12
scl_enl:
	dc.b	1,-1,-1,-1,	1,-1,0,1,	1,1,	0,0	; f43, A, 41
	dc.b	1,1,-1,1,	0,-1,1,1,	-1,1,	0,1	; fdf, A, 42
	dc.b	-1,-1,1,-1,	0,-1,0,0,	1,1,	1,0	; 107d, B, 41
	dc.b	-1,1,1,1,	1,1,0,1,	-1,-1,	1,1	; 1119, B, 42
	dc.b	1,1,1,-1,	0,-1,0,0,	-1,1,	2,2	; 127c, C, 5c
	dc.b	1,-1,1,1,	1,1,1,0,	-1,-1,	2,3	; 131a, C, 5e
	dc.b	-1,1,-1,-1,	1,1,0,1,	-1,1,	3,2	; 13b6, D, 5c
	dc.b	-1,-1,-1,1,	0,-1,1,1,	1,1,	3,3	; 1450, D, 5e
	even

	section	bss
ea_rout:	ds.l	1
ea_segp:	ds.l	1
ea_Cp:		ds.w	1
ea_Sp:		ds.w	1
ea_Hn:		ds.w	1
ea_Wn:		ds.w	1
ea_x:		ds.w	1
ea_y:		ds.w	1
ea_mvx:		ds.w	1
ea_mvy:		ds.w	1
ea_r:		ds.w	1
ea_nlig:	ds.w	1
ea_n:		ds.w	1
ea_bl:		ds.b	1
ea_bh:		ds.b	1
ea_seg:		ds.b	1
ea_front:	ds.b	1
ea_accx:	ds.b	1
ea_accy:	ds.b	1
ea_xs:		ds.b	1
ea_ys:		ds.b	1
ea_f55f:	ds.b	1
ea_c559:	ds.b	1
ea_f55e:	ds.b	1
ea_c558:	ds.b	1
ea_col:		ds.b	1		; index of the current pixel (8 bits)
	even
	section	text

	include	"scale_dec.i"
