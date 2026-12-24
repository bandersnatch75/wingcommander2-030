; instr.i - instruments of the cockpit of Wing Commander II (0xd584 ; model : tools-py/wc/instruments.py ; docs/analysis.md
; "Instruments") : target of the player, radar, lights, navigation ; a5 = state. Logic only (checked by scripts/loop68_test.sh) ;
; the drawing : instr_draw.i. After loop.i. Each entry point destroys d0-d7/a0-a4.
; in_points (bytes, given by the program) : per navigation point (8), 1 : not offered by N ; then 1 : out of the system.

I_TARGET	equ	$6FF4		; byte per ship ; -1 : none
I_LOCKED	equ	$46D8
I_CHANGED	equ	$46CF
I_SEEN_N	equ	$71BC		; ships in sight, nearest first : number, objects, distances
I_SEEN		equ	$71BD
I_SEEN_D	equ	$71C7
I_PULSE		equ	$43C5
I_SLOT		equ	$46A6+8		; stack of the modes of the screen, its top
I_SLOT_N	equ	$46BE+1
I_RANGE		equ	$4422
I_CHOICE	equ	$44E2
I_NCHOICE	equ	$44E1
I_ORDER		equ	$44E3
I_LIGHTS	equ	$B172
I_RADAR		equ	$0832		; centre x, y, limits x0, y0, x1, y1
I_DOT_X		equ	$B1A6
I_DOT_Y		equ	$B1BC
I_DOT_TARGET	equ	$0909
I_INK		equ	$B450
I_COLOURS	equ	$8A82
CO_BLACK	equ	I_COLOURS	; numbers of the colours
CO_NAV		equ	I_COLOURS+1
CO_OWN		equ	I_COLOURS+2
CO_UNKNOWN	equ	I_COLOURS+3
CO_ENEMY	equ	I_COLOURS+4
CO_TEXT		equ	I_COLOURS+6
CO_BIG		equ	I_COLOURS+7
CO_GONE		equ	I_COLOURS+9
CO_TITLE	equ	I_COLOURS+12
O_KNOWN		equ	$70E4
NAVIGATION	equ	5		; modes of the screen
TARGETS		equ	3
D_WSCREEN	equ	$B45C		; first screen (weapons) : x0, y0, x1, y1
G_PLACES	equ	$B132		; of the weapons on the outline of the ship : x, y
G_GOING		equ	$08FD		; missile leaving (bytes : picture or -1, speed, drawn) ; its kind, place
G_GOING_KIND	equ	$B182
G_GOING_X	equ	$B1A0
G_GOING_Y	equ	$B1A2
K_N		equ	$31		; keys (PC codes)
K_T		equ	$14
K_L		equ	$26

; --- keys ---------------------------------------------------------------------------------------------
; loop_events : keys N, T, L, C, 1 to 9 just pressed.
instr_keys:
	lea	loop_events,a3
.e:	move.w	(a3)+,d0
	beq.s	.f
	move.w	(a3)+,d1
	cmp.w	#4,d0
	bne.s	.e
	move.l	a3,-(sp)
	bsr	instr_key
	move.l	(sp)+,a3
	bra.s	.e
.f:	rts

; d1.w = key : N navigation, then the next point ; T target, then the next one ; L : target kept or not.
instr_key:
	cmp.w	#$2e,d1			; C, 1 to 9 : the VID-COM (vidcom.i)
	beq	vc_key
	cmp.w	#$24,d1			; J : the jump (jumps.i)
	beq	j_key
	cmp.w	#$1e,d1			; A : the autopilot (autopilot.i)
	beq	ap_key
	cmp.w	#2,d1
	blt.s	.nv
	cmp.w	#10,d1
	ble	vc_key
.nv:	cmp.w	#K_L,d1
	beq.s	.lock
	cmp.w	#K_N,d1
	beq.s	.n
	cmp.w	#K_T,d1
	bne	.r
.n:	tst.w	G_VIEW(a5)
	bne.s	.r
	PLAY	$608,G_PAN_SCREEN+2(a5),1,1
	bsr	in_slot			; -> d0 = mode (keeps d1)
	cmp.w	#K_T,d1
	beq.s	.t
	moveq	#NAVIGATION,d2
	cmp.w	d2,d0
	bne.s	.set
	ifd	NAV_MAP
	bsr	nm_map			; (0xd694 : N again on COMP NAVIGATION : the map, navmap.i)
	endc
	ifnd	NAV_MAP
	bsr	next_point
	endc
	bra.s	.f
.t:	moveq	#TARGETS,d2
	cmp.w	d2,d0
	bne.s	.set
	bsr	next_target
	bra.s	.f
.set:	clr.b	I_SLOT_N(a5)
	move.w	d2,I_SLOT(a5)
	bra.s	.f
.lock:	tst.w	I_LOCKED(a5)
	seq	d0
	neg.b	d0
	ext.w	d0
	move.w	d0,I_LOCKED(a5)
	PLAY	$608,#$40,1,1
.f:	cmp.b	#-1,I_TARGET(a5)
	bne.s	.r
	clr.w	I_LOCKED(a5)
.r:	rts

in_slot:
	move.b	I_SLOT_N(a5),d0
	ext.w	d0
	move.w	I_SLOT(a5,d0.w*2),d0
	rts

; Next navigation point offered.
next_point:
	move.b	I_CHOICE(a5),d1
	ext.w	d1
	move.b	I_NCHOICE(a5),d2
	ext.w	d2
	move.w	d2,d7
	blt.s	.f
.l:	addq.w	#1,d1
	cmp.w	d2,d1
	bge.s	.z
	cmp.b	#-1,I_ORDER(a5,d1.w)
	bne.s	.o
.z:	moveq	#0,d1
.o:	moveq	#0,d0
	move.b	I_ORDER(a5,d1.w),d0
	lea	in_points,a0
	tst.b	(a0,d0.w)
	beq.s	.ok
	dbra	d7,.l
.f:	rts
.ok:	move.b	d1,I_CHOICE(a5)
	move.b	d0,G_POINT(a5)
	rts

; --- target -------------------------------------------------------------------------------------------
; Ships in sight (0xc568), nearest first ; d5 = 1 : one of them is of another side ; d4.w = their number.
in_sight:
	moveq	#0,d4
	moveq	#0,d5
	moveq	#1,d1
	lea	I_SEEN(a5),a0
	lea	I_SEEN_D(a5),a1
.i:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.n
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d1.w*2)
	beq.s	.n
	move.w	O_DEPTH(a5,d1.w*2),d0
	cmp.w	#$2ee0,d0
	bhs.s	.n
	move.b	d1,(a0)+
	move.w	d0,(a1)+
	addq.w	#1,d4
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5),d0
	beq.s	.n
	moveq	#1,d5
.n:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.i
	move.b	d4,I_SEEN_N(a5)
	moveq	#0,d1			; sort (0x2c99a) : exchanges
.a:	move.w	d1,d2
.b:	addq.w	#1,d2
	cmp.w	d4,d2
	bge.s	.an
	move.w	I_SEEN_D(a5,d1.w*2),d0
	move.w	I_SEEN_D(a5,d2.w*2),d3
	cmp.w	d0,d3
	bge.s	.b
	move.w	d3,I_SEEN_D(a5,d1.w*2)
	move.w	d0,I_SEEN_D(a5,d2.w*2)
	move.b	I_SEEN(a5,d1.w),d0
	move.b	I_SEEN(a5,d2.w),I_SEEN(a5,d1.w)
	move.b	d0,I_SEEN(a5,d2.w)
	bra.s	.b
.an:	addq.w	#1,d1
	cmp.w	d4,d1
	blt.s	.a
	rts

; Z = 1 : object d0.w of the player's side
same_side:
	move.w	O_SIDE(a5,d0.w*2),d1
	cmp.w	O_SIDE(a5),d1
	rts

; Target of the player, each step (0xc7e7) : an enemy kept while in sight, a target locked ; else the nearest enemy, or ship.
aim:
	move.b	I_TARGET(a5),d6
	ext.w	d6
	bmi.s	.look
	cmp.w	#9,O_STATE(a5,d6.w*2)
	bne.s	.look
	st	I_TARGET(a5)
	moveq	#-1,d6
.look:	tst.w	I_LOCKED(a5)		; locked : the system damaged may drop it, every 8 steps
	beq.s	.k1
	moveq	#7,d0
	and.w	I_PULSE(a5),d0
	bne.s	.k1
	moveq	#5,d0
	bsr	damaged
	beq.s	.k1
	clr.w	I_LOCKED(a5)
	clr.w	$74a(a5)
	PLAY	$638,#$64,1,1
.k1:	tst.w	d6
	bmi.s	.none
.alive:	tst.w	I_LOCKED(a5)
	bne	.r
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d6.w*2)
	beq.s	.seek
	move.w	d6,d0
	bsr	same_side
	bne.s	.r
	bra.s	.seek
.none:	clr.w	I_LOCKED(a5)
.seek:	bsr	in_sight
	tst.w	d4
	bne.s	.some
	st	I_TARGET(a5)
	bra.s	.now
.some:	tst.w	d5
	bne.s	.pick
	tst.w	d6
	bmi.s	.pick
	move.w	d6,d0
	bsr	same_side
	bne.s	.pick
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d6.w*2)
	bne.s	.now
.pick:	moveq	#0,d2			; first enemy, else the first
	moveq	#0,d0
.k:	move.b	I_SEEN(a5,d2.w),d0
	bsr	same_side
	bne.s	.got
	addq.w	#1,d2
	cmp.w	d4,d2
	blt.s	.k
	move.b	I_SEEN(a5),d0
.got:	move.b	d0,I_TARGET(a5)
.now:	move.b	I_TARGET(a5),d2
	ext.w	d2
	cmp.w	d2,d6
	beq.s	.r
	tst.w	d6
	bmi.s	.ch
	tst.w	d2
	bmi.s	.free
	move.w	d6,d0
	bsr	same_side
	beq.s	.ch
.free:	clr.w	I_LOCKED(a5)
.ch:	move.w	#-1,I_CHANGED(a5)
.r:	rts

; Next target in sight (0xc75f), the enemies only if there is one.
next_target:
	move.b	I_TARGET(a5),d6
	bsr	in_sight
	tst.w	d4
	bne.s	.s
	st	I_TARGET(a5)
	bra.s	.e
.s:	moveq	#0,d2
.k:	cmp.b	I_SEEN(a5,d2.w),d6
	beq.s	.l
	addq.w	#1,d2
	cmp.w	d4,d2
	blt.s	.k
.l:	addq.w	#1,d2
	cmp.w	d4,d2
	blt.s	.m
.w:	sub.w	d4,d2			; (modulo)
	cmp.w	d4,d2
	bge.s	.w
.m:	moveq	#0,d0
	move.b	I_SEEN(a5,d2.w),d0
	move.b	d0,I_TARGET(a5)
	tst.w	d5
	beq.s	.e
	bsr	same_side
	beq.s	.l
.e:	cmp.b	I_TARGET(a5),d6
	beq.s	.r
	move.w	#-1,I_CHANGED(a5)
.r:	rts

; --- logic of each step -------------------------------------------------------------------------------
; Light d1.w blinks, faster as the period d0.l falls ; from 20 on : out (0x9539).
blink:
	lea	I_LIGHTS(a5,d1.w),a0
	cmp.l	#20,d0
	blt.s	.b
	clr.b	(a0)
	rts
.b:	tst.w	d0
	beq.s	.t
	move.w	G_STEPS(a5),d1
	ext.l	d1
	divs.w	d0,d1
	swap	d1
	tst.w	d1
	bne.s	.f
.t:	eor.b	#1,(a0)
.f:	rts

; d0.l = value, d1.l = full -> d0.l = percentage ; per_word : values of 16 bits, d0 and d1 in memory (a0), (a1)
per_word:
	move.w	(a0),d0
	ext.l	d0
	move.w	(a1),d1
	ext.l	d1
per_long:
	muls.l	#100,d0
	tst.l	d1
	beq.s	.f
	divs.l	d1,d0
.f:	rts

; a4 = record of the class of the player
own_class:
	move.b	O_CLASS(a5),d0
	ext.w	d0
	muls.w	#CLASS_SIZE,d0
	lea	CLASSES(a5,d0.l),a4
	rts

instr_logic:
	bsr	aim
	bsr	w_repair
	tst.w	G_VIEW(a5)
	beq.s	.front
	bsr	snd_alarm_off
	bra	.f
.front:	bsr	own_class
	move.l	O_FUEL(a5),d0
	move.l	CLASSES+$22(a5),d1
	bsr	per_long
	moveq	#6,d1
	bsr	blink
	bsr	lock_warning		; a missile comes
	moveq	#2,d1
	bsr	blink
	tst.w	$8f7(a5)
	bne.s	.danger
	move.b	$67c0(a5),d0		; eject : worn out (0x7405) and no shields
	ext.w	d0
	muls.w	#30,d0
	move.w	$26(a4),d1
	beq.s	.calm
	divs.w	d1,d0
	move.w	$6306(a5),d1
	muls.w	#5,d1
	add.w	d1,d0
	cmp.w	#$46,d0
	blt.s	.calm
	move.w	O_SHIELD(a5),d0
	add.w	O_SHIELD+2(a5),d0
	cmp.w	#10,d0
	bge.s	.calm
.danger:
	moveq	#2,d0
	moveq	#3,d1
	bsr	blink
	bsr	snd_alarm
	bra.s	.rad
.calm:	bsr	snd_alarm_off
	clr.b	I_LIGHTS+3(a5)
.rad:	bsr	radar
	bsr	radar_point
	bsr	in_slot
	cmp.w	#TARGETS,d0
	bne.s	.sh
	move.b	CO_TITLE(a5),I_INK(a5)
.sh:	bsr	own_class
	lea	O_SHIELD(a5),a0
	lea	$df(a4),a1
	bsr	per_word
	moveq	#0,d1
	bsr	blink
	lea	O_SHIELD+2(a5),a0
	lea	$e1(a4),a1
	bsr	per_word
	moveq	#1,d1
	bsr	blink
	move.w	I_PULSE(a5),d0
	and.w	#3,d0
	bne.s	.f
	bsr	autopilot
	move.b	d0,I_LIGHTS+4(a5)
.f:	tst.w	G_VIEW(a5)
	bne	.e
	bsr	rd_queue		; (0xcc08 : the radio)
	bsr	in_screens
; The missile just fired goes up the weapons screen, faster and faster (0x9d84).
	lea	G_GOING(a5),a0
	cmp.b	#-1,(a0)
	beq.s	.e
	move.w	G_GOING_Y(a5),d0
	move.w	D_WSCREEN+2(a5),d1
	sub.w	#10,d1
	cmp.w	d0,d1
	bge.s	.out
	cmp.w	D_WSCREEN+6(a5),d0
	bge.s	.out
	move.b	1(a0),d1
	ext.w	d1
	sub.w	d1,d0
	move.w	d0,G_GOING_Y(a5)
	addq.b	#1,1(a0)
	bsr	weapons_shown
	move.b	d0,2(a0)
	rts
.out:	st	(a0)
	clr.b	2(a0)
.e:	rts

; The screens (0xd428) : their messages, the target screen, the face, the VID-COM (9389 = 4 : nothing).
in_screens:
	cmp.w	#4,$9389(a5)
	beq	.e
	moveq	#0,d0
	bsr	in_shown
	moveq	#0,d0			; (0xd2ae : a screen with no mode, its noise)
	bsr	in_noise
	moveq	#0,d0			; (the message of the weapons screen)
	bsr	rd_field_of
	moveq	#1,d0
	bsr	in_shown		; (d2 : changed)
	moveq	#1,d0
	bsr	in_noise
	bsr	in_slot			; (the target screen : just changed, 0x2a020 ; else 0x2a318, its end : what it wipes)
	cmp.w	#TARGETS,d0
	beq.s	.ts
	cmp.w	#VC_COMMS,d0
	beq.s	.vc
	cmp.w	#RD_FACE_MODE,d0
	bne	.go
	bsr	rd_face			; (0xd068 : the talking pilot's face)
	bra	.go
.vc:	tst.w	d2			; (the VID-COM : drawn if the screen changed, else its options made again)
	beq.s	.vr
	bsr	vc_draw
	bra	.go
.vr:	bsr	vc_refresh
	bra	.go
.ts:	tst.w	d2			; (0x2a020, what changes the state : a target gone, type below 12 or state 9 (4696 : the
	beq.s	.ts2			;  wingman's, 468B) : none, 4696 = 0 ; not shown, 70A8 / 70D0 : kept ; its texts : the display)
	move.b	I_TARGET(a5),d1
	ext.w	d1
	bmi.s	.f2
	cmp.w	#1,$70a8(a5,d1.w*2)
	bne.s	.f2
	move.w	$70d0(a5,d1.w*2),d0
	cmp.w	#$28,d0
	bge.s	.f1
	cmp.w	#$14,d0
	blt.s	.f2
	cmp.w	#1,$a8c(a5,d0.w*2)
	bne.s	.f2
.f1:	moveq	#-1,d1
.f2:	tst.w	$4696(a5)
	beq.s	.f3
	move.w	$468b(a5),d1
.f3:	tst.w	d1
	bmi	.go
	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.f4
	cmp.w	#9,O_STATE(a5,d1.w*2)
	bne	.go
.f4:	st	I_TARGET(a5)
	clr.w	$4696(a5)
	bra	.go
.ts2:	move.b	I_TARGET(a5),d1
	ext.w	d1
	bmi	.go
	cmp.w	#12,O_TYPE(a5,d1.w*2)
	bge.s	.t
	st	I_TARGET(a5)
	bra	.go
.t:	tst.w	G_LOCK(a5)
	bne.s	.t1
	cmp.w	#1,G_LOCKED_NOW(a5)
	bne	.go
	clr.w	G_LOCKED_NOW(a5)
	bra	.go
.t1:	clr.w	G_ENDED(a5)
.go:	moveq	#1,d0			; the message of the centre screen
	bra	rd_field_of
.e:	rts

; d0.w = screen -> d2.w = 1 : in another mode than the one drawn : cleared (0x99a0 : with no mode, its noise), the mode now drawn
; (0x9a00). Destroys d0, d1.
in_shown:
	move.w	d0,d1
	bsr	rd_slot
	moveq	#0,d2
	cmp.w	RD_SHOWN(a5,d1.w*2),d0
	beq.s	.f
	moveq	#1,d2
	move.w	d0,RD_SHOWN(a5,d1.w*2)
	tst.w	d0
	bne.s	.f
	move.w	d1,d0
	bra.s	in_noise_now
.f:	rts
; d0.w = screen : with no mode, its noise (0xd2ae : 0xc505). Keeps every register.
in_noise:
	move.l	d1,-(sp)
	move.w	d0,d1
	bsr	rd_slot
	exg	d0,d1
	tst.w	d1
	movem.l	(sp)+,d1		; (flags kept)
	beq.s	in_noise_now
	rts
in_noise_now:
	movem.l	d0-d2,-(sp)
	moveq	#$17,d1
	moveq	#0,d2
	bsr	rd_switch
	movem.l	(sp)+,d0-d2
	rts

; -> d0.w = 1 (Z = 0) : the first screen is there, on the weapons ; keeps the others.
weapons_shown:
	move.l	d1,-(sp)
	moveq	#0,d1
	tst.l	$bd7a(a5)
	beq.s	.n
	move.b	$46be(a5),d0
	ext.w	d0
	cmp.w	#1,$46a6(a5,d0.w*2)
	bne.s	.n
	moveq	#1,d1
.n:	move.w	d1,d0
	move.l	(sp)+,d1
	tst.w	d0
	rts

; -> a4 = position of the navigation point aimed at, d0.w = 1 : out of the system
point_aimed:
	move.b	G_POINT(a5),d0
	ext.w	d0
	move.w	d0,d1
	muls.w	#26,d1
	lea	T_POINTS(a5,d1.l),a4
	move.b	in_points+8(pc,d0.w),d0
	ext.w	d0
	rts
in_points:	ds.b	16

; -> d0 = 1 : the autopilot may start (0x9409).
autopilot:
	tst.b	I_NCHOICE(a5)
	beq	.no
	cmp.w	#1,O_SIDE(a5)
	beq	.no
	cmp.w	#8,$8f1(a5)
	blt	.no
	bsr	point_aimed
	tst.w	d0
	bne	.no
	tst.w	$44c9(a5)		; asteroids
	bne	.no
	moveq	#1,d1
.j:	cmp.w	#13,O_TYPE(a5,d1.w*2)	; a ship that jumps, not on the point yet
	blt.s	.jn
	cmp.w	#6,$6ec8(a5,d1.w*2)
	bne.s	.jn
	move.w	$6edc(a5,d1.w*2),d0
	cmp.w	$441c(a5),d0
	bne.s	.jn
	move.w	d1,d0
	mulu.w	#12,d0
	lea	$6568(a5,d0.l),a0
	move.l	a4,a1
	cmpm.l	(a0)+,(a1)+
	bne.s	.no
	cmpm.l	(a0)+,(a1)+
	bne.s	.no
	cmpm.l	(a0)+,(a1)+
	bne.s	.no
.jn:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.j
	move.l	a4,a0
	bsr	from_player
	asr.l	#8,d0			; (0xdae6 : bounded)
	cmp.l	#$7fff,d0
	ble.s	.b
	move.w	#$7fff,d0
.b:	sub.w	O_RADIUS(a5),d0
	cmp.w	#$1f40,d0
	blt.s	.no
	moveq	#1,d7
.e:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.en
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.en
	move.w	d7,in_i
	move.w	d7,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a0
	bsr	from_player
	move.w	in_i,d7
	cmp.l	#$3e8000,d0
	ble.s	.no
.en:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.e
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

; a0 = position -> in_v = from the player ; d0 = length
from_player:
	lea	O_POS(a5),a1
	bsr	in_from
	lea	in_v,a0
	bra	flight_length

; in_v = (a0) - (a1)
in_from:
	lea	in_v,a2
	move.l	(a0)+,d0
	sub.l	(a1)+,d0
	move.l	d0,(a2)+
	move.l	(a0)+,d0
	sub.l	(a1)+,d0
	move.l	d0,(a2)+
	move.l	(a0)+,d0
	sub.l	(a1)+,d0
	move.l	d0,(a2)+
	rts

; --- radar --------------------------------------------------------------------------------------------
; Places of the ships on the radar (0xae64) ; in_dist (longs), in_col (words, -1 : not shown) : for the drawing.
radar:
	lea	I_DOT_X(a5),a0
	moveq	#11-1,d0
.z:	clr.w	(a0)+
	dbra	d0,.z
	move.b	I_TARGET(a5),d0
	ext.w	d0
	bmi.s	.nt
	cmp.w	#12,O_TYPE(a5,d0.w*2)
	bge.s	.t
.nt:	moveq	#-1,d0
.t:	move.w	d0,I_DOT_TARGET(a5)
	moveq	#1,d4
.i:	move.w	d4,in_i
	bsr	dot_colour
	lea	in_col,a0
	move.w	d0,(a0,d4.w*2)
	bmi.s	.n
	cmp.w	#1,O_CLOAKED(a5,d4.w*2)
	beq.s	.n
	bsr	.seen
	bsr	spherical
	move.w	in_i,d4
	lea	in_dist,a0
	move.l	d0,(a0,d4.w*4)
	cmp.l	#$ea6000,d0
	bge.s	.n
	bsr	radar_place
.n:	move.w	in_i,d4
	addq.w	#1,d4
	cmp.w	#10,d4
	blo.s	.i
	tst.w	I_DOT_TARGET(a5)	; (the original shades the target by the distance of object 10, the counter of its loop)
	bmi.s	.f
	moveq	#10,d4
	bsr	.seen
	bsr	flight_length
	move.l	d0,in_dist+40
.f:	rts
; object d4.w -> a0 -> place in the frame of the camera
.seen:	mulu.w	#12,d4
	lea	O_POS(a5,d4.l),a0
	lea	O_POS+12*CAM(a5),a1
	bsr	in_from
	lea	in_v,a0
	moveq	#CAM,d0
	lea	in_w,a2
	bsr	frame_of
	lea	in_w,a0
	rts

; Dot d4.w : azimuth d1.w, elevation d2.w (0xaa7c).
radar_place:
	lea	I_RADAR(a5),a0
	move.w	d1,d0
	bpl.s	.p
	neg.w	d0
.p:	moveq	#4,d3
	cmp.w	#45,d0
	blt.s	.q
	moveq	#6,d3
.q:	ext.l	d1
	divs.w	d3,d1
	add.w	(a0),d1
	cmp.w	4(a0),d1
	bge.s	.a
	move.w	4(a0),d1
.a:	cmp.w	8(a0),d1
	ble.s	.b
	move.w	8(a0),d1
.b:	move.w	d1,I_DOT_X(a5,d4.w*2)
	neg.w	d2
	ext.l	d2
	divs.w	#3,d2
	add.w	2(a0),d2
	cmp.w	6(a0),d2
	bge.s	.c
	move.w	6(a0),d2
.c:	cmp.w	10(a0),d2
	ble.s	.d
	move.w	10(a0),d2
.d:	move.w	d2,I_DOT_Y(a5,d4.w*2)
	rts

; Navigation point (0xacd8), navigation screen : its dot (number 10), its distance.
radar_point:
	bsr	in_slot
	cmp.w	#NAVIGATION,d0
	bne.s	.f
	bsr	point_aimed
	tst.w	d0
	bne.s	.f
	move.l	a4,a0
	lea	O_POS(a5),a1
	bsr	in_from
	lea	in_v,a0
	moveq	#0,d0
	lea	in_w,a2
	bsr	frame_of
	lea	in_w,a0
	bsr	spherical
	asr.l	#8,d0
	move.l	d0,I_RANGE(a5)
	moveq	#10,d4
	bra	radar_place
.f:	rts

; Colour of object d4.w on the radar (0xadb6) -> d0.w ; -1 : none. Keeps d4.
dot_colour:
	move.w	O_TYPE(a5,d4.w*2),d1
	beq	.no
	move.w	O_W641E(a5,d4.w*2),d0
	cmp.w	#$3d,d0
	beq.s	.unk
	cmp.w	#$2c,d0
	beq.s	.unk
	cmp.w	#12,d1
	blt.s	.small
	move.w	O_SIDE(a5,d4.w*2),d0
	cmp.w	#12,d1
	bgt.s	.big
	lea	CO_ENEMY(a5),a0
	cmp.w	#1,d0
	beq.s	.ok
	lea	CO_OWN(a5),a0
	tst.w	d0
	beq.s	.ok
	lea	CO_TEXT(a5),a0
	bra.s	.ok
.big:	lea	CO_BIG(a5),a0
	cmp.w	#1,d0
	beq.s	.ok
	lea	CO_NAV(a5),a0
	move.w	$6e1e(a5,d4.w*2),d0
	cmp.w	$b1d4(a5),d0
	beq.s	.ok
	lea	CO_GONE(a5),a0
	bra.s	.ok
.small:	cmp.w	#11,d1
	bne.s	.no
	tst.b	I_TARGET(a5,d4.w)
	bne.s	.no
.unk:	lea	CO_UNKNOWN(a5),a0
.ok:	moveq	#0,d0
	move.b	(a0),d0
	rts
.no:	moveq	#-1,d0
	rts

	section	bss
	even
in_v:		ds.l	3
in_w:		ds.l	3
in_dist:	ds.l	11
in_col:		ds.w	11
in_i:		ds.w	1
	section	text
