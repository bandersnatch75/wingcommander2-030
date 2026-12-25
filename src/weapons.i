; weapons.i - weapons of Wing Commander II : guns and missiles fired, shots and missiles in flight, collisions, shields, armour,
; damaged systems, explosions, debris, smoke ; the timers and the step of the objects, which hold all of it, to the bit like
; the original (model : tools-py/wc/weapons.py ; docs/analysis.md "Weapons"). After flight.i, controls.i, loop.i ; a5 = state.
; The AI of the ships, their turrets : ai.i. Left out (later stages) : radio (its orders are written, 6E96), messages of the cockpit, end of a wave, ships that leave or enter. Ejections : eject.i.
;
; Conventions : w_... and v_... destroy d0, d1, a0, a1 only (explosions cause one another : everything local is in registers
; saved or on the stack, up to about 12 KB) ; objects, numbers in words ; by = -1 : nobody. Z follows d0.w on return where a
; result is announced.

W_REGS		reg	d2-d7/a2-a4
O_SLOTS		equ	$67D4		; weapons of a ship, SLOT bytes each : number, then 10 bytes per weapon :
SLOT		equ	$A1
S_KIND		equ	1		; kind (word), place (3 words), not chosen (byte), class (byte)
S_AT		equ	3
S_OFF		equ	9
S_CLASS		equ	10
O_ARMOUR	equ	$66A8		; words : front, rear, left, right
O_TARGET	equ	$6FF4		; bytes
O_LAUNCHED	equ	$5EEC
O_SCRIPT	equ	$5E1A		; words
O_DELAY		equ	$5EA6		; bytes
O_STABLE	equ	$6E82		; bytes : stabilisers left
O_ENGINES	equ	$67CA		; bytes : damage of the engines
O_WEAR		equ	$67C0		; bytes
O_FRIEND	equ	$67B6		; bytes : -1 : transponder broken
O_PILOT		equ	$6E1E		; words
O_SEEN		equ	$C518		; words : torpedo seen by the defence
O_DEPART	equ	$C406
G_GAP		equ	$43EC		; vectors : to the object touched ; to the object aimed at, the same normalised, the other way
G_TO		equ	$43F8
G_TO_N		equ	$B39A
G_AHEAD		equ	$4404		; cosines x 100, distance
G_SEEN_FROM	equ	$4406
G_RANGE		equ	$4408
G_MISSILE	equ	$4689		; missile of the player in flight ; wingman of the player
G_WINGMAN	equ	$468B
G_GUN		equ	$46C7		; gun chosen ($80 : all), slot of the missile chosen
G_MISSILES	equ	$46C9
G_LOCK		equ	$46CF
G_NERVES	equ	$C52C		; 0 to 10 : the better the player does, the stronger the enemies
G_NERVES_T	equ	$7C6C
G_MORTAL	equ	$C0
G_LIGHTS	equ	$BD7E		; lights of the hits around the cockpit : 6 x 3 words, the first : $38 at the hit
G_FLASH		equ	$B41E		; red, green, blue added to the whole palette
G_DYING		equ	$C4D2		; bytes : objects whose explosion is being worked out
G_CHAIN		equ	$7D16
G_FOUND_N	equ	$71BC		; objects found : number, objects (bytes), distances (words)
G_FOUND		equ	$71BD
G_FOUND_D	equ	$71C7
DEEPEST		equ	24		; (chain of explosions : the original has no limit, and dies of it)

OVEC	macro				; array, object (signed word), -> address register ; d0 destroyed
	move.w	\2,d0
	muls.w	#12,d0
	lea	\1(a5,d0.l),\3
	endm
SOUND	macro				; number, object (word), priority (sounds.i)
	move.w	\2,d1
	move.l	#(\1)<<16|((\3)&$ffff),d0
	bsr	w_sound
	endm

; --- vectors, numbers ---------------------------------------------------------------------------------
v_fmul:	movem.l	d2-d6,-(sp)
	bsr	flight_fmul
	movem.l	(sp)+,d2-d6
	rts
v_fdiv:	movem.l	d2-d6,-(sp)
	bsr	flight_fdiv
	movem.l	(sp)+,d2-d6
	rts
v_hypot:
	movem.l	d2-d6,-(sp)
	bsr	flight_hypot
	movem.l	(sp)+,d2-d6
	rts
; a0 -> a1
v_copy:	move.l	(a0),(a1)
	move.l	4(a0),4(a1)
	move.l	8(a0),8(a1)
	rts
v_zero:	clr.l	(a0)
	clr.l	4(a0)
	clr.l	8(a0)
	rts
v_neg:	neg.l	(a0)
	neg.l	4(a0)
	neg.l	8(a0)
	rts
; (a2) = (a0) + (a1) ; v_sub : (a0) - (a1). Keeps the addresses.
v_add:	move.l	(a0),d0
	add.l	(a1),d0
	move.l	d0,(a2)
	move.l	4(a0),d0
	add.l	4(a1),d0
	move.l	d0,4(a2)
	move.l	8(a0),d0
	add.l	8(a1),d0
	move.l	d0,8(a2)
	rts
v_sub:	move.l	(a0),d0
	sub.l	(a1),d0
	move.l	d0,(a2)
	move.l	4(a0),d0
	sub.l	4(a1),d0
	move.l	d0,4(a2)
	move.l	8(a0),d0
	sub.l	8(a1),d0
	move.l	d0,8(a2)
	rts
; (a2) = (a0) x d0. Keeps the addresses.
v_times:
	movem.l	d2-d7/a0/a2,-(sp)
	move.l	d0,d7
	move.l	(a0)+,d0
	move.l	d7,d1
	bsr	flight_fmul
	move.l	d0,(a2)+
	move.l	(a0)+,d0
	move.l	d7,d1
	bsr	flight_fmul
	move.l	d0,(a2)+
	move.l	(a0),d0
	move.l	d7,d1
	bsr	flight_fmul
	move.l	d0,(a2)
	movem.l	(sp)+,d2-d7/a0/a2
	rts
; (a2) += (a0) / d0
v_adddiv:
	movem.l	d2-d3/a0/a2,-(sp)
	move.l	d0,d2
	moveq	#3-1,d3
.c:	move.l	(a0)+,d0
	move.l	d2,d1
	bsr	v_fdiv
	add.l	d0,(a2)+
	dbra	d3,.c
	movem.l	(sp)+,d2-d3/a0/a2
	rts
; a0 : normalised in place. Keeps a0, a1.
v_norm:	movem.l	d2-d7/a0-a4,-(sp)
	bsr	flight_normalise
	movem.l	(sp)+,d2-d7/a0-a4
	rts
; a0 -> d0 = length. Keeps a0, a1.
v_len:	movem.l	d2-d7/a0-a4,-(sp)
	bsr	flight_length
	movem.l	(sp)+,d2-d7/a0-a4
	tst.l	d0
	rts
; a0, a1 -> d0 = dot product. Keeps them.
v_dot:	movem.l	d2-d7/a0-a1,-(sp)
	bsr	flight_dot
	movem.l	(sp)+,d2-d7/a0-a1
	tst.l	d0
	rts
; a0 = vector, d0.w = object -> a2 : on the axes of the object
v_frame:
	movem.l	d2-d7/a0/a2,-(sp)
	bsr	frame_of
	movem.l	(sp)+,d2-d7/a0/a2
	rts
; a0 = v, a1 = axis -> a2 = part of v along the axis (0xe211)
v_part:	link	a6,#-12
	movem.l	d2/a0-a1,-(sp)
	bsr	v_len
	move.l	d0,d2
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.l	8(sp),a1
	bsr	v_dot
	move.l	d2,d1
	bsr	v_fmul
	move.l	a1,a0
	bsr	v_times
	movem.l	(sp)+,d2/a0-a1
	unlk	a6
	rts

; d0.w = n -> d0.l = 0 to n : E_RANDOM ; the other generator ; from d0.w to d1.w
w_rnd:	movem.l	d2-d4,-(sp)
	bsr	flight_random
	movem.l	(sp)+,d2-d4
	tst.w	d0
	rts
w_rnd3:	move.l	d2,-(sp)
	bsr	flight_random3
	move.l	(sp)+,d2
	and.l	#$ffff,d0
	rts
w_rnd3r:
	move.w	d0,-(sp)
	sub.w	d0,d1
	move.w	d1,d0
	bsr	w_rnd3
	add.w	(sp)+,d0
	ext.l	d0
	rts
; Generator of the C library (0x28e4, state ABBA) -> d0.w = 0 to 99
w_rnd100:
	move.l	$abba(a5),d0
	mulu.l	#$15a4e35,d0
	addq.l	#1,d0
	move.l	d0,$abba(a5)
	swap	d0
	and.w	#$7fff,d0
	mulu.w	#100,d0
	lsr.l	#8,d0
	lsr.l	#7,d0
	rts
; d0.w = n -> a2 = three components of 0 to n, random sign (0xdeea) ; w_rvecr : from d0.w to d1.w (0xde8b)
w_rvec:	move.w	d0,d1
	moveq	#0,d0
w_rvecr:
	movem.l	d2-d4/a2,-(sp)
	move.w	d0,d2
	move.w	d1,d3
	moveq	#3-1,d4
.c:	move.w	d2,d0
	move.w	d3,d1
	bsr	w_rnd3r
	move.l	d0,-(sp)
	moveq	#1,d0
	bsr	w_rnd3
	tst.w	d0
	beq.s	.p
	neg.l	(sp)
.p:	move.l	(sp)+,d0
	lsl.l	#8,d0
	move.l	d0,(a2)+
	dbra	d4,.c
	movem.l	(sp)+,d2-d4/a2
	rts

; d0.w = class -> a0 = its record ; w_rec : d0.w = object ; w_slots : a0 = weapons of the ship d0.w. Destroy d0.
w_rec:	move.b	O_CLASS(a5,d0.w),d0
	ext.w	d0
w_class:
	muls.w	#CLASS_SIZE,d0
	lea	CLASSES(a5,d0.l),a0
	rts
w_slots:
	mulu.w	#SLOT,d0
	lea	O_SLOTS(a5,d0.l),a0
	rts
; d0 = 24.8 -> d0.w = integer, bounded (0xdae6)
w_whole:
	cmp.l	#-$7fff00,d0
	bge.s	.a
	move.w	#-$8000,d0
	rts
.a:	cmp.l	#$7fff00,d0
	ble.s	.b
	move.w	#$7fff,d0
	rts
.b:	asr.l	#8,d0
	rts
; d0.w = object, d1.w = state (0x40d6e)
w_state:
	cmp.w	#7,O_STATE(a5,d0.w*2)
	blt.s	.e
	cmp.w	O_STATE(a5,d0.w*2),d1
	ble.s	.v
.e:	move.w	d1,O_STATE(a5,d0.w*2)
.v:	cmp.w	#8,O_STATE(a5,d0.w*2)
	bne.s	.f
	btst	#0,O_FLAGS+1(a5,d0.w*2)
	beq.s	.f
	move.w	#-1,O_STATE(a5,d0.w*2)
.f:	rts
; d0.w = object -> d0.w = its maximum speed (0xd778)
w_speed_max:
	movem.l	d2-d3/a4,-(sp)
	bsr	flight_object
	bsr	flight_speed_max
	movem.l	(sp)+,d2-d3/a4
	rts
; d0.w = object : its axes made orthogonal again
w_square:
	movem.l	d2-d7/a2-a4,-(sp)
	bsr	flight_object
	bsr	flight_reorthonormalise
	movem.l	(sp)+,d2-d7/a2-a4
	rts
; d0.w = strength of the enemies in percent, 1 to 200 (0x2bb5b)
w_difficulty:
	move.w	G_SERIES(a5),d1
	lsl.w	#3,d1
	add.w	G_MISSION(a5),d1
	add.w	G_MISSION(a5),d1
	move.w	T_DIFFICULTY(a5,d1.w),d0
	move.w	G_LEVEL(a5),d1
	muls.w	d1,d0
	ext.l	d0			; (16 bits)
	divs.w	#5,d0
	bne.s	.a
	moveq	#1,d0
.a:	cmp.w	#200,d0
	ble.s	.f
	move.w	#200,d0
.f:	rts

; d0.w = ship, d1.w = message asked of it, said later by the radio (0xcb81)
w_radio:
	cmp.w	#10,d0
	bhs.s	.f
	tst.w	O_TYPE(a5,d0.w*2)
	beq.s	.f
	tst.w	$ae(a5)
	bne.s	.f
	cmp.w	G_WINGMAN(a5),d0
	bne.s	.a
	tst.b	$7b76(a5)
	beq.s	.a
	st	$6e96(a5,d0.w)
	rts
.a:	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.f
	cmp.b	#-1,$6e8c(a5,d0.w)
	bne.s	.say
	cmp.w	#1,O_SIDE(a5,d0.w*2)
	beq.s	.say
	move.w	O_PILOT(a5,d0.w*2),a0
	cmp.w	$b1d4(a5),a0
	beq.s	.say
	cmp.w	$6edc(a5),a0
	bne.s	.f
.say:	move.b	d1,$6e96(a5,d0.w)
.f:	rts

; --- objects : birth, end -----------------------------------------------------------------------------
; d0.w = object : removed (0xf227).
w_remove:
	move.w	d0,d1
	move.w	#HIDDEN,O_SCREEN_X(a5,d1.w*2)
	clr.w	O_DEPTH(a5,d1.w*2)
	cmp.w	G_NAV(a5),d1
	bne.s	.a
	move.w	#-1,G_NAV(a5)
.a:	cmp.w	G_WINGMAN(a5),d1
	bne.s	.b
	move.w	#-1,G_WINGMAN(a5)
.b:	lea	$44cd(a5),a0
	moveq	#20-1,d0
.l:	cmp.b	(a0)+,d1
	dbeq	d0,.l
	bne.s	.c
	st	-(a0)
.c:	cmp.w	#10,d1
	bhs.s	.d
	move.w	#2,O_SIDE(a5,d1.w*2)
	st	$6e8c(a5,d1.w)
	st	$6e96(a5,d1.w)
	moveq	#-1,d0
	move.w	d0,$7012(a5,d1.w*2)
	clr.w	O_FLAGS(a5,d1.w*2)
	move.b	d0,$7058(a5,d1.w)
	clr.w	$7062(a5,d1.w*2)
	move.w	d0,O_LOADED(a5,d1.w*2)
	move.w	d0,$6e46(a5,d1.w*2)
	move.w	d0,$6e5a(a5,d1.w*2)
.d:	clr.w	O_TYPE(a5,d1.w*2)
	clr.l	O_POINTER(a5,d1.w*4)
	rts

; First free object -> d0.w, its image hidden ; -1 (N = 1) : none (0xf1f9).
w_free:	moveq	#10,d0
.s:	tst.w	O_TYPE(a5,d0.w*2)
	beq.s	.f
	addq.w	#1,d0
	cmp.w	#NVIEW,d0
	blo.s	.s
	moveq	#-1,d0
	rts
.f:	move.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	tst.w	d0
	rts

; d0.w = s, a0 = the record of its class, d2.w = owner : the rest of 0x2bf7c only (weapons.made ; mission.i ms_own_ship).
w_made:	st	w_made_on
; d0.w = s, d1.w = class, d2.w = owner : object s becomes one of this class (0x2bf7c) ; its place and speed are the caller's.
; w_mission set (mission.i) : d1 is a file, the class the slot that holds it.
w_create:
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	move.w	d2,d5
	tst.b	w_made_on
	bne	.only
	move.w	G_STEPS(a5),O_BORN(a5,d7.w*2)
	clr.b	O_710C(a5,d7.w)
	tst.b	w_mission
	bne	.mis
	cmp.w	#$2e,d6
	bne.s	.a
	move.w	d6,O_W641E(a5,d7.w*2)
	move.w	#4,O_TYPE(a5,d7.w*2)
	bra	.f
.a:	move.w	d6,d0			; no image in memory : another class stands in for it
	cmp.w	#2,w_campaign		; (SO2 : the kind 41h, its images those of 32h ; else 24h)
	bne.s	.a1
	cmp.w	#$41,d6
	bne.s	.a1
	moveq	#$32,d0
	bsr	w_class
	tst.l	$eb(a0)
	bne.s	.img
	moveq	#$24,d6
	bra.s	.img
.a1:	bsr	w_class
	tst.l	$eb(a0)
	bne.s	.img
	lea	.stand(pc),a1
.s:	move.b	(a1)+,d0
	beq.s	.img
	move.b	(a1)+,d1
	cmp.b	d0,d6
	bne.s	.s
	move.b	d1,d6
.img:	move.b	d6,d0
	cmp.w	#$3d,d6
	blt.s	.own
	bne.s	.o1
	moveq	#$2e,d0
.o1:	cmp.w	#$3e,d6
	bne.s	.o2
	move.b	$7c6e(a5),d0
.o2:	cmp.w	#$3f,d6
	bne.s	.o3
	move.b	$7c70(a5),d0
.o3:	cmp.w	#2,w_campaign		; (SO2 : the kinds 40h, 41h of the classes 31h, 32h)
	bne.s	.own
	cmp.w	#$40,d6
	blt.s	.own
	cmp.w	#$41,d6
	bgt.s	.own
	move.w	d6,d0
	sub.w	#$f,d0
.own:	move.b	d0,O_CLASS(a5,d7.w)
	ext.w	d0
	bsr	w_class
	move.l	a0,a4
	move.l	$eb(a4),d0		; (far pointers of the original, as they are)
	cmp.w	#13,d6
	bne.s	.i1
	move.l	$1c54+$eb(a5),d0
.i1:	cmp.w	#14,d6
	bne.s	.i2
	move.l	$1e3a+$eb(a5),d0
.i2:	cmp.w	#$1c,d6
	bne.s	.i3
	move.l	$2a89(a5),d0
.i3:	move.l	d0,O_POINTER(a5,d7.w*4)
.made:	move.w	$14(a4),d4		; type
	move.w	$18(a4),O_W641E(a5,d7.w*2)
	move.w	d4,O_TYPE(a5,d7.w*2)
	cmp.w	#11,d4
	bne.s	.t
	move.l	$2e(a4),d1		; missile : images of its flames ; another picture for the enemy's
	tst.w	d5
	ble.s	.fl
	cmp.w	#1,O_SIDE(a5,d5.w*2)
	bne.s	.fl
	tst.l	$89c5(a5)
	beq.s	.fl
	tst.l	$89c9(a5)
	beq.s	.fl
	cmp.w	#$14,O_W641E(a5,d7.w*2)
	beq.s	.fl
	move.l	$89c5(a5),O_POINTER(a5,d7.w*4)
	move.l	$89c9(a5),d1
.fl:	move.l	d1,$6536(a5,d7.w*4)
.t:	OVEC	O_RIGHT,d7,a0		; axes of the world
	move.l	#$100,d0
	bsr	v_zero
	move.l	d0,(a0)
	lea	AXIS(a0),a0
	bsr	v_zero
	move.l	d0,4(a0)
	lea	AXIS(a0),a0
	bsr	v_zero
	move.l	d0,8(a0)
	moveq	#0,d1
	move.w	d1,O_PITCH(a5,d7.w*2)
	move.w	d1,O_YAW(a5,d7.w*2)
	move.w	d1,O_ROLL(a5,d7.w*2)
	move.w	d1,O_HULL(a5,d7.w*2)
	move.w	d1,O_MIRROR(a5,d7.w*2)
	move.w	d1,O_ANGLE(a5,d7.w*2)
	move.w	$1a(a4),O_RADIUS(a5,d7.w*2)
	move.w	$1e(a4),d0
	cmp.w	#13,d6
	beq.s	.big
	cmp.w	#14,d6
	bne.s	.sz
.big:	lsl.w	#3,d0
.sz:	move.w	d0,O_SIZE(a5,d7.w*2)
	move.b	d5,O_OWNER(a5,d7.w)
	st	O_AIMED(a5,d7.w)
	cmp.w	#11,d4
	bge.s	.ship
	tst.w	$2e(a4)
	bne.s	.scr
	move.w	$38(a4),O_IMAGE(a5,d7.w*2)
	bra.s	.f
.scr:	move.b	#1,O_DELAY(a5,d7.w)
	clr.w	O_SCRIPT(a5,d7.w*2)
	move.w	d7,d0
	bsr	w_animate
	bra.s	.f
.ship:	clr.w	O_IMAGE(a5,d7.w*2)
	st	O_TARGET(a5,d7.w)
	cmp.w	#12,d4
	blt.s	.f
	bsr.s	w_arm
.f:	movem.l	(sp)+,W_REGS
	rts
.mis:	sf	w_mission		; a mission's ship (mission.i, 0x312fd) : d6 = the file of a class slot
	moveq	#0,d0
	lea	CLASSES+C_ID(a5),a0
.m1:	cmp.w	(a0),d6
	beq.s	.m2
	lea	CLASS_SIZE(a0),a0
	addq.w	#1,d0
	cmp.w	#5,d0
	blo.s	.m1
.m2:	move.b	d0,O_CLASS(a5,d7.w)
	bsr	w_class
	move.l	a0,a4
	move.l	$2e(a4),$6536(a5,d7.w*4)
	move.l	$eb(a4),O_POINTER(a5,d7.w*4)
	bra	.made
.only:	sf	w_made_on		; (w_made)
	move.l	a0,a4
	moveq	#-1,d6
	bra	.made
.stand:	dc.b	$17,$16, $19,$18, $1b,$1a, $1f,$1d, $20,$23, $25,$24, $26,$24, 0,0

; d7.w = ship, a4 = its record : shields, armour, fuel, weapons (end of 0x2bf7c). Destroys d0-d6, a0-a3.
w_arm:	move.l	$df(a4),d0
	move.l	d0,O_SHIELD(a5,d7.w*4)
	move.l	d0,O_SHIELD_MAX(a5,d7.w*4)
	move.l	$e3(a4),O_ARMOUR(a5,d7.w*8)
	move.l	$e7(a4),O_ARMOUR+4(a5,d7.w*8)
	move.l	$22(a4),O_FUEL(a5,d7.w*4)
	clr.b	O_ENGINES(a5,d7.w)
	clr.b	O_WEAR(a5,d7.w)
	move.w	d7,d0
	bsr	w_speed_limit
	move.b	#4,O_STABLE(a5,d7.w)
	move.w	d7,d0
	bsr	w_slots
	move.l	a0,a3
	lea	$3e(a4),a1
	move.w	#SLOT-1,d0
.c:	move.b	(a1)+,(a0)+
	dbra	d0,.c
	move.b	(a3),d6			; number
	ext.w	d6
	move.l	a3,a0
	move.w	d6,d0
	bra.s	.k1
.k:	move.b	S_KIND+1(a0),d1
	cmp.w	#2,w_campaign		; (SO2 : the kind 40h of the class 31h)
	bne.s	.k2
	cmp.b	#$40,d1
	bne.s	.k2
	tst.b	S_KIND(a0)
	bne.s	.k2
	moveq	#$31,d1
.k2:	move.b	d1,S_CLASS(a0)
	lea	10(a0),a0
.k1:	dbra	d0,.k
	tst.w	d7
	bne.s	.tur
	moveq	#-1,d0
	move.w	d0,G_MISSILES(a5)
	move.w	d0,G_GUN(a5)
	move.w	d6,d5
	bra.s	.g1
.g:	move.w	d5,d0
	mulu.w	#10,d0
	lea	(a3,d0.w),a2
	tst.b	S_OFF(a2)
	bne.s	.g1
	move.w	S_KIND(a2),d4
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	beq.s	.gun
	move.w	d5,G_MISSILES(a5)
	bra.s	.g1
.gun:	move.w	G_GUN(a5),d0
	cmp.w	#-1,d0
	beq.s	.gun1
	cmp.w	d0,d4
	beq.s	.gun1
	move.w	#$80,d4
.gun1:	move.w	d4,G_GUN(a5)
.g1:	dbra	d5,.g
.tur:	move.w	d7,d0
	bsr.s	w_turret
	move.w	d0,$9129(a5,d7.w*2)
	move.w	#100,O_ENERGY(a5,d7.w*2)
	st	$6720(a5,d7.w)
	rts

; d0.w = ship -> d0.w = 1 : it has a turret (kind 11) (0x2badc).
w_turret:
	bsr	w_slots
	move.b	(a0),d0
	ext.w	d0
	bra.s	.n
.l:	cmp.w	#11,S_KIND(a0)
	beq.s	.y
	lea	10(a0),a0
.n:	dbra	d0,.l
	moveq	#0,d0
	rts
.y:	moveq	#1,d0
	rts

; d0.w = s : script of its class (+2E ; 0x499c0) : a word per image : bits 0-5 image, or change of size (bit 10 : larger,
; 11 : smaller, by 64ths) with mirrors (bits 6-7) ; 9xxx : goes to word xxx ; Axxx : end of the object.
w_animate:
	movem.l	d4/d7/a2,-(sp)
	move.w	d0,d7
	bsr	w_rec
	moveq	#0,d0
	move.w	$2e(a0),d0		; (word of the PC : also half of a far pointer)
	ror.w	#8,d0
	tst.w	d0
	beq	.f
	lea	(a5,d0.l),a2
	subq.b	#1,O_DELAY(a5,d7.w)
	tst.b	O_DELAY(a5,d7.w)
	bgt	.f
	move.b	$39(a0),O_DELAY(a5,d7.w)
	move.w	O_SCRIPT(a5,d7.w*2),d0
	move.w	(a2,d0.w*2),d4
	move.w	d4,d0
	and.w	#$f000,d0
	cmp.w	#$9000,d0
	beq.s	.jump
	cmp.w	#$a000,d0
	bne.s	.do
	move.w	d7,d0
	bsr	w_remove
	bra	.f
.jump:	and.w	#$fff,d4
	move.w	d4,O_SCRIPT(a5,d7.w*2)
	move.w	(a2,d4.w*2),d4
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.do
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#$3d,d0
	beq.s	.bang
	sub.w	#$1f,d0
	cmp.w	#1,d0
	bhi.s	.do
.bang:	SOUND	13,d7,-1
.do:	move.w	O_SIZE(a5,d7.w*2),d1
	lsr.w	#6,d1
	moveq	#63,d0
	and.w	d4,d0
	mulu.w	d0,d1
	move.w	d4,d0
	and.w	#$c00,d0
	cmp.w	#$400,d0
	beq.s	.up
	cmp.w	#$800,d0
	beq.s	.down
	and.w	#63,d4			; (the original loses the mirrors here)
	move.w	d4,O_IMAGE(a5,d7.w*2)
	bra.s	.mir
.down:	neg.w	d1
.up:	add.w	d1,O_SIZE(a5,d7.w*2)
.mir:	and.w	#$c0,d4
	lsr.w	#2,d4
	move.w	d4,O_MIRROR(a5,d7.w*2)
	addq.w	#1,O_SCRIPT(a5,d7.w*2)
.f:	movem.l	(sp)+,d4/d7/a2
	rts

; d0.w = s : its script ; a fighter whose hull is near its end smokes (0x49b09).
w_animations:
	move.w	O_TYPE(a5,d0.w*2),d1
	cmp.w	#12,d1
	beq.s	.ship
	cmp.w	#10,d1
	bhi.s	.f
	cmp.w	#8,d1
	beq.s	.f
	cmp.w	#5,d1
	bhs	w_animate
.f:	rts
.ship:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	beq.s	.f
	moveq	#3,d1
	and.w	$43c5(a5),d1
	bne.s	.f
	movem.l	W_REGS,-(sp)
	lea	-24(sp),sp
	move.w	d0,d7
	bsr	w_rec
	move.w	$26(a0),d0
	asr.w	#1,d0
	subq.w	#1,d0
	cmp.w	O_HULL(a5,d7.w*2),d0
	bgt	.e
	bsr	w_free
	bmi	.e
	move.w	d0,d6
	OVEC	O_FRONT,d7,a0		; behind the ship
	move.w	O_RADIUS(a5,d7.w*2),d0
	ext.l	d0
	lsl.l	#8,d0
	neg.l	d0
	move.l	sp,a2
	bsr	v_times
	OVEC	O_POS,d7,a0
	move.l	sp,a1
	bsr	v_add
	lea	12(sp),a2
	moveq	#20,d0
	bsr	w_rvec
	move.l	sp,a0
	move.l	a2,a1
	OVEC	O_POS,d6,a2
	bsr	v_add
	OVEC	O_SPEED,d6,a0
	bsr	v_zero
	moveq	#2,d0
	bsr	w_rnd3
	moveq	#$28,d1
	add.w	d0,d1
	move.w	d6,d0
	move.w	d7,d2
	bsr	w_create
	move.w	O_SIZE(a5,d7.w*2),O_SIZE(a5,d6.w*2)
	moveq	#3,d0
	bsr	w_rnd3
	tst.w	d0
	bne.s	.e
	SOUND	7,d7,-2
.e:	lea	24(sp),sp
	movem.l	(sp)+,W_REGS
	rts

; --- speeds, forces -----------------------------------------------------------------------------------
; d0.w = ship : maximum speed (0xd7ff) : a quarter less for each damage of the engines ; 5 without fuel ; the set point follows.
w_speed_limit:
	movem.l	d2-d4/d7/a4,-(sp)
	move.w	d0,d7
	move.w	O_VMAX(a5,d7.w*2),d4
	bsr	flight_object
	moveq	#5,d0
	tst.l	O_FUEL(a5,d7.w*4)
	ble.s	.a
	bsr	flight_speed_max
	move.b	O_ENGINES(a5,d7.w),d1
	ext.w	d1
	neg.w	d1
	addq.w	#4,d1
	muls.w	d1,d0
	asr.w	#2,d0
.a:	move.w	d0,O_VMAX(a5,d7.w*2)
	cmp.w	d0,d4
	beq.s	.f
	moveq	#0,d0
	bsr	flight_setpoint
.f:	movem.l	(sp)+,d2-d4/d7/a4
	rts

; d0.w = ship : too many turns : it may lose control (state 8), 5 to 11 steps (0x2c6d7 ; the original computes how many turns
; are too many and does not use it).
w_spin_lost:
	tst.w	d0
	beq.s	.f
	cmp.w	#9,O_STATE(a5,d0.w*2)
	beq.s	.f
	move.w	d7,-(sp)
	move.w	d0,d7
	bsr.s	w_recovers
	bne.s	.e
	move.w	d7,d0
	moveq	#8,d1
	bsr	w_state
	moveq	#6,d0
	bsr	w_rnd
	addq.w	#5,d0
	move.w	d0,O_SPIN(a5,d7.w*2)
.e:	move.w	(sp)+,d7
.f:	rts
; d0.w = ship -> d0.w != 0 : its pilot recovers : skill 5 and more : always ; else not once in skill + 5 (0x413ce).
w_recovers:
	move.w	O_SKILL(a5,d0.w*2),d0
	cmp.w	#5,d0
	bge.s	.y
	addq.w	#4,d0
	bra	w_rnd
.y:	moveq	#1,d0
	rts

; a0 = place from the centre, a1 = force, d0.w = object : rotations, then speed (0xf36f) ; w_twist : the rotations only (0xf65e).
w_twist:
	moveq	#1,d1
	bra.s	w_force
w_push:	moveq	#0,d1
w_force:
	link	a6,#-24
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	move.l	a1,a3
	lea	-12(a6),a2
	bsr	v_frame
	move.l	a3,a0
	move.w	d7,d0
	lea	-24(a6),a2
	bsr	v_frame
	move.w	d7,d0
	bsr	w_rec
	move.l	a0,a4
	move.w	O_RADIUS(a5,d7.w*2),d1
	ext.l	d1
	lsl.l	#8,d1
	tst.w	d6
	beq.s	.k
	move.l	#$123c,d0
	bsr	v_fmul
	move.l	d0,d1
.k:	move.w	$3c(a4),d0
	ext.l	d0
	lsl.l	#8,d0
	bsr	v_fdiv
	move.l	d0,d5			; inertia / radius
	lea	-12(a6),a2		; place, force on the axes of the object
	lea	-24(a6),a3
	lea	.turn(pc),a1
	moveq	#3-1,d4
.t:	move.w	(a1)+,d2
	move.w	(a1)+,d3
	move.l	d4,-(sp)
	move.l	(a2,d2.w),d0
	move.l	(a3,d3.w),d1
	bsr	v_fmul
	move.l	d0,d4
	move.l	(a2,d3.w),d0
	move.l	(a3,d2.w),d1
	bsr	v_fmul
	sub.l	d0,d4
	move.l	d4,d0
	move.l	d5,d1
	bsr	v_fdiv
	move.l	(sp)+,d4
	asr.l	#8,d0
	move.w	(a1)+,d1
	add.w	d7,d1
	add.w	d7,d1
	add.w	(a5,d1.w),d0
	cmp.w	#30,d0
	ble.s	.a
	moveq	#30,d0
.a:	cmp.w	#-30,d0
	bge.s	.b
	moveq	#-30,d0
.b:	move.w	d0,(a5,d1.w)
	dbra	d4,.t
	tst.w	d6
	bne.s	.e
	move.w	$1c(a4),d1		; 1.414 - distance of the place from each axis (as in the original)
	ext.l	d1
	lsl.l	#8,d1
	move.l	#$16a,d0
	bsr	v_fmul
	move.l	d0,d5
	OVEC	O_SPEED,d7,a4
	moveq	#3-1,d4
.s:	move.w	(a1)+,d2
	move.w	(a1)+,d3
	move.l	(a2,d2.w),d0
	move.l	(a2,d3.w),d1
	bsr	v_hypot
	move.l	#$16a,d1
	sub.l	d0,d1
	move.l	d1,d0
	move.l	(a3)+,d1
	bsr	v_fmul
	move.l	d5,d1
	bsr	v_fdiv
	add.l	d0,(a4)+
	dbra	d4,.s
.e:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.f
	move.w	d7,d0
	bsr	w_spin_lost
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts
.turn:	dc.w	0,4,O_ROLL, 0,8,O_YAW, 8,4,O_PITCH
	dc.w	4,8, 0,8, 0,4

; a0 = force, d0.w = object : speed += force / mass (0xf319).
w_blow:	movem.l	a2/a3,-(sp)
	move.l	a0,a3
	move.w	d0,d1
	bsr	w_rec
	OVEC	O_SPEED,d1,a2
	move.w	$1c(a0),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a3,a0
	bsr	v_adddiv
	movem.l	(sp)+,a2/a3
	rts

; d0.w = object, a0 = point : its front towards the point (0xd9a5).
w_look_at:
	movem.l	d2/a2,-(sp)
	move.w	d0,d2
	OVEC	O_POS,d2,a1
	lea	O_FRONT-O_POS(a1),a2
	bsr	v_sub
.h:	move.l	(a2),d0			; (0x10952 : halved, at least once, until each component is within -$F00 and $F00)
	asr.l	#1,d0
	move.l	d0,(a2)
	move.l	4(a2),d0
	asr.l	#1,d0
	move.l	d0,4(a2)
	move.l	8(a2),d0
	asr.l	#1,d0
	move.l	d0,8(a2)
	movem.l	(a2),d0-d1/a0
	add.l	#$f00,d0
	cmp.l	#$1e00,d0
	bhi.s	.h
	add.l	#$f00,d1
	cmp.l	#$1e00,d1
	bhi.s	.h
	move.l	a0,d0
	add.l	#$f00,d0
	cmp.l	#$1e00,d0
	bhi.s	.h
	move.w	d2,d0
	bsr	w_square
	movem.l	(sp)+,d2/a2
	rts

; --- distances and directions --------------------------------------------------------------------------
; a0 = vector, d0.w = radius (unsigned) -> d0 != 0, Z = 0 : its length is the radius at most (0x1085c). Keeps a0.
w_near:	move.l	d2,-(sp)
	moveq	#0,d2
	move.w	d0,d2
	lsl.l	#8,d2
	move.w	d2,$10b2(a5)
	swap	d2
	move.w	d2,$10b4(a5)
	swap	d2
	move.l	(a0),d0
	bpl.s	.a
	neg.l	d0
.a:	cmp.l	d2,d0
	bhi.s	.no
	move.l	4(a0),d0
	bpl.s	.b
	neg.l	d0
.b:	cmp.l	d2,d0
	bhi.s	.no
	move.l	8(a0),d0
	bpl.s	.c
	neg.l	d0
.c:	cmp.l	d2,d0
	bhi.s	.no
	bsr	v_len
	cmp.l	d2,d0
	bgt.s	.no
	move.l	(sp)+,d2
	moveq	#1,d0
	rts
.no:	move.l	(sp)+,d2
	moveq	#0,d0
	rts

; d0.w = i, a0 = point -> G_TO = from i to it, d0.w = distance from the edge of i (0xe9df).
w_way_to:
	movem.l	d2/a2,-(sp)
	move.w	d0,d2
	OVEC	O_POS,d2,a1
	lea	G_TO(a5),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	sub.w	O_RADIUS(a5,d2.w*2),d0
	movem.l	(sp)+,d2/a2
	rts
; d0.w = i, d1.w = j -> d0.w = distance from edge to edge (0xea1c).
w_distance:
	move.l	d2,-(sp)
	move.w	d1,d2
	muls.w	#12,d1
	lea	O_POS(a5,d1.l),a0
	bsr.s	w_way_to
	sub.w	O_RADIUS(a5,d2.w*2),d0
	move.l	(sp)+,d2
	tst.w	d0
	rts
; d0.w = i, d1.w = j : distance (the radius of i counted twice : kept), cosine (x 100) of j seen from i, of i seen from j
; (0xeaaf).
w_facing:
	link	a6,#-12
	movem.l	d2-d3,-(sp)
	move.w	d0,d2
	move.w	d1,d3
	bsr.s	w_distance
	sub.w	O_RADIUS(a5,d2.w*2),d0
	move.w	d0,G_RANGE(a5)
	lea	G_TO(a5),a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.w	d2,d0
	bsr.s	.cos
	move.w	d0,G_AHEAD(a5)
	addq.l	#1,$ab0(a5)
	bsr	v_neg
	lea	G_TO_N(a5),a1
	bsr	v_copy
	move.w	d3,d0
	bsr.s	.cos
	move.w	d0,G_SEEN_FROM(a5)
	movem.l	(sp)+,d2-d3
	unlk	a6
	rts
.cos:	mulu.w	#12,d0
	lea	O_FRONT(a5,d0.l),a1
	bsr	v_dot
	muls.w	#100,d0
	asr.w	#8,d0
	rts

; d0.w = i, a0 = direction : angles left to turn to face it (0xed1d).
w_aim:	link	a6,#-12
	movem.l	W_REGS,-(sp)
	move.w	d0,-(sp)
	lea	-12(a6),a2
	bsr	v_frame
	move.l	a2,a0
	bsr	spherical
	move.w	(sp)+,d3
	tst.l	d0
	beq.s	.f
	move.w	d1,d0
	bsr.s	.half
	move.w	d0,O_AIMED_Y(a5,d3.w*2)
	move.w	d2,d0
	bsr.s	.half
	move.w	d0,O_AIMED_P(a5,d3.w*2)
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts
.half:	neg.w	d0			; -angle brought to -180..180 (0xdbc6)
	ext.l	d0
	divs.w	#360,d0
	swap	d0
	cmp.w	#-180,d0
	bge.s	.h1
	add.w	#360,d0
.h1:	cmp.w	#180,d0
	ble.s	.h2
	sub.w	#360,d0
.h2:	rts

; d0.w = object : set point : its maximum speed + 10.
w_full_ahead:
	move.l	d2,-(sp)
	move.w	d0,d2
	bsr	w_speed_max
	add.w	#10,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d2.w*4)
	move.l	(sp)+,d2
	rts

; --- firing -------------------------------------------------------------------------------------------
; Place for a shot of the player (0x2bc26) : a grain of dust, debris, a shot of another not seen, an asteroid or a mine not
; seen -> d0.w, -1 (N = 1) : none.
w_steal:
	movem.l	d2-d3,-(sp)
	moveq	#0,d2			; turn
.t:	moveq	#10,d0
.i:	move.w	O_TYPE(a5,d0.w*2),d1
	move.w	d2,d3
	bne.s	.t1
	cmp.w	#4,d1
	beq.s	.y
	bra.s	.n
.t1:	subq.w	#1,d3
	bne.s	.t2
	cmp.w	#6,d1
	beq.s	.y
	bra.s	.n
.t2:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	bne.s	.n
	subq.w	#1,d3
	bne.s	.t3
	cmp.w	#8,d1
	bne.s	.n
	tst.b	O_OWNER(a5,d0.w)
	bne.s	.y
	bra.s	.n
.t3:	cmp.w	#9,d1
	beq.s	.y
	cmp.w	#10,d1
	beq.s	.y
.n:	addq.w	#1,d0
	cmp.w	#NVIEW,d0
	blo.s	.i
	addq.w	#1,d2
	cmp.w	#4,d2
	blo.s	.t
	movem.l	(sp)+,d2-d3
	moveq	#-1,d0
	rts
.y:	move.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	movem.l	(sp)+,d2-d3
	tst.w	d0
	rts

; d0.w = s, d1.w = class, d2.w = owner : w_create, place and speed 0 (0x2bbe0) ; keeps d0.
w_appear:
	move.w	d0,-(sp)
	bsr	w_create
	move.w	(sp),d1
	OVEC	O_POS,d1,a0
	bsr	v_zero
	lea	O_SPEED-O_POS(a0),a0
	bsr	v_zero
	move.w	(sp)+,d0
	rts

; First free place of a ship -> d0.w, -1 (N = 1) : none (0xf1d5).
w_ship_slot:
	moveq	#1,d0
.l:	tst.w	O_TYPE(a5,d0.w*2)
	beq.s	.f
	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.l
	moveq	#-1,d0
.f:	tst.w	d0
	rts

; d0.w = slot, d1.w = ship i : this weapon fires (0x2f267) -> d0.w = object fired, -1 (N = 1) : none.
w_fire:	link	a6,#-16
	movem.l	W_REGS,-(sp)
	move.w	d0,d6			; slot
	move.w	d1,d7			; i
	move.w	d1,d0
	bsr	w_slots
	move.w	d6,d0
	mulu.w	#10,d0
	lea	(a0,d0.w),a3
	move.w	S_KIND(a3),d5		; kind
	move.b	S_CLASS(a3),d0
	ext.w	d0
	bsr	w_class
	move.l	a0,a4			; record of its class
	move.w	d5,d0
	cmp.w	#2,w_campaign		; (SO2 : the type of the slot's class)
	bne.s	.k
	move.l	a4,a0
	bra.s	.k1
.k:	bsr	w_class
.k1:	move.w	$14(a0),d4		; type
	move.w	d5,d3			; class fired
	cmp.w	#12,d5
	bne.s	.a
	moveq	#7,d3
	moveq	#8,d4
.a:	cmp.w	#11,d4
	bne.s	.shot
	bsr.s	w_ship_slot
	bpl.s	.m
	moveq	#1,d2			; no place : its decoys give theirs
.d:	cmp.w	#11,O_TYPE(a5,d2.w*2)
	bne.s	.d1
	cmp.w	#$14,O_W641E(a5,d2.w*2)
	bne.s	.d1
	cmp.b	O_OWNER(a5,d2.w),d7
	bne.s	.d1
	move.w	d2,d0
	move.w	d2,d1
	bsr	w_destroy
.d1:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.d
	bsr	w_ship_slot
	bmi	.none
.m:	move.w	d3,d1
	move.w	d7,d2
	bsr	w_appear
	move.w	d0,d2
	move.w	#2,O_SIDE(a5,d2.w*2)
	bra.s	.go
.shot:	bsr	w_free
	bpl.s	.s1
	tst.w	d7
	bne	.none
	cmp.w	#7,d3
	blt	.none
	cmp.w	#11,d3
	bge	.none
	bsr	w_steal
	bmi	.none
.s1:	move.w	d3,d1
	move.w	d7,d2
	bsr	w_appear
	move.w	d0,d2
.go:	move.w	d7,d0			; d2 = s
	move.w	d2,d1
	bsr	copy_frame
	move.w	#10,-2(a6)
	cmp.w	#8,d4
	bne.s	.b
	move.w	$26(a4),O_HULL(a5,d2.w*2)
	move.w	d2,d0
	bsr	w_rec
	move.w	C_SPEED(a0),-2(a6)
	move.w	$20(a4),d0
	sub.w	d0,O_ENERGY(a5,d7.w*2)
.b:	OVEC	O_POS,d7,a0		; place of the weapon (0xefff)
	OVEC	O_POS,d2,a1
	bsr	v_copy
	move.l	a1,a2
	lea	S_AT(a3),a1
	lea	O_RIGHT-O_POS(a0),a0
	moveq	#3-1,d1
.p:	move.l	d2,-(sp)
	move.w	(a1)+,d2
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
	move.l	(sp)+,d2
	lea	AXIS(a0),a0
	dbra	d1,.p
	move.b	d7,O_OWNER(a5,d2.w)
	move.w	$24(a4),O_SPIN(a5,d2.w*2)	; life
	OVEC	O_SPEED,d7,a0
	OVEC	O_FRONT,d2,a1
	OVEC	O_SPEED,d2,a2
	bsr	v_part
	cmp.w	#8,d4
	bne.s	.c
	tst.w	d7			; the shots of both wings meet : at the target, else at full range
	bne.s	.far
	tst.w	$74a(a5)
	beq.s	.far
	tst.w	$92c(a5)
	beq.s	.far
	moveq	#0,d0
	move.b	O_TARGET(a5),d1
	ext.w	d1
	bsr	w_distance
	add.w	#100,d0
	bra.s	.meet
.far:	move.w	$24(a4),d0
	addq.w	#5,d0
	muls.w	$2a(a4),d0
.meet:	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,d1
	OVEC	O_FRONT,d7,a0
	move.l	d1,d0
	lea	-16(a6),a2
	bsr	v_times
	lea	O_POS-O_FRONT(a0),a0
	move.l	a2,a1
	bsr	v_add
	move.l	a2,a0
	move.w	d2,d0
	bsr	w_look_at
.c:	OVEC	O_FRONT,d2,a0
	move.w	-2(a6),d0
	ext.l	d0
	lsl.l	#8,d0
	lea	-16(a6),a2
	bsr	v_times
	move.l	a2,a1
	lea	O_SPEED-O_FRONT(a0),a0
	move.l	a0,a2
	bsr	v_add
	cmp.w	#11,d4
	bne.s	.e
	movem.w	d2/d3,-(sp)
	move.w	d2,d0
	move.w	d7,d1
	move.w	d5,d2
	move.w	d6,d3
	bsr	w_launch
	movem.w	(sp)+,d2/d3
.e:	tst.w	d7
	bne.s	.oth
	cmp.w	#8,d4
	bne.s	.snd
	move.b	$7d11(a5,d3.w),d0	; time between two shots
	ext.w	d0
	cmp.w	#$33,O_W641E(a5)
	bne.s	.e1
	add.w	d0,d0
.e1:	move.w	d0,O_SPIN(a5)
	bra.s	.snd
.oth:	move.w	G_NERVES(a5),d0
	moveq	#14,d1
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.o1
	asr.w	#1,d0
	moveq	#10,d1
.o1:	sub.w	d0,d1
	move.w	d1,O_SPIN(a5,d7.w*2)
.snd:	moveq	#0,d0			; its noise : by the class fired
	cmp.w	#20,d3
	bhi.s	.mute
	move.b	.noise(pc,d3.w),d0
	beq.s	.mute
	swap	d0
	move.w	#9,d0
	move.w	d2,d1
	bsr	w_sound
.mute:
	move.w	d2,d0
	bra.s	.f
.none:	moveq	#-1,d0
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	tst.w	d0
	rts

.noise:	dc.b	0,0,0,0,0,0,0,8,8,5,$27,0,5,8,0,1,1,1,1,1,5,0

; d0.w = missile s, d1.w = ship i, d2.w = kind, d3.w = slot : thrown upwards, held 5 steps, its target (end of 0x2f267).
w_launch:
	link	a6,#-24
	movem.l	W_REGS,-(sp)
	move.w	d0,d7			; s
	move.w	d1,d6			; i
	move.w	d2,d5			; kind
	OVEC	O_TOP,d6,a0
	move.l	#$a00,d0
	lea	-12(a6),a2
	bsr	v_times
	move.l	a2,a1
	OVEC	O_SPEED,d7,a0
	move.l	a0,a2
	bsr	v_add
	tst.w	d6
	bne.s	.a
	cmp.w	#$14,d5
	beq.s	.a
	bsr	w_leave
.a:	move.w	d3,d0
	move.w	d6,d1
	bsr	w_lose_weapon
	moveq	#-1,d0
	move.w	d0,O_STATE(a5,d7.w*2)
	move.w	d0,$7012(a5,d7.w*2)
	move.w	#1,O_HELD(a5,d7.w*2)
	move.w	d0,O_SKILL(a5,d7.w*2)
	clr.b	$7170(a5,d7.w)
	move.w	#5,O_SPIN(a5,d7.w*2)
	move.b	#20,O_LAUNCHED(a5,d7.w)
	move.b	O_TARGET(a5,d6.w),d4	; target
	ext.w	d4
	sub.w	#15,d5
	bmi	.f
	beq.s	.dumb
	subq.w	#1,d5
	beq	.tgt
	subq.w	#1,d5
	beq.s	.foe
	subq.w	#1,d5
	beq	.tgt
	subq.w	#1,d5
	beq	.torp
	subq.w	#1,d5
	bne	.f
	move.w	#120,O_SPIN(a5,d7.w*2)	; decoy : left behind
	st	O_TARGET(a5,d7.w)
	OVEC	O_FRONT,d6,a0
	move.l	#$a00,d0
	lea	-12(a6),a2
	bsr	v_times
	move.l	a2,a1
	lea	O_SPEED-O_FRONT(a0),a0
	OVEC	O_SPEED,d7,a2
	bsr	v_sub
	bra	.f
.foe:	move.w	#15,O_SPIN(a5,d7.w*2)
	st	O_TARGET(a5,d7.w)
	bra	.f
.dumb:	clr.w	O_AIMED_Y(a5,d7.w*2)	; straight to where the target will be
	clr.w	O_AIMED_P(a5,d7.w*2)
	clr.w	O_AIMED_R(a5,d7.w*2)
	move.b	d4,O_TARGET(a5,d7.w)
	move.w	#1,O_SPIN(a5,d7.w*2)
	move.w	d7,d0
	bsr	w_speed_max
	move.w	d0,d5
	ext.l	d5
	move.l	d5,d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d7.w*4)
	cmp.w	#-1,d4
	beq	.f
	OVEC	O_POS,d4,a0
	OVEC	O_POS,d6,a1
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a0,a3
	move.l	a2,a0
	bsr	v_len
	divs.l	d5,d0
	lea	O_SPEED-O_POS(a3),a0
	bsr	v_times
	move.l	a3,a0
	move.l	a2,a1
	bsr	v_add
	move.l	a2,a0
	move.w	d7,d0
	bsr	w_look_at
	bra.s	.f
.torp:	cmp.w	#4,G_VIEW(a5)		; torpedo : not always seen by the defence
	bne.s	.t1
	move.b	$9121(a5),d4
	ext.w	d4
.t1:	move.b	d4,O_TARGET(a5,d7.w)
	move.w	d6,d0
	move.w	d4,d1
	bsr	w_distance
	ext.l	d0
	divs.w	#1000,d0
	move.w	d0,d3
	cmp.w	#9,d3
	bgt.s	.t2
	moveq	#15,d0
	bsr	w_rnd3
	cmp.w	d3,d0
	blo.s	.t2
	clr.w	O_SEEN(a5,d7.w*2)
	bra.s	.f
.t2:	move.w	#1,O_SEEN(a5,d7.w*2)
	bra.s	.f
.tgt:	move.b	d4,O_TARGET(a5,d7.w)
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; d0.w = slot, d1.w = ship : taken out, the following ones brought closer ; the player's choice follows (0x2bdae).
w_lose_weapon:
	movem.l	W_REGS,-(sp)
	move.w	d0,d6
	move.w	d1,d7
	move.w	d1,d0
	bsr	w_slots
	move.l	a0,a3
	move.w	d6,d0
	muls.w	#10,d0
	lea	(a3,d0.w),a2
	move.w	S_KIND(a2),d5
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	move.w	$14(a0),d4
	move.b	(a3),d3
	ext.w	d3			; n
	move.w	d3,d0
	subq.w	#1,d0
	sub.w	d6,d0			; weapons after it
	ble.s	.a
	subq.w	#1,d0
	lea	1(a2),a0
	lea	$b132(a5),a1
	lea	(a1,d6.w*4),a1
.j:	moveq	#10-1,d1
.c:	move.b	10(a0),(a0)+
	dbra	d1,.c
	tst.w	d7
	bne.s	.j1
	move.l	4(a1),(a1)+
.j1:	dbra	d0,.j
	cmp.w	#16,d3
	bge.s	.a
	move.b	#1,-1+10+S_OFF(a0)
.a:	subq.w	#1,d3
	move.b	d3,(a3)
	tst.w	d7
	bne.s	.f
	move.l	a3,a2			; another of this type chosen ?
	bra.s	.s1
.s:	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	move.b	S_OFF(a2),d0
	lea	10(a2),a2
	cmp.w	$14(a0),d4
	bne.s	.s1
	tst.b	d0
	beq.s	.ok
.s1:	dbra	d3,.s
	cmp.w	#8,d4
	bne.s	.mis
	bsr	w_next_gun
	bra.s	.ok
.mis:	move.w	#-1,G_MISSILES(a5)
	move.w	d5,d0
	bsr	w_next_missile
.ok:	bsr.s	w_changed
.f:	movem.l	(sp)+,W_REGS
	rts

; Missile of slot d3.w of the player fired (0x9d15) : the lock ends ; it is seen leaving on the weapons screen, if the ship has one
; (instr.i, leaving). Destroys d0, d1, a0.
w_leave:
	bsr	lk_end
	move.w	d3,d0
	muls.w	#10,d0
	move.w	O_SLOTS+S_KIND(a5,d0.w),G_GOING_KIND(a5)
	move.l	#G_PLACES,d1		; (beyond 32767)
	lea	(a5,d1.l),a0
	lea	(a0,d3.w*4),a0
	move.w	$c234(a5),d0
	add.w	(a0)+,d0
	move.w	d0,G_GOING_X(a5)
	move.w	$c236(a5),d0
	add.w	(a0),d0
	move.w	d0,G_GOING_Y(a5)
	move.b	#3,G_GOING+1(a5)
	clr.b	G_GOING+2(a5)
	tst.l	$8f9(a5)
	sne	d0			; picture 1 of the weapons, or none
	neg.b	d0
	bne.s	.p
	moveq	#-1,d0
.p:	move.b	d0,G_GOING(a5)
	rts

; The weapons screen of the cockpit, if it is the one shown : to draw again.
w_changed:
	move.b	$46be(a5),d0
	ext.w	d0
	cmp.w	#1,$46a6(a5,d0.w*2)
	bne.s	.f
	clr.w	$46c1(a5)
.f:	rts

; The next kind of gun, then all ($80) (G ; 0x29b40).
w_next_gun:
	movem.l	W_REGS,-(sp)
	move.w	G_GUN(a5),d7		; now
	moveq	#-1,d6			; first
	moveq	#0,d5			; now seen
	lea	O_SLOTS(a5),a2
	move.b	(a2),d4
	ext.w	d4
	move.w	d4,d3
	bra.s	.n
.l:	move.w	S_KIND(a2),d2
	lea	10(a2),a2
	move.w	d2,d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	bne.s	.n
	cmp.w	#11,d2
	beq.s	.n
	cmp.w	#-1,d6
	bne.s	.l1
	move.w	d2,d6
.l1:	tst.w	d5
	bne.s	.l2
	cmp.w	d7,d2
	bne.s	.n
	moveq	#1,d5
	bra.s	.n
.l2:	cmp.w	d7,d2
	bne.s	.set
.n:	dbra	d4,.l
	move.w	d6,d2
	tst.w	d5
	beq.s	.set
	cmp.w	d7,d6
	beq.s	.set
	move.w	#$80,d2
.set:	moveq	#-1,d6			; d2 = gun (0x29ad3)
	lea	O_SLOTS(a5),a2
	bra.s	.m
.k:	move.w	S_KIND(a2),d5
	move.w	d5,d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	bne.s	.m1
	moveq	#1,d0
	cmp.w	d2,d5
	beq.s	.on
	cmp.w	#$80,d2
	bne.s	.off
.on:	move.w	d2,d6
	moveq	#0,d0
.off:	move.b	d0,S_OFF(a2)
.m1:	lea	10(a2),a2
.m:	dbra	d3,.k
	move.w	d6,G_GUN(a5)
	bsr	w_changed
	movem.l	(sp)+,W_REGS
	rts

; d0.w = kind just launched (-1 : none) : the next missile of another kind (W ; 0x29b6f) ; after a launch : the same kind first.
w_next_missile:
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	lea	O_SLOTS(a5),a3
	move.b	(a3),d6			; n
	ext.w	d6
	move.w	G_MISSILES(a5),d5	; now
	cmp.w	#-1,d5
	bne.s	.next
	cmp.w	d5,d7
	beq.s	.any
	moveq	#0,d4
.s:	cmp.w	d6,d4
	bge.s	.any
	bsr.s	.at
	cmp.w	S_KIND(a2),d7
	beq.s	.take
	addq.w	#1,d4
	bra.s	.s
.any:	moveq	#0,d4
.s2:	cmp.w	d6,d4
	bge.s	.f
	bsr.s	.at
	bsr.s	.gun
	bne.s	.take
	addq.w	#1,d4
	bra.s	.s2
.next:	move.w	d5,d4
	bsr.s	.at
	move.l	a2,a4			; -> now
	move.w	d5,d4
	bsr.s	.one
	move.w	d4,d3			; start
.l:	cmp.w	d5,d4
	beq.s	.f
	bsr.s	.at
	bsr.s	.gun
	beq.s	.l1
	move.w	S_KIND(a2),d0
	cmp.w	S_KIND(a4),d0
	beq.s	.l1
	move.b	#1,S_OFF(a4)
.take:	clr.b	S_OFF(a2)
	move.w	d4,G_MISSILES(a5)
	bra.s	.f
.l1:	bsr.s	.one
	cmp.w	d3,d4
	bne.s	.l
.f:	bsr	w_changed
	movem.l	(sp)+,W_REGS
	rts
.at:	move.w	d4,d0			; a2 -> slot d4
	mulu.w	#10,d0
	lea	(a3,d0.w),a2
	rts
.gun:	move.b	S_CLASS(a2),d0		; Z = 1 : a gun
	ext.w	d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	rts
.one:	addq.w	#1,d4
	cmp.w	d6,d4
	blt.s	.o1
	moveq	#0,d4
.o1:	rts

; d0.w = ship : the guns chosen, all together (0x2f8e3).
w_fire_guns:
	movem.l	d6-d7/a2-a3,-(sp)
	move.w	d0,d7
	bsr	w_slots
	move.l	a0,a3
	lea	(a0),a2
	moveq	#0,d6
.l:	move.b	(a3),d0
	ext.w	d0
	cmp.w	d0,d6
	bge.s	.f
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	cmp.w	#8,$14(a0)
	bne.s	.n
	cmp.w	#11,S_KIND(a2)
	beq.s	.n
	tst.b	S_OFF(a2)
	bne.s	.n
	move.w	d6,d0
	move.w	d7,d1
	bsr	w_fire
	bmi.s	.f
.n:	lea	10(a2),a2
	addq.w	#1,d6
	bra.s	.l
.f:	movem.l	(sp)+,d6-d7/a2-a3
	rts

; d0.w = ship : a missile (0x2f821) ; the player's guided ones need a target locked -> d0.w = missile, -1.
w_fire_missile:
	movem.l	d5-d7/a2-a3,-(sp)
	move.w	d0,d7
	bsr	w_slots
	move.l	a0,a3
	lea	(a0),a2
	moveq	#0,d6
.l:	move.b	(a3),d0
	ext.w	d0
	cmp.w	d0,d6
	bge	.no
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class
	cmp.w	#11,$14(a0)
	bne.s	.n
	move.w	S_KIND(a2),d5
	tst.w	d7
	beq.s	.me
	cmp.w	#19,d5			; (torpedoes : on the big ships)
	bne.s	.go
	move.b	O_TARGET(a5,d7.w),d0
	ext.w	d0
	cmp.w	#13,O_TYPE(a5,d0.w*2)
	bge.s	.go
	bra.s	.n
.me:	tst.b	S_OFF(a2)
	bne.s	.n
	cmp.w	#16,d5
	beq.s	.lock
	cmp.w	#18,d5
	beq.s	.lock
	cmp.w	#19,d5
	bne.s	.go
.lock:	tst.w	G_LOCK(a5)
	beq.s	.go
	moveq	#0,d0			; "Need Lock" on the weapons screen
	bsr	rd_slot
	cmp.w	#1,d0
	bne	.no
	lea	$7d44(a5),a0
	moveq	#0,d0
	move.b	$8a85(a5),d0
	moveq	#3,d1
	bsr	rd_say_weapons
	bra	.no
.go:	move.w	d6,d0
	move.w	d7,d1
	bsr	w_fire
	bra.s	.f
.n:	lea	10(a2),a2
	addq.w	#1,d6
	bra	.l
.no:	moveq	#-1,d0
.f:	movem.l	(sp)+,d5-d7/a2-a3
	rts

; Space (0x612e) : the guns ; the screen goes from the navigation to the target.
w_trigger:
	cmp.w	#-1,O_SPIN(a5)
	bne.s	.f
	tst.w	O_ENERGY(a5)
	ble.s	.f
	moveq	#0,d0
	bsr	w_fire_guns
	cmp.b	#-1,O_TARGET(a5)
	beq.s	.f
	tst.w	G_VIEW(a5)
	bne.s	.f
	move.b	$46bf(a5),d0
	ext.w	d0
	cmp.w	#5,$46ae(a5,d0.w*2)
	bne.s	.f
	clr.b	$46bf(a5)
	move.w	#3,$46ae(a5)
.f:	rts
; Return (0x6ac9) : the missile chosen ; the missile camera on (F8) : followed (view 7, views.i).
w_missile_key:
	cmp.w	#-1,G_MISSILES(a5)
	beq.s	.f
	cmp.w	#-1,G_MISSILE(a5)
	bne.s	.f
	moveq	#0,d0
	bsr	w_fire_missile
	tst.w	d0
	bmi.s	.p
	cmp.w	#$14,O_W641E(a5,d0.w*2)
	bne.s	.p
	move.w	#-1,G_MISSILE(a5)
	rts
.p:	move.w	d0,G_MISSILE(a5)
	bmi.s	.f
	cmp.w	#$0100,$46da(a5)	; (the missile camera on, F8 : 46DA = 1, the PC's order ; the missile followed, view 7)
	bne.s	.f
	move.w	d0,d1
	moveq	#7,d0
	bra	change_seen
.f:	rts
; d0.w = PC code of G or W (0x6bb7, 0x6c81) : next gun, next missile, if the weapons screen is the one shown.
w_weapon_key:
	move.w	d0,-(sp)
	tst.l	$bd7a(a5)
	beq.s	.f0
	tst.w	G_VIEW(a5)
	bne.s	.f0
	moveq	#3,d0			; (0xd694(0, 1 or 2) : the screen may fail, a random draw each time)
	bsr	damaged
	tst.w	d0
	beq.s	.ok
	moveq	#0,d0
	bsr	vc_screen_fails
.f0:	addq.l	#2,sp
	rts
.ok:	PLAY	$608,G_PAN_SCREEN(a5),1,1
	move.w	(sp)+,d1
	move.b	$46be(a5),d0
	ext.w	d0
	cmp.w	#1,$46a6(a5,d0.w*2)
	bne.s	.f
	cmp.w	#$22,d1
	beq	w_next_gun
	bsr	lk_end
	moveq	#-1,d0
	bra	w_next_missile
.f:	rts

; --- destruction --------------------------------------------------------------------------------------
; d0.w = object, d1.w = by : its end (0x2e530) -> d0.w = 1 : it is the end of it. In the original two missiles side by side can
; destroy each other without end (G_DYING is cleared by each end of chain) until the stack goes over the data : here, the
; chain stops as a whole at the depth DEEPEST.
; d0.w = object -> Z = 0 : its image is in the view (0x42f60) : projected (SCREEN_X not HIDDEN), and its box, as SUPERTM's entry
; DF1E gives it, inside the clip of BD34 (w_box_seen : the display's, fly.s ; 0, the tests without images : projected only).
; Keeps every register but d0.
w_seen:
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d0.w*2)
	beq.s	.no
	tst.l	w_box_seen
	beq.s	.yes
	move.l	a0,-(sp)
	move.l	w_box_seen,a0
	jsr	(a0)			; (d0.w = object -> d0.w = 1 : seen)
	move.l	(sp)+,a0
	tst.w	d0
	rts
.yes:	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

w_destroy:
	movem.l	d6-d7,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	moveq	#2,d1			; cloak : none any more (objects over 49 : in an array of bytes, in the PC's order)
	cmp.w	#50,d7
	blo.s	.w
	lsl.w	#8,d1
.w:	move.w	d1,O_CLOAKED(a5,d7.w*2)
	tst.w	w_campaign		; (SO1, SO2)
	bne.s	.so
	tst.w	G_CHAIN(a5)
	beq.s	.a
	bsr.s	.clear
.a:	clr.w	G_CHAIN(a5)
	tst.b	G_DYING(a5,d7.w)
	bne	.yes			; (already at it)
	bra.s	.go
.so:	tst.w	G_CHAIN(a5)		; SO1 : G_CHAIN counts the depth ; the marks cleared at the first, an object already exploding
	bne.s	.so1			;  (state 9) left alone
	bsr.s	.clear
.so1:	addq.w	#1,G_CHAIN(a5)
	tst.b	G_DYING(a5,d7.w)
	bne.s	.so2
	move.w	d7,d0			; (any object : the PC's word, w_state_pc)
	bsr	w_state_pc
	cmp.w	#9,d0
	bne.s	.go
.so2:	subq.w	#1,G_CHAIN(a5)
	bra.s	.yes
.clear:	lea	G_DYING(a5),a0
	moveq	#NOBJ-1,d0
.z:	clr.b	(a0)+
	dbra	d0,.z
	rts
.go:
	tst.w	w_depth
	bne.s	.b
	clr.w	w_cut
.b:	tst.w	w_cut
	bne.s	.cut
	cmp.w	#DEEPEST,w_depth
	bhs.s	.cut
	move.b	#1,G_DYING(a5,d7.w)
	addq.w	#1,w_depth
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_destroyed
	subq.w	#1,w_depth
	tst.w	w_campaign
	bne.s	.so3
	move.w	#1,G_CHAIN(a5)
	bra.s	.e
.so3:	subq.w	#1,G_CHAIN(a5)
.e:	movem.l	(sp)+,d6-d7
	tst.w	d0
	rts
.cut:	move.w	#1,w_cut
.yes:	movem.l	(sp)+,d6-d7
	moveq	#1,d0
	rts

; d0.w = object i -> d0.w = the PC's word at STATE + 2 i : beyond the 10 ships, other arrays (state68.state_pc_layout) : bytes as
; the PC's, FUEL's longs (677A) in the 68000's order, the words at 67D5 to 67DB. Keeps the others.
w_state_pc:
	cmp.w	#10,d0
	bhs.s	.b
	move.w	O_STATE(a5,d0.w*2),d0
	rts
.b:	movem.l	d1/a0,-(sp)
	cmp.w	#20,d0
	blo.s	.pc
	cmp.w	#40,d0
	bhs.s	.c
	eor.w	#1,d0			; (in FUEL's long : the other half of the 68000's)
	move.w	O_STATE(a5,d0.w*2),d0
	bra.s	.f
.c:	cmp.w	#65,d0
	bhs.s	.odd
.pc:	move.w	O_STATE(a5,d0.w*2),d0	; (bytes as the PC's)
	ror.w	#8,d0
	bra.s	.f
.odd:	lea	O_STATE(a5,d0.w*2),a0	; (67D4 on : the words at 67D5 to 67DB in the 68000's order)
	bsr.s	.byte
	move.b	d1,d0
	addq.l	#1,a0
	bsr.s	.byte
	lsl.w	#8,d1
	move.b	d0,d1
	move.w	d1,d0
.f:	movem.l	(sp)+,d1/a0
	rts
.byte:	move.l	a0,d1			; d1.b = the PC's byte at a0
	sub.l	a5,d1
	cmp.w	#$67d5,d1
	blo.s	.by
	cmp.w	#$67dc,d1
	bhi.s	.by
	btst	#0,d1
	bne.s	.b1
	move.b	-1(a0),d1
	rts
.b1:	move.b	1(a0),d1
	rts
.by:	move.b	(a0),d1
	rts

; 0x2e589
w_destroyed:
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	cmp.w	#10,d7
	bhs	.a
	cmp.w	#5,O_SKILL(a5,d7.w*2)	; ace : a second life, then one chance in two each time
	bne	.a
	tst.b	$7166(a5,d7.w)
	bne.s	.half
	move.b	#1,$7166(a5,d7.w)
	move.w	d7,d0			; (a byte inside the words 7152 : in the PC's order)
	eor.w	#1,d0
	move.b	#-25,$715c(a5,d0.w)
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.l0
	move.w	#$15,$7012(a5,d7.w*2)
	bra.s	.l2
.l0:	cmp.w	#2,w_campaign		; (SO2 : 0x40d22 written in place, its stage and count cleared for all)
	bne.s	.l1
.l2:	clr.b	$7080(a5,d7.w)
	clr.w	$708a(a5,d7.w*2)
.l1:	move.b	O_WEAR(a5,d7.w),d0
	ext.w	d0
	ext.l	d0
	divs.w	#2,d0
	move.b	d0,O_WEAR(a5,d7.w)
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne	.no
	move.w	d7,d0
	moveq	#$1d,d1
	bsr	w_radio
	bra	.no
.half:	moveq	#1,d0
	bsr	w_rnd
	beq	.no
.a:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.b
	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq	.no
.b:	tst.w	d7
	bne.s	.c
	tst.w	G_MORTAL(a5)
	beq	.no
	move.w	#1,$cc9e(a5)
	tst.w	$86e6(a5)
	bne.s	.yes
	move.w	#4,G_PAUSE(a5)		; end of the flight : the player is dead
.yes:	moveq	#1,d0
	bra	.f
.c:	cmp.w	G_MISSILE(a5),d7
	bne.s	.d
	move.w	#-1,G_MISSILE(a5)
.d:	move.b	O_OWNER(a5,d6.w),d0
	cmp.b	#-1,d0
	beq.s	.e
	ext.w	d0
	move.w	d0,d6
.e:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.x
	cmp.w	#-1,d6
	beq.s	.g
	move.w	d7,d0
	move.w	d6,d1
	bsr.s	w_credit
	lea	$44f0(a5),a0		; points of the mission
	moveq	#8-1,d1
.p:	cmp.w	#4,(a0)
	bne.s	.p1
	move.b	2(a0),d0
	ext.w	d0
	cmp.w	O_PILOT(a5,d7.w*2),d0
	bne.s	.p1
	lea	O_PILOT(a5,d6.w*2),a1
	cmp.w	#50,d6			; (an asteroid : read beyond the ships, 50 and more among bytes)
	bge.s	.by
	addq.l	#1,a1
.by:	move.b	(a1),3(a0)
.p1:	lea	26(a0),a0
	dbra	d1,.p
.g:	cmp.w	#10,d7			; a ship of the wing whose pilot may eject (7170) : a fighter ejects (0x46890, eject.i)
	bhs.s	.x
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	beq.s	.x
	tst.b	$7170(a5,d7.w)
	beq.s	.x
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	bge.s	.no
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.x
	move.w	d7,d0
	bsr	ej_wingman
	moveq	#1,d0
	bra.s	.f
.x:	move.w	d7,d0
	bsr	w_explode
	moveq	#1,d0
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,W_REGS
	rts

; d0.w = ship destroyed, d1.w = by whom : score, victories of the pilots, music (0x2dfbf).
w_credit:
	bsr	snd_kill
	move.w	d1,a1
	cmp.w	#40,d1			; (an asteroid : read beyond the ships, in longs of the PC)
	blt.s	.own
	cmp.w	#60,d1
	bge.s	.own
	eor.w	#1,d1
.own:	move.w	O_SIDE(a5,d1.w*2),a0
	move.w	a1,d1
	cmp.w	O_SIDE(a5,d0.w*2),a0
	beq.s	.f
	cmp.w	#1,O_SIDE(a5,d0.w*2)
	bne.s	.v
	move.w	O_TYPE(a5,d0.w*2),a0
	move.w	O_W641E(a5,d0.w*2),d0
	sub.w	#$30,d0
	cmp.w	#14,a0
	bne.s	.s
	moveq	#$3a-$30,d0
.s:	cmp.w	#$3a-$30,d0
	bhi.s	.v
	move.b	.score(pc,d0.w),d0
	ext.w	d0
	add.w	d0,$4683(a5)
.v:	tst.w	d1
	bne.s	.p
	addq.b	#1,$cc88(a5)
.f:	rts
.p:	moveq	#0,d0
	move.w	O_PILOT(a5,d1.w*2),d1
.l:	cmp.w	$c1b6(a5,d0.w*2),d1
	bne.s	.n
	addq.b	#1,$cc92(a5,d0.w)
.n:	addq.w	#1,d0
	cmp.w	#8,d0
	blo.s	.l
	rts
.score:	dc.b	7,10,15,0,25,25,15,15,50,50,75,0

; d0.w = object : a ship begins to die (state 9) ; anything else becomes an explosion at once (0x2e2e7).
w_explode:
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	bsr	w_rec
	move.l	a0,a4
	move.w	O_TYPE(a5,d7.w*2),d6
	cmp.w	#12,d6
	bge.s	.ship
	cmp.w	#9,d6
	bne.s	.a
	move.w	#$380,O_SIZE(a5,d7.w*2)
.a:	move.w	$28(a4),d0
	move.w	d7,d1
	bsr	w_blast
	move.w	d7,d0
	moveq	#$24,d1
	cmp.w	#$13,O_W641E(a5,d7.w*2)
	bne.s	.k0
	moveq	#$26,d1			; (a torpedo)
	bra.s	.k
.k0:	cmp.w	#2,w_campaign		; (SO2 : a missile 40h becomes an explosion 41h)
	bne.s	.k
	cmp.w	#$40,O_W641E(a5,d7.w*2)
	bne.s	.k
	moveq	#$41,d1
.k:	move.b	O_OWNER(a5,d7.w),d2
	ext.w	d2
	bsr	w_create
	bra	.end
.ship:	moveq	#-1,d5			; the fighter that has this one for escort (0x408aa)
	cmp.w	#13,d6
	blt.s	.b
	move.w	d5,$cc90(a5)
	moveq	#0,d1
.es:	move.w	O_TYPE(a5,d1.w*2),d0
	cmp.w	#1,d0
	beq.s	.e1
	cmp.w	#12,d0
	blt.s	.e2
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.e2
.e1:	cmp.w	O_PILOT(a5,d1.w*2),d7
	bne.s	.e2
	move.w	d1,d5
	move.w	d1,$cc90(a5)
	bra.s	.b
.e2:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.es
.b:	cmp.w	#10,d7
	bhs.s	.c
	cmp.w	#5,O_SKILL(a5,d7.w*2)
	beq.s	.say
	cmp.w	#-1,d5
	beq.s	.b1
	cmp.w	$6edc(a5,d7.w*2),d5
	beq.s	.say
.b1:	cmp.w	#13,d6
	bge.s	.say
	bsr	w_rnd100
	cmp.w	#$28,d0
	bge.s	.c
.say:	moveq	#8,d1
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.say1
	moveq	#$1e,d1
.say1:	move.w	d7,d0
	bsr	w_radio
.c:	moveq	#0,d0
	move.w	O_PILOT(a5,d7.w*2),d1
.pi:	cmp.w	$c1b6(a5,d0.w*2),d1
	bne.s	.p1
	cmp.w	#7,d0
	beq.s	.p2
	or.b	#1,$cc89(a5,d0.w)
	bra.s	.p3
.p2:	or.b	#1,$cc91(a5)		; (the low byte of the word CC90 on the PC)
.p3:
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.p1
	move.w	#-1,G_WINGMAN(a5)
.p1:	addq.w	#1,d0
	cmp.w	#8,d0
	blo.s	.pi
	mulu.w	#60,d1			; (the PC's 16 bits : pilot -1, a ship without one, writes 75C9h)
	add.w	#$7605,d1
	and.l	#$ffff,d1
	cmp.w	#$75c9,d1		; (that byte : the high one of a word in the 68000's order, AI record 9)
	bne.s	.pm
	subq.w	#1,d1
.pm:	move.b	#3,(a5,d1.l)
	move.w	d7,d0
	moveq	#9,d1
	bsr	w_state
	bsr	w_agony
	move.w	d0,d4			; n
	move.w	d4,O_SPIN(a5,d7.w*2)
	move.w	d4,O_DEPART(a5,d7.w*2)
	cmp.w	#13,d6
	blt.s	.small
	moveq	#4-1,d3
.se:	move.w	d7,d0
	bsr	w_small
	dbra	d3,.se
	move.w	$26(a4),d0
	asr.w	#2,d0
	add.w	d4,d0
	move.w	d0,O_SPIN(a5,d7.w*2)
	add.w	d4,d4
	cmp.w	$b17a(a5),d4
	bge.s	.mx
	move.w	$b17a(a5),d4
.mx:	move.w	d4,O_DEPART(a5,d7.w*2)
	bra.s	.end
.small:	move.w	d7,d0
	bsr.s	w_fireball
	move.w	d7,d0			; (its class may have changed : the ship is its own explosion)
	bsr	w_rec
	move.w	$28(a0),d0
	move.w	d7,d1
	bsr	w_blast
.end:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.f
	SOUND	4,d7,10
.f:	movem.l	(sp)+,W_REGS
	rts
; d0.w = steps of a ship that dies : 8 if the images of the great explosion are there, else 4.
w_agony:
	moveq	#8,d0
	tst.l	$39b9(a5)
	bne.s	.f
	moveq	#4,d0
.f:	rts

; d0.w = ship : its explosion, its size in proportion (0x2e1dc ; the ship itself becomes it if no object is free).
w_fireball:
	movem.l	d2/d5-d7,-(sp)
	move.w	d0,d7
	move.w	O_SIZE(a5,d7.w*2),d6
	moveq	#$26,d5
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt.s	.a
	moveq	#$25,d5
.a:	bsr	w_free
	bpl.s	.b
	cmp.w	#$25,d5
	bne.s	.a1
	clr.l	O_POINTER(a5,d7.w*4)
.a1:	move.w	#-1,O_LOADED(a5,d7.w*2)
	bra.s	.c			; (d7 : the ship itself)
.b:	move.w	d0,d2
	move.w	d2,d1
	move.w	d7,d0
	bsr	copy_frame
	OVEC	O_POS,d7,a0
	OVEC	O_POS,d2,a1
	bsr	v_copy
	lea	O_SPEED-O_POS(a0),a0
	lea	O_SPEED-O_POS(a1),a1
	bsr	v_copy
	move.b	d7,O_OWNER(a5,d2.w)
	move.w	d2,d7
.c:	cmp.w	#$25,d5
	bne.s	.d
	SOUND	49,d7,10
.d:	move.w	d7,d0
	move.w	d5,d1
	move.b	O_OWNER(a5,d7.w),d2
	ext.w	d2
	bsr	w_create
	mulu.w	O_SIZE(a5,d7.w*2),d6
	asr.l	#8,d6
	move.w	d6,O_SIZE(a5,d7.w*2)
	movem.l	(sp)+,d2/d5-d7
	rts

; d0.w = big ship : a small explosion somewhere on it (0x2d11b).
w_small:
	movem.l	d2/d6-d7/a2,-(sp)
	lea	-12(sp),sp
	move.w	d0,d7
	bsr	w_free
	bmi.s	.f
	move.w	d0,d6
	moveq	#$26,d1
	move.w	d7,d2
	bsr	w_create
	move.w	O_SIZE(a5,d6.w*2),d0
	add.w	d0,O_SIZE(a5,d6.w*2)
	move.w	#6,O_SPIN(a5,d6.w*2)
	OVEC	O_SPEED,d7,a0
	OVEC	O_SPEED,d6,a1
	bsr	v_copy
	move.w	O_RADIUS(a5,d7.w*2),d0
	asr.w	#1,d0
	move.w	d0,d1
	asr.w	#1,d0
	move.l	sp,a2
	bsr	w_rvecr
	move.l	a2,a1
	OVEC	O_POS,d7,a0
	OVEC	O_POS,d6,a2
	bsr	v_add
.f:	lea	12(sp),sp
	movem.l	(sp)+,d2/d6-d7/a2
	rts

; d0.w = strength, d1.w = object i : its explosion hurts the ships and missiles near it : strength / distance2 (0x2e034).
w_blast:
	link	a6,#-24
	movem.l	W_REGS,-(sp)
	move.w	d0,d5
	move.w	d1,d6
	moveq	#0,d7			; j
.j:	cmp.w	d6,d7
	beq	.n
	move.w	O_TYPE(a5,d7.w*2),d4
	cmp.w	#11,d4
	blt	.n
	OVEC	O_POS,d7,a0
	OVEC	O_POS,d6,a1
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	sub.w	O_RADIUS(a5,d7.w*2),d0
	bpl.s	.a
	moveq	#0,d0
.a:	move.w	d0,d3			; distance
	cmp.w	#1000,d3
	bgt	.n
	cmp.w	#11,d4
	bne.s	.b
	cmp.w	#4,O_HELD(a5,d7.w*2)
	bne	.n
	move.w	O_SEEN(a5,d7.w*2),d0
	addq.w	#1,d0
	muls.w	#100,d0
	cmp.w	d3,d0
	blt	.n
.b:	moveq	#40,d0
	cmp.w	#750,d3
	bgt.s	.c
	moveq	#30,d0
	cmp.w	#500,d3
	bgt.s	.c
	move.w	d3,d0
	mulu.w	#17,d0
	divu.w	#500,d0
	addq.w	#8,d0
.c:	move.w	d5,d1
	ext.l	d1
	divs.w	d0,d1
	ext.l	d1
	divs.w	d0,d1
	move.w	d1,d3			; n
	cmp.w	#13,d4
	blt.s	.d
	cmp.w	#11,O_TYPE(a5,d6.w*2)	; (of the missiles, only the torpedoes hurt the big ships)
	bne.s	.d
	cmp.w	#$13,O_W641E(a5,d6.w*2)
	bne	.n
.d:	tst.w	d7
	bne.s	.e
	move.w	d3,d0
	add.w	d3,d3
	add.w	d0,d3
	asr.w	#2,d3
	cmp.w	#1,d3
	bge.s	.e
	moveq	#1,d3
.e:	cmp.w	#1,d3
	ble.s	.n
	move.l	a2,a0
	bsr	v_norm
	move.w	d3,d0
	ext.l	d0
	lsl.l	#8,d0
	lea	-24(a6),a2
	bsr	v_times
	move.l	a2,a0
	move.w	d7,d0
	bsr	w_blow
	move.w	d3,d0
	cmp.w	#$13,O_W641E(a5,d6.w*2)
	bne.s	.g
	lsl.w	#2,d0
	cmp.w	#2500,d0
	ble.s	.h
	move.w	#2500,d0
	bra.s	.h
.g:	cmp.w	#200,d0
	ble.s	.h
	move.w	#200,d0
.h:	lea	-12(a6),a0
	move.w	d7,d1
	move.w	d6,d2
	bsr	w_damage
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo	.j
	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; d0.w = ship at its end : 7 pieces, 8 sparks (0x2dc86). (0x2dbb6, end of the wave, mission : left out.)
w_death:
	movem.l	d2-d7/a2,-(sp)
	move.w	d0,d7
	bsr	w_rec
	move.w	C_ID(a0),d0		; its images in memory
	lea	$45bb(a5),a2
	moveq	#5-1,d1
.r:	cmp.w	(a2),d0
	beq.s	.r1
	lea	22(a2),a2
	dbra	d1,.r
.r1:	move.w	d7,d0
	bsr	w_remove
	moveq	#3,d0
	bsr	w_rnd
	mulu.w	#14,d0
	move.w	d0,d6
	moveq	#7-1,d5
.p:	bsr	w_free
	bmi.s	.sp
	move.w	d0,d4
	move.w	$7cd8(a5,d6.w),d1
	addq.w	#2,d6
	moveq	#-1,d2
	bsr	w_create
	cmp.w	#$20,O_W641E(a5,d4.w*2)
	bne.s	.p1
	move.l	$45cd-$45bb(a2),O_POINTER(a5,d4.w*4)
.p1:	move.w	#40,O_SPIN(a5,d4.w*2)
	bsr.s	.scat
	dbra	d5,.p
.sp:	moveq	#8-1,d5
.s:	bsr	w_free
	bmi.s	.f
	move.w	d0,d4
	bsr.s	.scat
	moveq	#3,d0
	bsr	w_rnd
	add.w	#16,d0
	move.w	d0,O_ANGLE(a5,d4.w*2)
	move.w	#4,O_TYPE(a5,d4.w*2)
	move.w	#$2f,O_W641E(a5,d4.w*2)
	move.b	#$2f,O_CLASS(a5,d4.w)
	move.w	#40,O_SPIN(a5,d4.w*2)
	dbra	d5,.s
.f:	moveq	#7,d0			; the next wave ? (the sparks : the original's register, mission.i)
	sub.w	d5,d0
	bsr	ms_wave_over
	movem.l	(sp)+,d2-d7/a2
	rts
.scat:					; d4 : around d7, its speed / 2 and another at random
	move.l	a2,-(sp)
	OVEC	O_POS,d4,a2
	moveq	#50,d0
	bsr	w_rvec
	OVEC	O_POS,d7,a0
	move.l	a2,a1
	bsr	v_add
	lea	O_SPEED-O_POS(a2),a2
	moveq	#25,d0
	bsr	w_rvec
	lea	O_SPEED-O_POS(a0),a0
	move.l	#$200,d0
	bsr	v_adddiv
	move.l	(sp)+,a2
	rts

; d0.w = object : a piece flies off it (0x2dab3(1, object)).
w_debris:
	movem.l	d2/d6-d7/a2,-(sp)
	move.w	d0,d7
	bsr	w_free
	bmi.s	.f
	move.w	d0,d6
	moveq	#2,d0
	bsr	w_rnd
	move.w	$7d10(a5,d0.w*2),d1
	move.w	d6,d0
	moveq	#-1,d2
	bsr	w_create
	move.w	#40,O_SPIN(a5,d6.w*2)
	OVEC	O_POS,d6,a2
	moveq	#10,d0
	bsr	w_rvec
	OVEC	O_POS,d7,a0
	move.l	a2,a1
	bsr	v_add
	lea	O_SPEED-O_POS(a2),a2
	moveq	#6,d0
	bsr	w_rvec
.f:	movem.l	(sp)+,d2/d6-d7/a2
	rts

; d0.w = asteroid, d1.w = n : one chance in n of breaking up ; else a splinter, one time in 8 (0x49c6b).
w_asteroid_hit:
	movem.l	d6-d7,-(sp)
	move.w	d0,d7
	move.w	d1,d0
	subq.w	#1,d0
	bsr	w_rnd
	bne.s	.one
	moveq	#1,d0
	bsr	w_rnd
	addq.w	#2-1,d0
	move.w	d0,d6
.s:	OVEC	O_SPEED,d7,a0
	move.w	d7,d0
	bsr.s	w_splinter
	dbra	d6,.s
	move.w	d7,d0
	moveq	#-1,d1
	bsr	w_destroy
	bra.s	.f
.one:	moveq	#7,d0
	bsr	w_rnd
	bne.s	.f
	lea	G_GAP(a5),a0
	move.w	d7,d0
	bsr.s	w_splinter
.f:	movem.l	(sp)+,d6-d7
	rts

; d0.w = asteroid, a0 = direction : a splinter (0x42fdc).
w_splinter:
	link	a6,#-12
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.l	a0,a3
	bsr	w_free
	bmi	.f
	move.w	d0,d6
	moveq	#$1c,d1
	move.w	d7,d2
	bsr	w_create
	move.w	#40,O_SPIN(a5,d6.w*2)
	move.l	a3,a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.w	O_RADIUS(a5,d7.w*2),d0
	asr.w	#1,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a0,a2
	bsr	v_times
	OVEC	O_FRONT,d6,a1
	bsr	v_copy
	move.l	a1,a4			; -> its front
	move.l	a0,a1
	OVEC	O_POS,d7,a0
	lea	O_POS-O_FRONT(a4),a2
	bsr	v_add
	move.w	d6,d0
	bsr	w_square
	lea	O_RIGHT-O_FRONT(a4),a2
	moveq	#1,d3
	bsr.s	.turn
	lea	O_TOP-O_FRONT(a4),a2
	moveq	#0,d3
	bsr.s	.turn
	OVEC	O_SPEED,d7,a0
	bsr	v_len
	bsr	w_whole
	move.w	d0,d3
	moveq	#5,d0
	bsr	w_rnd3
	add.w	d0,d3
	move.l	a4,a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.w	d3,d0
	ext.l	d0
	lsl.l	#8,d0
	lea	O_SPEED-O_FRONT(a4),a2
	bsr	v_times
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts
.turn:	movem.l	W_REGS,-(sp)		; 20 degrees at most
	moveq	#20,d0
	bsr	random_sign
	movem.l	(sp),W_REGS
	move.l	a2,a0
	move.l	a4,a1
	move.w	d3,d1
	bsr	flight_rotate
	movem.l	(sp)+,W_REGS
	move.w	d6,d0
	bra	w_square

; --- damage -------------------------------------------------------------------------------------------
; d0.w = +1 or -1, at most every 20 steps (0x2bb94, 0x2bbbd).
w_nerves:
	move.w	G_STEPS(a5),d1
	sub.w	G_NERVES_T(a5),d1
	cmp.w	#20,d1
	blt.s	.f
	add.w	G_NERVES(a5),d0
	bpl.s	.a
	moveq	#0,d0
.a:	cmp.w	#10,d0
	ble.s	.b
	moveq	#10,d0
.b:	move.w	d0,G_NERVES(a5)
	move.w	G_STEPS(a5),G_NERVES_T(a5)
.f:	rts

; a0 = direction (vector), d0.w = n, d1.w = ship i, d2.w = by : n of damage coming along it (0x2cb48) -> d0.w = 1 : destroyed.
w_damage:
	movem.l	W_REGS,-(sp)
	move.l	a0,a3
	move.w	d0,d5			; n
	move.w	d1,d7			; i
	move.w	d2,d6			; by
	move.b	O_OWNER(a5,d6.w),d4	; owner of by
	ext.w	d4
	tst.w	$939f(a5)
	beq.s	.b
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.a
	tst.w	d4
	bne.s	.a
	moveq	#9,d0
	bsr	w_rnd
	bne.s	.a
	moveq	#1,d0
	bsr.s	w_nerves
.a:	tst.w	d7
	bne.s	.b
	cmp.w	#-1,d4
	beq.s	.b
	cmp.w	#1,O_SIDE(a5,d4.w*2)
	bne.s	.b
	moveq	#5,d0
	bsr	w_rnd
	bne.s	.b
	moveq	#-1,d0
	bsr	w_nerves
.b:	tst.w	d7
	bne.s	.c
	tst.w	G_MORTAL(a5)
	beq	.no
.c:	lea	O_SHIELD(a5,d7.w*4),a0
	cmp.w	#1000,(a0)
	bge.s	.cap
	cmp.w	#1000,2(a0)
	blt.s	.d
.cap:	cmp.w	#-1,d6			; capital ship
	beq.s	.d
	move.w	O_W641E(a5,d6.w*2),d0
	cmp.w	#13,d0
	beq.s	.cap1
	cmp.w	#14,d0
	beq.s	.cap1
	cmp.w	#$13,d0
	bne	.no
.cap1:	cmp.w	#8,O_TYPE(a5,d6.w*2)	; the guns of a fighter do nothing to it (0x2ba89)
	bne.s	.d
	cmp.w	#12,O_TYPE(a5,d4.w*2)
	beq	.no
.d:	tst.w	d5
	beq	.no
	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq	.no
	move.w	O_TYPE(a5,d7.w*2),d0
	cmp.w	#11,d0
	blt	.no
	bne.s	.ship
	add.w	d5,O_HULL(a5,d7.w*2)	; a missile
	move.w	d7,d0
	bsr	w_rec
	move.w	$26(a0),d0
	cmp.w	#-1,d0
	beq	.no
	cmp.w	O_HULL(a5,d7.w*2),d0
	bgt	.no
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_destroy
	bra	.f
.ship:	cmp.w	#-1,d6
	beq.s	.e
	cmp.w	#-1,d4
	beq.s	.e
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.e
	cmp.w	#1,O_SIDE(a5,d4.w*2)
	bne.s	.e
	cmp.w	#13,O_TYPE(a5,d4.w*2)
	bge	.no
.e:	tst.w	d7
	bne.s	.g
	cmp.w	#4,G_VIEW(a5)
	bgt.s	.g
	move.w	#$30,G_FLASH(a5)	; the picture flashes red
.g:	cmp.w	#-1,d4
	beq.s	.h
	cmp.w	#12,O_TYPE(a5,d4.w*2)
	bne.s	.h
	move.w	O_SIDE(a5,d4.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	bne.s	.h
	move.w	#40,$70f8(a5,d4.w*2)
.h:	move.w	G_WINGMAN(a5),d3
	cmp.w	d3,d4
	bne.s	.h1
	addq.w	#1,$c41e(a5,d7.w*2)
.h1:	tst.w	d4
	bne.s	.h2
	addq.w	#2,$c4be(a5,d7.w*2)
.h2:	cmp.w	d3,d6
	bne.s	.h3
	tst.w	d7
	beq.s	.hs
.h3:	tst.w	d6
	bne.s	.i
	cmp.w	d3,d7
	bne.s	.i
.hs:	move.w	d3,d0
	moveq	#12,d1
	bsr	w_radio
.i:	cmp.w	#-1,d6
	beq.s	.k
	tst.w	d4
	bne.s	.k
	tst.w	O_SIDE(a5,d7.w*2)
	bne.s	.k
	move.w	O_BORN(a5,d6.w*2),d0
	cmp.w	$7c72(a5),d0
	beq.s	.k
	cmp.w	#11,O_TYPE(a5,d6.w*2)
	bne.s	.i1
	move.b	O_TARGET(a5,d6.w),d0
	cmp.b	d0,d7
	bne.s	.k
.i1:	move.w	d7,d0
	move.w	d6,d1
	bsr.s	w_friendly
.k:	move.l	a3,a0
	bsr	w_hurt			; (d4-d7)
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,W_REGS
	tst.w	d0
	rts

; d0.w = ship of the player's side hit by him, d1.w = shot : warned, then he is an enemy.
w_friendly:
	movem.l	d6-d7,-(sp)
	move.w	d0,d7
	move.w	O_BORN(a5,d1.w*2),d6
	bsr	w_enemy_near
	beq.s	.alone
	moveq	#12,d1
	bra.s	.say
.alone:	cmp.w	#1,O_SIDE(a5)
	beq	.f
	tst.w	$7c6a(a5)
	bne.s	.war
	move.w	#1,$7c6a(a5)
	moveq	#13,d1
.say:	move.w	d7,d0
	bsr	w_radio
	move.w	d6,$7c72(a5)
	bra.s	.f
.war:	move.w	d7,d0
	moveq	#14,d1
	bsr	w_radio
	move.w	d6,$7c72(a5)
	move.w	#1,O_SIDE(a5)
	move.w	#-1,G_WINGMAN(a5)
	moveq	#1,d0
.j:	tst.w	O_SIDE(a5,d0.w*2)
	bne.s	.n
	move.w	O_TYPE(a5,d0.w*2),d1
	cmp.w	#12,d1
	blt.s	.n
	bgt.s	.big
	move.w	#2,$6ec8(a5,d0.w*2)
	move.w	O_PILOT(a5),$6edc(a5,d0.w*2)
	move.w	#4,$6fe0(a5,d0.w*2)
	clr.b	O_TARGET(a5,d0.w)
	bra.s	.n
.big:	move.w	#-1,$6ec8(a5,d0.w*2)
	move.w	#16,O_HELD(a5,d0.w*2)
.n:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.j
.f:	movem.l	(sp)+,d6-d7
	rts
; d0.w != 0 (Z = 0) : an enemy within 30000 of the player (0x934c) ; w_enemy_near_r : within d1.w.
w_enemy_near:
	move.w	#30000,d1
; d1.w = radius (unsigned).
w_enemy_near_r:
	lea	O_POS(a5),a1
; a1 = place (kept), d1.w = radius : an enemy within it.
w_enemy_near_at:
	movem.l	d6-d7/a2,-(sp)
	move.w	d1,d6
	lea	-12(sp),sp
	moveq	#1,d7
.j:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.n
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.n
	OVEC	O_POS,d7,a0
	move.l	sp,a2
	bsr	v_sub
	move.l	a2,a0
	move.w	d6,d0
	bsr	w_near
	bne.s	.f
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.j
	moveq	#0,d0
.f:	lea	12(sp),sp
	movem.l	(sp)+,d6-d7/a2
	tst.w	d0
	rts

; Noise d0.w of a hit on the ship d7.w by d6.w, priority d1.w, 10 for the player : the shots only.
w_hit:	cmp.w	#-1,d6
	beq.s	.r
	cmp.w	#8,O_TYPE(a5,d6.w*2)
	bne.s	.r
	swap	d0
	move.w	d1,d0
	move.w	d7,d1
	bne	w_sound
	move.w	#10,d0
	bra	w_sound
.r:	rts

; a0 = direction, d5.w = n, d7.w = ship i, d6.w = by, d4.w = its owner : shield, armour, then the systems -> d0.w = 1 : destroyed.
w_hurt:	movem.l	d2-d3/d5/a2-a3,-(sp)
	move.l	a0,a3
	OVEC	O_FRONT,d7,a1
	bsr	v_dot
	sgt	d3			; side hit : 0 front, 1 rear
	and.w	#1,d3
	cmp.w	#1,O_CLOAKED(a5,d7.w*2)
	beq.s	.arm
	cmp.w	#$13,O_W641E(a5,d6.w*2)
	beq.s	.arm
	lea	O_SHIELD(a5,d7.w*4),a0
	cmp.w	#1000,(a0)
	bge.s	.arm
	cmp.w	#1000,2(a0)
	bge.s	.arm
	lea	(a0,d3.w*2),a0
	sub.w	(a0),d5
	bgt.s	.th
	neg.w	d5
	move.w	d5,(a0)
	moveq	#10,d0
	moveq	#1,d1
	bsr	w_hit
	bra	.no
.th:	clr.w	(a0)
.arm:	moveq	#9,d0
	moveq	#2,d1
	bsr	w_hit
	OVEC	O_RIGHT,d7,a1
	move.l	a3,a0
	bsr	v_dot
	cmp.l	#$b5,d0
	ble.s	.s1
	moveq	#3,d3
.s1:	cmp.l	#-$b5,d0
	bge.s	.s2
	moveq	#2,d3
.s2:	lea	O_ARMOUR(a5,d7.w*8),a0
	lea	(a0,d3.w*2),a0
	sub.w	(a0),d5
	bgt.s	.in
	neg.w	d5
	move.w	d5,(a0)
	bra	.no
.in:	clr.w	(a0)
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.a
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	bge.s	.a
	moveq	#1,d0
	bsr	w_rnd
	bne.s	.a
	move.w	d6,d0
	bsr	w_debris
.a:	moveq	#99,d0			; once in a hundred : a fatal hit of the player
	bsr	w_rnd
	bne.s	.sys
	tst.w	d4
	bne.s	.no			; (the original returns a word that it never wrote : 0 here)
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.a1
	move.w	d7,d0
	moveq	#$1d,d1
	bsr	w_radio
.a1:	move.w	d7,d0
	move.w	d6,d1
	bsr	w_destroy
	bra.s	.out
.sys:	tst.w	d7
	beq.s	.me
	bsr	w_systems
	bra.s	.out
.me:	bsr	w_systems_player
.out:	cmp.w	#1,d0
	bne.s	.f
	bsr.s	w_victory
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.o1
	tst.b	O_OWNER(a5,d6.w)
	bne.s	.o1
	moveq	#1,d0
	bsr	w_nerves
.o1:	cmp.w	G_WINGMAN(a5),d7
	bne.s	.o2
	moveq	#-1,d0
	bsr	w_nerves
.o2:	moveq	#1,d0
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,d2-d3/d5/a2-a3
	rts

; d7.w = ship destroyed, d6.w = by : what the winner says (0x2ca0d).
w_victory:
	movem.l	d4,-(sp)
	move.b	O_OWNER(a5,d6.w),d4
	ext.w	d4
	cmp.w	#-1,d4
	beq	.f
	cmp.w	#12,O_TYPE(a5,d4.w*2)
	blt	.f
	move.w	O_SIDE(a5,d4.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq	.f
	tst.w	d0
	beq.s	.ours
	cmp.w	#9,O_STATE(a5,d4.w*2)
	beq.s	.f
	moveq	#$1c,d1
	bra.s	.say
.ours:	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt.s	.a
	cmp.w	#9,O_STATE(a5,d4.w*2)
	beq.s	.a
	move.w	d4,d0
	moveq	#6,d1
	bsr	w_radio
.a:	cmp.w	G_WINGMAN(a5),d4
	beq.s	.b
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#$46,d0
	bge.s	.f
.b:	cmp.w	#9,O_STATE(a5,d4.w*2)
	beq.s	.f
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.f
	cmp.w	G_WINGMAN(a5),d4
	bne.s	.c
	move.w	$c41e(a5,d7.w*2),d0
	cmp.w	$c4be(a5,d7.w*2),d0
	bge.s	.c
	cmp.w	#11,O_TYPE(a5,d6.w*2)
	bne.s	.f
.c:	moveq	#5,d1
.say:	move.w	d4,d0
	bsr	w_radio
.f:	movem.l	(sp)+,d4
	rts

; d3.w = side, d5.w = n, d7.w = ship (not the player), d6.w = by, d4.w = its owner : the armour is through (0x2d23b) -> d0.w = 1 :
; destroyed. Destroys d5.
w_systems:
	movem.l	d2-d3/a3-a4,-(sp)
	move.w	d7,d0
	bsr	w_rec
	move.l	a0,a4
	move.w	O_W641E(a5,d6.w*2),d2
	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt	.fighter
	moveq	#3,d1			; a big ship : only its hull
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	beq.s	.enemy
	cmp.w	#13,d2
	beq.s	.o1
	cmp.w	#14,d2
	beq.s	.o1
	ext.l	d5
	divs.w	#10,d5
	cmp.w	#1,d5
	bge.s	.o1
	moveq	#1,d5
.o1:	add.w	d5,O_HULL(a5,d7.w*2)
	move.w	#1000,d0
	bsr	w_rnd
	cmp.w	#35,d0
	bge	.hull
	tst.w	d6
	beq	.hull
	tst.w	d4
	beq	.hull
	move.w	d7,d0
	moveq	#4,d1
	bsr	w_radio
	bra	.hull
.enemy:	tst.w	d4
	bne.s	.e1
	moveq	#1,d0
	bsr	w_nerves
.e1:	cmp.w	#13,d2
	beq.s	.e3
	cmp.w	#14,d2
	beq.s	.e3
	cmp.w	#$13,d2
	bne.s	.e2
	cmp.w	#100,d5
	ble.s	.e2
	move.w	$c53e(a5,d7.w*2),d5
	bra.s	.e3
.e2:	asr.w	#3,d5
	cmp.w	#1,d5
	bge.s	.e3
	moveq	#1,d5
.e3:	add.w	d5,O_HULL(a5,d7.w*2)
	move.w	d4,d5			; who shoots at it : its friends turn on him
	cmp.w	#-1,d5
	bne.s	.e4
	move.w	d6,d5
.e4:	cmp.w	#10,d5
	bhs.s	.hull
	move.w	d5,d0
	bsr	w_foe_near
	bne.s	.hull
	moveq	#0,d3			; (0x2d1d3)
.r:	cmp.w	#12,O_TYPE(a5,d3.w*2)
	blt.s	.r1
	cmp.w	#9,O_STATE(a5,d3.w*2)
	beq.s	.r1
	move.w	O_SIDE(a5,d3.w*2),d0
	cmp.w	O_SIDE(a5,d5.w*2),d0
	beq.s	.r1
	bsr	w_rnd100
	cmp.w	#50,d0
	bge.s	.r1
	move.b	d5,O_TARGET(a5,d3.w)
.r1:	addq.w	#1,d3
	cmp.w	#10,d3
	blo.s	.r
.hull:	move.w	$26(a4),d0
	cmp.w	O_HULL(a5,d7.w*2),d0
	ble	.end
	move.w	d7,d0
	bsr	w_small
	bra	.no
.fighter:
	ext.l	d5
	cmp.w	#5,O_SKILL(a5,d7.w*2)
	bne.s	.f1
	divs.w	#40,d5
	moveq	#3,d0
	moveq	#4,d1
	bsr	w_rnd3r
	cmp.w	#1,d5
	bge.s	.f0
	moveq	#1,d5
.f0:	cmp.w	d0,d5
	ble.s	.f2
	move.w	d0,d5
	bra.s	.f2
.f1:	divs.w	#6,d5
	cmp.w	#1,d5
	bge.s	.f2
	moveq	#1,d5
.f2:	add.w	d5,O_HULL(a5,d7.w*2)
.l:	tst.w	d5
	ble	.no
	moveq	#4,d0
	cmp.w	#1,d5
	bne.s	.draw
	cmp.b	#-1,$6e8c(a5,d7.w)
	bne.s	.got
.draw:	moveq	#9,d0
	bsr	w_rnd
.got:	move.w	.sys(pc,d0.w*2),d0
	jmp	.sys(pc,d0.w)
.sys:	dc.w	.s0-.sys,.s1-.sys,.s2-.sys,.s3-.sys,.s4-.sys,.s5-.sys,.s6-.sys,.s7-.sys,.s8-.sys,.l-.sys
.s8:	tst.w	d3			; transponder
	bne.s	.l
	cmp.b	#-1,O_FRIEND(a5,d7.w)
	beq.s	.l
	st	O_FRIEND(a5,d7.w)
	bra	.less
.s0:	move.w	d7,d0
	bsr	w_lose_control
	bne	.less
	tst.w	w_campaign		; (SO1, SO2 : a hit that finds no stabiliser left does not count)
	beq	.less
	bra	.l
.s6:	tst.w	d3
	bne.s	.l
	cmp.b	#5,$67ac(a5,d7.w)
	bge.s	.l
	addq.b	#1,$67ac(a5,d7.w)
	bra	.less
.s5:	tst.w	d3			; a weapon
	bne	.l
	move.w	d7,d0
	bsr	w_slots
	move.b	(a0),d0
	ble	.l
	ext.w	d0
	subq.w	#1,d0
	bsr	w_rnd
	move.w	d7,d1
	bsr	w_lose_weapon
	bra.s	.less
.s2:	cmp.w	#1,d3
	beq.s	.end
	bra	.l
.s3:	clr.l	O_SHIELD(a5,d7.w*4)
	clr.l	O_SHIELD_MAX(a5,d7.w*4)
	bra	.l
.s4:	addq.b	#1,O_WEAR(a5,d7.w)
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.s41
	tst.w	d4
	bne.s	.s41
	moveq	#1,d0
	bsr	w_nerves
.s41:	move.b	O_WEAR(a5,d7.w),d0
	ext.w	d0
	cmp.w	$26(a4),d0
	bgt.s	.end
	bra.s	.less
.s7:	cmp.w	#1,d3			; the tank
	bne	.l
	move.w	d7,d0
	bsr	w_leak
	bmi.s	.end
	bra.s	.less
.s1:	cmp.w	#1,d3
	bne	.l
	move.w	d7,d0
	moveq	#1,d1
	bsr	w_engine
.less:	subq.w	#1,d5
	bra	.l
.end:	move.w	d7,d0
	move.w	d6,d1
	bsr	w_destroy
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,d2-d3/a3-a4
	tst.w	d0
	rts
; d0.w = ship : a quarter of the fuel lost ; N = 1 : it burns (one chance in two, or an empty tank).
w_leak:	move.w	d0,-(sp)
	bsr	w_rec
	move.l	$22(a0),d1
	divs.l	#4,d1
	ext.l	d1
	move.w	(sp),d0
	sub.l	d1,O_FUEL(a5,d0.w*4)
	moveq	#1,d0
	bsr	w_rnd
	bne.s	.y
	move.w	(sp)+,d0
	tst.l	O_FUEL(a5,d0.w*4)
	rts
.y:	addq.l	#2,sp
	moveq	#-1,d0
	rts

; d0.w = ship i -> d0.w != 0 (Z = 0) : a ship of the other side within 10000 (0x40fd5).
w_foe_near:
	movem.l	d6-d7,-(sp)
	move.w	d0,d7
	move.w	#-1,$440a(a5)
	moveq	#0,d6
.j:	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d6.w*2)
	beq.s	.n
	move.w	O_SIDE(a5,d6.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.n
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	move.w	d0,G_RANGE(a5)
	cmp.w	#10000,d0
	bge.s	.n
	move.w	d6,$440a(a5)
	movem.l	(sp)+,d6-d7
	moveq	#1,d0
	rts
.n:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.j
	movem.l	(sp)+,d6-d7
	moveq	#0,d0
	rts

; d0.w = ship : a stabiliser lost, of 4 (0x2d0a9) ; it may spin, 30 to 50 steps ; the player without any left : the end.
; -> d0.w (Z), its result (SO1 looks at it) : the count if none was left (0 or less), 0 when another ship's reaches 0, -1 the
; player's, else the count left.
w_lose_control:
	tst.b	O_STABLE(a5,d0.w)
	ble.s	.n
	subq.b	#1,O_STABLE(a5,d0.w)
	bne.s	.a
	tst.w	d0
	bne.s	.z
	tst.w	G_MORTAL(a5)
	beq.s	.m
	tst.w	$86e6(a5)
	bne.s	.m
	move.w	#4,G_PAUSE(a5)
.m:	moveq	#-1,d0
	rts
.z:	moveq	#0,d0
	rts
.n:	move.b	O_STABLE(a5,d0.w),d0
	ext.w	d0
	rts
.a:	move.w	d0,-(sp)		; (the ship : its count, the result)
	move.w	d7,-(sp)
	move.w	d0,d7
	bsr	w_recovers
	bne.s	.e
	tst.w	d7
	beq.s	.e
	moveq	#20,d0
	bsr	w_rnd
	add.w	#30,d0
	move.w	d0,O_SPIN(a5,d7.w*2)
	move.w	d7,d0
	moveq	#8,d1
	bsr	w_state
.e:	move.w	(sp)+,d7
	move.w	(sp)+,d0
	move.b	O_STABLE(a5,d0.w),d0
	ext.w	d0
	rts

; d0.w = ship, d1.w = +1 or -1 : damage of its engines, 0 to 3 (0xd899).
w_engine:
	add.b	O_ENGINES(a5,d0.w),d1
	cmp.b	#3,d1
	ble.s	.a
	moveq	#3,d1
.a:	tst.b	d1
	bpl.s	.b
	moveq	#0,d1
.b:	move.b	d1,O_ENGINES(a5,d0.w)
	bra	w_speed_limit

; d0.w = system of the player, d1.b = n, a0 = most : damage + n, up to most (0x9c63) -> d0.b = its damage.
w_system:
	move.l	d2,-(sp)
	move.w	d0,-(sp)
	move.w	a0,d2
	add.b	DAMAGE(a5,d0.w),d1
	cmp.b	d2,d1
	ble.s	.a
	move.b	d2,d1
.a:	move.b	d1,DAMAGE(a5,d0.w)
	bsr	damaged			; (the interference of the screens : left out)
	moveq	#0,d0			; "%s HIT" when screen 0 shows the weapons or the damage
	bsr	rd_slot
	subq.w	#1,d0
	cmp.w	#1,d0
	bhi.s	.m
	move.w	(sp),d0
	lea	w_s_hit,a0
	moveq	#5,d1
	bsr	rd_say_system
.m:	move.w	(sp)+,d1
	move.l	(sp)+,d2
	move.b	DAMAGE(a5,d1.w),d0
	rts
SYSTEM	macro				; system, n, most
	moveq	#\1,d0
	moveq	#\2,d1
	move.w	#\3,a0
	bsr	w_system
	endm

; d3.w = side, d5.w = n, d6.w = by, d4.w = its owner : the player's ship (0x2d6c9) : systems drawn from a table (7C74 : 10 words
; per kind of hit) -> d0.w = 1 : destroyed. Destroys d5.
w_systems_player:
	movem.l	d2-d3/d7/a3-a4,-(sp)
	move.w	O_TYPE(a5,d6.w*2),d0
	moveq	#4,d2			; kind of hit, d1 : n / 2^d1
	moveq	#7,d1
	cmp.w	#9,d0
	beq.s	.n
	cmp.w	#12,d0
	bge.s	.n
	moveq	#0,d2
	moveq	#4,d1
	cmp.w	#8,d0
	beq.s	.a
	moveq	#1,d2
	moveq	#5,d1
.a:	cmp.w	#1,d3
	bne.s	.n
	addq.w	#2,d2
.n:	asr.w	d1,d5
	cmp.w	#1,d5
	bge.s	.b
	moveq	#1,d5
.b:	mulu.w	#20,d2
	lea	$7c74(a5),a3
	lea	(a3,d2.w),a3
	moveq	#10,d0
	bsr	w_rnd
	move.w	d0,d7			; luck
	add.w	d5,O_HULL(a5)
	cmp.w	#1,d5
	ble.s	.c
	moveq	#-1,d0
	bsr	w_nerves
	moveq	#3,d0			; (image of the cockpit hit)
	bsr	w_rnd
.c:	moveq	#0,d0
	bsr	w_rec
	move.l	a0,a4
.l:	tst.w	d5
	ble	.no
	subq.w	#1,d5
	moveq	#9,d0
	bsr	w_rnd
	move.w	(a3,d0.w*2),d0
	cmp.w	#8,d0
	bhi.s	.l
	move.w	.sys(pc,d0.w*2),d0
	jmp	.sys(pc,d0.w)
.sys:	dc.w	.s0-.sys,.s1-.sys,.s2-.sys,.s3-.sys,.s4-.sys,.s5-.sys,.s6-.sys,.s7-.sys,.s8-.sys
.again:	addq.w	#1,d5			; (a system of the other side : drawn again)
	bra.s	.l
.s8:	tst.w	d3
	bne.s	.again
	cmp.w	#7,d7
	bge.s	.s81
	SYSTEM	4,2,3
	cmp.b	#4,DAMAGE+4(a5)
	blt.s	.l
	st	O_FRIEND(a5)
	bra.s	.l
.s81:	SYSTEM	5,4,4
	bra.s	.l
.s0:	cmp.w	#4,d7
	bge.s	.s01
	moveq	#0,d0
	bsr	w_lose_control
	bra	.l
.s01:	cmp.w	#7,d7
	bge.s	.s02
	SYSTEM	7,2,4
	bra	.l
.s02:	SYSTEM	6,4,4
	bra	.l
.s6:	tst.w	d3
	bne.s	.again
	cmp.b	#5,$67ac(a5)
	bge	.l
	addq.b	#1,$67ac(a5)
	SYSTEM	3,1,3
	bra	.l
.s5:	tst.w	d3			; a weapon (the original first asks whether it is the last gun : never the answer)
	bne	.again
	move.b	O_SLOTS(a5),d0
	cmp.b	#1,d0
	ble	.l
	ext.w	d0
	subq.w	#1,d0
	bsr	w_rnd
	moveq	#0,d1
	bsr	w_lose_weapon
	lea	$7d1c(a5),a0		; "Weapon destroyed"
	bsr	.say
	bra	.l
.say:	moveq	#0,d0
	move.b	$8a86(a5),d0
	moveq	#8,d1
	bra	rd_say_weapons
.s2:	cmp.w	#1,d3
	bne	.again
	moveq	#3,d0
	bsr	w_rnd
	beq	.end
	SYSTEM	1,1,4
	cmp.b	#4,d0
	beq	.end
	bra	.l
.s3:	cmp.w	#9,d7
	bge.s	.s31
	SYSTEM	2,1,4
	move.w	$df(a4),d0		; a quarter of the shields of the class less (0x2d5b8 ; the second line starts from
	lea	O_SHIELD_MAX(a5),a0	;  the first word : kept)
	bsr.s	.weak
	move.w	$e1(a4),d0
	bsr.s	.weak1
	bra	.l
.s31:	SYSTEM	8,2,4
	bra	.l
.weak:	move.w	O_SHIELD_MAX(a5),d1
	asr.w	#2,d0
	sub.w	d0,d1
	bpl.s	.w1
	moveq	#0,d1
.w1:	move.w	d1,(a0)+
	rts
.weak1:	bra.s	.weak
.s4:	addq.b	#1,O_WEAR(a5)
	move.b	O_WEAR(a5),d0
	cmp.b	#1,d0
	bne.s	.s41
	moveq	#0,d0
	bsr	w_lose_control
	bne.s	.s40
	tst.w	w_campaign		; (SO1, SO2 : as in w_systems)
	bne	.l
.s40:	subq.w	#1,d5
	bra	.l
.s41:	ext.w	d0
	cmp.w	$26(a4),d0
	bgt.s	.end
	bra	.l
.s7:	moveq	#0,d0
	bsr	w_leak
	bmi.s	.end
	lea	$7d2d(a5),a0		; "Fuel tanks hit"
	bsr	.say
	bra	.l
.s1:	cmp.w	#1,d3
	bne	.again
	SYSTEM	0,1,3
	moveq	#0,d0
	moveq	#1,d1
	bsr	w_engine
	bra	.l
.end:	moveq	#0,d0
	move.w	d6,d1
	bsr	w_destroy
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,d2-d3/d7/a3-a4
	tst.w	d0
	rts

; --- collisions ---------------------------------------------------------------------------------------
; d0.w = object i : what it touches (0x49ce9).
w_collision:
	link	a6,#-24
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	OVEC	O_POS,d7,a3		; first object touched (0xef6c) ; G_GAP : vector to it (to the last one looked at)
	move.w	O_TYPE(a5,d7.w*2),d5
	lea	O_TYPE(a5),a4
	lea	O_POS(a5),a1
	moveq	#0,d6			; j
.j:	cmp.w	#8,(a4)+
	blt.s	.n
	cmp.w	d6,d7
	beq.s	.n
	move.l	a3,a0
	lea	G_GAP(a5),a2
	exg	a0,a1
	bsr	v_sub
	exg	a0,a1
	move.w	O_RADIUS(a5,d6.w*2),d0
	add.w	O_RADIUS(a5,d7.w*2),d0
	cmp.w	#12,d5
	bne.s	.r
	cmp.w	-2(a4),d5
	bne.s	.r
	asr.w	#1,d0
.r:	move.l	a2,a0
	bsr	w_near			; (keeps a1 : v_len)
	bne.s	.hit
.n:	lea	12(a1),a1
	addq.w	#1,d6
	cmp.w	#NVIEW,d6
	blo.s	.j
	st	O_AIMED(a5,d7.w)
	bra	.f
.hit:	tst.w	$c2(a5)
	bne.s	.a
	tst.w	d6
	beq	.f
	tst.w	d7
	beq	.f
.a:	move.l	a2,a0
	bsr	v_norm
	OVEC	O_SPEED,d7,a0		; v = the speed of i seen from j, normalised
	OVEC	O_SPEED,d6,a1
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_norm
	move.w	O_TYPE(a5,d6.w*2),d4	; type of j ; d5 : of i
	move.b	O_OWNER(a5,d7.w),d3
	ext.w	d3
	cmp.w	#8,d5
	bne.s	.t9
	cmp.w	d3,d6			; a shot
	beq	.f
	cmp.w	#8,d4
	beq	.f
	move.l	a2,a0
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_shot_hits
	bra	.f
.t9:	cmp.w	#9,d5
	bne.s	.t10
	cmp.w	#9,d4			; two asteroids
	bne	.f
	move.w	d7,d0
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.rem
	moveq	#0,d1
	bsr	w_asteroid_hit
	bra	.f
.rem:	bsr	w_remove
	bra	.f
.t10:	cmp.w	#10,d5
	bne.s	.t11
	cmp.w	d3,d6			; a mine
	beq	.f
	tst.b	O_LAUNCHED(a5,d7.w)
	bgt	.f
	move.w	d7,d0
	bsr	w_seen
	bne.s	.boom
	move.w	d7,d0
	tst.w	G_VIEW(a5)
	beq.s	.rem
	tst.w	d6
	bne.s	.rem
.boom:	move.w	d7,d0
	move.w	d7,d1
	bsr	w_destroy
	bra	.f
.t11:	cmp.w	#11,d5
	bne.s	.t12
	cmp.w	d3,d6			; a missile
	bne.s	.mis
	tst.b	O_LAUNCHED(a5,d7.w)
	bgt	.f
.mis:	move.w	d7,d0
	bsr	w_rec
	move.w	$1c(a0),d1
	OVEC	O_SPEED,d7,a0
	move.w	d1,d0
	ext.l	d0
	lsl.l	#8,d0
	lea	-24(a6),a2
	bsr	v_times
	lea	G_GAP(a5),a0
	bsr	v_neg
	move.l	a2,a1
	move.w	d6,d0
	bsr	w_push
	move.w	d7,d0
	move.w	d7,d1
	bsr	w_destroy
	OVEC	O_SPEED,d7,a0
	bsr	v_zero
	bra.s	.f
.t12:	cmp.w	#12,d5
	blt.s	.f
	cmp.w	#14,d5
	bgt.s	.f
	cmp.w	#9,d4			; a ship : asteroids, mines not seen : removed
	beq.s	.gone
	cmp.w	#10,d4
	bne.s	.bump
	cmp.b	#-1,O_OWNER(a5,d6.w)
	bne.s	.bump
.gone:	move.w	d6,d0
	bsr	w_seen
	bne.s	.bump
	tst.w	G_VIEW(a5)
	beq.s	.gone1
	tst.w	d7
	beq.s	.bump
.gone1:	move.w	d6,d0
	bsr	w_remove
.bump:	move.w	O_TYPE(a5,d6.w*2),d0
	cmp.w	#9,d0
	beq.s	.b1
	cmp.w	#12,d0
	blt.s	.f
.b1:	cmp.b	O_AIMED(a5,d7.w),d6
	beq.s	.f
	lea	-12(a6),a0
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_bounce
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; d0.w = object that hits the player : which of the lights around the cockpit : above, below, behind, front, left, right.
w_hit_light:
	link	a6,#-24
	movem.l	W_REGS,-(sp)
	OVEC	O_POS,d0,a0
	lea	O_POS+12*CAM(a5),a1
	lea	-12(a6),a2
	bsr	v_sub
	move.l	a2,a0
	lea	-24(a6),a2
	moveq	#CAM,d0
	bsr	v_frame
	move.l	a2,a0
	bsr	spherical		; d1 = azimuth, d2 = elevation
	moveq	#2,d0
	cmp.w	#-45,d2
	ble.s	.p
	moveq	#4,d0
	cmp.w	#45,d2
	bge.s	.p
	moveq	#3,d0
	tst.w	d1
	bmi.s	.l
	moveq	#5,d0
	bra.s	.r
.l:	neg.w	d1
.r:	cmp.w	#45,d1
	bge.s	.r1
	moveq	#1,d0
.r1:	cmp.w	#135,d1
	ble.s	.p
	moveq	#0,d0
.p:	mulu.w	#6,d0
	lea	G_LIGHTS(a5),a0
	move.w	#$38,(a0,d0.w)
	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; a0 = v, d0.w = shot i, d1.w = object j : damage in proportion to the time it has left ; it becomes a flash.
w_shot_hits:
	link	a6,#-12
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	move.l	a0,a3
	move.b	O_OWNER(a5,d7.w),d5
	ext.w	d5
	cmp.w	#11,O_TYPE(a5,d6.w*2)
	blt	.flash
	tst.w	d6
	bne.s	.a
	move.w	d7,d0
	bsr	w_hit_light
.a:	move.b	d5,$6720(a5,d6.w)
	addq.b	#4,$709e(a5,d6.w)
	tst.b	O_710C(a5,d7.w)
	beq.s	.b
	addq.w	#4,$7152(a5,d6.w*2)
.b:	move.w	O_HULL(a5,d7.w*2),d4	; n
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#9,d0
	beq.s	.c
	cmp.w	#14,d0
	beq.s	.c
	move.w	d7,d0
	bsr	w_rec
	move.w	O_SPIN(a5,d7.w*2),d0
	ext.l	d0
	divs.w	$24(a0),d0
	addq.w	#1,d0
	asr.w	#1,d4
	muls.w	d0,d4
.c:	tst.w	O_SIDE(a5,d6.w*2)
	bne.s	.d
	bsr	w_difficulty
	cmp.w	#70,d0
	bge.s	.c1
	moveq	#70,d0
.c1:	cmp.w	#150,d0
	ble.s	.c2
	move.w	#150,d0
.c2:	muls.w	d0,d4
	ext.l	d4			; (16 bits)
	divs.w	#100,d4
.d:	OVEC	O_SPEED,d7,a0
	lea	-12(a6),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	v_norm
	move.w	d4,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a0,a2
	bsr	v_times
	lea	G_GAP(a5),a0
	bsr	v_neg
	move.l	a2,a1
	move.w	d6,d0
	bsr	w_push
	move.w	#1,$939f(a5)
	move.l	a3,a0
	move.w	d4,d0
	move.w	d6,d1
	move.w	d7,d2
	bsr	w_damage
	clr.w	$939f(a5)
.flash:	move.w	O_SIZE(a5,d7.w*2),d4
	move.w	d7,d0
	moveq	#$27,d1
	move.w	d5,d2
	bsr	w_create
	add.w	d4,d4
	move.w	d4,O_SIZE(a5,d7.w*2)
	OVEC	O_SPEED,d6,a0
	OVEC	O_SPEED,d7,a1
	bsr	v_copy
	cmp.w	#9,O_TYPE(a5,d6.w*2)
	bne.s	.f
	move.w	d6,d0
	moveq	#3,d1
	bsr	w_asteroid_hit
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts

; a0 = v, d0.w = ship i, d1.w = ship or asteroid j : they part, exchange speed, turn, hurt each other.
BN_V		equ	-12		; v (copy)
BN_GAP		equ	-24
BN_PI		equ	-36		; part of the speed of i along the gap, of j, what is left of each
BN_PJ		equ	-48
BN_XI		equ	-60
BN_XJ		equ	-72
BN_REL		equ	-84
BN_T		equ	-96
BN_TURN		equ	-100
BN_MA		equ	-102		; masses
BN_MB		equ	-104
w_bounce:
	link	a6,#-104
	movem.l	W_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	lea	BN_V(a6),a1
	bsr	v_copy
	move.w	d7,d0
	bsr	w_rec
	move.w	$1c(a0),BN_MA(a6)
	move.w	d6,d0
	bsr	w_rec
	move.w	$1c(a0),BN_MB(a6)
	SOUND	28,d7,10
	move.b	d7,O_AIMED(a5,d6.w)
	move.b	d6,O_AIMED(a5,d7.w)
	lea	G_GAP(a5),a0
	lea	BN_GAP(a6),a1
	bsr	v_copy
	bsr	v_len			; j at the distance of contact
	move.l	d0,d1
	move.w	O_RADIUS(a5,d7.w*2),d0
	ext.l	d0
	move.w	O_RADIUS(a5,d6.w*2),d2
	ext.l	d2
	add.l	d2,d0
	lsl.l	#8,d0
	bsr	v_fdiv
	cmp.l	#$7d000,d0
	ble.s	.d
	move.l	#$7d000,d0
.d:	lea	BN_GAP(a6),a0
	lea	BN_T(a6),a2
	bsr	v_times
	move.l	a2,a1
	OVEC	O_POS,d7,a0
	OVEC	O_POS,d6,a2
	bsr	v_add
	OVEC	O_SPEED,d7,a0
	move.l	a0,a3			; a3, a4 : speeds of i, j
	lea	BN_GAP(a6),a1
	lea	BN_PI(a6),a2
	bsr	v_part
	move.l	a2,a1
	lea	BN_XI(a6),a2
	bsr	v_sub
	OVEC	O_SPEED,d6,a0
	move.l	a0,a4
	lea	BN_GAP(a6),a1
	lea	BN_PJ(a6),a2
	bsr	v_part
	lea	BN_PI(a6),a0
	move.l	a2,a1
	lea	BN_REL(a6),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	asr.l	#8,d0
	muls.w	d0,d0
	asr.w	#1,d0
	move.w	d0,d5			; damage
	move.w	BN_MA(a6),d0
	ext.l	d0
	move.w	BN_MB(a6),d1
	ext.l	d1
	sub.l	d1,d0
	bsr	.share
	lea	BN_T(a6),a2		; what i gets
	bsr	v_times
	move.l	a2,a0
	lea	BN_PJ(a6),a1
	bsr	v_add
	bsr	v_len
	move.l	d0,d1
	move.w	BN_MA(a6),d0
	ext.l	d0
	muls.l	#$600,d0
	bsr	v_fmul
	add.l	#$a00,d0
	move.l	d0,BN_TURN(a6)
	move.l	a3,a0
	bsr	.slow
	ble.s	.i1
	lea	BN_T(a6),a0
	move.l	a3,a1
	move.l	a3,a2
	bsr	v_add
.i1:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.j
	lea	BN_XI(a6),a0
	bsr	.force
	move.l	a0,a1
	lea	BN_GAP(a6),a0
	move.w	d7,d0
	bsr	w_twist
	lea	BN_V(a6),a0
	bsr	v_neg
	cmp.w	#$33,O_W641E(a5,d7.w*2)
	bne.s	.i2
	cmp.w	#9,O_TYPE(a5,d6.w*2)
	bne.s	.i2
	ext.l	d5
	divs.w	#2,d5
.i2:	move.w	d5,d0
	move.w	d7,d1
	move.w	d6,d2
	bsr	w_damage
	lea	BN_V(a6),a0
	bsr	v_neg
.j:	move.l	a4,a0
	lea	BN_PJ(a6),a1
	lea	BN_XJ(a6),a2
	bsr	v_sub
	move.w	BN_MA(a6),d0
	ext.l	d0
	add.l	d0,d0
	bsr	.share
	lea	BN_T(a6),a2
	bsr	v_times
	move.l	a2,a0
	lea	BN_PJ(a6),a1
	bsr	v_add
	move.w	d6,d0
	move.l	a3,a0			; (the speed of i : kept)
	bsr	.slow1
	ble.s	.j1
	lea	BN_T(a6),a0
	move.l	a4,a1
	move.l	a4,a2
	bsr	v_add
.j1:	cmp.w	#12,O_TYPE(a5,d6.w*2)
	bne.s	.wall
	lea	BN_XJ(a6),a0
	bsr	.force
	lea	G_GAP(a5),a0
	bsr	v_neg
	lea	BN_XJ(a6),a1
	move.w	d6,d0
	bsr	w_twist
	lea	BN_V(a6),a0
	move.w	d5,d0
	move.w	d6,d1
	move.w	d7,d2
	bsr	w_damage
.wall:	cmp.w	#13,O_TYPE(a5,d6.w*2)	; a big ship : a wall
	blt.s	.f
	OVEC	O_POS,d7,a0
	move.l	a3,a1
	move.l	a0,a2
	bsr	v_sub
	clr.l	O_SETPOINT(a5,d7.w*4)
	move.l	a4,a0
	move.l	a3,a1
	bsr	v_copy
.f:	movem.l	(sp)+,W_REGS
	unlk	a6
	rts
.share:	lsl.l	#8,d0			; d0 x 256 / sum of the masses, 1/4 to 4 -> d0, a0 -> BN_REL
	move.w	BN_MA(a6),d1
	ext.l	d1
	move.w	BN_MB(a6),d2
	ext.l	d2
	add.l	d2,d1
	divs.l	d1,d0
	cmp.l	#$40,d0
	bge.s	.q1
	moveq	#$40,d0
.q1:	cmp.l	#$400,d0
	ble.s	.q2
	move.l	#$400,d0
.q2:	lea	BN_REL(a6),a0
	rts
.slow:	move.w	d7,d0			; a0 = speed, d0.w = ship : > 0 : below its maximum
.slow1:	move.w	O_VMAX(a5,d0.w*2),d2
	sub.w	#10,d0			; (an asteroid : a word after the table, of an array of bytes : then in the PC's order ;
	bmi.s	.v			;  the bits : state68.VMAX_PC)
	move.l	#$fe007c00,d1
	cmp.w	#32,d0
	blo.s	.b
	move.l	#$0003e007,d1
	sub.w	#32,d0
.b:	btst	d0,d1
	beq.s	.v
	ror.w	#8,d2
.v:	bsr	v_len
	asr.l	#8,d0
	cmp.w	d0,d2
	rts
.force:	bsr	v_norm			; a0 : the other way round, of length BN_TURN
	bsr	v_neg
	move.l	BN_TURN(a6),d0
	move.l	a0,a2
	bra	v_times

; --- missiles, mines in flight -------------------------------------------------------------------------
; d0.w = missile (0x4a6e0) : one step in 4, each step for the player's : angles to its target ; its set point.
w_pilot_missile:
	movem.l	d5-d7,-(sp)
	move.w	d0,d7
	moveq	#3,d1
	and.w	G_STEPS(a5),d1
	beq.s	.a
	cmp.w	G_MISSILE(a5),d7
	bne	.f
.a:	move.b	O_TARGET(a5,d7.w),d1
	cmp.b	#-1,d1
	beq.s	.b
	ext.w	d1
	bsr	w_facing
.b:	move.w	O_W641E(a5,d7.w*2),d6
	sub.w	#15,d6
	beq.s	.ahead
	subq.w	#1,d6
	beq.s	.heat
	subq.w	#1,d6
	beq	.friend
	subq.w	#1,d6
	beq.s	.to
	subq.w	#1,d6
	beq.s	.to
	subq.w	#1,d6
	bne	.f
	bra	.decoy
.to:	lea	G_TO(a5),a0
.aim:	move.w	d7,d0
	bsr	w_aim
.ahead:	move.w	d7,d0
	bsr	w_full_ahead
	bra	.f
.heat:	moveq	#0,d1			; heat seeker (0x3e702) : a decoy, else its target while it is ahead
	bsr	.decoys
	bpl	.lure
	cmp.b	#-1,O_TARGET(a5,d7.w)
	beq.s	.hot
	tst.w	G_AHEAD(a5)
	bpl.s	.to
.hot:	st	O_TARGET(a5,d7.w)	; else the hottest engine seen from behind
	clr.b	G_FOUND_N(a5)
	moveq	#0,d6
.h:	cmp.w	d6,d7
	beq.s	.h1
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt.s	.h1
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_facing
	cmp.w	#9000,G_RANGE(a5)
	bge.s	.h1
	tst.w	G_AHEAD(a5)
	ble.s	.h1
	tst.w	G_SEEN_FROM(a5)
	bpl.s	.h1
	bsr	.found
.h1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.h
	bsr	w_sort
	moveq	#3,d1			; heat : 3 to 1
	move.b	G_FOUND_N(a5),d6
	beq.s	.lost
.h2:	lea	G_FOUND(a5),a0
	move.w	d6,d0
	ext.w	d0
	subq.w	#1,d0
.h3:	move.b	(a0)+,d5
	ext.w	d5
	cmp.w	#13,O_TYPE(a5,d5.w*2)
	beq.s	.take
	cmp.b	O_DRAW(a5,d5.w),d1
	beq.s	.take
	dbra	d0,.h3
	subq.w	#1,d1
	bne.s	.h2
	bra.s	.lost
.take:	move.b	d5,O_TARGET(a5,d7.w)
.lost:	cmp.b	#-1,O_TARGET(a5,d7.w)
	bne	.f
	move.w	d7,d0
	move.w	d7,d1
	bsr	w_destroy
	bra	.f
.lure:	mulu.w	#12,d0			; towards the decoy d0 (the vector of w_distance)
	lea	G_TO(a5),a0
	bra	.aim
.friend:
	cmp.w	#4,O_HELD(a5,d7.w*2)	; friend or foe (0x3e88b) : a decoy of the enemy, else the nearest ship of the other side
	bne	.f
	moveq	#1,d1
	bsr	.decoys
	bpl.s	.lure
	cmp.b	#-1,O_TARGET(a5,d7.w)
	bne	.to
	clr.b	G_FOUND_N(a5)
	moveq	#0,d6
.e:	cmp.w	d6,d7
	beq.s	.e1
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt.s	.e1
	move.b	O_OWNER(a5,d7.w),d0
	ext.w	d0
	move.w	O_SIDE(a5,d0.w*2),d0
	cmp.w	O_SIDE(a5,d6.w*2),d0
	bne.s	.e2
	cmp.b	#-1,O_FRIEND(a5,d6.w)	; (a friend whose transponder is broken : taken for an enemy)
	bne.s	.e1
.e2:	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	move.w	d0,G_RANGE(a5)
	cmp.w	#9000,d0
	bge.s	.e1
	bsr.s	.found
.e1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.e
	bsr	w_sort
	tst.b	G_FOUND_N(a5)
	ble.s	.f
	move.b	G_FOUND(a5),O_TARGET(a5,d7.w)
	bra.s	.f
.decoy:	moveq	#1,d6			; decoy (0x3e9f4) : the image recognition missiles within 3000 explode, the others come
.k:	cmp.w	#11,O_TYPE(a5,d6.w*2)
	bne.s	.k1
	cmp.w	#$14,O_W641E(a5,d6.w*2)
	beq.s	.k1
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	cmp.w	#3000,d0
	bge.s	.k1
	move.w	O_W641E(a5,d6.w*2),d0
	cmp.w	#$12,d0
	beq.s	.k2
	cmp.w	#$10,d0
	beq.s	.k3
	cmp.w	#$11,d0
	bne.s	.k1
.k3:	move.b	d7,O_TARGET(a5,d6.w)
	bra.s	.k1
.k2:	move.w	d6,d0
	move.w	d7,d1
	bsr	w_destroy
.k1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.k
.f:	movem.l	(sp)+,d5-d7
	rts
.found:	move.b	G_FOUND_N(a5),d0
	ext.w	d0
	move.b	d6,G_FOUND(a5,d0.w)
	move.w	G_RANGE(a5),G_FOUND_D(a5,d0.w*2)
	addq.b	#1,G_FOUND_N(a5)
	rts
.decoys:
	move.l	d5,-(sp)		; first decoy within 3000 -> d0.w (N = 1 : none) ; d1 = 1 : of the other side only
	move.w	d1,d5
	moveq	#0,d6
.dl:	tst.w	O_TYPE(a5,d6.w*2)
	beq.s	.d1
	cmp.w	#$14,O_W641E(a5,d6.w*2)
	bne.s	.d1
	tst.w	d5
	beq.s	.d2
	move.b	O_OWNER(a5,d7.w),d0
	ext.w	d0
	move.b	O_OWNER(a5,d6.w),d1
	ext.w	d1
	move.w	O_SIDE(a5,d0.w*2),d0
	cmp.w	O_SIDE(a5,d1.w*2),d0
	beq.s	.d1
.d2:	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	cmp.w	#3000,d0
	bge.s	.d1
	move.b	d6,O_TARGET(a5,d7.w)
	move.w	d6,d0
	bra.s	.dr
.d1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.dl
	moveq	#-1,d0
.dr:	move.l	(sp)+,d5
	tst.w	d0
	rts

; Objects found, the nearest first (0x2c99a).
w_sort:	movem.l	d2-d4/a2,-(sp)
	move.b	G_FOUND_N(a5),d4
	ext.w	d4
	moveq	#0,d2			; a
.a:	move.w	d2,d3
	addq.w	#1,d3
	cmp.w	d4,d3
	bge.s	.f
.b:	move.w	G_FOUND_D(a5,d3.w*2),d0
	move.w	G_FOUND_D(a5,d2.w*2),d1
	cmp.w	d1,d0
	bge.s	.n
	move.w	d0,G_FOUND_D(a5,d2.w*2)
	move.w	d1,G_FOUND_D(a5,d3.w*2)
	move.b	G_FOUND(a5,d2.w),d0
	move.b	G_FOUND(a5,d3.w),G_FOUND(a5,d2.w)
	move.b	d0,G_FOUND(a5,d3.w)
.n:	addq.w	#1,d3
	cmp.w	d4,d3
	blt.s	.b
	addq.w	#1,d2
	bra.s	.a
.f:	movem.l	(sp)+,d2-d4/a2
	rts

; d0.w = mine : near a ship, it explodes (0x3ea5d).
w_mine:	cmp.w	#-1,O_SPIN(a5,d0.w*2)
	bne.s	.q
	movem.l	d5-d7,-(sp)
	move.w	d0,d7
	moveq	#0,d6
.j:	cmp.w	d6,d7
	beq.s	.n
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt.s	.n
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	move.w	d0,d5
	move.w	d7,d0
	bsr	w_rec
	cmp.w	$1a(a0),d5
	blt.s	.boom
	cmp.w	#50,d5
	bge.s	.n
	moveq	#7,d0
	bsr	w_rnd
	bne.s	.n
.boom:	move.w	d7,d0
	move.w	d7,d1
	bsr	w_destroy
	bra.s	.f
.n:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.j
.f:	movem.l	(sp)+,d5-d7
.q:	rts

; --- a step -------------------------------------------------------------------------------------------
; d7.w = object : life - 1 -> d0.w ; -1 : no end (0x48e24).
w_lived:
	move.w	O_SPIN(a5,d7.w*2),d0
	cmp.w	#-1,d0
	beq.s	.f
	subq.w	#1,d0
	move.w	d0,O_SPIN(a5,d7.w*2)
.f:	tst.w	d0
	rts

COUNTDOWN	macro
	tst.w	\1(a5,d4.w)
	ble.s	.c\@
	subq.w	#1,\1(a5,d4.w)
.c\@:
	endm
; Life and end of each object (0x48e4b). Destroys everything.
w_timers:
	moveq	#0,d7			; i
.i:	move.w	O_TYPE(a5,d7.w*2),d5
	cmp.w	#15,d5
	bhs.s	.n
	move.w	.life(pc,d5.w*2),d0
	jsr	.life(pc,d0.w)
.n:	addq.w	#1,d7
	cmp.w	#NVIEW,d7
	blo.s	.i
.ret:	rts
.life:	dc.w	.ret-.life,.ret-.life,.ret-.life,.ret-.life,.spark-.life,.expl-.life,.debris-.life,.flame-.life
	dc.w	.shot-.life,.ret-.life,.mine-.life,.missile-.life,.ship-.life,.ship-.life,.ship-.life
.spark:	cmp.w	#$2f,O_W641E(a5,d7.w*2)
	bne.s	.ret
.old:	bsr.s	w_lived			; over, and not seen
	cmp.w	#-1,d0
	bne.s	.ret
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	bne.s	.ret
.rem:	move.w	d7,d0
	bra	w_remove
.debris:
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#$3d,d0
	beq.s	.ret
	cmp.w	#$2c,d0
	bne.s	.old
	rts
.flame:	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#FLAME,d0
	beq.s	.rem
	cmp.w	#$0c,d0
	beq.s	.rem
	rts
.expl:	cmp.w	#2,w_campaign		; (SO2's explosion 41h : a flash in its first 6 steps ; the 7th, the areas gone :
	bne.s	.e1			;  the one the player is in left, 0x43118, and their number 0)
	cmp.w	#$41,O_W641E(a5,d7.w*2)
	bne.s	.e1
	move.w	O_SCRIPT(a5,d7.w*2),d0
	cmp.w	#6,d0
	bne.s	.e0
	bsr	fd_leave
	clr.w	AR_N(a5)
	rts
.e0:	cmp.w	#5,d0
	bhi	.ret
	bra.s	.e2
.e1:	cmp.w	#$25,O_W641E(a5,d7.w*2)	; great explosion : the whole picture flashes
	bne	.ret
	cmp.w	#12,O_SCRIPT(a5,d7.w*2)
	bne	.ret
.e2:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq	.ret
	clr.w	$adbc(a5)
	lea	G_FLASH(a5),a0
	move.l	$110(a5),(a0)+
	move.w	$114(a5),(a0)
	addq.w	#1,$939d(a5)
	rts
.shot:	move.w	O_W641E(a5,d7.w*2),d5
	cmp.w	#12,d5
	bne.s	.s9
	moveq	#0,d6			; flak : explodes near a torpedo that the defence has seen
	moveq	#0,d4
.s:	cmp.w	#11,O_TYPE(a5,d6.w*2)
	bne.s	.s1
	cmp.w	#$13,O_W641E(a5,d6.w*2)
	bne.s	.s1
	tst.w	O_SEEN(a5,d6.w*2)
	beq.s	.s1
	move.w	d7,d0
	move.w	d6,d1
	bsr	w_distance
	cmp.w	#200,d0
	bge.s	.s1
	bsr.s	.own
	moveq	#1,d4
.s1:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.s
	tst.w	d4
	bne.s	.r1
.s9:	bsr	w_lived
	bne.s	.r1
	cmp.w	#12,d5
	bne	.rem
.own:	move.w	d7,d0
	move.b	O_OWNER(a5,d7.w),d1
	ext.w	d1
	bra	w_destroy
.mine:	tst.b	O_LAUNCHED(a5,d7.w)
	ble.s	.m1
	subq.b	#1,O_LAUNCHED(a5,d7.w)
.m1:	bsr	w_lived
	bne.s	.r1
.boom:	move.w	d7,d0
	move.w	d7,d1
	bra	w_destroy
.r1:	rts
.missile:
	move.w	O_W641E(a5,d7.w*2),d5
	clr.b	O_DRAW(a5,d7.w)
	cmp.w	#$14,d5
	beq	.end
	tst.b	O_LAUNCHED(a5,d7.w)
	ble.s	.i1
	subq.b	#1,O_LAUNCHED(a5,d7.w)
.i1:	cmp.w	#15,d5
	beq.s	.i2
	cmp.w	#4,O_HELD(a5,d7.w*2)
	bne.s	.i2
	move.b	O_TARGET(a5,d7.w),d0
	ext.w	d0
	move.w	O_CLOAKED(a5,d0.w*2),d1
	tst.w	d0
	bpl.s	.i3
	ror.w	#8,d1			; (no target : two bytes of another array, in the PC's order)
.i3:	cmp.w	#1,d1
	beq.s	.boom			; (its target has cloaked)
.i2:	cmp.w	#1,O_HELD(a5,d7.w*2)
	bne.s	.end
	tst.w	$8fcb(a5)
	bne.s	.end
	bsr	w_lived			; thrown clear : its engine starts
	bgt.s	.r1
	move.w	#4,O_HELD(a5,d7.w*2)
	move.w	d7,d0
	bsr	w_rec
	move.w	$24(a0),O_SPIN(a5,d7.w*2)
	cmp.w	#15,d5
	beq.s	.r40
	cmp.w	#$40,d5			; (SO2 : its missile 40h too)
	bne	.r1
	cmp.w	#2,w_campaign
	bne	.r1
.r40:
	OVEC	O_SPEED,d7,a0
	lea	O_FRONT-O_SPEED(a0),a1
	move.l	a0,a2
	bra	v_part
.end:	bsr	w_lived
	ble	.boom
	rts
.ship:	move.w	d7,d4
	add.w	d4,d4
	COUNTDOWN $c9da
	COUNTDOWN $7152
	cmp.w	#$3a,O_W641E(a5,d4.w)
	bge.s	.a
	COUNTDOWN $c9da
.a:	COUNTDOWN $c9b2
	COUNTDOWN $c406
	COUNTDOWN $70bc
	addq.w	#1,$70d0(a5,d4.w)
	COUNTDOWN $70f8
	move.w	d4,d0
	add.w	d0,d4
	add.w	d0,d4			; 6 i
	COUNTDOWN $cd6c
	COUNTDOWN $cd6e
	COUNTDOWN $cd70
	clr.b	O_DRAW(a5,d7.w)
	bsr	w_lived
	bmi.s	.r2
	beq.s	.z
	move.w	d0,d4			; n > 0
	cmp.w	#1,$7012(a5,d7.w*2)
	bne.s	.b
	lsr.w	O_SIZE(a5,d7.w*2)
.b:	cmp.w	#9,O_STATE(a5,d7.w*2)
	bne.s	.r2
	cmp.w	#13,d5
	blt.s	.r2
	bsr	w_agony			; a big ship dies : explosions, then the great one
	subq.w	#1,d0
	cmp.w	d0,d4
	bne.s	.few
	move.w	d7,d0
	bsr	w_fireball
	move.w	d7,d0
	bsr	w_rec
	move.w	$28(a0),d0
	move.w	d7,d1
	move.w	d7,-(sp)
	bsr	w_blast
	move.w	(sp)+,d7
	bra.s	.r2
.few:	moveq	#100,d0
	bsr	w_rnd3
	cmp.w	#$32,d0
	bge.s	.r2
	move.w	d7,d0
	bsr	w_small
	bra.s	.few
.r2:	bra	vc_landing		; (0x493c4)
.z:	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq.s	.z9
	bsr	j_end			; (0x4932a : a jump over)
	bra.s	.r2
.z9:
	cmp.w	#-1,G_WINGMAN(a5)
	beq.s	.dead
	tst.b	$6720(a5,d7.w)
	bne.s	.dead
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.dead
	moveq	#100,d0
	bsr	w_rnd
	cmp.w	#20,d0
	bge.s	.dead
	move.w	G_WINGMAN(a5),d0
	moveq	#7,d1
	bsr	w_radio
.dead:	move.w	d7,d0
	bsr	w_death
	tst.w	$b0(a5)			; (0x49304 : the flight over : the loop stops)
	beq.s	.r3
	addq.l	#4,sp
	rts
.r3:	tst.w	$9180(a5)		; (0x49318 : the one who ejected : his pod)
	beq.s	.r4
	cmp.w	$cdaa(a5),d7
	bne.s	.r4
	move.w	d7,d0
	bsr	ej_pod
.r4:	rts

; Each object : its script, then what it touches, its rotations, its pilot, its motion ; ships : shields, fuel, energy
; (0x4942a). Destroys everything.
w_objects:
	addq.w	#1,$ccac(a5)
	clr.w	lp_i
.i:	move.w	lp_i,d0
	move.w	O_TYPE(a5,d0.w*2),d1
	cmp.w	#3,d1
	bgt.s	.i1
	subq.w	#1,d1
	bne	.n
	cmp.w	#4,$ae(a5)		; (0x4a663 : nothing while the autopilot leaps)
	beq	.n
	bsr	w_buoy
	bra	.n
.i1:	bsr	w_animations
	move.w	lp_i,d0
	cmp.w	#8,O_TYPE(a5,d0.w*2)
	blt	.m
	bsr	w_collision
	move.w	lp_i,d0
	bsr	flight_rotations
	move.w	lp_i,d7
	cmp.w	#10,d7
	bge.s	.p
	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq.s	.m
.p:	cmp.w	#4,$ae(a5)		; (0x4a663 : nothing while the autopilot leaps)
	beq.s	.act
	tst.w	d7
	bne.s	.p1
	tst.w	$7d52(a5)
	beq.s	.act
.p1:	move.w	O_TYPE(a5,d7.w*2),d1
	move.w	d7,d0
	cmp.w	#10,d1
	bne.s	.p2
	bsr	w_mine
	bra.s	.act
.p2:	cmp.w	#11,d1
	blt.s	.act
	bne.s	.p3
	bsr	w_pilot_missile
	bra.s	.act
.p3:	bsr	w_pilot
.act:	cmp.w	#10,d7
	bge.s	.m
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne.s	.act0
	tst.w	$9129(a5,d7.w*2)
	beq.s	.act0
	move.w	d7,d0
	bsr	w_tail_turret
.act0:
	cmp.w	#11,O_TYPE(a5,d7.w*2)
	blt.s	.m
	tst.w	d7
	bne.s	.act1
	cmp.w	#4,G_VIEW(a5)
	bne.s	.m
.act1:	move.w	d7,d0
	bsr	flight_actuator
.m:	move.w	lp_i,d0
	bsr	flight_motion
	move.w	lp_i,d0
	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.n
	bsr	shields
	move.w	lp_i,d0
	tst.l	O_SETPOINT(a5,d0.w*4)
	ble.s	.b
	subq.l	#5,O_FUEL(a5,d0.w*4)
.b:	bsr	energy
.n:	addq.w	#1,lp_i
	cmp.w	#NVIEW,lp_i
	blo	.i
	rts

; Each image, from the instruments : now and then a system of the player gets better (0x2da32).
w_repair:
	move.w	#500,d0
	bsr	w_rnd
	cmp.w	#2,d0
	bge.s	.f
	moveq	#2,d0
	bsr	w_rnd
	beq.s	.r0
	subq.w	#1,d0
	beq.s	.r1
	moveq	#0,d0
	bsr	w_rec
	move.w	$26(a0),d1
	subq.w	#3,d1
	move.b	O_WEAR(a5),d0
	ext.w	d0
	cmp.w	d0,d1
	bge.s	.f
	subq.b	#1,O_WEAR(a5)
.f:	rts
.r0:	move.b	DAMAGE+2(a5),d0
	cmp.b	#4,d0
	bge.s	.f
	cmp.b	#1,d0
	ble.s	.f
	subq.b	#1,DAMAGE+2(a5)
	moveq	#2,d0
.fixd:	lea	w_s_fixd,a0		; "%s FIXD"
	moveq	#8,d1
	bra	rd_say_system
.r1:	move.b	DAMAGE(a5),d0
	cmp.b	#4,d0
	bge.s	.f
	cmp.b	#2,d0
	ble.s	.f
	subq.b	#1,DAMAGE(a5)
	moveq	#0,d0
	bsr.s	.fixd
	moveq	#0,d0
	moveq	#-1,d1
	bra	w_engine

w_s_hit:	dc.b	" HIT",0
w_s_fixd:	dc.b	" FIXD",0
	even

; Start of a step : the lights of the hits fade (0x5baa).
w_lights:
	move.w	G_VIEW(a5),d0
	beq.s	.a
	cmp.w	#4,d0
	bne.s	.f
.a:	lea	G_LIGHTS(a5),a0
	moveq	#6-1,d0
.l:	tst.w	(a0)
	beq.s	.b
	subq.w	#4,(a0)
	clr.w	4(a0)
.b:	clr.w	2(a0)
	addq.l	#6,a0
	dbra	d0,.l
.f:	rts

; Start of an image (0x7031) : red of the hits, flash of the great explosions (table 0110 : red, green, blue).
w_flash:
	tst.w	$939d(a5)
	bne.s	.a
	tst.w	G_FLASH(a5)
	beq.s	.f
	subq.w	#4,G_FLASH(a5)
.f:	rts
.a:	addq.w	#1,$adbc(a5)
	move.w	$adbc(a5),d0
	mulu.w	#6,d0
	lea	$110(a5,d0.l),a0
	lea	G_FLASH(a5),a1
	tst.w	(a0)
	beq.s	.end
	move.l	(a0)+,(a1)+
	move.w	(a0),(a1)
	rts
.end:	clr.l	(a1)+
	move.w	#8,(a1)
	clr.w	$939d(a5)
	rts

	section	bss
w_box_seen:	ds.l	1		; (w_seen : the box of an object's image against the view, or 0)
	section	text
	section	bss
w_depth:	ds.w	1		; explosions that cause one another
w_cut:		ds.w	1
	section	text
	section	data
	ifnd	FL_CAMPAIGN
FL_CAMPAIGN	equ	0
	endif
w_campaign:	dc.w	FL_CAMPAIGN	; the campaign's rules : 0 Wing Commander II, 1 Special Operations 1, 2 Special Operations 2 (flight.CAMPAIGN)
	section	text
