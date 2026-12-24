; scenetrans.i - the ten transitions of the scenes (68030 ; model : tools-py/wc/transitions.py, test_transitions.py against the
; original). Op A5h : 0x4b1bb (play.s : tr_change) -> 0x47750 begin, 0x47846 step, 0x478cd end. The block (0x82 bytes of the
; near heap, the PC's order, as the original's : transitions.py says each word) ; the copies through DEE6 (ASK : SCENE.PRG's
; pl_copy marks the lines), the circles' own copies (0x536c0) straight into the picture. a5 = the PC's DS. The mode 0 (never used :
; 0x4b1bb gives 1) : its steps as the mode 1's, its end the whole picture.

TR_X	equ	$4a				; (the columns' DDA : acc ; +2 add... : 46 add, 48 lim)
TR_Y	equ	$50				; (the rows' : 4C add, 4E lim)

; d0 = offset in the block -> its word (signed use) in d0 ; a4 = the block
TRW	macro
	RW	\1(a4),\2
	endm
TWW	macro
	WW	\1,\2(a4)
	endm

; --- 0x47750 (source, picture, kind, time, mode, block) -> d0 = 1 begun, 0 not ------------------------------------------------
tr_begin:
	movem.l	d2-d7/a1-a4,-(sp)
	moveq	#0,d0
	move.w	10(a0),d0
	lea	(a5,d0.l),a4
	move.w	4(a0),d7			; the kind
	cmp.w	#9,d7
	bhi	.no
	moveq	#0,d0				; the descriptors : the source at +0, +20 ; the picture at +10, +30
	move.w	(a0),d0
	lea	(a5,d0.l),a1
	moveq	#12-1,d1
.s:	move.b	(a1),(a4)+
	move.b	(a1)+,$20-1(a4)
	dbra	d1,.s
	moveq	#0,d0
	move.w	2(a0),d0
	lea	(a5,d0.l),a1
	addq.l	#4,a4
	moveq	#12-1,d1
.d:	move.b	(a1),(a4)+
	move.b	(a1)+,$20-1(a4)
	dbra	d1,.d
	lea	-$1c(a4),a4
	TWW	d7,$40
	move.w	8(a0),d0
	TWW	d0,$44
	clr.w	$64(a4)
	TRW	$18,d0				; width - 1, height - 1 (the picture's)
	TRW	$14,d1
	sub.w	d1,d0
	TWW	d0,$5e
	TRW	$1a,d1
	TRW	$16,d2
	sub.w	d2,d1
	TWW	d1,$60
	cmp.w	d1,d0
	blt	.y
	move.b	#1,$68(a4)
	clr.b	$69(a4)
	TWW	d0,$62
	bra	.k
.y:	clr.b	$68(a4)
	move.b	#1,$69(a4)
	TWW	d1,$62
.k:	move.w	6(a0),d6			; the time
	cmp.w	#4,d7
	blo	.side
	cmp.w	#8,d7
	blo	.corner
	bsr	tr_circle_begin
	tst.w	d0
	beq	.no
	bra	.clock
.side:	bsr	tr_side_begin
	bra	.clock
.corner:
	bsr	tr_corner_begin
.clock:	move.l	#$d132,d0			; (the clock at the start)
	bsr	sc_clockw
	TWW	d0,$7a
	move.l	#$d130,d0
	bsr	sc_clockw
	TWW	d0,$78
	moveq	#1,d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d7/a1-a4
	rts

; tr_dda : d2 = the units, d6 = the time, d3 = the DDA's offset (acc ; add - 4, lim - 2)
tr_dda:
	cmp.w	d6,d2
	ble	.few
	WW	d2,-2(a4,d3.w)			; lim = n, add = t, 5A = 1, 58 = 1
	WW	d6,-4(a4,d3.w)
	WI	1,$5a(a4)
	WI	1,$58(a4)
	bra	.h
.few:	WI	1,-2(a4,d3.w)			; lim = 1, add = 1, 5A = t, 58 = n
	WI	1,-4(a4,d3.w)
	TWW	d6,$5a
	TWW	d2,$58
.h:	RW	-4(a4,d3.w),d0
	asr.w	#1,d0
	WW	d0,(a4,d3.w)
	TRW	$58,d0
	asr.w	#1,d0
	TWW	d0,$5c
	rts

; --- kinds 0 to 3 : rows or columns from a side ---------------------------------------------------------------------------
; d7 = the kind -> d4 = the coordinate's offset in a rectangle (0 x, 2 y), d5 = 1 from the high side
tr_side_of:
	move.b	.t(pc,d7.w*2),d4
	ext.w	d4
	move.b	.t+1(pc,d7.w*2),d5
	ext.w	d5
	rts
.t:	dc.b	2,0, 0,1, 2,1, 0,0

tr_side_begin:
	bsr	tr_side_of
	lea	4(a4),a1			; the source's rectangle -> +24, the picture's -> +34
	bsr	.one
	lea	$14(a4),a1
	bsr	.one
	TRW	$5e,d2
	moveq	#TR_X,d3
	tst.w	d4
	beq	.n
	TRW	$60,d2
	moveq	#TR_Y,d3
.n:	addq.w	#1,d2
	TWW	d2,$66
	bra	tr_dda
.one:	tst.w	d5
	bne	.hi
	RW	(a1,d4.w),d0
	subq.w	#1,d0
	bra	.p
.hi:	RW	4(a1,d4.w),d0
	addq.w	#1,d0
.p:	WW	d0,$20(a1,d4.w)
	WW	d0,$24(a1,d4.w)
	rts

; tr_elapsed : the clock awaited (it must move) ; d6.l = the ticks (+1 past one) ; Z = 1 : not yet (the steps' DDA)
tr_elapsed:
.w:	move.l	#$d130,d0
	bsr	sc_clockw
	move.w	d0,d2
	move.l	#$d132,d0
	bsr	sc_clockw
	move.w	d0,d3
	TRW	$78,d0
	TRW	$7a,d1
	cmp.w	d2,d0
	bne	.go
	cmp.w	d3,d1
	beq	.w
.go:	swap	d3
	move.w	d2,d3				; now
	swap	d1
	move.w	d0,d1				; then
	move.l	d3,d6
	sub.l	d1,d6
	moveq	#1,d0
	cmp.l	d0,d6
	ble	.k
	addq.l	#1,d6
.k:	TWW	d2,$78
	swap	d3
	TWW	d3,$7a
	TRW	$5c,d0
	TRW	$58,d1
	add.w	d1,d0
	TWW	d0,$5c
	TRW	$5a,d1
	cmp.w	d1,d0
	blt	.not
	sub.w	d1,d0
	TWW	d0,$5c
	moveq	#1,d0
	rts
.not:	moveq	#0,d0
	rts

; tr_advance : d6.l = the ticks, d3 = the units' DDA (acc), d4 = the second's (0 : none) -> d2 = the units, d3 = the second's
tr_advance:
	movem.l	d4-d7/a1,-(sp)
	move.w	d4,a1
	moveq	#0,d2				; di
	moveq	#0,d5				; v2
	moveq	#0,d7				; the count
.o:	cmp.l	d6,d7
	bge	.e
	RW	$64(a4),d0
	RW	$66(a4),d1
	cmp.w	d1,d0
	bge	.e
.i:	RW	(a4,d3.w),d4			; acc >= lim : out
	RW	-2(a4,d3.w),d1
	cmp.w	d1,d4
	bge	.x
	RW	$64(a4),d0
	RW	$66(a4),d1
	cmp.w	d1,d0
	bge	.x
	RW	-4(a4,d3.w),d1
	add.w	d1,d4
	WW	d4,(a4,d3.w)
	addq.w	#1,d2
	addq.w	#1,d0
	TWW	d0,$64
	bra	.i
.x:	RW	(a4,d3.w),d4
	RW	-2(a4,d3.w),d1
	sub.w	d1,d4
	WW	d4,(a4,d3.w)
	move.w	a1,d1
	beq	.c
.y:	RW	(a4,d1.w),d4			; the second : while acc < lim
	RW	-2(a4,d1.w),d0
	cmp.w	d0,d4
	bge	.y1
	RW	-4(a4,d1.w),d0
	add.w	d0,d4
	WW	d4,(a4,d1.w)
	addq.w	#1,d5
	bra	.y
.y1:	sub.w	d0,d4
	WW	d4,(a4,d1.w)
.c:	addq.l	#1,d7
	bra	.o
.e:	move.w	d5,d3
	movem.l	(sp)+,d4-d7/a1
	rts

; tr_copy : DEE6 (block + 20, block + 30)
tr_copy:
	move.l	a4,d0
	sub.l	a5,d0
	move.w	d0,d1
	add.w	#$20,d0
	ARG	0,d0
	add.w	#$30,d1
	ARG	1,d1
	ASK	$dee6,2
	rts

; tr_finish : 72 = 6E, 74 = 70 -> d0 = 1 : done
tr_finish:
	move.w	$6e(a4),$72(a4)
	move.w	$70(a4),$74(a4)
	moveq	#0,d0
	move.w	$64(a4),d1
	cmp.w	$66(a4),d1
	bne	.r
	moveq	#1,d0
.r:	rts

; tr_side_grow : d2 = the units ; the rectangles +24, +34 grown on their side (d4, d5)
tr_side_grow:
	lea	$24(a4),a1
	bsr	.one
	lea	$34(a4),a1
.one:	tst.w	d5
	bne	.hi
	RW	4(a1,d4.w),d0			; low : lo = hi + 1, hi += di
	move.w	d0,d1
	addq.w	#1,d0
	add.w	d2,d1
	bra	.p
.hi:	RW	(a1,d4.w),d1			; high : hi = lo - 1, lo -= di
	move.w	d1,d0
	subq.w	#1,d1
	sub.w	d2,d0
.p:	WW	d0,(a1,d4.w)
	WW	d1,4(a1,d4.w)
	rts

tr_side_step:
	bsr	tr_elapsed
	beq	.r
	TRW	$40,d7
	bsr	tr_side_of
	moveq	#TR_X,d3
	tst.w	d4
	beq	.a
	moveq	#TR_Y,d3
.a:	move.w	d4,-(sp)
	moveq	#0,d4
	bsr	tr_advance
	move.w	(sp)+,d4
	bsr	tr_side_grow
	bsr	tr_copy
	bra	tr_finish
.r:	rts

tr_side_end:
	move.w	$64(a4),d0
	cmp.w	$66(a4),d0
	beq	.r
	tst.w	$44(a4)
	beq	tr_whole
	TRW	$40,d7
	bsr	tr_side_of
	TRW	$66,d2
	TRW	$64,d0
	sub.w	d0,d2
	bsr	tr_side_grow
	bra	tr_copy
.r:	rts

; tr_whole : DEE6 (block + 0, block + 10) : the whole picture (mode 0's end)
tr_whole:
	move.l	a4,d0
	sub.l	a5,d0
	ARG	0,d0
	add.w	#$10,d0
	ARG	1,d0
	ASK	$dee6,2
	rts

; --- kinds 4 to 7 : a rectangle growing from a corner -----------------------------------------------------------------------
tr_corner_begin:
	TRW	$08,d0				; 72 : x1 - x0 + 1 (from the right : 5, 6), else -1
	TRW	$04,d1
	sub.w	d1,d0
	addq.w	#1,d0
	moveq	#-1,d1
	cmp.w	#5,d7
	beq	.x
	cmp.w	#6,d7
	beq	.x
	move.w	d1,d0
.x:	TWW	d0,$72
	TRW	$0a,d0				; 74 : y1 - y0 + 1 (from the bottom : 6, 7), else -1
	TRW	$06,d1
	sub.w	d1,d0
	addq.w	#1,d0
	moveq	#-1,d1
	cmp.w	#6,d7
	bhs	.y
	move.w	d1,d0
.y:	TWW	d0,$74
	TRW	$5e,d2
	addq.w	#1,d2
	TWW	d2,$66
	cmp.w	d6,d2
	ble	.few
	TWW	d2,$48				; 48 = w, 46 = t, 4E = h, 4C = t, 5A = 1, 58 = 1
	TWW	d6,$46
	TRW	$60,d0
	addq.w	#1,d0
	TWW	d0,$4e
	TWW	d6,$4c
	WI	1,$5a(a4)
	WI	1,$58(a4)
	bra	.h
.few:	WI	1,$48(a4)			; 48 = 1, 46 = 1, 4E = h - 1, 4C = w - 1, 5A = t, 58 = 66
	WI	1,$46(a4)
	move.w	$60(a4),$4e(a4)
	move.w	$5e(a4),$4c(a4)
	TWW	d6,$5a
	TWW	d2,$58
.h:	TRW	$46,d0
	asr.w	#1,d0
	TWW	d0,$4a
	TRW	$4c,d0
	asr.w	#1,d0
	TWW	d0,$50
	TRW	$58,d0
	asr.w	#1,d0
	TWW	d0,$5c
	rts

; tr_strip : a1 = a base rectangle (the source's +4, the picture's +14), d4 = 0 the columns' strip, 1 the rows' (transitions.py
; corner_rects ; tr_6e... : the block's words, tr_extra : 2 for the end of kinds 6, 7) -> d0-d3 = x0, y0, x1, y1
tr_strip:
	movem.l	d4-d7,-(sp)
	RW	(a1),d0
	RW	2(a1),d1
	RW	4(a1),d2
	RW	6(a1),d3
	move.w	tr_kind,d5
	subq.w	#4,d5
	add.w	d5,d5
	add.w	d4,d5				; (kind - 4) * 2 + strip
	jmp	.t(pc,d5.w*4)
.t:	bra.w	.c4
	bra.w	.r4
	bra.w	.c5
	bra.w	.r5
	bra.w	.c6
	bra.w	.r6
	bra.w	.c7
	bra.w	.r7
.c4:	move.w	d0,d2				; (x0 + 72 + 1, y0, x0 + 6E, y0 + 74)
	add.w	tr_6e,d2
	add.w	tr_72,d0
	addq.w	#1,d0
	move.w	d1,d3
	add.w	tr_74,d3
	bra	.r
.r4:	move.w	d0,d2				; (x0, y0 + 74 + 1, x0 + 6E, y0 + 70)
	add.w	tr_6e,d2
	move.w	d1,d3
	add.w	tr_70,d3
	add.w	tr_74,d1
	addq.w	#1,d1
	bra	.r
.c5:	move.w	d0,d2				; (x0 + 6E, y0, x0 + 72 - 1, y0 + 74)
	add.w	tr_72,d2
	subq.w	#1,d2
	add.w	tr_6e,d0
	move.w	d1,d3
	add.w	tr_74,d3
	bra	.r
.r5:	add.w	tr_6e,d0			; (x0 + 6E, y0 + 74 + 1, x1, y0 + 70)
	move.w	d1,d3
	add.w	tr_70,d3
	add.w	tr_74,d1
	addq.w	#1,d1
	bra	.r
.c6:	move.w	d0,d2				; (x0 + 6E, y0 + 74, x0 + 72 - 1, y1)
	add.w	tr_72,d2
	subq.w	#1,d2
	add.w	tr_6e,d0
	add.w	tr_74,d1
	bra	.r
.r6:	add.w	tr_6e,d0			; (x0 + 6E, y0 + 70, x1, y0 + 74 - 1 (+ extra))
	move.w	d1,d3
	add.w	tr_74,d3
	add.w	tr_extra,d3
	subq.w	#1,d3
	add.w	tr_70,d1
	bra	.r
.c7:	move.w	d0,d2				; (x0 + 72 + 1, y0 + 74, x0 + 6E, y1)
	add.w	tr_6e,d2
	add.w	tr_72,d0
	addq.w	#1,d0
	add.w	tr_74,d1
	bra	.r
.r7:	move.w	d0,d2				; (x0, y0 + 70, x0 + 6E, y0 + 74 - 1 (+ extra))
	add.w	tr_6e,d2
	move.w	d1,d3
	add.w	tr_74,d3
	add.w	tr_extra,d3
	subq.w	#1,d3
	add.w	tr_70,d1
.r:	movem.l	(sp)+,d4-d7
	rts

; tr_strip_set : d4 = the strip : the source's (+24) and the picture's (+34) rectangles set to it
tr_strip_set:
	lea	4(a4),a1
	bsr	tr_strip
	WW	d0,$24(a4)
	WW	d1,$26(a4)
	WW	d2,$28(a4)
	WW	d3,$2a(a4)
	lea	$14(a4),a1
	bsr	tr_strip
	WW	d0,$34(a4)
	WW	d1,$36(a4)
	WW	d2,$38(a4)
	WW	d3,$3a(a4)
	rts

; tr_corner_load : the block's 6E, 70, 72, 74 -> tr_6e..., the kind
tr_corner_load:
	TRW	$6e,d0
	move.w	d0,tr_6e
	TRW	$70,d0
	move.w	d0,tr_70
	TRW	$72,d0
	move.w	d0,tr_72
	TRW	$74,d0
	move.w	d0,tr_74
	TRW	$40,d0
	move.w	d0,tr_kind
	rts

tr_corner_step:
	bsr	tr_elapsed
	beq	.r
	moveq	#TR_X,d3
	moveq	#TR_Y,d4
	bsr	tr_advance			; d2 = di, d3 = v2
	TRW	$40,d7
	TRW	$72,d0				; 6E = 72 - di (5, 6), + di
	cmp.w	#5,d7
	beq	.xm
	cmp.w	#6,d7
	beq	.xm
	add.w	d2,d0
	bra	.x
.xm:	sub.w	d2,d0
.x:	TWW	d0,$6e
	TRW	$74,d0				; 70 = 74 - v2 (6, 7), + v2
	cmp.w	#6,d7
	bhs	.ym
	add.w	d3,d0
	bra	.y
.ym:	sub.w	d3,d0
.y:	TWW	d0,$70
	bsr	tr_corner_load
	clr.w	tr_extra
	move.w	d3,d6				; (v2)
	cmp.w	#6,d7				; the columns : 4, 5 : 74 >= 0 ; 6, 7 : y1 - y0 >= 74 (the source's)
	bhs	.c67
	tst.w	tr_74
	bmi	.rows
	bra	.cols
.c67:	TRW	$0a,d0
	TRW	$06,d1
	sub.w	d1,d0
	cmp.w	tr_74,d0
	blt	.rows
.cols:	tst.w	d2
	beq	.rows
	moveq	#0,d4
	bsr	tr_strip_set
	bsr	tr_copy
.rows:	tst.w	d6
	beq	.f
	moveq	#1,d4
	bsr	tr_strip_set
	bsr	tr_copy
.f:	bra	tr_finish
.r:	rts

tr_corner_end:
	move.w	$64(a4),d0
	cmp.w	$66(a4),d0
	beq	.r
	tst.w	$44(a4)
	beq	tr_whole
	TRW	$40,d7
	TRW	$08,d0				; 6E : x1 - x0 (4, 7), 0 ; 70 : y1 - y0 (4, 5), 0
	TRW	$04,d1
	sub.w	d1,d0
	cmp.w	#5,d7
	beq	.x0
	cmp.w	#6,d7
	bne	.x
.x0:	moveq	#0,d0
.x:	TWW	d0,$6e
	TRW	$0a,d0
	TRW	$06,d1
	sub.w	d1,d0
	cmp.w	#6,d7
	blo	.y
	moveq	#0,d0
.y:	TWW	d0,$70
	bsr	tr_corner_load
	clr.w	tr_extra
	tst.w	tr_74
	bmi	.rows
	moveq	#0,d4
	bsr	tr_strip_set
	bsr	tr_copy
.rows:	cmp.w	#6,d7
	blo	.e
	move.w	#2,tr_extra			; (kinds 6, 7 : their end's rows one lower, as the original)
.e:	moveq	#1,d4
	bsr	tr_strip_set
	bra	tr_copy
.r:	rts

; --- kinds 8, 9 : a circle ----------------------------------------------------------------------------------------------------
; tr_isqrt (0x291f0) : d0.l -> d0.w = its square root (bit by bit, a 16-bit remainder). Destroys d1-d3.
tr_isqrt:
	moveq	#0,d1				; bx
	moveq	#0,d2				; di
	moveq	#16-1,d3
.l:	lsl.l	#1,d0
	roxl.w	#1,d1
	lsl.l	#1,d0
	roxl.w	#1,d1
	add.w	d2,d2
	move.w	d2,-(sp)
	add.w	d2,d2
	addq.w	#1,d2				; si = di * 2 + 1
	cmp.w	d1,d2
	bhi	.n
	sub.w	d2,d1
	move.w	(sp)+,d2
	addq.w	#1,d2
	dbra	d3,.l
	move.w	d2,d0
	rts
.n:	move.w	(sp)+,d2
	dbra	d3,.l
	move.w	d2,d0
	rts

tr_circle_begin:
	clr.w	$56(a4)
	TRW	$60,d0				; 76 = 60 / 2 + 1
	ext.l	d0
	divs.w	#2,d0
	addq.w	#1,d0
	TWW	d0,$76
	moveq	#0,d5
	move.w	d0,d5
	add.l	d5,d5				; (the tables' bytes)
	move.l	d5,d0
	movem.l	d6-d7/a0-a6,-(sp)
	bsr	sy_malloc
	movem.l	(sp)+,d6-d7/a0-a6
	TWW	d0,$6a
	tst.l	d0
	beq	.no
	move.l	d5,d0
	movem.l	d6-d7/a0-a6,-(sp)
	bsr	sy_malloc
	movem.l	(sp)+,d6-d7/a0-a6
	TWW	d0,$6c
	tst.l	d0
	bne	.ok
	TRW	$6a,d0
	ARG	0,d0
	ASK	$508d,1
	bra	.no
.ok:	move.w	#$ffff,d1			; the tables : FFFF (8), 12Ch (9)
	cmp.w	#8,d7
	beq	.f
	move.w	#$2c01,d1			; (12Ch, the PC's order)
.f:	moveq	#0,d0
	RW	$6a(a4),d0
	lea	(a5,d0.l),a1
	RW	$6c(a4),d0
	lea	(a5,d0.l),a2
	TRW	$76,d2
	bra	.f1
.f0:	move.w	d1,(a1)+
	move.w	d1,(a2)+
.f1:	dbra	d2,.f0
	TRW	$5e,d0				; 66 = sqrt(5E^2 + 60^2) / 2 + 1
	muls.w	d0,d0
	TRW	$60,d1
	muls.w	d1,d1
	add.l	d1,d0
	bsr	tr_isqrt
	and.l	#$ffff,d0
	lsr.l	#1,d0
	addq.w	#1,d0
	move.w	d0,d2
	TWW	d2,$66
	moveq	#$56,d3
	bsr	tr_dda
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

; tr_table (0x535f0) : d0 = a table (near), d1 = the radius, d2 = its rows : the circle's half width at each row from the centre
; (midpoint), FFFF past it
tr_table:
	movem.l	d2-d7/a1,-(sp)
	and.l	#$ffff,d0
	lea	(a5,d0.l),a1
	move.w	d1,d7				; r
	move.w	d2,d6				; n
	moveq	#0,d2				; di (x)
	move.w	d7,d3				; si (y)
	moveq	#1,d4
	sub.w	d7,d4
	add.w	d4,d4				; cx = (1 - r) * 2
	cmp.w	d6,d3
	bge	.s0
	move.w	d3,d0
	add.w	d0,d0
	WW	d2,(a1,d0.w)
.s0:	move.w	d3,d5				; (the last row stored)
.l:	tst.w	d3
	ble	.e
	tst.w	d4
	bge	.p
	move.w	d4,d0				; cx < 0 : (cx + si) * 2 - 1 > 0 : diagonal ; else x + 1
	add.w	d3,d0
	add.w	d0,d0
	subq.w	#1,d0
	bgt	.dg
	addq.w	#1,d2
	move.w	d2,d0
	add.w	d0,d0
	addq.w	#1,d0
	add.w	d0,d4
	bra	.c
.p:	beq	.dg				; cx > 0 : (cx - di) * 2 - 1 > 0 : y - 1 ; else diagonal
	move.w	d4,d0
	sub.w	d2,d0
	add.w	d0,d0
	subq.w	#1,d0
	ble	.dg
	subq.w	#1,d3
	move.w	d3,d0
	add.w	d0,d0
	moveq	#1,d1
	sub.w	d0,d1
	add.w	d1,d4
	bra	.c
.dg:	addq.w	#1,d2
	subq.w	#1,d3
	move.w	d2,d0
	sub.w	d3,d0
	addq.w	#1,d0
	add.w	d0,d0
	add.w	d0,d4
.c:	cmp.w	d5,d3
	beq	.l
	cmp.w	d6,d3
	bge	.ns
	move.w	d3,d0
	add.w	d0,d0
	WW	d2,(a1,d0.w)
.ns:	move.w	d3,d5
	bra	.l
.e:	tst.w	d7
	bne	.t
	move.w	#$ffff,(a1)
.t:	move.w	d7,d0
	addq.w	#1,d0
	bra	.t1
.t0:	move.w	d0,d1
	add.w	d1,d1
	move.w	#$ffff,(a1,d1.w)
	addq.w	#1,d0
.t1:	cmp.w	d6,d0
	blt	.t0
	movem.l	(sp)+,d2-d7/a1
	rts

; tr_geo : a1 = a descriptor (+20 the source's, +30 the picture's), the source's sizes in tr_half... -> a2 = its buffer, d4 = e + x0,
; d5 = f + x0, d6 = the up rows' table (near : (g + y0) * 2 + its table), d7 = the down rows' ((hf + y0) * 2 + its table)
tr_geo:
	moveq	#0,d0
	RW	(a1),d0
	lsl.l	#4,d0
	add.l	pc_base,d0
	move.l	d0,a2
	RW	4(a1),d0			; x0
	move.w	tr_e,d4
	add.w	d0,d4
	move.w	tr_f,d5
	add.w	d0,d5
	RW	6(a1),d0			; y0
	RW	2(a1),d1			; its lines' table
	move.w	tr_g,d6
	add.w	d0,d6
	add.w	d6,d6
	add.w	d1,d6
	move.w	tr_hf,d7
	add.w	d0,d7
	add.w	d7,d7
	add.w	d1,d7
	rts

; tr_ring (0x536c0) : d0 = the smaller circle's table, d1 = the larger's (near) : on each row from the centre, down then up, the
; pixels between the two circles, right then left (source +20 -> picture +30) ; the larger's FFFF ends it
tr_ring:
	movem.l	d0-d7/a0-a3/a6,-(sp)
	and.l	#$ffff,d0
	and.l	#$ffff,d1
	lea	(a5,d0.l),a3			; the smaller
	lea	(a5,d1.l),a6			; the larger
	lea	$20(a4),a1			; the source's sizes
	RW	8(a1),d0
	RW	4(a1),d1
	sub.w	d1,d0
	addq.w	#1,d0				; w
	move.w	d0,d1
	addq.w	#1,d1
	lsr.w	#1,d1				; half
	move.w	d1,tr_half
	subq.w	#1,d1
	move.w	d1,tr_e
	lsr.w	#1,d0
	move.w	d0,tr_f
	RW	$a(a1),d0
	RW	6(a1),d1
	sub.w	d1,d0
	addq.w	#1,d0				; h
	move.w	d0,d1
	addq.w	#1,d1
	lsr.w	#1,d1				; hh : the rows
	move.w	d1,tr_rows
	subq.w	#1,d1
	move.w	d1,tr_g
	lsr.w	#1,d0
	move.w	d0,tr_hf
	bsr	tr_geo
	move.l	a2,tr_sb
	movem.w	d4-d7,tr_s			; (e, f, up, down : the source's)
	lea	$30(a4),a1
	bsr	tr_geo
	move.l	a2,tr_db
	movem.w	d4-d7,tr_d
	moveq	#0,d7				; 2k
.row:	RW	(a6,d7.w),d4			; cx : the larger
	tst.w	d4
	bmi	.e
	cmp.w	tr_half,d4
	blt	.c
	move.w	tr_half,d4
	subq.w	#1,d4
.c:	RW	(a3,d7.w),d5			; ax : the smaller
	cmp.w	tr_half,d5
	bge	.n
	sub.w	d5,d4				; the count
	move.w	d4,tr_cnt
	move.w	tr_s+6,d0			; down : the rows' tables + 2k
	add.w	d7,d0
	move.w	tr_d+6,d1
	add.w	d7,d1
	bsr	.two
	move.w	tr_s+4,d0			; up : - 2k
	sub.w	d7,d0
	move.w	tr_d+4,d1
	sub.w	d7,d1
	bsr	.two
.n:	addq.w	#2,d7
	subq.w	#1,tr_rows
	bne	.row
.e:	movem.l	(sp)+,d0-d7/a0-a3/a6
	rts
; .two : d0, d1 = the source's, the picture's row's entry (near) ; d5 = ax : the right, then the left
.two:	movem.l	d5-d7,-(sp)
	and.l	#$ffff,d0
	and.l	#$ffff,d1
	RW	(a5,d0.l),d6			; the source's row
	RW	(a5,d1.l),d7			; the picture's
	move.l	tr_sb,a0
	move.l	tr_db,a2
	move.w	d6,d0				; right : f + ax + 1
	add.w	tr_s+2,d0
	add.w	d5,d0
	addq.w	#1,d0
	move.w	d7,d1
	add.w	tr_d+2,d1
	add.w	d5,d1
	addq.w	#1,d1
	move.w	tr_cnt,d2
	moveq	#0,d3
	bsr	tr_copy_run
	move.w	d6,d0				; left : e - ax - 2, backward
	add.w	tr_s,d0
	sub.w	d5,d0
	subq.w	#2,d0
	move.w	d7,d1
	add.w	tr_d,d1
	sub.w	d5,d1
	subq.w	#2,d1
	move.w	tr_cnt,d2
	moveq	#1,d3
	bsr	tr_copy_run
	movem.l	(sp)+,d5-d7
	rts

; tr_copy_run : a0, a2 = the buffers, d0, d1 = the offsets, d2 = the count, d3 = 1 backward (rep movsw, then movsb if odd)
tr_copy_run:
	movem.l	d4-d6,-(sp)
	move.w	d2,d6				; (the count)
	move.w	d2,d5
	lsr.w	#1,d5
	bra	.w1
.w:	moveq	#0,d4
	move.w	d0,d4
	lea	(a0,d4.l),a1
	moveq	#0,d4
	move.w	d1,d4
	move.b	(a1)+,(a2,d4.l)			; (the word : its second byte past the offset, linear)
	move.b	(a1),1(a2,d4.l)
	tst.w	d3
	bne	.b
	addq.w	#2,d0
	addq.w	#2,d1
	bra	.w1
.b:	subq.w	#2,d0
	subq.w	#2,d1
.w1:	dbra	d5,.w
	btst	#0,d6
	beq	.r
	tst.w	d3
	beq	.o
	addq.w	#1,d0
	addq.w	#1,d1
.o:	moveq	#0,d4
	move.w	d0,d4
	move.b	(a0,d4.l),d5
	move.w	d1,d4
	move.b	d5,(a2,d4.l)
.r:	movem.l	(sp)+,d4-d6
	rts

tr_circle_step:
	bsr	tr_elapsed
	beq	.r
	moveq	#$56,d3
	moveq	#0,d4
	bsr	tr_advance
	bsr	tr_circle_draw
	TRW	$44,d0
	btst	#0,d0
	beq	.k
	move.w	$6a(a4),d0			; (the tables swapped)
	move.w	$6c(a4),$6a(a4)
	move.w	d0,$6c(a4)
.k:	move.w	$6e(a4),$72(a4)
	move.w	$70(a4),$74(a4)
	move.w	$64(a4),d0
	cmp.w	$66(a4),d0
	bne	.no
	TRW	$6c,d0
	ARG	0,d0
	ASK	$508d,1
	TRW	$6a,d0
	ARG	0,d0
	ASK	$508d,1
	clr.w	$6a(a4)
	clr.w	$6c(a4)
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
.r:	rts

; tr_circle_draw : kind 8 : the table 6A of radius 64, the ring between 6C and it (A280 : else none) ; 9 : the table 6C of radius
; 66 - 64, the ring between it and 6A
tr_circle_draw:
	TRW	$76,d2
	TRW	$40,d0
	cmp.w	#8,d0
	bne	.k9
	TRW	$64,d1
	TRW	$6a,d0
	bsr	tr_table
	tst.w	$a280(a5)
	beq	.r
	bra	.ring
.k9:	TRW	$66,d1
	TRW	$64,d0
	sub.w	d0,d1
	TRW	$6c,d0
	bsr	tr_table
.ring:	TRW	$6c,d0
	TRW	$6a,d1
	bra	tr_ring
.r:	rts

tr_circle_end:
	tst.w	$6c(a4)
	beq	.r
	tst.w	$44(a4)
	bne	.m
	bsr	tr_whole
	bra	.f
.m:	move.w	$66(a4),$64(a4)
	TRW	$76,d2
	TRW	$40,d0
	cmp.w	#8,d0
	bne	.k9
	TRW	$64,d1
	TRW	$6a,d0
	bsr	tr_table
	bra	.ring
.k9:	moveq	#0,d1
	TRW	$6c,d0
	bsr	tr_table
.ring:	TRW	$6c,d0
	TRW	$6a,d1
	bsr	tr_ring
.f:	TRW	$6c,d0
	ARG	0,d0
	ASK	$508d,1
	TRW	$6a,d0
	ARG	0,d0
	ASK	$508d,1
.r:	rts

; --- 0x47846 (block) -> d0 = 1 done ; 0x478cd (block) ---------------------------------------------------------------------------
tr_step:
	movem.l	d2-d7/a1-a4,-(sp)
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a4
	TRW	$40,d0
	cmp.w	#9,d0
	bhi	.no
	cmp.w	#4,d0
	blo	.s
	cmp.w	#8,d0
	blo	.c
	bsr	tr_circle_step
	bra	.r
.s:	bsr	tr_side_step
	bra	.r
.c:	bsr	tr_corner_step
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d7/a1-a4
	rts

tr_end:
	movem.l	d2-d7/a1-a4,-(sp)
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a4
	TRW	$40,d0
	cmp.w	#4,d0
	blo	.s
	cmp.w	#8,d0
	blo	.c
	cmp.w	#9,d0
	bhi	.r
	bsr	tr_circle_end
	bra	.r
.s:	bsr	tr_side_end
	bra	.r
.c:	bsr	tr_corner_end
.r:	moveq	#0,d0
	movem.l	(sp)+,d2-d7/a1-a4
	rts

	section	bss
tr_6e:		ds.w	1			; (the corners : the block's words, 68000 order)
tr_70:		ds.w	1
tr_72:		ds.w	1
tr_74:		ds.w	1
tr_kind:	ds.w	1
tr_extra:	ds.w	1
tr_half:	ds.w	1			; (the circles : the source's sizes)
tr_e:		ds.w	1
tr_f:		ds.w	1
tr_g:		ds.w	1
tr_hf:		ds.w	1
tr_rows:	ds.w	1
tr_cnt:		ds.w	1
tr_s:		ds.w	4			; (e + x0, f + x0, up, down : the source's ; tr_d the picture's)
tr_d:		ds.w	4
tr_sb:		ds.l	1
tr_db:		ds.l	1
	section	text
