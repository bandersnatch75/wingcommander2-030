; tiles.i - what has changed on each of the two screens of the flight (src/fly.s), so as to clear and draw again only that.
; The windows (the lines 0 to VW_LINES - 1) are cut in tiles of 16 x 8 pixels ; a mask per row of tiles, a long : bit 31 the tile at
; the left. A tile of the cockpit : in a window (nothing of the cockpit), mixed, or opaque. Each screen has its record (SL_...) : the
; tiles where something was drawn the last time, and what its instruments show.
;   sky : the tiles drawn the last time get the colour of the empty space (all the windows if that colour has changed)
;   tl_mark : a box just drawn ; cockpit_tiles : the cockpit again, over what was drawn (tl_fixed : where)
; P_VIEWS : VW_TILES : masks of the opaque tiles (TL_ROWS longs), of the mixed ones, then per tile a long : its pixels from payload
; (+ 1 if opaque : 8 lines of 16 words ; else runs : their number - 1, then per run : offset in the screen, length, words) ;
; VW_WINDOWS : runs of the windows : pixels skipped, length (words ; length 0 : end).
; Check : the pixels of RENDT are those of the version that drew everything, to the bit (scripts/render_test.sh).

; TL_ROWS : in the data's constants (make_fly.py)

SL_VIEW		equ	0		; view whose cockpit the screen holds
SL_SKY		equ	2		; colour of its windows
SL_WEAPONS	equ	4		; version of the weapons screen, of the other screen (0 : to draw)
SL_SCREEN	equ	6
SL_LIGHTS	equ	8		; 7 bytes : lights on
SL_NEW		equ	15		; <> 0 : the windows have no colour yet (byte)
SL_HITS		equ	16		; 6 words : lights of the hits
SL_DOTS		equ	28		; number (word), then the boxes drawn on the radar (4 words each)
SL_DOTS_MAX	equ	12
SL_TILES	equ	SL_DOTS+2+8*SL_DOTS_MAX	; TL_ROWS longs
SL_LINE		equ	SL_TILES+4*TL_ROWS	; last line + 1 of the message line drawn (0 : none ; radio_draw.i)
SL_HAND		equ	SL_LINE+2		; the pilot's hand drawn : its picture + 1 (0 : to draw ; instr_draw.i draw_hand)
SL_GAUGES	equ	SL_HAND+2		; 8 words : the gauges drawn on it, their value | $8000 (0 : to draw ; a bare Falcon only, instr_draw.i)
SL_SIZE		equ	SL_GAUGES+16

; Lines of the windows : colour of the empty space (red, green, blue, 6 bits : its own colour, that the hits, the explosions change).
sky:	tst.w	$b8(a5)			; (a jump's flash : the windows in the colour of 8A83, white, for this image ; 0x7139 clears B8)
	beq.s	.cl
	clr.w	$b8(a5)
	moveq	#0,d0
	move.b	$8a83(a5),d0
	move.w	([pp_tab+P_PAL16],d0.w*2),d0
	bra.s	.w
	ifeq	PX-1			; (8 bits : the empty space is colour 248, as in the original : its colour in the palette, tt8.i)
.cl:	lea	G_FLASH(a5),a1
	moveq	#0,d0
	move.w	(a1)+,d0		; RRRRRRxx GGGGGGxx 00000000 BBBBBBxx
	lsl.w	#8,d0
	move.w	(a1)+,d1
	move.b	d1,d0
	swap	d0
	move.w	(a1),d1
	move.b	d1,d0
	lsl.l	#2,d0
	move.l	d0,tt8_sky
	move.w	#248,d0
.w:	move.b	d0,d3			; d3.l = four pixels
	lsl.w	#8,d3
	move.b	d0,d3
	move.w	d3,d1
	swap	d3
	move.w	d1,d3
	else
.cl:	lea	G_FLASH(a5),a1
	clr.w	fl_paint
	tst.w	fl_bare			; (a bare Falcon, the red flash of a hit, 0x30 down by 4 a step : Wing Commander 030's
	beq.s	.norm			;  FLASH_SHORT and FLASH_PAINT=2 : the windows keep their colour, a red frame of
	tst.w	2(a1)			;  FL_FRAME pixels painted along their edges while the red is 24h or more, fl_frame)
	bne.s	.norm
	cmp.w	#8,4(a1)
	bne.s	.norm
	move.w	(a1),d0
	beq.s	.norm
	cmp.w	#$24,d0
	blo.s	.base
	move.w	#(($30>>1)<<11)|(8>>1),fl_paint
.base:	moveq	#8>>1,d0		; (red 0, green 0, blue 8 : the empty space's own colour)
	bra.s	.w
.norm:	move.w	(a1)+,d0
	lsr.w	#1,d0
	lsl.w	#6,d0
	or.w	(a1)+,d0
	lsl.w	#5,d0
	move.w	(a1),d1
	lsr.w	#1,d1
	or.w	d1,d0
.w:	move.w	d0,d3
	swap	d3
	move.w	d0,d3			; d3.l = two pixels
	endc
	move.l	slot,a2
	tst.b	SL_NEW(a2)
	bne.s	.all
	cmp.w	SL_SKY(a2),d0
	beq.s	sky_tiles
.all:	sf	SL_NEW(a2)
	move.w	d0,SL_SKY(a2)		; another colour : all the windows
	lea	SL_TILES(a2),a0
	moveq	#TL_ROWS-1,d1
.z:	clr.l	(a0)+
	dbra	d1,.z
	move.l	pp_base,a0
	add.l	VW_WINDOWS(a4),a0
	move.l	target,a1
	ifeq	PX-1
.s:	move.w	(a0)+,d0
	move.w	(a0)+,d1
	beq.s	.f
	add.w	d0,a1
	subq.w	#1,d1
.b:	move.b	d3,(a1)+
	dbra	d1,.b
	bra.s	.s
	else
.s:	move.w	(a0)+,d0
	move.w	(a0)+,d1
	beq.s	.f
	lea	(a1,d0.w*2),a1
	lsr.w	#1,d1
	bcc.s	.e
	move.w	d3,(a1)+
.e:	moveq	#15,d2			; 16 longs at a time, the rest first
	and.w	d1,d2
	neg.w	d2
	lsr.w	#4,d1
	jmp	(.n,pc,d2.w*2)
.c:
	rept	16
	move.l	d3,(a1)+
	endr
.n:	dbra	d1,.c
	bra.s	.s
	endc
.f:	rts

; The tiles drawn the last time, the opaque ones left out ; d3.l = colour twice
sky_tiles:
	movem.l	a4-a5,-(sp)
	lea	SL_TILES(a2),a6
	move.l	pp_base,a5
	add.l	VW_TILES(a4),a5		; opaque tiles
	move.l	target,a0
	move.w	VW_LINES(a4),d1
	move.l	d3,d2
	move.l	d3,d4
	move.l	d3,d5
	move.l	d3,d6
	move.l	d3,d7
	move.l	d3,a2
	move.l	d3,a3
.row:	lea	.t0(pc),a4
	subq.w	#8,d1
	bpl.s	.r
	move.w	d1,d0			; last row : fewer lines, 6 bytes of code per line
	muls.w	#-6,d0
	add.w	d0,a4
	moveq	#0,d1
.r:	move.w	d1,-(sp)
	move.l	(a5)+,d0
	not.l	d0
	and.l	(a6)+,d0
	beq.s	.n
.b:	bfffo	d0{0:32},d1
	bfclr	d0{d1:1}
	ifeq	PX-1
	lsl.w	#4,d1
	lea	(a0,d1.w),a1
	jmp	(a4)
.t0:	movem.l	d2-d5,7*LINE(a1)
	movem.l	d2-d5,6*LINE(a1)
	movem.l	d2-d5,5*LINE(a1)
	movem.l	d2-d5,4*LINE(a1)
	movem.l	d2-d5,3*LINE(a1)
	movem.l	d2-d5,2*LINE(a1)
	movem.l	d2-d5,1*LINE(a1)
	movem.l	d2-d5,(a1)
	else
	lsl.w	#5,d1
	lea	(a0,d1.w),a1
	jmp	(a4)
.t0:	movem.l	d2-d7/a2-a3,7*LINE(a1)
	movem.l	d2-d7/a2-a3,6*LINE(a1)
	movem.l	d2-d7/a2-a3,5*LINE(a1)
	movem.l	d2-d7/a2-a3,4*LINE(a1)
	movem.l	d2-d7/a2-a3,3*LINE(a1)
	movem.l	d2-d7/a2-a3,2*LINE(a1)
	movem.l	d2-d7/a2-a3,1*LINE(a1)
	movem.l	d2-d7/a2-a3,(a1)
	endc
	tst.l	d0
	bne.s	.b
.n:	lea	8*LINE(a0),a0
	move.w	(sp)+,d1
	bne.s	.row
	movem.l	(sp)+,a4-a5
	rts

; Box d0-d3.w = x0, y0, x1, y1 (screen) -> a0 = first row (offset in a mask), d1.w = rows - 1, d2.l = tiles ; Z = 1 : outside the windows.
; Destroys d0-d4, a1.
tl_rows:
	move.l	view,a1
	move.w	VW_LINES(a1),d4
	subq.w	#1,d4
	tst.w	d1
	bpl.s	.a
	moveq	#0,d1
.a:	cmp.w	d4,d3
	ble.s	.b
	move.w	d4,d3
.b:	cmp.w	d1,d3
	blt.s	.no
	tst.w	d0
	bpl.s	.c
	moveq	#0,d0
.c:	cmp.w	#319,d2
	ble.s	.d
	move.w	#319,d2
.d:	cmp.w	d0,d2
	blt.s	.no
	lsr.w	#4,d0
	lsr.w	#4,d2
	move.l	(tl_from,pc,d0.w*4),d0
	and.l	(tl_to,pc,d2.w*4),d0
	move.l	d0,d2
	lsr.w	#3,d1
	lsr.w	#3,d3
	move.w	d1,d0
	lsl.w	#2,d0
	move.w	d0,a0
	sub.w	d1,d3
	move.w	d3,d1
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts
tl_from:	dc.l	$ffffffff,$7fffffff,$3fffffff,$1fffffff,$0fffffff,$07ffffff,$03ffffff,$01ffffff
	dc.l	$00ffffff,$007fffff,$003fffff,$001fffff,$000fffff,$0007ffff,$0003ffff,$0001ffff
	dc.l	$0000ffff,$00007fff,$00003fff,$00001fff
tl_to:	dc.l	$80000000,$c0000000,$e0000000,$f0000000,$f8000000,$fc000000,$fe000000,$ff000000
	dc.l	$ff800000,$ffc00000,$ffe00000,$fff00000,$fff80000,$fffc0000,$fffe0000,$ffff0000
	dc.l	$ffff8000,$ffffc000,$ffffe000,$fffff000

; Box d0-d3.w just drawn. One pixel more on each side : the driver goes there sometimes, and from an edge of the screen to
; the other one (x = -1 is the end of the line before). Destroys d0-d4, a0, a1.
	ifne	PX-1
; The red frame of a hit on a bare Falcon (sky : fl_paint, its colour) : along the windows' runs (VW_WINDOWS), their FL_FRAME first and last
; lines (VW_TOP to VW_LINES - 1) whole, on the others the FL_FRAME first and last pixels of each piece of a line ; its tiles marked as drawn
; (tl_drawn : the next image's sky_tiles clears them). After tl_drawn is cleared, before the objects. a4 = the view.
FL_FRAME	equ	6
fl_frame:
	move.w	fl_paint,d6
	beq	.f
	movem.l	d2-d7/a2-a3,-(sp)
	move.w	VW_TOP(a4),d4
	add.w	#FL_FRAME,d4		; d4 : lines above : whole
	move.w	VW_LINES(a4),d5
	sub.w	#FL_FRAME,d5		; d5 : lines from it : whole
	move.l	pp_base,a2
	add.l	VW_WINDOWS(a4),a2
	moveq	#0,d7			; d7.l : the position (pixels)
.run:	moveq	#0,d0
	move.w	(a2)+,d0
	moveq	#0,d1
	move.w	(a2)+,d1
	beq.s	.end
	add.l	d0,d7
.piece:	move.l	d7,d2			; a piece of the run on one line : y d2, x d3 to d0
	divu.w	#320,d2
	move.l	d2,d3
	swap	d3			; x
	move.w	#320,d0
	sub.w	d3,d0			; pixels to the line's end
	ext.l	d0
	cmp.l	d1,d0
	bls.s	.p1
	move.l	d1,d0
.p1:	add.l	d0,d7
	sub.l	d0,d1
	add.w	d3,d0
	subq.w	#1,d0			; x1
	cmp.w	d4,d2
	blt.s	.whole
	cmp.w	d5,d2
	bge.s	.whole
	move.w	d3,-(sp)		; the first FL_FRAME, the last FL_FRAME
	move.w	d0,-(sp)
	sub.w	d3,d0
	sub.w	#2*FL_FRAME-1,d0	; (the piece's length - 2 FL_FRAME)
	bmi.s	.small			; (short : all of it)
	move.w	d3,d0
	add.w	#FL_FRAME-1,d0
	bsr.s	.span
	move.w	(sp),d0
	move.w	d0,d3
	sub.w	#FL_FRAME-1,d3
	bsr.s	.span
	addq.l	#4,sp
	bra.s	.next
.small:	move.w	(sp)+,d0
	move.w	(sp)+,d3
.whole:	bsr.s	.span
.next:	tst.l	d1
	bne.s	.piece
	bra.s	.run
.end:	movem.l	(sp)+,d2-d7/a2-a3
.f:	rts
; d2.w = y, d3.w = x0, d0.w = x1 : painted d6, its tiles marked. Keeps d1-d7, a2.
.span:	movem.l	d1-d3,-(sp)
	move.w	d2,d1
	mulu.w	#320,d1
	add.w	d3,d1
	move.l	target,a0
	lea	(a0,d1.l*2),a0
	move.w	d0,d1
	sub.w	d3,d1
.px:	move.w	d6,(a0)+
	dbra	d1,.px
	lsr.w	#4,d3			; tiles x0 / 16 to x1 / 16 : bits 31 - x / 16
	moveq	#-1,d1
	lsr.l	d3,d1
	move.w	d0,d3
	lsr.w	#4,d3
	addq.w	#1,d3
	moveq	#-1,d0
	lsr.l	d3,d0
	not.l	d0
	and.l	d0,d1
	lsr.w	#3,d2
	lea	tl_drawn,a0
	or.l	d1,(a0,d2.w*4)
	movem.l	(sp)+,d1-d3
	rts
	endc

tl_mark:
	subq.w	#1,d0
	subq.w	#1,d1
	addq.w	#1,d2
	addq.w	#1,d3
	moveq	#0,d4
	tst.w	d0
	bpl.s	.a
	move.l	#$00001000,d4
.a:	cmp.w	#319,d2
	ble.s	.b
	or.l	#$80000000,d4
.b:	move.l	d4,-(sp)
	bsr	tl_rows
	move.l	(sp)+,d4
	tst.w	d0
	beq.s	.f
	or.l	d4,d2
	lea	(tl_drawn,a0.w),a0
.l:	or.l	d2,(a0)+
	dbra	d1,.l
.f:	rts

; The cockpit again over the tiles drawn in this image, and over the mixed ones that sky has cleared.
cockpit_tiles:
	move.l	view,a4
	move.l	pp_base,a3
	add.l	VW_TILES(a4),a3
	lea	4*TL_ROWS(a3),a2
	lea	tl_drawn,a0
	lea	tl_fixed,a1
	move.l	slot,a6
	lea	SL_TILES(a6),a6
	moveq	#TL_ROWS-1,d7
.k:	move.l	(a0)+,d0
	move.l	(a6),d1
	move.l	d0,(a6)+
	or.l	d0,d1
	and.l	(a2)+,d1		; mixed
	and.l	(a3)+,d0		; opaque
	or.l	d1,d0
	move.l	d0,(a1)+
	dbra	d7,.k
	move.l	a5,-(sp)
	move.l	a2,a6			; addresses of the pixels
	lea	tl_fixed,a5
	move.l	target,a0
	ifeq	PX-1			; (8 bits : the pixels from the cockpit's indexes, VW_COCKPIT, at the same place)
	move.l	pp_base,d0
	add.l	VW_COCKPIT(a4),d0
	move.l	d0,a4
	endc
	moveq	#TL_ROWS-1,d7
.row:	move.l	(a5)+,d0
	beq	.n
	move.w	d7,-(sp)
.b:	bfffo	d0{0:32},d1
	bfclr	d0{d1:1}
	move.l	(a6,d1.w*4),d2
	ifeq	PX-1
	lsl.w	#4,d1
	lea	(a0,d1.w),a1
	move.l	pp_base,a2
	add.l	d2,a2
	lea	(a4,d1.w),a3		; (the cockpit's pixels there)
	lsr.w	#1,d2
	bcc.s	.mixed
TL_I	set	0
	rept	8
	movem.l	TL_I(a3),d1-d2/d6-d7
	movem.l	d1-d2/d6-d7,TL_I(a1)
TL_I	set	TL_I+LINE
	endr
	tst.l	d0
	bne	.b
	bra.s	.e
.mixed:	move.w	(a2)+,d3
.run:	move.w	(a2)+,d4		; (640 y + 2 x : the place in 8 bits, its half ; the RGB565 words skipped)
	lsr.w	#1,d4
	move.w	(a2)+,d5
	lea	(a2,d5.w*2),a2
	subq.w	#1,d5
.c:	move.b	(a3,d4.w),(a1,d4.w)
	addq.w	#1,d4
	dbra	d5,.c
	dbra	d3,.run
	tst.l	d0
	bne	.b
	bra	.e
	else
	lsl.w	#5,d1
	lea	(a0,d1.w),a1
	move.l	pp_base,a2
	add.l	d2,a2
	lsr.w	#1,d2
	bcc.s	.mixed
	subq.l	#1,a2
TL_I	set	0
	rept	8
	movem.l	(a2)+,d1-d7/a3
	movem.l	d1-d7/a3,TL_I(a1)
TL_I	set	TL_I+LINE
	endr
	tst.l	d0
	bne.s	.b
	bra.s	.e
.mixed:	move.w	(a2)+,d3
.run:	move.w	(a2)+,d1
	lea	(a1,d1.w),a3
	move.w	(a2)+,d1
	lsr.w	#1,d1
	bcc.s	.ev
	move.w	(a2)+,(a3)+
.ev:	subq.w	#1,d1
	bmi.s	.x
.c:	move.l	(a2)+,(a3)+
	dbra	d1,.c
.x:	dbra	d3,.run
	tst.l	d0
	bne	.b
	endc
.e:	move.w	(sp)+,d7
.n:	lea	8*LINE(a0),a0
	ifeq	PX-1
	lea	8*LINE(a4),a4
	endc
	lea	4*20(a6),a6
	dbra	d7,.row
	move.l	(sp)+,a5
	rts

	section	bss
	even
slot:		ds.l	1		; record of the screen being drawn
fl_paint:	ds.w	1		; the red frame's colour (RGB565), 0 : none (sky, fl_frame)
tl_drawn:	ds.l	TL_ROWS		; tiles drawn in this image
tl_fixed:	ds.l	TL_ROWS		; tiles where cockpit_tiles has written
	section	text
