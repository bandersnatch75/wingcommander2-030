; tt8.i - the flight's display on a TT (fly.s -DSCREEN8 : one byte a pixel, the palette's indexes, as the original's VGA screen) :
; each image shown goes to 8 planes (c2p_kalms.i) where it differs from the last one shown (tt8_shadow : per line, from the first to
; the last group of 16 pixels changed), then tt_show (falcon.i : its lines doubled, TT low). The palette : P_PAL16's colours
; (tt8_base), with the colours the original changes in its DAC : 248, the empty space (tiles.i sky : tt8_sky) and F9 to FE, the
; lights of the hits (instr_draw.i draw_hits : tt8_hits, 0 : the cockpit's colour) ; written with the picture (after tt_show's
; Setscreen : tt_vbl takes both at the next VBL). P_PAL16 is then a table of the indexes themselves (px.i).
; After falcon.i, px.i ; pp_tab (P_PAL16), screen_back, slots, de_flip, vsync (fly.s).

	section	text
	include	"c2p_kalms.i"
; After pp_init : the palette, the table of indexes, the planes. -> Z = 1 : no memory.
tt8_init:
	movem.l	d1-d3/a0-a2,-(sp)
	move.l	pp_tab+P_PAL16,a0		; P_PAL16 -> tt8_base (RRRRRRxx GGGGGGxx 00000000 BBBBBBxx)
	lea	tt8_base,a1
	move.w	#255,d3
.p:	move.w	(a0)+,d0
	moveq	#0,d2				; R5 << 27
	move.w	d0,d2
	and.w	#$f800,d2
	swap	d2
	moveq	#0,d1				; G6 << 18
	move.w	d0,d1
	and.w	#$07e0,d1
	lsl.l	#8,d1
	lsl.l	#5,d1
	or.l	d1,d2
	and.w	#$001f,d0			; B5 << 3
	lsl.w	#3,d0
	or.w	d0,d2
	move.l	d2,(a1)+
	dbra	d3,.p
	lea	tt8_ident,a0			; P_PAL16 : the indexes
	move.l	a0,pp_tab+P_PAL16
	moveq	#0,d0
.i:	move.w	d0,(a0)+
	addq.b	#1,d0
	bne.s	.i
	move.l	tt8_base+4*248,tt8_sky
	lea	tt8_hits,a0
	moveq	#6-1,d0
.h:	clr.l	(a0)+
	dbra	d0,.h
	lea	tt8_shadow,a0			; (the planes and their shadow : black, index 0)
	move.w	#64000/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	move.l	#64000+16,d0			; the planes (any memory : copied by tt_show)
	move.w	#3,-(sp)
	move.l	d0,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq.s	.f
	add.l	#15,d0
	and.w	#$fff0,d0
	move.l	d0,tt8_planes
	move.l	d0,a0
	move.w	#64000/4-1,d0
.y:	clr.l	(a0)+
	dbra	d0,.y
	bsr	tt8_palette
	moveq	#1,d0
.f:	movem.l	(sp)+,d1-d3/a0-a2
	rts

; tt8_base with this image's colours -> pal_shadow. Keeps every register.
tt8_palette:
	movem.l	d0/a0-a1,-(sp)
	lea	tt8_base,a0
	lea	pal_shadow,a1
	move.w	#256-1,d0
.c:	move.l	(a0)+,(a1)+
	dbra	d0,.c
	move.l	tt8_sky,pal_shadow+4*248
	lea	tt8_hits,a0			; (F9 to FE : the hits' lights, the first one F9)
	lea	pal_shadow+4*$f9,a1
	moveq	#6-1,d0
.h:	tst.l	(a0)
	beq.s	.n
	move.l	(a0),(a1)
.n:	addq.l	#4,a0
	addq.l	#4,a1
	dbra	d0,.h
	movem.l	(sp)+,d0/a0-a1
	rts

; a0 = a screen of the program (320 x 200 indexes) : shown at the next VBL. Destroys d0-d2/a0-a1 (as show_screen).
fl_show:
	movem.l	d3-d7/a2-a6,-(sp)
	move.l	a0,tt8_src
	clr.w	tt8_y
.line:	move.w	tt8_y,d0
	mulu.w	#320,d0
	move.l	tt8_src,a0
	add.l	d0,a0
	lea	tt8_shadow,a1
	add.l	d0,a1
	move.l	tt8_planes,a2
	add.l	d0,a2
	moveq	#0,d0				; the first group changed
.f:	movem.l	(a0,d0.w),d2/d3/d7/a3
	cmp.l	(a1,d0.w),d2
	bne.s	.f1
	cmp.l	4(a1,d0.w),d3
	bne.s	.f1
	cmp.l	8(a1,d0.w),d7
	bne.s	.f1
	cmp.l	12(a1,d0.w),a3
	bne.s	.f1
	add.w	#16,d0
	cmp.w	#320,d0
	blo.s	.f
	bra	.next				; (the line unchanged)
.f1:	move.w	#320-16,d1			; the last
.l:	movem.l	(a0,d1.w),d2/d3/d7/a3
	cmp.l	(a1,d1.w),d2
	bne.s	.l1
	cmp.l	4(a1,d1.w),d3
	bne.s	.l1
	cmp.l	8(a1,d1.w),d7
	bne.s	.l1
	cmp.l	12(a1,d1.w),a3
	bne.s	.l1
	sub.w	#16,d1
	bra.s	.l
.l1:	add.w	#16,d1
	move.w	tt8_y,d2
	lea	tt8_now,a3
	st	(a3,d2.w)
	add.w	d0,a0
	add.w	d0,a1
	add.w	d0,a2
	move.w	d1,d2
	sub.w	d0,d2
	lsr.w	#2,d2
	subq.w	#1,d2
	move.l	a0,a3
.s:	move.l	(a3)+,(a1)+			; (the shadow)
	dbra	d2,.s
	move.l	a2,a1
	move.l	a3,a2				; (the end)
	C2P_MASKS
	bsr	c2p_run
.next:	addq.w	#1,tt8_y
	cmp.w	#200,tt8_y
	blo	.line
	bsr	tt8_present
	bsr	tt8_palette
	movem.l	(sp)+,d3-d7/a2-a6
	rts

; The planes to the hidden TT screen (as falcon.i's tt_show : lines doubled, from TT_TOP) : only the lines changed in this image or
; in the one before (the hidden screen shows that one's lines : the screens in turn) ; then shown at the next VBL (Setscreen).
tt8_present:
	lea	tt8_now,a3
	lea	tt8_prev,a4
	move.l	tt8_planes,a0
	move.l	tt_hidden,a1
	lea	TT_TOP*TT_LINE(a1),a1
	moveq	#0,d0
.y:	move.b	(a3,d0.w),d1
	or.b	(a4,d0.w),d1
	move.b	(a3,d0.w),(a4,d0.w)
	sf	(a3,d0.w)
	tst.b	d1
	beq.s	.n
	movem.l	d0/a0-a1/a3-a4,-(sp)
	moveq	#320/40-1,d0
.c:	movem.l	(a0)+,d1-d7/a2-a4		; (40 bytes)
	movem.l	d1-d7/a2-a4,(a1)
	movem.l	d1-d7/a2-a4,TT_LINE(a1)
	lea	40(a1),a1
	dbra	d0,.c
	movem.l	(sp)+,d0/a0-a1/a3-a4
.n:	lea	320(a0),a0
	lea	2*TT_LINE(a1),a1
	addq.w	#1,d0
	cmp.w	#200,d0
	blo.s	.y
	move.l	tt_hidden,a0
	move.l	tt_visible,tt_hidden
	move.l	a0,tt_visible
	move.w	#-1,-(sp)			; Setscreen(-1, a0, -1)
	move.w	#-1,-(sp)
	move.l	a0,-(sp)
	move.l	#-1,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	rts

; The death's fade (de_fade, 0x40220 : each component towards black, one step a retrace) : the palette's, DE_FADES steps of 2 VBLs ;
; then the hidden screen black, shown, and the palette again. Keeps every register.
tt8_fade:
	movem.l	d0-d7/a0-a4,-(sp)
	moveq	#DE_FADES-1,d7
.s:	lea	pal_shadow,a0
	move.w	#256*4-1,d1
.c:	move.b	(a0),d0
	sub.b	#$20,d0
	bcc.s	.k
	moveq	#0,d0
.k:	move.b	d0,(a0)+
	dbra	d1,.c
	bsr	vsync
	bsr	vsync
	dbra	d7,.s
	move.l	screen_back,a0			; (black : index 0)
	move.w	#SCR_SIZE/4-1,d0
.b:	clr.l	(a0)+
	dbra	d0,.b
	move.l	tt8_base+4*248,tt8_sky		; (palette after the fade : the colours of the start)
	lea	tt8_hits,a0
	moveq	#6-1,d0
.h:	clr.l	(a0)+
	dbra	d0,.h
	bsr	de_flip			; (the picture black : the palette given back with it)
	bsr	vsync
	move.l	slot_back,a0
	move.w	#-1,(a0)
	move.l	slot_front,a0
	move.w	#-1,(a0)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

	section	bss
tt8_src:	ds.l	1
tt8_planes:	ds.l	1
tt8_y:		ds.w	1
tt8_sky:	ds.l	1		; colour 248 of the image being drawn (Videl's format)
tt8_hits:	ds.l	6		; F9 to FE (0 : tt8_base's)
tt8_base:	ds.l	256		; P_PAL16's colours
tt8_ident:	ds.w	256		; P_PAL16 from tt8_init : the indexes
tt8_shadow:	ds.b	64000		; the last image put into the planes
tt8_now:	ds.b	200		; the lines changed in this image
tt8_prev:	ds.b	200		; in the one before
	section	text
