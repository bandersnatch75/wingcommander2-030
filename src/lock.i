; lock.i - lock of the guided missiles, lead sight (ITTS), light of a missile that comes, of Wing Commander II (0xc144, 0xc9e2 ;
; model : tools-py/wc/lock.py ; docs/analysis.md "Missile lock"). a5 = state. After weapons.i. State only (checked by
; scripts/loop68_test.sh) ; the drawing : instr_draw.i. lock_step : once per image, front view, after the projection, before
; instr_logic ; destroys d0-d7/a0-a4. lk_... destroy d0, d1, a0, a1 only.

K_HEAT		equ	$10		; kinds of missiles
K_IMAGE		equ	$12
K_TORPEDO	equ	$13
G_ENDED		equ	$46CD		; 1 : lock just ended
G_LOCK_TURN	equ	$46D1		; angle of the symbol
G_LOCKED_NOW	equ	$46D6		; 1 : just locked
G_KEPT		equ	$46D8		; target kept (L)
G_AIMED		equ	$B19A		; torpedo : best cosine (x 100) so far
G_BLINK		equ	$090D		; byte
G_SYMBOL_X	equ	$091A		; HIDDEN : none
G_SYMBOL_Y	equ	$B180
G_LEAD		equ	$074A		; lead sight on ; steps on the sight ; its place ; the ship has it (byte)
G_ALIGNED	equ	$092C
G_LEAD_X	equ	$0892		; NO_LEAD : none
G_LEAD_Y	equ	$B1D2
G_ITTS		equ	$088D
NO_LEAD		equ	$7FFF
G_COMPUTER	equ	$4692		; byte : damage of the targeting system
G_SIGHT_X	equ	$0B1A
G_SIGHT_Y	equ	$0B1C

; -> d0.w = kind of the missile chosen (0 : none)
lk_kind:
	move.w	G_MISSILES(a5),d0
	bmi.s	.no
	mulu.w	#10,d0
	move.w	O_SLOTS+S_KIND(a5,d0.l),d0
	rts
.no:	moveq	#0,d0
	rts

; Z = 0 : the targeting system fails, the more it is damaged (0x9b97).
lk_fails:
	moveq	#15,d0
	bsr	w_rnd3
	move.b	G_COMPUTER(a5),d1
	ext.w	d1
	muls.w	d1,d1
	cmp.w	d1,d0
	blo.s	.y
	moveq	#0,d0
	rts
.y:	moveq	#1,d0
	rts

; The lock ends (0xb232).
lk_end:
	tst.w	G_LOCK(a5)
	bmi.s	.n
	move.w	#1,G_ENDED(a5)
	bsr	lk_kind
	cmp.w	#K_TORPEDO,d0
	bne.s	.n
	clr.w	G_KEPT(a5)
.n:	move.w	#-1,G_LOCK(a5)
	move.w	#-98,G_AIMED(a5)
	rts

; d0.w = steps : the lock starts, or one step nearer (0xb218, 0xb2c4). d4.w = x of the target (sounds).
lk_count:
	cmp.w	#-1,G_LOCK(a5)
	bne.s	.on
	move.w	#-100,G_AIMED(a5)
	move.w	d0,G_LOCK(a5)
	clr.w	G_ENDED(a5)
	move.w	#$167,d0
	bsr	w_rnd
	move.w	d0,G_LOCK_TURN(a5)
	rts
.on:	tst.w	G_LOCK(a5)
	ble.s	.f
	bsr	lk_fails
	bne.s	.f
	clr.w	G_LOCKED_NOW(a5)
	subq.w	#1,G_LOCK(a5)
	bne.s	.near
	move.w	#1,G_LOCKED_NOW(a5)
	bsr	lk_fails
	beq.s	.yes
	clr.w	G_LEAD(a5)		; jammed (0xb27a)
	bsr	lk_end
	moveq	#$1e,d0
	bsr	w_rnd
	add.w	#10,d0
	neg.w	d0
	move.w	d0,G_LOCK(a5)
	PLAY	$578,#$40,2,-1
.f:	rts
.yes:	bsr.s	.side
	PLAY	$5f0,d0,2,-1
	rts
.near:	bsr	lk_kind
	cmp.w	#K_TORPEDO,d0
	beq.s	.f
	bsr.s	.side
	PLAY	$5e8,d0,2,-1
	rts
.side:	move.w	d4,d0
	add.w	d0,d0
	ext.l	d0
	divs.w	#5,d0
	rts

; The lock on the target d7.w, -1 : none (0xb376).
lk_track:
	tst.w	d7
	bmi.s	.none
	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	beq.s	.none
	cmp.b	#4,G_COMPUTER(a5)
	blt.s	.a
.none:	clr.w	G_LEAD(a5)
	bra	lk_end
.a:	move.w	O_SCREEN_X(a5,d7.w*2),d4
	cmp.w	#HIDDEN,d4
	beq	.f
	cmp.w	#-1,G_LOCK(a5)
	bge.s	.b
	addq.w	#1,G_LOCK(a5)		; jammed
	rts
.b:	move.w	d4,d0
	muls.w	d0,d0
	move.w	O_SCREEN_Y(a5,d7.w*2),d1
	muls.w	d1,d1
	add.w	d1,d0			; (16 bits : kept)
	cmp.w	#60*60,d0
	bgt	lk_end
	bsr	lk_kind
	cmp.w	#K_HEAT,d0
	beq.s	.heat
	cmp.w	#K_IMAGE,d0
	beq.s	.image
	cmp.w	#K_TORPEDO,d0
	bne	lk_end
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt	lk_end
	bsr.s	.look
	tst.w	G_KEPT(a5)
	beq	lk_end
	move.w	G_AIMED(a5),d0
	move.w	G_AHEAD(a5),d1
	sub.w	d1,d0
	cmp.w	#4,d0
	bgt	lk_end
	cmp.w	#100,d1
	ble.s	.t
	moveq	#100,d1
.t:	move.w	d1,G_AIMED(a5)
	move.w	#300,d0
	bra	lk_count
.heat:	bsr.s	.look
	cmp.w	#-$41,G_SEEN_FROM(a5)
	bgt	lk_end
	bsr.s	.open
	bne	lk_end
	moveq	#12,d0
	bra	lk_count
.image:	bsr.s	.open
	bne	lk_end
	moveq	#22,d0
	bra	lk_count
.look:	moveq	#0,d0
	move.w	d7,d1
	bra	w_facing
.open:	cmp.w	#12,O_TYPE(a5)		; Z = 0 : a shield that nothing goes through (0x2ba89)
	bne.s	.o
	cmp.w	#1000,O_SHIELD(a5,d7.w*4)
	bge.s	.shut
	cmp.w	#1000,O_SHIELD+2(a5,d7.w*4)
	bge.s	.shut
.o:	moveq	#0,d0
	rts
.shut:	moveq	#1,d0
.f:	rts

; The guns that shoot : a1 -> slot after the one to see, d1.w = slots left - 1 -> a0 = record of the next one, d1 = -1 : none left.
lk_guns:
	move.b	O_SLOTS(a5),d1
	ext.w	d1
	move.w	d1,d0
	muls.w	#10,d0
	lea	O_SLOTS(a5,d0.l),a1
	subq.w	#1,d1
	rts
lk_gun:
	lea	-10(a1),a1
	tst.b	S_OFF(a1)
	bne.s	.n
	move.b	S_CLASS(a1),d0
	ext.w	d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	beq.s	.f
.n:	dbra	d1,lk_gun
.f:	rts

; d0.w = distance -> Z = 0 : in the range of a gun that shoots (0xbd68).
lk_range:
	move.l	d2,-(sp)
	ext.l	d0
	move.l	d0,d2
	bsr	lk_guns
	bmi.s	.no
.l:	bsr	lk_gun
	tst.w	d1
	bmi.s	.no
	move.w	$2a(a0),d0
	ext.l	d0
	muls.l	$22(a0),d0
	cmp.l	d2,d0
	bgt.s	.yes
	dbra	d1,.l
.no:	moveq	#0,d0
	bra.s	.r
.yes:	moveq	#1,d0
.r:	movem.l	(sp)+,d2		; (movem : Z kept)
	rts

; Where to shoot to hit the target d7.w (0xbe07).
lk_lead:
	tst.b	G_ITTS(a5)
	beq	.f
	link	a6,#-24
	moveq	#0,d0
	move.w	d7,d1
	bsr	w_distance
	move.w	d0,d6
	moveq	#100,d5			; the fastest shot
	bsr	lk_guns
	bmi.s	.v
.l:	bsr	lk_gun
	tst.w	d1
	bmi.s	.v
	cmp.w	$2a(a0),d5
	bge.s	.l1
	move.w	$2a(a0),d5
.l1:	dbra	d1,.l
.v:	lea	O_SPEED(a5),a0		; with the player's speed along his axis
	lea	O_FRONT(a5),a1
	lea	-12(a6),a2
	bsr	v_part
	lea	O_FRONT(a5),a0
	move.w	d5,d0
	ext.l	d0
	lsl.l	#8,d0
	lea	-24(a6),a2
	bsr	v_times
	move.l	a2,a0
	lea	-12(a6),a1
	bsr	v_add
	bsr	v_len
	asr.l	#8,d0
	addq.w	#1,d0
	ext.l	d6
	divs.w	d0,d6			; steps until the hit
	move.w	d7,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a3
	lea	O_SPEED(a5,d0.l),a0
	lea	-12(a6),a2
	tst.w	d6
	ble.s	.still
	move.w	d6,d0
	ext.l	d0
	lsl.l	#8,d0
	bsr	v_times
	move.l	a2,a0
	move.l	a3,a1
	bsr	v_add			; -12(a6) = the target then
	bra.s	.p
.still:	move.l	a3,a0
	move.l	a2,a1
	bsr	v_copy
.p:	move.l	a2,a0
	moveq	#0,d0
	bsr	w_way_to
	bsr	lk_range
	bne.s	.near
	lea	rd_out_of_range,a0	; (OUT OF RANGE)
	bsr	lk_say
	clr.w	G_LEAD(a5)
	bra	.e
.near:	lea	-12(a6),a0
	lea	O_POS(a5),a1
	lea	-24(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	move.l	d0,d5
	move.w	G_NEAR(a5),d1
	ext.l	d1
	lsl.l	#8,d1
	cmp.l	d1,d0
	ble.s	.off
	lea	-12(a6),a2
	moveq	#CAM,d0
	bsr	v_frame
	move.l	-4(a6),d0		; depth
	move.w	O_RADIUS(a5),d1
	ext.l	d1
	lsl.l	#8,d1
	cmp.l	d1,d0
	blt.s	.off
	move.l	d5,d1
	bsr	v_fdiv
	cmp.l	#$94,d0
	blt.s	.off
	move.l	-12(a6),d0
	bsr.s	.on
	add.w	G_SIGHT_X(a5),d0
	move.w	d0,G_LEAD_X(a5)
	move.l	-8(a6),d0
	bsr.s	.on
	add.w	G_SIGHT_Y(a5),d0
	move.w	d0,G_LEAD_Y(a5)
.off:	move.w	G_LEAD_X(a5),d0
	cmp.w	#10,d0
	blt.s	.out
	cmp.w	#310,d0
	bgt.s	.out
	move.w	G_LEAD_Y(a5),d0
	cmp.w	#5,d0
	blt.s	.out
	cmp.w	#190,d0
	ble.s	.e
.out:	move.w	#NO_LEAD,G_LEAD_X(a5)
.e:	unlk	a6
.f:	rts
.on:	move.l	d0,d1
	move.w	G_WIDTH(a5),d0
	asr.w	#1,d0
	ext.l	d0
	lsl.l	#8,d0
	bsr	v_fmul
	move.l	-4(a6),d1
	bsr	v_fdiv
	asr.l	#8,d0
	rts

; The symbol turns around the target d7.w, nearer as the lock comes (end of 0xb7c0).
lk_symbol:
	tst.w	d7
	bmi.s	.f
	move.w	O_SCREEN_X(a5,d7.w*2),d4
	cmp.w	#HIDDEN,d4
	beq.s	.f
	move.w	G_LOCK(a5),d5
	bmi.s	.f
	add.w	d5,d5
	bsr	lk_kind
	cmp.w	#K_TORPEDO,d0
	bne.s	.r
	asr.w	#3,d5
.r:	move.w	G_LOCK_TURN(a5),d6
	add.w	O_PITCH(a5),d6
	add.w	O_ROLL(a5),d6
	move.w	d6,G_LOCK_TURN(a5)
	ext.l	d6
	divs.w	#360,d6			; (the original reads out of its table beyond 359)
	swap	d6
	move.w	d6,d0
	bsr	flight_cos
	muls.w	d5,d0
	asr.l	#8,d0
	add.w	d4,d0
	add.w	G_SIGHT_X(a5),d0
	move.w	d0,G_SYMBOL_X(a5)
	move.w	d6,d0
	bsr	flight_sin
	muls.w	d5,d0
	asr.l	#8,d0
	add.w	O_SCREEN_Y(a5,d7.w*2),d0
	add.w	G_SIGHT_Y(a5),d0
	move.w	d0,G_SYMBOL_Y(a5)
.f:	rts

; Each image of the front view (0xc144).
lock_step:
	tst.w	G_VIEW(a5)
	bne	.f
	move.w	#HIDDEN,G_SYMBOL_X(a5)
	tst.b	G_ITTS(a5)
	beq.s	.a
	move.w	#NO_LEAD,G_LEAD_X(a5)
.a:	move.b	O_TARGET(a5),d7
	ext.w	d7
	bsr	lk_track
	tst.w	d7
	bmi.s	.none
	tst.w	G_LEAD(a5)		; the lead sight comes on by itself : target kept (L), in range
	bne.s	.c
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	bge.s	.c
	cmp.b	#4,G_COMPUTER(a5)
	bge.s	.c
	tst.w	G_KEPT(a5)
	beq.s	.c
	moveq	#0,d0
	move.w	d7,d1
	bsr	w_distance
	bsr	lk_range
	beq.s	.c
	tst.b	G_ITTS(a5)
	beq.s	.c
	move.w	#1,G_LEAD(a5)
	lea	rd_itts,a0
	bsr	lk_say
.c:	cmp.w	#1,O_CLOAKED(a5,d7.w*2)
	bne.s	.d
	cmp.w	#$28,O_CLOAK_T(a5,d7.w*2)
	blt.s	.d
.none:	clr.w	G_LEAD(a5)
	clr.w	G_KEPT(a5)
.d:	tst.w	G_LEAD(a5)
	beq.s	.e
	bsr	lk_lead
.e:	tst.w	G_LOCK(a5)
	bne.s	.box
	btst	#0,$43c5+1(a5)		; locked : it blinks
	bne.s	.g
	eor.b	#1,G_BLINK(a5)
.g:	cmp.b	#1,G_BLINK(a5)
	bne.s	.h
.box:	bsr	lk_symbol
.h:	move.w	G_LEAD_X(a5),d0		; the lead sight on the sight
	sub.w	G_SIGHT_X(a5),d0
	addq.w	#7,d0
	cmp.w	#14,d0
	bhi.s	.no
	move.w	G_LEAD_Y(a5),d0
	sub.w	G_SIGHT_Y(a5),d0
	addq.w	#7,d0
	cmp.w	#14,d0
	bhi.s	.no
	addq.w	#1,G_ALIGNED(a5)
	bra.s	.i
.no:	clr.w	G_ALIGNED(a5)
.i:	clr.w	$46cb(a5)
.f:	rts

; The nearest missile after the player (0xc9e2) -> d0.l = period of the light 2 (20 : out).
lock_warning:
	moveq	#0,d4			; the nearest one
	moveq	#1,d5
.i:	cmp.w	#11,O_TYPE(a5,d5.w*2)
	bne.s	.n
	tst.b	O_TARGET(a5,d5.w)
	bne.s	.n
	move.w	d5,d0
	moveq	#0,d1
	bsr	w_distance
	move.w	d0,d6
	tst.w	d4
	beq.s	.take
	move.w	d4,d0
	moveq	#0,d1
	bsr	w_distance
	cmp.w	d6,d0
	ble.s	.n
.take:	move.w	d5,d4
.n:	addq.w	#1,d5
	cmp.w	#10,d5
	blo.s	.i
	moveq	#20,d0
	tst.w	d4
	beq.s	.f
	moveq	#0,d0
	move.w	d4,d1
	bsr	w_distance
	move.w	d0,d1
	moveq	#6,d0
	lea	.steps(pc),a0
.s:	cmp.w	(a0)+,d1
	blt.s	.f
	subq.w	#1,d0
	cmp.w	#1,d0
	bne.s	.s
.f:	rts
.steps:	dc.w	500,1000,2000,4000,8000

; a0 = text : on the message line for 20 steps, in the colour of 8A86. Keeps every register.
lk_say:
	movem.l	d0-d2/a0,-(sp)
	move.b	$8a86(a5),d0
	and.w	#$ff,d0
	moveq	#20,d1
	bsr	rd_line
	movem.l	(sp)+,d0-d2/a0
	rts
rd_out_of_range:	dc.b	"OUT OF RANGE",0
rd_itts:	dc.b	"ITTS ENGAGED",0
	even
