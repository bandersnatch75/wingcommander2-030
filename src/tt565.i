; tt565.i - the flight on a TT (no true colour) : the program draws in 16-bit true colour as on the Falcon (P_PAL16's colours, and the
; installer's pieces made from them), each image shown is turned back into the palette's indexes (tt_inv : 64 KB, RGB565 -> index,
; built from P_PAL16 : the 256 colours, the first index of a colour kept), then to 8 planes (c2p_kalms.i) and copied by tt_show
; (falcon.i : its lines doubled, TT low). The palette : P_PAL16 into pal_shadow (tt_vbl). A colour not in P_PAL16 shows as index 0.
; After falcon.i (machine_tt, tt_show, pal_shadow) ; pp_tab (P_PAL16).

	section	text
	include	"c2p_kalms.i"
; After pp_init : the buffers, the inverse table, the palette. Nothing on a Falcon. -> Z = 1 : no memory (a TT).
tt565_init:
	tst.w	machine_tt
	bne.s	.tt
	moveq	#1,d0
	rts
.tt:	movem.l	d1-d3/a0-a2,-(sp)
	move.l	#$10000+2*64000+16,d0		; (inverse table, chunky, planes : any memory)
	move.w	#3,-(sp)
	move.l	d0,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq	.f
	add.l	#15,d0
	and.w	#$fff0,d0
	move.l	d0,tt_inv
	add.l	#$10000,d0
	move.l	d0,tt_chunky
	add.l	#64000,d0
	move.l	d0,tt_planes
	move.l	tt_inv,a0			; (index 0 for a colour not in the palette)
	move.w	#$10000/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	move.l	tt_inv,a0
	move.l	pp_tab+P_PAL16,a1
	move.w	#255,d1				; (from the last : the first index of a colour wins)
	moveq	#0,d0
.i:	move.w	(a1,d1.w*2),d0
	move.b	d1,(a0,d0.l)
	dbra	d1,.i
	bsr	tt565_palette
	moveq	#1,d0
.f:	movem.l	(sp)+,d1-d3/a0-a2
	rts

; P_PAL16 -> pal_shadow (Videl's format : RRRRRRxx GGGGGGxx 00000000 BBBBBBxx ; tt_vbl keeps 4 bits a component). Keeps every register.
tt565_palette:
	movem.l	d0-d3/a0-a1,-(sp)
	move.l	pp_tab+P_PAL16,a0
	lea	pal_shadow,a1
	move.w	#255,d3
.p:	move.w	(a0)+,d0
	move.w	d0,d1				; R
	and.w	#$f800,d1
	moveq	#0,d2
	move.w	d1,d2
	swap	d2				; R5 << 27
	moveq	#0,d1			; G6 << 18
	move.w	d0,d1
	and.w	#$07e0,d1
	lsl.l	#8,d1
	lsl.l	#5,d1
	or.l	d1,d2
	and.w	#$001f,d0			; B
	lsl.w	#3,d0
	or.w	d0,d2
	move.l	d2,(a1)+
	dbra	d3,.p
	movem.l	(sp)+,d0-d3/a0-a1
	rts

; a0 = a screen of the program (RGB565) : shown at the next VBL (show_screen ; a TT : through the indexes and the planes). Keeps every
; register but d0-d2/a0-a1 (as show_screen).
fl_show:
	tst.w	machine_tt
	beq	show_screen
	movem.l	d3-d7/a2-a6,-(sp)
	move.l	tt_chunky,a1
	move.l	tt_inv,a2
	moveq	#0,d0
	move.w	#64000/16-1,d1
.c:	rept	16
	move.w	(a0)+,d0
	move.b	(a2,d0.l),(a1)+
	endr
	dbra	d1,.c
	move.l	tt_chunky,a0
	move.l	tt_planes,a1
	lea	64000(a0),a2
	C2P_MASKS
	bsr	c2p_run
	move.l	tt_planes,a0
	bsr	tt_show
	movem.l	(sp)+,d3-d7/a2-a6
	rts

; The death's fade on a TT (de_fade's colours are not in the palette) : pal_shadow's components towards black, DE_FADES steps of 2 VBLs,
; the hidden screen black, shown, then the palette again. Keeps every register.
tt565_fade:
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
	move.l	screen_back,a0			; (black : RGB565 0)
	move.w	#SCR_SIZE/4-1,d0
.b:	clr.l	(a0)+
	dbra	d0,.b
	bsr	de_flip
	bsr	vsync
	bsr	tt565_palette
	move.l	slot_back,a0
	move.w	#-1,(a0)
	move.l	slot_front,a0
	move.w	#-1,(a0)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

	section	bss
tt_inv:		ds.l	1
tt_chunky:	ds.l	1
tt_planes:	ds.l	1
	section	text
