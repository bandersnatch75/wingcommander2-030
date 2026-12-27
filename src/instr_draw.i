; instr_draw.i - instruments of the cockpit of Wing Commander II drawn in the hidden screen, 16-bit true colour (model :
; tools-py/wc/instruments.py, "drawing" ; docs/analysis.md "Instruments"). Drawn in each image from the state ; the screens, the
; lights, the radar : only what has changed on the screen being drawn (its record, slot : tiles.i). Front view only.
;   sight_draw : over the objects, before the cockpit ; instr_draw : after the cockpit.
; After instr.i, scale.i ; the program gives target, view, payload (fly.i : P_FONT, P_CLASSES, INS_GAUGES, INS_CROSS) and
; object_image. a5 = state ; each entry point destroys d0-d7/a0-a4/a6.

D_LIGHT_X	equ	$0768		; words per light ; -99 : none
D_LIGHT_Y	equ	$0776
D_LIGHT_OFF	equ	$0784		; bytes : pictures
D_LIGHT_ON	equ	$078B
D_GAUGES	equ	$0792		; 8 words per gauge : kind, x, y, x1, y1, length, pictures before and after the limit
D_FIELDS	equ	$B346		; 4 words per field : text descriptor, x, y, last x
D_SCREEN	equ	$B470		; x0, y0, x1, y1 ; the first screen (ships with two) : D_WSCREEN (instr.i)
D_OUTLINE	equ	$0750		; place of the outline of the ship on it : x, y
D_MARGIN	equ	$7AD8		; parts of the picture of the target : front, rear, two sides
D_NAMES		equ	$6EA0
D_SIGHT_X	equ	$0B1A
D_SIGHT_Y	equ	$0B1C
NONE		equ	-99
IN_KEYS		equ	12
IN_W		equ	74		; the screens kept : 74 pixels wide in all the cockpits (an even number of longs), IN_H lines
IN_H		equ	72		;  at most (mission 032's PCSHIP.V01 : 67)

; Target of the sight : the one of the state before instr_logic (the original draws the sight first).
sight_target:
	move.b	I_TARGET(a5),d0
	ext.w	d0
	move.w	d0,in_aim
	move.w	I_LOCKED(a5),in_aim_l
	tst.w	G_LOCK(a5)		; the box blinks once the missile is locked
	sne	in_aim_box
	bne.s	.f
	cmp.b	#1,G_BLINK(a5)
	seq	in_aim_box
.f:	move.w	#-1,in_talker		; the ship that talks, while a line or a talk is on (0xc221)
	tst.w	RD_TIME(a5)
	beq.s	.t
	move.w	RD_TALKER(a5),d0
	cmp.w	#-1,d0
	beq.s	.t
	and.w	#$ff,d0
	move.w	d0,in_talker
.t:	rts

; --- primitives ---------------------------------------------------------------------------------------
; d0.w = set, d1.w = number -> a0 = picture (prepared format of scale.i) ; keeps d2-d7
in_image:
	move.l	pp_base,a0
	SET_CHECK
	move.l	([pp_tab+P_SETS],d0.w*4),d0
	lea	(a0,d0.l),a1
	add.l	4(a1,d1.w*4),a0
	rts

; a0 = picture, d2.w = x, d3.w = y : drawn as it is, limited to in_clip. Destroys d0, d4-d7, a0-a4.
in_picture:
	addq.l	#8,a0
	move.l	pp_tab+P_PAL16,a3
	lea	in_clip,a4
.s:	move.w	(a0)+,d4
	beq.s	.f
	move.w	(a0)+,d5
	move.w	(a0)+,d6
	move.l	a0,a1
	move.w	d4,d0
	addq.w	#1,d0
	and.w	#-2,d0
	add.w	d0,a0
	add.w	d3,d6			; line
	cmp.w	2(a4),d6
	blt.s	.s
	cmp.w	6(a4),d6
	bgt.s	.f			; (lines in order)
	add.w	d2,d5			; x from d5 to d7
	move.w	d5,d7
	add.w	d4,d7
	subq.w	#1,d7
	cmp.w	4(a4),d7
	ble.s	.r
	move.w	4(a4),d7
.r:	move.w	(a4),d0
	sub.w	d5,d0
	ble.s	.l
	add.w	d0,a1
	add.w	d0,d5
.l:	sub.w	d5,d7
	bmi.s	.s
	mulu.w	#LINE,d6
	move.l	target,a2
	add.l	d6,a2
	lea	(a2,d5.w*PX),a2
	moveq	#0,d0
.p:	move.b	(a1)+,d0
	PXC	a3,d0,(a2)+
	dbra	d7,.p
	bra.s	.s
.f:	rts

; Clipping : the whole screen
in_whole:
	lea	in_clip,a0
	clr.l	(a0)+
	move.l	#319<<16|199,(a0)
	rts

; d0-d3.w = x0, y0, x1, y1 (included, any order), d4.w = RGB565 : filled, limited to in_clip. Destroys d0-d3, a0-a2.
in_rect:
	cmp.w	d2,d0
	ble.s	.a
	exg	d0,d2
.a:	cmp.w	d3,d1
	ble.s	.b
	exg	d1,d3
.b:	lea	in_clip,a0
	cmp.w	(a0),d0
	bge.s	.c
	move.w	(a0),d0
.c:	cmp.w	2(a0),d1
	bge.s	.d
	move.w	2(a0),d1
.d:	cmp.w	4(a0),d2
	ble.s	.e
	move.w	4(a0),d2
.e:	cmp.w	6(a0),d3
	ble.s	.g
	move.w	6(a0),d3
.g:	sub.w	d0,d2
	bmi.s	.f
	sub.w	d1,d3
	bmi.s	.f
	mulu.w	#LINE,d1
	move.l	target,a1
	add.l	d1,a1
	lea	(a1,d0.w*PX),a1
.y:	move.l	a1,a2
	move.w	d2,d0
.x:	PXW	d4,(a2)+
	dbra	d0,.x
	lea	LINE(a1),a1
	dbra	d3,.y
.f:	rts

; d0-d3.w = x0, y0, x1, y1 : the cockpit itself again.
in_restore:
	sub.w	d0,d2
	sub.w	d1,d3
	move.w	d1,d4
	mulu.w	#LINE,d1
	move.l	target,a1
	add.l	d1,a1
	lea	(a1,d0.w*PX),a1
	mulu.w	#320,d4
	move.l	pp_base,a0
	move.l	view,a2
	add.l	VW_COCKPIT(a2),a0
	add.l	d4,a0
	add.w	d0,a0
	move.l	pp_tab+P_PAL16,a3
	moveq	#0,d1
.y:	move.l	a0,a2
	move.l	a1,a4
	move.w	d2,d0
.x:	move.b	(a2)+,d1
	PXC	a3,d1,(a4)+
	dbra	d0,.x
	lea	320(a0),a0
	lea	LINE(a1),a1
	dbra	d3,.y
	rts

; The cockpit itself again where the picture a0 at d2, d3 has pixels (its box may go over other instruments). Destroys d0-d7, a0-a4, a6.
in_unpicture:
	lea	8(a0),a6
	move.w	d2,d5
	move.w	d3,d6
.s:	move.w	(a6)+,d7
	beq.s	.f
	movem.w	(a6)+,d0-d1
	add.w	d5,d0
	add.w	d6,d1
	move.w	d0,d2
	add.w	d7,d2
	subq.w	#1,d2
	move.w	d1,d3
	addq.w	#1,d7
	and.w	#-2,d7
	add.w	d7,a6
	bsr.s	in_restore
	bra.s	.s
.f:	rts

; Colour number d0.b -> d0.w = RGB565
in_colour:
	and.w	#$ff,d0
	move.w	([pp_tab+P_PAL16],d0.w*2),d0
	rts

; a0 = characters (0 : end) from in_tx, in_ty in the area in_area, colour in_ink (0x15928) ; -> in_tx, in_ty ; a0 after.
; P_FONT : height (word), 256 widths (bytes), 256 offsets (words), glyphs : a byte per pixel, 0 nothing, 1 ink, 2 black.
in_text:
	move.l	pp_tab+P_FONT,a3
	lea	in_area,a4
	move.w	in_tx,d2
	move.w	in_ty,d3
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	beq	.end
	cmp.w	#10,d0
	bne.s	.g
	move.w	(a4),d2
	add.w	(a3),d3
	bra.s	.c
.g:	moveq	#0,d4
	move.b	2(a3,d0.w),d4		; width
	move.w	d2,d5
	add.w	d4,d5
	subq.w	#1,d5
	cmp.w	4(a4),d5
	ble.s	.in
	move.w	(a4),d2
	add.w	(a3),d3
.in:	move.w	d3,d5
	add.w	(a3),d5
	cmp.w	6(a4),d5
	bgt.s	.n
	move.w	258(a3,d0.w*2),d0
	lea	(a3,d0.w),a1
	move.w	d3,d5
	mulu.w	#LINE,d5
	move.l	target,a2
	add.l	d5,a2
	lea	(a2,d2.w*PX),a2
	move.w	in_ink,d1
	move.w	#LINE,d5
	sub.w	d4,d5
	ifeq	PX-2
	sub.w	d4,d5			; to the next line
	endc
	move.w	(a3),d6
	subq.w	#1,d6
.y:	move.w	d4,d7
	subq.w	#1,d7
	bmi.s	.n
.x:	move.b	(a1)+,d0
	beq.s	.t
	subq.b	#1,d0
	bne.s	.bk
	PXW	d1,(a2)+
	dbra	d7,.x
	bra.s	.l
.bk:	PXZ	(a2)+
	dbra	d7,.x
	bra.s	.l
.t:	tst.b	in_opaque		; (the field of a screen : its characters on black)
	beq.s	.t0
	PXZ	(a2)+
	dbra	d7,.x
	bra.s	.l
.t0:	addq.l	#PX,a2
	dbra	d7,.x
.l:	add.w	d5,a2
	dbra	d6,.y
.n:	add.w	d4,d2
	bra	.c
.end:	move.w	d2,in_tx
	move.w	d3,in_ty
	rts

; String of the state at offset d0.w
in_string:
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
	bra	in_text

; d0.w = number, d1.w = offset of the text after it
in_number:
	lea	in_buffer,a0
	move.w	d1,-(sp)
	move.l	a0,-(sp)
	bsr	in_long
	clr.b	(a0)
	move.l	(sp)+,a0
	bsr	in_text
	move.w	(sp)+,d0
	beq.s	.f
	bra	in_string
.f:	rts
; d0.l (not negative) -> decimal at (a0)+
in_long:
	cmp.l	#65536,d0
	blo	utoa
	divul.l	#10000,d1:d0		; (below 655,360,000)
	move.w	d1,-(sp)
	bsr	utoa
	moveq	#0,d0
	move.w	(sp)+,d0
	moveq	#4-1,d2
	lea	.p(pc),a1
.d:	divu.w	(a1)+,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	clr.w	d0
	swap	d0
	dbra	d2,.d
	rts
.p:	dc.w	1000,100,10,1

; --- sight --------------------------------------------------------------------------------------------
; Lead sight, brackets around the ship that talks, box around the target (corners ; a whole frame when kept), symbol of the lock,
; sight (0xc144), in the windows.
sight_draw:
	tst.w	G_VIEW(a5)
	bne	.f
	lea	in_clip,a0
	lea	scl_clip,a1
	move.l	(a1)+,(a0)+
	move.l	(a1)+,(a0)+
	tst.b	G_ITTS(a5)
	beq.s	.talk
	move.w	G_LEAD_X(a5),d2
	cmp.w	#NO_LEAD,d2
	beq.s	.talk
	cmp.w	#HIDDEN,d2
	beq.s	.talk
	moveq	#INS_CROSS,d0
	moveq	#5,d1
	bsr	in_image
	move.w	G_LEAD_Y(a5),d3
	bsr	sight_picture
.talk:	move.w	in_talker,d4		; white brackets around the ship that talks
	bmi.s	.box
	move.b	CO_NAV(a5),d0
	and.w	#$ff,d0
	moveq	#2,d1
	moveq	#0,d2
	bsr	sight_box
.box:	tst.b	in_aim_box
	beq.s	.sight
	move.w	in_aim,d4
	bmi.s	.sight
	moveq	#-1,d0
	moveq	#1,d1
	move.w	in_aim_l,d2
	bsr	sight_box
	beq.s	.sight
	move.w	G_SYMBOL_X(a5),d2
	cmp.w	#HIDDEN,d2
	beq.s	.sight
	moveq	#INS_CROSS,d0
	moveq	#1,d1
	bsr	in_image
	move.w	G_SYMBOL_Y(a5),d3
	bsr	sight_picture
.sight:	moveq	#INS_CROSS,d0
	moveq	#0,d1
	tst.w	G_ALIGNED(a5)		; the lead sight on the sight : another one
	beq.s	.s0
	moveq	#4,d1
.s0:	bsr	in_image
	move.w	D_SIGHT_X(a5),d2
	tst.w	G_ALIGNED(a5)
	beq.s	.s1
	addq.w	#1,d2
.s1:	move.w	D_SIGHT_Y(a5),d3
	bra	sight_picture
.f:	rts

; d4.w = object, d0.w = colour number (-1 : by its side), d1.w = margin, d2.w = the whole frame (not 0) : the corners around its
; drawing (0xb7c0), their tiles marked. Z = 1 : not drawn. Destroys d0-d7, a0-a4.
sight_box:
	movem.w	d0-d2,sb_args
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d4.w*2)
	beq	.no
	move.w	d4,sb_object
	bsr	object_image		; a0 = image, place, scale
	beq	.no
	bsr	in_box
	beq	.no
	move.w	sb_object,d4
	move.w	sb_args,d0
	bpl.s	.c
	lea	CO_UNKNOWN(a5),a0
	tst.w	O_KNOWN(a5,d4.w*2)
	beq.s	.k
	lea	CO_OWN(a5),a0
	tst.w	O_SIDE(a5,d4.w*2)
	beq.s	.k
	lea	CO_ENEMY(a5),a0
.k:	move.b	(a0),d0
.c:	bsr	in_colour
	move.w	d0,d4
	lea	in_b,a3
	move.w	sb_args+2,d0
	sub.w	d0,(a3)
	sub.w	d0,2(a3)
	add.w	d0,4(a3)
	add.w	d0,6(a3)
	move.w	4(a3),d5		; lengths of the lines
	sub.w	(a3),d5
	move.w	6(a3),d6
	sub.w	2(a3),d6
	tst.w	sb_args+4
	bne.s	.l
	ext.l	d5
	divs.w	#6,d5
	addq.w	#1,d5
	ext.l	d6
	divs.w	#6,d6
	addq.w	#1,d6
.l:	move.w	2(a3),d7		; lines at the top, at the bottom
	bsr.s	.h
	move.w	6(a3),d7
	bsr.s	.h
	move.w	(a3),d7
	bsr.s	.v
	move.w	4(a3),d7
	bsr.s	.v
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts
.h:	move.w	(a3),d0
	move.w	d0,d2
	add.w	d5,d2
	bsr.s	.hh
	move.w	4(a3),d0
	move.w	d0,d2
	sub.w	d5,d2
.hh:	move.w	d7,d1
	move.w	d7,d3
	bra.s	.line
.v:	move.w	2(a3),d1
	move.w	d1,d3
	add.w	d6,d3
	bsr.s	.vv
	move.w	6(a3),d1
	move.w	d1,d3
	sub.w	d6,d3
.vv:	move.w	d7,d0
	move.w	d7,d2
.line:	movem.w	d0-d4,-(sp)
	cmp.w	d2,d0
	ble.s	.l1
	exg	d0,d2
.l1:	cmp.w	d3,d1
	ble.s	.l2
	exg	d1,d3
.l2:	bsr	tl_mark
	movem.w	(sp)+,d0-d4
	bra	in_rect

; Picture a0 at d2, d3 in the windows (in_clip), its tiles marked. Destroys d0, d1, d4-d7, a0-a4.
sight_picture:
	add.w	$b1e(a5),d2		; (the driver draws in the view's window : B1E, B20 its left, top)
	add.w	$b20(a5),d3
	movem.w	d2-d3,-(sp)
	move.l	a0,-(sp)
	move.w	d2,d0
	move.w	d3,d1
	sub.w	2(a0),d0		; left, top, right, bottom
	sub.w	4(a0),d1
	add.w	(a0),d2
	add.w	6(a0),d3
	bsr	tl_mark
	move.l	(sp)+,a0
	movem.w	(sp)+,d2-d3
	bra	in_picture

; Bounds of the object of scl_* (a0 = image) as the driver gives them (0x708 of SUPERTM.DRV) -> in_b (x0, y0, x1, y1) ;
; Z = 1 : outside the windows.
in_box:
	move.w	scl_angle,d0
	move.w	scl_flags,d1
	and.w	#$30,d1
	cmp.w	#180,d0
	blt.s	.h
	sub.w	#180,d0
	eor.w	#$30,d1
.h:	tst.w	d0
	beq.s	.zero
	cmp.w	#90,d0
	beq.s	.ninety
	move.w	#1,scl_single		; turned : the preparation of the drawing
	clr.w	scl_nboite
	move.l	a5,-(sp)
	bsr	scl_draw
	move.l	(sp)+,a5
	clr.w	scl_single
	move.l	scl_raw,in_b
	move.l	scl_raw+4,in_b+4
	tst.w	scl_nboite
	rts
; extents d2 (x), d3 (y), lengths d4, d5, from the header of the image : right, left, top, bottom
.zero:	movem.w	(a0),d4-d7
	move.w	d5,d2			; left, or right (mirror)
	btst	#4,d1
	beq.s	.z1
	move.w	d4,d2
.z1:	move.w	d6,d3
	btst	#5,d1
	beq.s	.z2
	move.w	d7,d3
.z2:	add.w	d5,d4
	addq.w	#1,d4
	move.w	d6,d5
	add.w	d7,d5
	addq.w	#1,d5
	moveq	#0,d7			; (fractions inverted)
	bra.s	.go
.ninety:
	movem.w	(a0),d4-d7
	move.w	d7,d2			; bottom, or top
	btst	#4,d1
	beq.s	.n1
	move.w	d6,d2
.n1:	move.w	d5,d3			; left, or right
	btst	#5,d1
	beq.s	.n2
	move.w	d4,d3
.n2:	add.w	d4,d5
	addq.w	#1,d5
	move.w	d6,d4
	add.w	d7,d4
	addq.w	#1,d4
	moveq	#0,d7
	cmp.w	#$100,scl_s
	blo.s	.go
	addq.w	#1,d2
	moveq	#1,d7
.go:	lea	in_b,a1
	move.w	scl_x,d0
	bsr.s	.axis
	addq.l	#2,a1
	move.w	scl_y,d0
	move.w	d3,d2
	move.w	d5,d4
	bsr.s	.axis
	lea	in_b,a1
	lea	scl_clip,a0
	move.w	(a1),d0
	cmp.w	4(a0),d0
	bgt.s	.out
	move.w	2(a1),d0
	cmp.w	6(a0),d0
	bgt.s	.out
	move.w	4(a1),d0
	cmp.w	(a0),d0
	blt.s	.out
	move.w	6(a1),d0
	cmp.w	2(a0),d0
	blt.s	.out
	moveq	#1,d0
	rts
.out:	moveq	#0,d0
	rts
; d0 = place, d2 = extent, d4 = length, d7 = 1 : fraction not inverted -> (a1), 4(a1) = bounds. Keeps d3, d5, d7.
.axis:	move.w	scl_s,d6
	cmp.w	#$100,d6
	bhs.s	.big
	and.w	#$ff,d2			; (reduction : products of bytes)
	and.w	#$ff,d4
	mulu.w	d6,d2
	move.l	d2,d1
	lsr.l	#8,d1
	sub.w	d1,d0
	neg.l	d2
	and.l	#$ff,d2
	mulu.w	d6,d4
	add.l	d2,d4
	lsr.l	#8,d4
	and.w	#$ff,d4
	addq.w	#1,d4
	bra.s	.put
.big:	mulu.w	d6,d2
	move.l	d2,d1
	lsr.l	#8,d1
	sub.w	d1,d0
	tst.w	d7
	bne.s	.b1
	neg.l	d2
.b1:	and.l	#$ff,d2
	mulu.w	d6,d4
	add.l	d2,d4
	lsr.l	#8,d4
	subq.w	#1,d4
.put:	move.w	d0,(a1)
	add.w	d4,d0
	move.w	d0,4(a1)
	rts

; --- panel --------------------------------------------------------------------------------------------
instr_draw:
	tst.w	G_VIEW(a5)
	bne.s	.f
	bsr	in_whole
	bsr	draw_gauges
	bsr	in_whole
	bsr	draw_radar
	bsr	draw_speeds
	bsr	draw_hand
	bsr	draw_shields
	bsr	draw_lights
	btst	#0,pp_flags+1		; (a weapons screen with its outline ?)
	beq.s	.nowp
	bsr	draw_weapons
	bsr	in_whole
.nowp:
	moveq	#0,d7			; the message of the weapons screen (radio_draw.i)
	bsr	rd_draw_field
	bsr	draw_screen
	bsr	in_whole
	moveq	#1,d7			; the one of the centre screen
	bra	rd_draw_field
.f:	rts

; Gauges (0x9649, 0x9723) : percentages, then 0x8e4c.
draw_gauges:
	bsr	own_class
	move.l	O_FUEL(a5),d0
	move.l	CLASSES+$22(a5),d1
	bsr	per_long
	moveq	#0,d7
	move.l	a4,-(sp)
	bsr.s	.gauge
	move.w	O_ENERGY(a5),d0
	moveq	#1,d7
	bsr.s	.gauge
	move.l	(sp)+,a4
	lea	.list(pc),a3
	moveq	#2,d7
.l:	move.w	(a3)+,d0
	beq.s	.f
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
	move.w	(a3)+,d0
	lea	(a4,d0.w),a1
	bsr	per_word
	movem.l	d7/a3-a4,-(sp)
	bsr.s	.gauge
	movem.l	(sp)+,d7/a3-a4
	addq.w	#1,d7
	bra.s	.l
.f:	rts
.list:	dc.w	O_ARMOUR,$e3,O_ARMOUR+2,$e5,O_ARMOUR+4,$e9,O_ARMOUR+6,$e7,O_SHIELD,$df,O_SHIELD+2,$e1,0
; gauge d7.w at d0.w %
.gauge:	move.w	d7,d1
	lsl.w	#4,d1
	lea	D_GAUGES(a5,d1.w),a0
	cmp.w	#NONE,2(a0)
	beq.s	.f
	muls.w	10(a0),d0
	divs.w	#100,d0
	tst.w	fl_bare			; (a bare Falcon : drawn only when it changed on this screen, not under the windows' lines :
	beq.s	.draw			;  the cockpit's tiles put back there)
	move.l	view,a1
	move.w	4(a0),d1			; (its top line)
	cmp.w	VW_LINES(a1),d1
	blt.s	.draw
	move.l	slot,a1
	lea	SL_GAUGES(a1,d7.w*2),a1
	move.w	d0,d1
	or.w	#$8000,d1		; (0 : never drawn on it)
	cmp.w	(a1),d1
	beq	.f
	move.w	d1,(a1)
.draw:	movem.w	(a0),d1-d5		; kind, x, y, x1, y1
	move.w	12(a0),d6		; pictures before, after the limit
	move.w	14(a0),d7
	btst	#0,d1
	beq.s	.up
	exg	d6,d7			; (the other way)
	neg.w	d0
	add.w	10(a0),d0
.up:	lea	in_clip,a1
	lea	in_clip2,a2
	move.w	d2,(a1)
	move.w	d3,2(a1)
	move.w	d4,4(a1)
	move.w	d5,6(a1)
	move.l	(a1),(a2)
	move.l	4(a1),4(a2)
	subq.w	#2,d1
	bpl.s	.hor
	sub.w	d0,6(a1)		; kinds 0, 1 : from the bottom
	move.w	6(a1),2(a2)
	addq.w	#1,2(a2)
	bra.s	.two
.hor:	sub.w	d0,4(a1)		; 2, 3 : from the right
	move.w	4(a1),(a2)
	addq.w	#1,(a2)
.two:	movem.w	d2/d3/d7,-(sp)
	move.w	d6,d1
	bsr.s	.one
	movem.w	(sp),d2/d3/d7
	move.l	in_clip2,in_clip
	move.l	in_clip2+4,in_clip+4
	move.w	d7,d1
	bsr.s	.one
	addq.l	#6,sp
	rts
.one:	moveq	#INS_GAUGES,d0
	bsr	in_image
	bra	in_picture

; Lights (0x957d) : the original draws a light's picture (on or off) when its state differs from the one it drew last (B184 : 0 when
; the cockpit is drawn) : a light never lit shows the cockpit as it is (in PCSHIP.V01, mission 032's, the pictures "off" are not the
; cockpit's colours). Here : lt_last, per light, set once it has been lit ; then its picture each image (under the windows' lines the
; cockpit is put back each image).
draw_lights:
	moveq	#0,d7
	lea	lt_last,a3
.l:	move.w	D_LIGHT_X(a5,d7.w*2),d2
	cmp.w	#NONE,d2
	beq.s	.n
	move.w	D_LIGHT_Y(a5,d7.w*2),d3
	move.b	I_LIGHTS(a5,d7.w),d5
	bne.s	.k
	tst.b	(a3,d7.w)
	beq.s	.n			; never lit : the cockpit as it is
.k:	st	(a3,d7.w)
.c:	moveq	#0,d1
	move.b	D_LIGHT_ON(a5,d7.w),d1
	tst.b	d5
	bne.s	.i
	move.b	D_LIGHT_OFF(a5,d7.w),d1
.i:	moveq	#INS_GAUGES,d0
	bsr	in_image
	cmp.l	(a1),d1			; (PCSHIP.V03 : light 1 out is picture 27 of 27 : nothing)
	bhs.s	.n
	movem.l	d7/a3,-(sp)
	bsr	in_picture
	movem.l	(sp)+,d7/a3
.n:	addq.w	#1,d7
	cmp.w	#7,d7
	blo	.l
	rts

	section	bss
lt_last:	ds.b	8
	section	text

; The pilot's hand on the stick (the original with expanded memory : 0xcb3f after 0x9b02 ; model tools-py/wc/hand.py) : its picture
; from the stick (0xca5a) ; when it is not the one this screen shows : the box (83E-844, the cockpit file's block 13 : PC words) = the
; cockpit's picture, then the hand (set HAND_SET, the picture at the hot spot 846, 848) and the arm (picture 17 at hand_arm's place),
; both limited to the box.
draw_hand:
	move.w	STICK_Y(a5),d0		; si = yaw / 2, di = pitch / 2 (towards 0)
	bpl.s	.y
	addq.w	#1,d0
.y:	asr.w	#1,d0
	move.w	STICK_P(a5),d1
	bpl.s	.p
	addq.w	#1,d1
.p:	asr.w	#1,d1
	tst.w	d0
	ble.s	.a
	addq.w	#8,d0			; si > 0 : min(si + 8, 12)
	moveq	#12,d2
	bra.s	.m
.a:	bge.s	.b
	neg.w	d0			; si < 0 : min(4 - si, 8)
	addq.w	#4,d0
	moveq	#8,d2
	bra.s	.m
.b:	move.w	d1,d0
	ble.s	.c
	add.w	#12,d0			; di > 0 : min(di + 12, 16)
	moveq	#16,d2
	bra.s	.m
.c:	neg.w	d0			; di < 0 : min(-di, 4) ; 0
	moveq	#4,d2
.m:	cmp.w	d2,d0
	ble.s	.k
	move.w	d2,d0
.k:	move.l	slot,a1
	addq.w	#1,d0
	cmp.w	SL_HAND(a1),d0
	beq	.f
	move.w	d0,SL_HAND(a1)
	subq.w	#1,d0
	move.w	d0,hand_pic
	move.l	in_clip,-(sp)
	move.l	in_clip+4,-(sp)
	lea	$83e(a5),a0		; the box (PC words)
	lea	in_clip,a1
	moveq	#4-1,d1
.bx:	move.w	(a0)+,d0
	ror.w	#8,d0
	move.w	d0,(a1)+
	dbra	d1,.bx
	moveq	#0,d7			; (the screens' parts in the box kept : 0xd2f7 keeps them in the hand's background)
	bsr	hand_screens
	movem.w	in_clip,d0-d3
	bsr	in_restore
	move.w	hand_pic,d1
	moveq	#HAND_SET,d0
	bsr	in_image
	bsr.s	.hot
	bsr	in_picture
	move.w	hand_pic,d1
	lea	hand_arm(pc,d1.w*2),a0
	move.b	(a0)+,d4
	move.b	(a0),d5
	moveq	#17,d1
	moveq	#HAND_SET,d0
	bsr	in_image
	bsr.s	.hot
	ext.w	d4
	ext.w	d5
	add.w	d4,d2
	add.w	d5,d3
	bsr	in_picture
	moveq	#1,d7
	bsr	hand_screens
	move.l	(sp)+,in_clip+4
	move.l	(sp)+,in_clip
.f:	rts
.hot:	move.w	$846(a5),d2		; the hot spot (PC words)
	ror.w	#8,d2
	move.w	$848(a5),d3
	ror.w	#8,d3
	rts

; The parts of the two screens (D_WSCREEN, D_SCREEN) inside the box in_clip : d7 = 0 copied into hand_buf, 1 put back.
hand_screens:
	lea	hand_buf,a3
	lea	D_WSCREEN(a5),a2
	bsr.s	.one
	lea	D_SCREEN(a5),a2
.one:	movem.w	(a2),d0-d3
	lea	in_clip,a0
	cmp.w	(a0),d0
	bge.s	.a
	move.w	(a0),d0
.a:	cmp.w	2(a0),d1
	bge.s	.b
	move.w	2(a0),d1
.b:	cmp.w	4(a0),d2
	ble.s	.c
	move.w	4(a0),d2
.c:	cmp.w	6(a0),d3
	ble.s	.d
	move.w	6(a0),d3
.d:	sub.w	d0,d2			; width - 1
	bmi.s	.f
	sub.w	d1,d3
	bmi.s	.f
	addq.w	#1,d2
	mulu.w	#PX,d2			; bytes a line
	subq.w	#1,d2
	mulu.w	#LINE,d1
	move.l	target,a1
	add.l	d1,a1
	lea	(a1,d0.w*PX),a1
.y:	move.l	a1,a0
	move.w	d2,d0
	tst.w	d7
	bne.s	.p
.s:	move.b	(a0)+,(a3)+
	dbra	d0,.s
	bra.s	.n
.p:	move.b	(a3)+,(a0)+
	dbra	d0,.p
.n:	lea	LINE(a1),a1
	dbra	d3,.y
.f:	rts

; 089D : the arm's place from the hand's hot spot, per picture (x, y ; WC2.EXE's data segment)
hand_arm:	dc.b	6,-3, 7,2, 7,9, 7,12, 8,13, 0,-1, -1,-1, -4,-1, -6,-1, 6,0, 8,0, 10,0, 13,3, 8,-7, 6,-9, 5,-11, 5,-14
	even

; Numbers of the speeds (0x9b02) : wanted, then real.
draw_speeds:
	move.l	#0,in_area
	move.l	#319<<16|199,in_area+4
	move.l	O_SETPOINT(a5),d0
	asr.l	#8,d0
	mulu.w	#10,d0
	moveq	#2,d7
	bsr.s	.field
	lea	O_SPEED(a5),a0
	bsr	flight_length
	move.l	#$a00,d1
	bsr	flight_fmul
	asr.l	#8,d0
	moveq	#3,d7
.field:	move.w	d0,-(sp)
	lea	D_FIELDS(a5,d7.w*8),a0
	move.w	(a0)+,d0
	and.l	#$ffff,d0
	move.b	10(a5,d0.l),d0
	bsr	in_colour
	move.w	d0,in_ink
	move.w	(a0)+,d0
	move.w	(a0),d1
	move.w	d0,in_tx
	move.w	d1,in_ty
	move.w	d0,d2
	add.w	#24,d2
	move.w	d1,d3
	addq.w	#5,d3
	bsr	in_restore
	moveq	#0,d0
	move.w	(sp)+,d0
	moveq	#0,d1
	bra	in_number

; Numbers of the shields (end of 0x9723), if the cockpit has them ; black up to the widest number of two digits : the original
; leaves it there behind a number wider than the present one.
draw_shields:
	moveq	#4,d7
	bsr.s	.one
	moveq	#5,d7
.one:	lea	D_FIELDS(a5,d7.w*8),a0
	movem.w	(a0),d4-d6
	cmp.w	#NONE,d5
	beq.s	.f
	move.w	d5,in_tx
	move.w	d6,in_ty
	move.w	d5,d0
	move.w	d6,d1
	move.w	d5,d2
	add.w	#FONT_TWO,d2
	move.w	d6,d3
	add.w	([pp_tab+P_FONT]),d3
	subq.w	#1,d3
	and.l	#$ffff,d4
	move.b	10(a5,d4.l),d0
	move.w	d4,-(sp)
	bsr	in_colour
	move.w	d0,in_ink
	move.w	(sp)+,d4
	move.w	d5,d0
	moveq	#0,d4
	bsr	in_rect
	moveq	#0,d0
	move.w	O_SHIELD-8(a5,d7.w*2),d0
	cmp.w	#$33,O_W641E(a5)
	bne.s	.n
	divu.w	#10,d0
	and.l	#$ffff,d0
.n:	moveq	#0,d1
	bra	in_number
.f:	rts

; Lights of the hits around the radar (colours F9 to FE of the original) : their red.
draw_hits:
	ifeq	PX-1			; (8 bits : the cockpit's pixels are these colours F9 to FE ; their red in the palette, tt8.i)
	lea	G_LIGHTS(a5),a1
	lea	tt8_hits,a0
	moveq	#6-1,d6
.h:	moveq	#0,d2
	move.w	(a1),d2
	addq.l	#6,a1
	ror.l	#6,d2			; (RRRRRRxx in the high byte ; 0 : the cockpit's colour)
	move.l	d2,(a0)+
	dbra	d6,.h
	rts
	endc
	move.l	slot,a4
	lea	SL_HITS(a4),a4
	lea	G_LIGHTS(a5),a1
	move.l	pp_tab+P_HITS,a0
	move.l	target,a2
	moveq	#6-1,d6
.l:	move.w	(a1),d2
	addq.l	#6,a1
	lsr.w	#1,d2			; 6 bits -> RGB565
	ror.w	#5,d2
	move.w	(a4),d4			; before, on this screen
	move.w	d2,(a4)+
	bne.s	.k
	tst.w	d4
	beq.s	.k
	move.w	(in_hit_colours,pc,d6.w*2),d2	; just out : their colour in the cockpit
	move.w	([pp_tab+P_PAL16],d2.w),d2
	bra.s	.dr
.k:	tst.w	d2
	beq.s	.skip
.dr:	move.w	(a0)+,d5
	beq.s	.n			; (a light without pixels in this cockpit)
	subq.w	#1,d5
.r:	moveq	#0,d0
	move.w	(a0)+,d0
	move.w	(a0)+,d1
	lea	(a2,d0.l*2),a3
	subq.w	#1,d1
.p:	move.w	d2,(a3)+
	dbra	d1,.p
	dbra	d5,.r
.n:	dbra	d6,.l
	rts
.skip:	move.w	(a0)+,d5
	lea	(a0,d5.w*4),a0
	bra.s	.n
in_hit_colours:	dc.w	2*$fe,2*$fd,2*$fc,2*$fb,2*$fa,2*$f9	; (d6 goes down)

; Radar : the dots placed by radar (instr.i), darker with the distance (0xad5d) ; the target : a cross ; navigation point.
draw_radar:
	move.l	slot,a6			; the cockpit again where the dots of this screen were
	lea	SL_DOTS(a6),a6
	move.w	(a6),d7
	clr.w	(a6)+
	bra.s	.o
.old:	movem.w	(a6)+,d0-d3
	bsr	in_restore
.o:	dbra	d7,.old
	bsr	draw_hits
	moveq	#1,d7
.i:	cmp.w	I_DOT_TARGET(a5),d7
	beq.s	.n
	tst.w	I_DOT_X(a5,d7.w*2)
	beq.s	.n
	move.l	(in_dist,d7.w*4),d1
	bsr	.shade
	bsr	.at
	PXW	d4,(a0)
	moveq	#0,d0
	bsr	.note
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.i
	bsr	in_slot
	cmp.w	#NAVIGATION,d0
	bne.s	.t
	bsr	point_aimed
	tst.w	d0
	bne.s	.t
	moveq	#INS_CROSS,d0
	moveq	#2,d1
	bsr	in_image
	move.w	I_DOT_X+20(a5),d2
	move.w	I_DOT_Y+20(a5),d3
	movem.w	d2-d3,-(sp)
	move.w	d2,d0
	move.w	d3,d1
	sub.w	2(a0),d0
	sub.w	4(a0),d1
	add.w	(a0),d2
	add.w	6(a0),d3
	bsr	.box
	movem.w	(sp)+,d2-d3
	bsr	in_picture
.t:	move.w	I_DOT_TARGET(a5),d7
	bmi	.f
	tst.w	I_DOT_X(a5,d7.w*2)	; (too far : the original leaves it at the edge of the screen)
	beq	.f
	move.l	in_dist+40,d1
	bsr	.shade
	bsr.s	.at
	PXW	d4,(a0)
	PXW	d4,PX(a0)
	PXW	d4,-PX(a0)
	PXW	d4,LINE(a0)
	PXW	d4,-LINE(a0)
	moveq	#1,d0
; Dot d7, d0.w pixels around it : noted on this screen. Destroys d0-d3, a1.
.note:	move.w	I_DOT_X(a5,d7.w*2),d2
	move.w	I_DOT_Y(a5,d7.w*2),d3
	move.w	d0,d1
	neg.w	d1
	add.w	d3,d1
	add.w	d0,d3
	neg.w	d0
	sub.w	d0,d2
	add.w	d0,d0
	add.w	d2,d0
; Box d0-d3.w, cut to the screen (the navigation's cross at a point off the radar : X 0, drawn cut). Keeps a0. Destroys a1.
.box:	tst.w	d0
	bpl.s	.b0
	moveq	#0,d0
.b0:	tst.w	d1
	bpl.s	.b1
	moveq	#0,d1
.b1:	cmp.w	#319,d2
	ble.s	.b2
	move.w	#319,d2
.b2:	cmp.w	#199,d3
	ble.s	.b3
	move.w	#199,d3
.b3:	cmp.w	d0,d2
	blt.s	.f
	cmp.w	d1,d3
	blt.s	.f
	move.l	slot,a1
	lea	SL_DOTS(a1),a1
	addq.w	#1,(a1)
	move.l	d0,-(sp)
	move.w	(a1),d0
	lea	-6(a1,d0.w*8),a1
	move.l	(sp)+,d0
	movem.w	d0-d3,(a1)
.f:	rts
; -> a0 = address of dot d7
.at:	move.w	I_DOT_Y(a5,d7.w*2),d0
	mulu.w	#LINE,d0
	move.l	target,a0
	add.l	d0,a0
	move.w	I_DOT_X(a5,d7.w*2),d0
	lea	(a0,d0.w*PX),a0
	rts
; dot d7 at the distance d1.l -> d4.w = RGB565
.shade:	move.w	(in_col,d7.w*2),d0
	cmp.l	#$ea6000,d1
	bge.s	.c
	cmp.w	#1,$8a80(a5)
	beq.s	.c
	cmp.b	CO_NAV(a5),d0
	bne.s	.s1
	move.w	#$a0,d0
.s1:	moveq	#2,d2
	cmp.b	CO_UNKNOWN(a5),d0
	bne.s	.s2
	moveq	#1,d2
.s2:	cmp.l	#$138800,d1
	blt.s	.c
	add.w	d2,d0
	cmp.l	#$61a800,d1
	blt.s	.c
	add.w	d2,d0
.c:	bsr	in_colour
	move.w	d0,d4
	rts

; --- the screen ---------------------------------------------------------------------------------------
; What does not change from an image to the next is kept as pixels (in_kept), with the values it depends on (in_key) ; the
; distance is written over it.
draw_screen:
	movem.w	D_SCREEN(a5),d0-d3
	movem.w	d0-d3,in_area
	lea	in_key,a0
	bsr	in_slot
	move.w	d0,d7
	move.w	d0,(a0)+
	cmp.w	#NAVIGATION,d0
	bne.s	.t
	bsr	point_aimed		; navigation : colour, point, out of the system
	move.w	d0,(a0)+
	move.b	I_INK(a5),(a0)+
	move.b	G_POINT(a5),(a0)+
	clr.l	(a0)+
	clr.w	(a0)+
	bra.s	.k
.t:	cmp.w	#RD_FACE_MODE,d0
	beq	rd_draw_face		; (radio_draw.i)
	cmp.w	#VC_COMMS,d0
	bne.s	.t2
	bsr	comms_key		; the VID-COM : what it shows
	bra.s	.k
.t2:	cmp.w	#TARGETS,d0
	bne	.none
	move.w	I_LOCKED(a5),(a0)+	; target : locked, number, known and in sight, sides half gone
	bsr	shown_target
	move.w	d4,(a0)+
	bmi.s	.no
	tst.w	O_KNOWN(a5,d4.w*2)
	sne	(a0)+
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d4.w*2)
	sne	(a0)+
	bsr	target_armour
	move.w	d5,(a0)+
	btst	#1,pp_flags+1		; (shield arcs ?)
	beq.s	.noarc
	bsr	target_shields
	move.w	d5,(a0)+
	bra.s	.k
.noarc:	clr.w	(a0)+
	bra.s	.k
.no:	clr.l	(a0)+
	clr.w	(a0)+
.k:	lea	in_key,a0
	lea	in_key_kept,a1
	moveq	#IN_KEYS/4-1,d0
.cmp:	cmpm.l	(a0)+,(a1)+
	bne.s	.new
	dbra	d0,.cmp
	move.l	slot,a1			; the same, still on this screen : where something has passed, and the line of the number
	move.w	in_version,d0
	cmp.w	SL_SCREEN(a1),d0
	bne.s	.put
	lea	in_kept,a0
	bsr	in_put_touched
	lea	in_kept,a0
	move.w	in_ny,d1
	move.w	([pp_tab+P_FONT]),d7
	bsr	in_put_lines
	bra	.number
.put:	lea	in_kept,a0		; copied
	bsr	in_put
	move.l	slot,a1
	move.w	in_version,SL_SCREEN(a1)
	bra	.number
.new:	lea	in_key,a0
	lea	in_key_kept,a1
	moveq	#IN_KEYS/4-1,d0
.ck:	move.l	(a0)+,(a1)+
	dbra	d0,.ck
	movem.w	in_area,d0-d3
	moveq	#0,d4
	move.w	d7,-(sp)
	bsr	in_rect
	movem.w	in_area,d0-d1
	move.w	d0,in_tx
	move.w	d1,in_ty
	move.w	(sp)+,d7
	cmp.w	#NAVIGATION,d7
	bne.s	.tc
	bsr	fixed_navigation
	bra.s	.keep
.tc:	cmp.w	#VC_COMMS,d7
	bne.s	.tt
	bsr	fixed_comms
	bra.s	.keep
.tt:	bsr	fixed_target
.keep:	lea	in_kept,a1
	bsr	in_keep
	lea	in_version,a0
	bsr	in_next
	move.l	slot,a1
	move.w	d0,SL_SCREEN(a1)
.number:
	cmp.w	#VC_COMMS,in_key
	beq	.f
	move.b	CO_TITLE(a5),d0
	cmp.w	#NAVIGATION,in_key
	bne.s	.ink
	move.b	I_INK(a5),d0
.ink:	bsr	in_colour
	move.w	d0,in_ink
	move.w	in_nx,in_tx
	move.w	in_ny,in_ty
	cmp.w	#NAVIGATION,in_key
	bne.s	.dist
	tst.w	in_key+2		; (out of the system : written with the rest)
	bne.s	.f
	move.l	I_RANGE(a5),d0
	ble.s	.calc
	move.w	#$9f3,d1
	bra	in_number
.calc:	move.w	#$9e7,d0
	bra	in_string
.dist:	move.w	in_key+4,d4
	bmi.s	.f
	move.w	#$7b5c,d0		; distance of the target : "-----", "TOO FAR", metres
	tst.b	in_key+7
	beq	in_string
	moveq	#0,d0
	move.w	O_DEPTH(a5,d4.w*2),d0
	move.w	#$7b59,d1
	cmp.w	#$7530,d0
	bls	in_number
	move.w	#$7b51,d0
	bra	in_string
.none:	move.l	slot,a1			; another mode : the cockpit's own screen
	tst.w	SL_SCREEN(a1)
	beq.s	.f
	clr.w	SL_SCREEN(a1)
	movem.w	in_area,d0-d3
	bra	in_restore
.f:	rts

; --- the VID-COM (screen 1 in mode 4 : vidcom.i) --------------------------------------------------------------------
; a0 = in_key + 2 : what the menu shows (a sum of its title, options, texts, colours). Keeps d7.
comms_key:
	movem.l	d7/a0,-(sp)
	moveq	#0,d0
	moveq	#0,d1
	move.w	VC_TITLE(a5),d1
	lea	(a5,d1.l),a1
.t:	move.b	(a1)+,d1		; (the title's characters)
	beq.s	.o
	rol.l	#5,d0
	eor.b	d1,d0
	bra.s	.t
.o:	lea	VC_TEXTS(a5),a1		; (the texts : 7 words ; their values : 7 bytes ; the 32 pointers of COMMUNIC.YOU)
	moveq	#7-1,d2
.w:	rol.l	#7,d0
	add.w	(a1)+,d0
	dbra	d2,.w
	lea	VC_VALUES(a5),a1
	moveq	#7-1,d2
.v:	rol.l	#7,d0
	add.b	(a1)+,d0
	dbra	d2,.v
	lea	VC_MESSAGES(a5),a1
	moveq	#32-1,d2
.p:	rol.l	#3,d0
	add.l	(a1)+,d0
	dbra	d2,.p
	movem.l	(sp)+,d7/a0
	move.l	d0,(a0)+
	move.w	VC_COUNT(a5),(a0)+
	move.b	I_INK(a5),(a0)+
	move.b	$b456(a5),(a0)+
	clr.w	(a0)+
	rts

; The menu (0x2aaf3) : the screen black, its title centred from the top (layout, mode 2), then the options "\n%d.%s" from there
; (the mode of B456) ; no number after it.
fixed_comms:
	move.b	I_INK(a5),d0
	bsr	in_colour
	move.w	d0,in_ink
	moveq	#0,d0
	move.w	VC_TITLE(a5),d0
	lea	(a5,d0.l),a0
	moveq	#2,d0
	bsr	in_layout
	moveq	#0,d6			; n
.n:	cmp.w	VC_COUNT(a5),d6
	bge.s	.f
	lea	vc_line,a0
	move.b	#10,(a0)+
	moveq	#0,d0
	move.w	d6,d0
	addq.w	#1,d0
	bsr	utoa
	move.b	#'.',(a0)+
	move.l	a0,a1
	bsr.s	comms_text
	exg	a0,a1
.c:	move.b	(a1)+,(a0)+
	bne.s	.c
	lea	vc_line,a0
	move.b	$b456(a5),d0
	ext.w	d0
	move.w	d6,-(sp)
	bsr	in_layout
	move.w	(sp)+,d6
	addq.w	#1,d6
	bra.s	.n
.f:	move.w	#-1,in_ny		; (no number : in_put_lines does nothing)
	rts

; d6.w = option n -> a0 = its text : a message of COMMUNIC.YOU (its pointer, made by vc_add_message), or a text of the state.
; Keeps a1, d6.
comms_text:
	move.b	VC_VALUES(a5,d6.w),d0
	ext.w	d0
	moveq	#0,d1
	move.w	VC_TEXTS(a5,d6.w*2),d1
	cmp.w	#32,d0
	bhs.s	.st
	cmp.w	VC_MESSAGES(a5,d0.w*4),d1
	bne.s	.st
	cmp.w	#1,VC_MESSAGES+2(a5,d0.w*4)
	bne.s	.you
	cmp.w	#VC_FAKE,d1
	blo.s	.st
.you:	move.l	rd_table,a0
	move.l	RD_NPILOTS*16(a0,d0.w*4),d0
	beq.s	.none
	move.l	rd_base,a0
	add.l	d0,a0
	rts
.none:	lea	vc_none(pc),a0
	rts
.st:	lea	(a5,d1.l),a0
	rts
vc_none:	dc.b	0
	even

; a0 = characters (0 : end), d0.w = mode (2 : each line centred) : from in_tx, in_ty in in_area, cut at the spaces before its
; right side, a new line at its left side (0x15626 : radio.layout) ; -> in_tx, in_ty.
in_layout:
	move.w	d0,lay_mode
	move.l	pp_tab+P_FONT,a3
.line:	move.l	a0,a1			; start
	move.l	a0,a2			; the first word : on its line whatever its width
	tst.b	(a2)
	beq.s	.w1
.w0:	move.b	(a2)+,d0
	beq.s	.w1
	cmp.b	#10,d0
	beq.s	.w1
	cmp.b	#' ',d0
	bne.s	.w0
	subq.l	#1,a2
.w1:	move.w	in_tx,d1		; the words that fit : a2 = their end
	move.l	a0,a4
.fit:	moveq	#0,d0
	move.b	(a4),d0
	beq.s	.nl
	cmp.b	#10,d0
	bne.s	.fs
.nl:	lea	1(a4),a2
	bra.s	.room
.fs:	cmp.b	#' ',d0
	bne.s	.fw
	move.l	a4,a2
.fw:	addq.l	#1,a4
	moveq	#0,d2
	move.b	2(a3,d0.w),d2
	add.w	d2,d1
	cmp.w	in_area+4,d1
	blo.s	.fit
.room:	cmp.w	#2,lay_mode		; centred : (room - width + 1) / 2 more
	bne.s	.draw
	tst.b	(a1)
	beq.s	.draw
	moveq	#0,d1			; width (the end's character too)
	move.l	a1,a4
.wa:	cmp.l	a2,a4
	bhs.s	.wb
	moveq	#0,d0
	move.b	(a4)+,d0
	moveq	#0,d2
	move.b	2(a3,d0.w),d2
	add.l	d2,d1
	bra.s	.wa
.wb:	move.w	in_area+4,d0
	ext.l	d0
	move.w	in_tx,d2
	ext.l	d2
	sub.l	d2,d0
	addq.l	#1,d0
	cmp.l	d0,d1
	bgt.s	.draw
	sub.l	d1,d0
	addq.l	#1,d0
	asr.l	#1,d0
	add.w	d0,in_tx
.draw:	move.l	a2,lay_end
.ch:	cmp.l	lay_end,a1		; the characters, one by one (0x15928)
	bhs.s	.drawn
	move.b	(a1)+,d0
	beq.s	.drawn
	move.l	a1,-(sp)
	lea	lay_ch,a0
	move.b	d0,(a0)
	bsr	in_text
	move.l	(sp)+,a1
	bra.s	.ch
.drawn:	move.l	pp_tab+P_FONT,a3
	move.l	lay_end,a0
	move.b	-1(a0),d0		; the last : neither 0 nor 10 : a new line
	beq.s	.f
	cmp.b	#10,d0
	beq	.line
	move.w	in_area,in_tx
	move.w	in_ty,d1
	add.w	(a3),d1
	cmp.w	in_area+6,d1
	bge.s	.sp
	move.w	d1,in_ty
.sp:	cmp.b	#' ',(a0)
	bne	.line
	addq.l	#1,a0
	bra.s	.sp
.f:	rts

; Next version of a screen (a0) -> d0.w (never 0)
in_next:
	addq.w	#1,(a0)
	bne.s	.a
	addq.w	#1,(a0)
.a:	move.w	(a0),d0
	rts

; a0 = screen kept, d1.w = line (of the image), d7.w = number of lines -> in_area of the image, inside it. Destroys d0-d7/a0-a4/a6.
in_put_lines:
	move.w	d1,d0
	sub.w	in_area+2,d0
	bmi.s	.f			; (no number yet : no target since the start)
	mulu.w	#PX*IN_W,d0
	add.l	d0,a0
	move.w	in_area+6,d2		; lines left
	sub.w	d1,d2
	addq.w	#1,d2
	cmp.w	d2,d7
	ble.s	.a
	move.w	d2,d7
.a:	subq.w	#1,d7
	bmi.s	.f
	mulu.w	#LINE,d1
	move.l	target,a1
	add.l	d1,a1
	move.w	in_area,d0
	lea	(a1,d0.w*PX),a1
	bra	in_copy
.f:	rts

; a0 = screen kept -> in_area of the image, the rows of tiles only where the cockpit has been drawn again. Destroys d0-d7/a0-a4/a6.
in_put_touched:
	move.l	a0,-(sp)
	movem.w	in_area,d0-d3
	bsr	tl_rows
	beq.s	.f
	lea	(tl_fixed,a0.w),a3
	move.w	a0,d5
	add.w	d5,d5			; first line of the row
	move.w	d1,d6
	move.l	d2,d4
.r:	move.l	(a3)+,d0
	and.l	d4,d0
	beq.s	.n
	move.w	d5,d1
	moveq	#8,d7
	move.w	in_area+2,d0		; (its first line may be in the middle of a row)
	cmp.w	d0,d1
	bge.s	.in
	sub.w	d1,d0
	sub.w	d0,d7
	add.w	d0,d1
.in:	move.l	(sp),a0
	movem.l	d4-d6/a3,-(sp)
	bsr	in_put_lines
	movem.l	(sp)+,d4-d6/a3
.n:	addq.w	#8,d5
	dbra	d6,.r
.f:	addq.l	#4,sp
	rts

; in_area -> a1 = its place in the image, d7.w = its lines - 1
in_place:
	move.w	in_area+2,d0
	mulu.w	#LINE,d0
	move.l	target,a1
	add.l	d0,a1
	move.w	in_area,d0
	ifeq	PX-2
	add.w	d0,d0
	endc
	add.w	d0,a1
	move.w	in_area+6,d7
	sub.w	in_area+2,d7
	cmp.w	#IN_H-1,d7
	bls.s	.f
	moveq	#IN_H-1,d7
.f:	rts

; a0 = screen kept -> in_area of the image. Destroys d0-d7/a0-a4/a6.
in_put:	bsr.s	in_place
in_copy:
	ifeq	PX-2
	rept	3
	movem.l	(a0)+,d0-d6/a2-a4/a6
	movem.l	d0-d6/a2-a4/a6,(a1)
	lea	44(a1),a1
	endr
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	else				; (74 bytes)
	movem.l	(a0)+,d0-d6/a2-a4/a6
	movem.l	d0-d6/a2-a4/a6,(a1)
	lea	44(a1),a1
	movem.l	(a0)+,d0-d6
	movem.l	d0-d6,(a1)
	lea	28(a1),a1
	move.w	(a0)+,(a1)+
	endc
	lea	LINE-PX*IN_W(a1),a1
	dbra	d7,in_copy
	rts

; in_area of the image -> a1. Destroys d0, d7, a0, a1.
in_keep:
	move.l	a1,a0
	bsr.s	in_place
	exg	a0,a1
	ifeq	PX-2
.sv:	moveq	#IN_W/2-1,d0
.sx:	move.l	(a0)+,(a1)+
	else
.sv:	moveq	#IN_W/2-1,d0
.sx:	move.w	(a0)+,(a1)+
	endc
	dbra	d0,.sx
	lea	LINE-PX*IN_W(a0),a0
	dbra	d7,.sv
	rts

; -> d4.w = target shown (a ship, not destroyed), or -1
shown_target:
	move.b	I_TARGET(a5),d4
	ext.w	d4
	bmi.s	.f
	cmp.w	#9,O_STATE(a5,d4.w*2)
	beq.s	.no
	cmp.w	#12,O_TYPE(a5,d4.w*2)
	bge.s	.f
.no:	moveq	#-1,d4
.f:	rts

; Target d4 -> d5 : bits 0-3 : front, rear, sides more than half gone ; a4 = record of its class. Keeps a0.
target_armour:
	move.b	O_CLASS(a5,d4.w),d0
	ext.w	d0
	muls.w	#CLASS_SIZE,d0
	lea	CLASSES(a5,d0.l),a4
	lea	$e3(a4),a1
	lea	O_ARMOUR(a5,d4.w*8),a2
	moveq	#0,d5
	moveq	#0,d1
.l:	move.w	(a1)+,d0
	asr.w	#1,d0
	cmp.w	(a2)+,d0
	blt.s	.n
	bset	d1,d5
.n:	addq.w	#1,d1
	cmp.w	#4,d1
	blo.s	.l
	rts

; Target d4, a4 = record of its class -> d5.b = strength of the front shield, above it of the rear one (0 : strong to 6 : none, even).
target_shields:
	lea	$df(a4),a1
	lea	O_SHIELD(a5,d4.w*4),a2
	moveq	#0,d5
	moveq	#2-1,d1
.l:	ror.w	#8,d5
	move.w	(a2)+,d0
	muls.w	#6,d0
	divs.w	(a1)+,d0
	cmp.w	#3,d0
	ble.s	.a
	moveq	#3,d0
.a:	neg.w	d0
	addq.w	#3,d0
	add.w	d0,d0
	move.b	d0,d5
	dbra	d1,.l
	ror.w	#8,d5
	rts

; Shield of strength d1.w (0 to 6 ; + 1 : front) at d2, d3, in the whole screen
in_arc:
	cmp.w	#6,d1
	bge.s	.f
	movem.w	d2/d3/d6,-(sp)
	move.l	in_area,in_clip
	move.l	in_area+4,in_clip+4
	moveq	#INS_ARCS,d0
	bsr	in_image
	bsr	in_picture
	movem.w	(sp)+,d2/d3/d6
.f:	rts

; a0 = text, in_area -> in_tx : in the middle of the line (0x722 of the display's texts). Keeps a0.
in_middle:
	move.l	a0,-(sp)
	move.l	pp_tab+P_FONT,a1
	addq.l	#2,a1
	moveq	#0,d1
	moveq	#0,d0
.w:	move.b	(a0)+,d0
	beq.s	.we
	moveq	#0,d2
	move.b	(a1,d0.w),d2
	add.w	d2,d1
	bra.s	.w
.we:	move.w	in_area+4,d0
	sub.w	in_area,d0
	addq.w	#1,d0
	sub.w	d1,d0
	bmi.s	.wide
	addq.w	#1,d0
	lsr.w	#1,d0
	add.w	d0,in_tx
.wide:	move.l	(sp)+,a0
	rts

; a0 = format : its text, up to a "%"
in_format:
	lea	in_buffer,a1
.c:	move.b	(a0)+,d0
	beq.s	.ce
	cmp.b	#'%',d0
	beq.s	.ce
	move.b	d0,(a1)+
	bra.s	.c
.ce:	clr.b	(a1)
	lea	in_buffer,a0
	bra	in_text

; Navigation (0xa326) : title in the middle, name of the point, then "RANGE" ; in_nx, in_ny : place of the distance.
fixed_navigation:
	move.b	I_INK(a5),d0
	bsr	in_colour
	move.w	d0,in_ink
	lea	$a04(a5),a0
	bsr	in_middle
	bsr	in_text
	lea	$a14(a5),a0		; "DESTINATION", then %s
	bsr	in_format
	move.b	G_POINT(a5),d0		; name
	ext.w	d0
	move.w	#$9f7,d1
	move.b	I_NCHOICE(a5),d2
	ext.w	d2
	cmp.w	d2,d0
	bge.s	.name
	muls.w	#26,d0
	lea	$44f0(a5,d0.l),a0
	move.w	5(a0),d1
	btst	#2,4(a0)
	beq.s	.name
	moveq	#0,d2
	move.w	7(a0),d2
	cmp.b	#$3f,(a5,d2.l)
	bne.s	.name
	move.w	#$9fc,d1
.name:	move.w	d1,d0
	bsr	in_string
	move.w	#$a26,d0
	bsr	in_string
	move.w	in_tx,in_nx
	move.w	in_ty,in_ny
	tst.w	in_key+2
	beq.s	.o
	move.w	#$9dc,d0
	bsr	in_string
.o:	move.w	#$a30,d0
	bra	in_string

; Target (0x2a020) : kind, name, picture of the ship, its sides by their armour.
fixed_target:
	move.b	CO_TITLE(a5),d0
	tst.w	I_LOCKED(a5)
	beq.s	.a
	move.b	CO_ENEMY(a5),d0
.a:	bsr	in_colour
	move.w	d0,in_ink
	move.w	#$7b16,d0
	tst.w	I_LOCKED(a5)
	beq.s	.b
	move.w	#$7b00,d0
.b:	bsr	in_string
	move.b	CO_TITLE(a5),d0
	bsr	in_colour
	move.w	d0,in_ink
	move.w	#$7b28,d0
	bsr	in_string
	move.w	in_key+4,d4
	bpl.s	.t
	move.w	#$7b31,d0
	bra	in_string
.t:	lea	in_buffer,a0
	move.w	#' '<<8,(a0)
	bsr	in_text
	move.w	in_key+4,d4
	move.w	#$7b3f,d0
	tst.w	O_KNOWN(a5,d4.w*2)
	beq.s	.n
	move.w	D_NAMES(a5,d4.w*2),d0
.n:	bsr	in_string
	move.w	#$7b47,d0
	bsr	in_string
	move.w	in_tx,in_nx
	move.w	in_ty,in_ny
	move.w	in_key+6,d0
	cmp.w	#$ffff,d0		; known, in sight
	bne	.f
	move.w	in_key+4,d4
	moveq	#0,d0
	move.b	O_CLASS(a5,d4.w),d0
	moveq	#0,d6
	move.w	d0,d1
	bsr	fighter_file		; (a fighter : the target picture of its file, loop.i)
	bmi.s	.cls
	move.b	([pp_tab+P_SHIPS],d0.w*2,1),d6
	cmp.b	#$ff,d6			; (none : a file laid out as a big ship's, a Broadsword's : its class's picture)
	bne.s	.clf
.cls:	move.b	([pp_tab+P_CLASSES],d1.w),d6
.clf:
	cmp.b	#$ff,d6
	beq	.f
	move.w	in_area,d2
	add.w	#$25,d2
	move.w	in_area+2,d3
	add.w	#$26,d3
	btst	#1,pp_flags+1
	beq.s	.noarc
	moveq	#0,d1			; its shields : rear under it, front over it
	move.b	in_key+10,d1
	bsr	in_arc
.noarc:
	moveq	#0,d7
.s:	lea	D_MARGIN(a5,d7.w*8),a0
	lea	in_clip,a1
	move.w	(a0)+,d0
	add.w	d2,d0
	move.w	d0,(a1)+
	move.w	(a0)+,d0
	add.w	d3,d0
	move.w	d0,(a1)+
	move.w	(a0)+,d0
	add.w	d2,d0
	move.w	d0,(a1)+
	move.w	(a0)+,d0
	add.w	d3,d0
	move.w	d0,(a1)+
	move.w	in_key+8,d0
	moveq	#0,d1
	btst	d7,d0
	beq.s	.so
	moveq	#1,d1
.so:	movem.w	d2/d3/d6/d7,-(sp)
	move.w	d6,d0
	bsr	in_image
	bsr	in_picture
	movem.w	(sp)+,d2/d3/d6/d7
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.s
	move.l	in_area,in_clip
	move.l	in_area+4,in_clip+4
	move.w	d6,d0
	moveq	#2,d1
	bsr	in_image
	btst	#1,pp_flags+1		; (the target's shield arcs : make_fly.py)
	beq.s	.noarc2
	movem.w	d2/d3,-(sp)
	bsr	in_picture
	movem.w	(sp)+,d2/d3
	moveq	#0,d1
	move.b	in_key+11,d1
	addq.w	#1,d1
	bra	in_arc
.noarc2:
	bra	in_picture

.f:	rts

; --- weapons screen -----------------------------------------------------------------------------------
; First screen (0x9e5f) : missile and gun chosen, outline of the ship with its weapons ; then the missile that leaves (0x9d84).
; Kept as pixels like the other one ; key (wp_key) : weapons, missile, gun, then per weapon : kind, chosen, class, place.
draw_weapons:
	bsr	weapons_shown
	bne.s	.on
	move.l	slot,a1			; another mode : the cockpit's own screen
	tst.w	SL_WEAPONS(a1)
	beq	.f
	clr.w	SL_WEAPONS(a1)
	movem.w	D_WSCREEN(a5),d0-d3
	bra	in_restore
.on:	movem.w	D_WSCREEN(a5),d0-d3
	movem.w	d0-d3,in_area
	movem.w	d0-d3,in_clip
	lea	wp_key,a0
	move.b	O_SLOTS(a5),d7
	ext.w	d7
	move.w	d7,(a0)+
	move.w	G_MISSILES(a5),(a0)+
	move.w	G_GUN(a5),(a0)+
	move.l	D_OUTLINE(a5),(a0)+
	lea	O_SLOTS(a5),a1
	lea	G_PLACES(a5),a2
	bra.s	.kn
.kl:	move.w	S_KIND(a1),(a0)+
	move.b	S_OFF(a1),(a0)+
	move.b	S_CLASS(a1),(a0)+
	move.l	(a2)+,(a0)+
	lea	10(a1),a1
.kn:	dbra	d7,.kl
	lea	wp_key,a1
	lea	wp_key_kept,a2
	move.l	a0,d1
	sub.l	a1,d1
	lsr.w	#1,d1
	subq.w	#1,d1
	move.w	d1,d0
.cmp:	cmpm.w	(a1)+,(a2)+
	dbne	d0,.cmp
	bne.s	.new
	move.l	slot,a1
	move.w	wp_version,d0
	cmp.w	SL_WEAPONS(a1),d0
	bne.s	.put
	lea	wp_kept,a0		; still there on this screen, except where something has passed
	bsr	in_put_touched
	bra.s	.go
.put:	lea	wp_kept,a0
	bsr	in_put
	move.l	slot,a1
	move.w	wp_version,SL_WEAPONS(a1)
	bra.s	.go
.new:	lea	wp_key,a1
	lea	wp_key_kept,a2
.ck:	move.w	(a1)+,(a2)+
	dbra	d1,.ck
	bsr.s	fixed_weapons
	lea	wp_kept,a1
	bsr	in_keep
	lea	wp_version,a0
	bsr	in_next
	move.l	slot,a1
	move.w	d0,SL_WEAPONS(a1)
.go:	lea	G_GOING(a5),a0
	move.b	(a0),d1
	bmi.s	.f
	tst.b	2(a0)
	bne.s	.leave
.f:	rts
.leave:	move.l	slot,a1			; (drawn over the screen : to copy again)
	clr.w	SL_WEAPONS(a1)
	ext.w	d1
	move.l	in_area,in_clip
	move.l	in_area+4,in_clip+4
	move.w	G_GOING_X(a5),d2
	move.w	G_GOING_Y(a5),d3
; Picture d1.w of the weapons at d2, d3 ; keeps d2, d3, d7.
wp_picture:
	movem.w	d2/d3/d7,-(sp)
	moveq	#INS_OUTLINE,d0
	bsr	in_image
	bsr	in_picture
	movem.w	(sp)+,d2/d3/d7
	rts

fixed_weapons:
	movem.w	in_area,d0-d3
	moveq	#0,d4
	bsr	in_rect
	move.l	in_area,in_tx		; (in_tx, in_ty)
	moveq	#0,d0
	move.b	$b42e(a5),d0
	bsr	in_colour
	move.w	d0,in_ink
	lea	$9b0(a5),a0		; "WEAPON DISPLAY", a line
	bsr	in_middle
	bsr	in_text
	movem.w	in_area,d0-d3
	addq.w	#2,d0
	addq.w	#5,d1
	subq.w	#2,d2
	move.w	d1,d3
	move.w	d0,-(sp)
	move.b	CO_TEXT(a5),d0
	bsr	in_colour
	move.w	d0,d4
	move.w	(sp)+,d0
	bsr	in_rect
	lea	$9c9(a5),a0		; "Weapon:%s"
	bsr	in_format
	lea	$900(a5),a0		; "None"
	move.w	G_MISSILES(a5),d0
	bmi.s	.m
	muls.w	#10,d0
	move.b	O_SLOTS+S_CLASS(a5,d0.w),d0
	ext.w	d0
	bsr	w_class
.m:	bsr	in_text
	lea	$9d4(a5),a0		; "Gun:%s"
	bsr	in_format
	lea	$900(a5),a0
	move.w	G_GUN(a5),d0
	bmi.s	.g
	lea	$9bf(a5),a0		; "Full Guns"
	cmp.w	#$80,d0
	beq.s	.g
	bsr	w_class
.g:	bsr	in_text
	move.w	in_area,d2
	add.w	D_OUTLINE(a5),d2
	move.w	in_area+2,d3
	add.w	D_OUTLINE+2(a5),d3
	moveq	#0,d1
	bsr	wp_picture
	moveq	#0,d7
.l:	move.b	O_SLOTS(a5),d0
	ext.w	d0
	cmp.w	d0,d7
	bge	.f
	move.w	d7,d0
	mulu.w	#10,d0
	lea	O_SLOTS(a5,d0.w),a2
	move.b	S_CLASS(a2),d0
	ext.w	d0
	bsr	w_class			; a0 = record of the weapon
	lea	G_PLACES(a5),a1
	movem.w	(a1,d7.w*4),d4-d5
	cmp.w	#$0b,$18(a0)
	bne.s	.gun
	moveq	#$1a,d1			; turret : in the middle, on the left, on the right
	cmp.w	#$29,d4
	ble.s	.t1
	addq.w	#2,d1
.t1:	cmp.w	#$1f,d4
	bge.s	.put
	addq.w	#1,d1
	bra.s	.put
.gun:	cmp.w	#8,$14(a0)
	bne.s	.mis
	move.w	S_KIND(a2),d1
	subq.w	#7,d1
	add.w	d1,d1
	move.b	S_OFF(a2),d0
	ext.w	d0
	add.w	d0,d1
	addq.w	#3,d1
	bra.s	.put
.mis:	move.w	G_MISSILES(a5),d0	; missile : of the kind chosen, or not
	muls.w	#10,d0
	moveq	#2,d1
	move.w	O_SLOTS+S_KIND(a5,d0.w),d0
	cmp.w	S_KIND(a2),d0
	bne.s	.put
	moveq	#1,d1
.put:	cmp.w	#$14,$18(a0)
	beq.s	.chaff
	movem.w	d2/d3,-(sp)
	add.w	d4,d2
	add.w	d5,d3
	bsr	wp_picture
	movem.w	(sp)+,d2/d3
	bra.s	.n
.chaff:	cmp.w	G_MISSILES(a5),d7	; chaff : seen when chosen, on both sides
	bne.s	.n
	movem.w	d2/d3,-(sp)
	add.w	#$a,d2
	add.w	#$d,d3
	move.w	S_KIND(a2),d1
	addq.w	#4,d1
	bsr	wp_picture
	add.w	#$32,d2
	move.w	d7,d0
	mulu.w	#10,d0
	move.w	O_SLOTS+S_KIND(a5,d0.w),d1
	addq.w	#4,d1
	bsr	wp_picture
	movem.w	(sp)+,d2/d3
.n:	addq.w	#1,d7
	bra	.l
.f:	rts

	section	data
	even
in_key_kept:	dc.l	-1,-1,-1
wp_key_kept:	dcb.w	5+4*16,-1
in_version:	dc.w	0		; of in_kept, of wp_kept
wp_version:	dc.w	0
in_talker:	dc.w	-1		; the ship that talks (sight_target)
sb_args:	ds.w	3
sb_object:	ds.w	1
hand_pic:	dc.w	0		; (draw_hand)
in_aim:		dc.w	-1		; target of the sight, locked
in_aim_l:	dc.w	0
in_aim_box:	dc.b	-1		; is it boxed ?
	even
	section	bss
	even
in_clip:	ds.w	4
in_clip2:	ds.w	4
in_b:		ds.w	4
in_area:	ds.w	4
in_opaque:	ds.w	1		; (byte : in_text draws the empty pixels of the characters in black)
in_tx:		ds.w	1
in_ty:		ds.w	1
in_nx:		ds.w	1
in_ny:		ds.w	1
in_ink:		ds.w	1
in_key:		ds.b	IN_KEYS		; mode, then : navigation : out, colour.b, point.b ; target : locked, number, known.b,
					;  in sight.b, sides, shields (rear.b, front.b)
wp_key:		ds.w	5+4*16
in_buffer:	ds.b	40
vc_line:	ds.b	128		; (an option of the VID-COM)
lay_ch:		ds.b	2		; (in_layout : a character, 0)
lay_end:	ds.l	1
lay_mode:	ds.w	1
in_kept:	ds.b	PX*IN_W*IN_H
hand_buf:	ds.b	2*PX*84*48		; (hand_screens : two parts of at most the box's size, 84 x 48)
wp_kept:	ds.b	PX*IN_W*IN_H
	section	text
