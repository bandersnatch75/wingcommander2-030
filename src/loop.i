; loop.i - flight loop of Wing Commander II : keys of the step, one step of the logic (timers, objects, camera), then what
; the rendering reads (projection of the objects, view of each ship, scenery following the camera), to the bit like the
; original (model : tools-py/wc/loop.py ; docs/analysis.md "Flight loop"). Radio and mission not yet there. After
; flight.i, controls.i ; with weapons.i (the step of the objects, their birth and end) ; a5 = state. Each entry point destroys d0-d7/a0-a4 unless stated.
; The program sets flames_data (address ; see flames) and provides loop_cockpit (d0.w = view : its cockpit must be drawn ; may destroy d0-d2/a0-a2).

T_ACOS		equ	$0C8A		; 257 words : arc cosine in degrees of 0..256
T_ROOT		equ	$0E8C		; work area of the square root (left at 0), its counter of calls
T_ROOT_N	equ	$0E94
G_AXES		equ	$0ADC		; three vectors : the world's axes
G_WIDTH		equ	$0B16		; width of the view
G_CLOAK		equ	$0AB4		; words : flashes of a ship that cloaks
G_PAUSE		equ	$00B0
G_SEEN		equ	$00BA		; object whose eyes the front view uses
G_STEPS		equ	$43C3
G_REF		equ	$43D4		; reference point of the scenery, the previous one
G_REF_OLD	equ	$43E0
G_NAV		equ	$441A		; object of the navigation cross (-1 : none)
G_POINT		equ	$4426		; point aimed at (byte)
T_POINTS	equ	$44F9		; navigation points, 26 bytes each
G_NEAR		equ	$6300		; nearest distance drawn
G_VIEW		equ	$9389		; 0 front, 1 right, 2 left, 3 rear
G_ORIGIN	equ	$9391
G_FAR_YAW	equ	$CDF0
G_FAR_PITCH	equ	$CDF4
G_DAMAGE_S	equ	$468E		; damage of the shields' generator (byte)
O_SCREEN_X	equ	$4768		; words : place from the centre of the view ; HIDDEN : not drawn
O_SCREEN_Y	equ	$47F4
O_DEPTH		equ	$4C9A
O_SCALE		equ	$4C0E		; 8.8
O_ANGLE		equ	$4880		; degrees
O_MIRROR	equ	$4B82
O_IMAGE		equ	$46DC
O_LOADED	equ	$6E32		; big ships : number of the image in memory
O_RADIUS	equ	$627A
O_SIZE		equ	$5F32
O_BORN		equ	$C432
O_710C		equ	$710C
O_CLOAKED	equ	$70A8
O_CLOAK_T	equ	$70D0
O_SHIELD	equ	$6680		; two words per ship : front, rear ; their maxima
O_SHIELD_MAX	equ	$6658
O_ENERGY	equ	$66F8
T_IMAGE		equ	$10B6		; bytes : image, mirrors of each view of a ship
T_MIRROR	equ	$1170
T_VIEW_A	equ	$B47C		; vectors : right, top of each view
T_VIEW_B	equ	$B764
C_ID		equ	$16
C_SHIELD	equ	$20
O_OWNER		equ	$6392		; bytes : ship an object is attached to
O_AIMED		equ	$63D8
O_HULL		equ	$6306
O_POINTER	equ	$4A24		; (far pointer of the original, as it is)
FLAME		equ	$2B		; class of the engine flames, their word 641E
HIDDEN		equ	$8001
CAM		equ	67		; objects : the camera, a work frame
WORK		equ	69
NVIEW		equ	$43
NOBJ		equ	70
SCENERY		equ	$28		; dust $28-$2F, distant stars $30-$36
FAR		equ	$30
SCENERY_END	equ	$37
AXIS		equ	O_TOP-O_RIGHT	; from an axis to the next : right, top, front

; --- primitives ---------------------------------------------------------------------------------------
; d0 = a, d1 = b -> d0 = integer root of a^2 + b^2 (0x106af : 64-bit sum, root by pairs of bits).
flight_hypot:
	movem.l	d7/a0,-(sp)
	bsr.s	.square			; d0 -> d3:d2 = d0^2
	move.l	d2,d6
	move.l	d3,d7
	move.l	d1,d0
	bsr.s	.square
	add.l	d6,d2
	addx.l	d7,d3			; sum : d3:d2
	clr.l	T_ROOT(a5)
	clr.l	T_ROOT+4(a5)
	addq.w	#1,T_ROOT_N(a5)
	moveq	#0,d0			; root
	moveq	#0,d1			; remainder (32 bits)
	moveq	#32-1,d4
	tst.l	d3			; leading zero pairs of bits skipped at once
	bne.s	.h
	tst.l	d2
	beq.s	.bit
	move.l	d2,d3
	moveq	#0,d2
	moveq	#32-1-16,d4
.h:	bfffo	d3{0:32},d5
	lsr.w	#1,d5			; pairs
	beq.s	.bit
	sub.w	d5,d4
	add.w	d5,d5
	move.l	d2,d6
	lsl.l	d5,d3
	lsl.l	d5,d2
	moveq	#32,d7
	sub.w	d5,d7
	lsr.l	d7,d6
	or.l	d6,d3
.bit:	moveq	#2-1,d5
.two:	lsl.l	#1,d2
	roxl.l	#1,d3
	roxl.l	#1,d1
	dbra	d5,.two
	add.l	d0,d0
	move.l	d0,d5
	add.l	d5,d5
	addq.l	#1,d5			; try = root << 1 | 1
	cmp.l	d5,d1
	bcs.s	.no
	sub.l	d5,d1
	addq.l	#1,d0
.no:	dbra	d4,.bit
	movem.l	(sp)+,d7/a0
	rts
.square:
	tst.l	d0			; |d0| squared -> d3:d2 ; keeps d1
	bpl.s	.p
	neg.l	d0
.p:	move.l	d1,-(sp)
	move.l	d0,d1
	move.w	d0,d2
	mulu.w	d1,d2			; low x low
	swap	d1
	move.w	d1,d3
	mulu.w	d3,d3			; high x high
	mulu.w	d0,d1			; low x high
	moveq	#0,d5
	add.l	d1,d1			; x 2 (carry : bit 49)
	addx.l	d5,d5
	swap	d5
	add.l	d5,d3
	move.l	d1,d5
	swap	d5
	clr.w	d5
	clr.w	d1
	swap	d1
	add.l	d5,d2
	addx.l	d1,d3
	move.l	(sp)+,d1
	rts

; d0.w = x (8.8) -> d0.l = arc cosine, degrees (0x10593) ; |x| > 1 : |x| as it is. Destroys d1.
flight_acos:
	moveq	#0,d1
	tst.w	d0
	bpl.s	.p
	moveq	#1,d1
	neg.w	d0
.p:	cmp.w	#$100,d0
	bhi.s	.f
	add.w	d0,d0
	move.w	T_ACOS(a5,d0.w),d0
	tst.w	d1
	beq.s	.f
	neg.w	d0
	add.w	#180,d0
.f:	ext.l	d0
	rts

; d0.w = n -> d0.w = 0 to n, other generator (0x16ac7(0, n) ; 0x16aaa : e = 3 e + (low word << 16)). Destroys d1, d2.
flight_random3:
	move.w	d0,-(sp)
	move.w	E_RANDOM3+2(a5),d1
	swap	d1
	move.w	E_RANDOM3(a5),d1
	move.l	d1,d2
	add.l	d1,d1
	add.l	d2,d1
	swap	d2
	clr.w	d2
	add.l	d2,d1
	move.w	d1,E_RANDOM3(a5)
	swap	d1
	move.w	d1,E_RANDOM3+2(a5)
	moveq	#0,d0
	move.w	d1,d0
	moveq	#0,d2
	move.w	(sp)+,d2
	addq.l	#1,d2
	btst	#16,d2			; (n = $ffff : the whole word)
	bne.s	.f
	divu.w	d2,d0
	swap	d0
.f:	rts

; d0.w = n -> d0.l = -n to n (0x4037f). Destroys d1-d4.
so2_spread:
	move.w	ls_d,d0
	and.w	#$fffe,d0
	bsr	flight_random
	ext.l	d0
	moveq	#0,d1
	move.w	ls_d,d1
	sub.l	d1,d0
	asr.l	#1,d0
	ext.l	d0
	rts

random_sign:
	move.w	d0,-(sp)
	add.w	d0,d0
	bsr	flight_random
	sub.w	(sp)+,d0
	ext.l	d0
	rts

; a0 = vector, d0.w = object, a2 = output (another vector) : components on its axes (0xe8c3). Keeps a0, a2.
frame_of:
	move.l	a2,-(sp)
	mulu.w	#12,d0
	lea	O_RIGHT(a5,d0.l),a1
	bsr	flight_dot
	move.l	d0,(a2)+
	lea	AXIS(a1),a1
	bsr	flight_dot
	move.l	d0,(a2)+
	lea	AXIS(a1),a1
	bsr	flight_dot
	move.l	d0,(a2)
	move.l	(sp)+,a2
	rts

; a0 = vector -> d0 = length, d1.w = azimuth, d2.w = elevation (0xdf2d) ; zero vector : 0, 0, 0.
spherical:
	move.l	a0,-(sp)
	bsr	flight_length
	move.l	(sp)+,a0
	move.l	d0,d7
	bne.s	.n
	moveq	#0,d1
	moveq	#0,d2
	rts
.n:	move.l	(a0),d0
	move.l	8(a0),d1
	bsr	flight_hypot
	move.l	d0,d1
	move.l	8(a0),d0
	bsr	flight_fdiv
	bsr	flight_acos
	tst.l	(a0)
	bpl.s	.a
	neg.w	d0
.a:	move.w	d0,-(sp)
	move.l	4(a0),d0
	move.l	d7,d1
	bsr	flight_fdiv
	bsr	flight_acos
	sub.w	#90,d0
	move.w	d0,d2
	move.w	(sp)+,d1
	move.l	d7,d0
	rts

; d0.w = object i, d1.w = object j : axes of i -> j (0xe7c7). Destroys d0, d1, a0, a1.
copy_frame:
	mulu.w	#12,d0
	mulu.w	#12,d1
	lea	O_RIGHT(a5,d0.l),a0
	lea	O_RIGHT(a5,d1.l),a1
	bsr.s	copy_vec
	lea	AXIS-12(a0),a0
	lea	AXIS-12(a1),a1
	bsr.s	copy_vec
	lea	AXIS-12(a0),a0
	lea	AXIS-12(a1),a1
copy_vec:
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	rts
; (a0)+ = -> (a1)+, opposite
neg_vec:
	moveq	#3-1,d1
.c:	move.l	(a0)+,d0
	neg.l	d0
	move.l	d0,(a1)+
	dbra	d1,.c
	rts

; a0 = vector, d7 = factor, a1 = output : (a1) += a0 x d7 (fmul). a0, a1 advance by 12.
add_times:
	move.l	d7,-(sp)
	moveq	#3-1,d7
.c:	move.l	(a0)+,d0
	move.l	(sp),d1
	bsr	flight_fmul
	add.l	d0,(a1)+
	dbra	d7,.c
	move.l	(sp)+,d7
	rts

; --- keys ---------------------------------------------------------------------------------------------
; loop_held (128 bytes by PC code, not zero : held) -> loop_events, one step of the original's keyboard driver : press,
; nothing at the next step, then a repeat per step, release ; in the order of the codes. Destroys d0, d1, a0-a2.
keyboard_step:
	lea	loop_held+1,a0
	lea	loop_age+1,a1
	lea	loop_events,a2
	moveq	#1,d1
.k:	move.b	(a1),d0
	tst.b	(a0)+
	beq.s	.up
	tst.b	d0
	bne.s	.old
	move.b	#1,(a1)
	moveq	#4,d0
	bra.s	.put
.old:	subq.b	#1,d0
	bne.s	.rep
	move.b	#2,(a1)
	bra.s	.n
.rep:	moveq	#6,d0
	bra.s	.put
.up:	tst.b	d0
	beq.s	.n
	clr.b	(a1)
	moveq	#5,d0
.put:	move.w	d0,(a2)+
	move.w	d1,(a2)+
.n:	addq.l	#1,a1
	addq.w	#1,d1
	cmp.w	#128,d1
	blo.s	.k
	clr.w	(a2)
	rts

; loop_events (words : 4 press, 5 release, 6 repeat ; PC code ; 0 : end) -> key of the step, stick (0x6246) ; d7.w = 1 : a key repeats.
input_step:
	moveq	#0,d7
	move.b	KEY(a5),KEY+1(a5)
	move.w	STICK_Y(a5),$4416(a5)
	move.w	STICK_P(a5),$4414(a5)
	move.w	STICK_R(a5),$4418(a5)
	clr.w	$adb8(a5)
	clr.w	$adb2(a5)
	clr.b	$10b(a5)
	or.b	#$80,KEY(a5)
	lea	loop_events,a3
	tst.w	CURSOR_USED(a5)
	bne.s	.ev
	move.l	a3,a0			; a key released : the stick goes back to the centre
.r:	move.w	(a0)+,d0
	beq.s	.ev
	addq.l	#2,a0
	cmp.w	#5,d0
	bne.s	.r
	clr.w	STICK_R(a5)
	clr.w	STICK_P(a5)
	clr.w	STICK_Y(a5)
.ev:	move.w	(a3)+,d0
	beq.s	.f
	move.w	(a3)+,d1
	cmp.w	#5,d0
	beq.s	.ev
	blo.s	.one
	moveq	#1,d7
.one:	clr.w	$ec(a5)
	move.b	d1,KEY(a5)
	bsr	stick_keyboard		; (keeps a3)
	bra.s	.ev
.f:	rts

; Keys of the step (0x6658) : stick, views F1-F4 (F5-F9 : views.i), + and -, Backspace (stop), Tab and keypad * (afterburner) ;
; loop_alt : Alt or Control held.
keys_step:
	move.b	#1,$a319(a5)
	move.b	#1,$a318(a5)
	bsr	input_step
	move.w	d7,-(sp)
	bsr	rotations_player
	move.w	(sp)+,d7
	moveq	#0,d0
	move.b	KEY(a5),d0
	cmp.b	#$19,d0			; P : the pause (0x52350 : the box, Ctrl+P : none) asked to the program (loop_pause), once
	bne.s	.np			;  until P is let go (the original clears its keys' tables after it)
	tst.b	loop_pblock
	bne	.f
	st	loop_pblock
	move.b	#1,loop_pause
	move.w	SHIFTS(a5),d1
	and.w	#$1800,d1
	beq	.f
	move.b	#2,loop_pause
	rts
.np:	sf	loop_pblock
	cmp.b	#$3b,d0
	blo.s	.nv
	cmp.b	#$3e,d0
	bhi	.out
	clr.w	CURSOR_USED(a5)
	and.w	#$7f,d0
	move.b	.views-$3b(pc,d0.w),d0
	bra	change_view
.nv:	cmp.b	#$0d,d0
	beq	.plus
	cmp.b	#$0c,d0
	beq	.minus
	cmp.b	#$4e,d0
	beq	.plus
	cmp.b	#$4a,d0
	beq	.minus
	cmp.b	#$0e,d0
	beq	.stop
	cmp.b	#$0f,d0
	beq	.tab
	cmp.b	#$37,d0
	beq	.tab
	cmp.b	#$39,d0
	beq	w_trigger
	tst.w	d7			; a key held, or the one of the step before : once
	bne.s	.r
	cmp.b	KEY+1(a5),d0
	beq.s	.r
	cmp.b	#$1c,d0
	beq	w_missile_key
	cmp.b	#$22,d0
	beq	w_weapon_key
	cmp.b	#$11,d0
	beq	w_weapon_key
	cmp.b	#$12,d0			; Ctrl+E : the ejection (eject.i)
	beq	ej_key
	tst.b	loop_cheats		; Ctrl+I, Ctrl+K : the cheats (the program's choice : never in the tests)
	beq.s	.r
	cmp.b	#$17,d0
	beq	cheat_invulnerable
	cmp.b	#$25,d0
	beq	cheat_kill
.r:	rts
.out:	cmp.b	#$43,d0			; F5, F6, F7, F8, F9 : the views from outside (views.i ; d1 : F8 and F9 once)
	bhi	.nv			; (above : keypad - and + ; they went to .f, 2026-12-26)
.o1:	moveq	#0,d1
	tst.w	d7
	bne.s	.o2
	cmp.b	KEY+1(a5),d0
	beq.s	.o2
	moveq	#1,d1
.o2:	bra	v_key
.views:	dc.b	0,2,1,3
.plus:	moveq	#1,d0
	bra.s	.thr
.minus:	moveq	#-1,d0
.thr:	tst.b	loop_alt
	bne.s	.f
	bra	throttle
.stop:	clr.l	O_SETPOINT(a5)
.f:	rts
.tab:	cmp.w	#$33,O_W641E(a5)
	bne	afterburner_key
	rts

; --- one step (0x5b68) --------------------------------------------------------------------------------
logic_step:
	addq.l	#4,$d130(a5)		; the 60 Hz clock (the interrupt's in the original) : 4 ticks a step (the screens' messages)
	bsr	ms_pending		; (the pending event, the sector : mission.i)
	bsr	w_lights
	bsr	w_timers
	tst.w	G_PAUSE(a5)		; (4 : the player is dead)
	bne.s	.p
	bsr	w_objects
	bsr	camera
	bsr	snd_passing
	addq.w	#1,G_STEPS(a5)
.p:	rts

; d0.w = ship : shields + 1 every n steps (0x2fee8). Destroys d0-d4, a0.
shields:
	move.w	d0,d4
	move.b	G_DAMAGE_S(a5),d1	; player, generator damaged : one step in damage + 1
	tst.w	d4
	bne.s	.a
	tst.b	d1
	ble.s	.a
	ext.w	d1
	addq.w	#1,d1
	move.w	G_STEPS(a5),d0
	ext.l	d0
	divs.w	d1,d0
	swap	d0
	tst.w	d0
	bne.s	.f
.a:	lea	O_SHIELD(a5,d4.w*4),a0
	move.b	O_CLASS(a5,d4.w),d0
	ext.w	d0
	muls.w	#CLASS_SIZE,d0
	move.w	CLASSES+C_SHIELD(a5,d0.l),d3
	moveq	#2-1,d2
.k:	move.w	O_SHIELD_MAX-O_SHIELD(a0),d1
	cmp.w	(a0),d1
	bge.s	.b
	move.w	d1,(a0)
.b:	beq.s	.n
	cmp.w	(a0),d1
	ble.s	.n
	move.w	G_STEPS(a5),d0
	ext.l	d0
	divs.w	d3,d0
	swap	d0
	tst.w	d0
	bne.s	.n
	addq.w	#1,(a0)
.n:	addq.l	#2,a0
	dbra	d2,.k
.f:	rts

; d0.w = ship : energy of the guns up to 100 (0x2ffb4). Destroys d0-d4, a0.
energy:
	move.w	d0,d4
	bne.s	.a
	tst.b	G_DAMAGE_S(a5)
	beq.s	.a
	moveq	#4,d0
	bsr	flight_random3
	move.b	G_DAMAGE_S(a5),d1
	ext.w	d1
	cmp.w	d1,d0
	blt.s	.f
.a:	move.w	O_ENERGY(a5,d4.w*2),d0
	cmp.w	#100,d0
	bge.s	.f
	lea	O_SHIELD(a5,d4.w*4),a0
	move.w	(a0),d1
	add.w	2(a0),d1
	move.w	O_SHIELD_MAX-O_SHIELD(a0),d2
	add.w	O_SHIELD_MAX-O_SHIELD+2(a0),d2
	addq.w	#1,d0
	cmp.w	d2,d1
	blt.s	.b
	addq.w	#1,d0			; shields full : twice as fast
.b:	cmp.w	#100,d0
	ble.s	.c
	moveq	#100,d0
.c:	cmp.w	#-5,d0
	bge.s	.d
	addq.w	#1,d0
.d:	move.w	d0,O_ENERGY(a5,d4.w*2)
.f:	rts

; Camera (0x47a0e, views from the cockpit ; 13 : the jump's ; 5 : chasing 43C7 (F5, F9 ; the death's, death.i) ; 10 : the death's ;
; 8 : the target, 15 : the wing (F7, F6 : views.i)) : axes, speed, position of object 67. Destroys d0, d1, a0-a2 (views 5, 8, 15 :
; d0-d7, a0-a4).
camera:
	tst.w	$7d50(a5)
	bne	.f
	move.w	G_VIEW(a5),d0
	beq	.front
	cmp.w	#13,d0
	beq	j_camera		; (the jump's, jumps.i)
	cmp.w	#5,d0
	beq	.chase
	cmp.w	#8,d0
	beq	v_at_target		; (8 : at the target, views.i)
	cmp.w	#7,d0
	beq	v_missile_camera	; (7 : the player's missile, views.i)
	cmp.w	#15,d0
	bne.s	.nw
	moveq	#0,d0			; (15 : the wing, 0x2b6c0(0))
	bra	v_wing
.nw:	lea	O_RIGHT+12*CAM(a5),a1
	cmp.w	#3,d0
	beq.s	.rear
	cmp.w	#10,d0			; (the death's : behind the player, as 3)
	beq.s	.rear
	cmp.w	#2,d0
	beq.s	.left
	lea	O_FRONT(a5),a0		; right : right = -front, front = right
	bsr	neg_vec
	lea	O_RIGHT(a5),a0
	lea	O_FRONT+12*CAM(a5),a1
	bsr	copy_vec
	bra.s	.top
.left:	lea	O_FRONT(a5),a0		; left : right = front, front = -right
	bsr	copy_vec
	lea	O_RIGHT(a5),a0
	lea	O_FRONT+12*CAM(a5),a1
	bsr	neg_vec
.top:	lea	O_TOP(a5),a0
	lea	O_TOP+12*CAM(a5),a1
	bsr	copy_vec
	moveq	#0,d0
	bra.s	.pos
.rear:	lea	O_RIGHT(a5),a0
	bsr	neg_vec
	lea	O_FRONT(a5),a0
	lea	O_FRONT+12*CAM(a5),a1
	bsr	neg_vec
	bra.s	.top
.front:	move.w	G_SEEN(a5),d0
	move.w	d0,-(sp)
	moveq	#CAM,d1
	bsr	copy_frame
	move.w	(sp)+,d0
.pos:	mulu.w	#12,d0
	lea	O_SPEED(a5,d0.l),a0
	lea	O_SPEED+12*CAM(a5),a1
	bsr	copy_vec
	lea	O_POS(a5,d0.l),a0
	lea	O_POS+12*CAM(a5),a1
	bsr	copy_vec
.f:	rts
.chase:	movem.l	d2-d7/a3-a4,-(sp)
	bsr	de_chase
	movem.l	(sp)+,d2-d7/a3-a4
	rts

; d0.b = view (0x48451(view, 0)) ; change_seen : d1.w = the object the views from outside look at (43C7 ; its radius the nearest
; distance, 10 at least ; -1 : 10). Nothing in the first 8 images of a flight (0x8ded) ; nothing if it is already this one (5 again :
; the slow camera on or off, 938B). Views 0-3 (the cockpit's), 5 (chasing 43C7), 8 (beside the player at his target), 10 (the death's),
; 13 (the jump's), 15 (the wing : views.i).
change_view:
	moveq	#0,d1
change_seen:
	ext.w	d0
	cmp.w	#8,$8f1(a5)
	blt	.f
	cmp.w	G_VIEW(a5),d0
	bne.s	.d
	cmp.w	#5,d0
	bne	.f
	moveq	#1,d0
	sub.w	$938b(a5),d0
	move.w	d0,$938b(a5)
	rts
.d:	cmp.w	#3,d0			; (its cockpit's picture there already : 0x39b67 not called)
	bgt.s	.c
	cmp.b	$b24(a5),d0
	bne.s	.c
	cmp.w	#-1,G_VIEW(a5)
	bne	.f
	move.w	d0,G_VIEW(a5)
	rts
.c:	cmp.w	#7,d0			; (7, the missile camera : a missile of the player)
	bne.s	.c7
	cmp.w	#-1,G_MISSILE(a5)
	beq	.f
.c7:	cmp.w	#1,$90c7(a5)
	bne.s	.t
	movem.w	d0-d1,-(sp)
	bsr	j_turret_off
	movem.w	(sp)+,d0-d1
.t:	move.b	d1,$43c7(a5)
	clr.w	$074a(a5)
	tst.w	d0
	bne.s	.a
	clr.w	$9123(a5)
	lea	G_LIGHTS(a5),a0		; lights of the hits, flash : out (0x39af0)
	moveq	#6+1-1,d2
.z:	lea	$89a4(a5),a1
	cmp.w	#1-1,d2
	bne.s	.z1
	lea	G_FLASH(a5),a0
.z1:	move.l	(a1)+,(a0)+
	move.w	(a1),(a0)+
	dbra	d2,.z
	move.w	#8,G_FLASH+4(a5)
.a:	move.w	d0,G_VIEW(a5)
	moveq	#10,d2			; (0x757f(10, its radius))
	cmp.w	#-1,d1
	beq.s	.b
	move.w	O_RADIUS(a5,d1.w*2),d2
	cmp.w	#10,d2
	bge.s	.b
	moveq	#10,d2
.b:	move.w	d2,G_NEAR(a5)
	move.w	d0,-(sp)
	cmp.w	#15,d0			; (15 : 0x2b6c0(1), its own cockpit's picture)
	bne.s	.n15
	moveq	#1,d0
	bsr	v_wing
	bra.s	.cam
.n15:	cmp.w	#3,d0
	ble.s	.k
	moveq	#6,d1			; (10, the death's : 6, no cockpit, the whole screen's window, B24 = 5)
	cmp.w	#10,d0
	beq.s	.k6
	moveq	#4,d1
.k6:	move.w	d1,d0
.k:	bsr	cockpit
	cmp.w	#5,(sp)			; (5 : the camera behind the object looked at first, 0x48770)
	bne.s	.n5
	bsr	de_chase_start
.n5:	cmp.w	#7,(sp)			; (7 : the camera beside the player's missile, 0x487f2)
	bne.s	.n7
	bsr	v_missile_start
.n7:	cmp.w	#8,(sp)			; (8 : the player's axes, still, 0x48890)
	bne.s	.cam
	moveq	#0,d0
	moveq	#CAM,d1
	bsr	copy_frame
	lea	O_SPEED+12*CAM(a5),a0
	bsr	v_zero
.cam:	addq.l	#2,sp
	bsr	camera
	bra	scenery_start
.f:	rts

; d0.w = n : the cockpit's picture n (0x39b67 ; 4 : none, the views from outside) : a talk on ends (0x9a4c, 0x2ac6a) ; B24 : the
; one there ; the view's sizes (loop_cockpit).
cockpit:
	move.w	d0,-(sp)
	bsr	rd_talking
	beq.s	.n
	bsr	rd_talk_end
.n:	move.w	(sp)+,d0
	cmp.b	$b24(a5),d0		; (this picture there already : only the window drawn again, 0x5a69)
	beq.s	.same
	move.b	d0,$b24(a5)
	cmp.w	#6,d0			; (6 : 0x1018d(5))
	bne.s	.b
	move.b	#5,$b24(a5)
.b:	cmp.w	#4,d0			; (0x1018e : the window of the views from outside from 0B25 (320 x 128 at line 24) or 0B35 (the
	blo.s	.w			;  whole screen), the PC's words ; the cockpit's : loop_cockpit, from P_VIEWS)
	lea	$b25(a5),a0
	beq.s	.w4
	lea	$b35(a5),a0
.w4:	move.w	(a0)+,d1
	ror.w	#8,d1
	move.w	d1,G_WIDTH(a5)
	lsr.w	#1,d1
	move.w	d1,G_WIDTH+4(a5)
	move.w	(a0)+,d1
	ror.w	#8,d1
	move.w	d1,G_WIDTH+2(a5)
	lsr.w	#1,d1
	move.w	d1,G_WIDTH+6(a5)
	move.w	(a0)+,d1
	ror.w	#8,d1
	move.w	d1,G_WIDTH+8(a5)
	move.w	(a0)+,d1
	ror.w	#8,d1
	move.w	d1,G_WIDTH+10(a5)
	lea	-8(a0),a0
	move.l	a0,d1			; (B22 : the table's address, the PC's order)
	sub.l	a5,d1
	ror.w	#8,d1
	move.w	d1,G_WIDTH+12(a5)
.w:	tst.w	d0
	bne	loop_cockpit
	clr.w	RD_SHOWN(a5)		; (the front cockpit : its screens drawn again, 0x9a31(0), 0x9a31(1), 0xd428)
	clr.w	RD_SHOWN+2(a5)
	bsr	in_screens
	moveq	#0,d0
	bra	loop_cockpit
.same:	rts

; --- scenery ------------------------------------------------------------------------------------------
; d0.w = s : becomes a grain of dust, born at this step (0x2bf7c). Destroys d1.
become_dust:
	move.w	G_STEPS(a5),O_BORN(a5,d0.w*2)
	clr.b	O_710C(a5,d0.w)
	move.w	#$2e,O_W641E(a5,d0.w*2)
	move.w	#4,O_TYPE(a5,d0.w*2)
	rts

; lp_s = grain, ls_p = point (vector, changed), d0.w = depth, ls_r, ls_t = right, top (longs) : grain at p + d x front + r x
; right + t x top of the camera, from its position ; random speed, angle (0x48937).
dust:	move.w	d0,-(sp)
	move.w	lp_s,d0
	bsr	become_dust
	moveq	#0,d7
	move.w	(sp)+,d7
	ext.l	d7
	lsl.l	#8,d7
	lea	O_FRONT+12*CAM(a5),a0
	lea	ls_p,a1
	bsr	add_times
	move.l	ls_r,d7
	lea	O_RIGHT+12*CAM(a5),a0
	lea	ls_p,a1
	bsr	add_times
	move.l	ls_t,d7
	lea	O_TOP+12*CAM(a5),a0
	lea	ls_p,a1
	bsr	add_times
	move.w	lp_s,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a1
	lea	O_POS+12*CAM(a5),a2
	lea	ls_p,a0
	moveq	#3-1,d7
.p:	move.l	(a0)+,d1
	add.l	(a2)+,d1
	move.l	d1,(a1)+
	dbra	d7,.p
	lea	O_SPEED(a5,d0.l),a1	; speed : 0 to 2 on each axis, random sign
	moveq	#3-1,d7
.v:	moveq	#2,d0
	bsr	flight_random3
	move.w	d0,d3
	moveq	#1,d0
	bsr	flight_random3
	tst.w	d0
	beq.s	.v1
	neg.w	d3
.v1:	ext.l	d3
	lsl.l	#8,d3
	move.l	d3,(a1)+
	dbra	d7,.v
	moveq	#3,d0			; image : one of 4 angles, mirrored 1 time in 4
	bsr	flight_random3
	move.w	d0,d3
	moveq	#3,d0
	bsr	flight_random3
	tst.w	d0
	bne.s	.i
	add.w	#$10,d3
.i:	move.w	lp_s,d0
	move.w	d3,O_ANGLE(a5,d0.w*2)
	rts

; d0.w = 1 : yaw (CDF0) then pitch (CDF4), 0 : pitch then yaw, of the work frame ; distant star lp_s in front of it.
far_star:
	lea	O_FRONT+12*WORK(a5),a1
	tst.w	d0
	beq.s	.py
	bsr.s	.yaw
	bsr.s	.pitch
	bra.s	.pos
.py:	bsr.s	.pitch
	bsr.s	.yaw
.pos:	move.w	lp_s,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a2
	moveq	#3-1,d7
.c:	move.l	(a1)+,d0
	move.l	#$3a9800,d1
	bsr	flight_fmul
	move.l	d0,(a2)+
	dbra	d7,.c
	moveq	#5,d0
	bsr	flight_random3
	add.w	#$20,d0
	move.w	lp_s,d1
	move.w	d0,O_IMAGE(a5,d1.w*2)
	rts
.yaw:	lea	O_RIGHT+12*WORK(a5),a0
	move.w	G_FAR_YAW(a5),d0
	moveq	#1,d1
	bra	flight_rotate
.pitch:	lea	O_TOP+12*WORK(a5),a0
	move.w	G_FAR_PITCH(a5),d0
	moveq	#0,d1
	bra	flight_rotate

; The whole scenery, when the view changes (0x48a2c).
scenery_start:
	move.w	#SCENERY,lp_s
.d:	lea	G_ORIGIN(a5),a0
	lea	ls_p,a1
	bsr	copy_vec
	move.w	#$578,d0
	bsr	flight_random3
	move.w	d0,ls_d
	bsr	random_sign
	lsl.l	#8,d0
	move.l	d0,ls_t
	move.w	ls_d,d0
	bsr	random_sign
	lsl.l	#8,d0
	move.l	d0,ls_r
	move.w	ls_d,d0
	bsr	dust
	addq.w	#1,lp_s
	cmp.w	#FAR,lp_s
	blo.s	.d
.s:	move.w	lp_s,d0
	move.w	#2,O_TYPE(a5,d0.w*2)
	moveq	#45,d0
	bsr	random_sign
	move.w	d0,G_FAR_PITCH(a5)
	moveq	#45,d0
	bsr	random_sign
	move.w	d0,G_FAR_YAW(a5)
	moveq	#CAM,d0
	moveq	#WORK,d1
	bsr	copy_frame
	moveq	#1,d0
	bsr	far_star
	addq.w	#1,lp_s
	cmp.w	#SCENERY_END,lp_s
	blo.s	.s
	rts

; Each image : at most one hidden object of the scenery put back in front (0x48b27) ; inside an area of asteroids or mines,
; the dust fades out (0x43819), then the area follows (fields.i).
scenery:
	tst.w	$44c9(a5)
	sne	fd_in
	bsr.s	scenery_objects
	tst.b	fd_in
	beq.s	.f
	tst.w	$8fcb(a5)
	bne.s	.f
	bra	fd_step
.f:	rts
scenery_objects:
	lea	G_REF(a5),a0
	lea	G_REF_OLD(a5),a1
	bsr	copy_vec
	lea	G_REF(a5),a1
	clr.l	(a1)
	clr.l	4(a1)
	clr.l	8(a1)
	lea	O_FRONT+12*CAM(a5),a0
	move.l	#$c800,d7
	bsr	add_times
	lea	G_REF(a5),a1
	lea	O_SPEED+12*CAM(a5),a0
	move.l	#$1400,d7
	bsr	add_times
	lea	G_REF(a5),a0
	lea	G_REF_OLD(a5),a1
	lea	ls_p,a2
	moveq	#3-1,d7
.rel:	move.l	(a0)+,d0
	sub.l	(a1)+,d0
	move.l	d0,(a2)+
	dbra	d7,.rel
	move.w	#SCENERY,lp_s
.s:	move.w	lp_s,d4
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d4.w*2)
	bne.s	.n
	moveq	#7,d0
	bsr	flight_random3
	move.w	d0,d3			; draw
	tst.b	fd_in
	bne.s	.area
	move.w	O_TYPE(a5,d4.w*2),d1
	beq.s	.new
	cmp.w	#9,d1
	beq.s	.new
	cmp.w	#$15,d1
	bne.s	.old
.new:	move.w	d4,d0
	bsr	become_dust
	moveq	#0,d3
	bra.s	.old
.area:	cmp.w	#FAR,d4
	bhs.s	.old
	cmp.w	#4,O_TYPE(a5,d4.w*2)
	bne.s	.old
	clr.w	O_TYPE(a5,d4.w*2)
.old:	move.w	O_TYPE(a5,d4.w*2),d1
	cmp.w	#2,d1
	bne.s	.dust
	tst.w	d3
	bne.s	.n
	move.w	O_PITCH(a5),d0		; star : only when the ship turns
	or.w	O_YAW(a5),d0
	bne	.star
	bra.s	.n
.dust:	cmp.w	#4,d1
	bne.s	.n
	cmp.w	#2,d3
	blt.s	.grain
.n:	addq.w	#1,lp_s
	cmp.w	#SCENERY_END,lp_s
	blo	.s
	rts
.grain:	lea	O_SPEED+12*CAM(a5),a0	; w = speed in the frame of the camera x 10
	moveq	#CAM,d0
	lea	ls_w,a2
	bsr	frame_of
	move.l	a2,a1
	moveq	#3-1,d7
.w:	move.l	(a1),d0
	move.l	#$a00,d1
	bsr	flight_fmul
	move.l	d0,(a1)+
	dbra	d7,.w
	move.l	ls_w+8,d0
	bmi.s	.back
	lsr.l	#8,d0			; ahead : 2 x random(speed) + 2 x nearest + random(0x15e)
	bsr	flight_random3
	add.w	d0,d0
	move.w	d0,d3
	add.w	G_NEAR(a5),d3
	add.w	G_NEAR(a5),d3
	move.w	#$15e,d0
	bsr	flight_random3
	add.w	d3,d0
	bra.s	.d
.back:	moveq	#$28,d0
	bsr	flight_random3
	add.w	G_NEAR(a5),d0
.d:	move.w	d0,ls_d
	cmp.w	#2,w_campaign		; (SO2 : (random(d & ~1) - d) / 2, the random number signed)
	bne.s	.wc2
	bsr	so2_spread
	move.l	d0,ls_r
	bsr	so2_spread
	bra.s	.spread
.wc2:	lsr.w	#1,d0
	move.w	d0,-(sp)
	bsr	random_sign
	move.l	d0,ls_r
	move.w	(sp)+,d0
	bsr	random_sign
.spread:
	moveq	#8,d5
	tst.l	ls_w+8
	bgt.s	.k
	moveq	#9,d5
.k:	lsl.l	d5,d0
	add.l	ls_w+4,d0
	move.l	d0,ls_t
	move.l	ls_r,d0
	lsl.l	d5,d0
	add.l	ls_w,d0
	move.l	d0,ls_r
	move.w	ls_d,d0
	bra	dust
.star:	moveq	#CAM,d0
	moveq	#WORK,d1
	bsr	copy_frame
	tst.w	O_PITCH(a5)		; on the side the ship turns to
	beq.s	.yaw
	move.w	O_PITCH(a5),d0
	bsr.s	.side
	move.w	d0,G_FAR_PITCH(a5)
	moveq	#45,d0
	bsr	random_sign
	move.w	d0,G_FAR_YAW(a5)
	tst.w	O_YAW(a5)
	beq.s	.far
	moveq	#1,d0
	bsr	flight_random3
	tst.w	d0
	beq.s	.far
.yaw:	move.w	O_YAW(a5),d0
	bsr.s	.side
	move.w	d0,G_FAR_YAW(a5)
	moveq	#45,d0
	bsr	random_sign
	move.w	d0,G_FAR_PITCH(a5)
.far:	moveq	#0,d0
	bra	far_star
.side:	tst.w	d0
	bmi.s	.m
	moveq	#45,d0
	rts
.m:	moveq	#-45,d0
	rts

; --- projection ---------------------------------------------------------------------------------------
; What the drawing reads, once per step (0x7031 before the drawing).
image_step:
	bsr	w_flash
	move.w	$00b4(a5),$00b2(a5)
	addq.w	#1,$43c5(a5)
	bsr	projection
	bsr	scenery
	bsr	flames
	bra	place_attached

; Cross on the navigation point (0xbb35) : object G_NAV (type 3), only with screen 1 on the navigation, not while the autopilot
; leaps (AE = 4), outside the flight (8FCB), in views other than 0 and 5, the point out of the system (in_points) : else taken
; away (0xbb1f) ; made again when they hold.
nav_cross:
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#5,d0
	bne	.off
	cmp.w	#4,$ae(a5)
	beq	.off
	tst.w	$8fcb(a5)
	bne	.off
	move.w	G_VIEW(a5),d0
	beq.s	.v
	cmp.w	#5,d0
	bne	.off
.v:	move.b	G_POINT(a5),d0
	ext.w	d0
	lea	in_points,a0
	tst.b	8(a0,d0.w)
	bne	.off
	move.w	G_NAV(a5),d4
	cmp.w	#-1,d4
	bne	.on
	bsr	w_free
	move.w	d0,G_NAV(a5)
	bmi	.f
	move.w	d0,d4
	move.w	#3,O_TYPE(a5,d4.w*2)
	move.w	#3,O_IMAGE(a5,d4.w*2)
	clr.w	$4880(a5,d4.w*2)
	move.w	#$100,O_SCALE(a5,d4.w*2)
	move.l	$bd66(a5),O_POINTER(a5,d4.w*4)
	st	O_OWNER(a5,d4.w)
.on:	move.w	#HIDDEN,O_SCREEN_X(a5,d4.w*2)
	clr.w	O_DEPTH(a5,d4.w*2)
	move.b	G_POINT(a5),d0
	ext.w	d0
	muls.w	#26,d0
	lea	T_POINTS(a5,d0.l),a0
	bsr	from_camera
	lea	pj_v,a0
	bsr	flight_length
	move.l	d0,pj_d
	cmp.l	pj_near,d0
	blt	.f
	bsr	in_view
	bmi	.f
	move.w	G_NAV(a5),d0
	move.w	#$4a38,O_DEPTH(a5,d0.w*2)
	bra	on_screen
.off:	move.w	G_NAV(a5),d0
	cmp.w	#-1,d0
	beq.s	.f
	bra	w_remove
.f:	rts

; a0 = position -> pj_v = from the camera
from_camera:
	lea	O_POS+12*CAM(a5),a1
	lea	pj_v,a2
	moveq	#3-1,d1
.c:	move.l	(a0)+,d0
	sub.l	(a1)+,d0
	move.l	d0,(a2)+
	dbra	d1,.c
	rts

; pj_v, pj_d -> pj_c = in the frame of the camera ; N = 1 : outside the view
in_view:
	lea	pj_v,a0
	moveq	#CAM,d0
	lea	pj_c,a2
	bsr	frame_of
	move.l	pj_c+8,d0
	cmp.l	pj_near,d0
	blt.s	.no
	move.l	pj_d,d1
	bsr	flight_fdiv
	sub.l	#$94,d0
	bmi.s	.no
	moveq	#0,d0
	rts
.no:	moveq	#-1,d0
	rts

; d0.w = object, pj_c -> place on the screen
on_screen:
	lea	O_SCREEN_X(a5,d0.w*2),a0
	move.l	pj_c,d0
	bsr.s	.one
	move.w	d0,(a0)
	move.l	pj_c+4,d0
	bsr.s	.one
	move.w	d0,O_SCREEN_Y-O_SCREEN_X(a0)
	rts
.one:	move.l	d0,d1
	move.l	pj_half,d0
	lsl.l	#8,d0
	bsr	flight_fmul
	move.l	pj_c+8,d1
	bsr	flight_fdiv
	asr.l	#8,d0
	rts

; Objects 0 to 66 (0xf857).
projection:
	move.w	G_WIDTH(a5),d0
	asr.w	#1,d0
	ext.l	d0
	move.l	d0,pj_half
	move.w	G_NEAR(a5),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,pj_near
	bsr	nav_cross
	clr.w	lp_i
.i:	move.w	lp_i,d4
	move.w	O_TYPE(a5,d4.w*2),d5
	beq	.n
	cmp.w	#7,d5
	beq	.n
	cmp.w	G_NAV(a5),d4
	beq	.n
	clr.w	O_DEPTH(a5,d4.w*2)
	cmp.w	#1,d5
	beq	.hide
	cmp.w	#10,d4
	bge.s	.seen
	cmp.w	#1,O_CLOAKED(a5,d4.w*2)	; cloaked : flashes during the first steps
	bne.s	.seen
	move.w	O_CLOAK_T(a5,d4.w*2),d0
	cmp.w	#$14,d0
	bge	.hide
	cmp.w	#1,G_CLOAK(a5,d0.w*2)
	beq	.hide
.seen:	move.w	d4,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a0
	cmp.w	#2,d5			; types 2, 3 : directions, else positions
	beq.s	.dir
	cmp.w	#3,d5
	beq.s	.dir
	bsr	from_camera
	bra.s	.v
.dir:	lea	pj_v,a1
	bsr	copy_vec
.v:	lea	pj_v,a0
	bsr	flight_length
	move.l	d0,pj_d
	cmp.l	pj_near,d0
	blt	.hide
	move.w	lp_i,d4
	cmp.w	#4,O_TYPE(a5,d4.w*2)
	bne.s	.c
	cmp.l	#$57800,d0
	bgt	.hide
.c:	bsr	in_view
	bmi	.hide
	move.w	lp_i,d4
	move.w	O_RADIUS(a5,d4.w*2),d0	; distance kept beyond the radius
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,d7
	cmp.l	pj_d,d0
	blt.s	.r
	addq.l	#1,d0
	move.l	d0,pj_d
.r:	cmp.w	#5,O_TYPE(a5,d4.w*2)
	blt.s	.p
	move.l	pj_half,d0		; scale = half width / distance of the near side x size
	swap	d0
	clr.w	d0
	move.l	pj_d,d1
	sub.l	d7,d1
	bsr	flight_fdiv
	move.w	lp_i,d7
	moveq	#0,d1
	move.w	O_SIZE(a5,d7.w*2),d1
	bsr	flight_fmul
	asr.l	#8,d0
	cmp.w	#$2000,d0
	ble.s	.e1
	move.w	#$2000,d0
.e1:	tst.w	d0
	bpl.s	.e2
	moveq	#0,d0
.e2:	move.w	d0,O_SCALE(a5,d7.w*2)
	cmp.w	#4,d0
	bls.s	.hide
.p:	move.w	lp_i,d4
	move.l	pj_d,d0
	cmp.l	#$fffe00,d0
	ble.s	.p1
	move.w	#$fffe,d0
	bra.s	.p2
.p1:	asr.l	#8,d0
.p2:	move.w	d0,O_DEPTH(a5,d4.w*2)
	move.w	d4,d0
	bsr	on_screen
	move.w	lp_i,d4
	move.w	O_TYPE(a5,d4.w*2),d5
	cmp.w	#3,d5
	beq.s	.t3
	cmp.w	#4,d5
	beq.s	.t4
	cmp.w	#11,d5
	blt.s	.n
	cmp.w	#14,d5
	bgt.s	.n
	cmp.w	#$14,O_W641E(a5,d4.w*2)
	beq.s	.n
	bsr	ship_view
	bra.s	.n
.hide:	move.w	lp_i,d4
	move.w	#HIDDEN,O_SCREEN_X(a5,d4.w*2)
.n:	addq.w	#1,lp_i
	cmp.w	#NVIEW,lp_i
	blo	.i
	rts
.t3:	cmp.w	#$ff,O_SCALE(a5,d4.w*2)
	bne.s	.n
	bsr	angle_seen
	bra.s	.n
.t4:	move.l	pj_near,d0		; dust : size by distance, 4 images in turn
	move.l	pj_d,d1
	bsr	flight_fdiv
	move.l	#$900,d1
	bsr	flight_fmul
	asr.l	#8,d0
	cmp.w	#3,d0
	ble.s	.t41
	moveq	#3,d0
.t41:	moveq	#3,d1
	sub.w	d0,d1
	lsl.w	#2,d1
	move.w	lp_i,d4
	moveq	#$10,d0
	and.w	O_ANGLE(a5,d4.w*2),d0
	add.w	d0,d1
	move.w	O_SPIN(a5,d4.w*2),d0
	add.w	G_STEPS(a5),d0
	and.w	#3,d0
	add.w	d1,d0
	move.w	d0,O_IMAGE(a5,d4.w*2)
	bra	.n

; pj_x, pj_x+4 -> d0.w = angle 0-180 of that direction, pj_x = side (sign). 
roll_seen:
	clr.l	pj_x+8
	lea	pj_x,a0
	bsr	flight_normalise
	move.l	pj_x+4,d0
	bra	flight_acos

; Object lp_i of type 3, pj_v : roll of its image (0xfc45).
angle_seen:
	lea	pj_v,a0
	lea	pj_w,a1
	bsr	neg_vec
	lea	pj_w,a0
	bsr	spherical
	movem.w	d1-d2,pj_az
	lea	O_RIGHT+12*WORK(a5),a0	; work frame : the world's, turned by the two angles
	move.l	#$100,(a0)+
	clr.l	(a0)+
	clr.l	(a0)
	lea	O_TOP+12*WORK(a5),a0
	clr.l	(a0)+
	move.l	#$100,(a0)+
	clr.l	(a0)
	lea	O_FRONT+12*WORK(a5),a0
	clr.l	(a0)+
	clr.l	(a0)+
	move.l	#$100,(a0)
	clr.w	O_PITCH+2*WORK(a5)
	clr.w	O_YAW+2*WORK(a5)
	clr.w	O_ROLL+2*WORK(a5)
	moveq	#WORK,d0
	bsr	flight_object
	move.w	pj_az,d0
	neg.w	d0
	moveq	#1,d1
	move.l	vo_right,a0
	move.l	vo_front,a1
	bsr	flight_rotate
	bsr	flight_reorthonormalise
	move.w	pj_el,d0
	neg.w	d0
	moveq	#0,d1
	move.l	vo_top,a0
	move.l	vo_front,a1
	bsr	flight_rotate
	bsr	flight_reorthonormalise
	lea	O_TOP+12*CAM(a5),a0
	lea	O_RIGHT+12*WORK(a5),a1
	bsr	flight_dot
	move.l	d0,pj_x
	lea	O_TOP+12*WORK(a5),a1
	bsr	flight_dot
	move.l	d0,pj_x+4
	bsr	roll_seen
	ext.l	d0
	divs.w	#360,d0
	swap	d0
	tst.l	pj_x
	bmi.s	.a
	neg.w	d0
	add.w	#360,d0
.a:	move.w	lp_i,d4
	move.w	d0,O_ANGLE(a5,d4.w*2)
	move.w	#$ff,O_SCALE(a5,d4.w*2)
	rts

; Ship lp_i, pj_v : image, mirrors, roll (0xfd0a) : one of 62 views around the ship.
ship_view:
	lea	pj_v,a0
	lea	pj_w,a1
	bsr	neg_vec
	lea	pj_w,a0
	bsr	spherical
	movem.w	d1-d2,pj_az
	lea	G_AXES(a5),a0		; (pj_a, pj_b, pj_e : the world's axes)
	lea	pj_a,a1
	bsr	copy_vec
	bsr	copy_vec
	bsr	copy_vec
	move.w	pj_az,d0
	neg.w	d0
	moveq	#1,d1
	lea	pj_a,a0
	lea	pj_e,a1
	bsr	flight_rotate
	move.w	pj_el,d0
	neg.w	d0
	moveq	#0,d1
	lea	pj_b,a0
	lea	pj_e,a1
	bsr	flight_rotate
	lea	pj_e,a0
	bsr	flight_normalise
	move.w	lp_i,d0			; direction of the camera, then its top, in the frame of the ship
	lea	pj_e,a0
	lea	pj_w,a2
	bsr	frame_of
	move.w	lp_i,d0
	lea	O_TOP+12*CAM(a5),a0
	lea	pj_t,a2
	bsr	frame_of
	lea	pj_w,a0
	bsr	spherical
	ext.l	d2			; elevation band : 0 to 6
	divs.w	#30,d2
	move.w	d2,d6
	addq.w	#3,d6
	swap	d2
	cmp.w	#15,d2
	ble.s	.b1
	addq.w	#1,d6
	cmp.w	#6,d6
	ble.s	.b3
	moveq	#6,d6
	bra.s	.b3
.b1:	cmp.w	#-15,d2
	bge.s	.b3
	subq.w	#1,d6
	bpl.s	.b3
	moveq	#0,d6
.b3:	ext.l	d1			; direction : 0 to 11
	divs.w	#30,d1
	moveq	#12,d7
	sub.w	d1,d7
	swap	d1
	cmp.w	#15,d1
	ble.s	.d1
	add.w	#11,d7
	bra.s	.d2
.d1:	cmp.w	#-15,d1
	bge.s	.d2
	addq.w	#1,d7
.d2:	ext.l	d7
	divs.w	#12,d7
	swap	d7
	moveq	#0,d5			; view
	tst.w	d6
	beq.s	.e
	moveq	#$3d,d5
	cmp.w	#6,d6
	beq.s	.e
	move.w	d6,d5
	subq.w	#1,d5
	mulu.w	#12,d5
	add.w	d7,d5
	addq.w	#1,d5
.e:	move.w	d5,pj_n
	mulu.w	#12,d5
	lea	T_VIEW_A,a1
	add.l	a5,a1
	add.l	d5,a1
	lea	pj_t,a0
	bsr	flight_dot
	move.l	d0,pj_x
	lea	T_VIEW_B-T_VIEW_A(a1),a1
	bsr	flight_dot
	move.l	d0,pj_x+4
	bsr	roll_seen
	tst.l	pj_x
	bmi.s	.g
	neg.w	d0
	add.w	#360,d0
.g:	move.w	lp_i,d4
	move.w	pj_n,d5
	move.w	O_TYPE(a5,d4.w*2),d7
	move.w	O_W641E(a5,d4.w*2),d6
	moveq	#0,d2			; (SO2's files SHIP.V48 : its own views, V49 : no turn ; d2 : that file, else 0)
	cmp.w	#2,w_campaign
	bne.s	.g0
	move.w	d6,d2			; (a ship : its file's number)
	cmp.w	#12,d7
	blt.s	.gk
	move.w	d0,d1
	move.w	d4,d0
	bsr	w_rec
	move.w	d1,d0
	move.w	$16(a0),d2
.gk:	cmp.w	#$30,d2
	beq.s	.g0
	cmp.w	#$31,d2
	beq.s	.g0
	moveq	#0,d2
.g0:	cmp.w	#11,d7			; missiles : + $3e ; big ships : + $7c
	beq.s	.g1
	bgt.s	.g2
	cmp.w	#12,d6
	bne.s	.h
.g1:	add.w	#$3e,d5
	bra.s	.h
.g2:	cmp.w	#14,d7
	bne.s	.h
	add.w	#$7c,d5
	cmp.w	#$30,d2
	bne.s	.h
	add.w	#$3e,d5
.h:	cmp.w	#$ba,d5
	blo.s	.hw
	move.l	so2_views,a0		; (SO2's fourth part : loop.so2_views)
	move.b	-$ba(a0,d5.w),d3
	ext.w	d3
	bra.s	.hs
.hw:	move.b	T_IMAGE(a5,d5.w),d3
	ext.w	d3
	tst.w	d2
	bne.s	.hs
	tst.w	d3
	bne.s	.h1
	add.w	#90,d0
.h1:	cmp.w	#$24,d3
	bne.s	.h2
	cmp.w	#11,d7
	beq.s	.h2
	sub.w	#90,d0
	bra.s	.h2
.hs:	cmp.w	#$30,d2			; (SO2 : V48's view 3Dh turned)
	bne.s	.h2
	cmp.w	#$3d,d3
	bne.s	.h2
	add.w	#90,d0
.h2:	ext.l	d0
	divs.w	#360,d0
	swap	d0
	tst.w	d0
	bpl.s	.h3
	add.w	#360,d0
.h3:	move.w	d0,O_ANGLE(a5,d4.w*2)
	moveq	#0,d0
	cmp.w	#$ba,d5			; (SO2's fourth part : no mirror)
	bhs.s	.h4
	move.b	T_MIRROR(a5,d5.w),d0
.h4:	ext.w	d0
	lsl.w	#4,d0
	move.w	d0,O_MIRROR(a5,d4.w*2)
	cmp.w	#$33,d6
	beq.s	.big
	cmp.w	#13,d7
	bge.s	.big
	cmp.w	#12,d7
	bne.s	.small
	tst.w	$440c(a5)
	bne.s	.big
.small:	move.w	d3,O_IMAGE(a5,d4.w*2)
	rts
.big:	cmp.w	O_LOADED(a5,d4.w*2),d3
	beq.s	.f
	clr.w	O_IMAGE(a5,d4.w*2)
	move.w	d3,O_LOADED(a5,d4.w*2)
	tst.w	$bd34(a5)		; (0x1721a : not in the expanded memory -> 0x5a47 : a talk ends)
	beq.s	.f
	movem.l	d0-d7/a0-a4,-(sp)
	move.b	O_POINTER+3(a5,d4.w*4),d0
	and.b	#$c0,d0
	cmp.b	#$c0,d0
	beq.s	.x
	bsr	rd_talking
	beq.s	.x
	bsr	rd_talk_end
.x:	movem.l	(sp)+,d0-d7/a0-a4
.f:	rts

; --- cheats (ours, as Wing Commander 030's : Ctrl+I, Ctrl+K ; a message on screen 1 says what they did) ----------------------
; Ctrl+I : the player invulnerable, or not any more : the original's own switch, C0 (0 : no damage for him, he does not die :
; weapons.i w_damage, w_destroyed).
cheat_invulnerable:
	move.w	SHIFTS(a5),d1
	and.w	#EJ_CTRL,d1
	beq.s	.f
	lea	cheat_t_on(pc),a1
	tst.w	G_MORTAL(a5)
	seq	d1
	and.w	#1,d1
	move.w	d1,G_MORTAL(a5)
	beq.s	.s
	lea	cheat_t_off(pc),a1
.s:	bra.s	cheat_say
.f:	rts
; Ctrl+K : the player's target destroyed, a ship of another side (1 to 9 : the ships' arrays), not already dying ; by the player, as a
; shot of his would (w_destroy : the score, the kill) ; an ace's second life and chance not given (its skill taken off first).
cheat_kill:
	move.w	SHIFTS(a5),d1
	and.w	#EJ_CTRL,d1
	beq.s	.f
	move.b	O_TARGET(a5),d0
	ext.w	d0
	ble.s	.f
	cmp.w	#10,d0
	bhs.s	.f
	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.f
	cmp.w	#9,O_STATE(a5,d0.w*2)
	beq.s	.f
	move.w	O_SIDE(a5,d0.w*2),d1
	cmp.w	O_SIDE(a5),d1
	beq.s	.f
	movem.l	d2-d7/a0-a4,-(sp)
	clr.w	O_SKILL(a5,d0.w*2)
	moveq	#0,d1
	bsr	w_destroy
	movem.l	(sp)+,d2-d7/a0-a4
	lea	cheat_t_kill(pc),a1
	bra.s	cheat_say
.f:	rts
; a1 = our text : on screen 1 (the original's text buffer, W[8F3] ; jumps.i j_say).
cheat_say:
	move.w	$8f3(a5),d4
	lea	(a5,d4.w),a0
.c:	move.b	(a1)+,(a0)+
	bne.s	.c
	bra	j_say
cheat_t_on:	dc.b	"INVULNERABILITY ON",0
cheat_t_off:	dc.b	"INVULNERABILITY OFF",0
cheat_t_kill:	dc.b	"TARGET DESTROYED",0
	even

; d0.w = class : a fighter's (0 to 6, type 12 in its record) -> d0.w = the number of its SHIP.Vnn (record + 16h), else -1 ; N = 1 :
; not a fighter. (0x312fd loads a fighter's images, target picture, flames and record from its file when a wave arrives : what
; the program gives is found by the file, not by the class.) Keeps the others.
fighter_file:
	cmp.w	#7,d0
	bhs.s	.no
	mulu.w	#$f3,d0
	cmp.w	#12,CLASSES+$14(a5,d0.l)
	bne.s	.no
	move.w	CLASSES+$16(a5,d0.l),d0
	cmp.w	#NFILES,d0
	bhs.s	.no
	tst.w	d0
	rts
.no:	moveq	#-1,d0
	rts

; --- engine flames ------------------------------------------------------------------------------------
; Flames of the ships seen, engines on (0x2fa32). flames_data (given by the program) -> a long per class (NFLAMES ; offset of its
; table, 0 : none), then a long per ship file (NFILES : the fighters' tables) ; a table : a word per image of the ship (offset in
; the table, < 0 : none), then 6 words per flame : length (0-3), size, depth, angle, place ; -1 : end.
NFLAMES		equ	48
NFILES		equ	64
flames:	moveq	#0,d7			; i
.i:	move.w	O_TYPE(a5,d7.w*2),d6
	cmp.w	#11,d6
	blt	.n
	tst.l	O_SETPOINT(a5,d7.w*4)
	beq	.n
	move.w	O_W641E(a5,d7.w*2),d1
	cmp.w	#$14,d1
	beq	.n
	move.w	O_STATE(a5,d7.w*2),d0
	cmp.w	#9,d0
	beq	.n
	cmp.w	#5,d0
	beq	.n
	cmp.w	#1,O_CLOAKED(a5,d7.w*2)
	beq	.n
	tst.w	d7
	bne.s	.a
	tst.w	$7d52(a5)
	bne	.n
.a:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq	.n
	moveq	#0,d0
	move.b	O_CLASS(a5,d7.w),d0
	cmp.b	#NFLAMES,d0
	bhs	.n
	move.l	flames_data,a2
	move.w	d0,d2
	bsr	fighter_file
	bmi.s	.cl
	move.l	4*NFLAMES(a2,d0.w*4),d0	; (a fighter : by its file ; none : a file laid out as a big ship's, a Broadsword's : by its class)
	bne.s	.t
.cl:	move.l	(a2,d2.w*4),d0
.t:	tst.l	d0
	beq	.n
	add.l	d0,a2			; table
	move.w	O_IMAGE(a5,d7.w*2),d0
	cmp.w	#13,d6
	bge.s	.big
	cmp.w	#$33,d1
	beq.s	.big
	tst.w	$440c(a5)
	beq.s	.im
	cmp.w	#12,d6
	bne.s	.im
.big:	move.w	O_LOADED(a5,d7.w*2),d0
.im:	move.w	(a2,d0.w*2),d0
	bmi	.n
	add.w	d0,a2
.l:	cmp.w	#-1,(a2)
	beq	.n
	bsr	w_free
	bmi	.f
	move.w	d0,d4
	moveq	#FLAME,d1
	move.w	d7,d2
	bsr	w_create
	moveq	#$20,d0			; size, at random ; smaller when the ship does not accelerate
	bsr	flight_random3
	cmp.w	#13,d6
	blt.s	.sz
	add.w	#$10,d0			; ($10 to $30)
.sz:	add.w	2(a2),d0
	tst.b	O_DRAW(a5,d7.w)
	bne.s	.sz1
	sub.w	#$20,d0
.sz1:	move.w	d0,O_SIZE(a5,d4.w*2)
	move.w	4(a2),O_DEPTH(a5,d4.w*2)
	move.w	6(a2),d0		; angle : mirrors and roll of the ship (0x2f9e0)
	move.w	O_MIRROR(a5,d7.w*2),d1
	btst	#4,d1
	beq.s	.m1
	neg.w	d0
	add.w	#180,d0
.m1:	btst	#5,d1
	beq.s	.m2
	neg.w	d0
.m2:	add.w	O_ANGLE(a5,d7.w*2),d0
	ext.l	d0
	divs.w	#360,d0
	swap	d0
	tst.w	d0
	bpl.s	.m3
	add.w	#360,d0
.m3:	move.w	d0,O_ANGLE(a5,d4.w*2)
	clr.w	O_MIRROR(a5,d4.w*2)
	move.w	8(a2),O_SCREEN_X(a5,d4.w*2)
	move.w	10(a2),O_SCREEN_Y(a5,d4.w*2)
	cmp.w	#1,O_STATE(a5,d7.w*2)	; image : 3 per length with the afterburner, else 2
	bne.s	.two
	moveq	#2,d0
	bsr	flight_random3
	add.w	(a2),d0
	bra.s	.put
.two:	moveq	#1,d0
	bsr	flight_random3
	add.w	#12,d0
.put:	add.w	(a2),d0
	add.w	(a2),d0
	move.w	d0,O_IMAGE(a5,d4.w*2)
	lea	12(a2),a2
	bra	.l
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo	.i
.f:	rts

; Place, depth, scale of the objects attached to another (0x2fc65).
place_attached:
	move.w	#10,lp_s
.s:	move.w	lp_s,d7
	cmp.w	#7,O_TYPE(a5,d7.w*2)
	bne	.n
	move.b	O_OWNER(a5,d7.w),d6
	ext.w	d6			; owner
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#FLAME,d0
	beq.s	.turn
	cmp.w	#$0c,d0
	beq.s	.turn
	move.w	O_DEPTH(a5,d6.w*2),d1	; in front of its owner, behind it
	add.w	#100,d1
	cmp.w	#$3f,d0
	beq.s	.same
	sub.w	#200,d1
	cmp.w	#$3e,d0
	bne	.scale
.same:	move.w	d1,O_DEPTH(a5,d7.w*2)
	move.w	O_SCREEN_X(a5,d6.w*2),O_SCREEN_X(a5,d7.w*2)
	move.w	O_SCREEN_Y(a5,d6.w*2),O_SCREEN_Y(a5,d7.w*2)
	bra	.scale
.turn:	move.w	O_DEPTH(a5,d6.w*2),d0	; place in the image of the ship : scale, mirrors, roll
	add.w	d0,O_DEPTH(a5,d7.w*2)
	move.w	O_ANGLE(a5,d6.w*2),d0
	bsr	flight_cos
	move.l	d0,fl_c
	move.w	O_ANGLE(a5,d6.w*2),d0
	bsr	flight_sin
	move.l	d0,fl_s
	moveq	#0,d2
	move.w	O_SCALE(a5,d6.w*2),d2
	move.w	O_MIRROR(a5,d6.w*2),d3
	move.w	O_SCREEN_X(a5,d7.w*2),d0
	ext.l	d0
	muls.l	d2,d0
	btst	#4,d3
	beq.s	.x
	neg.l	d0
.x:	move.l	d0,fl_x
	move.w	O_SCREEN_Y(a5,d7.w*2),d1
	ext.l	d1
	muls.l	d2,d1
	btst	#5,d3
	beq.s	.y
	neg.l	d1
.y:	move.l	d1,fl_y
	move.l	fl_c,d1
	bsr	flight_fmul
	move.l	d0,a3			; x.c - y.s
	move.l	fl_y,d0
	move.l	fl_s,d1
	bsr	flight_fmul
	sub.l	d0,a3
	move.l	a3,d0
	asr.l	#8,d0
	move.b	O_OWNER(a5,d7.w),d6	; (flight_fmul of the 68060 : d0-d6 destroyed)
	ext.w	d6
	add.w	O_SCREEN_X(a5,d6.w*2),d0
	move.w	d0,O_SCREEN_X(a5,d7.w*2)
	move.l	fl_y,d0
	move.l	fl_c,d1
	bsr	flight_fmul
	move.l	d0,a3			; y.c + x.s
	move.l	fl_x,d0
	move.l	fl_s,d1
	bsr	flight_fmul
	add.l	a3,d0
	asr.l	#8,d0
	move.b	O_OWNER(a5,d7.w),d6
	ext.w	d6
	add.w	O_SCREEN_Y(a5,d6.w*2),d0
	move.w	d0,O_SCREEN_Y(a5,d7.w*2)
.scale:	move.w	O_SIZE(a5,d7.w*2),d0
	mulu.w	O_SCALE(a5,d6.w*2),d0
	lsr.l	#8,d0
	move.w	d0,O_SCALE(a5,d7.w*2)
.n:	addq.w	#1,lp_s
	cmp.w	#NVIEW,lp_s
	blo	.s
	rts

; List of the objects to draw, from the farthest (0x101e1) -> loop_list (words, -1 : end) ; equal depths : the lowest
; number first. Destroys d0-d4, a0-a2.
draw_order:
	lea	loop_list,a1
	moveq	#0,d4			; i
.i:	move.w	O_DEPTH(a5,d4.w*2),d0
	beq.s	.n
	move.w	O_TYPE(a5,d4.w*2),d1
	beq.s	.n
	cmp.w	#4,d1
	ble.s	.in
	cmp.w	#4,O_SCALE(a5,d4.w*2)
	ble.s	.n
.in:	move.l	a1,a0			; insertion : in front of the nearer ones
	addq.l	#2,a1
.s:	cmp.l	#loop_list,a0
	beq.s	.put
	move.w	-2(a0),d2
	cmp.w	O_DEPTH(a5,d2.w*2),d0
	bls.s	.put
	move.w	d2,(a0)
	subq.l	#2,a0
	bra.s	.s
.put:	move.w	d4,(a0)
.n:	addq.w	#1,d4
	cmp.w	#NOBJ,d4
	blo.s	.i
	move.w	#-1,(a1)
	rts

	section	bss
loop_events:	ds.w	2*130		; events of the keyboard : kind, PC code ; 0 : end
loop_list:	ds.w	NOBJ+1
loop_held:	ds.b	128		; keys held (PC codes), steps since the press
loop_age:	ds.b	128
loop_alt:	ds.b	1
loop_cheats:	ds.b	1		; Ctrl+I, Ctrl+K on (fly.s ; not the tests' programs)
loop_pause:	ds.b	1		; P : 1 the pause with its box, 2 without (Ctrl+P) ; the program pauses, then clears it
loop_pblock:	ds.b	1		; (P held : once)
		even
lp_i:		ds.w	1
lp_s:		ds.w	1
ls_p:		ds.l	3
ls_w:		ds.l	3
ls_r:		ds.l	1
ls_t:		ds.l	1
ls_d:		ds.w	1
pj_half:	ds.l	1
pj_near:	ds.l	1
pj_d:		ds.l	1
pj_v:		ds.l	3
pj_c:		ds.l	3
pj_w:		ds.l	3
pj_t:		ds.l	3
pj_x:		ds.l	3
pj_a:		ds.l	3
pj_b:		ds.l	3
pj_e:		ds.l	3
flames_data:	ds.l	1		; (given by the program)
fl_x:		ds.l	1
fl_y:		ds.l	1
fl_c:		ds.l	1
fl_s:		ds.l	1
pj_az:		ds.w	1
pj_el:		ds.w	1
pj_n:		ds.w	1
	section	text
