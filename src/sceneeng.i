; sceneeng.i - the scene engine of WC2 (68030) : the objects' turns and their drawing (model : tools-py/wc/sceneeng.py,
; checked against WC2.EXE by test_sceneeng.py ; this file against the original by scripts/scene68_test.sh). Needs scene.i
; and scenevm.i. Each function : a0 = its arguments (words, as the original pushes them : the first is the nearest),
; pc_sp = the original's sp at its entry (near, DS : its locals on the PC's stack) -> d0.w (ax). Keeps d2-d7/a1-a6.
; Its calls (the VM 0x4d320 included) go through sc_ext.

EN_REGS		reg	d2-d7/a1-a4
EN_SPRITES	equ	$93c6
EN_PLANES	equ	$93ca
EN_PLANE_NOW	equ	$963c
EN_SCREEN	equ	$b3f8
EN_DRAW		equ	$df16			; (an indirect far call : the sprite drawer)
EN_MEMCPY	equ	$504a
EN_TEXT_ON	equ	$950d

; en_obj : d0.w = offset, d1.w = segment -> a2 = the object ; d4.w, d5.w = them ; off | seg = 0 : 0x4b381(d2) first
en_obj:	move.w	d0,d4
	move.w	d1,d5
	or.w	d1,d0
	bne	.o
	ARG	0,d2
	ASK	$4b381,1
.o:	move.w	d4,d0
	move.w	d5,d1
	bsr	vm_lin
	move.l	a0,a2
	rts

; en_waiting : a0 = a wait (word ticks, long start) -> Z clear (bne) : not over (the clock read as the original)
en_waiting:
	RW	(a0),d1
	ext.l	d1
	RL	2(a0),d0
	add.l	d1,d0
	bsr	vm_cmp
	sgt	d0
	tst.b	d0
	rts

; en_speeds : a2 = the object, a1 = three (speed, at) pairs (bytes) : each word at += the signed byte at speed
en_speeds:
	moveq	#3-1,d3
.l:	moveq	#0,d0
	move.b	(a1)+,d0
	move.b	(a2,d0.w),d1
	ext.w	d1
	move.b	(a1)+,d0
	RW	(a2,d0.w),d2
	add.w	d1,d2
	WW	d2,(a2,d0.w)
	dbra	d3,.l
	rts

; en_nth : a2 = an object, d0.w = the offset of its far pointer to bytes, d3.w = i, d1.w = the table (DS) -> d0.w, d1.w : the
; far pointer of entry (its byte i) of that table
en_nth:	move.w	d1,-(sp)
	lea	(a2,d0.w),a0
	bsr	vm_far
	moveq	#0,d0
	move.b	(a0,d3.w),d0
	moveq	#0,d1
	move.w	(sp)+,d1
	lea	(a5,d1.l),a0
	move.l	d0,-(sp)
	bsr	vm_far
	move.l	(sp)+,d0
	lsl.l	#2,d0
	add.l	d0,a0
	moveq	#0,d0
	RW	(a0),d0
	moveq	#0,d1
	RW	2(a0),d1
	rts

; --- 0x4c24f : a sprite drawn into the window (the drawer DF16), relative to the plane being shown (963C) ----------------
en_sprite_show:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d0
	move.w	2(a0),d1
	move.w	#$9a14,d2
	bsr	en_obj
	tst.b	$93e0(a5)
	bne	.go
	tst.b	VM_SKIP(a5)
	bne	.r
.go:	tst.b	(a2)
	beq	.r
	tst.b	1(a2)
	beq	.r
	tst.l	6(a2)
	beq	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	RW	$2b(a2),d2			; x
	RW	$2d(a2),d3			; y
	RW	$31(a2),d6			; angle
	RW	$33(a2),d7			; size
	RW	$35(a2),d1			; flags
	tst.l	EN_PLANE_NOW(a5)
	beq	.np
	move.w	d1,-(sp)
	lea	EN_PLANE_NOW(a5),a0
	bsr	vm_far
	move.w	(sp)+,d1
	RW	$17(a0),d0
	add.w	d0,d2
	RW	$19(a0),d0
	add.w	d0,d3
	RW	$1d(a0),d0
	add.w	d0,d6
	RW	$1f(a0),d0
	add.w	d0,d7
	RW	$21(a0),d0
	eor.w	d0,d1
.np:	ext.l	d6				; the angle : 0-359
	divsl.l	#360,d0:d6
	move.w	d0,d6
	bpl	.a
	add.w	#360,d6
.a:	tst.w	d7				; the size : 0-4000h
	bpl	.s1
	moveq	#0,d7
.s1:	cmp.w	#$4000,d7
	ble	.s2
	move.w	#$4000,d7
.s2:	btst	#0,d1				; mirrored
	beq	.f
	btst	#4,d1
	beq	.fy
	neg.w	d2
	add.w	#$140,d2
.fy:	btst	#5,d1
	beq	.f0
	neg.w	d3
	add.w	#$c8,d3
.f0:	and.w	#$fffe,d1
.f:	move.w	d1,a3				; (the flags)
	RW	$93b1(a5),d0
	addq.w	#1,d0
	WW	d0,$93b1(a5)
	clr.w	$cf74(a5)
	clr.w	$cf72(a5)
	moveq	#0,d0
	RW	4(a2),d0			; kind
	move.l	d0,a4
	cmp.w	#4,d0
	bhi	.r
	bne	.k
	tst.w	$b2(a5)				; kind 4
	bne	.k4
	RW	$e(a2),d0
	RW	$37(a2),d1
	sub.w	d1,d0
	bsr	.draw
.k4:	RW	$e(a2),d0
	addq.w	#1,d0
	WW	d0,$e(a2)
	move.w	$45(a2),$cf74(a5)
	move.w	$43(a2),$cf72(a5)
	ARG	0,d4
	ARG	1,d5
	ASK	$4cc2c,2
	bra	.r
.k:	tst.w	$b2(a5)
	bne	.c
	RW	$a(a2),d0
	cmp.w	#1,a4
	beq	.one
	cmp.w	#3,a4
	beq	.one
	bsr	.draw				; kinds 0, 2 : two frames
	RW	$a(a2),d0
	RW	$e(a2),d1
	add.w	d1,d0
	addq.w	#1,d0
	bsr	.draw
	bra	.c
.one:	RW	$e(a2),d1
	add.w	d1,d0
	bsr	.draw
.c:	addq.b	#1,2(a2)
.r:	movem.l	(sp)+,EN_REGS
	rts
.draw:	ARG	0,#EN_SCREEN			; d0.w = the frame
	ARG	1,d2
	ARG	2,d3
	move.w	d0,-(sp)
	RW	6(a2),d0
	ARG	3,d0
	RW	8(a2),d0
	ARG	4,d0
	move.w	(sp)+,d0
	ARG	5,d0
	ARG	6,d6
	ARG	7,d7
	move.w	a3,d0
	ARG	8,d0
	ASK	EN_DRAW,9
	rts

; --- 0x4c470 : a plane's sprites drawn (963C = the plane) -------------------------------------------------------------
en_plane_show:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d0
	move.w	2(a0),d1
	move.w	#$9a18,d2
	bsr	en_obj
	tst.b	$93e0(a5)
	bne	.go
	tst.b	VM_SKIP(a5)
	bne	.r
.go:	tst.b	(a2)
	beq	.r
	tst.b	1(a2)
	beq	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	WW	d5,EN_PLANE_NOW+2(a5)
	WW	d4,EN_PLANE_NOW(a5)
	moveq	#0,d3
.l:	RW	$e(a2),d0
	cmp.w	d3,d0
	ble	.r
	moveq	#$10,d0
	move.w	#EN_SPRITES,d1
	bsr	en_nth
	ARG	0,d0
	ARG	1,d1
	ASK	$4c24f,2
	addq.w	#1,d3
	bra	.l
.r:	movem.l	(sp)+,EN_REGS
	rts

; --- 0x4c9ee : a sprite's turn : its count down (+22) or its wait (+1C) ; else its script, then its speeds ------------
en_sprite_run:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d0
	move.w	2(a0),d1
	move.w	#$9a29,d2
	bsr	en_obj
	moveq	#0,d3				; held
	tst.w	$22(a2)
	beq	.w
	RW	$22(a2),d0
	subq.w	#1,d0
	WW	d0,$22(a2)
	addq.b	#1,d3
.w:	tst.w	$1c(a2)
	beq	.h
	tst.b	VM_SKIPPING(a5)
	bne	.z
	tst.b	VM_SKIP(a5)
	bne	.z
	lea	$1c(a2),a0
	bsr	en_waiting
	beq	.z
	addq.b	#1,d3
	bra	.h
.z:	clr.w	$1c(a2)
.h:	tst.b	d3
	bne	.r
	move.l	VM_OBJ0(a5),-(sp)		; (kept)
	WW	d5,VM_OBJ0+2(a5)
	WW	d4,VM_OBJ0(a5)
	tst.b	3(a2)
	bmi	.v
	ARG	0,#0
	ARG	1,d4
	ARG	2,d5
	ASK	$4cad4,3
.v:	ARG	0,#0
	move.w	d4,d0
	add.w	#$18,d0
	ARG	1,d0
	ARG	2,d5
	ASK	$4d320,3
	lea	.sp(pc),a1
	bsr	en_speeds
	move.l	(sp)+,VM_OBJ0(a5)
.r:	movem.l	(sp)+,EN_REGS
	rts
.sp:	dc.b	$28,$2b,$29,$2d,$2a,$2f

; --- 0x4c8e1 : a plane's turn : its wait (+25) ; else its script ; show : its sprites' turns, its speeds ---------------
en_plane_run:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d6				; show
	move.w	VM_LEVEL(a5),-(sp)
	move.l	VM_OBJ1(a5),-(sp)
	move.w	2(a0),d0
	move.w	4(a0),d1
	move.w	#$9a25,d2
	bsr	en_obj
	moveq	#0,d3				; held
	tst.w	$25(a2)
	beq	.h
	tst.b	VM_SKIPPING(a5)
	bne	.z
	tst.b	VM_SKIP(a5)
	bne	.z
	lea	$25(a2),a0
	bsr	en_waiting
	beq	.z
	moveq	#1,d3
	bra	.h
.z:	clr.w	$25(a2)
.h:	WW	d5,VM_OBJ1+2(a5)
	WW	d4,VM_OBJ1(a5)
	move.w	$23(a2),VM_LEVEL(a5)
	tst.w	d3
	bne	.s
	ARG	0,#1
	move.w	d4,d0
	addq.w	#6,d0
	ARG	1,d0
	ARG	2,d5
	ASK	$4d320,3
.s:	tst.b	d6
	beq	.e
	moveq	#0,d3
.l:	RW	$e(a2),d0
	cmp.w	d3,d0
	ble	.sp
	moveq	#$10,d0
	move.w	#EN_SPRITES,d1
	bsr	en_nth
	ARG	0,d0
	ARG	1,d1
	ASK	$4c9ee,2
	addq.w	#1,d3
	bra	.l
.sp:	lea	.spd(pc),a1
	bsr	en_speeds
.e:	move.l	(sp)+,VM_OBJ1(a5)
	move.w	(sp)+,VM_LEVEL(a5)
	movem.l	(sp)+,EN_REGS
	rts
.spd:	dc.b	$14,$17,$15,$19,$16,$1b

; --- 0x4c704 : a sequence played (its script once an image) ; show : its planes' turns and drawing, the image shown ----
en_sequence_run:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d6				; show
	move.w	2(a0),en_toff
	move.w	4(a0),en_tseg
	move.w	VM_LEVEL(a5),-(sp)
	move.l	VM_OBJ2(a5),-(sp)
	move.w	6(a0),d0
	move.w	8(a0),d1
	move.w	#$9a1c,d2
	bsr	en_obj
	move.w	$1d(a2),VM_LEVEL(a5)
	WW	d5,VM_OBJ2+2(a5)
	WW	d4,VM_OBJ2(a5)
	clr.b	$ce3e(a5)
	moveq	#0,d7				; started
.loop:	tst.w	d7
	bne	.wt
	move.w	en_toff,d0
	or.w	en_tseg,d0
	beq	.wt
	moveq	#1,d7				; its text set up
	ASK	$4c57b,0
	move.w	en_toff,d0
	ARG	0,d0
	move.w	en_tseg,d0
	ARG	1,d0
	RW	$ced2(a5),d0
	ARG	2,d0
	ARGDS	3
	ASK	$4c5b1,4
	ASK	$4af91,0
	tst.b	d0
	bne	.t
	ARG	0,#$9a20
	ARGDS	1
	RW	$ced2(a5),d0
	ARG	2,d0
	ASK	$15c76,3
.t:	move.w	ds_seg,d0
	WW	d0,$9510(a5)
	move.w	$ced2(a5),$950e(a5)
	move.b	#1,EN_TEXT_ON(a5)
.wt:	tst.b	VM_SKIP(a5)			; the next image's time
	bne	.go
	bsr	vm_pair
	RL	VM_NEXT_FRAME(a5),d1
	cmp.l	d1,d0
	blt	.wt
.go:	clr.w	$b2(a5)
	ARG	0,#2
	move.w	d4,d0
	add.w	#$f,d0
	ARG	1,d0
	ARG	2,d5
	ASK	$4d320,3
	move.b	d0,d3				; more
	WW	d5,VM_OBJ2+2(a5)
	WW	d4,VM_OBJ2(a5)
	tst.b	d6
	bne	.sh
	moveq	#0,d3
	bra	.nx
.sh:	tst.b	d3
	beq	.cl
	tst.w	1(a2)
	beq	.cl
	tst.b	$ce3e(a5)
	beq	.pl
.cl:	clr.b	$ce3e(a5)
	bra	.nx
.pl:	moveq	#0,d2				; its planes' turns, then their drawing
.p1:	RW	1(a2),d0
	cmp.w	d2,d0
	ble	.p2
	exg	d2,d3
	moveq	#3,d0
	move.w	#EN_PLANES,d1
	bsr	en_nth
	exg	d2,d3
	ARG	0,#1
	ARG	1,d0
	ARG	2,d1
	ASK	$4c8e1,3
	addq.w	#1,d2
	bra	.p1
.p2:	moveq	#0,d2
.p3:	RW	1(a2),d0
	cmp.w	d2,d0
	ble	.p4
	exg	d2,d3
	moveq	#3,d0
	move.w	#EN_PLANES,d1
	bsr	en_nth
	exg	d2,d3
	ARG	0,d0
	ARG	1,d1
	ASK	$4c470,2
	addq.w	#1,d2
	bra	.p3
.p4:	tst.b	VM_SKIP(a5)
	bne	.nx
	tst.b	VM_SKIPPING(a5)
	bne	.nx
	ARG	0,#1
	ARG	1,#$100
	ARG	2,#0
	ASK	$4b4aa,3
	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	$4b3ea,2
	ASK	$4c517,0
	tst.w	VM_RATE(a5)
	beq	.nx
	bsr	vm_pair
	RW	VM_RATE(a5),d1
	and.l	#$ffff,d1
	add.l	d1,d0
	WL	d0,VM_NEXT_FRAME(a5)
.nx:	tst.b	d3
	bne	.loop
	move.l	(sp)+,VM_OBJ2(a5)
	move.w	(sp)+,VM_LEVEL(a5)
	movem.l	(sp)+,EN_REGS
	rts

; --- 0x4b3ea : the window's image shown (palette, the window copied to the screen) -----------------------------------
en_image_show:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d4				; dst
	move.w	2(a0),d5			; src
	move.b	$93d6(a5),d0
	cmp.b	#$13,d0
	beq	.go
	cmp.b	#$d,d0
	bne	.r
.go:	tst.b	$9639(a5)			; (a recording of the images : a debug, not ported)
	bne	vm_bad
	tst.w	$b2(a5)
	bne	.e
	ARG	0,#1
	ARG	1,#$100
	ARG	2,#0
	ASK	$4b4aa,3
	ARG	0,d5
	ARG	1,d4
	ASK	VM_COPY,2
	ASK	$4b3ab,0
.e:	ARG	0,#$cee0
	ASK	$158b0,1
.r:	movem.l	(sp)+,EN_REGS
	rts

; --- 0x4c517 : the subtitle (950D) : CF0E's descriptor copied to the stack, its first line centred, the text drawn --------
en_text_window:
	movem.l	EN_REGS,-(sp)
	tst.b	EN_TEXT_ON(a5)
	beq	.r
	move.w	pc_sp,d4
	subq.w	#2,d4				; bp
	move.w	d4,d5
	sub.w	#$12,d5				; loc
	ARG	0,#$cf0e
	ARGDS	1
	ARG	2,d5
	ARGDS	3
	ASK	EN_MEMCPY,4
	RW	$cf18(a5),d2
	RW	$cf14(a5),d0
	sub.w	d0,d2
	addq.w	#1,d2				; h
	moveq	#0,d0
	move.w	d4,d0
	subq.w	#2,d0
	WW	d2,(a5,d0.l)
	RW	$a83a(a5),d3			; the font
	and.l	#$ffff,d3
	addq.l	#4,d3
	RW	(a5,d3.l),d0
	move.w	d2,d1
	sub.w	d0,d1
	ext.l	d1
	divs.w	#4,d1				; (towards 0)
	RW	$cf14(a5),d0
	add.w	d0,d1
	moveq	#0,d0
	move.w	d4,d0
	sub.w	#$c,d0
	WW	d1,(a5,d0.l)
	addq.l	#$b-4,d3
	moveq	#0,d0
	move.b	(a5,d3.l),d0
	ARG	0,#$cf0e
	ARG	1,d0
	ASK	$4c4ed,2
	ARG	0,#$cf5e
	ARG	1,d5
	ASK	VM_COPY,2
	clr.b	EN_TEXT_ON(a5)
.r:	movem.l	(sp)+,EN_REGS
	rts

	section	bss
en_toff:	ds.w	1
en_tseg:	ds.w	1
pc_sp:		ds.w	1			; the original's sp (near, DS) at a function's entry
	section	text

; --- the engine's helpers (2026-12-20 ; models : sceneeng.text_context ... kind_run) -------------------------------------

; 0x158b0 : (ctx) : the text context A83A = ctx -> d0.w
en_text_context:
	move.w	(a0),d0
	WW	d0,$a83a(a5)
	rts

; 0x4c4ed : (window, colour) : the window filled (DEEA) with the colour's byte (mode 0Dh : through the table 9409)
en_text_fill:
	movem.l	d2/a1,-(sp)
	moveq	#0,d2
	move.b	3(a0),d2
	cmp.b	#$d,$93d6(a5)
	bne	.f
	move.b	$9409(a5,d2.w),d2
.f:	ARG	0,(a0)
	ARG	1,d2
	ASK	$deea,2
	movem.l	(sp)+,d2/a1
	rts

; 0x4c57b : the context's window filled with its background (0x4c4ed), its x, y = the window's x0, y0
en_text_reset:
	movem.l	d2/a1-a2,-(sp)
	moveq	#0,d0
	RW	$a83a(a5),d0
	lea	(a5,d0.l),a1			; the context
	RW	(a1),d0
	ARG	0,d0
	moveq	#0,d0
	move.b	$b(a1),d0
	ARG	1,d0
	move.w	#2,sc_low			; (pushed with the caller's ah : its low byte only)
	ASK	$4c4ed,2
	moveq	#0,d0
	move.w	(a1),d0
	ror.w	#8,d0
	lea	(a5,d0.l),a2			; its window
	move.w	4(a2),2(a1)			; (little-endian words copied as they are)
	move.w	6(a2),4(a1)
	movem.l	(sp)+,d2/a1-a2
	rts

; 0x4c5b1 : (source off, seg, destination off, seg) : the string copied (100h bytes cleared first : 0x586d0) ; '@' : the number
; CEDA ; 85h, 86h, 89h : the strings 9658, 9640, 9670 ; 87h, 88h : the gameflow's numbers +6C, +6E (CF3A) ; 8Ah and above : a
; byte skipped. The source's offset incremented in its argument (the original's stack), itoa into the locals bp-16h.
en_text_expand:
	movem.l	d2-d7/a1-a4,-(sp)
	move.w	(a0),d4				; soff
	move.w	2(a0),d5			; sseg
	move.w	4(a0),d6			; doff
	move.w	6(a0),d7			; dseg
	move.w	d6,d0
	or.w	d7,d0
	beq	.r
	ARG	0,#0
	ARG	1,#$100
	ARG	2,d6
	ARG	3,d7
	ASK	$586d0,4
.loop:	move.w	d4,d0
	move.w	d5,d1
	bsr	vm_lin
	move.b	(a0),d2				; c
	addq.w	#1,d4
	moveq	#0,d0				; (its argument : sp + 4)
	move.w	pc_sp,d0
	addq.w	#4,d0
	WW	d4,(a5,d0.l)
	tst.b	d2
	beq	.r
	cmp.b	#$40,d2
	bne	.c
	RW	$ceda(a5),d0
	bsr	.itoa
	bra	.put
.c:	cmp.b	#$85,d2
	bhs	.code
	move.w	d6,d0				; a character
	move.w	d7,d1
	bsr	vm_lin
	move.b	d2,(a0)
	addq.w	#1,d6
	bra	.loop
.code:	cmp.b	#$89,d2
	bhi	.skip
	move.w	#$9658,d0
	cmp.b	#$85,d2
	beq	.str
	move.w	#$9640,d0
	cmp.b	#$86,d2
	beq	.str
	move.w	#$9670,d0
	cmp.b	#$89,d2
	beq	.str
	lea	VM_VARS(a5),a0			; 87h, 88h : the gameflow's numbers
	bsr	vm_far
	move.w	#$6c,d0
	cmp.b	#$87,d2
	beq	.v
	move.w	#$6e,d0
.v:	RW	(a0,d0.w),d0
	bsr	.itoa
	bra	.put
.str:	and.l	#$ffff,d0
	lea	(a5,d0.l),a3
.put:	moveq	#0,d3				; (0x58710 : copied with its 0 ; the destination : at the 0)
.p:	move.w	d6,d0
	add.w	d3,d0
	move.w	d7,d1
	bsr	vm_lin
	move.b	(a3,d3.w),(a0)
	beq	.pe
	addq.w	#1,d3
	bra	.p
.pe:	add.w	d3,d6
	bra	.loop
.skip:	addq.w	#1,d6
	bra	.loop
.r:	movem.l	(sp)+,d2-d7/a1-a4
	rts
; .itoa : d0.w (signed) -> its decimal digits at the locals bp-16h (the PC's stack, in DS) ; a3 = them
.itoa:	moveq	#0,d1
	move.w	pc_sp,d1
	sub.w	#2+$16,d1
	lea	(a5,d1.l),a3
	move.l	a3,a4
	ext.l	d0
	bpl	.i0
	move.b	#'-',(a4)+
	neg.l	d0
.i0:	lea	-8(sp),sp			; (the digits backwards)
	moveq	#0,d1
.i1:	divul.l	#10,d3:d0
	add.b	#'0',d3
	move.b	d3,(sp,d1.w)
	addq.w	#1,d1
	tst.l	d0
	bne	.i1
.i2:	subq.w	#1,d1
	move.b	(sp,d1.w),(a4)+
	tst.w	d1
	bne	.i2
	clr.b	(a4)
	lea	8(sp),sp
	rts

; 0x4b3ab : every sprite's drawn count (+2) 0 ; 93B1 0
en_shown_reset:
	movem.l	d2/a1,-(sp)
	lea	EN_SPRITES(a5),a0
	bsr	vm_far
	move.l	a0,a1
	moveq	#0,d2
.l:	move.l	(a1,d2.w*4),d0
	beq	.n
	lea	(a1,d2.w*4),a0
	bsr	vm_far
	clr.b	2(a0)
.n:	addq.w	#1,d2
	cmp.w	#$80,d2
	blo	.l
	clr.w	$93b1(a5)
	movem.l	(sp)+,d2/a1
	rts

; 0x4af91 : d0 = 1 if a voice is playing (one of the 8 far pointers CF3E not null)
en_voices_on:
	lea	$cf3e(a5),a0
	moveq	#8-1,d1
.l:	tst.l	(a0)+
	bne	.y
	dbra	d1,.l
	moveq	#0,d0
	rts
.y:	moveq	#1,d0
	rts

; 0x4b4aa : (free) : the resource at CF72 : a FORM "PAL " (0x50668) whose first chunk is CMAP of 256 x 3 bytes, else the
; fatal message 984B ; free (its byte) : the resource freed (0x50550)
en_palette_check:
	movem.l	d2-d3/a1-a2,-(sp)
	move.b	1(a0),d2			; free
	tst.l	$cf72(a5)
	beq	.r
	move.w	pc_sp,d3
	subq.w	#2,d3				; bp
	move.w	d3,d0
	subq.w	#4,d0
	ARG	0,d0
	ARG	1,#$cf72
	ASK	$50668,2
	cmp.w	#$204c,d1
	bne	.free
	cmp.w	#$4150,d0
	bne	.free
	lea	$cf72(a5),a0
	bsr	vm_far
	move.l	a0,a2
	RW	$cf72(a5),d0
	addq.w	#4,d0
	WW	d0,$cf72(a5)
	cmp.l	#'CMAP',(a2)
	bne	.bad
	lea	$cf72(a5),a0
	bsr	vm_far
	move.l	(a0),d1				; its size (big-endian)
	RW	$cf72(a5),d0
	addq.w	#4,d0
	WW	d0,$cf72(a5)
	moveq	#0,d0				; (0x505aa : reversed into the locals bp-8)
	move.w	d3,d0
	subq.w	#8,d0
	WL	d1,(a5,d0.l)
	divs.l	#3,d1
	cmp.l	#$100,d1
	beq	.free
.bad:	ARG	0,#$984b
	ASK	$4b381,1
.free:	tst.b	d2
	beq	.r
	ARG	0,#$cf72
	ARGDS	1
	ASK	$50550,2
.r:	movem.l	(sp)+,d2-d3/a1-a2
	rts

; 0x4ab30 : (a sprite : far) : the handler 0 of 93DC, the talking faces : the image of the mouth (+0E ; 0Bh : closed) by the next
; letter of the subtitle (9616:9614, from 9510:950E), its wait (+1C) by the tables 9514, 9594 times 9618 (the speed ; 0 while a
; voice plays : 738) ; the end of the text, or of the voice : CF86 0. CF86 0 : nobody talks.
en_mouth:
	movem.l	EN_REGS,-(sp)
	move.w	(a0),d0
	move.w	2(a0),d1
	bsr	vm_lin
	move.l	a0,a2				; the sprite
	move.b	$9618(a5),d4
	tst.w	$cf86(a5)
	beq	.notext
	tst.b	$93da(a5)
	bne	.stop
	tst.b	$93d7(a5)
	bne	.stop
	tst.w	$738(a5)
	bne	.voice
	tst.b	$9619(a5)			; (the voice is over)
	beq	.go
.stop:	WI	$b,$e(a2)
	bsr	.over
	bra	.r
.voice:	move.b	#1,$9619(a5)
	moveq	#0,d4
.go:	move.w	#$d132,d0
	bsr	sc_clockw
	WW	d0,$20(a2)
	move.w	#$d130,d0
	bsr	sc_clockw
	WW	d0,$1e(a2)
	tst.l	$9614(a5)
	bne	.t
	move.l	$950e(a5),$9614(a5)
.t:	bsr	.char
	tst.b	d0
	bpl	.p
	add.b	#$80,d0
	bra	.tab
.p:	cmp.b	#$20,d0
	bge	.letter
	tst.b	d0
	bne	.shut
	bsr	.over
	bra	.shut
.letter:
	cmp.b	#$54,d0				; "TH" (the original reads the same letter twice : never H ; as it is)
	beq	.tab
.tab:	moveq	#0,d1
	move.b	d0,d1
	move.l	#$9514,d0
	add.l	d1,d0
	move.b	(a5,d0.l),d2			; the image
	move.b	$80(a5,d0.l),d3			; the wait
	ext.w	d3
	cmp.b	#-1,d2
	beq	.shut
	ext.w	d2
	WW	d2,$e(a2)
	bra	.wait
.shut:	WI	$b,$e(a2)
	moveq	#2,d0
	moveq	#4,d1
	bsr	vm_rand
	move.w	d0,d3
.wait:	ext.w	d4
	muls.w	d4,d3
	WW	d3,$1c(a2)
	tst.l	$9614(a5)
	beq	.r
	lea	$9614(a5),a0
	bsr	vm_far
	tst.b	(a0)
	beq	.r
	RW	$9614(a5),d0
	addq.w	#1,d0
	WW	d0,$9614(a5)
.r:	movem.l	(sp)+,EN_REGS
	moveq	#0,d0
	rts
.notext:
	clr.l	$9614(a5)
	bra	.r
.over:	clr.w	$cf86(a5)
	clr.b	$9619(a5)
	clr.l	$9614(a5)
	rts
.char:	lea	$9614(a5),a0
	bsr	vm_far
	moveq	#0,d0
	move.b	(a0),d0
	bra	sl_toupper

; 0x4cad4 : (already, off, seg) : already 0 : the sprite's kind handler (the far pointer 93DC + 4 x its byte +3) called (off,
; seg) -> d0.w its result ; else already
en_kind_run:
	move.w	(a0),d0
	bne	.r
	ARG	0,2(a0)
	ARG	1,4(a0)
	ASK	$93dc,2
.r:	rts
