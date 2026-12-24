; views.i - the views from outside of the flight (model : tools-py/wc/views.py ; the views' change and camera : loop.i change_seen, camera) :
; F5 the camera chasing the player (view 5 ; again : the slow camera, 938B), F6 the wing (view 15, 0x2b6c0 : the whole screen), F7 beside the
; player at his target (view 8, 0x47f2e ; no target : the front view), F9 the camera chasing the next ship of 0-9 (0x5afd, 0x483ce(5, it)),
; F8 the missile camera on or off (46DA ; on : a missile fired by Return is followed, view 7 : 0x487f2, 0x47ddc ; weapons.i w_missile_key).
; 46DA, CDF2, CDF6 : the PC's order (not in state68's map).

V_SEEN		equ	$43C7		; (byte : the object the views from outside look at)
V_LEVEL		equ	$7C5C		; (3 longs, the PC's order : the right and top the wing's camera starts from)
V_TEMP		equ	69		; (an object the wing's camera is placed with)

; d0.w = key (PC code : F5 3F, F6 40, F7 41, F8 42, F9 43), d1.w = 1 : pressed now (0x6658's cases ; a turret left first, 0x45600, but
; F9's).
v_key:
	cmp.w	#$43,d0
	beq.s	.f9
	cmp.w	#1,$90c7(a5)
	bne.s	.t
	move.w	d0,-(sp)
	bsr	j_turret_off
	move.w	(sp)+,d0
.t:	cmp.w	#$42,d0
	beq.s	.f8
	cmp.w	#$41,d0
	bne.s	.g
	cmp.b	#-1,I_TARGET(a5)
	beq.s	.r
.g:	clr.w	CURSOR_USED(a5)
	moveq	#5,d2
	cmp.w	#$3f,d0
	beq.s	.v
	moveq	#15,d2
	cmp.w	#$40,d0
	beq.s	.v
	moveq	#8,d2
.v:	move.w	d2,d0
	bra	change_view
.f9:	tst.w	d1
	beq.s	.r
	clr.w	CURSOR_USED(a5)
	bsr	v_next
	cmp.w	#8,$8f1(a5)		; (0x483ce)
	blt.s	.r
	move.w	#-1,G_VIEW(a5)
	moveq	#5,d0
	move.b	V_SEEN(a5),d1
	ext.w	d1
	bra	change_seen
.r:	rts
.f8:	tst.w	d1			; (F8, once : the missile camera on or off, its message for 20 steps)
	beq.s	.r
	clr.w	CURSOR_USED(a5)
	eor.b	#1,$46da(a5)
	lea	$314(a5),a0		; ("MISSILE CAMERA ON")
	move.b	$8a86(a5),d0
	tst.w	$46da(a5)
	bne.s	.on
	lea	$326(a5),a0		; ("MISSILE CAMERA OFF")
	move.b	$8a88(a5),d0
.on:	and.w	#$ff,d0
	moveq	#20,d1
	bra	rd_line

; 0x5afd : V_SEEN = the next object of 0-9 after it that is a ship (type 12 or more). Destroys d0, d1.
v_next:
	move.b	V_SEEN(a5),d1
	ext.w	d1
.n:	addq.w	#1,d1
	cmp.w	#9,d1
	ble.s	.t
	moveq	#0,d1
.t:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.n
	move.b	d1,V_SEEN(a5)
	rts

; 0x47f2e : the camera 300 right of the player, then 600 back from his target, looking at it ; no target : the front view (0x48451(0, 0)).
; Keeps d2-d7, a3, a4.
v_at_target:
	move.b	I_TARGET(a5),d0
	ext.w	d0
	cmp.w	#-1,d0
	bne.s	.go
	moveq	#0,d0
	bra	change_view
.go:	movem.l	d2-d7/a2-a4,-(sp)
	move.w	d0,d6
	lea	O_RIGHT(a5),a0		; POS(camera) = POS(player) + right x 300
	lea	vw_v,a2
	move.l	#$12c00,d0
	bsr	v_times
	lea	O_POS(a5),a0
	lea	vw_v,a1
	lea	O_POS+12*CAM(a5),a2
	bsr	v_add
	OVEC	O_POS,d6,a0		; front = POS(target) - POS(camera), normalised
	lea	O_POS+12*CAM(a5),a1
	lea	O_FRONT+12*CAM(a5),a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_norm
	lea	O_FRONT+12*CAM(a5),a0	; POS(camera) += front x -600
	lea	vw_v,a2
	move.l	#$fffda800,d0
	bsr	v_times
	lea	O_POS+12*CAM(a5),a0
	lea	vw_v,a1
	move.l	a0,a2
	bsr	v_add
	moveq	#CAM,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
	movem.l	(sp)+,d2-d7/a2-a4
	rts

; 0x487f2 (0x48451(7)) : the camera 600 right of the player's missile, looking at it, the player's top, still. Keeps d2-d7, a2-a4.
v_missile_start:
	movem.l	d2-d7/a2-a4,-(sp)
	move.w	G_MISSILE(a5),d6
	OVEC	O_RIGHT,d6,a0		; POS(camera) = POS(missile) + its right x 600
	lea	vw_v,a2
	move.l	#$25800,d0
	bsr	v_times
	OVEC	O_POS,d6,a0
	lea	vw_v,a1
	lea	O_POS+12*CAM(a5),a2
	bsr	v_add
	lea	O_TOP(a5),a0		; top : the player's
	lea	O_TOP+12*CAM(a5),a1
	bsr	v_copy
	OVEC	O_POS,d6,a0		; front : POS(missile) - POS(camera)
	lea	O_POS+12*CAM(a5),a1
	lea	O_FRONT+12*CAM(a5),a2
	bsr	v_sub
	moveq	#CAM,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
	lea	O_SPEED+12*CAM(a5),a0
	bsr	v_zero
	move.w	#$2000,$cdf2(a5)	; (CDF2 = 20h, CDF6 = 0 : the PC's order)
	clr.w	$cdf6(a5)
	movem.l	(sp)+,d2-d7/a2-a4
	rts

; 0x47ddc, the camera of view 7 : at the missile (still guided, its HELD) : beyond 300 (850 for class 13h) a fraction of the way (CDF2 / 2,
; from 16 down to 4), else to 250 (800) from it ; the missile gone : still, the front view 21 steps later. Keeps d2-d7, a2-a4.
v_missile_camera:
	movem.l	d2-d7/a2-a4,-(sp)
	move.w	G_MISSILE(a5),d6
	cmp.w	#-1,d6
	bne.s	.m
	lea	O_SPEED+12*CAM(a5),a0
	bsr	v_zero
	move.w	$cdf6(a5),d0		; (CDF6 + 1 ; its value before beyond 20 : 0x48451(0, 0))
	ror.w	#8,d0
	move.w	d0,d1
	addq.w	#1,d1
	ror.w	#8,d1
	move.w	d1,$cdf6(a5)
	cmp.w	#20,d0
	ble	.pos
	moveq	#0,d0
	bsr	change_view
	bra	.pos
.m:	move.w	#250,d5
	cmp.w	#$13,O_W641E(a5,d6.w*2)
	bne.s	.n
	move.w	#800,d5
.n:	OVEC	O_POS,d6,a0		; v = POS(missile) - POS(camera)
	lea	O_POS+12*CAM(a5),a1
	lea	vw_v,a2
	bsr	v_sub
	tst.w	O_HELD(a5,d6.w*2)
	beq	.front
	lea	vw_v,a0
	bsr	v_len
	move.w	d5,d1
	ext.l	d1
	add.l	#50,d1
	lsl.l	#8,d1
	cmp.l	d1,d0
	ble.s	.near
	move.w	$cdf2(a5),d2		; far : speed = v / ((CDF2 / 2) << 8)
	ror.w	#8,d2
	ext.l	d2
	asr.l	#1,d2
	lsl.l	#8,d2
	lea	vw_v,a2
	lea	O_SPEED+12*CAM(a5),a4
	moveq	#3-1,d3
.dv:	move.l	(a2)+,d0
	move.l	d2,d1
	bsr	v_fdiv
	move.l	d0,(a4)+
	dbra	d3,.dv
	move.w	$cdf2(a5),d0		; CDF2 = max(CDF2 - 1, 8) (0x757f)
	ror.w	#8,d0
	subq.w	#1,d0
	cmp.w	#8,d0
	bge.s	.c
	moveq	#8,d0
.c:	ror.w	#8,d0
	move.w	d0,$cdf2(a5)
	bra.s	.front
.near:	lea	vw_v,a0			; near : speed = v - normalised(v) x 250 (800)
	lea	vw_u,a1
	bsr	v_copy
	lea	vw_u,a0
	bsr	v_norm
	move.w	d5,d0
	neg.w	d0
	ext.l	d0
	lsl.l	#8,d0
	lea	vw_u,a0
	lea	vw_centre,a2
	bsr	v_times
	lea	vw_v,a0
	lea	vw_centre,a1
	lea	O_SPEED+12*CAM(a5),a2
	bsr	v_add
.front:	lea	vw_v,a0			; front : v
	lea	O_FRONT+12*CAM(a5),a1
	bsr	v_copy
	moveq	#CAM,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
.pos:	lea	O_POS+12*CAM(a5),a0	; POS(camera) += its speed
	lea	O_SPEED+12*CAM(a5),a1
	move.l	a0,a2
	bsr	v_add
	movem.l	(sp)+,d2-d7/a2-a4
	rts

; 0x2b6c0(d0.w) : the camera on the ships of 0-9 : their centre, beside it at 9/8 of the farthest's distance + 700 (the player's if the
; farthest is beyond 8000 ; one ship : 400 right, top and front of the player, 1200), a quarter of it to the right, 150 up, looking at the
; player first, then at the centre (the player beyond 10000). d0 = 1 : the start : the cockpit's picture 6 (the whole screen), the
; camera still. Keeps d2-d7, a3, a4.
v_wing:
	movem.l	d2-d7/a2-a4,-(sp)
	tst.w	d0
	beq.s	.go
	bsr	rd_talking		; (0x5a47 : the talk ends)
	beq.s	.nt
	bsr	rd_talk_end
.nt:	moveq	#6,d0
	bsr	cockpit
	lea	O_SPEED+12*CAM(a5),a0
	bsr	v_zero
.go:	lea	V_LEVEL(a5),a0		; (the PC's longs)
	lea	vw_level,a1
	moveq	#3-1,d1
.lv:	move.l	(a0)+,d0
	ror.w	#8,d0
	swap	d0
	ror.w	#8,d0
	move.l	d0,(a1)+
	dbra	d1,.lv
	moveq	#0,d6			; the ships
	moveq	#0,d1
.cn:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.cn1
	addq.w	#1,d6
.cn1:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.cn
	lea	vw_centre,a2
	cmp.w	#1,d6
	bgt.s	.many
	move.w	#400,d1			; (one : 0xda64(0, 400, 400, 400))
	move.w	d1,d2
	move.w	d1,d3
	bsr	ap_offset
	move.l	#$4b000,d4		; (most)
	move.l	d4,d5			; (far)
	bra	.far
.many:	clr.l	(a2)			; the centre : each place / n (towards zero), added
	clr.l	4(a2)
	clr.l	8(a2)
	ext.l	d6
	moveq	#0,d1
.ce:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.ce1
	move.w	d1,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a0
	moveq	#3-1,d2
.ck:	move.l	(a0)+,d0
	divs.l	d6,d0
	add.l	d0,(a2)+
	dbra	d2,.ck
	lea	-12(a2),a2
.ce1:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.ce
	move.l	#$4b000,d4		; the farthest (from 9 to 0) ; d7 : the player's
	moveq	#0,d7
	moveq	#9,d3
.fa:	cmp.w	#12,O_TYPE(a5,d3.w*2)
	blt.s	.fa1
	move.w	d3,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a0
	lea	vw_centre,a1
	lea	vw_v,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	cmp.l	d4,d0
	ble.s	.fa0
	move.l	d0,d4
.fa0:	tst.w	d3
	bne.s	.fa1
	move.l	d0,d7
.fa1:	subq.w	#1,d3
	bpl.s	.fa
	move.l	d4,d5
	cmp.l	#$1f4000,d4
	ble.s	.far
	move.l	d7,d5
.far:	move.l	d5,d0			; far = far / 8 x 9 + 700
	asr.l	#3,d0
	move.l	d0,d5
	lsl.l	#3,d5
	add.l	d0,d5
	add.l	#$2bc00,d5
	lea	vw_centre,a0		; object 69 : the centre, the level's right and top, looking at the player
	lea	O_POS+12*V_TEMP(a5),a1
	bsr	v_copy
	lea	vw_level,a0
	lea	O_RIGHT+12*V_TEMP(a5),a1
	bsr	v_copy
	lea	O_TOP+12*V_TEMP(a5),a1
	bsr	v_copy
	moveq	#V_TEMP,d0
	lea	O_POS(a5),a0
	movem.l	d4-d5,-(sp)
	bsr	w_look_at
	movem.l	(sp)+,d4-d5
	move.l	d5,d0			; + right x far / 4, top x 150, front x far
	asr.l	#2,d0
	lea	O_RIGHT+12*V_TEMP(a5),a0
	bsr.s	.add
	move.l	#$9600,d0
	lea	O_TOP+12*V_TEMP(a5),a0
	bsr.s	.add
	move.l	d5,d0
	lea	O_FRONT+12*V_TEMP(a5),a0
	bsr.s	.add
	lea	O_POS+12*V_TEMP(a5),a0	; the camera there, the level's right and top
	lea	O_POS+12*CAM(a5),a1
	bsr	v_copy
	lea	vw_level,a0
	lea	O_RIGHT+12*CAM(a5),a1
	bsr	v_copy
	lea	O_TOP+12*CAM(a5),a1
	bsr	v_copy
	lea	vw_centre,a0		; looking at the centre ; the player beyond 10000
	cmp.l	#$271000,d4
	blt.s	.la
	lea	O_POS(a5),a0
.la:	moveq	#CAM,d0
	bsr	w_look_at
	movem.l	(sp)+,d2-d7/a2-a4
	rts
.add:	lea	vw_v,a2			; object 69's place += (a0) x d0
	bsr	v_times
	lea	O_POS+12*V_TEMP(a5),a0
	lea	vw_v,a1
	move.l	a0,a2
	bra	v_add

	section	bss
vw_v:		ds.l	3
vw_u:		ds.l	3
vw_centre:	ds.l	3
vw_level:	ds.l	3
	section	text
