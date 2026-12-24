; death.i - the player's death (0x37fe0 of WC2.EXE, model tools-py/wc/death.py, checked against the original by test_death.py ; this
; code against the model : ONLY=death scripts/loop68_test.sh) : the flight ends with B0 = 4 -> the flight's memory given back, the view
; 10 (behind the player, no cockpit), 8 pictures of the pilot burning with 7 steps of the paused flight, then B0 = 0, the view 5 (the
; camera chasing the player), 60 steps and images in which his ship ends (at the third) ; B0 = 4 again, the screen faded out.
; The display : de_pilot (d0.w = the picture), de_image (an image of the view from outside), de_fade ; a key pressed during them
; (de_abort set by the display) : straight to the fade, as the original. loop_t.s : no display.

DE_PILOTS	equ	8
DE_CHASE	equ	60
DE_SLOW		equ	$938b		; (view 5 : the slow camera ; its longest move, a long at 938D)
DE_AIMS		equ	$43c8		; the camera's angles left (pitch, yaw, roll), then its servo's maxima

; 0x37fe0 (B0 = 4). Keeps every register.
de_death:
	movem.l	d0-d7/a0-a4,-(sp)
	clr.w	de_abort
	ifd	DEATH_DEMO
	move.w	#$abcd,$3f0.w
	endc
	move.w	#1,$ae(a5)
	clr.w	$86e4(a5)
	move.w	#1,$86e6(a5)
	move.w	G_NAV(a5),d0		; (0xbb1f : the navigation cross)
	bmi.s	.n
	bsr	w_remove
.n:	bsr	de_free			; (0x3a916 : the flight's files ; 0x31c81)
	moveq	#0,d7			; (the objects of kind 2Ch)
.k:	cmp.w	#$2c,O_W641E(a5,d7.w*2)
	bne.s	.k1
	move.w	d7,d0
	bsr	w_remove
.k1:	addq.w	#1,d7
	cmp.w	#70,d7
	blo.s	.k
	move.w	#1,$adae(a5)
	moveq	#$20,d0			; (0x806d(20h, 2, 1) : its music ; 0x8548 : DS:0560, the effect)
	moveq	#1,d1
	bsr	snd_piece_now
	move.w	#$560,d0
	moveq	#$7f,d1
	moveq	#$40,d2
	moveq	#$1e,d3
	moveq	#10,d4
	bsr	snd_play
	moveq	#10,d0
	bsr	de_view
	move.w	#1,$b2(a5)
	moveq	#0,d7
.p:	cmp.w	#7,d7
	beq.s	.p1
	bsr	de_images1
.p1:	move.w	d7,d0
	bsr	de_pilot
	tst.w	de_abort
	bne	.end
	addq.w	#1,d7
	cmp.w	#DE_PILOTS,d7
	blo.s	.p
	ifd	DEATH_DEMO
	move.w	#$1111,$3ea.w
	endc
	clr.w	G_PAUSE(a5)		; (0x5a47, 0x3ab66, 0x3a24d, 0x31cac : the files read again ; here the flight stayed in memory)
	clr.w	$adae(a5)
	moveq	#5,d0
	bsr	de_view
	move.w	#1,$b2(a5)
	moveq	#0,d7
.c:	bsr	de_images1
	tst.w	de_drawn
	beq.s	.c1
	movem.l	d7,-(sp)
	bsr	de_image
	movem.l	(sp)+,d7
.c1:
	ifd	DEATH_DEMO		; ($3e0 : the image, $3e2 : the player's type, $3e4 : his state, $3e6 : objects, $3e8 : drawn)
	move.w	d7,$3e0.w
	move.w	O_TYPE(a5),$3e2.w
	move.w	O_STATE(a5),$3e4.w
	moveq	#0,d0
	moveq	#0,d1
.dd:	tst.w	O_TYPE(a5,d1.w*2)
	beq.s	.dd1
	addq.w	#1,d0
.dd1:	addq.w	#1,d1
	cmp.w	#67,d1
	blo.s	.dd
	move.w	d0,$3e6.w
	move.w	de_drawn,d0
	add.w	d0,$3e8.w
	endc
	cmp.w	#2,d7
	bne.s	.c2
	moveq	#0,d0
	bsr	w_explode
.c2:	tst.w	de_abort
	bne	.end
	addq.w	#1,d7
	cmp.w	#DE_CHASE,d7
	blo.s	.c
.end:
	ifd	DEATH_DEMO
	move.w	#$2222,$3ec.w
	move.w	de_abort,$3ee.w
	endc
	move.w	#4,G_PAUSE(a5)
	bsr	de_free
	clr.w	$b3cc(a5)
	move.w	#$c7,$b3d0(a5)
	bsr	de_fade			; (0x40220(1, 8A82, B3C6), 0x5790f)
	move.w	#1,$86e4(a5)
	clr.w	$86e6(a5)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; 0x31c81 : the images of the big ships, the class slots given back.
de_free:
	bsr	ms_free_big
	moveq	#0,d7
.s:	move.w	d7,d0
	mulu.w	#22,d0
	cmp.w	#-1,$45bb(a5,d0.l)
	beq.s	.s1
	move.w	d7,d0
	bsr	ms_free_class
.s1:	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.s
	rts

; d0.w = view (0x48451(n, 0)) : nothing in the first 8 images of a flight (0x8ded).
de_view:
	cmp.w	#8,$8f1(a5)
	blt.s	.r
	bra	change_view
.r:	rts

; 0x71d0 : a step (0x5b68) ; with B0 = 0 an image (0x7031 : one in B4) -> de_drawn. Keeps d7.
de_images1:
	move.w	d7,-(sp)
	clr.w	de_drawn
	bsr	logic_step
	tst.w	G_PAUSE(a5)
	bne.s	.r
	subq.w	#1,$b2(a5)
	bgt.s	.r
	bsr	image_step
	move.w	#1,de_drawn
.r:	move.w	(sp)+,d7
	rts

; The camera of view 5 (0x47a32) : towards a point 700 (500 slow) short of the object looked at (43C7), by a twenty-fifth (a seventh)
; of the way each step, at most [938D] ; its front at it, its roll brought to the object's. Destroys d0-d7, a0-a4.
de_chase:
	move.b	$43c7(a5),d6
	ext.w	d6
	tst.w	O_TYPE(a5,d6.w*2)
	beq	.f
	OVEC	O_POS,d6,a0		; de_to = POS(t) - POS(camera)
	lea	O_POS+12*CAM(a5),a1
	lea	de_to,a2
	bsr	v_sub
	lea	de_to,a0		; de_near = de_to set to -700 (-500)
	lea	de_near,a1
	bsr	v_copy
	move.l	#-700<<8,d0
	tst.w	DE_SLOW(a5)
	beq.s	.l
	move.l	#-500<<8,d0
.l:	lea	de_near,a0
	bsr	de_set_length
	OVEC	O_POS,d6,a1		; de_v = de_near + POS(t) - POS(camera)
	lea	de_near,a0
	move.l	a0,a2
	bsr	v_add
	lea	O_POS+12*CAM(a5),a1
	lea	de_v,a2
	bsr	v_sub
	move.l	#25<<8,d2		; / 25 (7)
	tst.w	DE_SLOW(a5)
	beq.s	.d
	move.l	#7<<8,d2
.d:	lea	de_v,a2
	moveq	#3-1,d3
.dv:	move.l	(a2),d0
	move.l	d2,d1
	bsr	v_fdiv
	move.l	d0,(a2)+
	dbra	d3,.dv
	lea	de_v,a0			; at most [938D]
	bsr	v_len
	move.l	DE_SLOW+2(a5),d1
	cmp.l	d1,d0
	ble.s	.m
	move.l	d1,d0
	bsr	de_set_length
.m:	lea	de_v,a0
	lea	O_SPEED+12*CAM(a5),a1
	bsr	v_copy
	lea	de_to,a0		; the front : towards it (0x10952 : halved, at least once, until within -F00..F00)
	lea	O_FRONT+12*CAM(a5),a1
	bsr	v_copy
	move.l	a1,a0
	bsr	de_fit
	move.w	d6,-(sp)
	moveq	#CAM,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
	move.w	(sp)+,d1		; the roll (0xeb63)
	moveq	#CAM,d7
	bsr	a_bank
	move.w	d0,DE_AIMS+4(a5)
	beq.s	.p
	move.w	d0,d1
	bpl.s	.a
	neg.w	d1
.a:	cmp.w	#4,d1
	bgt.s	.big
	clr.w	DE_AIMS+4(a5)
	lea	O_TOP(a5),a0
	lea	O_TOP+12*CAM(a5),a1
	bsr	v_copy
	bra.s	.p
.big:	move.w	#4,DE_AIMS+10(a5)
	bsr	de_servo
	moveq	#CAM,d0
	bsr	flight_rotations
.p:	lea	O_POS+12*CAM(a5),a0	; position += speed
	lea	O_SPEED+12*CAM(a5),a1
	move.l	a0,a2
	bra	v_add
.f:	rts

; a0 = vector : normalised, times d0 (0xef08). Keeps a0.
de_set_length:
	move.l	d0,-(sp)
	bsr	v_norm
	move.l	(sp)+,d0
	move.l	a0,a2
	bra	v_times

; a0 = vector : halved, at least once, until each component is within -F00 and F00 (0x10952).
de_fit:	movem.l	(a0),d0-d2
.h:	asr.l	#1,d0
	asr.l	#1,d1
	asr.l	#1,d2
	move.l	#$f00,d3
	cmp.l	d3,d0
	bgt.s	.h
	cmp.l	d3,d1
	bgt.s	.h
	cmp.l	d3,d2
	bgt.s	.h
	neg.l	d3
	cmp.l	d3,d0
	blt.s	.h
	cmp.l	d3,d1
	blt.s	.h
	cmp.l	d3,d2
	blt.s	.h
	movem.l	d0-d2,(a0)
	rts

; 0x47990 : the camera's rotation speeds brought towards its angles left (0x2c439 on each axis, effort : the sum of the gaps).
de_servo:
	moveq	#0,d2
	moveq	#0,d4
.e:	lea	de_speeds(pc),a0
	move.w	(a0,d4.w*2),d0
	move.w	(a5,d0.w),d0
	sub.w	DE_AIMS(a5,d4.w*2),d0
	bpl.s	.e1
	neg.w	d0
.e1:	add.w	d0,d2
	addq.w	#1,d4
	cmp.w	#3,d4
	blo.s	.e
	moveq	#0,d4
.s:	lea	de_speeds(pc),a0
	move.w	(a0,d4.w*2),d5
	move.w	(a5,d5.w),d0
	move.w	DE_AIMS(a5,d4.w*2),d1
	move.w	DE_AIMS+6(a5,d4.w*2),d3
	movem.l	d2/d4-d5,-(sp)
	bsr	flight_servo
	movem.l	(sp)+,d2/d4-d5
	move.w	d0,(a5,d5.w)
	move.w	d1,DE_AIMS(a5,d4.w*2)
	addq.w	#1,d4
	cmp.w	#3,d4
	blo.s	.s
	rts
de_speeds:
	dc.w	O_PITCH+2*CAM,O_YAW+2*CAM,O_ROLL+2*CAM

; 0x48770 (0x48451(5), its own part) : the camera 1200 behind the object looked at, its top, still. Destroys d0-d7, a0-a4.
de_chase_start:
	move.b	$43c7(a5),d6
	ext.w	d6
	OVEC	O_FRONT,d6,a0
	lea	O_FRONT+12*CAM(a5),a2
	move.l	#$fffb5000,d0
	bsr	v_times
	OVEC	O_POS,d6,a0
	lea	O_FRONT+12*CAM(a5),a1
	lea	O_POS+12*CAM(a5),a2
	bsr	v_add
	OVEC	O_TOP,d6,a0
	lea	O_TOP+12*CAM(a5),a1
	bsr	v_copy
	moveq	#CAM,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
	lea	O_SPEED+12*CAM(a5),a0
	bra	v_zero

	section	bss
de_abort:	ds.w	1		; (a key : set by the display)
de_drawn:	ds.w	1
de_to:		ds.l	3
de_near:	ds.l	3
de_v:		ds.l	3
	section	text
