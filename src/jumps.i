; Jumps of the ships (tools-py/wc/jumps.py, docs/analysis.md "Jumps") : a ship that jumps out (0x30607) or in (0x30489, its flash
; 0x30536), the end of a ship's life once its flash is over (0x4932a). Checked against the model by scripts/loop68_test.sh (ONLY=jump).
; The player's jump : key J (0x3071f), its view (13), the jump going on and the next sector (0x308e0).
; Left out, as in the model : the white flash of the view (B8 = 1 only), the fades of the palette, the navigation list made again when
; the point aimed at is the jump point (0xa60a), the flight recorder (0x43f9a), the scene of an event (0x52fc3).
; Each routine : d7.w = ship i, kept ; destroys d0-d1, a0-a1.

J_JUMP		equ	$7012		; words : 1 jumping out, -1 coming in (the word of the manoeuvre)
J_FILE		equ	$7026		; bytes (PC order) : the ship file of a ship that became its own flash
J_POINTS	equ	$44F0		; navigation points, 26 bytes : kind (word), sector (byte +2), flags (byte +4)
J_NPOINTS	equ	$44E1		; (bytes, PC order)
J_LIST		equ	$44E3
J_SECTOR	equ	$441C
J_FLASH		equ	$2D		; the class of the flash (type 5)

; The flash of the view (0xdeea : drawing, left out), the sound of a jump at i.
j_flash_view:
	move.w	#1,$b8(a5)
	SOUND	$34,d7,10
	rts

; d1.w = owner : the flash of a jump at i in a free object, i's place and speed ; d0.w = JUMP of i ; no free object : i becomes the
; flash -> N = 1.
j_flash:
	movem.l	W_REGS,-(sp)
	move.w	d0,d6
	move.w	d1,d5
	bsr	w_free
	bmi.s	.self
	move.w	d0,d4
	move.w	d5,d2
	move.w	#J_FLASH,d1
	bsr	w_create
	OVEC	O_POS,d7,a0
	OVEC	O_POS,d4,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	OVEC	O_SPEED,d7,a0
	OVEC	O_SPEED,d4,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	move.w	d6,J_JUMP(a5,d7.w*2)
	move.w	#6,O_SPIN(a5,d7.w*2)
	movem.l	(sp)+,W_REGS
	moveq	#0,d0
	rts
.self:	movem.l	(sp)+,W_REGS
	moveq	#-1,d0
	rts

; i jumps out (0x30607) : the flash owned by its owner ; an enemy : 7D4E + 1.
j_out:	bsr	j_flash_view
	move.b	O_OWNER(a5,d7.w),d1
	ext.w	d1
	moveq	#1,d0
	bsr	j_flash
	bpl.s	.e
	move.w	d7,d0
	move.b	O_OWNER(a5,d7.w),d2
	ext.w	d2
	move.w	#J_FLASH,d1
	bsr	w_create
.e:	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.f
	addq.w	#1,$7d4e(a5)
.f:	rts

; Its flash as i comes in (0x30536) ; no free object : its file kept, i becomes the flash ; the player : JUMP = 0.
j_arrive:
	bsr	j_flash_view
	move.w	d7,d1
	moveq	#-1,d0
	bsr	j_flash
	bpl.s	.e
	move.b	O_CLASS(a5,d7.w),d0
	ext.w	d0
	mulu.w	#CLASS_SIZE,d0
	move.w	CLASSES+C_ID(a5,d0.l),d0	; (the file : the low byte of the word)
	move.b	d0,J_FILE(a5,d7.w)
	move.w	d7,d0
	move.w	d7,d2
	move.w	#J_FLASH,d1
	bsr	w_create
.e:	tst.w	d7
	bne.s	.f
	clr.w	J_JUMP(a5)
.f:	rts

; i jumps in (0x30489, order 7 step 7) : the jump point of this sector visited (unless the point in its place in the list is of kind
; 1), i placed 2000 to 5000 from the player, order 9 (side 0) or 0 ; the player : order and step -1. Then its flash, its set point its
; maximum, its speed along its front.
j_in:	movem.l	W_REGS,-(sp)
	moveq	#-1,d4			; the jump point
	moveq	#0,d0
	move.b	J_NPOINTS(a5),d6
	ext.w	d6
	lea	J_POINTS(a5),a0
	bra.s	.p1
.p:	tst.w	(a0)
	bne.s	.p0
	moveq	#0,d1
	move.b	2(a0),d1
	cmp.w	J_SECTOR(a5),d1
	bne.s	.p0
	move.w	d0,d4
	bra.s	.p2
.p0:	lea	26(a0),a0
	addq.w	#1,d0
.p1:	cmp.w	d6,d0
	blt.s	.p
.p2:	tst.w	d7
	beq.s	.me
	tst.w	d4
	bmi.s	.pl
	moveq	#0,d0
	move.b	J_LIST(a5,d4.w),d0
	mulu.w	#26,d0
	cmp.w	#1,J_POINTS(a5,d0.l)
	beq.s	.pl
	move.w	d4,d0
	mulu.w	#26,d0
	or.b	#1,J_POINTS+4(a5,d0.l)
.pl:	move.w	d7,d0			; (the point aimed at being this one : 0xa60a, left out)
	move.w	#2000,d1
	move.w	#5000,d2
	bsr	ms_place
	moveq	#9,d0
	tst.w	O_SIDE(a5,d7.w*2)
	beq.s	.o
	moveq	#0,d0
.o:	bsr	a_order
	bra.s	.fl
.me:	moveq	#-1,d0
	move.w	d0,A_ORDER(a5)
	move.w	d0,O_HELD(a5)
.fl:	bsr	j_arrive
	move.w	O_VMAX(a5,d7.w*2),d0
	ext.l	d0
	asl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d7.w*4)
	move.l	d0,d1
	OVEC	O_FRONT,d7,a0
	OVEC	O_SPEED,d7,a2
	move.l	d1,d0
	bsr	v_times			; (0x2c963)
	movem.l	(sp)+,W_REGS
	rts

; i at the end of its life, not dying (0x4932a). JUMP = 1 : gone (its pilot's record + 37h = 2 ; the wingman and the player stay : the
; player's jump, 0x308e0, later) ; JUMP = 0 (not order 7 step 7) : the flash of another removed ; its own : the ship made again from its
; file (0x40d22 : JUMP = -1).
j_end:	move.w	J_JUMP(a5,d7.w*2),d0
	cmp.w	#1,d0
	beq.s	.out
	tst.w	d0
	bne.s	.f
	cmp.w	#7,O_HELD(a5,d7.w*2)
	beq.s	.f
	move.b	O_OWNER(a5,d7.w),d0
	ext.w	d0
	cmp.w	d7,d0
	bne.s	.rm
	st	w_mission
	moveq	#0,d1
	move.b	J_FILE(a5,d7.w),d1
	moveq	#-1,d2
	move.w	d7,d0
	bsr	w_create
	move.w	#-1,J_JUMP(a5,d7.w*2)
	clr.b	$7080(a5,d7.w)
	clr.w	$708a(a5,d7.w*2)
.f:	rts
.out:	cmp.w	#2,O_SIDE(a5,d7.w*2)
	beq.s	.f
	tst.w	d7
	beq	j_player
	cmp.w	G_WINGMAN(a5),d7
	beq.s	.f
	move.w	O_PILOT(a5,d7.w*2),d0
	mulu.w	#60,d0			; (the PC's 16 bits : pilot -1 writes 75C9h, the high byte of a word
	add.w	#$7605,d0		;  in the 68000's order, AI record 9)
	and.l	#$ffff,d0
	cmp.w	#$75c9,d0
	bne.s	.pm
	subq.w	#1,d0
.pm:	move.b	#2,(a5,d0.l)
.rm:	move.w	d7,d0
	bra	w_remove

; --- the player's jump -----------------------------------------------------------------------------------
J_GOING		equ	$7D52		; a jump going on
J_STEPS		equ	$7D54		; its steps (75)
J_SPENT		equ	$C532		; bytes : per system, its capacitors spent
J_SYSTEM	equ	$C5F8
J_SECTORS	equ	$71FA		; per sector (101 bytes, the mission's record + 1Eh) : its wave +0, place +1, x more +0Dh, system
					; +0Fh (byte), jump point +10h (byte)
J_SECTOR_SIZE	equ	101
J_AIMED		equ	$4426
J_POINT_POS	equ	$44F9
J_LIFE		equ	$C538		; the player's life kept (C53A : its sign) ; the wingman's : C52E (C530)

; Out of a turret (0x45600, 90C7) : (the sound of the turret, 90D1 : no turrets in FLY) its objects removed.
j_turret_off:
	move.w	$9020(a5),d0
	cmp.w	#-1,d0
	beq.s	.a
	OVEC	O_SPEED,d0,a0		; (d0 : the object, then destroyed)
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)
.a:	clr.w	$90d3(a5)
	clr.w	$90d1(a5)
	move.w	$9125(a5),d0
	cmp.w	#-1,d0
	beq.s	.b
	bsr	w_remove
.b:	move.w	$9127(a5),d0
	cmp.w	#-1,d0
	beq.s	.c
	bsr	w_remove
.c:	moveq	#-1,d0
	move.w	d0,$9125(a5)
	move.w	d0,$9127(a5)
	move.w	d0,$9020(a5)
	clr.w	$90c7(a5)
	clr.w	$90c5(a5)
	st	O_TARGET(a5)
	clr.w	$90c9(a5)
	clr.w	$90cb(a5)
	rts

; The camera of the jump (0x47d99, view 13) : drifting to the left, its speed, looking at the player. Destroys d0-d1, a0-a2.
j_camera:
	lea	O_RIGHT+12*CAM(a5),a0
	lea	O_POS+12*CAM(a5),a1
	move.l	#-$a00,d0
	lea	j_vec,a2
	bsr	v_times
	move.l	a1,a0
	lea	j_vec,a1
	move.l	a0,a2
	bsr	v_add
	lea	O_SPEED+12*CAM(a5),a1
	bsr	v_add
	moveq	#CAM,d0
	lea	O_POS(a5),a0
	bra	w_look_at

; The view of the jump (0x483ce(13)) : outside, 2000 in front of the player looking at him ; nothing in the first 8 images of a
; flight (8F1). Keeps every register.
j_view:	cmp.w	#8,$8f1(a5)
	blt	.r
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	#-1,G_VIEW(a5)
	cmp.w	#1,$90c7(a5)
	bne.s	.t
	bsr	j_turret_off
.t:	clr.b	$43c7(a5)
	clr.w	$074a(a5)
	move.w	#13,G_VIEW(a5)
	move.w	O_RADIUS(a5),d1
	cmp.w	#10,d1
	bge.s	.n
	moveq	#10,d1
.n:	move.w	d1,G_NEAR(a5)
	moveq	#4,d0		; (0x39b67(4) : no cockpit)
	bsr	cockpit
	moveq	#0,d0
	moveq	#CAM,d1
	bsr	copy_frame
	lea	O_FRONT(a5),a0		; (0xda64 : + 2000 along its front)
	lea	j_vec,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	lea	j_vec,a0
	bsr	v_norm
	move.l	#$7d0<<8,d0
	move.l	a0,a2
	bsr	v_times
	lea	O_POS(a5),a1
	lea	O_POS+12*CAM(a5),a2
	bsr	v_add
	lea	O_SPEED+12*CAM(a5),a0
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)
	moveq	#CAM,d0
	lea	O_POS(a5),a0
	bsr	w_look_at
	bsr	camera
	bsr	scenery_start
	movem.l	(sp)+,d0-d7/a0-a4
.r:	rts

; d4.w = text (an offset of the data) : at the bottom of the centre screen, 3 blinks (0x92de). Keeps every register.
j_say:	movem.l	d0-d7/a0-a4,-(sp)
	moveq	#1,d7
	move.w	$b470(a5),d1
	move.w	$b476(a5),d2
	subq.w	#6,d2
	moveq	#0,d3
	move.b	$8a85(a5),d3
	moveq	#3,d5
	bsr	rd_field_set
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; Key J (0x3071f) : a ship that can jump (641E = 33h), none going on ; not with an enemy fighter near, the capacitors of this system
; spent, a big ship of order 6 in this sector not yet at the point aimed at ("Wait for", its callsign), no jump point here. Then its
; music, its view, the player's AI flies him to the jump (order 6, step 1), the wingman too. Keeps every register.
j_key:	movem.l	d0-d7/a0-a4,-(sp)
	cmp.w	#$33,O_W641E(a5)
	bne.s	.so2
	tst.w	J_GOING(a5)
	beq.s	.go0
.so2:	cmp.w	#2,w_campaign		; (SO2 : the player's class of file 29h, PCSHIP.V41's ship, always)
	bne	.f
	cmp.w	#$29,CLASSES+$16(a5)
	bne	.f
.go0:	moveq	#0,d0
	move.w	#$7d56,d4		; "Enemy near"
.e:	cmp.w	#12,O_TYPE(a5,d0.w*2)
	bne.s	.e1
	cmp.w	#1,O_SIDE(a5,d0.w*2)
	beq	.say
.e1:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.e
	move.w	#$7d61,d4		; "Capacitors Empty"
	move.w	J_SYSTEM(a5),d0
	tst.b	J_SPENT(a5,d0.w)
	bne	.say
	moveq	#0,d0
	move.b	J_AIMED(a5),d0
	mulu.w	#26,d0
	lea	J_POINT_POS(a5,d0.l),a1
	moveq	#1,d7
.w:	cmp.w	#13,O_TYPE(a5,d7.w*2)
	blt.s	.w1
	cmp.w	#6,A_ORDER(a5,d7.w*2)
	bne.s	.w1
	move.w	$6edc(a5,d7.w*2),d0
	cmp.w	J_SECTOR(a5),d0
	bne.s	.w1
	OVEC	A_GOAL,d7,a0
	move.l	(a0),d0
	cmp.l	(a1),d0
	bne	.wait
	move.l	4(a0),d0
	cmp.l	4(a1),d0
	bne	.wait
	move.l	8(a0),d0
	cmp.l	8(a1),d0
	bne	.wait
.w1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.w
	move.w	#$7d7e,d4		; "No jump point"
	move.w	J_SECTOR(a5),d0
	muls.w	#J_SECTOR_SIZE,d0
	tst.b	J_SECTORS+$10(a5,d0.l)
	beq	.say
	cmp.b	#$ff,$7d9a(a5)
	beq.s	.go
	tst.w	$7d9f(a5)
	beq.s	.go
	clr.w	$7da3(a5)
	clr.w	$7d9f(a5)
	st	$7d9a(a5)		; (its scene, 0x52fc3 : with the scenes)
.go:	moveq	#$2f,d0
	moveq	#1,d1
	bsr	snd_piece_ask
	bsr	j_view
	move.w	#1,$7d50(a5)
	move.w	J_SYSTEM(a5),d0
	addq.b	#1,J_SPENT(a5,d0.w)
	move.w	#1,J_GOING(a5)
	clr.w	J_STEPS(a5)
	moveq	#0,d7
	lea	J_LIFE(a5),a0
	bsr.s	.ready
	move.w	G_WINGMAN(a5),d7
	cmp.w	#-1,d7
	beq.s	.f
	lea	$c52e(a5),a0
	bsr.s	.ready
.f:	movem.l	(sp)+,d0-d7/a0-a4
	rts
.ready:	move.w	O_SPIN(a5,d7.w*2),d0	; its life kept, its sign ; order 6 step 1
	move.w	d0,(a0)
	ext.l	d0
	swap	d0
	move.w	d0,2(a0)
	move.w	#6,A_ORDER(a5,d7.w*2)
	clr.w	A_COUNT(a5,d7.w*2)
	move.w	#1,O_HELD(a5,d7.w*2)
	rts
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
.say:	bsr	j_say
	bra.s	.f
.for:	dc.b	"Wait for ",0
.null:	dc.b	"(null)",0
	even

; The jump going on (0x308e0, the player's life over, JUMP = 1) : 75 steps, then the first sector of another system with a jump point
; (0x32021), half his fuel, his place the sector's, his view and his life back ; the wingman beside him, half his fuel too.
; Keeps d7 (0).
j_player:
	addq.w	#1,J_STEPS(a5)
	cmp.w	#$4b,J_STEPS(a5)
	bgt.s	.go
	move.w	#1,O_SPIN(a5)
	rts
.go:	movem.l	d0-d7/a0-a4,-(sp)	; (the fades of the palette, 0x40220, 0x5790f : with the drawing)
	moveq	#0,d6			; the sector
	lea	J_SECTORS(a5),a2
.s:	tst.b	(a2)
	beq.s	.s1
	move.b	$f(a2),d0
	ext.w	d0
	cmp.w	J_SYSTEM(a5),d0
	beq.s	.s1
	tst.b	$10(a2)
	bne.s	.s2
.s1:	lea	J_SECTOR_SIZE(a2),a2
	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.s
.s2:	moveq	#0,d7
	bsr	.fuel
	move.w	#12,O_TYPE(a5)
	move.w	d6,-(sp)
	moveq	#0,d0
	bsr	change_view
	move.w	(sp)+,d6
	move.w	#1,$79a0(a5)
	move.w	d6,d0
	bsr	ms_enter
	clr.w	$79a0(a5)
	move.w	d6,d0
	muls.w	#J_SECTOR_SIZE,d0
	lea	J_SECTORS+1(a5,d0.l),a0
	lea	O_POS(a5),a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)
	move.w	J_SECTORS+$d(a5,d0.l),d1
	ext.l	d1
	add.l	d1,O_POS(a5)
	bsr	.size
	clr.w	$7d50(a5)
	move.w	#-1,J_JUMP(a5)
	move.w	J_LIFE(a5),O_SPIN(a5)
	move.w	G_WINGMAN(a5),d7
	cmp.w	#-1,d7
	beq.s	.e
	bsr	.fuel
	move.w	$c52e(a5),O_SPIN(a5,d7.w*2)
	move.w	#4,A_ORDER(a5,d7.w*2)
	move.w	#10,A_MODE(a5,d7.w*2)
	OVEC	O_POS,d7,a1
	move.l	O_POS(a5),(a1)+
	move.l	O_POS+4(a5),(a1)+
	move.l	O_POS+8(a5),(a1)
	move.l	O_SETPOINT(a5),O_SETPOINT(a5,d7.w*4)
	bsr	.size
.e:	move.w	#1,$b8(a5)		; (0xdeea(BD34) : the flash)
	clr.w	J_GOING(a5)
	movem.l	(sp)+,d0-d7/a0-a4
	rts
.fuel:	move.l	O_FUEL(a5,d7.w*4),d0	; fuel - fuel / 2 (towards 0)
	move.l	d0,d1
	divs.l	#2,d1
	sub.l	d1,d0
	move.l	d0,O_FUEL(a5,d7.w*4)
	rts
.size:	move.b	O_CLASS(a5,d7.w),d0
	ext.w	d0
	bsr	w_class
	move.w	$1e(a0),O_SIZE(a5,d7.w*2)
	rts

	section	bss
j_vec:	ds.l	3
	section	text
