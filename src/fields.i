; Areas of asteroids and mines (tools-py/wc/fields.py ; overlay 0x42f60 of WC2.EXE). A sector's pilot of kind 5 (asteroids) or 6
; (mines) records an area (mission.i, ms_ship : 20 bytes at AR_AREAS, 7 at most : +0 kind, +2 centre, +E radius). Every 16 steps
; (fd_areas, 0x43a8b) the player enters the area whose radius + 10CCh holds him (three objects), or leaves the one he is in (its
; objects taken out). Each image inside an area (fd_step, 0x439ae, from the scenery) : 20 places followed, one image in 20 each
; (taken out when far, a mine near and slow rushes at the player) ; a free place : a new object, the more often the faster the
; player goes. The flight recorder (0x43f9a, BDA2) and the credits' field (44CB) : not here.
; Registers : d0, d1, a0, a1 destroyed ; the others kept.

AR_AREAS	equ	$4429		; 20 bytes x 7
AR_N		equ	$4427		; their number
AR_AREA		equ	$44C9		; the one the player is in (its address), 0 : none
AR_DEMO		equ	$44CB
AR_PLACES	equ	$44CD		; 20 bytes : objects of the area, -1 : free
AR_SPEED	equ	$8FB0		; speed of the player
AR_NUMBER	equ	$8FB2		; objects of the areas
AR_IMAGES	equ	$43C5		; images drawn

; d0.w = object of an area : taken out (0x430e6).
fd_gone:
	MCALL	w_remove
	move.w	AR_NUMBER(a5),d0
	subq.w	#1,d0
	bpl.s	.a
	moveq	#0,d0
.a:	move.w	d0,AR_NUMBER(a5)
	rts

; The area left : its objects taken out (0x43118).
fd_leave:
	movem.l	MS_REGS,-(sp)
	moveq	#0,d7
.k:	move.b	AR_PLACES(a5,d7.w),d0
	cmp.b	#-1,d0
	beq.s	.n
	ext.w	d0
	bsr.s	fd_gone
	st	AR_PLACES(a5,d7.w)
.n:	addq.w	#1,d7
	cmp.w	#20,d7
	blo.s	.k
	clr.w	AR_AREA(a5)
	movem.l	(sp)+,MS_REGS
	rts

; a0 = point, a1 = area, d1.w = margin -> d0 != 0 (Z = 0) : the point inside the area, its radius + the margin (0x435a6,
; 0x435c7).
fd_inside:
	move.w	$e(a1),d0
	add.w	d1,d0
	addq.l	#2,a1
; a0, a1 = points, d0.w = radius -> d0 != 0 (Z = 0) : nearer than it (0xef44).
fd_within:
	move.l	a2,-(sp)
	move.w	d0,-(sp)
	lea	fd_t,a2
	bsr	v_sub
	move.l	a2,a0
	move.w	(sp)+,d0
	bsr	w_near
	move.l	(sp)+,a2
	tst.l	d0
	rts

; -> d0.w = 0 to 4 : the generator of the C library x 5 / 8000h.
fd_rand5:
	move.l	$abba(a5),d0
	mulu.l	#$15a4e35,d0
	addq.l	#1,d0
	move.l	d0,$abba(a5)
	swap	d0
	and.l	#$7fff,d0
	mulu.w	#5,d0
	lsr.l	#8,d0
	lsr.l	#7,d0
	rts

; d0.w = s, d1.w = 1 : its front reversed one time in two : the axes of s turned at random, one way or the other (0x43175).
fd_turn:
	movem.l	MS_REGS,-(sp)
	move.w	d1,d6
	move.w	d0,d7
	OVEC	O_RIGHT,d7,a2
	OVEC	O_TOP,d7,a3
	OVEC	O_FRONT,d7,a4
	MCALL	w_rnd100
	cmp.w	#50,d0
	bge.s	.b
	move.l	a2,a0			; right <- front <- top <- right
	move.l	a4,a1
	move.l	a3,a2
	bra.s	.c
.b:	move.l	a3,a0			; top <- front <- right <- top
	move.l	a4,a1
.c:	movem.l	(a0),d0-d2
	movem.l	(a1),d3-d5
	movem.l	d3-d5,(a0)
	movem.l	(a2),d3-d5
	movem.l	d3-d5,(a1)
	movem.l	d0-d2,(a2)
	tst.w	d6
	beq.s	.f
	MCALL	w_rnd100
	cmp.w	#50,d0
	bge.s	.f
	move.l	a4,a0
	bsr	v_neg
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = s, d1.w = ahead, fd_v = its place : a new object of the area : an asteroid (classes 16h to 1Bh at random) or a mine
; (15h). Ahead of the player : towards where he will be, fast enough to meet him there ; else towards the area's centre, its
; axes at random, moved back by up to 1000 along its front (0x432d1).
fd_place:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d3			; s
	move.w	d1,d6			; ahead
	move.w	AR_AREA(a5),d0
	lea	(a5,d0.w),a4		; the area
	moveq	#$15,d5			; class
	cmp.w	#5,(a4)
	bne.s	.c
	moveq	#5,d0
	MCALL	w_rnd
	add.w	#$16,d0
	move.w	d0,d5
.c:	move.w	d3,d0
	move.w	d5,d1
	moveq	#-1,d2
	MCALL	w_create
	OVEC	O_POS,d3,a1
	lea	fd_v,a0
	bsr	v_copy
	cmp.w	#$15,d5
	bne.s	.ast
	moveq	#0,d6			; a mine : towards the player
	move.w	d3,d0
	lea	O_POS(a5),a0
	MCALL	w_look_at
	move.w	d3,d0
	moveq	#1,d1
	bsr	fd_turn
	moveq	#2,d4
	bra	.sp
.ast:	tst.w	d6
	beq	.round
	moveq	#$f,d0			; ahead : di = 84A + random(15) - random(abs(19h - speed) x 2), 7 at least
	MCALL	w_rnd
	move.b	$84a(a5),d4
	ext.w	d4
	add.w	d0,d4
	moveq	#$19,d0
	sub.w	AR_SPEED(a5),d0
	bpl.s	.ab
	neg.w	d0
.ab:	add.w	d0,d0
	MCALL	w_rnd
	sub.w	d0,d4
	moveq	#7,d0
	tst.w	AR_DEMO(a5)
	beq.s	.mn
	moveq	#$2d,d0
.mn:	cmp.w	d0,d4
	bge.s	.mn1
	move.w	d0,d4
.mn1:	lea	O_POS(a5),a0		; p = the player's place + di x his speed
	lea	fd_p,a1
	bsr	v_copy
	move.w	d4,d7
	ext.l	d7
	lsl.l	#8,d7
	lea	O_SPEED(a5),a0
	lea	fd_p,a1
	MCALL	add_times
	move.w	d3,d0
	lea	fd_p,a0
	MCALL	w_look_at
	lea	fd_p,a0			; speed : the distance / (di - random), 3 at least
	OVEC	O_POS,d3,a1
	lea	fd_t,a2
	bsr	v_sub
	move.l	a2,a0
	MCALL	v_len
	MCALL	w_whole
	move.w	d0,d2
	bsr	fd_rand5
	move.w	d4,d1
	sub.w	d0,d1
	cmp.w	#3,d1
	bge.s	.q
	moveq	#3,d1
.q:	move.w	d2,d0
	ext.l	d0
	divs.w	d1,d0
	move.w	d0,d4
	bra.s	.sp
.round:	move.w	d3,d0			; towards the centre
	lea	2(a4),a0
	MCALL	w_look_at
	move.w	d3,d0
	moveq	#1,d1
	bsr	fd_turn
	moveq	#0,d4
	MCALL	w_rnd100
	cmp.w	#$14,d0
	blt.s	.sp
	moveq	#7,d0			; (0x43159)
	MCALL	w_rnd
	add.w	#10,d0
	cmp.w	#$14,d0
	ble.s	.d
	moveq	#$14,d0
.d:	move.w	d0,d4
.sp:	move.w	#$3e80,d1		; no speed with an enemy near
	MCALL	w_enemy_near_r
	beq.s	.s1
	moveq	#0,d4
.s1:	OVEC	O_FRONT,d3,a0
	OVEC	O_SPEED,d3,a2
	move.w	d4,d0
	ext.l	d0
	lsl.l	#8,d0
	MCALL	v_times
	tst.w	d6
	bne.s	.snap
	move.w	#$3e8,d0		; moved back
	MCALL	w_rnd
	lsl.w	#8,d0
	ext.l	d0
	move.l	d0,d4
	OVEC	O_FRONT,d3,a0
	lea	fd_t,a2
	move.l	d4,d0
	MCALL	v_times
	OVEC	O_POS,d3,a0
	move.l	a0,a2
	lea	fd_t,a1
	bsr	v_sub
.snap:	cmp.w	#$15,d5			; a mine : its place to a multiple of 200 (the low words ; 0x432bb)
	bne.s	.e
	OVEC	O_POS,d3,a0
	moveq	#3-1,d2
.sn:	move.w	2(a0),d0
	ext.l	d0
	divs.w	#200,d0
	swap	d0
	sub.w	d0,2(a0)
	addq.l	#4,a0
	dbra	d2,.sn
.e:	clr.b	O_LAUNCHED(a5,d3.w)
	clr.w	O_SPIN(a5,d3.w*2)
	addq.w	#1,AR_NUMBER(a5)
	movem.l	(sp)+,MS_REGS
	rts

; d0.w = angle -> d0.w = (-15, 15) -> (-150, 150) (0x417ed : here exact).
fd_rate:
	cmp.w	#-15,d0
	bge.s	.a
	move.w	#-150,d0
	rts
.a:	cmp.w	#15,d0
	ble.s	.b
	move.w	#150,d0
	rts
.b:	muls.w	#10,d0
	rts

; -> d0.w = 1 : fd_v is a place for a new object ; d1.w = 1 : ahead of the player (0x435e4). The work frame : the player's axes
; turned at random, more on the side he turns to ; at BEAh ; beyond 3000 from him and inside the area. Ahead : in the front
; view's cone (84B, 84C), else 5 to 20 degrees, at random.
fd_spot:
	movem.l	MS_REGS,-(sp)
	moveq	#0,d0
	moveq	#WORK,d1
	MCALL	copy_frame
	lea	O_POS(a5),a0
	lea	O_POS+12*WORK(a5),a1
	bsr	v_copy
	moveq	#$14,d0
	MCALL	random_sign
	move.w	d0,d7			; si
	moveq	#$23,d0
	MCALL	random_sign
	move.w	d0,d6			; di
	moveq	#0,d5			; ahead
	tst.w	G_VIEW(a5)
	bne.s	.side
	move.b	$84b(a5),d0
	ext.w	d0
	cmp.w	d7,d0
	bge.s	.r
	move.b	$84c(a5),d0
	ext.w	d0
	cmp.w	d7,d0
	ble.s	.r
	move.w	d6,d0
	bpl.s	.a1
	neg.w	d0
.a1:	cmp.w	#$13,d0
	bge.s	.r
	MCALL	w_rnd100
	cmp.w	#$3c,d0
	bge.s	.r
	moveq	#1,d5
	bra.s	.r
.side:	move.w	d7,d0
	bsr.s	.mid
	bne.s	.r
	move.w	d6,d0
	bsr.s	.mid
	bne.s	.r
	MCALL	w_rnd100
	cmp.w	#$1e,d0
	bge.s	.r
	moveq	#1,d5
	bra.s	.r
.mid:	tst.w	d0			; -> Z = 1 : 5 < |d0| < 20
	bpl.s	.m1
	neg.w	d0
.m1:	cmp.w	#5,d0
	ble.s	.m2
	cmp.w	#$14,d0
	bge.s	.m2
	moveq	#0,d0
	rts
.m2:	moveq	#1,d0
	rts
.r:	move.w	O_PITCH(a5),d0
	bsr	fd_rate
	add.w	d0,d7
	move.w	O_YAW(a5),d0
	bsr	fd_rate
	add.w	d0,d6
	move.w	d6,d0
	moveq	#1,d1
	lea	O_RIGHT+12*WORK(a5),a0
	lea	O_FRONT+12*WORK(a5),a1
	MCALL	flight_rotate
	move.w	d7,d0
	moveq	#0,d1
	lea	O_TOP+12*WORK(a5),a0
	lea	O_FRONT+12*WORK(a5),a1
	MCALL	flight_rotate
	lea	O_POS+12*WORK(a5),a0
	lea	fd_v,a1
	bsr	v_copy
	lea	fd_v,a2
	lea	O_FRONT+12*WORK(a5),a1
	move.w	#$bea,d0
	MCALL	a_shift
	moveq	#0,d4
	lea	fd_v,a0
	lea	O_POS(a5),a1
	move.w	#$bb8,d0
	bsr	fd_within
	bne.s	.no
	lea	fd_v,a0
	move.w	AR_AREA(a5),d0
	lea	(a5,d0.w),a1
	moveq	#0,d1
	bsr	fd_inside
	beq.s	.no
	moveq	#1,d4
.no:	move.w	d4,d0
	move.w	d5,d1
	movem.l	(sp)+,MS_REGS
	rts

; -> d0.w = a new object of the area, -1 : none (0x437c6).
fd_new:
	movem.l	MS_REGS,-(sp)
	MCALL	w_free
	bmi.s	.no
	move.w	d0,d7
	bsr	fd_spot
	tst.w	d0
	beq.s	.no
	move.w	d7,d0
	bsr	fd_place
	move.w	d7,d0
	bra.s	.f
.no:	moveq	#-1,d0
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = s -> d0 != 0 (Z = 0) : still near enough the player : 10CCh, if not seen 10CCh to C1Ch as his speed goes from 0 to
; 20 (0x4378b, 0x43770).
fd_keep:
	move.w	#$10cc,d1
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	bne.s	.r
	move.w	AR_SPEED(a5),d1
	bpl.s	.a
	move.w	#$10cc,d1
	bra.s	.r
.a:	cmp.w	#20,d1
	ble.s	.b
	move.w	#$c1c,d1
	bra.s	.r
.b:	muls.w	#-60,d1
	add.w	#$10cc,d1
.r:	OVEC	O_POS,d0,a0
	lea	O_POS(a5),a1
	move.w	d1,d0
	bra	fd_within

; d0.w = a mine : towards where the player will be (0x43838).
fd_rush:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d3
	lea	O_POS(a5),a0
	lea	fd_p,a1
	bsr	v_copy
	lea	O_SPEED(a5),a0
	lea	fd_p,a1
	move.l	#$1400,d7
	MCALL	add_times
	move.w	d3,d0
	lea	fd_p,a0
	MCALL	w_look_at
	OVEC	O_FRONT,d3,a0
	OVEC	O_SPEED,d3,a1
	move.l	#$1400,d7
	MCALL	add_times
	movem.l	(sp)+,MS_REGS
	rts

; d0.w = s, d1.w = place k : one image in 20 ; taken out when far ; a mine seen, near and slow : rushes (0x438cf).
fd_follow:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d7
	move.w	AR_IMAGES(a5),d0
	ext.l	d0
	divs.w	#20,d0
	swap	d0
	cmp.w	d1,d0
	bne.s	.f
	move.w	d7,d0
	bsr	fd_keep
	bne.s	.k
	move.w	d7,d0
	bsr	fd_gone
	bra.s	.f
.k:	cmp.w	#$15,O_W641E(a5,d7.w*2)
	bne.s	.f
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.f
	cmp.w	#$5dc,O_DEPTH(a5,d7.w*2)
	bls.s	.f
	move.w	d7,d0
	MCALL	a_speed
	cmp.w	#$14,d0
	bge.s	.f
	move.w	d7,d0
	bsr	fd_rush
.f:	movem.l	(sp)+,MS_REGS
	rts

; Each image inside an area (0x439ae, from the scenery).
fd_step:
	movem.l	MS_REGS,-(sp)
	moveq	#0,d0
	MCALL	a_speed
	move.w	d0,AR_SPEED(a5)
	moveq	#-1,d6
	moveq	#0,d7
.k:	move.b	AR_PLACES(a5,d7.w),d0
	cmp.b	#-1,d0
	beq.s	.free
	ext.w	d0
	move.w	d7,d1
	bsr	fd_follow
	bra.s	.n
.free:	move.w	d7,d6
.n:	addq.w	#1,d7
	cmp.w	#20,d7
	blo.s	.k
	tst.w	d6
	bmi.s	.f
	move.w	#$d7,d0
	MCALL	w_rnd
	move.w	AR_SPEED(a5),d1
	add.w	#$1e,d1
	cmp.w	d1,d0
	bge.s	.f
	bsr	fd_new
	move.b	d0,AR_PLACES(a5,d6.w)
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = k : the player enters area k : three objects, places 1 to 3 (0x43a16).
fd_enter:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d7
	bsr	fd_leave
	mulu.w	#20,d7
	add.w	#AR_AREAS,d7
	move.w	d7,AR_AREA(a5)
	moveq	#1,d6
.n:	bsr	fd_new
	move.b	d0,AR_PLACES(a5,d6.w)
	addq.w	#1,d6
	cmp.w	#4,d6
	blo.s	.n
	movem.l	(sp)+,MS_REGS
	rts

; Every 16 steps : the area the player enters or leaves (0x43a8b).
fd_areas:
	movem.l	MS_REGS,-(sp)
	tst.w	AR_DEMO(a5)
	bne.s	.f
	tst.w	AR_AREA(a5)
	bne.s	.in
	moveq	#0,d7
.k:	cmp.w	AR_N(a5),d7
	bge.s	.f
	move.w	d7,d0
	mulu.w	#20,d0
	lea	AR_AREAS(a5,d0.l),a1
	lea	O_POS(a5),a0
	move.w	#$10cc,d1
	bsr	fd_inside
	beq.s	.n
	move.w	d7,d0
	bsr	fd_enter
	bra.s	.f
.n:	addq.w	#1,d7
	bra.s	.k
.in:	move.w	AR_AREA(a5),d0
	lea	(a5,d0.w),a1
	lea	O_POS(a5),a0
	move.w	#$10cc,d1
	bsr	fd_inside
	bne.s	.f
	bsr	fd_leave
.f:	movem.l	(sp)+,MS_REGS
	rts

	section	bss
fd_v:		ds.l	3		; place of a new object
fd_p:		ds.l	3
fd_t:		ds.l	3
fd_in:		ds.b	1		; the scenery : inside an area
	even
	section	text
