; ai.i - AI of the ships of Wing Commander II : reaction to the threats, orders, choice of a target, situation, aggressiveness,
; choice of a manoeuvre, the 50 manoeuvres, shooting of the fighters, turrets and flak of the big ships, tail turrets ; to the
; bit like the original (model : tools-py/wc/ai.py, whose names are those of here ; docs/analysis.md "AI of the ships").
; After weapons.i ; a5 = state.
; Left out (later stages) : ships that leave or enter by a jump, fighters launched by a carrier, list of the navigation points,
; next wave (marked "later"), sounds, radio (its orders are written, 6E96).
;
; Conventions : d7.w = i, the ship that thinks, everywhere ; d1.w = the other ship (-1 : none : the original then reads in front
; of its tables, so does this), d0.w = number, a0 = point or direction. a_... destroy d0, d1, a0, a1 only, except the steps of the
; orders (a_o...) and the manoeuvres (a_m..., d6.w = its target), which may destroy d2-d6, a2-a4. Yes / no : d0.w, Z = 0 : yes.

A_ORDER		equ	$6EC8		; words
A_MODE		equ	$6FE0
A_LEADER	equ	$6EB4
A_WHO		equ	$6EDC		; pilot that the order speaks of
A_STYLE		equ	$6E46
A_MAN		equ	$7012		; manoeuvre, its stage (byte), a counter
A_STAGE		equ	$7080
A_COUNT		equ	$708A
A_SITUATION	equ	$8E2A
A_HOLD		equ	$7062
A_CLOAK		equ	$70A8
A_CLOAK_WAIT	equ	$70BC
A_AFRAID	equ	$7152
A_NO_FIRE	equ	$70F8
A_SHELL		equ	$C9B2
A_SHELL_WARN	equ	$C9C6
A_MISSILES	equ	$C9DA
A_PLACE		equ	$65E0		; place in the formation : right, top, front
A_AGE		equ	$673E
A_NERVE		equ	$715C		; bytes : aggressiveness (high : flees) : NERVE : in the last words of A_AFRAID, so at i ^ 1 here
A_CLOCK		equ	$6766
A_PERIOD	equ	$6770
A_TURNS		equ	$7076
A_THREAT	equ	$7058
A_BUSY		equ	$709E
A_NAVPOINT	equ	$7026
A_GOAL		equ	$6568		; vectors : point aimed at, end of the order
A_DEST		equ	$6EF0
A_NEAREST	equ	$440A		; ship found ; steps before the collision ; sector, its enemies
A_SOON		equ	$CC9C
A_SECTOR	equ	$441C
A_ENEMIES	equ	$441E
A_GROUP		equ	$718C
A_GROUP_D	equ	$719C
A_STAY		equ	$CCA0
A_MARGIN	equ	$CCA2
A_BETTER	equ	$8E7C
A_CALM		equ	$717A
A_SINCE		equ	$717C
A_DISCIPLINE	equ	$7184
PILOTS		equ	$75CE		; records : 60, 101, 26 bytes
SECTORS		equ	$71DC
NAVS		equ	$44F0
NAV_LIST	equ	$44E3

SVEC	macro				; array, object (signed word), -> address register ; d0 destroyed
	move.w	\2,d0
	muls.w	#12,d0
	lea	\1(a5,d0.l),\3
	endm
TARGET	macro				; target of i -> \1.w
	move.b	O_TARGET(a5,d7.w),\1
	ext.w	\1
	endm

NERVE	macro				; from, to : "i" : the aggressiveness of i ; the other one : a data register but d1 (which is destroyed)
	move.w	d7,d1
	eor.w	#1,d1
	ifc	"\1","i"
	move.b	A_NERVE(a5,d1.w),\2
	else
	move.b	\1,A_NERVE(a5,d1.w)
	endif
	endm

; d0.w = n -> d0.l = 0 to n - 1, generator of the C library (0x28e4).
a_rand:	move.w	d0,-(sp)
	move.l	$abba(a5),d0
	mulu.l	#$15a4e35,d0
	addq.l	#1,d0
	move.l	d0,$abba(a5)
	swap	d0
	and.w	#$7fff,d0
	mulu.w	(sp)+,d0
	add.l	d0,d0
	clr.w	d0
	swap	d0
	tst.w	d0
	rts
; d1.w = j -> a0 = its place (-1 : the front of the object 69 : in front of the table, as in the original).
a_pos:	SVEC	O_POS,d1,a0
	rts
; d1.w = j -> a1 = its right ; -1 : three depths of the drawing in front of the table, as the PC reads them.
a_right:
	SVEC	O_RIGHT,d1,a1
	cmp.w	#-1,d1
	bne.s	.f
	move.l	(a1)+,d0
	swap	d0
	move.l	d0,ai_front
	move.l	(a1)+,d0
	swap	d0
	move.l	d0,ai_front+4
	move.l	(a1)+,d0
	swap	d0
	move.l	d0,ai_front+8
	lea	ai_front,a1
.f:	rts
a_rec:	move.w	d7,d0			; -> a0 = record of its class
	bra	w_rec

; --- speeds -------------------------------------------------------------------------------------------
a_stop:	moveq	#0,d0			; (0x40dbd)
	bra.s	a_set
a_slow:	move.l	#$500,d0
	bra.s	a_set
a_half:	bsr.s	a_rec			; half of the cruising speed
	move.w	$2c(a0),d0
	asr.w	#1,d0
	bra.s	a_set8
a_cruise:
	bsr.s	a_rec
	move.w	$2c(a0),d0
	bra.s	a_set8
a_full:	move.w	O_VMAX(a5,d7.w*2),d0
a_set8:	ext.l	d0
	lsl.l	#8,d0
; d0 = speed wanted (0x2c87a)
a_set:	movem.l	d2-d6/a4,-(sp)
	move.l	d0,-(sp)
	move.w	d7,d0
	bsr	flight_object
	move.l	(sp)+,d0
	bsr	flight_setpoint_to
	movem.l	(sp)+,d2-d6/a4
	rts
a_speed_of:				; d1.w = j : its speed
	ext.l	d1
	move.l	O_SETPOINT(a5,d1.l*4),d0
	bra.s	a_set
a_acc:	movem.l	d2-d6/a4,-(sp)		; -> d0 = acceleration
	move.w	d7,d0
	bsr	flight_object
	bsr	flight_acceleration
	movem.l	(sp)+,d2-d6/a4
	rts
a_speed:				; d0.w = object -> d0.w = its speed, integer (0x2c93f)
	SVEC	O_SPEED,d0,a0
	bsr	v_len
	bra	w_whole
a_may_burn:				; (0x4046b)
	cmp.w	#1,O_STATE(a5,d7.w*2)
	beq	a_no
	move.w	d7,d0
	bsr.s	a_speed
	cmp.w	O_VMAX(a5,d7.w*2),d0
	ble	a_yes
a_no:	moveq	#0,d0
	rts
a_yes:	moveq	#1,d0
	rts
; d0.w = n : afterburner.
a_burn:	movem.l	d2-d7/a2-a4,-(sp)
	move.w	d0,d1
	move.w	d7,d0
	bsr	flight_afterburner
	movem.l	(sp)+,d2-d7/a2-a4
	rts
a_state:				; d0.w = state
	move.w	d0,d1
	move.w	d7,d0
	bra	w_state

; --- angles -------------------------------------------------------------------------------------------
a_steady:				; nothing left to turn (0x2c919)
	moveq	#0,d0
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	move.w	d0,O_AIMED_P(a5,d7.w*2)
	move.w	d0,O_AIMED_R(a5,d7.w*2)
	rts
a_ready:				; may change its mind : turn finished, or the enemy at its best (0x40998)
	bsr	w_difficulty
	cmp.w	#120,d0
	bgt.s	a_yes
a_turned:				; (0x409d1)
	move.w	O_AIMED_R(a5,d7.w*2),d0
	or.w	O_AIMED_Y(a5,d7.w*2),d0
	or.w	O_AIMED_P(a5,d7.w*2),d0
	bne.s	a_no
	bra.s	a_yes

; a0 = point : distance, cosine from the front of i (0xea43).
a_ahead:
	move.w	d7,d0
	bsr	w_way_to
	sub.w	O_RADIUS(a5,d7.w*2),d0
	move.w	d0,G_RANGE(a5)
	lea	G_TO(a5),a0
	lea	G_TO_N(a5),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	SVEC	O_FRONT,d7,a1
	bsr.s	a_cos
	move.w	d0,G_AHEAD(a5)
	addq.l	#1,$ab0(a5)
	rts
a_cos:	bsr	v_dot			; a0 . a1 in percent
	muls.w	#100,d0
	asr.w	#8,d0
	rts
; d1.w = j : the same, and cosine from the front of j (0xeaaf).
a_look:	move.w	d1,-(sp)
	bsr	a_pos
	bsr.s	a_ahead
	move.w	(sp),d1
	ext.l	d1
	move.w	O_RADIUS(a5,d1.l*2),d0
	sub.w	d0,G_RANGE(a5)
	lea	G_TO_N(a5),a0
	bsr	v_neg
	move.w	(sp)+,d1
	SVEC	O_FRONT,d1,a1
	bsr.s	a_cos
	move.w	d0,G_SEEN_FROM(a5)
	rts
; d1.w = j -> d0.w = distance from edge to edge (0xea1c). a_gap_of : from the ship d0.w.
a_gap_of:
	move.w	d7,-(sp)
	move.w	d0,d7
	bsr.s	a_gap
	move.w	(sp)+,d7
	tst.w	d0
	rts
a_gap:	move.w	d1,-(sp)
	bsr	a_pos
	move.w	d7,d0
	bsr	w_way_to
	move.w	(sp)+,d1
	ext.l	d1
	sub.w	O_RADIUS(a5,d1.l*2),d0
	rts

a_turn_at:				; d1.w = j : towards it (0xed7b)
	bsr	a_pos
; a0 = point : towards it (0xed47).
a_turn_to:
	SVEC	O_POS,d7,a1
a_turn_v:				; direction (a0) - (a1)
	link	a6,#-12
	move.l	a2,-(sp)
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr.s	a_aim
	move.l	(sp)+,a2
	unlk	a6
	rts
a_aim:	move.w	d7,d0
	bra	w_aim
a_turn_away:				; d1.w = j (0xed96)
	SVEC	O_POS,d7,a0
	SVEC	O_POS,d1,a1
	bra.s	a_turn_v
; a0 = point : a quarter of a turn away from it : round it (0xedd3).
a_beside:
	bsr.s	a_turn_to
	moveq	#90,d0
	tst.w	O_AIMED_Y(a5,d7.w*2)
	blt.s	.a
	neg.w	d0
.a:	add.w	d0,O_AIMED_Y(a5,d7.w*2)
	rts
a_along:				; d1.w = j : the same direction as it (0xeee2)
	cmp.w	#-1,d1
	beq.s	.f
	SVEC	O_FRONT,d1,a0
	bra.s	a_aim
.f:	rts
; (a2) : moved by d0.w along the axis a1 (0xda1c).
a_shift:
	tst.w	d0
	beq.s	.f
	link	a6,#-12
	movem.l	d2/a2,-(sp)
	move.w	d0,d2
	move.l	a1,a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	ext.l	d2
	lsl.l	#8,d2
	move.l	d2,d0
	move.l	a0,a2
	bsr	v_times
	move.l	4(sp),a2
	move.l	a2,a1
	bsr	v_add
	movem.l	(sp)+,d2/a2
	unlk	a6
.f:	rts
; d1.w = j : towards a point behind it (0xee07) ; above it (0xee68).
a_behind:
	SVEC	O_FRONT,d1,a1
	moveq	#-1,d0
	bra.s	a_by
a_above:
	SVEC	O_TOP,d1,a1
	moveq	#1,d0
a_by:	link	a6,#-12
	movem.l	d2/a2,-(sp)
	move.w	d0,d2
	move.l	a1,a2
	ext.l	d1
	move.w	O_RADIUS(a5,d1.l*2),d0
	add.w	#500,d0
	muls.w	d0,d2
	bsr	a_pos
	lea	-12(a6),a1
	bsr	v_copy
	exg	a1,a2
	move.w	d2,d0
	bsr	a_shift
	move.l	a2,a0
	bsr	a_turn_to
	movem.l	(sp)+,d2/a2
	unlk	a6
	rts
; d1.w = j -> d0.w = roll that brings the top of i on that of j (0xeb63).
a_bank:	link	a6,#-12
	move.w	d2,-(sp)
	move.w	d1,d2
	bsr	a_right
	SVEC	O_TOP,d7,a0
	bsr	v_dot
	move.l	d0,-12(a6)
	SVEC	O_TOP,d2,a1
	bsr	v_dot
	move.l	d0,-8(a6)
	clr.l	-4(a6)
	lea	-12(a6),a0
	bsr	v_norm
	move.l	-8(a6),d0
	bsr	flight_acos
	tst.l	-12(a6)
	blt.s	.a
	neg.w	d0
	add.w	#360,d0
.a:	move.w	(sp)+,d2
	unlk	a6
	ext.l	d0			; brought to -180..180 (0xdbc6)
	divs.w	#360,d0
	swap	d0
	cmp.w	#-180,d0
	bge.s	.b
	add.w	#360,d0
.b:	cmp.w	#180,d0
	ble.s	.c
	sub.w	#360,d0
.c:	rts
; d0.w = n degrees, of one of the four ways (0x3f188).
a_some_turn:
	move.w	d0,-(sp)
	moveq	#3,d0
	bsr	w_rnd
	btst	#0,d0
	beq.s	.a
	neg.w	(sp)
.a:	subq.w	#2,d0
	bge.s	.p
	move.w	(sp)+,O_AIMED_Y(a5,d7.w*2)
	rts
.p:	move.w	(sp)+,O_AIMED_P(a5,d7.w*2)
	rts
; d0.w = n : yaw and pitch between -n and n (0x40789).
a_limit:
	lea	O_AIMED_Y(a5,d7.w*2),a0
	bsr.s	.one
	lea	O_AIMED_P(a5,d7.w*2),a0
.one:	cmp.w	(a0),d0
	bge.s	.a
	move.w	d0,(a0)
.a:	neg.w	d0
	cmp.w	(a0),d0
	ble.s	.b
	move.w	d0,(a0)
.b:	neg.w	d0
	rts
; d1.w = j, d0.w = n : n degrees away from where it will be (0x3ed50) ; a_avoid : from where it will be in d2.w steps (0x3ee20).
a_escape:
	movem.l	d2-d3,-(sp)
	moveq	#1,d2
	bsr.s	a_danger_at
	move.l	d0,d2
	bpl.s	.a
	neg.l	d0
.a:	move.l	d1,a0
	tst.l	d1
	bpl.s	.b
	neg.l	d1
.b:	cmp.l	d1,d0
	blt.s	.yaw
	move.l	a0,d0
	ble.s	.p
	neg.w	d3
.p:	move.w	d3,O_AIMED_P(a5,d7.w*2)
	bra.s	.f
.yaw:	tst.l	d2
	ble.s	.y
	neg.w	d3
.y:	move.w	d3,O_AIMED_Y(a5,d7.w*2)
.f:	movem.l	(sp)+,d2-d3
	rts
a_avoid:
	movem.l	d2-d3,-(sp)
	bsr.s	a_danger_at
	move.l	d0,d2
	bpl.s	.a
	neg.l	d0
.a:	move.l	d1,a0
	tst.l	d1
	bpl.s	.b
	neg.l	d1
.b:	cmp.l	d0,d1
	bgt.s	.yaw
	move.l	a0,d0
	ble.s	.p
	neg.w	d3
.p:	move.w	d3,O_AIMED_P(a5,d7.w*2)
	bra.s	.f
.yaw:	tst.l	d2
	bge.s	.y
	neg.w	d3
.y:	move.w	d3,O_AIMED_Y(a5,d7.w*2)
.f:	movem.l	(sp)+,d2-d3
	rts
; d1.w = j, d2.w = steps, d0.w = n -> d3.w = n, d0, d1 = its place then, on the axes of i : right, top ; no roll left.
a_danger_at:
	move.w	d0,d3
	link	a6,#-24
	move.l	a2,-(sp)
	clr.w	O_AIMED_R(a5,d7.w*2)
	ext.l	d2
	SVEC	O_SPEED,d1,a0
	lea	O_POS-O_SPEED(a0),a1
	lea	-12(a6),a2
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	(a1)+,d0
	move.l	d0,(a2)+
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	(a1)+,d0
	move.l	d0,(a2)+
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	(a1)+,d0
	move.l	d0,(a2)
	lea	-12(a6),a0
	SVEC	O_POS,d7,a1
	move.l	a0,a2
	bsr	v_sub
	lea	-24(a6),a2
	move.w	d7,d0
	bsr	v_frame
	movem.l	(a2),d0-d1
	move.l	(sp)+,a2
	unlk	a6
	rts

; --- state of the AI ----------------------------------------------------------------------------------
a_man:	move.w	d0,A_MAN(a5,d7.w*2)	; d0.w = manoeuvre (0x40d22)
	clr.b	A_STAGE(a5,d7.w)
	clr.w	A_COUNT(a5,d7.w*2)
	rts
a_done:	moveq	#-1,d0			; end of the manoeuvre (0x41af7)
	bsr	a_state
	moveq	#-1,d0
	bra.s	a_man
a_stage:				; next stage (0x41bfd)
	cmp.w	#-1,A_MAN(a5,d7.w*2)
	beq.s	.f
	addq.b	#1,A_STAGE(a5,d7.w)
.f:	rts
a_count:				; -> d0.w = counter + 1
	addq.w	#1,A_COUNT(a5,d7.w*2)
	move.w	A_COUNT(a5,d7.w*2),d0
	rts
; d0.w = step of its order ; a_step : no more target (0x40cdd) ; a_step_keep : kept (0x40d02).
a_step:	st	O_TARGET(a5,d7.w)
a_step_keep:
	move.w	d0,O_HELD(a5,d7.w*2)
	moveq	#-1,d0
	bra.s	a_man
; d0.w = mode (0x40c91).
a_mode:	move.w	d0,d1
	bsr	a_steady
	moveq	#-1,d0
	bsr.s	a_step
	move.w	d1,A_MODE(a5,d7.w*2)
	rts
; d0.w = mode, d1.w = target (0x416c6).
a_attack_mode:
	cmp.w	A_MODE(a5,d7.w*2),d0
	beq.s	.t
	move.w	d1,-(sp)
	bsr.s	a_mode
	cmp.w	#5,O_SKILL(a5,d7.w*2)	; (the aces say it : 0x40360)
	bne.s	.a
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.a
	tst.w	$8e7e(a5)
	bne.s	.a
	moveq	#$17,d1
	move.w	d7,d0
	bsr	w_radio
	move.w	#1,$8e7e(a5)
.a:	move.w	(sp)+,d1
.t:	move.b	d1,O_TARGET(a5,d7.w)
	rts
; d0.w = order (0x40c2a) ; 5 (flight) : no enemy left near the player ? the next wave.
a_order:
	move.w	d0,-(sp)
	cmp.w	#5,d0
	bne.s	.a
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.a
	bsr.s	a_enemies_near
.a:	moveq	#-1,d0
	bsr.s	a_mode
	move.w	(sp)+,A_ORDER(a5,d7.w*2)
	rts
a_order_later:				; (0x40c64 : an attack goes on)
	cmp.w	#8,A_MODE(a5,d7.w*2)
	bne.s	a_order
	move.w	d0,A_ORDER(a5,d7.w*2)
	rts
a_enemies_near:				; (0x407f4) -> d0.w = 1 (Z = 0) : there is one
	move.w	d2,-(sp)
	moveq	#0,d2
.j:	cmp.w	#12,O_TYPE(a5,d2.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d2.w*2)
	beq.s	.n
	cmp.w	#1,O_SIDE(a5,d2.w*2)
	bne.s	.n
	cmp.w	#5,A_ORDER(a5,d2.w*2)
	beq.s	.n
	moveq	#0,d0
	move.w	d2,d1
	bsr	a_gap_of
	cmp.w	#16000,d0
	blt.s	.f
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	move.w	(sp)+,d2
	cmp.w	#-1,A_ENEMIES(a5)	; none : the next wave (mission.i)
	beq.s	.z
	moveq	#1,d0
	bsr	ms_wave_over
.z:	moveq	#0,d0
	rts
.f:	move.w	(sp)+,d2
	moveq	#1,d0
	rts

; --- who, where ---------------------------------------------------------------------------------------
a_gone:	ext.l	d1			; d1.w = j : no target there any more (0x40736)
	cmp.w	#-1,d1
	beq	a_yes
	cmp.w	#12,O_TYPE(a5,d1.l*2)
	blt	a_yes
	cmp.w	#9,A_MAN(a5,d1.l*2)
	beq	a_yes
	bra	a_no
; d1.w = pilot -> d0.w = his ship, N = 1 : none (-1) (0x408aa).
a_ship_of:
	move.w	#-1,$cc90(a5)
	cmp.w	#-1,d1
	beq.s	.no
	moveq	#0,d0
.j:	cmp.w	O_PILOT(a5,d0.w*2),d1
	bne.s	.n
	cmp.w	#1,O_TYPE(a5,d0.w*2)
	beq.s	.f
	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d0.w*2)
	bne.s	.f
.n:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.j
.no:	moveq	#-1,d0
	rts
.f:	move.w	d0,$cc90(a5)
	rts
; d0.w = kind -> d0.w = first slot of i with such a weapon, N = 1 : none.
a_has:	move.w	d0,d1
	move.w	d7,d0
	bsr	w_slots
	move.w	d2,-(sp)
	move.b	(a0),d2
	ext.w	d2
	moveq	#0,d0
.l:	cmp.w	d2,d0
	bge.s	.no
	cmp.w	S_KIND(a0),d1
	beq.s	.f
	lea	10(a0),a0
	addq.w	#1,d0
	bra.s	.l
.no:	moveq	#-1,d0
.f:	move.w	(sp)+,d2
	tst.w	d0
	rts
; d1.w = j -> yes : the guns of i do something to it (0x2ba89 : not those of a fighter to shields of 1000 and more).
a_passes:
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne	a_yes
	ext.l	d1
	cmp.w	#1000,O_SHIELD(a5,d1.l*4)
	bge	a_no
	cmp.w	#1000,O_SHIELD+2(a5,d1.l*4)
	bge	a_no
	bra	a_yes
; d1.w = j -> yes : an enemy that i sees and can hurt (0x4170c).
a_target_for:
	cmp.w	#-1,d1
	beq	a_no
	ext.l	d1
	cmp.w	#1,A_CLOAK(a5,d1.l*2)
	beq	a_no
	bsr.s	a_passes
	bne.s	.a
	move.w	d1,-(sp)
	moveq	#19,d0
	bsr.s	a_has
	movem.w	(sp)+,d1
	bmi	a_no
.a:	bsr	a_gone
	bne	a_no
	move.w	O_SIDE(a5,d1.l*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq	a_no
	bra	a_yes
; d1.w = j, d0.w = i -> Z = 1 : j is a ship alive of another side. Keeps d0, d1.
a_foe:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.no
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.no
	move.w	O_SIDE(a5,d1.w*2),-(sp)
	move.w	O_SIDE(a5,d0.w*2),a0
	cmp.w	(sp)+,a0
	beq.s	.no
	cmp.w	d0,d0
	rts
.no:	tst.l	a5			; (Z = 0)
	rts
; d0.w = distance (unsigned) -> d0.w = the nearest target nearer than it, N = 1 : none : 440A, 4408 (0x40f21).
a_nearest:
	movem.l	d2-d3,-(sp)
	move.w	d0,d3
	clr.w	G_RANGE(a5)
	move.w	#-1,A_NEAREST(a5)
	moveq	#0,d2
.j:	move.w	d7,d0
	move.w	d2,d1
	bsr.s	a_foe
	bne.s	.n
	bsr	a_target_for
	beq.s	.n
	SVEC	O_POS,d7,a0
	move.w	d2,d0
	bsr	w_way_to
	cmp.w	d3,d0
	bhs.s	.n
	cmp.w	#-1,A_NEAREST(a5)
	beq.s	.t
	cmp.w	G_RANGE(a5),d0
	bge.s	.n
.t:	move.w	d2,A_NEAREST(a5)
	move.w	d0,G_RANGE(a5)
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	move.w	A_NEAREST(a5),d1
	cmp.w	#-1,d1
	beq.s	.f
	bsr	a_look
	move.w	A_NEAREST(a5),d1
	bsr	a_gap
	move.w	d0,G_RANGE(a5)
.f:	movem.l	(sp)+,d2-d3
	move.w	A_NEAREST(a5),d0
	rts
; d0.w = distance -> yes : 440A = the first enemy nearer than it (0x40fd5).
a_any_foe:
	movem.l	d2-d3,-(sp)
	move.w	d0,d3
	move.w	#-1,A_NEAREST(a5)
	moveq	#0,d2
.j:	move.w	d7,d0
	move.w	d2,d1
	bsr	a_foe
	bne.s	.n
	bsr	a_gap
	move.w	d0,G_RANGE(a5)
	cmp.w	d3,d0
	blt.s	.y
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	movem.l	(sp)+,d2-d3
	bra	a_no
.y:	move.w	d2,A_NEAREST(a5)
	movem.l	(sp)+,d2-d3
	bra	a_yes
; d1.w = ship, d0.w = distance (unsigned) -> yes : 440A = the first enemy that aims at it, nearer than that (0x410ca).
a_attacker:
	movem.l	d2-d4,-(sp)
	move.w	d1,d4
	move.w	d0,d3
	moveq	#0,d2
.j:	move.w	d4,d0
	move.w	d2,d1
	bsr	a_foe
	bne.s	.n
	cmp.b	O_TARGET(a5,d2.w),d4
	bne.s	.n
	move.w	d2,d0
	move.w	d4,d1
	bsr	a_gap_of
	move.w	d0,G_RANGE(a5)
	cmp.w	d3,d0
	blo.s	.y
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	move.w	#-1,A_NEAREST(a5)
	movem.l	(sp)+,d2-d4
	bra	a_no
.y:	move.w	d2,A_NEAREST(a5)
	movem.l	(sp)+,d2-d4
	bra	a_yes
; d1.w = ship -> yes : 440A, 4408 : the nearest of the enemies that aim at it (0x41134).
a_nearest_attacker:
	movem.l	d2/d4,-(sp)
	move.w	d1,d4
	move.w	#-1,A_NEAREST(a5)
	moveq	#0,d2
.j:	move.w	d4,d0
	move.w	d2,d1
	bsr	a_foe
	bne.s	.n
	cmp.b	O_TARGET(a5,d2.w),d4
	bne.s	.n
	move.w	d2,d0
	move.w	d4,d1
	bsr	a_gap_of
	cmp.w	#-1,A_NEAREST(a5)
	beq.s	.t
	cmp.w	G_RANGE(a5),d0
	bhs.s	.n
.t:	move.w	d2,A_NEAREST(a5)
	move.w	d0,G_RANGE(a5)
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	movem.l	(sp)+,d2/d4
	cmp.w	#-1,A_NEAREST(a5)
	beq	a_no
	bra	a_yes
; -> d0.w = an enemy that aims at i and sits behind it, N = 1 : none (0x40a2c).
a_on_my_tail:
	move.w	d2,-(sp)
	moveq	#0,d2
.j:	move.w	d7,d0
	move.w	d2,d1
	bsr	a_foe
	bne.s	.n
	cmp.b	O_TARGET(a5,d2.w),d7
	bne.s	.n
	bsr	a_look
	cmp.w	#-70,G_AHEAD(a5)
	bge.s	.n
	cmp.w	#90,G_SEEN_FROM(a5)
	ble.s	.n
	cmp.w	#4000,G_RANGE(a5)
	blt.s	.f
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.j
	moveq	#-1,d2
.f:	move.w	d2,d0
	move.w	(sp)+,d2
	tst.w	d0
	rts
; -> d0.w = missile that aims at i, 0 (Z = 1) : none (0x40ab5).
a_missile_after:
	moveq	#0,d0
.j:	cmp.w	#11,O_TYPE(a5,d0.w*2)
	bne.s	.n
	cmp.b	O_TARGET(a5,d0.w),d7
	beq.s	.f
.n:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.j
	moveq	#0,d0
.f:	tst.w	d0
	rts
; d1.w = ship -> d0.w = its shape in percent : its four armours, its hull (0x41826).
a_health:
	ext.l	d1
	cmp.w	#12,O_TYPE(a5,d1.l*2)
	blt.s	.all
	movem.l	d2-d4,-(sp)
	move.w	d1,d4
	move.w	d1,d0
	bsr	w_rec
	lea	O_ARMOUR(a5,d4.w*8),a1
	moveq	#26,d3
	moveq	#$17,d0
	bsr.s	.part
	moveq	#$1b,d0
	bsr.s	.part
	moveq	#$c,d0
	bsr.s	.part
	moveq	#$c,d0
	bsr.s	.part
	move.b	O_WEAR(a5,d4.w),d0
	ext.w	d0
	muls.w	#26,d0
	ext.l	d0
	divs.w	$26-8(a0),d0
	sub.w	d0,d3
	move.w	d3,d0
	movem.l	(sp)+,d2-d4
	rts
.part:	muls.w	(a1)+,d0
	move.w	$e3(a0),d1
	addq.l	#2,a0
	ext.l	d1
	beq.s	.z
	divs.l	d1,d0
	add.w	d0,d3
.z:	rts
.all:	moveq	#100,d0
	rts
a_lost:	cmp.w	#-1,d1			; d1.w = pilot : dead or out (0x41398)
	beq	a_yes
	move.w	d1,d0
	muls.w	#60,d0
	move.b	PILOTS+$37(a5,d0.l),d0
	subq.b	#2,d0
	beq	a_yes
	subq.b	#1,d0
	beq	a_yes
	bra	a_no
; -> yes : too weak for its duty : 70 % less 15 per degree of skill.
a_unwilling:
	move.w	d7,d1
	bsr	a_health
	move.w	O_SKILL(a5,d7.w*2),d1
	bpl.s	.a
	moveq	#0,d1
.a:	cmp.w	#4,d1
	ble.s	.b
	moveq	#4,d1
.b:	mulu.w	#15,d1
	add.w	d1,d0
	cmp.w	#70,d0
	ble	a_yes
	bra	a_no
; -> d0.w = sector where i is (0x722b).
a_sector_of:
	movem.l	d2/a2-a4,-(sp)
	lea	SECTORS(a5),a4
	lea	-12(sp),sp
	moveq	#0,d2
.k:	cmp.b	#1,$1e(a4)
	bne.s	.n
	move.b	$2d(a4),d0
	ext.w	d0
	cmp.w	$c5f8(a5),d0
	bne.s	.n
	SVEC	O_POS,d7,a1
	lea	$1f(a4),a0
	move.l	sp,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	cmp.w	$2b(a4),d0
	blt.s	.f
.n:	lea	101(a4),a4
	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.k
	move.w	A_SECTOR(a5),d2
.f:	move.w	d2,d0
	lea	12(sp),sp
	movem.l	(sp)+,d2/a2-a4
	rts
; -> yes : a friend far away, in a sector with enemies : it is lost (0x4165c).
a_strays:
	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	bne	a_no
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	beq	a_no
	moveq	#8,d0
	bsr	w_rnd
	bne	a_no
	bsr	a_sector_of
	cmp.w	A_SECTOR(a5),d0
	beq	a_no
	muls.w	#101,d0
	lea	SECTORS+$51(a5,d0.l),a0
	moveq	#10-1,d1
.p:	move.w	(a0)+,d0
	cmp.w	#-1,d0
	beq.s	.n
	muls.w	#60,d0
	move.w	PILOTS+$17(a5,d0.l),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	bne.s	.y
.n:	dbra	d1,.p
	bra	a_no
.y:	moveq	#0,d1
	bsr	a_gap
	cmp.w	#10000,d0
	ble	a_no
	move.w	d7,d0
	moveq	#-1,d1
	bsr	w_destroy
	bra	a_yes

; --- destinations -------------------------------------------------------------------------------------
; a1 = vector : next point of the flight plan (0x414f9) ; a_first_place : the first (0x415e4).
a_first_place:
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	a_next_place
	move.b	$44e2(a5),d0
	subq.b	#1,d0
	move.b	d0,A_NAVPOINT(a5,d7.w)
a_next_place:
	movem.l	d2/a2-a3,-(sp)
	move.l	a1,a2
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.plan
	move.w	A_WHO(a5,d7.w*2),d0
	bra.s	.sec
.plan:	move.b	A_NAVPOINT(a5,d7.w),d2
	ext.w	d2
.l:	addq.w	#1,d2
	cmp.w	#8,d2
	bge	.f
	move.b	NAV_LIST(a5,d2.w),d0
	ext.w	d0
	muls.w	#26,d0
	lea	NAVS(a5,d0.l),a3
	move.w	(a3),d0
	beq.s	.pt
	subq.w	#1,d0
	bne.s	.l
	move.b	d2,A_NAVPOINT(a5,d7.w)
	move.b	2(a3),d1
	ext.w	d1
	bsr	a_ship_of
	bmi.s	.none
	SVEC	O_POS,d0,a0
	bra.s	.c
.none:	move.b	2(a3),d0
	ext.w	d0
.sec:	cmp.w	#-1,d0
	beq.s	.front
	muls.w	#101,d0
	lea	SECTORS+$1f(a5,d0.l),a0
	bra.s	.c
.front:	lea	ai_front,a0		; no sector : in front of the table : four bytes ; two bytes, a word ; two words, as the PC reads them
	move.l	SECTORS+$1f-101(a5),d0
	ror.w	#8,d0
	swap	d0
	ror.w	#8,d0
	move.l	d0,(a0)
	move.w	SECTORS+$1f-101+4(a5),d0
	ror.w	#8,d0
	move.w	SECTORS+$1f-101+6(a5),4(a0)
	move.w	d0,6(a0)
	move.l	SECTORS+$1f-101+8(a5),d0
	swap	d0
	move.l	d0,8(a0)
	bra.s	.c
.pt:	move.b	d2,A_NAVPOINT(a5,d7.w)
	lea	9(a3),a0
.c:	move.l	a2,a1
	bsr	v_copy
.f:	movem.l	(sp)+,d2/a2-a3
	rts
; d1.w = pilot, a1 = vector : his place (0x41473).
a_where_is:
	movem.l	d2-d5/a2,-(sp)
	move.l	a1,a2
	move.w	d1,d2
	bsr	a_ship_of
	bmi.s	.a
	SVEC	O_POS,d0,a0
	bsr	v_copy
	bra	.f
.a:	cmp.w	#-1,d2
	beq.s	.f
	move.w	d2,d5
	muls.w	#60,d5
	cmp.b	#3,PILOTS+$37(a5,d5.l)
	beq.s	.f
	moveq	#-1,d3			; his sector (0x41401)
	moveq	#0,d4
.s:	move.w	d4,d0
	mulu.w	#101,d0
	lea	SECTORS(a5,d0.l),a0
	lea	$51(a0),a1
	moveq	#10-1,d1
.q:	cmp.w	(a1)+,d2
	dbeq	d1,.q
	bne.s	.n
	cmp.b	#1,$1e(a0)
	beq.s	.here
	cmp.w	#-1,d3
	bne.s	.n
	move.w	d4,d3
.n:	addq.w	#1,d4
	cmp.w	#10,d4
	blo.s	.s
	bra.s	.o
.here:	move.w	d4,d3
.o:	cmp.w	#-1,d3
	bne.s	.b
	move.l	a2,a0
	bsr	v_zero
	bra.s	.f
.b:	muls.w	#101,d3
	lea	SECTORS(a5,d3.l),a0
.up:	cmp.b	#1,$1e(a0)
	ble.s	.c
	lea	-101(a0),a0
	bra.s	.up
.c:	lea	$1f(a0),a0
	lea	PILOTS+$1e(a5,d5.l),a1
	bsr	v_add
.f:	movem.l	(sp)+,d2-d5/a2
	rts
; d0.w = navigation point : seen (0xa253).
a_mark:	muls.w	#26,d0
	or.b	#1,NAVS+4(a5,d0.l)
	rts

; --- formation ----------------------------------------------------------------------------------------
; The group of i breaks up : each away from the centre (0x40b74, 0x40ae5, 0x40b1f).
a_scatter:
	movem.l	d2-d3/d7/a2-a3,-(sp)
	lea	A_GROUP(a5),a3
	move.b	d7,(a3)
	moveq	#1,d3
	moveq	#0,d2
.g:	cmp.w	A_LEADER(a5,d2.w*2),d7
	bne.s	.g1
	move.b	d2,(a3,d3.w)
	addq.w	#1,d3
.g1:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.g
	st	(a3,d3.w)
	lea	-24(sp),sp
	move.l	sp,a0
	bsr	v_zero
	moveq	#0,d2
.s:	move.b	(a3,d2.w),d1
	ext.w	d1
	SVEC	O_POS,d1,a1
	move.l	sp,a0
	move.l	a0,a2
	bsr	v_add
	addq.w	#1,d2
	cmp.w	d3,d2
	blo.s	.s
	move.l	sp,a2
	moveq	#3-1,d2
.d:	move.l	(a2),d0
	moveq	#0,d1
	move.w	d3,d1
	lsl.l	#8,d1
	bsr	v_fdiv
	move.l	d0,(a2)+
	dbra	d2,.d
	moveq	#0,d2
.m:	move.b	(a3,d2.w),d7
	ext.w	d7
	SVEC	O_POS,d7,a0
	move.l	sp,a1
	lea	12(sp),a2
	bsr	v_sub
	move.l	a2,a0
	move.l	#$a00,d0
	bsr	v_times
	SVEC	O_POS,d7,a1
	SVEC	A_GOAL,d7,a2
	lea	12(sp),a0
	bsr	v_add
	moveq	#11,d0
	bsr	a_mode
	addq.w	#1,d2
	cmp.w	d3,d2
	blo.s	.m
	lea	24(sp),sp
	movem.l	(sp)+,d2-d3/d7/a2-a3
	rts

; To its place beside its leader (0x3f6f5). d1.w = leader.
a_formation:
	link	a6,#-24
	movem.l	d2-d5/a2-a3,-(sp)
	move.w	A_LEADER(a5,d7.w*2),d4
	SVEC	O_POS,d4,a0		; the place (0x3f1e4), in three steps (0x3f270)
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a2
	move.w	d7,d0
	mulu.w	#6,d0
	lea	A_PLACE(a5,d0.l),a3
	SVEC	O_FRONT,d4,a1
	move.w	4(a3),d0
	bsr	a_shift
	SVEC	O_TOP,d4,a1
	move.w	2(a3),d0
	bsr	a_shift
	move.w	d4,d1
	bsr	a_right
	move.w	(a3),d0
	bsr	a_shift
	SVEC	O_SPEED,d4,a1
	moveq	#3-1,d1
	move.l	a2,a0
.s:	bsr	v_add
	dbra	d1,.s
	SVEC	A_GOAL,d7,a1
	bsr	v_copy
	SVEC	O_POS,d7,a0		; same direction as its leader ? (0x3f5be)
	SVEC	O_FRONT,d4,a1
	lea	-24(a6),a2
	bsr	v_add
	move.l	a2,a0
	bsr	a_ahead
	move.w	G_AHEAD(a5),d5
	lea	-12(a6),a0
	bsr	a_ahead
	move.w	G_RANGE(a5),d3
	cmp.w	#40,G_AHEAD(a5)
	bge.s	.v1
	bsr	a_slow
	bra.s	.dir
.v1:	cmp.w	#2000,d3
	ble.s	.v2
	bsr	a_full
	cmp.w	#3000,d3
	ble.s	.dir
	cmp.w	#70,G_AHEAD(a5)
	ble.s	.dir
	bsr	a_may_burn
	beq.s	.dir
	moveq	#5,d0
	bsr	a_burn
	bra.s	.dir
.v2:	move.w	d4,d1
	cmp.w	#200,d3
	ble.s	.v3
	bsr	a_speed_by
	bra.s	.dir
.v3:	bsr	a_speed_of
.dir:	cmp.w	#200,d3
	bge.s	.d1
	bsr	a_steady
	move.w	d4,d1
	cmp.w	#90,d5
	ble.s	.d0
	move.w	d4,d0
	muls.w	#12,d0
	move.w	d7,d1
	mulu.w	#12,d1
	lea	O_RIGHT(a5,d0.l),a0
	lea	O_RIGHT(a5,d1.l),a1
	bsr	v_copy
	lea	AXIS(a0),a0
	lea	AXIS(a1),a1
	bsr	v_copy
	lea	AXIS(a0),a0
	lea	AXIS(a1),a1
	bsr	v_copy
	bra.s	.f
.d0:	bsr	a_along
	bra.s	.lim
.d1:	bsr	a_ready
	beq.s	.lim
	lea	G_TO(a5),a0
	bsr	a_aim
.lim:	cmp.w	#700,d3
	bge.s	.f
	moveq	#10,d0
	bsr	a_limit
	cmp.w	#90,d5
	ble.s	.f
	move.w	d4,d1
	bsr	a_bank
	move.w	d0,O_AIMED_R(a5,d7.w*2)
.f:	movem.l	(sp)+,d2-d5/a2-a3
	unlk	a6
	rts
; d3.w = distance, d1.w = leader : speed on the way to a place that moves at his speed : brakes in time (0x3f2ca).
a_speed_by:
	movem.l	d2/d4-d5,-(sp)
	ext.l	d1
	move.l	O_SETPOINT(a5,d1.l*4),d4
	move.l	O_SETPOINT(a5,d7.w*4),d0
	bsr	w_whole
	tst.w	d0
	bgt.s	.a
	moveq	#1,d0
.a:	moveq	#0,d2
	move.w	d3,d2
	divu.w	d0,d2
	and.l	#$ffff,d2
	bsr	a_acc
	move.l	d0,d5
	muls.l	d2,d0
	move.l	d4,d1
	sub.l	O_SETPOINT(a5,d7.w*4),d1
	bpl.s	.b
	neg.l	d1
.b:	sub.l	d1,d0
	bgt.s	.c
	move.l	d4,d0
	bsr	a_set
	bra.s	.f
.c:	cmp.l	#$3200,d0
	bge.s	.d
	move.l	#$100,d5
.d:	move.w	d7,vo_i
	move.l	d5,d0
	bsr	flight_setpoint
.f:	movem.l	(sp)+,d2/d4-d5
	rts

; The order of its leader becomes its own (0x412a3) ; the leader is gone : i leads the others (0x41311).
a_take_over:
	move.w	A_LEADER(a5,d7.w*2),d1
	cmp.w	#-1,d1
	beq.s	.f
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.f
	ext.l	d1
	move.w	A_ORDER(a5,d1.l*2),A_ORDER(a5,d7.w*2)
	move.w	A_WHO(a5,d1.l*2),A_WHO(a5,d7.w*2)
	move.w	#-1,A_LEADER(a5,d7.w*2)
	SVEC	A_DEST,d1,a0
	SVEC	A_DEST,d7,a1
	bra	v_copy
.f:	rts
a_succeed:
	move.w	A_LEADER(a5,d7.w*2),d1
	cmp.w	#-1,d1
	beq.s	.f
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.f
	move.w	d1,-(sp)
	bsr.s	a_take_over
	move.w	(sp)+,d1
	ext.l	d1
	move.w	A_LEADER(a5,d1.l*2),A_LEADER(a5,d7.w*2)
	lea	A_LEADER(a5),a0
	moveq	#10-1,d0
.k:	cmp.w	(a0)+,d1
	bne.s	.n
	move.w	d7,-2(a0)
.n:	dbra	d0,.k
.f:	rts

; --- threats : collisions ahead -----------------------------------------------------------------------
; d1.w = j -> d0.w = steps before i and j touch (30 and more : no danger) (0x40497).
a_collision_time:
	movem.l	d2-d7/a2-a4,-(sp)
	lea	-36(sp),sp
	move.w	O_RADIUS(a5,d7.w*2),d6
	add.w	O_RADIUS(a5,d1.w*2),d6
	add.w	#30,d6
	bsr	a_pos
	SVEC	O_POS,d7,a1
	move.l	sp,a2			; between them, its length
	bsr	v_sub
	lea	O_SPEED-O_POS(a0),a0
	lea	O_SPEED-O_POS(a1),a1
	lea	12(sp),a2		; speed of the one seen from the other
	bsr	v_sub
	move.l	sp,a0
	bsr	v_len
	move.l	d0,d5
	move.l	a2,a0
	bsr	v_len
	beq.s	.never
	move.l	d0,d1
	move.l	d5,d0
	bsr	v_fdiv
	bsr	w_whole
	cmp.w	#30,d0
	bge.s	.f
	move.w	d0,d4			; t
	bsr.s	.at
	cmp.w	d6,d0
	ble.s	.go
	add.w	d6,d6
	asr.w	#4,d6
	cmp.w	d0,d6
	bgt.s	.near
	move.w	#$7d00,d0
	bra.s	.f
.near:	moveq	#25,d0
	bra.s	.f
.never:	move.w	#$7fbc,d0
	bra.s	.f
.go:	moveq	#0,d3			; k
.k:	cmp.w	d4,d3
	bge.s	.e
	move.w	d4,d0
	sub.w	d3,d0
	asr.w	#1,d0
	bgt.s	.k1
	moveq	#1,d0
.k1:	add.w	d0,d3
	move.w	d3,d0
	bsr.s	.at
	cmp.w	d6,d0
	bgt.s	.k
.e:	move.w	d3,d0
.f:	lea	36(sp),sp
	movem.l	(sp)+,d2-d7/a2-a4
	rts
.at:	ext.l	d0			; d0.w = step -> d0.w = distance then
	lea	4(sp),a0
	lea	16(sp),a1
	lea	28(sp),a2
	moveq	#3-1,d2
.c:	move.l	(a1)+,d1
	muls.l	d0,d1
	add.l	(a0)+,d1
	move.l	d1,(a2)+
	dbra	d2,.c
	lea	-12(a2),a0
	bsr	v_len
	bra	w_whole

; -> d0.w = what i is about to hit, N = 1 : nothing ; its time : CC9C (0x40678).
a_threat:
	movem.l	d2-d5,-(sp)
	move.w	#1000,A_SOON(a5)
	moveq	#30,d3
	moveq	#-1,d4
	moveq	#10,d5
	moveq	#0,d2
	tst.w	$44c9(a5)
	beq.s	.j
	moveq	#67,d5
.j:	move.w	O_TYPE(a5,d2.w*2),d0
	beq.s	.n
	cmp.w	d2,d7
	beq.s	.n
	cmp.w	#11,d0
	beq.s	.n
	cmp.w	#10,d5
	beq.s	.a
	cmp.w	#9,d0
	blt.s	.n
.a:	cmp.w	#9,d0			; (an asteroid only if it is seen, and i too : 0x40638)
	bne.s	.b
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d2.w*2)
	beq.s	.n
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.n
.b:	move.w	d2,d1
	bsr	a_collision_time
	cmp.w	d3,d0
	bge.s	.n
	move.w	d0,d3
	move.w	d2,d4
.n:	addq.w	#1,d2
	cmp.w	d5,d2
	blo.s	.j
	tst.w	d4
	bmi.s	.f
	move.w	d3,A_SOON(a5)
.f:	move.w	d4,d0
	movem.l	(sp)+,d2-d5
	tst.w	d0
	rts
a_calm_down:				; (0x403ce)
	clr.w	O_FLAGS(a5,d7.w*2)
	st	A_THREAT(a5,d7.w)
	clr.w	A_HOLD(a5,d7.w*2)
	rts
; -> yes : busy with a danger (0x3eff4).
a_reaction:
	bsr	a_threat
	bmi.s	.a
	cmp.b	A_THREAT(a5,d7.w),d0	; (0x403f1)
	beq.s	.same
	move.b	d0,A_THREAT(a5,d7.w)
	bsr	a_steady
.same:	move.w	#3,A_HOLD(a5,d7.w*2)
	or.w	#1,O_FLAGS(a5,d7.w*2)
	clr.w	O_TIMER(a5,d7.w*2)
	moveq	#-1,d0
	bsr	a_state
.a:	btst	#0,O_FLAGS+1(a5,d7.w*2)
	beq	a_no
	bsr.s	a_danger
	btst	#0,O_FLAGS+1(a5,d7.w*2)
	bne	a_yes
	bra	a_no
a_danger:				; (0x3ef0a)
	movem.l	d2-d3,-(sp)
	move.b	A_THREAT(a5,d7.w),d3
	ext.w	d3
	cmp.w	#-1,d3
	beq.s	.calm
	move.w	A_SOON(a5),d2
	cmp.w	#30,d2
	blt.s	.on
	bsr	a_full			; gone : three more steps (0x4043b)
	subq.w	#1,A_HOLD(a5,d7.w*2)
	ble.s	.calm
	or.w	#2,O_FLAGS(a5,d7.w*2)
	bra.s	.f
.calm:	bsr	a_calm_down
	bra.s	.f
.on:	SVEC	O_POS,d3,a0
	bsr	a_ahead
	cmp.w	#75,G_AHEAD(a5)
	ble.s	.v1
	cmp.w	#-70,G_SEEN_FROM(a5)	; (left by the last ship looked at : as in the original)
	bge.s	.v1
	bsr	a_stop
	bra.s	.dir
.v1:	cmp.w	#-70,G_AHEAD(a5)
	bge.s	.v2
	bsr	a_may_burn
	beq.s	.v2
	moveq	#8,d0
	bsr	a_burn
	bra.s	.dir
.v2:	bsr	a_full
.dir:	bsr	a_ready
	beq.s	.f
	cmp.w	#-60,G_AHEAD(a5)
	bge.s	.av
	cmp.w	#60,G_SEEN_FROM(a5)
	ble.s	.av
	moveq	#14,d0
	bsr	a_some_turn
	bra.s	.f
.av:	move.w	G_AHEAD(a5),d0
	bpl.s	.a1
	moveq	#0,d0
.a1:	cmp.w	#25,d0
	ble.s	.a2
	moveq	#25,d0
.a2:	move.w	d3,d1
	asr.w	#1,d2
	bsr	a_avoid
.f:	movem.l	(sp)+,d2-d3
	rts

; -> yes : nothing to decide at this step (0x3f06b).
a_wait:	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq	a_yes
	subq.b	#1,A_CLOCK(a5,d7.w)
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	bge.s	.a
	bsr	a_reaction
	bne	a_yes
.a:	btst	#0,G_STEPS+1(a5)
	beq.s	.b
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.b
	tst.w	A_BETTER(a5)
	beq	a_yes
.b:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.c
	bsr	w_difficulty
	cmp.w	#120,d0
	blt.s	.c
	move.w	O_SIDE(a5),d1
	cmp.w	O_SIDE(a5,d7.w*2),d1
	beq.s	.c
	bsr.s	a_fighters		; (0x3f03a)
	cmp.w	#3,d0
	bge.s	.c
	clr.b	A_CLOCK(a5,d7.w)
.c:	tst.b	A_CLOCK(a5,d7.w)
	bgt	a_yes
	addq.b	#1,A_TURNS(a5,d7.w)
	move.b	A_PERIOD(a5,d7.w),A_CLOCK(a5,d7.w)
	bra	a_no
; d1.w = side -> d0.w = number of fighters of other sides.
a_fighters:
	move.w	d2,-(sp)
	moveq	#0,d0
	moveq	#10-1,d2
.j:	cmp.w	#12,O_TYPE(a5,d2.w*2)
	bne.s	.n
	cmp.w	O_SIDE(a5,d2.w*2),d1
	beq.s	.n
	addq.w	#1,d0
.n:	dbra	d2,.j
	move.w	(sp)+,d2
	rts

; --- targets ------------------------------------------------------------------------------------------
; The player now and then, else the nearest (0x3f116).
a_new_target:
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.near
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#50,d0
	bge.s	.near
	moveq	#0,d1
	move.w	#16000,d0
	bsr	a_attacker
	bne.s	.near
	moveq	#0,d1
	bsr	a_gap
	cmp.w	#5000,d0
	bge.s	.near
	clr.b	O_TARGET(a5,d7.w)
	rts
.near:	move.w	#16000,d0
	bsr	a_nearest
	move.b	d0,O_TARGET(a5,d7.w)
	rts
; -> d0.w = its target : the one on its tail, else the same, else a new one (0x3c98a).
a_choose:
	bsr	a_on_my_tail
	bmi.s	.a
	cmp.b	O_TARGET(a5,d7.w),d0
	beq.s	.a
	move.b	d0,O_TARGET(a5,d7.w)
	bra.s	.f
.a:	TARGET	d1
	bsr	a_target_for
	bne.s	.f
	bsr.s	a_new_target
.f:	TARGET	d0
	rts
; -> d0.w = its target, the one of its order first (0x3c9d9).
a_choose_ordered:
	move.w	d2,-(sp)
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_ship_of
	move.w	d0,d2
	bmi.s	.any
	cmp.w	#1,O_TYPE(a5,d2.w*2)
	beq.s	.any
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_lost
	bne.s	.any
	bsr	a_unwilling
	bne.s	.weak
	move.w	O_SIDE(a5,d2.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	bne.s	.it
	moveq	#-1,d2
	bra.s	.it
.weak:	TARGET	d1
	bsr	a_target_for
	beq.s	.it
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#3,d0
	ble.s	.it
.any:	bsr	a_choose
	bra.s	.end
.it:	move.b	d2,O_TARGET(a5,d7.w)
.end:	cmp.b	#-1,O_TARGET(a5,d7.w)
	bne.s	.f
	bsr	a_choose
.f:	move.w	(sp)+,d2
	TARGET	d0
	rts

; --- fight : situation, aggressiveness, manoeuvre -----------------------------------------------------
; d0.w = its target : a step of the fight (0x3cae1).
a_combat:
	move.b	d0,O_TARGET(a5,d7.w)
	bsr	a_assess
	bra	a_execute
a_level:				; -> d0.w = level of aggressiveness, 0 to 2 (0x3f7b1)
	NERVE	i,d0
	move.b	d0,d1
	moveq	#0,d0
	cmp.b	#15,d1
	blt.s	.f
	moveq	#1,d0
	cmp.b	#30,d1
	blt.s	.f
	moveq	#2,d0
.f:	rts
a_by_skill:				; -> d0.w = one of the list of its skill (0x3f7d5)
	move.l	a2,-(sp)
	move.w	O_SKILL(a5,d7.w*2),d0
	cmp.w	#4,d0
	ble.s	.a
	moveq	#4,d0
.a:	ext.l	d0
	moveq	#0,d1
	move.w	$8e66(a5,d0.l*2),d1
	lea	(a5,d1.l),a2
	move.l	a2,a0
	moveq	#-1,d0
.n:	addq.w	#1,d0
	cmp.b	#-1,(a0)+
	bne.s	.n
	subq.w	#1,d0
	bsr	w_rnd
	move.b	(a2,d0.w),d0
	ext.w	d0
	move.l	(sp)+,a2
	rts
; d5.w = situation -> d0.w = manoeuvre, by the table C9EE : style of the pilot, situation, level : three bytes : chance of the
; first, two manoeuvres (0x3f981).
a_by_table:
	movem.l	d2-d4/a2,-(sp)
	move.w	A_STYLE(a5,d7.w*2),d2
	mulu.w	#81,d2
	move.w	d5,d0
	mulu.w	#9,d0
	add.w	d0,d2
	bsr.s	a_level
	mulu.w	#3,d0
	add.w	d0,d2
	add.w	#$c9ee,d2
	and.l	#$ffff,d2
	lea	(a5,d2.l),a2
	tst.w	A_STYLE(a5,d7.w*2)	; no style (-1) : the 81 bytes in front, partly the words A_SHELL to A_MISSILES : the PC's order
	bpl.s	.s
	moveq	#3-1,d3
	lea	ai_front,a0
.sw:	move.l	d2,d0
	cmp.w	#A_SHELL,d0
	blo.s	.sw1
	eor.w	#1,d0
.sw1:	move.b	(a5,d0.l),(a0)+
	addq.l	#1,d2
	dbra	d3,.sw
	lea	ai_front,a2
.s:	move.w	A_MAN(a5,d7.w*2),d4	; now
	move.b	1(a2),d2
	ext.w	d2
	move.b	2(a2),d3
	ext.w	d3
	cmp.w	d2,d4
	beq.s	.same
	cmp.w	d3,d4
	beq.s	.same
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#10,d0
	blt.s	.other
.same:	cmp.w	A_SITUATION(a5,d7.w*2),d5
	beq.s	.keep
.other:	cmp.w	#48,d2
	bge.s	.keep
	cmp.w	#48,d3
	blt.s	.change
.keep:	cmp.w	#-1,d4
	beq.s	.change
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#5,d0
	blt.s	.change
	move.w	d4,d0
	bra.s	.f
.change:
	moveq	#99,d0
	bsr	w_rnd
	move.b	(a2),d1
	ext.w	d1
	cmp.w	d1,d0
	blt.s	.first
	move.w	d3,d0
	bra.s	.f
.first:	move.w	d2,d0
.f:	movem.l	(sp)+,d2-d4/a2
	rts
; d5.w = situation -> d0.w = manoeuvre : enemies (0x3fa39) ; friends without a name (0x3f81c).
a_by_style:
	bsr	a_by_table
	cmp.w	#48,d0
	beq.s	.a
	cmp.w	#49,d0
	beq	a_by_skill
	rts
.a:	moveq	#40,d0
	cmp.w	#5,d5
	beq.s	.f
	moveq	#29,d0
.f:	rts
a_by_situation:
	move.w	d4,-(sp)
	moveq	#0,d4			; d4 : it may change
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#3,d0
	blt.s	.c
	cmp.w	#-1,A_MAN(a5,d7.w*2)
	bne.s	.k
.c:	moveq	#1,d4
.k:	bsr	a_level
	subq.w	#2,d0
	beq	.r21
	cmp.w	A_SITUATION(a5,d7.w*2),d5
	beq.s	.same
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#20,d0
	bge.s	.pick
.same:	move.w	#%10011001,d0		; situations 0, 3, 4, 7
	btst	d5,d0
	beq.s	.pick
	tst.w	d4
	bne.s	.pick
	move.w	A_MAN(a5,d7.w*2),d0
	bra	.f
.pick:	move.w	d5,d0
	beq.s	.s0
	subq.w	#1,d0
	beq.s	.s0
	subq.w	#1,d0
	beq	.r39
	subq.w	#1,d0
	beq.s	.skill
	subq.w	#1,d0
	beq.s	.s4
	subq.w	#1,d0
	beq.s	.r26
	subq.w	#1,d0
	beq.s	.s6
	subq.w	#1,d0
	beq.s	.skill
	subq.w	#1,d0
	beq.s	.r42
	moveq	#14,d0
	bra.s	.f
.s0:	TARGET	d1
	ext.l	d1
	cmp.w	#13,O_TYPE(a5,d1.l*2)
	bge.s	.r29
	moveq	#100,d0
	bsr	a_rand
	move.w	O_SKILL(a5,d7.w*2),d1
	muls.w	#5,d1
	add.w	#60,d1
	cmp.w	d1,d0
	bge.s	.skill
	moveq	#40,d0
	bra.s	.f
.s4:	moveq	#100,d0
	bsr	w_rnd
	move.w	O_SKILL(a5,d7.w*2),d1
	muls.w	#20,d1
	add.w	#30,d1
	cmp.w	d1,d0
	blt.s	.r29
.skill:	bsr	a_by_skill
	bra.s	.f
.s6:	moveq	#15,d0
	cmp.w	#2,O_SKILL(a5,d7.w*2)
	bge.s	.f
	moveq	#13,d0
	bra.s	.f
.r21:	moveq	#21,d0
	bra.s	.f
.r26:	moveq	#26,d0
	bra.s	.f
.r29:	moveq	#29,d0
	bra.s	.f
.r39:	moveq	#39,d0
	bra.s	.f
.r42:	moveq	#42,d0
.f:	move.w	(sp)+,d4
	rts

; d5.w = situation : the manoeuvre (0x3faf9).
a_decide:
	movem.l	d2/d4,-(sp)
	clr.w	A_BETTER(a5)
	cmp.w	#5,O_SKILL(a5,d7.w*2)
	blt.s	.plain
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.named
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.plain
.named:	bsr	a_by_table
	bra.s	.got
.plain:	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.fr
	bsr	a_by_style
	bra.s	.got
.fr:	bsr	a_by_situation
.got:	move.w	d0,d4
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.a
	cmp.w	#97,G_AHEAD(a5)
	ble.s	.a
	cmp.w	#4000,G_RANGE(a5)
	bge.s	.a
	move.w	d6,-(sp)
	TARGET	d6
	bsr	a_shoot
	move.w	(sp)+,d6
.a:	cmp.w	G_WINGMAN(a5),d7	; the player has more kills than his wingman : this one goes at every step
	bne.s	.b
	moveq	#0,d0
	move.w	O_PILOT(a5,d7.w*2),d1
	lea	$c1b6(a5),a0
.p:	cmp.w	(a0)+,d1
	beq.s	.p1
	addq.w	#1,d0
	cmp.w	#8,d0
	blo.s	.p
.p1:	move.b	$cc92(a5,d0.w),d0
	cmp.b	$cc88(a5),d0
	bge.s	.b
	move.w	#1,A_BETTER(a5)
.b:	cmp.w	#3,d5
	beq.s	.b1
	cmp.w	#7,d5
	bne.s	.c
.b1:	cmp.w	#2000,G_RANGE(a5)
	bge.s	.c
	cmp.w	#94,G_SEEN_FROM(a5)
	ble.s	.c
	moveq	#10,d0
	bsr	a_burn
.c:	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	beq.s	.own
	bsr	w_difficulty
	cmp.w	#120,d0
	bgt.s	.hard
	bra.s	.d
.own:	tst.w	A_BETTER(a5)
	beq.s	.d
.hard:	TARGET	d1
	bmi.s	.h1
	cmp.w	#4,d5
	beq.s	.h1
	cmp.w	#1,O_STATE(a5,d1.w*2)
	bne.s	.h1
	moveq	#10,d0
	bsr	a_burn
.h1:	cmp.w	#5,d5
	beq.s	.d
	tst.w	A_CLOAK_WAIT(a5,d7.w*2)
	bne.s	.d
	tst.w	A_CLOAK(a5,d7.w*2)
	bne.s	.d
	moveq	#47,d4
.d:	tst.w	A_AFRAID(a5,d7.w*2)
	ble.s	.e
	moveq	#46,d4
.e:	cmp.w	#40,d4
	bne.s	.g
	bsr.s	.crowd
	cmp.w	#1,d0
	ble.s	.g
	moveq	#46,d4
	cmp.w	#5,d5
	beq.s	.g
	moveq	#18,d4
.g:	move.w	d4,d0
	movem.l	(sp)+,d2/d4
	cmp.w	A_MAN(a5,d7.w*2),d0
	bne	a_man
	cmp.w	#2,w_campaign		; (SO2 : 0x40d22 written in place, its stage and count cleared even then)
	bne.s	.h
	clr.b	A_STAGE(a5,d7.w)
	clr.w	A_COUNT(a5,d7.w*2)
.h:	rts
.crowd:	moveq	#0,d0			; friends before it on the same target (0x3faac)
	cmp.w	#5,A_SITUATION(a5,d7.w*2)
	bne.s	.f
	moveq	#1,d2
.j:	cmp.w	d7,d2
	bge.s	.f
	cmp.w	#12,O_TYPE(a5,d2.w*2)
	bne.s	.n
	move.w	O_SIDE(a5,d2.w*2),d1
	cmp.w	O_SIDE(a5,d7.w*2),d1
	bne.s	.n
	move.b	O_TARGET(a5,d2.w),d1
	cmp.b	O_TARGET(a5,d7.w),d1
	bne.s	.n
	addq.w	#1,d0
.n:	addq.w	#1,d2
	bra.s	.j
.f:	rts

; d5.w = situation : its aggressiveness (0x3fcda).
a_mood:	movem.l	d2-d3,-(sp)
	move.w	O_SKILL(a5,d7.w*2),d1
	ext.l	d1
	move.b	$8e70(a5,d1.l),d2
	move.l	d1,-(sp)
	NERVE	i,d3
	move.l	(sp)+,d1
	move.w	d5,d0
	addq.w	#1,d0
	cmp.w	#9,d0
	bhi.s	.h
	move.b	.kind(pc,d0.w),d0
	beq.s	.h
	subq.b	#1,d0
	beq.s	.calm
	subq.b	#1,d0
	beq.s	.up
	subq.b	#1,d0
	beq.s	.down
	subq.b	#1,d0
	beq.s	.up2
	ext.w	d3			; target dying : half
	bpl.s	.hf
	addq.w	#1,d3
.hf:	asr.w	#1,d3
	bra.s	.h
.kind:	dc.b	1,0,0,1,2,2,3,4,2,5
.calm:	sub.b	$8e76(a5,d1.l),d3
	bra.s	.h
.up2:	add.b	d2,d3
.up:	add.b	d2,d3
	bra.s	.h
.down:	sub.b	d2,d3
.h:	move.w	d7,d1
	bsr	a_health
	ext.w	d2
	ext.w	d3
	cmp.w	#40,d0
	blt.s	.weak
	cmp.w	#75,d0
	blt.s	.hurt
	moveq	#7,d1
	bra.s	.min
.weak:	add.w	d2,d3
	add.w	d2,d3
	ext.w	d3
	bra.s	.s
.hurt:	add.w	d2,d3
	moveq	#28,d1
.min:	cmp.w	d1,d3
	ble.s	.s
	move.w	d1,d3
.s:	ext.w	d3			; (a byte)
	cmp.w	#6,d5
	bne.s	.z
	cmp.w	#30,d3
	blt.s	.z
	moveq	#29,d3
.z:	tst.w	d3
	bpl.s	.e
	moveq	#0,d3
.e:	NERVE	d3,i
	movem.l	(sp)+,d2-d3
	rts

; d1.w = target -> d0.w = situation : 0 ordinary, 1 slow target, 2 far, 3 on its tail, 4 face to face, 5 behind the target,
; 6 missile, 7 hurt, 8 target dying.
a_what:	move.w	d1,-(sp)
	bsr	a_look
	move.w	(sp)+,d1
	ext.l	d1
	moveq	#8,d0
	cmp.w	#9,O_STATE(a5,d1.l*2)
	beq	.f
	moveq	#2,d0
	cmp.w	#8000,G_RANGE(a5)
	bgt	.f
	moveq	#5,d0
	cmp.w	#55,G_AHEAD(a5)
	ble.s	.a
	cmp.w	#-55,G_SEEN_FROM(a5)
	blt	.f
.a:	cmp.w	#75,G_AHEAD(a5)
	ble.s	.b
	cmp.w	#75,G_SEEN_FROM(a5)
	ble.s	.b
	cmp.w	#5000,G_RANGE(a5)
	bge.s	.b
	moveq	#4,d0
	tst.b	A_BUSY(a5,d7.w)
	ble.s	.f
	tst.w	O_HULL(a5,d7.w*2)
	ble.s	.f
	moveq	#7,d0
	rts
.b:	bsr	a_missile_after
	beq.s	.c
	moveq	#6,d0
	rts
.c:	moveq	#7,d0
	tst.b	A_BUSY(a5,d7.w)
	bgt.s	.f
	cmp.w	#-70,G_AHEAD(a5)
	bge.s	.d
	cmp.w	#90,G_SEEN_FROM(a5)
	ble.s	.d
	cmp.w	#4000,G_RANGE(a5)
	bge.s	.d
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.c3
	bsr	w_difficulty
	cmp.w	#30,d0
	ble.s	.zero
.c3:	moveq	#3,d0
	rts
.d:	moveq	#1,d0
	cmp.l	#$1400,O_SETPOINT(a5,d1.l*4)
	blt.s	.f
.zero:	moveq	#0,d0
.f:	rts

; Situation, aggressiveness, manoeuvre (0x3fdc0).
a_assess:
	movem.l	d2-d5,-(sp)
	NERVE	i,d3			; before
	moveq	#0,d4			; nobody
	TARGET	d1
	bsr	a_gone
	bne.s	.alone
	bsr	a_what
	bra.s	.s
.alone:	bsr	a_missile_after
	beq.s	.al1
	moveq	#6,d0
	bra.s	.s
.al1:	moveq	#7,d0
	tst.b	A_BUSY(a5,d7.w)
	bgt.s	.s
	moveq	#-1,d0
	moveq	#1,d4
.s:	move.w	d0,d5
	bsr	a_mood
	cmp.w	#-1,d5
	beq.s	.none
	bsr	a_decide
	bra.s	.wing
.none:	tst.w	d4
	beq.s	.wing
	move.w	#16000,d0
	bsr	a_any_foe
	beq.s	.quiet
	bsr	a_new_target
	bra.s	.wing
.quiet:	moveq	#-1,d0
	bsr	a_mode
.wing:	cmp.w	G_WINGMAN(a5),d7
	bne.s	.f
	cmp.w	#12,O_TYPE(a5)
	bne.s	.f
	cmp.b	#-1,$6e96(a5,d7.w)
	bne.s	.f
	cmp.b	#15,d3			; what the wingman says
	bge.s	.w1
	NERVE	i,d0
	cmp.b	#15,d0
	blt.s	.w1
	moveq	#3,d0
	bsr	w_rnd
	beq.s	.help
.w1:	moveq	#0,d1
	bsr	a_health
	move.w	d0,d2
	move.w	#1000,d0
	bsr	a_rand
	cmp.w	#4,d0
	bge.s	.f
	cmp.w	#35,d2
	bge.s	.f
	move.w	d7,d1
	bsr	a_health
	cmp.w	d2,d0
	ble.s	.help
	moveq	#10,d1
	bra.s	.say
.help:	moveq	#4,d1
.say:	move.w	d7,d0
	bsr	w_radio
.f:	move.w	d5,A_SITUATION(a5,d7.w*2)
	movem.l	(sp)+,d2-d5
	rts

; One step of its manoeuvre (0x42c9a).
a_execute:
	movem.l	W_REGS,-(sp)
	TARGET	d6
	cmp.w	#6,A_SITUATION(a5,d7.w*2)
	bne.s	.a
	moveq	#20,d0			; a decoy
	bsr	a_has
	bmi.s	.a
	move.w	d7,d1
	bsr	w_fire
.a:	move.w	#1,$7c68(a5)
	move.w	A_MAN(a5,d7.w*2),d5
	move.w	d5,d0
	ext.l	d0
	bpl.s	.a1			; none, or a number read outside the table of styles : in front ; its words in the PC's order
	lea	.words(pc),a0
.a2:	move.b	(a0)+,d1
	beq.s	.a1
	cmp.b	d1,d0
	blt.s	.a1
	cmp.b	(a0)+,d0
	bge.s	.a2
	eor.b	#1,d0
.a1:	move.b	$8e80(a5,d0.l),A_STAY(a5)
	moveq	#4,d0
	tst.w	G_SEEN_FROM(a5)
	blt.s	.b
	moveq	#6,d0
.b:	muls.w	O_RADIUS(a5,d7.w*2),d0
	move.w	d6,d1
	ext.l	d1
	add.w	O_RADIUS(a5,d1.l*2),d0
	move.w	d0,A_MARGIN(a5)
	bsr	a_gone
	beq.s	.go
	cmp.w	#2,d5			; no target any more : these go on
	beq.s	.go
	cmp.w	#25,d5
	beq.s	.go
	cmp.w	#42,d5
	bne.s	.end
.go:	cmp.w	#50,d5
	bhs.s	.end
	move.w	d5,-(sp)
	lea	.table(pc),a0
	move.l	(a0,d5.w*4),a0
	jsr	(a0)
	move.w	(sp)+,d5
	bra.s	.stay
.end:	bsr	a_done
.stay:	cmp.w	A_MAN(a5,d7.w*2),d5
	bne.s	.f
	moveq	#100,d0
	bsr	w_rnd
	move.b	A_STAY(a5),d1
	ext.w	d1
	cmp.w	d1,d0
	bge.s	.f
	bsr	a_done
.f:	movem.l	(sp)+,W_REGS
	rts
.words:	dc.b	$8e12-$8e80,$8e16-$8e80,$8e2a-$8e80,$8e3e-$8e80,$8e66-$8e80,$8e70-$8e80,$8e7c-$8e80,0	; (the last one : to the end : 0)
	dc.b	0,0
.table:	dc.l	a_m_nothing,a_m_nothing,a_m_tail,a_m_attack,a_m_attack,a_m_attack,a_m_missile_run,a_m_shake	; 0
	dc.l	a_m_loop,a_m_drift,a_m_shadow,a_m_turn_drift,a_m_break,a_m_zigzag,a_m_roll,a_m_about		; 8
	dc.l	a_m_hook,a_m_left,a_m_wait,a_m_dash,a_m_shake,a_m_flee,a_m_attack,a_m_right			; 16
	dc.l	a_m_weave,a_m_swing,a_m_chase,a_m_attack,a_m_attack,a_m_pass,a_m_face,a_m_corkscrew		; 24
	dc.l	a_m_missile_behind,a_m_long_burn,a_m_weave_high,a_m_attack,a_m_charge,a_m_keep_off,a_m_snake,a_m_flank	; 32
	dc.l	a_m_attack,a_m_jink,a_m_ram,a_m_attack,a_m_brave,a_m_close_in,a_m_panic,a_m_vanish		; 40
	dc.l	a_m_face,a_done											; 48

; --- the manoeuvres : d6.w = target -------------------------------------------------------------------
a_m_nothing:
	rts
a_turn_at_target:
	move.w	d6,d1
	bra	a_turn_at
; On the target, shooting (0x4248b).
a_m_chase:
	bsr	a_ready
	beq.s	.a
	bsr.s	a_turn_at_target
.a:	move.w	O_RADIUS(a5,d7.w*2),d0
	mulu.w	#6,d0
	move.w	d6,d1
	ext.l	d1
	add.w	O_RADIUS(a5,d1.l*2),d0
	move.w	d0,d3
	cmp.w	G_RANGE(a5),d0		; to that distance, then its speed (0x41a93)
	beq.s	.same
	bgt.s	.stop
	bsr	a_full
	add.w	d3,d3
	cmp.w	G_RANGE(a5),d3
	bge.s	.s
	moveq	#2,d0
	bsr	a_burn
	bra.s	.s
.stop:	bsr	a_stop
	bra.s	.s
.same:	TARGET	d1
	bsr	a_speed_of
.s:	bra	a_shoot
; Behind the target (over it when they are face to face), then the chase (0x424d5).
a_m_attack:
	move.w	d6,d1
	bsr	a_gone
	bne	a_done
	move.w	O_RADIUS(a5,d6.w*2),d0
	add.w	#2000,d0
	cmp.w	G_RANGE(a5),d0
	ble.s	.a
	cmp.w	#-50,G_SEEN_FROM(a5)
	blt.s	a_m_chase
.a:	bsr	a_full
	cmp.w	#3000,G_RANGE(a5)
	ble.s	.b
	cmp.w	#75,G_AHEAD(a5)
	ble.s	.b
	moveq	#3,d0
	bsr	a_burn
.b:	bsr	a_ready
	beq.s	.f
	move.w	d6,d1
	cmp.w	#80,G_SEEN_FROM(a5)
	bgt	a_above
	bra	a_behind
.f:	rts
; Half a loop, twice (0x41c7a).
a_m_loop:
	bsr	a_cruise
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.a
	subq.b	#1,d0
	beq.s	.b
	subq.b	#1,d0
	beq.s	.a
	subq.b	#1,d0
	bne	a_done
	bsr	a_turned
	bne	a_done
	rts
.a:	move.w	#180,O_AIMED_P(a5,d7.w*2)
	bra	a_stage
.b:	bsr	a_turned
	beq.s	.c
	bsr	a_stage
.c:	bra	a_cruise
a_skid:	move.w	#10,O_TIMER(a5,d7.w*2)	; stops dead, 10 steps (0x2f9bf)
	moveq	#3,d0
	bra	a_state
; (0x41cf9)
a_m_drift:
	move.b	A_STAGE(a5,d7.w),d3
	beq.s	.a
	subq.b	#1,d3
	beq.s	.w
	subq.b	#1,d3
	beq.s	.b
	subq.b	#1,d3
	bne.s	.n
	bsr	a_count
	cmp.w	#3,d0
	ble.s	.f
	bsr	a_done
	bra.s	.n
.w:	bsr	a_count
	cmp.w	#3,d0
	ble.s	.f
	clr.w	A_COUNT(a5,d7.w*2)
	bra.s	.n
.a:	moveq	#5,d0
	bsr	a_state
	bra.s	.n
.b:	bsr.s	a_skid
.n:	bra	a_stage
.f:	rts
; Ahead of the target at its speed, a drift turned towards it, shooting (0x41d92).
a_m_shadow:
	move.b	A_STAGE(a5,d7.w),d0
	ext.w	d0
	cmp.w	#10,d0
	bhi	a_stage
	add.w	d0,d0
	move.w	.t(pc,d0.w),d0
	jmp	.t(pc,d0.w)
.t:	dc.w	.s0-.t,.s1-.t,.n-.t,.s3-.t,.s4-.t,.s5-.t,.s6-.t,.s7-.t,.s8-.t,.s6-.t,.s10-.t
.s0:	bsr	a_count
	cmp.w	#4,d0
	bge.s	.s01
	move.w	d6,d1
	bsr	a_speed_of
	link	a6,#-12
	lea	-12(a6),a2
	SVEC	O_FRONT,d6,a0
	lea	O_POS-O_FRONT(a0),a1
	move.w	G_RANGE(a5),d1
	add.w	d1,d1
	ext.l	d1			; (a factor in 24.8, as it is)
	move.l	d1,d0
	bsr	v_times
	move.l	a2,a0
	bsr	v_add
	bsr	a_turn_to
	unlk	a6
	rts
.s01:	clr.w	A_COUNT(a5,d7.w*2)
	bra.s	.n
.s1:	bsr	a_steady
	bra.s	.n
.s3:	move.l	O_SETPOINT(a5,d7.w*4),d0
	sub.l	O_SETPOINT(a5,d6.w*4),d0
	bpl.s	.s31
	neg.l	d0
.s31:	cmp.l	#$200,d0
	bge.s	.n
	move.w	d6,d1
	bra	a_speed_of
.s4:	moveq	#5,d0
	bsr	a_state
	bra.s	.n
.s5:	bsr	a_steady
	bsr	a_turn_at_target
	bra.s	.n
.s6:	bsr	a_turned
	bne.s	.n
	rts
.s7:	cmp.w	#85,G_AHEAD(a5)
	ble.s	.s71
	bsr	a_shoot
.s71:	bsr	a_count
	cmp.w	#5,d0
	bgt.s	.n
	rts
.s8:	moveq	#35,d0
	bsr	a_some_turn
.n:	bra	a_stage
.s10:	moveq	#-1,d0
	bsr	a_state
	moveq	#14,d0
	bsr	a_man
	bra.s	.n
; (0x41f30)
a_m_turn_drift:
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	subq.b	#1,d0
	beq.s	.s2
	subq.b	#1,d0
	bne.s	.n
	bsr	a_turned
	beq.s	.n
	bsr	a_done
.n:	bra	a_stage
.s0:	moveq	#90,d0
	bsr	a_some_turn
	bra.s	.n
.s1:	bsr	a_count
	cmp.w	#2,d0
	bgt.s	.n
	rts
.s2:	cmp.w	#80,G_SEEN_FROM(a5)
	bgt	a_done
	moveq	#5,d0
	bsr	a_state
	bsr	a_turn_at_target
	bra.s	.n
; d0.w = n -> d0.w = -n, n or 3 n.
a_one_way:
	move.w	d0,-(sp)
	moveq	#2,d0
	bsr	w_rnd
	add.w	d0,d0
	subq.w	#1,d0
	muls.w	(sp)+,d0
	rts
; (0x41fd0)
a_m_break:
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	bsr	a_turned
	bne	a_done
	rts
.s0:	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
.s1:	moveq	#90,d0
	bsr.s	a_one_way
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	bra	a_stage
; (0x4202c)
a_m_dash:
	tst.b	A_STAGE(a5,d7.w)
	beq.s	.s0
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	beq	a_done
	rts
.s0:	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
; Across the way of the missile, then flat out (0x42062).
a_m_shake:
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	subq.b	#1,d0
	bne.s	.f
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	beq	a_done
.f:	rts
.s0:	bsr	a_missile_after		; (0 : also a missile that would be the object 0 : never)
	beq.s	.none
	SVEC	O_POS,d0,a0
	bsr	a_beside
	bra	a_stage
.none:	moveq	#90,d0
	bsr	a_some_turn
	bra	a_stage
.s1:	bsr	a_turned
	beq	a_full
	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
; Flat out, turns at random (0x41b6b).
a_m_zigzag:
	bsr	a_count
	cmp.w	#20,d0
	bgt	a_done
	moveq	#20,d0
	bsr	a_burn
	bsr	a_ready
	beq.s	.f
	moveq	#2,d0
	bsr	w_rnd
	move.w	d0,d3
	moveq	#6,d0
	cmp.w	#2,d3
	blo.s	.a
	moveq	#10,d0
.a:	bsr	a_random_sign
	mulu.w	#5,d0
	tst.w	d3
	beq.s	.y
	subq.w	#1,d3
	beq.s	.p
	move.w	d0,O_AIMED_R(a5,d7.w*2)
.f:	rts
.y:	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	rts
.p:	move.w	d0,O_AIMED_P(a5,d7.w*2)
	rts
a_random_sign:				; d0.w = n -> d0.w = -n to n
	movem.l	d2-d4,-(sp)
	bsr	random_sign
	movem.l	(sp)+,d2-d4
	rts
; (0x42106)
a_m_roll:
	tst.b	A_STAGE(a5,d7.w)
	beq.s	.s0
	tst.w	O_AIMED_R(a5,d7.w*2)
	beq	a_done
	bra	a_full
.s0:	bsr	a_stage
	move.w	#180,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_R(a5,d7.w*2)
	rts
; About turn (0x42153).
a_m_about:
	bsr	a_full
	tst.b	A_STAGE(a5,d7.w)
	beq.s	.s0
	bsr	a_turned
	bne	a_done
	rts
.s0:	move.w	#180,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	bra	a_stage
; Turns flat out, stops dead, turns again, goes (0x421a3).
a_m_hook:
	move.b	A_STAGE(a5,d7.w),d3
	beq.s	.s0
	subq.b	#1,d3
	beq.s	.s1
	subq.b	#1,d3
	beq.s	.s2
	subq.b	#1,d3
	beq.s	.s3
	subq.b	#1,d3
	beq.s	.s4
	subq.b	#1,d3
	beq.s	.s5
	bsr	a_may_burn
	beq.s	.n
	bsr	a_done
.n:	bra	a_stage
.s0:	moveq	#120,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	moveq	#5,d0
.go:	bsr	a_burn
	bra.s	.n
.s5:	moveq	#10,d0
	bra.s	.go
.s1:	bsr	a_full
.s4:	bsr	a_turned
	bne.s	.n
	rts
.s2:	bsr	a_skid
	moveq	#45,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	bra.s	.n
.s3:	move.w	d7,d0
	bsr	a_speed
	move.w	d0,d3
	bsr	a_rec
	cmp.w	$2c(a0),d3
	ble.s	.n
	rts
; From far : flat out towards a point on the left of the target (0x42284).
a_m_flank:
	move.w	d6,d1
	bsr	a_gone
	bne	a_done
	link	a6,#-12
	SVEC	O_POS,d6,a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a2
	lea	O_RIGHT-O_POS(a0),a1
	move.w	O_RADIUS(a5,d6.w*2),d0
	add.w	#1000,d0
	neg.w	d0
	bsr	a_shift
	move.l	a2,a0
	bsr	a_turn_to
	unlk	a6
	moveq	#10,d0
	bsr	a_burn
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	beq	a_done
	cmp.w	#8000,G_RANGE(a5)
	blt	a_done
	rts
; (0x4231a, 0x4237a)
a_m_left:
	moveq	#90,d3
	bra.s	a_side
a_m_right:
	moveq	#-90,d3
a_side:	bsr	a_full
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	bne.s	.a
	moveq	#10,d0
	bsr	a_burn
	bsr	a_stage
.a:	bsr	a_turned
	beq.s	.f
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	beq	a_done
.f:	rts
.s0:	move.w	d3,O_AIMED_Y(a5,d7.w*2)
	bra	a_stage
; Drifts, nose up and down (0x423da).
a_m_swing:
	move.b	A_STAGE(a5,d7.w),d3
	bne.s	.a
	moveq	#5,d0
	bsr	a_state
	bra	a_stage
.a:	moveq	#15,d0
	cmp.b	#1,d3
	beq.s	.b
	moveq	#-30,d0
.b:	move.w	d0,O_AIMED_P(a5,d7.w*2)
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#50,d0
	bge.s	.f
	cmp.b	#1,d3
	beq	a_stage
	bsr	a_count
	cmp.w	#10,d0
	bge	a_done
	move.b	#1,A_STAGE(a5,d7.w)
.f:	rts
; Cloaks, then attacks (0x42563).
a_m_vanish:
	tst.w	A_CLOAK_WAIT(a5,d7.w*2)
	bne	a_m_attack
	tst.w	A_CLOAK(a5,d7.w*2)
	bne	a_m_attack
	bsr	a_done
	move.w	#1,A_CLOAK(a5,d7.w*2)	; (0x41a24)
	move.w	d7,d0
	bsr	w_speed_limit
	clr.w	$70d0(a5,d7.w*2)
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.f
	SOUND	$2c,d7,9
.f:	rts
a_uncloak:				; (0x41a75)
	clr.w	A_CLOAK(a5,d7.w*2)
	move.w	#40,A_CLOAK_WAIT(a5,d7.w*2)
	rts
; Roll and turn, flat out (0x425b2).
a_m_panic:
	tst.b	A_STAGE(a5,d7.w)
	beq.s	.s0
	bsr	a_full
	bsr	a_turned
	beq.s	.f
	clr.w	A_AFRAID(a5,d7.w*2)
	bra	a_done
.s0:	move.w	#180,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_R(a5,d7.w*2)
	moveq	#60,d0
	bsr	a_one_way
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	bsr	a_full
	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
.f:	rts
; (0x42635)
a_m_missile_run:
	bsr	a_full
	bsr	a_ready
	beq.s	.a
	bsr	a_turn_at_target
.a:	cmp.w	#75,G_AHEAD(a5)
	ble.s	.f
	cmp.w	#6000,G_RANGE(a5)
	bge.s	.f
	move.w	d7,d0
	bsr	w_fire_missile
	bra	a_done
.f:	rts
; (0x4267b)
a_m_jink:
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	beq	a_done
	cmp.w	#95,G_AHEAD(a5)
	ble.s	.f
	moveq	#10,d0
	bra	a_some_turn
.s0:	moveq	#10,d0
	bsr	a_some_turn
	bra	a_stage
.s1:	bsr	a_ready
	beq	a_full
	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
.f:	rts
; Straight at the target (0x426f6).
a_m_pass:
	bsr	a_turn_at_target
	cmp.w	#$33,O_W641E(a5,d7.w*2)
	bne.s	.a
	cmp.w	#2,A_ORDER(a5,d7.w*2)
	beq.s	.b
	cmp.w	#13,O_TYPE(a5,d6.w*2)
	blt.s	.a
.b:	cmp.w	#3000,G_RANGE(a5)
	blt.s	.c
	bsr	a_cruise
	bra.s	.a
.c:	bsr	a_stop
.a:	cmp.w	#5000,G_RANGE(a5)
	ble.s	.d
	moveq	#10,d0
	bsr	a_burn
.d:	bsr	a_shoot
	bra	a_done
; (0x42766)
a_m_face:
	cmp.w	#80,G_SEEN_FROM(a5)
	blt.s	a_m_pass
	bra	a_m_attack
; (0x4278d)
a_m_charge:
	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	subq.b	#1,d0
	beq.s	.s2
	subq.b	#1,d0
	bne.s	.f
	bsr	a_turned
	beq.s	.f
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	bne	a_done
.f:	rts
.s0:	bsr	a_turn_at_target
	bra	a_stage
.s1:	bsr	a_ready
	beq.s	.f
	moveq	#10,d0
	bsr	a_burn
	bra	a_stage
.s2:	bsr	a_m_pass
	bra	a_stage
; (0x42811)
a_m_wait:
	bsr	a_ready
	beq.s	.a
	bsr	a_turn_at_target
.a:	cmp.w	#3000,G_RANGE(a5)
	bgt.s	.b
	bsr	a_stop
	bra	a_shoot
.b:	bsr	a_cruise
	bra	a_shoot
; Rolls while its guns load (0x42855).
a_m_corkscrew:
	tst.w	O_SPIN(a5,d7.w*2)
	ble	a_m_pass
	move.w	#45,O_AIMED_R(a5,d7.w*2)
	rts
; (0x42881)
a_m_missile_behind:
	bsr	a_missile_after
	beq	a_done
	move.w	A_NEAREST(a5),d1
	bsr	a_look
	move.w	G_AHEAD(a5),d0
	bmi.s	.hook
	cmp.w	#80,d0
	blt.s	.break
	move.w	A_NEAREST(a5),d1
	bsr	a_turn_at
	cmp.w	#8000,G_RANGE(a5)
	bge.s	.f
	TARGET	d6
	bra	a_shoot
.hook:	moveq	#16,d0
	bsr	a_man
	bra	a_m_hook
.break:	moveq	#12,d0
	bsr	a_man
	bra	a_m_break
.f:	rts
; (0x4290d)
a_m_long_burn:
	bsr	a_turn_at_target
	move.w	#160,d0
	bra	a_burn
; (0x4292c)
a_m_keep_off:
	cmp.w	#2000,G_RANGE(a5)
	bgt	a_done
	cmp.w	#700,G_RANGE(a5)
	bge.s	.a
	bsr	a_may_burn
	beq.s	.a
	moveq	#10,d0
	bsr	a_burn
	bra.s	.b
.a:	bsr	a_full
.b:	tst.w	G_AHEAD(a5)
	ble.s	.f
	bsr	a_ready
	beq.s	.f
	move.w	d6,d1
	moveq	#20,d0
	cmp.w	G_AHEAD(a5),d0
	ble	a_escape
	move.w	G_AHEAD(a5),d0
	bra	a_escape
.f:	rts
; (0x42a6f, 0x42a83 : 0x4299b)
a_m_weave:
	moveq	#0,d3
	bra.s	a_weave
a_m_weave_high:
	moveq	#35,d3
a_weave:
	moveq	#1,d2
	move.b	A_STAGE(a5,d7.w),d0
	ext.w	d0
	bmi.s	.e
	ext.l	d0
	divu.w	#3,d0
	move.w	d0,d4
	swap	d0
	tst.w	d0
	beq.s	.turn
	subq.w	#1,d0
	beq.s	.wait
	bsr	a_count
	cmp.w	#2,d0
	bge.s	.e
	moveq	#0,d2
	bra.s	.e
.wait:	bsr	a_turned
	move.w	d0,d2
	clr.w	A_COUNT(a5,d7.w*2)
	bra.s	.e
.turn:	moveq	#10,d0
	bsr	a_burn
	moveq	#-60,d0
	btst	#0,d4
	beq.s	.t1
	neg.w	d0
	neg.w	d3
.t1:	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	move.w	d3,O_AIMED_P(a5,d7.w*2)
.e:	cmp.b	#12,A_STAGE(a5,d7.w)
	blt.s	.g
	cmp.w	#-1,O_STATE(a5,d7.w*2)
	bne.s	.g
	bsr	a_turned
	beq.s	.g
	bsr	a_done
.g:	tst.w	d2
	bne	a_stage
	rts
; (0x42a97)
a_m_snake:
	bsr	a_full
	bsr	a_turned
	beq.s	.e
	subq.w	#1,A_COUNT(a5,d7.w*2)
	bgt.s	.e
	move.b	A_STAGE(a5,d7.w),d0
	bmi.s	.n
	btst	#0,d0
	bne.s	.roll
	moveq	#-20,d1
	btst	#1,d0
	beq.s	.y
	neg.w	d1
.y:	move.w	d1,O_AIMED_Y(a5,d7.w*2)
	bra.s	.n
.roll:	move.w	#20,O_AIMED_R(a5,d7.w*2)
.n:	move.w	#4,A_COUNT(a5,d7.w*2)
	bsr	a_stage
.e:	cmp.b	#8,A_STAGE(a5,d7.w)
	bgt	a_done
	rts
; Away from the target (0x42b21).
a_m_tail:
	tst.b	A_STAGE(a5,d7.w)
	bne.s	.a
	moveq	#10,d0
	cmp.w	#80,G_AHEAD(a5)
	ble.s	.s0
	moveq	#40,d0
.s0:	move.w	d6,d1
	bsr	a_escape
	bra	a_stage
.a:	move.w	d6,d1
	ext.l	d1
	move.w	O_RADIUS(a5,d1.l*2),d0
	mulu.w	#3,d0
	cmp.w	G_RANGE(a5),d0
	bge.s	.b
	moveq	#8,d0
	bsr	a_some_turn
	bra	a_done
.b:	bsr	a_turned
	beq.s	.c
	cmp.w	#80,G_AHEAD(a5)
	ble.s	.b1
	moveq	#40,d0
	move.w	d6,d1
	bsr	a_escape
	bra.s	.c
.b1:	cmp.w	#-65,G_AHEAD(a5)
	blt.s	.b2
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#4,d0
	bge.s	.c
.b2:	moveq	#16,d0
	bsr	a_some_turn
.c:	move.w	G_RANGE(a5),d0
	cmp.w	A_MARGIN(a5),d0
	ble.s	.d
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#10,d0
	bge	a_full
.d:	bsr	a_may_burn
	beq	a_full
	moveq	#10,d0
	bra	a_burn
; Rolls towards the place of the target (0x41b17).
a_m_ram:
	bsr	a_ready
	beq.s	.f
	bsr	a_turn_at_target
	move.w	#360,O_AIMED_R(a5,d7.w*2)
.f:	rts
; (0x42bf5)
a_m_brave:
	moveq	#0,d0
	NERVE	d0,i
	bra	a_done
; Near a big ship of its side : it stays ; else the order of flight (0x40900).
a_m_flee:
	move.w	#10000,d0
	bsr	a_any_foe
	beq.s	.go
	moveq	#10-1,d1
.k:	cmp.w	#13,O_TYPE(a5,d1.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.n
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	a_m_brave
.n:	dbra	d1,.k
.go:	moveq	#5,d0
	bsr	a_order
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.f
	or.b	#4,$cc89(a5)
	moveq	#11,d1
	move.w	d7,d0
	bra	w_radio
.f:	rts
; (0x42c42)
a_m_close_in:
	move.w	d6,d1
	bsr	a_gone
	bne	a_done
	bsr	a_full
	bsr	a_turn_at_target
	cmp.w	#80,G_AHEAD(a5)
	ble.s	.f
	moveq	#10,d0
	bra	a_burn
.f:	rts

; --- shooting of the fighters -------------------------------------------------------------------------
; d6.w = j : i shoots at it if it faces it : guns by kind, a missile now and then (0x2e854).
a_shoot:
	movem.l	W_REGS,-(sp)
	tst.w	A_NO_FIRE(a5,d7.w*2)
	bgt	.f
	moveq	#0,d2			; its shots in flight (0x2ba20)
	moveq	#70-1,d1
.s:	cmp.w	#8,O_TYPE(a5,d1.w*2)
	bne.s	.s1
	cmp.b	O_OWNER(a5,d1.w),d7
	bne.s	.s1
	addq.w	#1,d2
.s1:	dbra	d1,.s
	cmp.w	G_NERVES(a5),d2
	bgt	.f
	ext.l	d6
	move.w	O_SPIN(a5,d7.w*2),d3	; > 0 : its guns load
	moveq	#0,d5			; d5 : a missile
	moveq	#19,d0
	bsr	w_rnd
	bne.s	.m
	move.w	#7000,d0
	bsr	w_rnd
	cmp.w	G_RANGE(a5),d0
	ble.s	.m
	moveq	#1,d5
	cmp.w	#13,O_TYPE(a5,d6.l*2)
	blt.s	.m1
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.m1
	moveq	#100,d0
	bsr	w_rnd3
	cmp.w	#10,d0
	ble.s	.m1
	moveq	#0,d5
	bra.s	.m
.m1:	moveq	#10-1,d1		; one is already on its way (0x2e793)
.m2:	cmp.b	O_OWNER(a5,d1.w),d7
	bne.s	.m3
	cmp.w	#11,O_TYPE(a5,d1.w*2)
	bne.s	.m3
	cmp.w	#-1,d6
	beq.s	.m4
	cmp.b	O_TARGET(a5,d1.w),d6
	beq.s	.m4
.m3:	dbra	d1,.m2
	bra.s	.m
.m4:	moveq	#0,d5
.m:	tst.w	$7c68(a5)
	bne.s	.m5
	moveq	#0,d5
.m5:	move.w	d7,d0
	bsr	w_slots
	move.l	a0,a3			; a3 = weapons, a2 = this one
	move.l	a0,a2
	moveq	#0,d4
.l:	move.b	(a3),d0
	ext.w	d0
	cmp.w	d0,d4
	bge	.f
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	move.l	a0,a4
	move.w	$2a(a4),d2		; its reach
	muls.w	$24(a4),d2
	move.w	$14(a4),d0
	cmp.w	#8,d0
	beq.s	.gun
	cmp.w	#11,d0
	bne	.n
	tst.w	d5
	beq	.n
	cmp.w	G_RANGE(a5),d2
	ble	.n
	bsr	a_worth
	beq	.n
	cmp.w	#1,A_CLOAK(a5,d7.w*2)
	bne.s	.g0
	bsr	a_uncloak
.g0:	move.w	d4,d0
	move.w	d7,d1
	bsr	w_fire
	moveq	#0,d5
	bra	.n
.gun:	move.w	d6,d1
	bsr	a_passes
	beq	.off
	tst.w	d3
	bgt	.off
	cmp.w	G_RANGE(a5),d2
	ble	.off
	move.w	S_KIND(a2),d0
	subq.w	#7,d0
	cmp.w	#13-7,d0
	bhi	.off
	move.b	.at(pc,d0.w),d0
	ext.w	d0
	cmp.w	G_AHEAD(a5),d0
	bge.s	.off
	clr.b	S_OFF(a2)
	move.w	d4,d0
	move.w	d7,d1
	bsr	w_fire
	move.w	d0,d2
	cmp.w	#1,A_CLOAK(a5,d7.w*2)
	bne.s	.g1
	bsr	a_uncloak
.g1:	cmp.w	#12,S_KIND(a2)
	bne.s	.n
	bsr.s	.towards
	bra.s	.n
.at:	dc.b	70,80,85,80,127,10,55,0
.off:	move.b	#1,S_OFF(a2)
.n:	lea	10(a2),a2
	addq.w	#1,d4
	bra	.l
.f:	movem.l	(sp)+,W_REGS
	rts
; d2.w = shot of a turret (-1 : none : the original writes then in front of its table, at the place of the object 69) : it goes
; to the target (0x2e7db).
.towards:
	move.l	a2,-(sp)
	lea	-24(sp),sp
	SVEC	O_POS,d6,a0
	SVEC	O_POS,d2,a1
	move.l	sp,a2
	bsr	v_sub
	move.l	a2,a0
	move.w	d2,d0
	bsr	a_speed
	move.w	d0,-(sp)
	lea	2(sp),a0
	bsr	v_norm
	move.l	a0,a1
	SVEC	O_SPEED,d7,a0
	lea	14(sp),a2
	bsr	v_part
	move.l	a1,a0
	move.w	(sp)+,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a0,a2
	bsr	v_times
	lea	12(sp),a1
	SVEC	O_SPEED,d2,a2
	move.l	sp,a0
	bsr	v_add
	lea	24(sp),sp
	move.l	(sp)+,a2
	rts
; a2 = weapon, d6.w = j -> yes : this missile may go (second part of 0x2e854).
a_worth:
	move.w	S_KIND(a2),d0
	sub.w	#15,d0
	beq.s	.dumb
	subq.w	#1,d0
	beq.s	.heat
	subq.w	#1,d0
	beq.s	.pass
	subq.w	#1,d0
	beq.s	.rec
	subq.w	#1,d0
	bne	a_no
	cmp.w	#13,O_TYPE(a5,d6.l*2)	; torpedo
	blt	a_no
	cmp.w	#80,G_AHEAD(a5)
	ble	a_no
	bra	a_yes
.heat:	cmp.w	#-60,G_SEEN_FROM(a5)
	bge	a_no
.rec:	cmp.w	#40,G_AHEAD(a5)
	ble	a_no
.pass:	move.w	d6,d1
	bra	a_passes
.dumb:	cmp.w	#97,G_AHEAD(a5)
	ble	a_no
	bsr.s	.pass
	beq	a_no
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne	a_yes
	movem.w	d2-d4,-(sp)		; enemy : no friend in the way
	moveq	#1,d4
	move.w	G_RANGE(a5),d3
	moveq	#1,d2
.k:	cmp.w	#12,O_TYPE(a5,d2.w*2)
	bne.s	.k1
	cmp.w	#1,O_SIDE(a5,d2.w*2)
	bne.s	.k1
	move.w	d2,d1
	bsr	a_look
	cmp.w	#95,G_AHEAD(a5)
	ble.s	.k1
	cmp.w	G_RANGE(a5),d3
	ble.s	.k1
	moveq	#0,d4
	bra.s	.k2
.k1:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.k
.k2:	move.w	d6,d1
	bsr	a_look
	move.w	d4,d0
	movem.w	(sp)+,d2-d4
	ext.l	d0
	rts

; --- turrets of the big ships -------------------------------------------------------------------------
; d0.w = slot, a2 = vector : place of this weapon of i (0xefff).
a_mount:
	movem.l	d2/a2-a3,-(sp)
	mulu.w	#10,d0
	move.w	d0,d1
	move.w	d7,d0
	bsr	w_slots
	lea	S_AT(a0,d1.w),a3
	SVEC	O_POS,d7,a0
	move.l	a2,a1
	bsr	v_copy
	lea	O_RIGHT-O_POS(a0),a0
	bsr.s	a_along_axes
	movem.l	(sp)+,d2/a2-a3
	rts
; (a2) += words (a3)+ x axes a0 (right, top, front, AXIS bytes apart). Destroys d2, a3.
a_along_axes:
	moveq	#3-1,d1
.p:	move.w	(a3)+,d2
	ext.l	d2
	move.l	(a0),d0
	muls.l	d2,d0
	add.l	d0,(a2)
	move.l	4(a0),d0
	muls.l	d2,d0
	add.l	d0,4(a2)
	move.l	8(a0),d0
	muls.l	d2,d0
	add.l	d0,8(a2)
	lea	AXIS(a0),a0
	dbra	d1,.p
	rts
; d0.w = object s, a0 = point, d1.w = speed : it leaves for it (0x2e719).
a_shot_to:
	movem.l	d2-d3/a2,-(sp)
	move.w	d1,d3
	move.w	d0,d2
	SVEC	O_POS,d2,a1
	lea	O_SPEED-O_POS(a1),a2
	lea	-12(sp),sp
	exg	a2,d2
	move.l	sp,a2
	bsr	v_sub
	move.l	a2,a0
	move.l	d2,a2
	bsr	v_norm
	move.w	d3,d0
	ext.l	d0
	lsl.l	#8,d0
	bsr	v_times
	lea	12(sp),sp
	movem.l	(sp)+,d2-d3/a2
	rts
; d0.w = class -> d0.w = object for a shot of i, N = 1 : none (0x2bcee).
a_shot_slot:
	move.w	d2,-(sp)
	move.w	d0,d1
	bsr	w_free
	bpl.s	.a
	tst.w	d7
	bne.s	.no
	cmp.w	#7,d1
	blt.s	.no
	cmp.w	#11,d1
	bge.s	.no
	move.w	d1,-(sp)
	bsr	w_steal
	movem.w	(sp)+,d1
	bmi.s	.no
.a:	move.w	d7,d2
	bsr	w_appear
	bra.s	.f
.no:	moveq	#-1,d0
.f:	movem.w	(sp)+,d2
	tst.w	d0
	rts
; Shell of i, from the point a3, to its target, at the distance d4.w ; d3.w != 0 : against a torpedo ; else it may burst near the
; target at once (0x2ed61).
a_flak:	link	a6,#-24
	movem.l	d2-d6/a2-a4,-(sp)
	TARGET	d6
	moveq	#$24,d0
	bsr.s	a_shot_slot
	bmi	.f
	move.w	d0,d5
	lea	-12(a6),a2
	move.l	a2,a0
	bsr	v_zero
	tst.w	d3
	bne.s	.sure
	move.w	d4,d2
	asr.w	#3,d2
	cmp.w	#400,d2
	bge.s	.a
	move.w	#400,d2			; spread
.a:	move.w	d6,d0
	bsr	a_speed
	asl.w	#3,d0
	move.w	d0,d1
	bsr	.off
	bsr	.off
	bsr	.off
	lea	-12(a6),a2
.sure:	move.l	a2,a0
	SVEC	O_POS,d6,a1
	bsr	v_add
	moveq	#100,d0
	bsr	w_rnd
	tst.w	d3
	bne.s	.tor
	moveq	#8,d1
	tst.w	O_SPIN(a5,d7.w*2)
	bgt.s	.b
	moveq	#40,d1
.b:	cmp.w	d1,d0
	blt.s	.go
	ext.l	d6
	cmp.w	#$13,O_W641E(a5,d6.l*2)
	beq	.f
	move.l	a2,a0
	SVEC	O_POS,d5,a1
	bsr	v_copy
	move.w	$2048(a5),d0
	move.w	d5,d1
	bsr	w_blast
	bra.s	.f
.tor:	tst.w	O_SPIN(a5,d7.w*2)
	bgt.s	.f
	move.w	d4,d0			; where it will be
	ext.l	d0
	divs.w	#70,d0
	bpl.s	.t1
	moveq	#0,d0
.t1:	cmp.w	#20,d0
	ble.s	.t2
	moveq	#20,d0
.t2:	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,d1
	SVEC	O_SPEED,d6,a0
	lea	-24(a6),a2
	move.l	d1,d0
	bsr	v_times
	move.l	a2,a1
	lea	-12(a6),a0
	move.l	a0,a2
	bsr	v_add
.go:	move.l	a3,a0
	SVEC	O_POS,d5,a1
	bsr	v_copy
	bsr.s	.shell
	moveq	#10,d0
	bsr	a_rand
	addq.w	#7,d0
	move.w	d0,O_SPIN(a5,d7.w*2)
.f:	movem.l	(sp)+,d2-d6/a2-a4
	unlk	a6
	rts
.off:	move.w	d1,-(sp)		; d1.w = lead, d2.w = spread -> (a2)+ (0x2ed2f)
	move.w	d2,d0
	bsr	w_rnd
	add.w	(sp),d0
	cmp.w	#1000,d0
	ble.s	.o1
	move.w	#1000,d0
.o1:	move.w	d0,-(sp)
	moveq	#1,d0
	bsr	w_rnd
	bne.s	.o2
	neg.w	(sp)
.o2:	move.w	(sp)+,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,(a2)+
	move.w	(sp)+,d1
	rts
.shell:	move.w	d5,d0			; (0x2ec90)
	moveq	#12,d1
	move.w	d7,d2
	bsr	w_create
	move.w	d4,d0
	ext.l	d0
	move.w	$204a(a5),d2
	tst.w	d3
	beq.s	.s1
	move.w	#220,d2
	divs.w	d2,d0
	bra.s	.s3
.s1:	divs.w	d2,d0
	move.w	d0,-(sp)
	moveq	#8,d0
	bsr	w_rnd
	neg.w	d0
	add.w	(sp)+,d0
	subq.w	#5,d0
	cmp.w	#5,d0
	bge.s	.s2
	moveq	#5,d0
.s2:	cmp.w	#55,d0
	ble.s	.s3
	moveq	#55,d0
.s3:	move.w	d0,O_SPIN(a5,d5.w*2)
	lea	-12(a6),a0
	move.w	d5,d0
	move.w	d2,d1
	bra	a_shot_to

; Flak and turrets of the big ship i, against the torpedoes first (0x2efb5).
a_turrets:
	link	a6,#-12
	movem.l	W_REGS,-(sp)
	move.w	#10000,d5		; enemy fighters, torpedoes that aim at it (0x411f5) : GROUP, GROUP_D
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.r
	move.w	#5000,d5
.r:	moveq	#0,d4
	moveq	#0,d6
.j:	cmp.w	#11,O_TYPE(a5,d6.w*2)
	beq.s	.tor
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	bne.s	.n
	cmp.w	#9,O_STATE(a5,d6.w*2)
	beq.s	.n
	move.w	O_SIDE(a5,d6.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	bne.s	.in
	bra.s	.n
.tor:	cmp.w	#$13,O_W641E(a5,d6.w*2)
	bne.s	.n
	cmp.b	O_TARGET(a5,d6.w),d7
	bne.s	.n
.in:	move.w	d6,d1
	bsr	a_gap
	cmp.w	d5,d0
	bge.s	.n
	move.b	d6,A_GROUP(a5,d4.w)
	move.w	d0,A_GROUP_D(a5,d4.w*2)
	addq.w	#1,d4
.n:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.j
	st	A_GROUP(a5,d4.w)	; d4 = their number
	move.w	d7,d0
	bsr	w_slots
	move.l	a0,a4
	move.b	(a0),d3
	ext.w	d3			; d3 = weapons, d5 = those of the kind 12
	moveq	#0,d5
	move.w	d3,d0
	bpl.s	.c1
	moveq	#0,d0
	bra.s	.c1
.c:	cmp.w	#12,S_KIND(a0)
	bne.s	.c0
	addq.w	#1,d5
.c0:	lea	10(a0),a0
.c1:	dbra	d0,.c
	moveq	#-1,d2
.w:	addq.w	#1,d2
	move.b	(a4),d3			; (a missile fired : one weapon less)
	ext.w	d3
	cmp.w	d3,d2
	bge	.f
	move.w	d2,d0
	mulu.w	#10,d0
	move.w	S_KIND(a4,d0.w),d6
	cmp.w	#13,d6
	beq.s	.w
	cmp.w	#14,d6
	beq.s	.w
	move.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.mine
	cmp.w	#1,d0
	bne.s	.w
	move.w	#200,d0
	bsr	w_rnd3
	move.w	d0,-(sp)
	bsr	w_difficulty
	cmp.w	(sp)+,d0
	bls.s	.w
	bra.s	.at
.mine:	moveq	#2,d0
	bsr	w_rnd
	bne.s	.w
.at:	lea	-12(a6),a2
	move.w	d2,d0
	bsr	a_mount
	move.l	a2,a3
	cmp.w	#12,d6
	bne.s	.near
	movem.w	d3-d4,-(sp)
	moveq	#1,d4
.t:	tst.w	O_TYPE(a5,d4.w*2)
	beq.s	.t1
	cmp.w	#$13,O_W641E(a5,d4.w*2)
	bne.s	.t1
	cmp.b	O_TARGET(a5,d4.w),d7
	bne.s	.t1
	tst.w	O_SEEN(a5,d4.w*2)
	beq.s	.t1
	move.w	d5,d0
	lsl.w	#2,d0
	subq.w	#1,d0
	bsr	w_rnd
	bne.s	.t1
	move.b	d4,O_TARGET(a5,d7.w)
	clr.w	O_SPIN(a5,d7.w*2)
	move.w	d4,d1
	bsr	a_gap
	move.w	d4,-(sp)
	move.w	d0,d4
	moveq	#1,d3
	bsr	a_flak
	move.w	(sp)+,d4
.t1:	addq.w	#1,d4
	cmp.w	#10,d4
	blo.s	.t
	movem.w	(sp)+,d3-d4
.near:	tst.w	d4
	beq	.w
	bsr.s	a_turret
	bra	.w
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; Weapon d2.w of i, its kind d6.w, its place a3 ; d4.w ships near : one of them, seen by it (end of 0x2efb5).
a_turret:
	link	a6,#-36
	movem.l	d2-d6/a2-a4,-(sp)
	move.w	d4,d0
	subq.w	#1,d0
	move.w	d0,-2(a6)		; the last one
	bsr	w_rnd
	move.w	d0,d3
	move.w	d0,-4(a6)		; the first tried
	SVEC	O_POS,d7,a0		; from the centre to the weapon ... (the same at each turn)
	move.l	a3,a1
	lea	-16(a6),a2
	bsr	v_sub
.l:	move.b	A_GROUP(a5,d3.w),d4
	ext.w	d4
	SVEC	O_POS,d7,a0
	SVEC	O_POS,d4,a1
	lea	-28(a6),a2
	bsr	v_sub
	move.l	a2,a0			; cosine of the two (0xe053)
	bsr	v_norm
	move.l	-16(a6),-(sp)
	lea	-16(a6),a0
	movem.l	(a0),d0-d1/a1
	move.l	(sp)+,d0
	lea	-12(sp),sp
	movem.l	d0-d1/a1,(sp)
	move.l	sp,a0
	bsr	v_norm
	move.l	a2,a1
	bsr	v_dot
	lea	12(sp),sp
	muls.w	#100,d0
	ext.l	d0
	divs.w	#256,d0
	move.w	d0,d5
	cmp.w	#12,d6
	beq.s	.flak
	cmp.w	#12,O_TYPE(a5,d4.w*2)
	blt.s	.flak
	cmp.w	#60,d5
	ble.s	.f
	bsr	w_difficulty
	neg.w	d0
	add.w	#200,d0
	bsr	w_rnd
	bne.s	.f
	moveq	#10-1,d1		; one missile at a time (0x2ef84)
.m:	cmp.w	#11,O_TYPE(a5,d1.w*2)
	bne.s	.m1
	cmp.b	O_OWNER(a5,d1.w),d7
	beq.s	.f
.m1:	dbra	d1,.m
	cmp.w	#19,d6
	bne.s	.go
	cmp.w	#13,O_TYPE(a5,d4.w*2)
	blt.s	.f
.go:	move.b	d4,O_TARGET(a5,d7.w)
	move.w	d2,d0
	move.w	d7,d1
	bsr	w_fire
	bra.s	.f
.flak:	moveq	#2,d0
	bsr	w_rnd
	bne.s	.n
	move.b	d4,O_TARGET(a5,d7.w)
	move.w	A_GROUP_D(a5,d3.w*2),d4
	moveq	#0,d3
	bsr	a_flak
	bra.s	.f
.n:	addq.w	#1,d3
	cmp.w	-2(a6),d3
	ble.s	.n1
	moveq	#0,d3
.n1:	cmp.w	-4(a6),d3
	bne	.l
.f:	movem.l	(sp)+,d2-d6/a2-a4
	unlk	a6
	rts

; Turrets of a fighter (kind 11) : rear, sides : two shots at an enemy fighter in their line (0x44bc3).
a_tail_turret:
	link	a6,#-80			; -2 : number, -4 : its enemy, -6 : side, -8 : object whose side it looks at ; vectors :
	movem.l	W_REGS,-(sp)		; -44 : its right, top, front ; -56 : its place ; -68 : how much it misses ; -80 : work
	move.w	d7,d0
	bsr	w_slots
	move.b	(a0),d0
	ext.w	d0
	bpl.s	.c2
	moveq	#0,d0
.c2:	moveq	#0,d1
	bra.s	.c1
.c:	cmp.w	#11,S_KIND(a0)
	bne.s	.c0
	addq.w	#1,d1
.c0:	lea	10(a0),a0
.c1:	dbra	d0,.c
	move.w	d1,-2(a6)
	move.w	#-1,-4(a6)
	clr.w	-8(a6)			; (a register that the original never set : 0 in flight)
	moveq	#-1,d4			; d4 = turret
.gun:	addq.w	#1,d4
	cmp.w	-2(a6),d4
	bge	.f
	tst.w	d7
	bne.s	.a
	cmp.w	#4,G_VIEW(a5)
	bne.s	.a
	cmp.w	$cd6a(a5),d4
	beq.s	.gun
.a:	bsr	.side
	bne.s	.a1
	moveq	#8,d1
	bsr	.luck
	blo.s	.gun
.a1:	bsr	.side
	cmp.w	#1,d0
	bne.s	.a2
	moveq	#5,d1
	bsr	.luck
	blo.s	.gun
.a2:	move.w	d7,d0
	mulu.w	#6,d0
	lea	$cd6c(a5,d0.l),a4
	lea	(a4,d4.w*2),a4
	tst.w	(a4)
	bgt.s	.gun
	SVEC	O_RIGHT,d7,a3
	lea	-44(a6),a2		; its axes : 0 : -right, top, -front ; 1 : right, top, -front ; 2 : -right, top, front
	moveq	#1,d1
	tst.w	d4
	bne.s	.b
	moveq	#0,d1
.b:	move.w	d1,-6(a6)
	move.l	a3,a0
	move.l	a2,a1
	bsr	v_copy
	cmp.w	#1,d4
	beq.s	.b1
	cmp.w	#2,d4
	bhi.s	.b1
	move.l	a1,a0
	bsr	v_neg
.b1:	move.l	a2,a0
	bsr	v_norm
	lea	AXIS(a3),a0
	lea	12(a2),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	lea	2*AXIS(a3),a0
	lea	24(a2),a1
	bsr	v_copy
	move.l	a1,a0
	cmp.w	#2,d4
	bhs.s	.b2
	bsr	v_neg
.b2:	bsr	v_norm
	lea	24(a2),a1		; a3 = axis of its line
	move.l	a1,d3
	cmp.w	#1,d4
	blo.s	.b4
	cmp.w	#2,d4
	bhi.s	.b4
	lea	-80(a6),a1
	move.l	a1,d3
	move.l	a3,a0
	bsr	v_copy
	cmp.w	#1,d4
	bne.s	.b4
	move.l	a1,a0
	bsr	v_neg
.b4:	move.l	d3,a3
	moveq	#0,d6
.j:	cmp.w	#12,O_TYPE(a5,d6.w*2)
	bne.s	.n
	move.w	O_SIDE(a5,d6.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.n
	cmp.w	#1,A_CLOAK(a5,d6.w*2)
	beq.s	.n
	SVEC	O_POS,d6,a0
	move.w	d7,d0
	bsr	w_way_to
	sub.w	O_RADIUS(a5,d7.w*2),d0
	move.w	d0,G_RANGE(a5)
	lea	G_TO(a5),a0
	lea	G_TO_N(a5),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.l	a3,a1
	bsr	a_cos
	move.w	d0,G_AHEAD(a5)
	cmp.w	#85,d0
	ble.s	.n
	cmp.w	#4000,G_RANGE(a5)
	bge.s	.n
	move.w	d6,-4(a6)
.n:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.j
	cmp.w	#-1,-4(a6)
	beq	.gun
	SVEC	O_POS,d7,a0
	lea	-56(a6),a1
	bsr	v_copy
	move.l	a1,a2
	lea	O_RIGHT-O_POS(a0),a0
	move.w	d4,d0
	mulu.w	#6,d0
	lea	$90f7(a5,d0.l),a3
	bsr	a_along_axes
	lea	-68(a6),a2
	moveq	#3-1,d3
.m:	move.w	#500,d0
	bsr	w_rnd3
	sub.l	#250,d0
	lsl.l	#8,d0
	move.l	d0,(a2)+
	dbra	d3,.m
	move.w	-6(a6),d0
	mulu.w	#12,d0
	lea	$9109(a5,d0.l),a3
	moveq	#2-1,d3
.s:	moveq	#8,d0
	bsr	a_shot_slot
	move.w	d0,-8(a6)
	bmi	.s9
	move.w	d0,d6
	SVEC	O_RIGHT,d6,a1
	lea	-44(a6),a0
	bsr	v_copy
	lea	AXIS(a1),a1
	lea	12(a0),a0
	bsr	v_copy
	lea	AXIS(a1),a1
	lea	12(a0),a0
	bsr	v_copy
	lea	-56(a6),a0
	SVEC	O_POS,d6,a1
	bsr	v_copy
	move.l	a1,a2
	lea	-44(a6),a0
	moveq	#3-1,d1
.p:	move.w	(a3)+,d2
	ext.l	d2
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	d0,(a2)
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	d0,4(a2)
	move.l	(a0)+,d0
	muls.l	d2,d0
	add.l	d0,8(a2)
	dbra	d1,.p
	moveq	#8,d0
	bsr	w_class
	move.w	$26(a0),O_HULL(a5,d6.w*2)
	move.w	$24(a0),O_SPIN(a5,d6.w*2)
	move.w	-4(a6),d5
	SVEC	O_POS,d5,a0
	lea	-68(a6),a1
	lea	-80(a6),a2
	bsr	v_add
	move.l	a2,a0
	move.w	d6,d0
	bsr	w_look_at
	move.w	d6,d0
	bsr	w_rec
	move.w	C_SPEED(a0),d1
	ext.l	d1
	lsl.l	#8,d1
	SVEC	O_FRONT,d6,a0
	lea	O_SPEED-O_FRONT(a0),a2
	move.l	d1,d0
	bsr	v_times
	SOUND	8,d6,9
	moveq	#12,d0
	tst.w	d7
	beq.s	.s8
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.s8
	moveq	#18,d0
.s8:	move.w	d0,(a4)
	bra.s	.s10
.s9:	addq.l	#6,a3
.s10:	dbra	d3,.s
	tst.w	d7
	beq	.gun
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts
.luck:	move.w	d1,-(sp)		; C = 1 : 0 to 10, less than d1.w
	moveq	#10,d0
	bsr	w_rnd3
	cmp.w	(sp)+,d0
	rts
.side:	moveq	#0,d0			; the word of the side of the object -8(a6) : its own last shot after the first pair : beyond the
	move.w	-8(a6),d0		; table, in the fields that follow, as the PC reads them
	ext.l	d0
	add.l	d0,d0
	lea	O_SIDE(a5,d0.l),a0
	add.l	#O_SIDE,d0
	cmp.l	#A_CLOCK,d0
	blo.s	.w
	cmp.l	#O_FUEL,d0
	blo.s	.by
	cmp.l	#O_DRAW,d0
	bhs.s	.by
	btst	#1,d0			; a long : its two words the other way round
	beq.s	.lw
	move.w	-2(a0),d0
	rts
.lw:	move.w	2(a0),d0
	rts
.by:	move.w	(a0),d0
	ror.w	#8,d0
	tst.w	d0
	rts
.w:	move.w	(a0),d0
	rts

; --- steps of the orders (they may destroy d2-d6, a2-a4) ----------------------------------------------
a_unknown:				; (0x3c779)
	moveq	#-1,d0
	bra	a_mode
a_o_choose:				; mode 8 : its own target
	bsr	a_choose
	bra	a_combat
a_o_ordered:				; mode 4 : the one of its order first
	bsr	a_choose_ordered
	bra	a_combat
; Z = 1 : the point aimed at is the end of the order.
a_at_end:
	SVEC	A_GOAL,d7,a0
	SVEC	A_DEST,d7,a1
	cmpm.l	(a0)+,(a1)+
	bne.s	.f
	cmpm.l	(a0)+,(a1)+
	bne.s	.f
	cmpm.l	(a0)+,(a1)+
.f:	rts
; Along its flight plan, flat out ; a friend that leaves the player behind goes away (0x3c610).
a_travel:
	bsr	a_strays
	bne	.f
	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	subq.b	#5,d0
	bne	.f
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.a
	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	bne.s	.a
	moveq	#0,d1
	bsr	a_gap
	cmp.w	#16000,d0
	ble.s	.a
	move.w	d7,d0
	bra	w_remove
.a:	cmp.w	#13,O_TYPE(a5,d7.w*2)
	beq.s	.slow
	cmp.w	#$33,O_W641E(a5,d7.w*2)
	beq.s	.slow
	bsr	a_may_burn
	beq.s	.b
	moveq	#10,d0
	bsr	a_burn
	bra.s	.b
.slow:	bsr	a_cruise
.b:	bsr	a_ready
	beq.s	.c
	SVEC	A_GOAL,d7,a0
	bsr	a_turn_to
.c:	SVEC	A_GOAL,d7,a0
	move.w	d7,d0
	bsr	w_way_to
	move.w	d0,d2
	bsr	a_at_end
	bne.s	.next
	cmp.w	#5000,d2
	bge.s	.f
	moveq	#8,d0
	bsr	a_step
	moveq	#5,d0
	bsr	a_state
	SVEC	O_SPEED,d7,a0
	bra	v_zero
.next:	cmp.w	#1500,d2
	bge.s	.f
	move.b	A_NAVPOINT(a5,d7.w),d0
	ext.w	d0
	ext.l	d0
	move.b	NAV_LIST(a5,d0.l),d0
	ext.w	d0
	move.w	d0,d1
	muls.w	#26,d1
	cmp.w	#1,NAVS(a5,d1.l)
	beq.s	.d
	bsr	a_mark
.d:	SVEC	A_GOAL,d7,a1
	bra	a_next_place
.f:	rts
; Back to its base, where it disappears (0x3c78b, order 9).
a_o_home:
	move.w	O_HELD(a5,d7.w*2),d0
	beq	a_travel
	cmp.w	#-1,d0
	beq.s	.start
	cmp.w	#8,d0
	bne	a_unknown
	move.w	$c1b2(a5),d1
	bsr	a_ship_of
	move.w	d0,d6
	move.w	d0,d1
	bsr	a_gap
	move.w	d0,d2
	move.w	O_RADIUS(a5,d7.w*2),d3
	add.w	#800,d3
	move.w	d6,d1
	cmp.w	d2,d3
	blt.s	.a
	bsr	a_speed_of
	bra.s	.b
.a:	bsr	a_cruise
.b:	move.w	d6,d1
	bsr	a_behind
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.f
	cmp.w	d2,d3
	ble.s	.f
	move.w	d7,d0
	bra	w_remove
.f:	rts
.start:	moveq	#0,d0
	bsr	a_step
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.first
	cmp.w	#5,A_ORDER(a5,d7.w*2)
	bne.s	.first
	moveq	#0,d1			; flight : the first point that is a ship (0x30440)
	lea	NAVS(a5),a0
.n:	move.b	$44e1(a5),d0
	ext.w	d0
	cmp.w	d0,d1
	bge.s	.none
	cmp.w	#1,(a0)
	beq.s	.it
	lea	26(a0),a0
	addq.w	#1,d1
	bra.s	.n
.none:	lea	NAVS-26+9(a5),a0		; none : the bytes in front of the table, as longs of the PC
	lea	ai_front,a1
	moveq	#3-1,d1
.sw:	move.l	(a0)+,d0
	ror.w	#8,d0
	swap	d0
	ror.w	#8,d0
	move.l	d0,(a1)+
	dbra	d1,.sw
	lea	ai_front-9,a0
.it:	lea	9(a0),a0
	SVEC	A_GOAL,d7,a1
	bra	v_copy
.first:	SVEC	A_GOAL,d7,a1
	bra	a_first_place
; (0x3c895, order 5)
a_o_flight:
	move.w	A_LEADER(a5,d7.w*2),d1
	bsr	a_gone
	bne.s	.a
	cmp.w	#5,A_ORDER(a5,d1.l*2)
	beq	a_formation
.a:	tst.w	O_SIDE(a5,d7.w*2)
	beq	a_o_home
	lea	-12(sp),sp
	move.l	sp,a0
	bsr	v_zero
	move.l	#256,4(sp)
	btst	#0,d7
	beq.s	.b
	neg.l	4(sp)
.b:	bsr	a_aim
	lea	12(sp),sp
	bsr	a_may_burn
	beq.s	.c
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#50,d0
	blt.s	.d
	move.w	#16000,d0
	bsr	a_any_foe
	beq.s	.c
.d:	moveq	#40,d0
	bsr	a_burn
	bra.s	.e
.c:	bsr	a_full
.e:	moveq	#0,d1
	bsr	a_gap
	cmp.w	#16000,d0
	ble.s	.f
	move.w	d7,d0
	bra	w_remove
.f:	rts
; From the centre of its group, 10 steps, then the attack (0x3cb02, mode 11).
a_away:	bsr	a_full
	bsr	a_ready
	beq.s	.a
	SVEC	A_GOAL,d7,a0
	bsr	a_aim
.a:	bsr	a_count
	cmp.w	#9,d0
	ble.s	.f
	moveq	#8,d0
	cmp.w	#2,A_ORDER(a5,d7.w*2)
	bne.s	.b
	moveq	#4,d0
.b:	TARGET	d1
	bra	a_attack_mode
.f:	rts
; A friend in formation (0x3cbc5, mode 10).
a_follow:
	move.w	A_LEADER(a5,d7.w*2),d6
	cmp.w	#-1,d6
	bne.s	.a
	move.w	d7,d6
.a:	bsr	a_formation
	move.w	d6,d1
	move.w	#12000,d0
	bsr	a_attacker
	beq	.calm
	cmp.w	G_WINGMAN(a5),d7
	beq.s	.b
	cmp.w	#-1,G_WINGMAN(a5)
	bne.s	.c
.b:	move.w	A_SINCE(a5),d0
	cmp.w	#-1,d0
	blt.s	.up
	tst.w	w_campaign		; (SO1, SO2 : no wingman, the others go at once)
	beq.s	.b1
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.free
.b1:	cmp.w	#-1,d0
	beq.s	.c
	bra.s	.down
.up:	addq.w	#1,A_SINCE(a5)
	bra.s	.c
.down:	subq.w	#1,A_SINCE(a5)
	subq.w	#1,d0
	bne.s	.c
	cmp.w	G_WINGMAN(a5),d7	; the wingman asks to attack, or goes (0x3cb83)
	bne.s	.free
	move.w	A_DISCIPLINE(a5),d0
	cmp.w	#1,d0
	beq.s	.free
	cmp.w	#2,d0
	bne.s	.more
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#50,d0
	bge.s	.more
.free:	move.w	#1,A_CALM(a5)
	move.w	#-1,A_SINCE(a5)
	bra.s	.c
.more:	move.w	#-40,A_SINCE(a5)
.c:	tst.w	A_CALM(a5)
	beq.s	.d
	move.w	A_NEAREST(a5),d1
	moveq	#8,d0
	bsr	a_attack_mode
	bra.s	.e
.d:	cmp.w	G_WINGMAN(a5),d7
	bne.s	.e
	cmp.w	#-1,A_SINCE(a5)
	bne.s	.e
	move.w	d7,d0
	moveq	#3,d1
	bsr	w_radio
	move.w	#40,A_SINCE(a5)
	bra.s	.e
.calm:	cmp.w	G_WINGMAN(a5),d7
	bne.s	.e
	move.w	A_ENEMIES(a5),d0
	cmp.w	$8e12(a5),d0
	beq.s	.e
	move.w	#16000,d0
	bsr	a_any_foe
	beq.s	.e
	tst.w	$b17a(a5)
	bne.s	.e
	tst.w	G_VIEW(a5)
	bne.s	.e
	move.w	d7,d0
	moveq	#2,d1
	bsr	w_radio
	move.w	A_ENEMIES(a5),$8e12(a5)
.e:	cmp.w	#-1,O_STATE(a5,d7.w*2)
	bne.s	.f
	move.w	d6,d1
	bsr	a_gap
	cmp.w	#9000,d0
	ble.s	.f
	SVEC	O_POS,d6,a0		; far behind : flat out if it faces him (0xeb0c)
	SVEC	O_POS,d7,a1
	lea	-12(sp),sp
	move.l	sp,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_norm
	SVEC	O_FRONT,d7,a1
	bsr	a_cos
	lea	12(sp),sp
	move.w	d0,G_AHEAD(a5)
	cmp.w	#85,d0
	ble.s	.g
	move.w	d7,d0
	bsr	a_speed
	cmp.w	#110,d0
	bge.s	.g
	moveq	#10,d0
	bra	a_burn
.g:	move.w	d6,d1
	bsr	a_turn_at
	move.w	d6,d1
	bra	a_speed_of
.f:	rts
; Leaves the formation, then attacks (0x3ccfa).
a_peel:	move.b	A_STAGE(a5,d7.w),d0
	beq.s	.s0
	subq.b	#1,d0
	beq.s	.s1
	clr.b	A_STAGE(a5,d7.w)
.f:	rts
.s0:	move.w	#-30,O_AIMED_Y(a5,d7.w*2)
	move.w	#-45,O_AIMED_R(a5,d7.w*2)
	move.w	#-20,O_AIMED_P(a5,d7.w*2)
	move.b	#1,A_STAGE(a5,d7.w)
	rts
.s1:	bsr	a_ready
	beq.s	.f
	TARGET	d1
	moveq	#8,d0
	bra	a_attack_mode
; Order 4 : the player's side (0x3cd68) ; the others follow their leader, attack with him (0x3cde7).
a_o_follower:
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	a_member
a_wingman:
	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#10,d0
	beq	a_follow
	cmp.w	#11,d0
	beq.s	a_peel
	cmp.w	#8,d0
	beq	a_o_choose
	cmp.w	#4,d0
	beq	a_o_ordered
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#10,d0
	bra	a_mode
a_member:
	move.w	A_LEADER(a5,d7.w*2),d6
	cmp.w	#-1,d6
	beq.s	.alone
	move.w	d6,d1
	bsr	a_gone
	bne	a_succeed
	move.w	A_MODE(a5,d6.w*2),d0
	cmp.w	#4,d0
	beq.s	.a
	cmp.w	#8,d0
	bne.s	.b
.a:	cmp.w	A_MODE(a5,d7.w*2),d0
	beq.s	.b
	TARGET	d1
	bsr	a_attack_mode
.b:	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#10,d0
	beq	a_formation
	cmp.w	#11,d0
	beq	a_away
	cmp.w	#4,d0
	beq	a_o_choose
	cmp.w	#8,d0
	beq	a_o_choose
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#10,d0
	bra	a_mode
.alone:	moveq	#0,d0
	bra	a_order_later
; d0.w = step -> yes : an enemy nearer than 14000 : this step (0x3cf07).
a_found:
	move.w	d0,-(sp)
	move.w	#14000,d0
	bsr	a_nearest
	move.w	(sp)+,d1
	move.b	d0,O_TARGET(a5,d7.w)
	cmp.w	#-1,d0
	beq	a_no
	move.w	d1,O_HELD(a5,d7.w*2)
	bra	a_yes
; Around a place, towards the enemies (0x3cf41).
a_guard:
	move.w	O_HELD(a5,d7.w*2),d0
	cmp.w	#10,d0
	beq.s	.s10
	cmp.w	#8,d0
	beq.s	.s8
	cmp.w	#11,d0
	beq.s	.s11
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#11,d0
	bra	a_step
.s10:	bsr	a_cruise
	moveq	#11,d0
	bsr.s	a_found
	bne	.f
	SVEC	A_DEST,d7,a0
	move.w	d7,d0
	bsr	w_way_to
	cmp.w	#8000,d0
	ble	.f
	moveq	#8,d0
	bra	a_step
.s8:	bsr	a_cruise
	moveq	#11,d0
	bsr.s	a_found
	bne.s	.f
	SVEC	A_DEST,d7,a0
	bsr	a_ahead
	cmp.w	#3000,G_RANGE(a5)
	bge.s	.b
	moveq	#10,d0
	bra	a_step
.b:	SVEC	A_DEST,d7,a0
	bsr	a_turn_to
	moveq	#7,d0
	bra	a_limit
.s11:	TARGET	d6
	bsr	a_full
	move.w	d6,d1
	bsr	a_gone
	beq.s	.c
	moveq	#11,d0
	bsr	a_found
	bne.s	.f
	moveq	#10,d0
	bra	a_step_keep
.c:	move.w	d6,d1
	bsr	a_look
	cmp.w	#10000,G_RANGE(a5)
	blt	a_scatter
	bsr	a_ready
	beq.s	.f
	move.w	d6,d1
	bra	a_turn_at
.f:	rts
; A fighter on its own (0x3d095, order 0).
a_o_lone:
	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#11,d0
	beq	a_away
	cmp.w	#7,d0
	beq	a_guard
	cmp.w	#10,d0
	beq	a_guard
	cmp.w	#8,d0
	beq	a_o_choose
	cmp.w	#-1,d0
	bne	a_unknown
	move.w	#7,A_MODE(a5,d7.w*2)
	move.w	#11,O_HELD(a5,d7.w*2)
	rts
; Along the flight plan, its turrets at work (0x3d10b).
a_voyage:
	bsr	a_strays
	bne	.f
	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	subq.b	#6,d0
	bne.s	.a
	move.w	#15000,d0
	bsr	a_nearest
	move.b	d0,O_TARGET(a5,d7.w)
.a:	cmp.b	#-1,O_TARGET(a5,d7.w)
	bne.s	.b
	bsr	a_cruise
	bra.s	.c
.b:	bsr	a_turrets
	TARGET	d1
	bsr	a_look
	cmp.w	#65,G_AHEAD(a5)
	bgt.s	.b1
	bsr	a_full
	bra.s	.c
.b1:	bsr	a_half
.c:	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	subq.b	#2,d0
	bne	.f
	move.w	A_WHO(a5,d7.w*2),d0
	cmp.w	A_SECTOR(a5),d0
	bne.s	.d
	move.b	A_SECTOR+1(a5),$655e(a5,d7.w)
	SVEC	A_DEST,d7,a0
	SVEC	A_GOAL,d7,a1
	bsr	v_copy
.d:	bsr	a_ready
	beq.s	.e
	SVEC	A_GOAL,d7,a0
	bsr	a_turn_to
.e:	SVEC	A_GOAL,d7,a0
	move.w	d7,d0
	bsr	w_way_to
	cmp.w	#1500,d0
	bge.s	.f
	bsr	a_at_end		; (side 0 : the navigation list, 0xa715 : later)
	beq.s	.there
	SVEC	A_GOAL,d7,a1
	bra	a_next_place
.there:	moveq	#1,d0
	bsr	a_step
	moveq	#5,d0
	bra	a_state
.f:	rts
; Waits, then gets ready to jump (0x3d271).
a_arrived:
	tst.l	O_SETPOINT(a5,d7.w*4)
	beq.s	.a
	moveq	#6,d0
	bra	a_state
.a:	bsr	a_count
	move.w	d0,d2
	move.w	#250,d3
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	beq.s	.b
	moveq	#25,d3
.b:	cmp.w	d3,d2
	ble.s	.f
	moveq	#0,d1
	bsr	a_look
	cmp.w	#90,G_AHEAD(a5)
	ble.s	.c
	bsr	a_ready
	beq.s	.c
	moveq	#30,d0
	bsr	a_random_sign
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	rts
.c:	add.w	#20,d3
	cmp.w	d3,d2
	bgt.s	.go
	cmp.w	#80,G_SEEN_FROM(a5)
	ble.s	.f
	cmp.w	#6000,G_RANGE(a5)
	bge.s	.f
.go:	moveq	#6,d0
	bsr	a_step
	moveq	#10,d0
	bra	a_burn
.f:	rts
; (0x3d35d, order 6)
a_o_jump_out:
	move.w	O_HELD(a5,d7.w*2),d0
	beq	a_voyage
	cmp.w	#1,d0
	beq.s	a_arrived
	cmp.w	#-1,d0
	beq.s	a_start_plan
	cmp.w	#6,d0
	bne	a_unknown
	bsr	a_full
	bsr	a_count
	cmp.w	#5,d0			; (count++ == 4 : it leaves, 0x30607)
	beq	j_out
	rts
a_start_plan:
	moveq	#0,d0
	bsr	a_step
	SVEC	A_GOAL,d7,a1
	bra	a_first_place
; Follows the player without a leader in the sector of its order (0x3d3c9, order 12).
a_o_landing:
	move.w	A_WHO(a5,d7.w*2),d0
	cmp.w	A_SECTOR(a5),d0
	bne.s	.a
	move.w	#-1,A_LEADER(a5,d7.w*2)
	move.b	A_SECTOR+1(a5),$655e(a5,d7.w)
.a:	move.w	#10,A_MODE(a5,d7.w*2)
	bra	a_wingman
; (0x3d403, order 7)
a_o_jump_in:
	moveq	#7,d0
	cmp.w	O_HELD(a5,d7.w*2),d0
	bne	a_step
	bra	j_in			; (0x30489)
; Beside the ship it protects (0x3d4ad, order 1).
a_o_protect:
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_ship_of
	move.w	d0,d6
	move.w	d6,d1
	bsr	a_gone
	bne	.alone
	moveq	#3,d0
	and.b	A_TURNS(a5,d7.w),d0
	bne.s	.a
	move.w	d6,d1
	bsr	a_nearest_attacker
	beq.s	.a
	cmp.w	#3000,G_RANGE(a5)
	bge.s	.a
	move.w	A_NEAREST(a5),d1
	moveq	#8,d0
	bsr	a_attack_mode
.a:	cmp.w	#1,A_MODE(a5,d7.w*2)
	beq.s	.b
	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	subq.b	#4,d0
	bne.s	.b
	move.w	d6,d1
	bsr	a_gap
	cmp.w	#5000,d0
	ble.s	.b
	moveq	#1,d0
	bsr	a_mode
.b:	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#7,d0
	beq.s	.m7
	cmp.w	#1,d0
	beq.s	.m1
	cmp.w	#8,d0
	beq	a_o_choose
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#7,d0
	bra	a_mode
.m7:	move.w	d6,d1			; (0x3d47e)
	bsr	a_speed_of
	bsr	a_ready
	beq.s	.f
	move.w	d6,d1
	bra	a_along
.m1:	bsr	a_cruise		; (0x3d42d)
	bsr	a_ready
	beq.s	.c
	move.w	d6,d1
	bsr	a_turn_at
.c:	move.w	d6,d1
	bsr	a_gap
	cmp.w	#1000,d0
	bge.s	.f
	moveq	#7,d0
	bsr	a_mode
	move.w	d6,d1
	bra	a_along
.f:	rts
.alone:	moveq	#0,d0
	bra	a_order_later
; d6.w = j, d2.w = its distance (0x3d5d4).
a_go_to:
	bsr	a_ready
	beq.s	.a
	moveq	#100,d0
	bsr	a_rand
	cmp.w	#95,d0
	bge.s	.t
	move.w	d6,d1
	bsr	a_turn_at
	bra.s	.a
.t:	moveq	#20,d0
	bsr	a_some_turn
.a:	cmp.w	#2000,d2
	ble	a_full
	bsr	a_may_burn
	beq	a_full
	bsr	a_full
	moveq	#10,d0
	bra	a_burn
; d6.w = j : towards the ship it must destroy (0x3d652).
a_hunt:	move.w	#5000,d3
	cmp.w	#$33,O_W641E(a5,d7.w*2)
	bne.s	.a
	move.w	#8000,d3
.a:	move.w	d6,d1
	bsr	a_gap
	move.w	d0,d2
	cmp.w	#1,O_TYPE(a5,d6.w*2)
	beq.s	.b
	bsr	a_unwilling
	bne.s	.b
	cmp.w	d3,d2
	bhi.s	a_go_to
.b:	move.w	#10000,d0
	bsr	a_nearest
	move.w	d0,d4
	bmi.s	.c
	move.w	G_RANGE(a5),d0
	mulu.w	#3,d0
	cmp.w	d2,d0
	blo.s	.s
	cmp.w	#1,O_TYPE(a5,d6.w*2)
	bne.s	.c
.s:	bsr	a_scatter
	move.b	d4,O_TARGET(a5,d7.w)
	rts
.c:	cmp.w	d3,d2
	bhs	a_go_to
	move.w	d6,d1
	moveq	#4,d0
	bra	a_attack_mode
; Destroy the ship 6EDC (0x3d732, order 2).
a_o_destroyer:
	move.w	A_WHO(a5,d7.w*2),d5
	move.w	d5,d1
	bsr	a_ship_of
	move.w	d0,d6
	bmi.s	.gone
	cmp.w	#1,O_TYPE(a5,d6.w*2)
	bne	.mode
.gone:	move.w	O_PILOT(a5,d7.w*2),d0	; one of the pilots of the mission ? (0x3276c)
	cmp.w	$c1b4(a5),d0
	beq.s	.ours
	lea	$c1b6(a5),a0
	moveq	#8-1,d1
.q:	cmp.w	(a0)+,d0
	dbeq	d1,.q
	beq.s	.ours
	move.w	d5,d1			; (0x3d5a8)
	bsr	a_lost
	beq.s	.n
	moveq	#5,d0
.n:	bsr	a_order
	bra	.mode
.ours:	move.w	d5,d0
	muls.w	#60,d0
	cmp.b	#3,PILOTS+$37(a5,d0.l)
	bne.s	.way
	moveq	#9,d0			; done : home
	bsr	a_order_later
	clr.w	O_HELD(a5,d7.w*2)
	tst.w	$8e14(a5)
	bne.s	.h
	move.b	$4426(a5),d0
	ext.w	d0
	bsr	a_mark			; (the next navigation point, 0xa60a : later)
	addq.w	#1,$8e14(a5)
.h:	move.w	$c1b2(a5),d1
	SVEC	A_DEST,d7,a1
	bsr	a_where_is
	SVEC	A_DEST,d7,a0
	SVEC	A_GOAL,d7,a1
	bra	v_copy
.way:	clr.w	$8e14(a5)
	move.w	O_HELD(a5,d7.w*2),d0
	beq	a_voyage
	cmp.w	#-1,d0
	beq	a_start_plan
	rts
.mode:	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#11,d0
	beq	a_away
	cmp.w	#1,d0
	beq	a_hunt
	cmp.w	#10,d0
	beq	a_hunt
	cmp.w	#4,d0
	beq	a_o_ordered
	cmp.w	#8,d0
	beq	a_o_ordered
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#1,d0
	bra	a_mode
; Around a ship (0x3d90c, order 3).
a_o_patrol:
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_ship_of
	move.w	d0,d6
	bmi	.alone
	move.b	A_TURNS(a5,d7.w),d0
	ext.w	d0
	ext.l	d0
	divs.w	#10,d0
	swap	d0
	tst.w	d0
	bne.s	.a
	move.w	d6,d1
	bsr	a_nearest_attacker
	beq.s	.a
	cmp.w	#6000,G_RANGE(a5)
	bge.s	.a
	cmp.w	#8,A_MODE(a5,d7.w*2)
	beq.s	.a
	move.w	A_NEAREST(a5),d1
	moveq	#8,d0
	bsr	a_attack_mode
.a:	cmp.w	#1,A_MODE(a5,d7.w*2)
	beq.s	.b
	moveq	#7,d0
	and.b	A_TURNS(a5,d7.w),d0
	subq.b	#4,d0
	bne.s	.b
	move.w	d6,d1
	bsr	a_gap
	cmp.w	#10000,d0
	ble.s	.b
	moveq	#1,d0
	bsr	a_mode
.b:	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#7,d0
	beq.s	.m7
	cmp.w	#1,d0
	beq.s	.m1
	cmp.w	#8,d0
	beq	a_o_choose
	cmp.w	#-1,d0
	bne	a_unknown
	moveq	#7,d0
	bra	a_mode
.m7:	move.w	#7000,d0
	bsr	a_nearest
	move.b	d0,O_TARGET(a5,d7.w)
	move.w	d0,d1
	bmi.s	.c
	moveq	#8,d0
	bra	a_attack_mode
.c:	bsr	a_half
	bsr	a_ready
	beq.s	.f
.round:	SVEC	O_POS,d6,a0
	bra	a_beside
.m1:	move.w	d6,d1			; (0x3d8c6)
	bsr	a_gap
	move.w	d0,d2
	bsr	a_go_to
	cmp.w	#5000,d2
	bge.s	.f
	moveq	#7,d0
	bsr	a_mode
	bra.s	.round
.f:	rts
.alone:	moveq	#0,d0
	bra	a_order_later
; (0x3da4f, order 8)
a_o_join:
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_ship_of
	move.w	d0,d6
	move.w	d6,d1
	bsr	a_gone
	bne.s	.alone
	move.w	A_MODE(a5,d7.w*2),d0
	cmp.w	#8,d0
	beq	a_o_choose
	subq.w	#3,d0
	beq.s	.m3
	moveq	#3,d0
	bra	a_mode
.alone:	moveq	#0,d0
	bra	a_order_later
.m3:	move.w	d7,d1
	move.w	#3500,d0
	bsr	a_attacker
	beq.s	.a
	move.w	A_NEAREST(a5),d1
	moveq	#8,d0
	bsr	a_attack_mode
.a:	move.w	d6,d1
	bsr	a_gap
	cmp.w	#2500,d0
	bge.s	.b
	moveq	#3,d0
	bra	a_order
.b:	move.w	d6,d1
	move.w	#9000,d0
	bsr	a_attacker
	beq.s	.c
	bsr	a_full
	bra.s	.d
.c:	bsr	a_cruise
.d:	bsr	a_ready
	beq.s	.f
	move.w	d6,d1
	bra	a_turn_at
.f:	rts
a_o_idle:				; (order -1)
	tst.w	d7
	beq	a_cruise
	bra	a_take_over

; --- big ships ----------------------------------------------------------------------------------------
; Around the centre of the sector (0x3dbde).
a_circle:
	movem.l	d2-d4,-(sp)
	move.w	A_SECTOR(a5),d4
	muls.w	#101,d4
	move.w	SECTORS+$2b(a5,d4.l),d2
	asr.w	#1,d2
	lea	SECTORS+$1f(a5,d4.l),a0
	move.w	d7,d0
	bsr	w_way_to
	move.w	d0,d3
	bsr	a_ready
	beq.s	.l
	move.w	d2,d0
	sub.w	#750,d0
	cmp.w	d3,d0
	bge.s	.l
	lea	SECTORS+$1f(a5,d4.l),a0
	cmp.w	d2,d3
	ble.s	.b
	bsr	a_turn_to
	bra.s	.l
.b:	bsr	a_beside
.l:	moveq	#10,d0
	bsr	a_limit
	movem.l	(sp)+,d2-d4
	rts
; Side 1, words 36, 37 of 641E : turns away from who attacks it, shooting (0x3dc68).
a_gunboat:
	move.w	d7,d1
	move.w	#3000,d0
	bsr	a_attacker
	bne.s	.a
	bsr	a_cruise
	bra.s	a_circle
.a:	bsr	a_full
	move.w	A_NEAREST(a5),d6
	move.w	d6,d1
	bsr	a_look
	move.b	d6,O_TARGET(a5,d7.w)
	bsr	a_shoot
	bsr	a_ready
	beq.s	.f
	moveq	#4,d0
	bsr	w_rnd
	bne.s	.b
	moveq	#90,d0
	bsr	a_random_sign
	move.w	d0,O_AIMED_Y(a5,d7.w*2)
	moveq	#90,d0
	bsr	a_random_sign
	move.w	d0,O_AIMED_R(a5,d7.w*2)
.f:	rts
.b:	move.w	A_NEAREST(a5),d1
	bra	a_turn_away
a_big:	bsr	a_turrets		; (0x3dd03)
	st	O_TARGET(a5,d7.w)
	bsr	a_half
	bra	a_circle
; Type 14, order -1 : an enemy big ship : order 2 (0x3dd33).
a_station:
	cmp.w	#14,O_TYPE(a5,d7.w*2)
	bne.s	.a
	move.w	#2,O_YAW(a5,d7.w*2)
.a:	bsr	a_turrets
	moveq	#10-1,d1
.j:	cmp.w	#13,O_TYPE(a5,d1.w*2)
	blt.s	.n
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.n
	move.w	#2,A_ORDER(a5,d7.w*2)
	st	O_TARGET(a5,d7.w)
.n:	dbra	d1,.j
	rts
; d5.w = class, a3 = point (0 : its target) : shot from the side of its target -> d0.w = object, N = 1 : none (end of 0x3dd90).
a_big_shot:
	link	a6,#-12
	movem.l	d2/d6/a2-a3,-(sp)
	move.w	d5,d0
	bsr	a_shot_slot
	bmi	.f
	move.w	d0,d2
	cmp.w	#14,d5
	bne.s	.a
	move.w	#200,d0
	bsr	w_rnd3
	add.w	#400,d0
	move.w	d0,A_SHELL(a5,d7.w*2)
.a:	move.b	d7,O_OWNER(a5,d2.w)
	TARGET	d6
	SVEC	O_POS,d6,a0
	move.l	a3,d0
	bne.s	.b
	move.l	a0,a3
.b:	SVEC	O_POS,d7,a1
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_norm
	bsr	a_rec
	move.w	$1a(a0),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a2,a0
	bsr	v_times
	SVEC	O_POS,d7,a1
	SVEC	O_POS,d2,a2
	lea	-12(a6),a0
	bsr	v_add
	move.w	d5,d0
	bsr	w_class
	move.w	$26(a0),O_HULL(a5,d2.w*2)
	move.w	$24(a0),O_SPIN(a5,d2.w*2)
	move.w	$2a(a0),d1
	move.l	a3,a0
	move.w	d2,d0
	bsr	a_shot_to
	move.w	d2,d0
.f:	movem.l	(sp)+,d2/d6/a2-a3
	unlk	a6
	tst.w	d0
	rts
; Big ship against big ship : salvoes (weapon 13), big shot (weapon 14) announced 20 steps before (0x3de7f, order 2).
a_o_duel:
	TARGET	d6
	bmi.s	.seek
	cmp.w	#13,O_TYPE(a5,d6.w*2)
	bge.s	.seek
	bsr	a_big
.seek:	cmp.w	#-1,d6
	bne.s	.a
	move.w	A_WHO(a5,d7.w*2),d1
	bsr	a_ship_of
	move.b	d0,O_TARGET(a5,d7.w)
	clr.b	A_STAGE(a5,d7.w)
.a:	TARGET	d6
	move.w	d6,d1
	bsr	a_gone
	beq.s	.b
	moveq	#10-1,d6
.o:	cmp.w	#13,O_TYPE(a5,d6.w*2)
	blt.s	.o1
	move.w	O_SIDE(a5,d6.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	bne.s	.o2
.o1:	dbra	d6,.o
	st	O_TARGET(a5,d7.w)
	bsr	a_stop
	bra	a_turrets
.o2:	move.b	d6,O_TARGET(a5,d7.w)
.b:	cmp.w	#13,O_TYPE(a5,d6.w*2)
	bge.s	.c
	bsr	a_big
.c:	bsr	a_turrets
	move.b	d6,O_TARGET(a5,d7.w)
	move.w	d6,d1
	bsr	a_look
	tst.w	A_SHELL_WARN(a5,d7.w*2)
	beq.s	.d
	subq.w	#1,A_SHELL_WARN(a5,d7.w*2)
	bne.s	.d
	moveq	#14,d5
	sub.l	a3,a3
	bsr	a_big_shot
	bmi.s	.r
	SOUND	$29,d7,8
.r:	rts
.d:	move.w	d6,d1
	bsr	a_gap
	move.w	d0,d2
	cmp.w	#5000,d2
	blt.s	.close
	cmp.w	#10000,d2
	bgt.s	.far
	cmp.b	#1,A_STAGE(a5,d7.w)
	beq.s	.fire
.far:	move.b	#2,A_STAGE(a5,d7.w)
	move.w	d6,d1
	bsr	a_turn_at
	bra.s	.v
.close:	move.b	#1,A_STAGE(a5,d7.w)
	move.w	d6,d1
	bsr	a_turn_away
.v:	move.w	O_VMAX(a5,d7.w*2),d1	; speed at random between the two, unsigned words
	lsl.w	#8,d1
	moveq	#$32,d0
	cmp.w	d0,d1
	bhs.s	.v1
	exg	d0,d1
.v1:	sub.w	d0,d1
	move.w	d0,-(sp)
	move.w	d1,d0
	bsr	w_rnd3
	add.w	(sp)+,d0
	and.l	#$ffff,d0
	bsr	a_set
.fire:	cmp.w	#10000,d2
	bge.s	.r
	bsr.s	a_salvo
	beq.s	.r
	lea	A_SHELL_WARN(a5),a0	; its noise, unless a big shot is announced
	moveq	#10-1,d0
.an:	tst.w	(a0)+
	dbne	d0,.an
	bne.s	.quiet
	SOUND	$27,d7,5
.quiet:	move.w	#200,d0
	bsr	w_rnd3
	add.w	#300,d0
	move.w	d0,A_MISSILES(a5,d7.w*2)
	rts
; d6.w = j -> d0.w = number of shots.
a_salvo:
	link	a6,#-28			; -12 : point aimed at ; -24 : this shot's ; -28 : three radii
	movem.l	W_REGS,-(sp)
	move.w	d7,d0
	bsr	w_slots
	move.l	a0,a4			; a4 = weapons, a2 = this one ; d4 = its number, d3 = shots
	move.l	a0,a2
	moveq	#0,d4
	moveq	#0,d3
.l:	move.b	(a4),d0
	ext.w	d0
	cmp.w	d0,d4
	bge	.f
	cmp.w	#14,S_KIND(a2)
	bne.s	.a
	tst.w	A_SHELL(a5,d7.w*2)
	bne	.n
	tst.w	A_SHELL_WARN(a5,d7.w*2)
	bne	.n
	cmp.w	#20,G_AHEAD(a5)
	ble	.n
	SOUND	$28,d7,10
	move.w	#20,A_SHELL_WARN(a5,d7.w*2)
	bra	.n
.a:	cmp.w	#13,S_KIND(a2)
	bne	.n
	tst.w	A_MISSILES(a5,d7.w*2)
	bne	.n
	moveq	#0,d2			; d2 : wide
	moveq	#0,d5			; enemy fighters less friends
	moveq	#10-1,d1
.c:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	bne.s	.c2
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.c1
	addq.w	#2,d5
.c1:	subq.w	#1,d5
.c2:	dbra	d1,.c
	tst.w	d5
	ble.s	.w
	moveq	#2,d0
	bsr	w_rnd
	bne.s	.w
	moveq	#1,d2
.w:	tst.w	O_HULL(a5,d7.w*2)
	ble.s	.w1
	moveq	#1,d0
	bsr	w_rnd
	bne.s	.w1
	moveq	#1,d2
.w1:	move.w	O_RADIUS(a5,d6.w*2),d0
	mulu.w	#3,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,-28(a6)
	moveq	#7,d5
	and.w	d3,d5
	bne	.side
	move.l	a2,-(sp)		; the first of eight : where the target will be
	SVEC	O_POS,d6,a0
	SVEC	O_POS,d7,a1
	lea	G_TO(a5),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	sub.w	O_RADIUS(a5,d7.w*2),d0
	sub.w	O_RADIUS(a5,d6.w*2),d0
	ext.l	d0
	move.l	d0,d5
	divs.w	#250,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,d1
	SVEC	O_SPEED,d6,a0
	lea	-12(a6),a2
	move.l	d1,d0
	bsr	v_times
	lea	O_POS-O_SPEED(a0),a1
	move.l	a2,a0
	bsr	v_add
	tst.w	d2
	beq.s	.p
	divs.w	#3,d5
	ext.l	d5
	lsl.l	#8,d5
	moveq	#3-1,d2
.x:	moveq	#1,d0
	bsr	w_rnd
	bne.s	.x1
	add.l	d5,(a2)
.x1:	addq.l	#4,a2
	dbra	d2,.x
.p:	move.l	(sp)+,a2
	lea	-12(a6),a3
	bra.s	.go
.side:	lea	-12(a6),a0		; the others : around it
	lea	-24(a6),a1
	bsr	v_copy
	move.l	a1,a3
	move.b	.dx(pc,d5.w),d0
	ext.w	d0
	ext.l	d0
	muls.l	-28(a6),d0
	add.l	d0,(a3)
	move.b	.dy(pc,d5.w),d0
	ext.w	d0
	ext.l	d0
	muls.l	-28(a6),d0
	add.l	d0,4(a3)
.go:	moveq	#13,d5
	bsr	a_big_shot
	addq.w	#1,d3
.n:	lea	10(a2),a2
	addq.w	#1,d4
	bra	.l
.f:	move.w	d3,d0
	movem.l	(sp)+,W_REGS
	unlk	a6
	tst.w	d0
	rts
.dx:	dc.b	0,1,-1,0,0,0,-1,-1
.dy:	dc.b	0,0,0,1,-1,-1,1,-1

; Ship of the type 13, and bombers 33 (0x3e523). Words 39 and more : a carrier, a_launch first.
a_capital:
	bsr	a_wait
	beq.s	.go
	rts
.go:	cmp.w	#$39,O_W641E(a5,d7.w*2)
	blt.s	.go2
	bsr	a_launch
.go2:	move.w	A_ORDER(a5,d7.w*2),d0
	cmp.w	#-1,d0
	beq	a_station
	cmp.w	#2,d0
	beq	a_o_duel
	cmp.w	#5,d0
	beq	a_o_flight
	cmp.w	#6,d0
	beq	a_o_jump_out
	cmp.w	#7,d0
	beq	a_o_jump_in
	cmp.w	#9,d0
	beq	a_o_home
	tst.w	d7
	beq	a_cruise
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.mine
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#$36,d0
	beq	a_gunboat
	cmp.w	#$37,d0
	beq	a_gunboat
	cmp.w	#$34,d0
	blt.s	.f
	cmp.w	#$3a,d0
	ble	a_big
.f:	rts
.mine:	TARGET	d1
	move.w	d1,A_NEAREST(a5)
	cmp.w	#2,w_campaign		; (SO2 : 0x40736 written in place, the target -1 gives 440A = 1)
	bne.s	.m1
	cmp.w	#-1,d1
	bne.s	.m1
	move.w	#1,A_NEAREST(a5)
.m1:	bsr	a_gone
	beq.s	.a
	move.w	#15000,d0
	bsr	a_nearest
.a:	cmp.w	#16,O_HELD(a5,d7.w*2)
	bne.s	.b
	bsr	a_full
	TARGET	d1
	bsr	a_gone
	beq	a_turrets
	bsr	a_new_target
	TARGET	d1
	bsr	a_gone
	beq.s	.f
	moveq	#-1,d0
	bra	a_step
.b:	cmp.w	#-1,A_NEAREST(a5)
	beq	a_cruise
	bsr	a_full
	move.w	#16,O_HELD(a5,d7.w*2)
	move.b	A_NEAREST+1(a5),O_TARGET(a5,d7.w)
	bra	a_turrets

; --- the pilots ---------------------------------------------------------------------------------------
a_fighter:				; (0x3db1e)
	tst.b	A_BUSY(a5,d7.w)
	ble.s	.a
	subq.b	#1,A_BUSY(a5,d7.w)
.a:	bsr	a_wait
	beq.s	.go
	rts
.go:	move.w	A_ORDER(a5,d7.w*2),d0
	addq.w	#1,d0
	cmp.w	#13,d0
	bhi	a_unknown
	lea	.orders(pc),a0
	move.l	(a0,d0.w*4),a0
	jmp	(a0)
.orders:
	dc.l	a_o_idle,a_o_lone,a_o_protect,a_o_destroyer,a_o_patrol,a_o_follower,a_o_flight,a_o_jump_out,a_o_jump_in
	dc.l	a_o_join,a_o_home,a_unknown,a_unknown,a_o_landing

; d0.w = ship (types 12 to 14) : its AI (0x4a663 ; AE = 4, the autopilot's leaps : w_objects calls none). Keeps everything but d0,
; d1, a0, a1.
w_pilot:
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	ext.l	d7
	pea	.e(pc)
	move.w	O_TYPE(a5,d7.w*2),d1
	cmp.w	#14,d1
	beq	a_station
	cmp.w	#13,d1
	beq	a_capital
	cmp.w	#$33,O_W641E(a5,d7.w*2)
	bne	a_fighter
	tst.w	d7
	beq	a_capital
	tst.w	$7d52(a5)
	beq	a_fighter
	cmp.w	G_WINGMAN(a5),d7
	beq	a_capital
	bra	a_fighter
.e:	movem.l	(sp)+,W_REGS
.f:	rts
; d0.w = ship : turrets of a fighter. Keeps the same.
w_tail_turret:
	move.l	d7,-(sp)
	move.w	d0,d7
	bsr	a_tail_turret
	move.l	(sp)+,d7
	rts
; d0.w = i (type 1) : a ship not there yet : it appears when the player is near, or after a while (0x3e69c).
w_buoy:	movem.l	d2/d7,-(sp)
	move.w	d0,d2
	moveq	#0,d7
	move.w	d2,d1
	bsr	a_look
	addq.w	#1,A_AGE(a5,d2.w*2)
	move.w	A_AGE(a5,d2.w*2),d0
	cmp.w	#1000,G_RANGE(a5)
	ble.s	.f
	cmp.w	#1000,d0
	bgt.s	.go
	cmp.w	#200,d0
	ble.s	.f
	cmp.w	#4000,G_RANGE(a5)
	bge.s	.f
	cmp.w	#80,G_AHEAD(a5)
	ble.s	.f
.go:	move.w	O_SPIN(a5,d2.w*2),O_TYPE(a5,d2.w*2)
.f:	movem.l	(sp)+,d2/d7
	rts

	section	bss
ai_front:	ds.l	3
	section	text

; The carrier d7 launches a fighter (0x533d6 ; ai.launch) : an enemy among the first 10 ships, every CFBE steps (its count CFAA),
; a fighter of the class of the first fighter of its side, with that fighter's pilot (from sector 441C), radius + 500 ahead
; of the carrier, at its class's cruise speed. Keeps the registers.
a_launch:
	movem.l	d2-d7/a2-a4,-(sp)
	move.w	O_SIDE(a5,d7.w*2),d1
	moveq	#0,d0
.e:	cmp.w	#12,O_TYPE(a5,d0.w*2)	; (0x533a0)
	blt.s	.e1
	cmp.w	O_SIDE(a5,d0.w*2),d1
	bne.s	.e2
.e1:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.e
	bra	.f
.e2:	move.w	O_W641E(a5,d7.w*2),d0
	lea	.every(pc),a0
.w:	move.w	(a0)+,d2
	beq	.f
	move.w	(a0)+,d3
	cmp.w	d2,d0
	bne.s	.w
	move.w	d3,$cfbe(a5)
	move.w	$cfaa(a5,d7.w*2),d0
	addq.w	#1,$cfaa(a5,d7.w*2)
	cmp.w	d3,d0			; (the count before its step)
	blt	.f
	clr.w	$cfaa(a5,d7.w*2)
	moveq	#0,d6
.d:	cmp.w	#12,O_TYPE(a5,d6.w*2)
	bne.s	.d1
	cmp.w	O_SIDE(a5,d6.w*2),d1
	beq.s	.d2
.d1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.d
	bra	.f
.d2:	moveq	#0,d0
	move.b	O_CLASS(a5,d6.w),d0
	mulu.w	#CLASS_SIZE,d0
	lea	CLASSES(a5,d0.l),a4	; the class of that fighter
	move.w	C_ID(a4),d4		; its file
	cmp.w	#10,d4
	beq	.f
	bsr	w_ship_slot		; (0x2bd2e(1, -1, file))
	bmi	.f
	move.w	d0,d5
	move.w	d4,d1
	moveq	#-1,d2
	st	w_mission
	bsr	w_create
	OVEC	O_POS,d5,a0
	bsr	v_zero
	OVEC	O_SPEED,d5,a0
	bsr	v_zero
	move.w	#2,O_SIDE(a5,d5.w*2)
	move.w	d7,-(sp)
	move.w	d5,d7
	move.w	O_PILOT(a5,d6.w*2),d1
	move.w	$441c(a5),d2
	bsr	ms_pilot_ship
	move.w	(sp)+,d7
	clr.w	$6ec8(a5,d5.w*2)
	clr.b	O_TARGET(a5,d5.w)
	move.w	#8,$6fe0(a5,d5.w*2)
	move.w	#-1,$6eb4(a5,d5.w*2)
	clr.b	$7170(a5,d5.w)
	moveq	#0,d0
	move.b	O_CLASS(a5,d5.w),d0
	mulu.w	#CLASS_SIZE,d0
	add.w	#CLASSES,d0
	move.w	d0,$6ea0(a5,d5.w*2)	; (the PC's near pointer)
	cmp.w	#5,$6e6e(a5,d5.w*2)
	blt.s	.o
	move.w	#4,$6e6e(a5,d5.w*2)
.o:	cmp.w	#1,O_SIDE(a5,d5.w*2)
	bne.s	.s0
	move.b	#$1a,RD_PILOTS(a5,d5.w)
	bra.s	.pos
.s0:	moveq	#1,d0
	bsr	flight_random
	moveq	#$15,d1
	tst.w	d0
	beq.s	.s1
	moveq	#$14,d1
.s1:	move.b	d1,RD_PILOTS(a5,d5.w)
.pos:	OVEC	O_POS,d5,a2
	OVEC	O_FRONT,d7,a1
	move.w	O_RADIUS(a5,d7.w*2),d0
	add.w	#500,d0
	bsr	a_shift
	OVEC	O_FRONT,d7,a0
	OVEC	O_SPEED,d5,a2
	move.w	$2a(a4),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d5.w*4)
	bsr	v_times
.f:	movem.l	(sp)+,d2-d7/a2-a4
	rts
.every:	dc.w	$35,300,$38,250,$39,150,$3a,100,$3b,75,0
