; autopilot.i - the autopilot of Wing Commander II (model tools-py/wc/autopilot.py, docs/analysis.md "Autopilot") : key A (0x66e9),
; its check and message (0x9409), the autopilot itself (0x2948c) : the ships of the player's wing follow him, the view from outside
; for 120 images (13, the jump's), leaps of 400 towards the navigation point aimed at, then the wing in formation behind him and the
; cockpit again. ap_image : each of the 120 images shown (fly.s : drawn and paced ; loop_t.s : nothing).
; Left out (as the model) : the file auto.$$$ (93A3), the scene of an event (0x52fc3), the flight recorder (0x43bc0).

AP_GOING	equ	$79A0		; 1 : the autopilot going on (left at 1 by a refusal, as the original)
AP_MODE		equ	$AE		; 4 : the autopilot's leaps
AP_COUNT	equ	$799E		; the followers that are not the wingman
AP_LIST		equ	$44E3		; bytes : the points offered ; 44E2 : the one chosen
AP_CHOICE	equ	$44E2
AP_FORM		equ	$65E0		; per ship : its place in the formation (3 words)
AP_TEXT		equ	$96E		; texts (offsets of the data) : "Jump Point", "Already Near", "Enemy Near", "Hazard Near"
AP_NEAR		equ	$985
AP_ENEMY	equ	$992
AP_HAZARD	equ	$99D

; Key A just pressed (0x66e9 ; not with Alt) : DC = 0 ; screen 1 on the navigation (0xd694(1, 5)) ; the autopilot. Keeps every
; register.
ap_key:	movem.l	d0-d7/a0-a4,-(sp)
	move.w	SHIFTS(a5),d0
	and.w	#$600,d0
	bne.s	.f
	clr.w	$dc(a5)
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#NAVIGATION,d0
	beq.s	.a
	moveq	#NAVIGATION,d0
	bsr	vc_screen_mode
.a:	bsr	ap_start
.f:	movem.l	(sp)+,d0-d7/a0-a4
	rts

; d0.w = 1 : the message said -> d0.w = 1 : the autopilot may start (0x9409). Not without points, an enemy player, in the first 8
; images ; the point aimed at out of the system : "Jump Point" ; a big ship of order 6 in this sector not yet at the point : "Wait
; for %s" ; then, each in the place of the others : near the point, an enemy near, asteroids. The text said at the bottom of the
; centre screen (0x9304), not if it is there already. Destroys the others.
ap_check:
	move.w	d0,ap_say
	tst.b	I_NCHOICE(a5)
	beq	.no
	cmp.w	#1,O_SIDE(a5)
	beq	.no
	cmp.w	#8,$8f1(a5)
	blt	.no
	moveq	#0,d4			; the text
	bsr	point_aimed		; (a4 : the point)
	tst.w	d0
	beq.s	.d
	move.w	#AP_TEXT,d4
.d:	move.l	a4,a0
	moveq	#0,d0
	bsr	w_way_to
	move.w	d0,d6			; the distance
	moveq	#1,d7
.w:	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt.s	.w1
	cmp.w	#6,A_ORDER(a5,d7.w*2)
	bne.s	.w1
	move.w	$6edc(a5,d7.w*2),d0
	cmp.w	$441c(a5),d0
	bne.s	.w1
	OVEC	A_GOAL,d7,a0
	move.l	(a0),d0
	cmp.l	(a4),d0
	bne.s	.wait
	move.l	4(a0),d0
	cmp.l	4(a4),d0
	bne.s	.wait
	move.l	8(a0),d0
	cmp.l	8(a4),d0
	bne.s	.wait
.w1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.w
	bra.s	.n
.wait:	move.w	$8f3(a5),d4		; sprintf(8F3, "Wait for %s", its callsign) (0x2d01)
	lea	(a5,d4.w),a0
	lea	.for(pc),a1
.c1:	move.b	(a1)+,(a0)+
	bne.s	.c1
	subq.l	#1,a0
	move.w	$6ea0(a5,d7.w*2),d0
	lea	.null(pc),a1
	beq.s	.c2
	lea	(a5,d0.w),a1
.c2:	move.b	(a1)+,(a0)+
	bne.s	.c2
.n:	cmp.w	#$1f40,d6
	bge.s	.e
	move.w	#AP_NEAR,d4
	bra.s	.s
.e:	move.w	#$3e80,d1
	ifd	HOME_DEMO		; (fly.s's test : the enemies ignored)
	bra.s	.h
	endc
	bsr	w_enemy_near_r
	beq.s	.h
	move.w	#AP_ENEMY,d4
	bra.s	.s
.h:	tst.w	$44c9(a5)
	beq.s	.s
	move.w	#AP_HAZARD,d4
.s:	tst.w	d4
	beq.s	.yes
	tst.w	ap_say
	beq.s	.no
	cmp.w	#1,$b21c(a5)		; (radio.DSEG)
	bne.s	.say
	cmp.w	$b21a(a5),d4
	beq.s	.no
.say:	bsr	j_say
.no:	moveq	#0,d0
	rts
.yes:	moveq	#1,d0
	rts
.for:	dc.b	"Wait for ",0
.null:	dc.b	"(null)",0
	even

; d7.w = ship -> Z = 1 : the player's wingman (0x2936b : 6EB4 = 0).
ap_wingman:
	tst.w	$6eb4(a5,d7.w*2)
	rts

; d7.w = ship, d0.w = setpoint (an integer) : its setpoint, its speed along its front (0x2938c). Keeps d7.
ap_setpoint:
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d7.w*4)
	move.l	d0,d1
	OVEC	O_FRONT,d7,a0
	lea	O_SPEED-O_FRONT(a0),a2
	move.l	d1,d0
	bra	v_times

; a2 = place, d1.w, d2.w, d3.w = along the right, top, front of the player (0 : none) : place of the player + them (0xda64).
ap_offset:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	O_POS(a5),a0
	move.l	a2,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	lea	O_RIGHT(a5),a3
	moveq	#3-1,d7
.a:	move.w	d1,d4
	beq.s	.n
	lea	ap_v,a0
	move.l	(a3),(a0)
	move.l	4(a3),4(a0)
	move.l	8(a3),8(a0)
	bsr	v_norm
	move.w	d4,d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	a2,a4
	lea	ap_w,a2
	bsr	v_times
	move.l	a2,a1
	move.l	a4,a2
	move.l	a2,a0
	bsr	v_add
.n:	move.w	d2,d1
	move.w	d3,d2
	lea	AXIS(a3),a3
	dbra	d7,.a
	movem.l	(sp)+,d1-d7/a0-a4
	rts

; d7.w = ship, d6.w = its rank -> d6.w = the next : its place behind the player (0x293b4) : the wingman at his place in the
; formation ; the others in a line behind, at +-650 in turn (the last one in the middle), 1800 further back each two, 500 higher
; if the wingman is in the way. Keeps d7.
ap_place:
	movem.l	d1-d5/a0-a2,-(sp)
	OVEC	O_POS,d7,a2
	bsr	ap_wingman
	bne.s	.o
	move.w	d7,d0
	mulu.w	#6,d0
	lea	AP_FORM(a5,d0.l),a0
	move.w	(a0)+,d1
	move.w	(a0)+,d2
	move.w	(a0),d3
	bra.s	.p
.o:	addq.w	#1,d6
	move.w	#$28a,d1
	btst	#0,d6
	bne.s	.x
	neg.w	d1
.x:	cmp.w	AP_COUNT(a5),d6
	bne.s	.z
	moveq	#0,d1
.z:	move.w	d6,d3
	asr.w	#1,d3
	cmp.w	#1,d3
	bge.s	.z1
	moveq	#1,d3
.z1:	muls.w	#-$708,d3
	moveq	#0,d2
	move.w	G_WINGMAN(a5),d4
	cmp.w	#-1,d4
	beq.s	.p
	move.w	d4,d0
	mulu.w	#6,d0
	move.w	AP_FORM+4(a5,d0.l),d0
	sub.w	d3,d0
	ext.l	d0
	bpl.s	.y
	neg.l	d0
.y:	move.w	O_RADIUS(a5,d7.w*2),d5
	add.w	O_RADIUS(a5,d4.w*2),d5
	ext.l	d5
	cmp.l	d5,d0
	bge.s	.p
	move.w	#$1f4,d2
.p:	bsr	ap_offset
	movem.l	(sp)+,d1-d5/a0-a2
	rts

; d7.w = pilot -> Z = 1 : the player's (C1B4) or one of his wing's (C1B6, 8) (0x3276c).
ap_in_wing:
	cmp.w	$c1b4(a5),d7
	beq.s	.f
	lea	$c1b6(a5),a0
	moveq	#8-1,d0
.l:	cmp.w	(a0)+,d7
	dbeq	d0,.l
.f:	rts

; -> Z = 0 : an enemy fighter or ship (not of order 5) within 3E80 of the player (0x407f4(1)).
ap_enemy_close:
	movem.l	d1-d7,-(sp)
	moveq	#0,d7
.l:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq.s	.n
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.n
	cmp.w	#5,A_ORDER(a5,d7.w*2)
	beq.s	.n
	moveq	#0,d0
	move.w	d7,d1
	bsr	w_distance
	cmp.w	#$3e80,d0
	blt.s	.y
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.l
	moveq	#0,d0
	bra.s	.f
.y:	moveq	#1,d0
.f:	movem.l	(sp)+,d1-d7
	tst.w	d0
	rts

; A step and its image (0x5b68, 0x7139 : 0x7031, the line's time 0x9a6a, the cockpit's logic 0xd584), shown (ap_image).
ap_frame:
	bsr	logic_step
	bsr	image_step
	bsr	rd_tick
	bsr	instr_logic
	bra	ap_image

; d0.w = view : nothing in the first 8 images ; else the view again (0x483ce(n, 0) -> 0x48451).
ap_view:
	cmp.w	#8,$8f1(a5)
	blt.s	.f
	cmp.w	#13,d0
	beq	j_view
	move.w	#-1,G_VIEW(a5)
	bra	change_view
.f:	rts

; The autopilot (0x2948c).
ap_start:
	move.w	AP_MODE(a5),ap_saved
	move.w	#1,ap_restore
	move.w	#1,AP_GOING(a5)
	moveq	#0,d0
	move.b	AP_CHOICE(a5),d0
	move.b	AP_LIST(a5,d0.w),d0
	mulu.w	#26,d0
	lea	T_POINTS(a5,d0.l),a0
	lea	ap_target,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	moveq	#1,d0
	bsr	ap_check
	tst.w	d0
	beq	.r
	cmp.b	#$ff,$7d9a(a5)		; (the scene of an event, 0x52fc3 : with the scenes)
	beq.s	.sc
	tst.w	$7d9f(a5)
	beq.s	.sc
	clr.w	$7da3(a5)
	clr.w	$7d9f(a5)
	st	$7d9a(a5)
	cmp.w	#1,$b0(a5)
	beq	.r
.sc:	move.w	$441c(a5),d0		; the point in the sector we are in : its ships kept
	bsr	ms_sec
	lea	$1f(a0),a1
	move.w	$2b(a0),d5
	add.w	#$19,d5
	bsr	point_aimed
	move.l	a4,a0
	lea	ap_v,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	cmp.w	d5,d0
	bge.s	.rm
	clr.w	ap_restore
.rm:	moveq	#0,d0			; (type 0Bh : removed)
.b:	cmp.w	#$b,O_TYPE(a5,d0.w*2)
	bne.s	.b1
	move.w	d0,-(sp)
	bsr	w_remove
	move.w	(sp)+,d0
.b1:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.b
	clr.w	$46d8(a5)		; (0x306e7 : no target)
	st	I_TARGET(a5)
	move.w	G_WINGMAN(a5),d7
	cmp.w	#-1,d7
	beq.s	.nw
	st	I_TARGET(a5,d7.w)
	move.w	#-1,$717c(a5)
	moveq	#10,d0
	bsr	a_mode
.nw:	clr.w	$b20b(a5)		; (0x9241)
	clr.w	$b20d(a5)
	clr.w	$b21a(a5)
	clr.w	$b21c(a5)
	clr.b	$b20a(a5)
	clr.b	$b219(a5)
	ifd	SOUND
	bsr	ap_silence		; (0x84dc : 0x1436f, the sound effects stopped)
	endc
	clr.w	$c41c(a5)
	clr.w	$c41a(a5)
	clr.w	$b17e(a5)
	clr.w	$b17c(a5)
	clr.w	AP_COUNT(a5)
	moveq	#0,d7			; the followers : -1
.fo:	lea	ap_follow,a3
	clr.b	(a3,d7.w)
	clr.l	O_SETPOINT(a5,d7.w*4)
	OVEC	O_SPEED,d7,a0
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt	.fn
	cmp.w	#9,O_STATE(a5,d7.w*2)
	beq	.fn
	tst.w	O_SIDE(a5,d7.w*2)
	bne	.fn
	move.w	d7,-(sp)
	move.w	O_PILOT(a5,d7.w*2),d7
	bsr	ap_in_wing
	movem.w	(sp)+,d7		; (Z kept)
	bne.s	.fr
	move.w	d7,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a1
	move.w	#$2710,d1
	bsr	w_enemy_near_at
	bne.s	.fn
	lea	ap_follow,a3
	st	(a3,d7.w)
	clr.w	O_AIMED_R(a5,d7.w*2)
	clr.w	O_ROLL(a5,d7.w*2)
	clr.w	O_AIMED_P(a5,d7.w*2)
	clr.w	O_PITCH(a5,d7.w*2)
	clr.w	O_AIMED_Y(a5,d7.w*2)
	clr.w	O_YAW(a5,d7.w*2)
	move.w	#-1,O_STATE(a5,d7.w*2)
	tst.w	d7
	beq.s	.fn
	cmp.w	G_WINGMAN(a5),d7
	beq.s	.fn
	addq.w	#1,AP_COUNT(a5)
	bra.s	.fn
.fr:	tst.w	ap_restore
	beq.s	.fn
	move.w	d7,d0
	bsr	w_remove
.fn:	addq.w	#1,d7
	cmp.w	#10,d7
	blo	.fo
	lea	ap_target,a0
	moveq	#0,d0
	bsr	w_way_to
	move.w	d0,ap_d0
	moveq	#0,d0
	lea	ap_target,a0
	bsr	w_look_at
	moveq	#0,d7
	moveq	#$3c,d0
	bsr	ap_setpoint
	move.b	#1,ap_follow
	moveq	#0,d6			; the rank
	moveq	#1,d7
.fw:	lea	ap_follow,a3
	cmp.b	#-1,(a3,d7.w)
	bne	.fx
	OVEC	A_GOAL,d7,a0		; d5 : its goal is the point
	lea	ap_target,a1
	moveq	#0,d5
	cmpm.l	(a0)+,(a1)+
	bne.s	.g
	cmpm.l	(a0)+,(a1)+
	bne.s	.g
	cmpm.l	(a0)+,(a1)+
	bne.s	.g
	moveq	#1,d5
.g:	move.w	d7,d0
	moveq	#0,d1
	bsr	w_distance
	moveq	#1,d1
	bsr	ap_wingman
	beq.s	.k
	cmp.w	#$4e20,d0
	ble.s	.g1
	moveq	#3,d1
	tst.w	d5
	beq.s	.k
	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	bne.s	.k
	moveq	#2,d1
	bra.s	.k
.g1:	tst.w	d5
	bne.s	.k
	moveq	#3,d1
.k:	lea	ap_follow,a3
	move.b	d1,(a3,d7.w)
	cmp.w	#1,d1
	bne.s	.fx
	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	bne.s	.fx
	bsr	ap_place
	moveq	#0,d0
	move.w	d7,d1
	bsr	copy_frame
	move.l	O_SETPOINT(a5),O_SETPOINT(a5,d7.w*4)
	OVEC	O_SPEED,d7,a0
	move.l	O_SPEED(a5),(a0)+
	move.l	O_SPEED+4(a5),(a0)+
	move.l	O_SPEED+8(a5),(a0)
.fx:	addq.w	#1,d7
	cmp.w	#10,d7
	blo	.fw
	move.w	#4,AP_MODE(a5)
	moveq	#13,d0			; (0x29340(13, 0, 120))
	bsr	ap_view
	move.w	#120,ap_n
.im:	bsr	ap_frame
	subq.w	#1,ap_n
	bne.s	.im
.lp:	cmp.w	#4,AP_MODE(a5)		; the leaps
	bne	.le
	lea	ap_target,a0
	lea	O_POS(a5),a1
	lea	ap_leap,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_norm
	move.l	#$19000,d0
	bsr	v_times
	lea	ap_leap,a0
	lea	O_POS(a5),a1
	move.l	a1,a2
	bsr	v_add
	bsr	ms_check_sector
	bsr	fd_areas
	lea	ap_target,a0
	moveq	#0,d0
	bsr	w_way_to
	move.w	d0,d5
	move.w	#$7fff,d6		; the nearest ship not following
	moveq	#0,d7
.nr:	cmp.w	#12,O_TYPE(a5,d7.w*2)
	blt.s	.nr1
	lea	ap_follow,a3
	tst.b	(a3,d7.w)
	bne.s	.nr1
	moveq	#0,d0
	move.w	d7,d1
	bsr	w_distance
	cmp.w	d6,d0
	bge.s	.nr1
	move.w	d0,d6
.nr1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.nr
	cmp.w	#$3e8,d5
	blo.s	.stop
	tst.w	$44c9(a5)
	bne.s	.stop
	cmp.w	#$fa0,d6
	blt.s	.stop
	bsr	ap_enemy_close
	beq	.lp
.stop:	move.w	ap_saved,AP_MODE(a5)
	bra	.lp
.le:	lea	O_POS(a5),a0		; one leap back
	lea	ap_leap,a1
	move.l	a0,a2
	bsr	v_sub
	move.w	O_VMAX(a5),d5		; the speed : the slowest follower's
	moveq	#0,d7
.v:	lea	ap_follow,a3
	tst.b	(a3,d7.w)
	beq.s	.v1
	moveq	#0,d0
	move.b	O_CLASS(a5,d7.w),d0
	mulu.w	#CLASS_SIZE,d0
	move.w	CLASSES+$2c(a5,d0.l),d0
	cmp.w	d5,d0
	bge.s	.v1
	move.w	d0,d5
.v1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.v
	moveq	#0,d6
	moveq	#0,d7
.p:	lea	ap_follow,a3
	tst.b	(a3,d7.w)
	beq.s	.p1
	move.w	O_SIDE(a5,d7.w*2),d0
	cmp.w	O_SIDE(a5),d0
	bne.s	.p1
	move.w	d5,d0
	bsr	ap_setpoint
	tst.w	d7
	beq.s	.p1
	lea	ap_follow,a3
	move.b	(a3,d7.w),d0
	cmp.b	#3,d0
	beq.s	.p3
	bsr	ap_place
	bra.s	.p1
.p3:	OVEC	A_GOAL,d7,a0
	move.l	a0,a4
	move.w	d7,d0
	bsr	w_way_to
	cmp.w	ap_d0,d0
	bge.s	.p1
	OVEC	O_POS,d7,a1
	move.l	(a4)+,(a1)+
	move.l	(a4)+,(a1)+
	move.l	(a4),(a1)
.p1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.p
	bsr	logic_step
	moveq	#0,d0
	bsr	ap_view
	clr.w	AP_GOING(a5)
.r:	rts

	ifd	SOUND
ap_silence:
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5fx,d2
	beq.s	.off
	move.l	d2,a5
	SND_LOCK
	bsr	mu_1436f
	SND_UNLOCK
.off:	movem.l	(sp)+,d0-d7/a0-a6
	rts
	endc

	section	bss
ap_target:	ds.l	3
ap_leap:	ds.l	3
ap_v:		ds.l	3
ap_w:		ds.l	3
ap_saved:	ds.w	1
ap_restore:	ds.w	1
ap_say:		ds.w	1
ap_d0:		ds.w	1
ap_n:		ds.w	1
ap_follow:	ds.b	10		; per ship : 1, 2, 3 : how it follows ; -1 : to choose ; 0 : not
	even
	section	text
