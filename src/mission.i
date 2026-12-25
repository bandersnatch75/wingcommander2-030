; mission.i - the missions of WC2 (68030) : the sectors of a mission, entering one, its next wave when the last enemy
; fighter is dead, the ships of the pilots, the classes they need, their AI records. Model : tools-py/wc/mission.py (checked
; against WC2.EXE by test_mission.py) ; this file against the model by scripts/loop68_test.sh (ONLY=mission). Offsets of
; WC2.EXE in brackets.
; The program sets ms_data : the files of the mission (make_fly.mission_data : 5 tables of 64 offsets from its start, 0 :
; none ; SHIP.Vnn's class records in the 68030's order, INTEL.nnn, INTELSHP.nnn, ALTINT.nnn).
; A far pointer that the original allocates (images, flames, pictures of a class) is a fake one, as the model's
; (mission.fake) : the bytes k, nn, tag, F0 (in the PC's order, as the original's pointers in the state).
; Left out, as in the model : the scripts of the events (0x52fc3 : the end of the flight only), the areas' objects (0x43a8b).

MS_SECTOR	equ	$441c		; sector we are in
MS_WAVE		equ	$441e		; its next wave (-1 : none)
MS_SYSTEM	equ	$c5f8		; its group
MS_SLOTS	equ	$45bb		; 5 classes of 22 bytes : file, kind, type, far pointers : images, flames, picture, pieces
MS_FIELDS	equ	$4429		; areas of asteroids or mines : 7 x 20 bytes
MS_NFIELDS	equ	$4427
MS_FLAMES	equ	$6536		; far pointer of each ship's flames
MS_EVENT	equ	$7d9a		; pending event (byte, -1 : none), its counters 7D9B to 7DA3
MS_INTEL	equ	$c9ee		; 5 AI records of 81 bytes
MS_EMS		equ	$a92a		; expanded memory (the Falcon : faces and speech)
MS_NONE		equ	$7fff		; (ms_ship : an area, no object)
T_SHIP		equ	0		; tables of ms_data
T_BIG		equ	1
T_INTEL		equ	2
T_INTELSHP	equ	3
T_ALTSHIPS	equ	5
T_ALTINT	equ	4
MS_REGS		reg	d2-d7/a2-a4

MCALL	macro				; a routine of the other files, the registers of this one kept
	movem.l	MS_REGS,-(sp)
	bsr	\1
	movem.l	(sp)+,MS_REGS
	endm

; --- addresses ------------------------------------------------------------------------------------------
; d0.w = sector -> a0 = its record (101 bytes) ; ms_pil : d0.w = pilot -> a0 = his (60 bytes). Destroy d0.
ms_sec:	muls.w	#101,d0
	add.l	#SECTORS,d0
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
	rts
ms_pil:	muls.w	#60,d0
	add.l	#PILOTS,d0
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
	rts
; d0.w = n -> a0 = class slot n. Destroys d0.
ms_slot:
	muls.w	#22,d0
	lea	MS_SLOTS(a5,d0.l),a0
	rts
; d0.w = n -> a1 = AI record n. Destroys d0.
ms_intel_at:
	muls.w	#81,d0
	add.l	#MS_INTEL,d0
	and.l	#$ffff,d0
	lea	(a5,d0.l),a1
	rts
; d0.w = table, d1.w = file number -> a0 = its data, Z = 1 : none. Destroys d0, d1.
ms_find:
	cmp.w	#64,d1
	bhs.s	.no
	move.l	ms_data,a0
	lsl.w	#6,d0
	add.w	d1,d0
	move.l	(a0,d0.w*4),d0
	beq.s	.no
	add.l	d0,a0
	rts
.no:	moveq	#0,d0
	rts
; a0 -> a1 : a class record (243 bytes). Destroys d0, a0, a1.
ms_copy_rec:
	move.w	#CLASS_SIZE-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	rts
; d0.w = block, d1.w = file number, d2.w = tag (1 SHIP.Vnn, 2 OBJECTS.VGA, 3 PILOTANM.VGA) -> d0.l = a fake far pointer to it.
; Destroys d1, d2 ; keeps a0.
ms_fake:
	and.l	#$ff,d0
	ror.l	#8,d0
	and.l	#$ff,d1
	swap	d1
	or.l	d1,d0
	lsl.w	#8,d2
	or.w	d2,d0
	or.b	#$f0,d0
	rts

; --- the events of a sector -----------------------------------------------------------------------------
; a2 = sector : its three events (+37 : kind, a, b) (0x31ea5) : 0 the AI record of ship a from ALTINT.b ; 1 an event pending
; (7D9A, its counters ; b = 4 : a script at once) ; 2 : 7DA5, 7DA6.
ms_events:
	movem.l	MS_REGS,-(sp)
	lea	$37(a2),a3
	moveq	#3-1,d7
.e:	moveq	#0,d3
	move.b	1(a3),d3		; a
	moveq	#0,d4
	move.b	2(a3),d4		; b
	move.b	(a3),d0
	beq.s	.k0
	cmp.b	#1,d0
	beq.s	.k1
	cmp.b	#2,d0
	bne	.n
	move.b	d3,$7da5(a5)
	move.b	d4,$7da6(a5)
	bra	.n
.k0:	moveq	#T_ALTINT,d0
	move.w	d4,d1
	bsr	ms_find
	beq	.n
	move.w	A_STYLE(a5,d3.w*2),d0
	bsr	ms_intel_at
	moveq	#81-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	bra	.n
.k1:	clr.w	$7d9b(a5)
	clr.w	$7d9f(a5)
	clr.w	$7d9d(a5)
	clr.w	$7da1(a5)
	tst.w	d4
	bne.s	.b1
	clr.w	$7da3(a5)
	move.b	d3,MS_EVENT(a5)
	move.w	#1,$7d9f(a5)
	bra.s	.done
.b1:	cmp.w	#4,d4
	beq.s	.b4
	cmp.w	#5,d4
	bhi.s	.done
	move.b	d3,MS_EVENT(a5)
	cmp.w	#3,d4
	bne.s	.b2
	addq.w	#1,$7d9d(a5)
.b2:	cmp.w	#2,d4
	beq.s	.b5
	cmp.w	#5,d4
	bne.s	.done
	addq.w	#1,$7da1(a5)
.b5:	addq.w	#1,$7d9b(a5)
	bra.s	.done
.b4:	move.w	d3,d0
	bsr	ms_script
	tst.w	G_PAUSE(a5)
	bne.s	.f
.done:	st	(a3)
.n:	addq.l	#3,a3
	dbra	d7,.e
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = a script of the mission (0x52fc3(n, 1)) : the end of the flight (75h) ; the others : a scene (FLY_SCENES : flyscene.i), else
; left out.
ms_script:
	tst.w	$86e4(a5)
	beq.s	.f
	cmp.w	#$75,d0
	bne.s	.s
	move.w	#1,G_PAUSE(a5)
.f:	rts
.s:
	ifd	FLY_SCENES
	bra	fl_scene
	endc
	rts

; --- classes --------------------------------------------------------------------------------------------
; -> d0.w = a free class slot, -1 : none (0x31d26). Destroys a0.
ms_free_slot:
	moveq	#0,d0
	lea	MS_SLOTS(a5),a0
.l:	cmp.w	#-1,(a0)
	beq.s	.f
	lea	22(a0),a0
	addq.w	#1,d0
	cmp.w	#5,d0
	blo.s	.l
	moveq	#-1,d0
.f:	rts
; d0.w = file -> Z = 0 : in a slot (0x31d4e). Destroys d1, a0.
ms_loaded:
	lea	MS_SLOTS(a5),a0
	moveq	#5-1,d1
.l:	cmp.w	(a0),d0
	beq.s	.y
	lea	22(a0),a0
	dbra	d1,.l
	moveq	#0,d1
	rts
.y:	moveq	#1,d1
	rts
; a2 = sector, d0.w = file -> Z = 0 : one of its classes (0x31d78). Destroys d1.
ms_wanted:
	cmp.w	#-1,d0
	beq.s	.no
	cmp.w	$3f(a2),d0
	beq.s	.y
	cmp.w	$41(a2),d0
	beq.s	.y
	cmp.w	$43(a2),d0
	beq.s	.y
.no:	moveq	#0,d1
	rts
.y:	moveq	#1,d1
	rts
; d0.w = type -> Z = 0 : a big ship. Keeps d0 ; destroys d1.
ms_big:	cmp.w	#13,d0
	bge.s	.y
	cmp.w	#12,d0
	bne.s	.no
	tst.w	$440c(a5)
	bne.s	.y
.no:	moveq	#0,d1
	rts
.y:	moveq	#1,d1
	rts

; The images of the big ships (one per object) given back (0x31201). Destroys d0, d1.
ms_free_big:
	move.l	d2,-(sp)
	moveq	#0,d2
.l:	move.w	O_TYPE(a5,d2.w*2),d0
	bsr	ms_big
	beq.s	.n
	clr.l	O_POINTER(a5,d2.w*4)
	move.w	#-1,O_LOADED(a5,d2.w*2)
.n:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.l
	move.l	(sp)+,d2
	rts

; a2 = sector : its classes loaded ; those of the slots 1-3 that it no longer needs given back (0x31da8).
ms_classes:
	movem.l	MS_REGS,-(sp)
	MCALL	rd_talking		; (0x5a47 : the talk stopped)
	beq.s	.t
	MCALL	rd_talk_end
.t:	bsr	ms_free_big
	moveq	#1,d7
.s:	move.w	d7,d0
	bsr	ms_slot
	move.l	a0,a3
	move.w	(a3),d0
	cmp.w	#-1,d0
	beq.s	.s1
	bsr	ms_wanted
	bne.s	.s1
	move.w	d7,d0
	bsr	ms_free_class
	move.w	#-1,(a3)
.s1:	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.s
	moveq	#0,d4			; type (a register never written in the original, for a first class of kind 3D or 2C)
	moveq	#0,d7
.k:	move.w	$3f(a2,d7.w*2),d5	; file
	cmp.w	#-1,d5
	beq.s	.kn
	move.w	$4b(a2,d7.w*2),d6	; kind
	cmp.w	#$3d,d6
	beq.s	.own
	cmp.w	#$2c,d6
	beq.s	.own
	move.w	d5,d0
	bsr	ms_loaded
	bne.s	.kn
	bsr	ms_free_slot
	cmp.w	#-1,d0
	beq.s	.kn
	move.w	$45(a2,d7.w*2),d4
	bra.s	.ld
.own:	bsr	ms_free_slot
.ld:	move.w	d0,d3
	move.w	d5,d0
	move.w	d6,d1
	move.w	d4,d2
	bsr	ms_load_class
.kn:	addq.w	#1,d7
	cmp.w	#3,d7
	blo.s	.k
	movem.l	(sp)+,MS_REGS
	rts

; d0.w = file nn (SHIP.Vnn), d1.w = kind (641E), d2.w = type, d3.w = slot n : the class loaded (0x312fd).
ms_load_class:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d5
	move.w	d1,d6
	move.w	d2,d4
	cmp.w	#-1,d5
	beq	.f
	move.w	d3,d0
	bsr	ms_slot
	move.l	a0,a3			; slot
	tst.l	6(a3)
	bne	.f
	move.w	d3,d0
	bsr	w_class
	move.l	a0,a4			; record
	move.w	d5,(a3)
	move.w	d6,2(a3)
	move.w	d4,4(a3)
	cmp.w	#$3d,d6
	bne.s	.a
	moveq	#2,d2			; a class of its own : objects.vga 13h
	moveq	#0,d1
	moveq	#$13,d0
	bsr	ms_fake
	move.l	d0,CLASSES+CLASS_SIZE*$2e+$eb(a5)
	move.l	d0,6(a3)
	moveq	#1,d2
.a1:	cmp.w	#$3d,O_W641E(a5,d2.w*2)
	bne.s	.a2
	bsr	.image
.a2:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.a1
	bra	.f
.a:	cmp.w	#$2c,d6
	bne.s	.b
	lea	CLASSES+CLASS_SIZE*$2c+$eb(a5),a0	; pilotanm.vga 2
	tst.l	(a0)
	bne.s	.b0
	moveq	#3,d2
	moveq	#0,d1
	moveq	#2,d0
	bsr	ms_fake
	move.l	d0,(a0)
	move.l	d0,6(a3)
.b0:	moveq	#1,d2
.b1:	cmp.w	#$2c,O_W641E(a5,d2.w*2)
	bne.s	.b2
	bsr	.image
.b2:	addq.w	#1,d2
	cmp.w	#70,d2
	blo.s	.b1
	bra	.f
.b:	cmp.w	#5,d6
	bne.s	.c
	moveq	#2,d2			; asteroids : classes 16h, 18h, 1Ah ; 17h, 19h, 1Bh
	moveq	#0,d1
	moveq	#$10,d0
	bsr	ms_fake
	move.l	d0,CLASSES+CLASS_SIZE*$1a+$eb(a5)
	move.l	d0,CLASSES+CLASS_SIZE*$18+$eb(a5)
	move.l	d0,CLASSES+CLASS_SIZE*$16+$eb(a5)
	move.l	d0,6(a3)
	cmp.w	#2,$c99c(a5)
	bne.s	.c0
	moveq	#2,d2
	moveq	#0,d1
	moveq	#$11,d0
	bsr	ms_fake
	move.l	d0,CLASSES+CLASS_SIZE*$1b+$eb(a5)
	move.l	d0,CLASSES+CLASS_SIZE*$19+$eb(a5)
	move.l	d0,CLASSES+CLASS_SIZE*$17+$eb(a5)
.c0:	moveq	#10,d2
.c1:	cmp.w	#9,O_TYPE(a5,d2.w*2)
	bne.s	.c2
	bsr	.image
.c2:	addq.w	#1,d2
	cmp.w	#$43,d2
	blo.s	.c1
	bra	.f
.c:	cmp.w	#6,d6
	bne.s	.d
	lea	CLASSES+CLASS_SIZE*$15+$eb(a5),a0	; mines : class 15h
	tst.l	(a0)
	bne.s	.d0
	moveq	#2,d2
	moveq	#0,d1
	moveq	#$f,d0
	bsr	ms_fake
	move.l	d0,(a0)
	move.l	d0,6(a3)
.d0:	moveq	#10,d2
.d1:	cmp.w	#$15,O_W641E(a5,d2.w*2)
	bne.s	.d2
	move.l	CLASSES+CLASS_SIZE*$15+$eb(a5),O_POINTER(a5,d2.w*4)
.d2:	addq.w	#1,d2
	cmp.w	#$43,d2
	blo.s	.d1
	bra	.f
.d:	cmp.w	#11,d4			; a fighter (not of kind 33h), a missile
	beq.s	.e
	cmp.w	#12,d4
	bne	.big
	cmp.w	#$33,d6
	beq	.big
	tst.w	$7d8e(a5)
	bne.s	.e
	moveq	#T_SHIP,d0
	move.w	d5,d1
	bsr	ms_find
	beq.s	.e
	move.l	a4,a1
	bsr	ms_copy_rec
.e:	moveq	#1,d2			; (SHIP.Vnn ; a missile : MISSILE.Vnn)
	cmp.w	#11,d4
	bne.s	.e0
	moveq	#7,d2
.e0:	move.w	d2,ms_tag
	move.w	d5,d1
	moveq	#0,d0
	bsr	ms_fake
	move.l	d0,$eb(a4)
	move.l	d0,6(a3)
	move.w	ms_tag,d2
	move.w	d5,d1
	moveq	#2,d0
	bsr	ms_fake
	move.l	d0,$2e(a4)
	move.l	d0,10(a3)
	move.w	ms_tag,d2
	move.w	d5,d1
	moveq	#1,d0
	bsr	ms_fake
	move.l	d0,$ef(a4)
	move.l	d0,14(a3)
	cmp.w	#12,d4
	bne.s	.e2
	tst.w	MS_EMS(a5)
	beq.s	.e2
	moveq	#1,d2			; (the pieces of its wreck : with expanded memory)
	move.w	d5,d1
	moveq	#4,d0
	bsr	ms_fake
	move.l	d0,$12(a3)
	move.l	d0,$3407(a5)
.e2:	moveq	#0,d2
.e3:	cmp.w	#11,O_TYPE(a5,d2.w*2)
	blt.s	.e4
	moveq	#0,d0
	move.b	O_CLASS(a5,d2.w),d0
	bsr	w_class
	cmp.w	C_ID(a0),d5
	bne.s	.e4
	move.l	10(a3),MS_FLAMES(a5,d2.w*4)
	move.l	6(a3),O_POINTER(a5,d2.w*4)
.e4:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.e3
	cmp.w	#11,d4
	bne	.f
	move.w	d6,d0
	bsr	w_class
	move.l	$eb(a4),$eb(a0)
	move.l	$2e(a4),$2e(a0)
	move.l	$ef(a4),$ef(a0)
	bra	.f
.big:	tst.w	MS_EMS(a5)		; a big ship (with expanded memory, its views in a table of the near heap : left out)
	beq.s	.g
	moveq	#1,d2
	move.w	d5,d1
	moveq	#$27,d0
	bsr	ms_fake
	move.l	d0,$12(a3)
.g:	moveq	#T_BIG,d0
	move.w	d5,d1
	bsr	ms_find
	beq.s	.g1
	move.l	a4,a1
	bsr	ms_copy_rec
.g1:	moveq	#1,d2
	move.w	d5,d1
	moveq	#$25,d0
	bsr	ms_fake
	move.l	d0,$ef(a4)
	move.l	d0,14(a3)
	moveq	#1,d2
	move.w	d5,d1
	moveq	#$28,d0
	bsr	ms_fake
	move.l	d0,$2e(a4)
	move.l	d0,10(a3)
	moveq	#0,d2
.g2:	moveq	#0,d0
	move.b	O_CLASS(a5,d2.w),d0
	bsr	w_class
	cmp.w	C_ID(a0),d5
	bne.s	.g3
	move.l	10(a3),MS_FLAMES(a5,d2.w*4)
	clr.l	O_POINTER(a5,d2.w*4)
	move.w	#-1,O_LOADED(a5,d2.w*2)
.g3:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.g2
.f:	movem.l	(sp)+,MS_REGS
	rts
.image:	moveq	#0,d0			; object d2 : the images of its class
	move.b	O_CLASS(a5,d2.w),d0
	bsr	w_class
	move.l	$eb(a0),O_POINTER(a5,d2.w*4)
	rts

; d0.w = n : class slot n given back (0x3196e).
ms_free_class:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d3
	bsr	ms_slot
	move.l	a0,a3
	move.w	d3,d0
	bsr	w_class
	move.l	a0,a4
	move.w	(a3),d5			; file
	move.w	2(a3),d6		; kind
	move.w	4(a3),d0		; type
	bsr	ms_big
	bne.s	.b
	cmp.w	#$33,d6
	bne.s	.n
.b:	moveq	#0,d0			; (0x3124b)
	lea	CLASSES+C_ID(a5),a0
.b1:	cmp.w	(a0),d5
	beq.s	.b2
	lea	CLASS_SIZE(a0),a0
	addq.w	#1,d0
	cmp.w	#5,d0
	blo.s	.b1
.b2:	bsr	w_class
	move.w	$14(a0),d0
	bsr	ms_big
	beq.s	.b5
	moveq	#1,d2
.b3:	moveq	#0,d0
	move.b	O_CLASS(a5,d2.w),d0
	bsr	w_class
	cmp.w	C_ID(a0),d5
	bne.s	.b4
	clr.l	O_POINTER(a5,d2.w*4)
	move.w	#-1,O_LOADED(a5,d2.w*2)
.b4:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.b3
.b5:	clr.l	14(a3)
	clr.l	$ef(a4)
	clr.l	10(a3)
.n:	tst.l	6(a3)
	beq	.f
	clr.l	6(a3)
	cmp.w	#$3d,d6
	beq.s	.o
	cmp.w	#$2c,d6
	bne.s	.a
.o:	moveq	#10,d3
	cmp.w	#$3d,d6
	beq.s	.o0
	moveq	#70,d3
.o0:	moveq	#1,d2
.o1:	cmp.w	O_W641E(a5,d2.w*2),d6
	bne.s	.o2
	clr.l	O_POINTER(a5,d2.w*4)
.o2:	addq.w	#1,d2
	cmp.w	d3,d2
	blo.s	.o1
	bra	.f
.a:	cmp.w	#5,d6
	bne.s	.m
	clr.l	CLASSES+CLASS_SIZE*$1c+$eb(a5)
	clr.l	CLASSES+CLASS_SIZE*$17+$eb(a5)
	clr.l	CLASSES+CLASS_SIZE*$1b+$eb(a5)
	clr.l	CLASSES+CLASS_SIZE*$1a+$eb(a5)
	clr.l	CLASSES+CLASS_SIZE*$19+$eb(a5)
	clr.l	CLASSES+CLASS_SIZE*$18+$eb(a5)
	moveq	#10,d2
.a1:	cmp.w	#$1c,O_W641E(a5,d2.w*2)
	bne.s	.a2
	move.w	d2,d0
	MCALL	w_remove
	bra.s	.a3
.a2:	cmp.w	#9,O_TYPE(a5,d2.w*2)
	bne.s	.a3
	clr.l	O_POINTER(a5,d2.w*4)
.a3:	addq.w	#1,d2
	cmp.w	#$43,d2
	blo.s	.a1
	bra.s	.f
.m:	cmp.w	#6,d6
	bne.s	.s
	clr.l	CLASSES+CLASS_SIZE*$15+$eb(a5)
	bra.s	.f
.s:	clr.l	$eb(a4)
	clr.l	10(a3)
	clr.l	$2e(a4)
	clr.l	14(a3)
	clr.l	$ef(a4)
	clr.l	$12(a3)
	moveq	#0,d2
.s1:	cmp.w	#11,O_TYPE(a5,d2.w*2)
	blt.s	.s2
	cmp.b	O_CLASS(a5,d2.w),d3
	bne.s	.s2
	clr.l	O_POINTER(a5,d2.w*4)
.s2:	addq.w	#1,d2
	cmp.w	#10,d2
	blo.s	.s1
.f:	movem.l	(sp)+,MS_REGS
	rts

; --- the ship of a pilot --------------------------------------------------------------------------------
; d0.w = pilot -> Z = 0 : the player or one of his wingmen (C1B4, C1B6 ; 0x3276c). Destroys d1, a0.
ms_leads:
	cmp.w	$c1b4(a5),d0
	beq.s	.y
	lea	$c1b6(a5),a0
	moveq	#8-1,d1
.l:	cmp.w	(a0)+,d0
	dbeq	d1,.l
	beq.s	.y
	moveq	#0,d1
	rts
.y:	moveq	#1,d1
	rts

; d0.w = pilot, a1 = vector : his place in his sector (+1D ; 0x30b10). Keeps a1 ; destroys d0, a0.
ms_where:
	movem.l	a1-a2,-(sp)
	bsr	ms_pil
	move.l	a0,a2
	move.b	$1d(a2),d0		; (signed : 0x30b10's cbw)
	ext.w	d0
	bsr	ms_sec
	lea	$1f(a0),a0
	lea	$1e(a2),a1
	move.l	(sp),a2
	bsr	v_add
	movem.l	(sp)+,a1-a2
	rts

; d0.w = pilot p, d1.w = sector n -> d0.w = the object of his ship, -1 : none, MS_NONE : an area of asteroids or mines
; (0x43a43) (0x327fd).
ms_ship:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d5			; p
	move.w	d1,d6			; n
	cmp.w	#-1,d5
	beq	.no
	bsr	ms_pil
	move.l	a0,a3			; his record
	moveq	#0,d4
	move.b	$14(a3),d4		; class (the file)
	move.w	$15(a3),d3		; kind
	cmp.w	#$3d,d3
	beq.s	.own
	cmp.w	#$2c,d3
	bne.s	.area
.own:	MCALL	w_ship_slot
	cmp.w	#-1,d0
	beq	.no
	move.w	d0,d7
	move.w	d3,d1
	moveq	#-1,d2
	MCALL	w_appear
	move.w	#2,O_SIDE(a5,d7.w*2)
	move.w	d5,O_PILOT(a5,d7.w*2)
	OVEC	O_POS,d7,a2
	move.w	d6,d0
	bsr	ms_sec
	lea	$1f(a0),a0
	lea	$1e(a3),a1
	bsr	v_add
	clr.w	O_SIDE(a5,d7.w*2)
	move.w	d7,d0
	bra	.f
.area:	cmp.w	#5,d3
	beq.s	.ar
	cmp.w	#6,d3
	bne.s	.sh
.ar:	move.w	MS_NFIELDS(a5),d0
	cmp.w	#7,d0
	bge.s	.ar1
	muls.w	#20,d0
	lea	MS_FIELDS(a5,d0.l),a2
	move.w	d3,(a2)+
	move.w	d6,d0
	bsr	ms_sec
	lea	$1f(a0),a0
	lea	$1e(a3),a1
	bsr	v_add
	move.w	$31(a3),d0
	add.w	#3000,d0
	move.w	d0,$10-2(a2)
	move.w	d0,$e-2(a2)
	move.w	$35(a3),$12-2(a2)
	addq.w	#1,MS_NFIELDS(a5)
.ar1:	move.w	#MS_NONE,d0
	bra	.f
.sh:	move.w	d5,d1
	bsr	a_ship_of
	cmp.w	#-1,d0
	bne	.no
	tst.b	$37(a3)
	bne	.no
	moveq	#0,d0			; (0x30b38 : that order cannot be)
	move.w	$cf98(a5),d0
	moveq	#0,d1
	move.b	$36(a3),d1		; (the PC's byte +35 : the low one of the word)
	add.w	d1,d0
	add.w	d1,d0
	tst.w	(a5,d0.l)
	bne.s	.ok
	cmp.w	#5,$35(a3)
	bne.s	.o3
	tst.w	$17(a3)
	beq	.no
.o3:	move.w	#3,$35(a3)
.ok:	move.b	d6,$1d(a3)
	move.w	d5,d0
	bsr	ms_leads
	beq.s	.l
	moveq	#-1,d6
.l:	moveq	#0,d1			; (his own ship : 0x30ef8)
	move.b	$13(a3),d1
	beq.s	.l1
	move.w	d4,d0
	bsr	ms_own_file
.l1:	MCALL	w_ship_slot
	cmp.w	#-1,d0
	beq	.no
	move.w	d0,d7
	move.w	d4,d1
	moveq	#-1,d2
	st	w_mission
	MCALL	w_create
	OVEC	O_POS,d7,a0
	bsr	v_zero
	OVEC	O_SPEED,d7,a0
	bsr	v_zero
	move.w	#2,O_SIDE(a5,d7.w*2)
	cmp.w	#-1,G_WINGMAN(a5)
	bne.s	.w
	cmp.w	#4,$35(a3)
	ble.s	.w
	tst.w	$17(a3)
	bne.s	.w
	move.w	d7,G_WINGMAN(a5)
.w:	move.w	d5,d1
	move.w	d6,d2
	bsr	ms_pilot_ship
	tst.b	$13(a3)
	beq.s	.w1
	move.w	d7,d0
	bsr	ms_own_ship
.w1:	bsr	ms_clocks
	cmp.w	#7,A_ORDER(a5,d7.w*2)	; (0x30b4b : waits)
	bne.s	.r
	move.w	O_TYPE(a5,d7.w*2),O_SPIN(a5,d7.w*2)
	move.w	#1,O_TYPE(a5,d7.w*2)
.r:	move.w	d7,d0
	bra.s	.f
.no:	moveq	#-1,d0
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = file c, d1.w = block k : class record 4 becomes block k of ALTSHIPS.00n (n : the campaign ; T_ALTSHIPS), with the name, file (c) and far
; pointers (images, flames, target picture) of the slot loaded with file c (0x30ef8). Keeps all.
ms_own_file:
	movem.l	d0-d3/a0-a2,-(sp)
	move.w	d0,d2
	move.w	d1,d3
	moveq	#0,d0
	lea	MS_SLOTS(a5),a0
.j:	cmp.w	(a0),d2
	beq.s	.jf
	lea	22(a0),a0
	addq.w	#1,d0
	cmp.w	#6,d0
	blo.s	.j
	moveq	#-1,d0
.jf:	bsr	w_class
	move.l	a0,a2			; r
	lea	ms_name,a1		; (its name, before the block is there)
.nn:	move.b	(a0)+,(a1)+
	bne.s	.nn
	move.l	$2e(a2),-(sp)
	move.l	$eb(a2),-(sp)
	move.l	$ef(a2),-(sp)
	moveq	#T_ALTSHIPS,d0
	move.w	w_campaign,d1		; (ALTSHIPS.00n : n the campaign, its blocks at 16n on : make_fly.ALT_STRIDE)
	lsl.w	#4,d1
	add.w	d3,d1
	bsr	ms_find
	beq.s	.nb
	lea	CLASSES+CLASS_SIZE*4(a5),a1
	bsr	ms_copy_rec
.nb:	lea	CLASSES+CLASS_SIZE*4(a5),a1
	lea	ms_name,a2
.nc:	move.b	(a2)+,(a1)+		; (the name)
	bne.s	.nc
	lea	CLASSES+CLASS_SIZE*4(a5),a1
	move.w	d2,$16(a1)
	move.l	(sp)+,$ef(a1)
	move.l	(sp)+,$eb(a1)
	move.l	(sp)+,$2e(a1)
	movem.l	(sp)+,d0-d3/a0-a2
	rts
; d0.w = ship i : made again from class record 4 (its own file) (0x30cb8). Keeps all.
ms_own_ship:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	CLASSES+CLASS_SIZE*4(a5),a0
	move.b	#4,O_CLASS(a5,d0.w)
	move.l	$eb(a0),O_POINTER(a5,d0.w*4)
	move.l	$2e(a0),$6536(a5,d0.w*4)
	moveq	#-1,d2
	MCALL	w_made
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; d7.w = ship i, d1.w = pilot p, d2.w = sector n (-1 : the player's group) : i becomes p's (0x324d3).
ms_pilot_ship:
	movem.l	MS_REGS,-(sp)
	move.w	d1,d5
	move.w	d2,d6
	clr.w	$8e7e(a5)
	st	RD_QUEUE(a5,d7.w)
	st	$6720(a5,d7.w)
	move.w	#-1,O_LOADED(a5,d7.w*2)
	clr.b	O_DRAW(a5,d7.w)
	clr.w	A_AGE(a5,d7.w*2)
	clr.b	$67c0(a5,d7.w)
	clr.b	$67ca(a5,d7.w)
	clr.w	O_HULL(a5,d7.w*2)
	clr.w	$70f8(a5,d7.w*2)
	clr.b	$67ac(a5,d7.w)
	clr.b	$67b6(a5,d7.w)
	move.w	d5,O_PILOT(a5,d7.w*2)
	move.b	d6,$655e(a5,d7.w)
	move.w	d5,d0
	bsr	ms_pil
	move.l	a0,a3			; his record
	move.b	$3b(a3),RD_PILOTS(a5,d7.w)
	OVEC	O_POS,d7,a1
	move.w	d5,d0
	bsr	ms_where
	OVEC	O_RIGHT,d7,a0		; yaw, pitch, roll (0xe950, 0xe91f, 0xe981)
	OVEC	O_FRONT,d7,a1
	move.w	$2a(a3),d0
	neg.w	d0
	moveq	#1,d1
	bsr	.turn
	OVEC	O_TOP,d7,a0
	OVEC	O_FRONT,d7,a1
	move.w	$2c(a3),d0
	neg.w	d0
	moveq	#0,d1
	bsr	.turn
	OVEC	O_RIGHT,d7,a0
	OVEC	O_TOP,d7,a1
	move.w	$2e(a3),d0
	moveq	#0,d1
	bsr	.turn
	move.w	$17(a3),O_SIDE(a5,d7.w*2)
	move.w	$31(a3),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d7.w*4)
	move.w	$35(a3),O_SKILL(a5,d7.w*2)
	move.w	d7,d0
	mulu.w	#6,d0
	clr.w	$cd6c(a5,d0.l)
	clr.w	$cd6e(a5,d0.l)
	clr.w	$cd70(a5,d0.l)
	clr.b	A_BUSY(a5,d7.w)
	clr.w	A_AFRAID(a5,d7.w*2)
	clr.w	$c41e(a5,d7.w*2)
	clr.w	$c4be(a5,d7.w*2)
	move.w	#200,d0
	MCALL	flight_random3
	add.w	#600,d0
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.m
	asr.w	#1,d0
.m:	move.w	d0,A_MISSILES(a5,d7.w*2)
	move.w	#400,d0
	MCALL	flight_random3
	add.w	#600,d0
	move.w	d0,A_SHELL(a5,d7.w*2)
	clr.w	A_SHELL_WARN(a5,d7.w*2)
	move.w	d7,d0
	MCALL	w_speed_limit
	clr.w	$c53e(a5,d7.w*2)
	move.w	d7,d0
	bsr	w_rec
	move.w	$26(a0),d1
	move.w	O_ARMOUR(a5,d7.w*8),d0
	add.w	d1,d0
	cmp.w	#400,d0
	blt.s	.c
	ext.l	d1
	divs.w	#2,d1
	addq.w	#1,d1
.c:	move.w	d1,$c53e(a5,d7.w*2)
	moveq	#$3c,d0			; a cloak (0x2ba4f)
	MCALL	a_has
	cmp.w	#-1,d0
	beq.s	.nc
	clr.w	A_CLOAK(a5,d7.w*2)
	move.w	d7,d0
	bsr	w_slots
	subq.b	#1,(a0)
	bra.s	.cl
.nc:	move.w	#2,A_CLOAK(a5,d7.w*2)
.cl:	clr.w	A_CLOAK_WAIT(a5,d7.w*2)
	move.w	$1b(a3),d0
	MCALL	a_order
	move.b	$3a(a3),d0
	ext.w	d0
	move.w	d0,A_WHO(a5,d7.w*2)
	move.b	$38(a3),d1
	ext.w	d1
	bsr	a_ship_of
	move.w	d0,A_LEADER(a5,d7.w*2)
	bsr	ms_formation
	OVEC	O_SPEED,d7,a0
	bsr	v_zero
	bsr	ms_intel
	moveq	#1,d0
	cmp.b	#$3f,(a3)
	bne.s	.k
	moveq	#0,d0
.k:	move.w	d0,RD_KNOWN(a5,d7.w*2)
	move.l	a3,d0
	sub.l	a5,d0
	move.w	d0,RD_CALLSIGNS(a5,d7.w*2)
	clr.b	$7166(a5,d7.w)
	move.b	$19(a3),$7170(a5,d7.w)
	clr.b	$b378(a5,d7.w)
	cmp.w	#$39,O_W641E(a5,d7.w*2)
	blt.s	.f
	clr.w	$cfaa(a5,d7.w*2)
.f:	movem.l	(sp)+,MS_REGS
	rts
.turn:	movem.l	d2-d7/a2-a4,-(sp)	; d0.w = angle, d1.w = yaw, a0, a1 = axes of i
	movem.l	d0-d1/a0-a1,-(sp)
	move.w	d7,d0
	bsr	flight_object
	movem.l	(sp)+,d0-d1/a0-a1
	bsr	flight_rotate
	bsr	flight_reorthonormalise
	movem.l	(sp)+,d2-d7/a2-a4
	rts

; d7.w = ship, a3 = its pilot's record : its place in the formation of its leader (+38 ; tables 7DA7 : 8 formations of 8
; places) (0x323e3).
ms_formation:
	movem.l	MS_REGS,-(sp)
	cmp.b	#-1,$39(a3)
	beq	.f
	move.l	a3,a4			; the top leader
	move.w	d7,d6			; his ship
.up:	move.b	$38(a4),d1
	cmp.b	#-1,d1
	beq.s	.t
	and.w	#$ff,d1
	move.w	d1,d5
	bsr	a_ship_of
	move.w	d0,d6
	move.w	d5,d0
	bsr	ms_pil
	move.l	a0,a4
	bra.s	.up
.t:	moveq	#0,d0
	move.b	$39(a4),d0
	mulu.w	#48,d0
	lea	$7da7(a5,d0.l),a0
	moveq	#0,d0
	move.b	$30(a3),d0
	mulu.w	#6,d0
	lea	(a0,d0.l),a1
	moveq	#0,d0
	move.b	$30(a4),d0
	mulu.w	#6,d0
	lea	(a0,d0.l),a2
	move.w	d7,d3
	mulu.w	#6,d3
	lea	A_PLACE(a5,d3.l),a0
	moveq	#3-1,d1
.p:	move.w	(a1)+,d0
	sub.w	(a2)+,d0
	move.w	d0,(a0)+
	dbra	d1,.p
	tst.w	d6
	bne.s	.j
	tst.w	$7d8c(a5)
	beq	.f
.j:	move.w	d6,d0
	move.w	d7,d1
	cmp.w	#-1,d0			; (the leader without a ship, mission 033 : the axes of "object -1", the bytes in front of the
	bne.s	.cf			;  arrays, as the original : TOP's and FRONT's are the longs of the arrays before them, RIGHT's
	mulu.w	#12,d1			;  the last 6 words of O_DEPTH : swapped into the PC's long)
	lea	O_RIGHT-12(a5),a0
	lea	O_RIGHT(a5,d1.l),a1
	moveq	#3-1,d2
.ow:	move.l	(a0)+,d0
	swap	d0
	move.l	d0,(a1)+
	dbra	d2,.ow
	lea	O_TOP-12(a5),a0
	lea	O_TOP(a5,d1.l),a1
	bsr	copy_vec
	lea	O_FRONT-12(a5),a0
	lea	O_FRONT(a5,d1.l),a1
	bsr	copy_vec
	bra.s	.cd
.cf:	bsr	copy_frame
.cd:
	move.b	$1d(a4),d0		; (signed : 0x30b10's cbw)
	ext.w	d0
	bsr	ms_sec
	lea	$1f(a0),a0
	lea	$1e(a4),a1
	lea	ms_vec,a2
	bsr	v_add
	OVEC	O_FRONT,d7,a1		; (0x3f1e4)
	move.w	A_PLACE+4(a5,d3.l),d0
	lea	ms_vec,a2
	MCALL	a_shift
	OVEC	O_TOP,d7,a1
	move.w	A_PLACE+2(a5,d3.l),d0
	lea	ms_vec,a2
	MCALL	a_shift
	OVEC	O_RIGHT,d7,a1
	move.w	A_PLACE(a5,d3.l),d0
	lea	ms_vec,a2
	MCALL	a_shift
	lea	ms_vec,a0
	OVEC	O_POS,d7,a1
	bsr	v_copy
	move.w	$31(a4),d0
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,O_SETPOINT(a5,d7.w*4)
.f:	movem.l	(sp)+,MS_REGS
	rts

; d7.w = ship : its period of decision and its turn in it (several fighters of the same period take turns) (0x3279b).
ms_clocks:
	movem.l	d2,-(sp)
	move.w	O_SKILL(a5,d7.w*2),d0
	add.w	d0,d0
	move.b	$7e98(a5,d0.w),A_PERIOD(a5,d7.w)	; (a table of words : the PC's byte 7E97 + 2 n)
	move.b	#1,A_CLOCK(a5,d7.w)
	moveq	#1,d2
.j:	cmp.w	#9,d2
	bgt.s	.f
	cmp.w	#12,O_TYPE(a5,d2.w*2)
	bne.s	.n
	cmp.w	d7,d2
	beq.s	.n
	move.b	A_CLOCK(a5,d2.w),d0
	cmp.b	A_CLOCK(a5,d7.w),d0
	bne.s	.n
	move.b	A_PERIOD(a5,d2.w),d0
	cmp.b	A_PERIOD(a5,d7.w),d0
	bne.s	.n
	addq.b	#1,A_CLOCK(a5,d7.w)
	moveq	#1,d2			; (then its own d2 + 1 : again from ship 2, ship 1 never seen again)
	move.b	A_CLOCK(a5,d7.w),d0
	cmp.b	A_PERIOD(a5,d7.w),d0
	bgt.s	.f
.n:	addq.w	#1,d2
	bra.s	.j
.f:	movem.l	(sp)+,d2
	rts

; d7.w = ship : orders, goal ; an enemy fighter (or the wingman) gets its AI record : INTEL.nnn of its pilot (+3B) or
; INTELSHP.nnn of its ship's file, shared by the ships that have the same (0x3298c).
ms_intel:
	movem.l	MS_REGS,-(sp)
	clr.b	A_TURNS(a5,d7.w)
	bsr	a_calm_down
	move.w	#-1,O_STATE(a5,d7.w*2)
	clr.w	$8e16(a5,d7.w*2)
	move.w	A_WHO(a5,d7.w*2),d4	; di
	SVEC	A_DEST,d7,a1
	move.w	MS_SECTOR(a5),d0
	bsr	ms_sec
	lea	$1f(a0),a0
	bsr	v_copy
	move.w	A_ORDER(a5,d7.w*2),d5
	cmp.w	#2,d5
	bne.s	.o6
	moveq	#0,d1			; the sector of his "who"
.n:	move.w	d1,d0
	bsr	ms_sec
	lea	$51(a0),a0
	moveq	#10-1,d2
.s:	move.w	(a0)+,d0
	cmp.w	A_WHO(a5,d7.w*2),d0
	bne.s	.s1
	move.w	d1,d4
.s1:	dbra	d2,.s
	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.n
.o6:	cmp.w	#2,d5
	beq.s	.d
	cmp.w	#6,d5
	bne.s	.o7
.d:	SVEC	A_DEST,d7,a1
	move.w	d4,d0
	bsr	ms_sec
	lea	$1f(a0),a0
	bsr	v_copy
.o7:	cmp.w	#7,d5
	bne.s	.o9
	move.w	#7,O_HELD(a5,d7.w*2)
	clr.w	A_MAN(a5,d7.w*2)
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.w
	bra.s	.x
.o9:	cmp.w	#9,d5
	bne.s	.x
.w:	SVEC	A_DEST,d7,a1
	move.w	$c1b2(a5),d1
	MCALL	a_where_is
.x:	moveq	#0,d0
	NERVE	d0,i			; (in the words of A_AFRAID : at i ^ 1 ; destroys d1)
	move.w	#-1,A_STYLE(a5,d7.w*2)
	tst.w	d7
	beq	.f
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bne	.f
	cmp.w	G_WINGMAN(a5),d7
	beq.s	.go
	tst.w	O_SIDE(a5,d7.w*2)
	beq	.f
.go:	move.w	O_SKILL(a5,d7.w*2),d0
	cmp.w	#5,d0
	bne.s	.g1
	moveq	#0,d5
	move.b	RD_PILOTS(a5,d7.w),d5	; INTEL.nnn
	moveq	#0,d6
	moveq	#T_INTEL,d3
	bra.s	.g2
.g1:	bgt	.f			; (above 5 : a fatal error of the original)
	move.w	d7,d0
	bsr	w_rec
	move.w	C_ID(a0),d5		; INTELSHP.nnn
	move.w	#100,d6
	moveq	#T_INTELSHP,d3
.g2:	add.w	d5,d6			; its number in 6E5A
	moveq	#0,d2			; the records used
	moveq	#0,d1
.u:	move.w	A_STYLE(a5,d1.w*2),d0
	cmp.w	#-1,d0
	beq.s	.u1
	bset	d0,d2
.u1:	cmp.w	$6e5a(a5,d1.w*2),d6
	bne.s	.u2
	move.w	A_STYLE(a5,d1.w*2),A_STYLE(a5,d7.w*2)
	move.w	d6,$6e5a(a5,d7.w*2)
	bra	.f
.u2:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.u
	moveq	#0,d0
.fr:	btst	d0,d2
	beq.s	.fr1
	addq.w	#1,d0
	cmp.w	#5,d0
	blo.s	.fr
.fr1:	move.w	d0,A_STYLE(a5,d7.w*2)
	move.w	d6,$6e5a(a5,d7.w*2)
	move.w	d0,d4
	move.w	d3,d0
	move.w	d5,d1
	bsr	ms_find
	beq	.f
	move.l	a0,a2
	move.w	d4,d0
	bsr	ms_intel_at
	moveq	#81-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	cmp.w	G_WINGMAN(a5),d7
	bne.s	.e
	lea	82(a2),a0		; the wingman's block 1, his face
	lea	$717e(a5),a1
	moveq	#12-1,d0
.c1:	move.b	(a0)+,(a1)+
	dbra	d0,.c1
	moveq	#0,d0
	move.b	RD_PILOTS(a5,d7.w),d0
	bsr	ms_face
	move.w	#-1,RD_FACE_OF(a5)
	tst.l	RD_FACE(a5)
	beq.s	.f
	moveq	#0,d0
	move.b	RD_PILOTS(a5,d7.w),d0
	move.w	d0,RD_FACE_OF(a5)
	bra.s	.f
.e:	cmp.w	#T_INTEL,d3
	bne.s	.f
	move.w	94(a2),d0
	beq.s	.e1
	move.w	d0,$718a(a5)
.e1:	move.w	96(a2),d0
	beq.s	.f
	move.w	d0,$c53c(a5)
	moveq	#0,d0
	move.b	RD_PILOTS(a5,d7.w),d0
	move.w	d0,$c552(a5)
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = pilot : his face (VDU.V00 block pilot), the static once ; only with expanded memory (0x2a4a0). Destroys d0, d1, a0.
ms_face:
	tst.w	RD_EMS(a5)
	beq.s	.f
	move.l	rd_table,a0
	lsl.w	#4,d0
	moveq	#0,d1
	tst.w	4(a0,d0.w)
	bmi.s	.l
	moveq	#1,d1
.l:	move.w	d1,RD_FACE(a5)
	clr.w	RD_FACE+2(a5)
	tst.l	RD_STATIC(a5)
	bne.s	.f
	move.w	#1,RD_STATIC(a5)
.f:	rts

; --- sectors and waves ----------------------------------------------------------------------------------
; d0.w = ship i (MS_NONE : d3.w, the caller's register, as the original), d1.w = near, d2.w = d : i moved at random around
; the player (up to d) until it is near away from him and away from the others (0x322ca).
ms_place:
	movem.l	MS_REGS,-(sp)
	cmp.w	#MS_NONE,d0
	bne.s	.a
	move.w	d3,d0
.a:	cmp.w	#-1,d0
	beq.s	.f
	tst.w	d0
	beq.s	.f
	move.w	d0,d7
	move.w	d1,d6
	move.w	d2,d5
.l:	move.w	d7,d0
	move.w	d6,d1
	bsr	ms_free_place
	bne.s	.f
	move.w	d5,d0
	MCALL	flight_random
	lea	ms_vec,a2
	MCALL	w_rvec
	lea	O_POS(a5),a0
	lea	ms_vec,a1
	OVEC	O_POS,d7,a2
	bsr	v_add
	bra.s	.l
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = i, d1.w = d -> Z = 0 : i is d away from the player and away from the others (0x32244).
ms_free_place:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d7
	move.w	d1,d6
	moveq	#0,d1
	MCALL	w_distance
	cmp.w	d6,d0
	blt.s	.no
	moveq	#0,d5
.j:	cmp.w	d7,d5
	beq.s	.n
	cmp.w	#8,O_TYPE(a5,d5.w*2)
	blt.s	.n
	OVEC	O_POS,d5,a0
	OVEC	O_POS,d7,a1
	lea	G_GAP(a5),a2
	bsr	v_sub
	move.l	a2,a0
	move.w	O_RADIUS(a5,d5.w*2),d0
	add.w	O_RADIUS(a5,d7.w*2),d0
	add.w	d0,d0
	MCALL	w_near
	bne.s	.no
.n:	addq.w	#1,d5
	cmp.w	#70,d5
	blo.s	.j
	moveq	#1,d0
	bra.s	.f
.no:	moveq	#0,d0
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = the caller's register (ms_place) -> d0.w = 1 (Z = 0) : the next wave of the sector came (0x32306).
ms_next_wave:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d3
	moveq	#0,d7
	move.w	MS_WAVE(a5),d4
	cmp.w	#-1,d4
	beq	.f
	tst.w	$ae(a5)
	bne	.f
	move.w	MS_SECTOR(a5),d0
	add.w	d4,d0
	subq.w	#1,d0
	bsr	ms_sec
	move.l	a0,a2
	move.w	d4,d0
	addq.w	#1,d0
	move.w	d0,MS_WAVE(a5)
	move.b	$1e(a2),d0
	ext.w	d0
	cmp.w	d4,d0
	beq.s	.w
	move.w	#-1,MS_WAVE(a5)
	bra.s	.f
.w:	tst.w	MS_EMS(a5)
	beq.s	.e
	moveq	#10,d5
.e1:	cmp.w	#$20,O_W641E(a5,d5.w*2)
	bne.s	.e2
	move.w	d5,d0
	MCALL	w_remove
.e2:	addq.w	#1,d5
	cmp.w	#70,d5
	blo.s	.e1
.e:	bsr	ms_events
	bsr	ms_classes
	st	$1e(a2)
	moveq	#0,d5
.k:	move.w	$51(a2,d5.w*2),d0
	move.w	MS_SECTOR(a5),d1
	bsr	ms_ship
	move.w	#5000,d1
	move.w	#10000,d2
	bsr	ms_place
	addq.w	#1,d5
	cmp.w	#10,d5
	blo.s	.k
	moveq	#1,d7
.f:	move.w	d7,d0
	movem.l	(sp)+,MS_REGS
	tst.w	d0
	rts

; d0.w = the caller's register (w_death : its sparks ; a_enemies_near : 1) : no enemy fighter left -> the navigation point
; done, the pending event, the next wave (0x2dbb6).
ms_wave_over:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d3
	moveq	#0,d1
.a:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	bne.s	.a1
	cmp.w	#1,O_SIDE(a5,d1.w*2)
	beq	.f
.a1:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.a
	bsr	ms_point_done
	cmp.b	#-1,MS_EVENT(a5)
	beq.s	.n
	tst.w	$7d9b(a5)
	beq.s	.n
	tst.w	$7da1(a5)
	beq.s	.n1
	moveq	#0,d0
	move.b	MS_EVENT(a5),d0
	bsr	ms_script
	st	MS_EVENT(a5)
	clr.w	$7da1(a5)
	bra.s	.n
.n1:	clr.w	$7da3(a5)
	addq.w	#1,$7d9f(a5)
.n:	move.w	d3,d0
	bsr	ms_next_wave
	bne.s	.f
	moveq	#1,d1
.b:	cmp.w	#1,O_SIDE(a5,d1.w*2)
	bne.s	.b1
	tst.w	O_TYPE(a5,d1.w*2)
	bne.s	.f
.b1:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.b
	cmp.b	#-1,MS_EVENT(a5)
	beq.s	.c
	clr.w	$7da3(a5)
	addq.w	#1,$7d9f(a5)
.c:	tst.w	$9180(a5)
	beq.s	.f
	tst.w	$9182(a5)
	beq.s	.f
	move.w	$4685(a5),d0
	add.w	#$12c,d0
	bsr	ms_script
	clr.w	$9180(a5)
	clr.w	$9182(a5)
.f:	movem.l	(sp)+,MS_REGS
	rts

; Each step, at its start (0x5c1d) : the pending event's script 40 steps later ; every 32 steps the sector checked.
ms_pending:
	tst.w	$ae(a5)
	bne.s	.f
	tst.w	$8fcb(a5)
	bne.s	.f
	cmp.b	#-1,MS_EVENT(a5)
	beq.s	.s
	tst.w	$7d9f(a5)
	beq.s	.s
	addq.w	#1,$7da3(a5)
	cmp.w	#40,$7da3(a5)
	bne.s	.s
	clr.w	$7da3(a5)
	clr.w	$7d9f(a5)
	moveq	#0,d0
	move.b	MS_EVENT(a5),d0
	bsr	ms_script
	st	MS_EVENT(a5)
.s:	move.w	G_STEPS(a5),d0
	and.w	#31,d0
	bne.s	.a
	bsr	ms_check_sector
.a:	tst.w	MS_NFIELDS(a5)		; the areas of asteroids and mines (fields.i)
	beq.s	.f
	move.w	G_STEPS(a5),d0
	and.w	#15,d0
	bne.s	.f
	bra	fd_areas
.f:	rts

; No enemy ship left (types 12 to 14) : the navigation point of kind 5 of this sector done (0x2db50, 0xa253(n, 2)).
ms_point_done:
	movem.l	MS_REGS,-(sp)
	moveq	#0,d1
.a:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.a1
	cmp.w	#1,O_SIDE(a5,d1.w*2)
	beq.s	.f
.a1:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.a
	tst.w	$7d4e(a5)
	bne.s	.f
	move.b	$44e1(a5),d2		; (the number of navigation points)
	ext.w	d2
	moveq	#0,d1
	lea	NAVS(a5),a0
.n:	cmp.w	d2,d1
	bge.s	.f
	cmp.w	#5,(a0)
	bne.s	.n1
	move.b	2(a0),d0
	ext.w	d0
	cmp.w	MS_SECTOR(a5),d0
	bne.s	.n1
	or.b	#2,4(a0)
	bra.s	.f
.n1:	lea	26(a0),a0
	addq.w	#1,d1
	bra.s	.n
.f:	movem.l	(sp)+,MS_REGS
	rts

; d0.w = n : the player enters sector n : the ships of the last one taken out, its own created, its classes loaded (0x32021).
ms_enter:
	movem.l	MS_REGS,-(sp)
	move.w	d0,d6
	move.w	d0,MS_SECTOR(a5)
	bsr	ms_sec
	move.l	a0,a2
	move.b	$2d(a2),d0
	ext.w	d0
	move.w	d0,MS_SYSTEM(a5)
	bsr	ms_events
	move.w	d6,d0
	addq.w	#1,d0
	bsr	ms_sec
	moveq	#-1,d0
	cmp.b	#2,$1e(a0)
	bne.s	.w
	moveq	#2,d0
.w:	move.w	d0,MS_WAVE(a5)
	move.w	#$7fff,$8e12(a5)
	moveq	#0,d7
.r:	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#$20,d0
	beq.s	.r1
	cmp.w	#$2c,d0
	bne.s	.r2
	move.w	d7,d0
	MCALL	w_remove
	clr.l	$3f6b(a5)
	bra.s	.r2
.r1:	move.w	d7,d0
	MCALL	w_remove
.r2:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.r
	moveq	#1,d7
.o:	move.w	O_TYPE(a5,d7.w*2),d0
	beq	.o9
	cmp.b	#-1,$655e(a5,d7.w)
	beq	.o9
	cmp.w	#12,d0
	blt.s	.o1
	cmp.w	#5,A_ORDER(a5,d7.w*2)
	bne.s	.o1
	move.w	O_PILOT(a5,d7.w*2),d0
	bsr	ms_pil
	move.b	#3,$37(a0)
.o1:	move.w	O_TYPE(a5,d7.w*2),d0
	bsr	ms_big
	beq.s	.o2
	clr.l	O_POINTER(a5,d7.w*4)
.o2:	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.o3
	tst.w	$7d52(a5)
	bne.s	.o3
	move.w	d7,d0
	moveq	#-1,d1
	MCALL	w_destroy
	bra.s	.o9
.o3:	move.w	d7,d0
	MCALL	w_remove
.o9:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.o
	bsr	fd_leave		; the objects of the areas (0x43118)
	clr.w	MS_NFIELDS(a5)
	bsr	ms_classes
	moveq	#0,d7
.p:	move.w	$51(a2,d7.w*2),d0
	cmp.w	#-1,d0
	beq.s	.p1
	move.w	d6,d1
	bsr	ms_ship
.p1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.p
	moveq	#0,d7			; the waves of the sectors
.q:	move.b	$2f(a2,d7.w),d1
	cmp.b	#-1,d1
	beq.s	.q1
	moveq	#0,d0
	move.b	$30(a2,d7.w),d0
	bsr	ms_sec
	move.b	d1,$1e(a0)
.q1:	addq.w	#2,d7
	cmp.w	#8,d7
	blo.s	.q
	moveq	#0,d0
	move.b	$44e2(a5),d0		; the navigation point now
	mulu.w	#26,d0
	lea	NAVS(a5,d0.l),a3
	tst.w	(a3)
	bne.s	.v
	moveq	#0,d0
	move.b	2(a3),d0
	bsr	ms_sec
	tst.b	$1e(a0)
	bne.s	.v
	or.b	#1,4(a3)
.v:	move.b	$44e1(a5),d2		; the navigation points that follow a pilot (0xa683)
	ext.w	d2
	moveq	#0,d7
	lea	NAVS(a5),a3
.v1:	cmp.w	d2,d7
	bge.s	.t
	move.w	(a3),d0
	cmp.w	#1,d0
	blt.s	.v2
	cmp.w	#4,d0
	bgt.s	.v2
	move.b	2(a3),d1
	ext.w	d1
	lea	9(a3),a1
	MCALL	a_where_is
.v2:	lea	26(a3),a3
	addq.w	#1,d7
	bra.s	.v1
.t:	clr.w	$46d8(a5)		; no target (0x306e7)
	st	O_TARGET(a5)
	move.w	G_WINGMAN(a5),d7
	cmp.w	#-1,d7
	beq.s	.m
	st	O_TARGET(a5,d7.w)
	move.w	#-1,A_SINCE(a5)
	moveq	#10,d0
	MCALL	a_mode
.m:	clr.w	$b20b(a5)		; the messages of the screens (0x9241)
	clr.w	$b20d(a5)
	clr.w	$b21a(a5)
	clr.w	$b21c(a5)
	clr.b	$b20a(a5)
	clr.b	$b219(a5)
	clr.b	$9384(a5)
	clr.w	$7d4e(a5)
	movem.l	(sp)+,MS_REGS
	rts

; Every 32 steps : the sector the player is in (0x726b, 0x722b) ; another -> entered.
ms_check_sector:
	movem.l	MS_REGS,-(sp)
	move.w	MS_SECTOR(a5),d6
	moveq	#0,d7
.k:	move.w	d7,d0
	bsr	ms_sec
	move.l	a0,a3
	cmp.b	#1,$1e(a3)
	bne.s	.n
	move.b	$2d(a3),d0
	ext.w	d0
	cmp.w	MS_SYSTEM(a5),d0
	bne.s	.n
	lea	O_POS(a5),a0
	lea	$1f(a3),a1
	lea	ms_vec,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	bsr	w_whole
	cmp.w	$2b(a3),d0
	bge.s	.n
	move.w	d7,d6
	bra.s	.e
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.k
.e:	cmp.w	MS_SECTOR(a5),d6
	beq.s	.f
	move.w	d6,d0
	bsr	ms_enter
.f:	movem.l	(sp)+,MS_REGS
	rts

	section	bss
ms_data:	ds.l	1		; (given by the program)
so2_views:	ds.l	1		; (given by the program : SO2's fourth part of the views' images, loop.i ship_view)
ms_vec:		ds.l	3
ms_tag:		ds.w	1
w_made_on:	ds.b	1		; (weapons.i w_made)
ms_name:	ds.b	CLASS_SIZE
	even
w_mission:	ds.b	1		; (w_create : d1 is the file of a class slot, 0x312fd)
	even
	section	text
