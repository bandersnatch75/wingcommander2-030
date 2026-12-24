; navmap.i - the navigation map of the flight (WC2.EXE's overlay 0x32e10, its main 0x34599 : a second N while screen 1 shows
; COMP NAVIGATION, 0xd694 mode 5). Model : tools-py/wc/navmap.py (0 pixel against the original). The original's screen (A000)
; and its map's window (B3F8, 260 x 156) are 8-bit pages here (nm_scr, nm_win : 320 bytes a line), their descriptors ours
; (D_*) ; the text contexts (C6C6 the panel, font 1 ; C6B4 the names, font 2) ours too (CT_*) ; the PC's fields it reads in the
; flight's state (a5), in the 68000's order (state68.NAVMAP). Shown in true colour (P_PAL16), the rows that changed.
; Drawing : navdraw.i (TM.DRV). Data : make_fly.navmap_data (P_MAPFRAME, P_MAPBACK, P_ARROW, P_SECTORS), P_VFONT, P_FONT.

D_BASE		equ	0		; descriptor : the pixels (320 bytes a line), x0, y0, x1, y1
D_X0		equ	4
D_Y0		equ	6
D_X1		equ	8
D_Y1		equ	10
CT_DESC		equ	0		; text context : its descriptor, x, y, font, colours 1 and 2, alignment
CT_X		equ	4
CT_Y		equ	6
CT_FONT		equ	8
CT_C1		equ	12
CT_C2		equ	13
CT_ALIGN	equ	14

NM_POINTS	equ	$44EB		; the points, 26 bytes : +0 x, +2 y (the map's), +5 type, +7 sector or pilot, +9 flags, +A name,
NM_REC		equ	26		;  +C note, +E position (3 longs)
NM_N		equ	$44E1
NM_CHOICE	equ	$44E2
NM_ORDER	equ	$44E3
NM_POINT	equ	$4426
NM_SECTORS	equ	$71DC		; 101 bytes : +1E in use, +1F position, +2D its system's sector, +51 its pilots (10 words)
NM_PILOTS	equ	$75CE		; 60 bytes : +15 kind, +1B the mission's type, +1E position, +31 radius, +37 gone
NM_MAPPED	equ	$7F4E
NM_SCALE	equ	$7F50
NM_SHAPES	equ	$7F52		; by type, 10 bytes : shape, size, colours of the dot, of the shape, of the name (pointers)
NM_NNAMES	equ	$7FCE
NM_NBOXES	equ	$7FD0
NM_KINDS	equ	$7FD4		; the missions' types (string pointers)
NM_NAMES	equ	$C554		; 8 bytes : x, y, colour, string
NM_CX		equ	$C5F4
NM_CY		equ	$C5F6
NM_SYSTEM	equ	$C5F8
NM_LABEL	equ	$C5FA		; per point : its name's number
NM_XMAX		equ	$C60A
NM_YMAX		equ	$C60C
NM_XMIN		equ	$C60E
NM_YMIN		equ	$C610
NM_BOXES	equ	$C612		; 8 bytes : x0, y0, x1, y1
NM_SHOWN	equ	$C6B2		; the system's sector shown
NM_STARS	equ	$C0D0		; 25h bytes (PC order) : +1 x, +9 z, +10 name ; +24 0 : the end

NMRW		macro			; a word in the PC's order -> \2
	move.w	\1,\2
	ror.w	#8,\2
	endm
NMRL		macro			; a long in the PC's order -> \2
	move.l	\1,\2
	ror.w	#8,\2
	swap	\2
	ror.w	#8,\2
	endm

NMC		macro			; a colour of the table 8A82 -> \1 (a byte, zero-extended)
	moveq	#0,\2
	move.b	\1(a5),\2
	endm

; --- entry (0x34599) ---------------------------------------------------------------------------------------------------------
; The map, until Return, Space, a click or Escape ; the flight's screen given back to draw whole. Keeps every register.
nm_map:
	movem.l	d0-d7/a0-a6,-(sp)
	lea	$d0f0(a5),a0		; (the cursor's state : given back)
	lea	nm_cursor_save,a1
	moveq	#29-1,d0
.sv:	move.b	(a0)+,(a1)+
	dbra	d0,.sv
	move.b	NM_CHOICE(a5),nm_entry
	bsr	nm_start
	moveq	#0,d7			; (a point offered ?)
	moveq	#0,d6
.of:	cmp.b	NM_N(a5),d6
	bge.s	.of2
	move.w	d6,d0
	bsr	nm_a37f
	bne.s	.of1
	move.w	d6,d0
	bsr	nm_in_sector
	beq.s	.of1
	moveq	#1,d7
.of1:	addq.w	#1,d6
	bra.s	.of
.of2:	tst.w	d7
	beq	.end			; (the original : a message, "no navigation data", left out)
	bsr	nm_cursor_point
	bsr	enable_mouse		; (the flight : the joystick only)
	bsr	kb_flush
	clr.l	mouse_dx
	st	nm_held
	clr.w	nm_escape
	move.l	$4ba.w,nm_clock0
	move.b	NM_CHOICE(a5),nm_last
	st	nm_whole
.loop:	move.b	NM_CHOICE(a5),d0
	cmp.b	nm_last,d0
	beq.s	.same
	move.b	d0,nm_last
	PLAY	$608,#$40,1,1
	bsr	nm_panel
.same:	bsr	nm_loop_draw
	bsr	nm_present
	bsr	nm_input		; -> d0 : 1 the end
	tst.w	d0
	bne.s	.out
	bsr	nm_hover
	bra.s	.loop
.out:	pea	ikbd_cmd_joy		; (Ikbdws : the joystick again, its state asked)
	clr.w	-(sp)
	move.w	#25,-(sp)
	trap	#14
	addq.l	#8,sp
	bsr	ikbd_resync
	tst.w	nm_escape
	beq.s	.end
	move.b	nm_entry,d0
	move.b	d0,NM_CHOICE(a5)
	ext.w	d0
	bsr	nm_a538
.end:	PLAY	$608,#$40,1,1
	lea	nm_cursor_save,a0
	lea	$d0f0(a5),a1
	moveq	#29-1,d0
.rs:	move.b	(a0)+,(a1)+
	dbra	d0,.rs
	move.l	slot_front,a0		; the flight's image drawn whole again (flyscene.i)
	move.w	#-1,(a0)
	move.l	slot_back,a0
	move.w	#-1,(a0)
	bsr	clock50			; (the time of the map : no steps due for it)
	move.l	d0,clock_last
	bsr	kb_flush
	clr.l	mouse_dx
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; 0x34599 up to its loop : the frame (COCKPIT.VGA block 1) over the screen filled, the window (0x34291 : the points of pilots at their
; places, 0xa683), the panel (0x344de).
nm_start:
	bsr	nm_desc
	lea	nm_d_scr,a0
	NMC	$8a82,d0
	bsr	nm_fill
	moveq	#0,d1
	moveq	#0,d2
	move.l	pp_tab+P_MAPFRAME,a1
	bsr	nm_image
	move.w	NM_SYSTEM(a5),NM_SHOWN(a5)
	lea	nm_d_win,a0
	NMC	$8a82,d0
	bsr	nm_fill
	moveq	#0,d7
.p:	cmp.b	NM_N(a5),d7
	bge.s	.pe
	move.w	d7,d0
	bsr	nm_ab1f
	beq.s	.pn
	move.w	d7,d0
	mulu.w	#NM_REC,d0
	lea	NM_POINTS+14(a5,d0.l),a1
	move.b	NM_POINTS+7(a5,d0.l),d1
	ext.w	d1
	MCALL	a_where_is
.pn:	addq.w	#1,d7
	bra.s	.p
.pe:	bra	nm_panel

; the screen's and the window's descriptors (B3C6, B3F8)
nm_desc:
	lea	nm_d_scr,a0
	move.l	#nm_scr,D_BASE(a0)
	bsr.s	nm_full
	lea	nm_d_win,a0
	move.l	#nm_win,D_BASE(a0)
	move.l	#$00000000,D_X0(a0)
	move.l	#$0103009b,D_X1(a0)
	rts

; a0 = descriptor : its clipping the whole screen
nm_full:
	move.l	#$00000000,D_X0(a0)
	move.l	#$013f00c7,D_X1(a0)
	rts

; --- the panel and the map (0x344de, 0x3409c) -----------------------------------------------------------------------------------
nm_panel:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	nm_d_scr,a0
	move.l	#$001e0016,D_X0(a0)
	move.l	#$012100b1,D_X1(a0)
	bsr	nm_screen
	lea	nm_d_scr,a0
	bsr	nm_full
	st	nm_whole
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; 0x3409c (the title 8172, 1) : the panel's texts, the flight path, the map, the place ; the window copied to the screen's corner
nm_screen:
	lea	nm_d_win,a0
	NMC	$8a82,d0
	bsr	nm_fill
	move.l	#$009b0002,D_X0(a0)
	move.l	#$0103009b,D_X1(a0)
	lea	nm_c_panel,a1
	move.l	a0,CT_DESC(a1)
	move.l	pp_tab+P_VFONT,CT_FONT(a1)
	move.b	$8a88(a5),CT_C1(a1)
	move.b	$8a82(a5),CT_C2(a1)
	clr.b	CT_ALIGN(a1)
	clr.l	CT_X(a1)
	move.l	a1,nm_ctx
	moveq	#0,d0
	lea	$80e1(a5),a0
	bsr	nm_para
	moveq	#2,d0
	lea	$80e3(a5),a0
	lea	$8172(a5),a1		; ("ConFed Nav Scan")
	move.l	a1,nm_args
	bsr	nm_para
	moveq	#0,d0			; the system's sector file (P_SECTORS : C9AE)
	move.l	pp_tab+P_SECTORS,a1
	NMRW	$c9ae(a5),d1
	cmp.w	#10,d1
	bhs.s	.ns
	move.l	(a1,d1.w*4),d1
	beq.s	.ns
	add.l	d1,a1
	move.l	a1,nm_args
	lea	$80e8(a5),a0
	bsr	nm_para
.ns:	lea	$c1c6(a5),a1
	move.l	a1,nm_args
	lea	$80f4(a5),a0
	bsr	nm_para
	moveq	#2,d0
	lea	$bea2(a5),a1
	move.l	a1,nm_args
	lea	$8101(a5),a0
	bsr	nm_para
	move.w	$c1b4(a5),d1		; the mission's type (75E9 + 60 C1B4)
	muls.w	#60,d1
	move.w	NM_PILOTS+$1b(a5,d1.l),d1
	move.w	NM_KINDS(a5,d1.w*2),d1
	bsr	nm_near
	move.l	a1,nm_args
	lea	$8109(a5),a0
	bsr	nm_para
	moveq	#2,d0
	lea	$8111(a5),a0
	bsr	nm_para
	moveq	#0,d0
	move.b	NM_POINT(a5),d0
	ext.w	d0
	bsr	nm_note
	move.l	a1,nm_args
	moveq	#0,d0
	lea	$8119(a5),a0
	bsr	nm_para
	bsr	nm_flight_path
	moveq	#1,d0
	bsr	nm_map_draw
	lea	nm_d_win,a0
	move.l	#$00000000,D_X0(a0)
	move.l	#$0103009b,D_X1(a0)
	move.l	#nm_c_panel,nm_ctx
	lea	nm_args,a1		; the place : the words 56FE to 5702 (x's low and high words, y's low word)
	move.l	#8,(a1)+
	move.l	#$8e,(a1)+
	moveq	#0,d0
	move.w	O_POS+2(a5),d0
	move.l	d0,(a1)+
	move.w	O_POS(a5),d0
	move.l	d0,(a1)+
	move.w	O_POS+6(a5),d0
	move.l	d0,(a1)+
	moveq	#0,d0
	lea	$811d(a5),a0
	bsr	nm_para
	lea	nm_d_win,a0		; (DEE6)
	lea	nm_d_scr,a1
	bra	nm_copy

; d1.w = an address of the PC's DS -> a1
nm_near:
	and.l	#$ffff,d1
	lea	(a5,d1.l),a1
	rts

; 0x3402a : d0.w = point -> a1 = its note (7FEE : not in the sector shown ; '?' : after it ; '.' : nothing)
nm_note:
	move.w	d0,-(sp)
	bsr	nm_in_sector
	movem.w	(sp)+,d0		; (the flags kept)
	beq.s	.out
	mulu.w	#NM_REC,d0
	move.w	NM_POINTS+12(a5,d0.l),d1
	bsr	nm_near
	cmp.b	#'?',(a1)
	bne.s	.d
	addq.l	#1,a1
	rts
.d:	cmp.b	#'.',(a1)
	bne.s	.r
.e:	tst.b	(a1)+
	bne.s	.e
	subq.l	#1,a1
.r:	rts
.out:	move.w	#$7fee,d1
	bra	nm_near

; 0x33fd8 : "MISSION FLIGHT PATH" by the first point not reached, "HOME BASE" by the last, if chosen
nm_flight_path:
	moveq	#0,d7
.f:	cmp.b	NM_N(a5),d7
	bge.s	.g
	move.w	d7,d0
	bsr	nm_a1f9
	bne.s	.n
	move.w	d7,d0
	bsr	nm_a37f
	beq.s	.g
.n:	addq.w	#1,d7
	bra.s	.f
.g:	move.l	nm_ctx,a1
	move.l	CT_DESC(a1),a0
	move.w	D_X0(a0),CT_X(a1)
	move.w	#$78,CT_Y(a1)
	lea	$80c3(a5),a2
	bsr.s	.one
	move.b	NM_N(a5),d7
	ext.w	d7
	subq.w	#1,d7
	lea	$80d7(a5),a2
.one:	move.b	NM_CHOICE(a5),d0	; (0x33fa2)
	ext.w	d0
	cmp.w	d7,d0
	bne.s	.r
	move.l	a2,a0
	moveq	#0,d0
	NMC	$8a85,d1
	bsr	nm_para_c
	lea	$80c1(a5),a0
	moveq	#0,d0
	NMC	$8a85,d1
	bra	nm_para_c
.r:	rts

; --- the map (0x33b89) --------------------------------------------------------------------------------------------------------
; d0.w : 1 : the player, his name
nm_map_draw:
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	d0,-(sp)
	lea	nm_d_win,a0
	move.l	#$00010001,D_X0(a0)
	move.l	#$0099008a,D_X1(a0)
	moveq	#1,d1
	moveq	#1,d2
	move.l	pp_tab+P_MAPBACK,a1
	bsr	nm_image
	move.l	#$00020002,D_X0(a0)
	move.l	#$00980089,D_X1(a0)
	lea	nm_c_names,a1
	move.l	a0,CT_DESC(a1)
	move.l	pp_tab+P_FONT,CT_FONT(a1)
	move.b	$8a88(a5),CT_C1(a1)
	st	CT_C2(a1)
	clr.b	CT_ALIGN(a1)
	move.l	a1,nm_ctx
	clr.w	NM_NNAMES(a5)
	clr.w	NM_NBOXES(a5)
	bsr	nm_scale
	bsr	nm_stars
	moveq	#0,d7			; the areas of asteroids and mines of the sectors shown
.s:	move.w	d7,d0
	mulu.w	#101,d0
	lea	NM_SECTORS(a5,d0.l),a3
	tst.b	$1e(a3)
	beq.s	.sn
	move.b	$2d(a3),d0
	ext.w	d0
	cmp.w	NM_SHOWN(a5),d0
	bne.s	.sn
	moveq	#0,d6
.k:	move.w	$51(a3,d6.w*2),d0
	cmp.w	#-1,d0
	beq.s	.kn
	muls.w	#60,d0
	lea	NM_PILOTS(a5,d0.l),a4
	move.w	$15(a4),d0
	move.l	#$8a90,d1
	move.w	#$8023,d2
	cmp.w	#5,d0
	beq.s	.a
	move.l	#$8a86,d1
	move.w	#$802d,d2
	cmp.w	#6,d0
	bne.s	.kn
.a:	bsr	nm_area
.kn:	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.k
.sn:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.s
	moveq	#0,d7			; the points
.p:	cmp.b	NM_N(a5),d7
	bge	.pe
	move.w	d7,d0
	mulu.w	#NM_REC,d0
	lea	NM_POINTS(a5,d0.l),a3
	move.w	d7,d0
	bsr	nm_ab1f
	beq.s	.p1
	move.b	7(a3),d0
	ext.w	d0
	muls.w	#60,d0
	tst.b	NM_PILOTS+$37(a5,d0.l)
	bne	.pn
	move.w	d7,d0
	bsr	nm_a21c
	bne	.pn
.p1:	move.w	(a3),d0
	move.w	2(a3),d1
	bsr	nm_32e94
	movem.w	d0-d1,nm_xy
	move.w	d7,d0
	bsr	nm_a37f
	bne	.pn
	move.w	d7,d0
	bsr	nm_in_sector
	beq	.pn
	move.w	5(a3),d0
	mulu.w	#10,d0
	lea	NM_SHAPES(a5,d0.l),a4
	move.w	d7,d0
	bsr	nm_a1f9
	bne.s	.dot
	movem.w	nm_xy,d0-d1
	move.w	4(a4),d3
	bsr	nm_byte
	move.w	d3,d2
	lea	nm_d_win,a0
	bsr	nm_point
.dot:	move.w	(a4),d4
	subq.w	#1,d4
	cmp.w	#3,d4
	bhi.s	.lab
	movem.w	nm_xy,d0-d1
	move.w	2(a4),d2
	move.w	6(a4),d3
	bsr	nm_byte
	moveq	#1,d5
	lea	nm_shapes,a0
	move.l	(a0,d4.w*4),a0
	jsr	(a0)
.lab:	move.w	8(a4),d3
	bsr	nm_byte
	move.b	NM_POINT(a5),d0
	ext.w	d0
	cmp.w	d7,d0
	bne.s	.c
	NMC	$8a85,d3
.c:	move.w	NM_NNAMES(a5),NM_LABEL(a5,d7.w*2)
	move.w	d7,d0
	bsr	nm_a2e1			; -> d1.w its name
	move.w	d3,d2
	move.w	d1,d3
	movem.w	nm_xy,d0-d1
	move.w	d7,d4
	move.b	7(a3),d5
	ext.w	d5
	bsr	nm_335ed
.pn:	addq.w	#1,d7
	bra	.p
.pe:	move.w	(sp)+,d0
	beq.s	.names
	move.w	NM_SHOWN(a5),d0
	cmp.w	NM_SYSTEM(a5),d0
	bne.s	.names
	NMC	$8a83,d2
	moveq	#1,d5
	bsr	nm_player
	move.l	O_POS(a5),d0
	move.l	O_POS+8(a5),d1
	bsr	nm_32ec7
	NMC	$8a8c,d2
	move.w	#$465b,d3
	bsr	nm_label
.names:	bsr	nm_names
	lea	nm_d_win,a0
	move.l	#$00000000,D_X0(a0)
	move.l	#$0103009b,D_X1(a0)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; d3.w = an address of the PC's DS (a colour) -> d3.w its byte
nm_byte:
	move.l	d0,-(sp)
	moveq	#0,d0
	move.w	d3,d0
	moveq	#0,d3
	move.b	(a5,d0.l),d3
	move.l	(sp)+,d0
	rts

nm_shapes:	dc.l	nm_square,nm_oval,nm_triangle,nm_cross

; --- the map's coordinates ----------------------------------------------------------------------------------------------------
; 0x32ec7 : d0.l = x, d1.l = z -> d0.w, d1.w the map's (/ 100 >> 8 ; mapped by 0x32e94 once the scale is known)
nm_32ec7:
	divs.l	#100,d0
	asr.l	#8,d0
	divs.l	#100,d1
	asr.l	#8,d1
	tst.w	NM_MAPPED(a5)
	bne.s	nm_32e94
	rts
; 0x32e94 : d0.w, d1.w -> (x - CX) / scale + 4Bh, 43h - (y - CY) / scale
nm_32e94:
	sub.w	NM_CX(a5),d0
	ext.l	d0
	divs.w	NM_SCALE(a5),d0
	add.w	#$4b,d0
	sub.w	NM_CY(a5),d1
	ext.l	d1
	divs.w	NM_SCALE(a5),d1
	neg.w	d1
	add.w	#$43,d1
	rts

; 0x32f1a : d0.w, d1.w : the extent
nm_extend:
	cmp.w	NM_XMIN(a5),d0
	bge.s	.a
	move.w	d0,NM_XMIN(a5)
.a:	cmp.w	NM_XMAX(a5),d0
	ble.s	.b
	move.w	d0,NM_XMAX(a5)
.b:	cmp.w	NM_YMIN(a5),d1
	bge.s	.c
	move.w	d1,NM_YMIN(a5)
.c:	cmp.w	NM_YMAX(a5),d1
	ble.s	.d
	move.w	d1,NM_YMAX(a5)
.d:	rts

; 0x32f94 : the points' (those of pilots at their ships) and the player's extent -> the centre, the scale (100 if 0)
nm_scale:
	clr.w	NM_MAPPED(a5)
	move.w	NM_POINTS(a5),d0
	move.w	d0,NM_XMIN(a5)
	move.w	d0,NM_XMAX(a5)
	move.w	NM_POINTS+2(a5),d0
	move.w	d0,NM_YMIN(a5)
	move.w	d0,NM_YMAX(a5)
	moveq	#0,d7
.l:	cmp.b	NM_N(a5),d7
	bge.s	.p
	move.w	d7,d0
	mulu.w	#NM_REC,d0
	lea	NM_POINTS(a5,d0.l),a3
	move.w	d7,d0
	bsr	nm_ab1f
	beq.s	.x
	move.b	7(a3),d1
	ext.w	d1
	MCALL	a_ship_of
	bmi.s	.x
	SVEC	O_POS,d0,a0
	lea	14(a3),a1
	bsr	v_copy
.x:	move.l	14(a3),d0
	move.l	22(a3),d1
	bsr	nm_32ec7
	move.w	d0,(a3)
	move.w	d1,2(a3)
	bsr	nm_extend
	addq.w	#1,d7
	bra.s	.l
.p:	move.l	O_POS(a5),d0
	move.l	O_POS+8(a5),d1
	bsr	nm_32ec7
	bsr	nm_extend
	move.w	NM_XMAX(a5),d2
	sub.w	NM_XMIN(a5),d2		; di
	move.w	NM_YMAX(a5),d3
	sub.w	NM_YMIN(a5),d3		; v2
	move.w	d2,d0
	ext.l	d0
	divs.w	#2,d0
	add.w	NM_XMIN(a5),d0
	move.w	d0,NM_CX(a5)
	move.w	d3,d0
	ext.l	d0
	divs.w	#2,d0
	add.w	NM_YMIN(a5),d0
	move.w	d0,NM_CY(a5)
	move.w	d2,d0
	ext.l	d0
	divs.w	#2,d0
	add.w	d2,d0
	ext.l	d0
	divs.w	#$96,d0
	move.w	d3,d1
	ext.l	d1
	divs.w	#2,d1
	add.w	d3,d1
	ext.l	d1
	divs.w	#$87,d1
	cmp.w	d1,d0
	bge.s	.m
	move.w	d1,d0
.m:	tst.w	d0
	bne.s	.e
	moveq	#100,d0
.e:	move.w	d0,NM_SCALE(a5)
	move.w	#1,NM_MAPPED(a5)
	rts

; --- the labels : where they cross no box taken (the shapes, the labels before ; 0x332ec to 0x336ac) ------------------------------
; 0x332ec : d0-d3 = x, y, w, h -> Z = 0 : inside the map (x, y > 0, x + w < 96h, y + h < 87h). Keeps all but d0.
nm_inside:
	tst.w	d0
	ble.s	.n
	tst.w	d1
	ble.s	.n
	add.w	d2,d0
	cmp.w	#$96,d0
	bge.s	.n
	move.w	d1,d0
	add.w	d3,d0
	cmp.w	#$87,d0
	bge.s	.n
	moveq	#1,d0
	rts
.n:	moveq	#0,d0
	rts

; 0x3331e : d0-d3 = x, y, w, h -> Z = 0 : inside, no point of a box taken. Keeps d1-d3.
nm_free:
	movem.l	d4-d7/a0,-(sp)
	movem.w	d0-d3,-(sp)
	bsr	nm_inside
	movem.w	(sp)+,d4-d7		; x, y, w, h
	tst.w	d0
	beq.s	.r
	lea	NM_BOXES(a5),a0
	moveq	#0,d3
.k:	cmp.w	NM_NBOXES(a5),d3
	bge.s	.ok
	move.w	d4,d1			; xx
.x:	move.w	d4,d0
	add.w	d6,d0
	cmp.w	d1,d0
	ble.s	.kn
	move.w	d5,d2			; yy
.y:	move.w	d5,d0
	add.w	d7,d0
	cmp.w	d2,d0
	ble.s	.xn
	cmp.w	(a0),d1
	blt.s	.yn
	cmp.w	4(a0),d1
	bgt.s	.yn
	cmp.w	2(a0),d2
	blt.s	.yn
	cmp.w	6(a0),d2
	bgt.s	.yn
	moveq	#0,d0
	bra.s	.r
.yn:	addq.w	#1,d2
	bra.s	.y
.xn:	addq.w	#1,d1
	bra.s	.x
.kn:	addq.w	#1,d3
	addq.l	#8,a0
	bra.s	.k
.ok:	moveq	#1,d0
.r:	move.w	d5,d1
	move.w	d6,d2
	move.w	d7,d3
	movem.l	(sp)+,d4-d7/a0
	tst.w	d0
	rts

; 0x333ac : d0-d3 = x, y, w, h : a box taken. Keeps all.
nm_take:
	movem.l	d4/a0,-(sp)
	move.w	NM_NBOXES(a5),d4
	lea	NM_BOXES(a5,d4.w*8),a0
	move.w	d0,(a0)+
	move.w	d1,(a0)+
	move.w	d0,d4
	add.w	d2,d4
	move.w	d4,(a0)+
	move.w	d1,d4
	add.w	d3,d4
	move.w	d4,(a0)
	addq.w	#1,NM_NBOXES(a5)
	movem.l	(sp)+,d4/a0
	rts

; 0x33400 : d0-d2 = x, y, w, d3 = force -> Z = 0 : the name there (free, or inside if forced). Keeps d1-d3.
nm_try:
	movem.l	d1-d5,-(sp)
	move.w	d0,d4
	move.w	d3,d5
	moveq	#6,d3
	bsr	nm_free
	bne.s	.o
	tst.w	d5
	beq.s	.n
	move.w	d4,d0
	bsr	nm_inside
	beq.s	.n
.o:	move.w	NM_NNAMES(a5),d0
	lea	NM_NAMES(a5,d0.w*8),a0
	move.w	d4,(a0)
	move.w	d1,2(a0)
	moveq	#1,d0
	bra.s	.r
.n:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d5
	tst.w	d0
	rts

; 0x3345e : d0.w, d1.w = x, y, d2.w = colour, d3.w = string (DS) : the name near (x, y) : right, below centred, left, below, above
; centred, further and further (12 tries ; at the last, inside even if taken). Keeps all.
nm_label:
	movem.l	d0-d7/a0-a1,-(sp)
	move.w	d0,d4			; x
	move.w	d1,d5			; y
	move.w	d3,d1
	bsr	nm_near
	moveq	#-1,d6
.n:	addq.w	#1,d6
	tst.b	(a1)+
	bne.s	.n
	lsl.w	#2,d6
	addq.w	#2,d6			; w
	move.w	NM_NNAMES(a5),d0
	lea	NM_NAMES(a5,d0.w*8),a0
	move.w	d2,4(a0)
	move.w	d3,6(a0)
	moveq	#-1,d7			; try
.t:	addq.w	#1,d7
	moveq	#0,d3
	cmp.w	#12,d7
	bne.s	.f
	moveq	#1,d3
.f:	move.w	d4,d0			; right (never forced)
	add.w	d7,d0
	addq.w	#4,d0
	move.w	d5,d1
	move.w	d6,d2
	move.w	d3,-(sp)
	moveq	#0,d3
	bsr	nm_try
	movem.w	(sp)+,d3		; (Z kept : movem does not change the flags)
	bne.s	.ok
	move.w	d6,d0			; below, centred
	ext.l	d0
	divs.w	#2,d0
	neg.w	d0
	add.w	d4,d0
	move.w	d5,d1
	add.w	d7,d1
	addq.w	#5,d1
	bsr	nm_try
	bne.s	.ok
	move.w	d4,d0			; left
	sub.w	d6,d0
	subq.w	#3,d0
	sub.w	d7,d0
	move.w	d5,d1
	bsr	nm_try
	bne.s	.ok
	move.w	d4,d0			; below
	move.w	d5,d1
	add.w	d7,d1
	addq.w	#5,d1
	bsr	nm_try
	bne.s	.ok
	move.w	d6,d0			; above, centred
	ext.l	d0
	divs.w	#2,d0
	neg.w	d0
	add.w	d4,d0
	move.w	d5,d1
	sub.w	#9,d1
	sub.w	d7,d1
	bsr	nm_try
	bne.s	.ok
	cmp.w	#12,d7
	bne	.t
.ok:	move.w	NM_NNAMES(a5),d0
	lea	NM_NAMES(a5,d0.w*8),a0
	move.w	(a0),d0
	move.w	2(a0),d1
	move.w	d6,d2
	moveq	#6,d3
	bsr	nm_take
	addq.w	#1,NM_NNAMES(a5)
	movem.l	(sp)+,d0-d7/a0-a1
	rts

; 0x335ed : d0-d3 = x, y, colour, string, d4.w = count, d5.w = sector (-1 : none) : the label, unless a point before it (offered, the
; same sector, of the same kind : 0x3358f) has one
nm_335ed:
	cmp.w	#-1,d5
	beq	nm_label
	movem.l	d0-d7,-(sp)
	move.w	d4,d6
	moveq	#0,d7
.l:	cmp.w	d6,d7
	bge.s	.go
	move.w	d7,d0
	bsr	nm_a37f
	bne.s	.n
	move.w	d7,d0
	mulu.w	#NM_REC,d0
	move.b	NM_POINTS+7(a5,d0.l),d1
	ext.w	d1
	cmp.w	d5,d1
	bne.s	.n
	move.w	d6,d0			; (0x3358f : both of types 0 or 5, or neither)
	bsr	.kind
	move.w	d0,d1
	move.w	d7,d0
	bsr	.kind
	cmp.w	d0,d1
	beq.s	.skip
.n:	addq.w	#1,d7
	bra.s	.l
.go:	movem.l	(sp)+,d0-d7
	bra	nm_label
.skip:	movem.l	(sp)+,d0-d7
	rts
.kind:	mulu.w	#NM_REC,d0
	move.w	NM_POINTS+5(a5,d0.l),d0
	beq.s	.k1
	cmp.w	#5,d0
	beq.s	.k1
	moveq	#0,d0
	rts
.k1:	moveq	#1,d0
	rts

; 0x336ac : the names ("%X%Y%F%s")
nm_names:
	moveq	#0,d7
.l:	cmp.w	NM_NNAMES(a5),d7
	bge.s	.r
	lea	NM_NAMES(a5,d7.w*8),a2
	lea	nm_args,a1
	move.w	(a2)+,d0
	ext.l	d0
	move.l	d0,(a1)+
	move.w	(a2)+,d0
	ext.l	d0
	move.l	d0,(a1)+
	move.w	(a2)+,d0
	ext.l	d0
	move.l	d0,(a1)+
	move.w	(a2),d1
	bsr	nm_near
	move.l	a1,nm_args+12
	lea	$801a(a5),a0
	bsr	nm_printf
	addq.w	#1,d7
	bra.s	.l
.r:	rts

; --- shapes : d0.w, d1.w = x, y, d2.w = size, d3.w = colour, d5.w : 1 its box taken (size < 5), on the names' context's window -----
; 0x337a1 : 2 x 2 points (size 0), else a frame
nm_square:
	movem.l	d0-d7/a0,-(sp)
	move.l	nm_c_names+CT_DESC,a0
	move.w	d3,d6
	tst.w	d2
	bne.s	.f
	move.w	d6,d2
	bsr	nm_point
	addq.w	#1,d0
	bsr	nm_point
	addq.w	#1,d1
	bsr	nm_point
	subq.w	#1,d0
	bsr	nm_point
	subq.w	#1,d1
	moveq	#0,d2
	bra.s	.b
.f:	movem.w	d0-d2,-(sp)
	move.w	d0,d4
	add.w	d2,d4
	move.w	d1,d7
	add.w	d2,d7
	sub.w	d2,d0
	sub.w	d2,d1
	movem.w	d0-d1/d4/d7,p_x
	move.w	d6,p_col
	move.l	a0,p_surf
	bsr	tm_frame
	movem.w	(sp)+,d0-d2
.b:	bsr	nm_box
	movem.l	(sp)+,d0-d7/a0
	rts
; the box of a shape : d0-d2 = x, y, size, d5 = 1
nm_box:
	tst.w	d5
	beq.s	.r
	cmp.w	#5,d2
	bge.s	.r
	movem.l	d0-d3,-(sp)
	sub.w	d2,d0
	sub.w	d2,d1
	add.w	d2,d2
	addq.w	#1,d2
	move.w	d2,d3
	bsr	nm_take
	movem.l	(sp)+,d0-d3
.r:	rts

; 0x336ee : an ellipse's outline (radii size, size x 7 / 8)
nm_oval:
	movem.l	d0-d7/a0,-(sp)
	movem.w	d0-d2,p_x
	move.w	d2,d4
	muls.w	#7,d4
	divs.w	#8,d4
	move.w	d4,p_y2
	move.w	d3,p_col
	move.l	nm_c_names+CT_DESC,p_surf
	movem.w	d0-d2,-(sp)
	bsr	tm_ellipse
	movem.w	(sp)+,d0-d2
	bsr	nm_box
	movem.l	(sp)+,d0-d7/a0
	rts

; 0x338bb : a triangle
nm_triangle:
	movem.l	d0-d7/a0,-(sp)
	move.l	nm_c_names+CT_DESC,p_surf
	move.w	d3,p_col
	move.w	d0,d4			; (x, y - s) - (x + s, y + s)
	move.w	d1,d6
	sub.w	d2,d6
	move.w	d0,d7
	add.w	d2,d7
	move.w	d1,d3
	add.w	d2,d3
	bsr.s	.seg
	move.w	d7,d4			; (x + s, y + s) - (x - s, y + s)
	move.w	d3,d6
	move.w	d0,d7
	sub.w	d2,d7
	bsr.s	.seg
	move.w	d7,d4			; (x - s, y + s) - (x, y - s)
	move.w	d3,d6
	move.w	d0,d7
	move.w	d1,d3
	sub.w	d2,d3
	bsr.s	.seg
	bsr	nm_box
	movem.l	(sp)+,d0-d7/a0
	rts
.seg:	movem.w	d4/d6/d7,p_x
	move.w	d3,p_y2
	movem.l	d0-d7,-(sp)
	bsr	tm_line
	movem.l	(sp)+,d0-d7
	rts

; 0x33907 : a cross
nm_cross:
	movem.l	d0-d7/a0,-(sp)
	move.l	nm_c_names+CT_DESC,p_surf
	move.w	d3,p_col
	move.w	d0,d4
	sub.w	d2,d4
	move.w	d0,d7
	add.w	d2,d7
	move.w	d1,d6
	sub.w	d2,d6
	move.w	d1,d3
	add.w	d2,d3
	movem.w	d4/d6/d7,p_x		; (x - s, y - s) - (x + s, y + s)
	move.w	d3,p_y2
	movem.l	d0-d7,-(sp)
	bsr	tm_line
	movem.l	(sp)+,d0-d7
	movem.w	d4/d3/d7,p_x		; (x - s, y + s) - (x + s, y - s)
	move.w	d6,p_y2
	movem.l	d0-d7,-(sp)
	bsr	tm_line
	movem.l	(sp)+,d0-d7
	bsr	nm_box
	movem.l	(sp)+,d0-d7/a0
	rts

; 0x33a8e : d2.w = colour, d5.w : its box : the player's point and 2 x 2 points, on the names' context's window, from its corner
nm_player:
	movem.l	d0-d7/a0,-(sp)
	move.w	d2,d3
	move.l	O_POS(a5),d0
	move.l	O_POS+8(a5),d1
	bsr	nm_32ec7
	move.l	nm_c_names+CT_DESC,a0
	add.w	D_X0(a0),d0
	add.w	D_Y0(a0),d1
	move.w	d3,d2
	bsr	nm_point
	moveq	#0,d2
	bsr	nm_square
	movem.l	(sp)+,d0-d7/a0
	rts

; 0x33a24 : a4 = a pilot's record (an area), a3 = its sector, d1.l = its colour's address, d2.w = its name : the ellipse, the name
nm_area:
	movem.l	d0-d7/a0-a1,-(sp)
	moveq	#0,d3
	move.b	(a5,d1.l),d3
	move.w	d2,-(sp)
	move.l	$1f(a3),d0
	add.l	$1e(a4),d0
	move.l	$27(a3),d1
	add.l	$26(a4),d1
	bsr	nm_32ec7
	move.w	NM_SCALE(a5),d4
	muls.w	#100,d4
	move.w	$31(a4),d2
	ext.l	d2
	divs.l	d4,d2
	moveq	#1,d5
	bsr	nm_oval
	move.w	d3,d2
	move.w	(sp)+,d3
	bsr	nm_label
	movem.l	(sp)+,d0-d7/a0-a1
	rts

; 0x33af1 : the list C0D0 (the PC's order) : a point, a square, a name
nm_stars:
	lea	NM_STARS(a5),a3
.l:	tst.b	$24(a3)
	beq.s	.r
	NMRL	1(a3),d0
	NMRL	9(a3),d1
	bsr	nm_32ec7
	bsr	nm_32e94
	NMC	$8a8d,d2
	lea	nm_d_win,a0
	bsr	nm_point
	moveq	#2,d2
	NMC	$8a88,d3
	moveq	#1,d5
	bsr	nm_square
	NMC	$8a8e,d2
	lea	$10(a3),a1
	move.l	a1,d3
	sub.l	a5,d3
	moveq	#-1,d5
	bsr	nm_335ed
	lea	$25(a3),a3
	bra.s	.l
.r:	rts

; --- the game's helpers (resident) : d0.w = a point -> d0 = 1 or 0, Z set by it ---------------------------------------------------
; 0xab1f : of type 1 to 4 (a pilot)
nm_ab1f:
	mulu.w	#NM_REC,d0
	move.w	NM_POINTS+5(a5,d0.l),d0
	subq.w	#1,d0
	cmp.w	#3,d0
	bhi.s	nm_no
nm_yes:	moveq	#1,d0
	rts
nm_no:	moveq	#0,d0
	rts
; 0xa1f9 : reached (flags bit 0)
nm_a1f9:
	mulu.w	#NM_REC,d0
	btst	#0,NM_POINTS+9(a5,d0.l)
	bne.s	nm_yes
	bra.s	nm_no
; 0xa1d6 : known (bit 2)
nm_a1d6:
	mulu.w	#NM_REC,d0
	btst	#2,NM_POINTS+9(a5,d0.l)
	bne.s	nm_yes
	bra.s	nm_no
; 0xa21c : bit 1, or type -1
nm_a21c:
	mulu.w	#NM_REC,d0
	btst	#1,NM_POINTS+9(a5,d0.l)
	bne.s	nm_yes
	cmp.w	#-1,NM_POINTS+5(a5,d0.l)
	beq.s	nm_yes
	bra.s	nm_no

; 0xa2e1 : d0.w = point -> d1.w = its name (DS) : NONE beyond the list, UNKNOWN if its note starts with '?' and it is not known
nm_a2e1:
	move.w	#$9f7,d1
	cmp.b	NM_N(a5),d0
	bge.s	.r
	move.w	d0,-(sp)
	mulu.w	#NM_REC,d0
	move.w	NM_POINTS+10(a5,d0.l),d1
	move.w	NM_POINTS+12(a5,d0.l),d0
	and.l	#$ffff,d0
	cmp.b	#'?',(a5,d0.l)
	bne.s	.n
	move.w	(sp),d0
	bsr	nm_a1d6
	bne.s	.n
	move.w	#$9fc,d1
.n:	addq.l	#2,sp
.r:	rts

; 0x41401 : d1.w = pilot -> d0.w = the sector holding him (one in use first ; then down to one not beyond 1), -1. Keeps all else.
nm_sector_of:
	movem.l	d1-d4/a0,-(sp)
	moveq	#-1,d3
	moveq	#0,d4
.s:	move.w	d4,d0
	mulu.w	#101,d0
	lea	NM_SECTORS(a5,d0.l),a0
	moveq	#10-1,d2
.q:	cmp.w	$51(a0,d2.w*2),d1
	dbeq	d2,.q
	bne.s	.n
	cmp.b	#1,$1e(a0)
	beq.s	.here
	cmp.w	#-1,d3
	bne.s	.n
	move.w	d4,d3
.n:	addq.w	#1,d4
	cmp.w	#10,d4
	blo.s	.s
	move.w	d3,d0
	bmi.s	.r
	mulu.w	#101,d3
	lea	NM_SECTORS(a5,d3.l),a0
.up:	cmp.b	#1,$1e(a0)
	ble.s	.r
	lea	-101(a0),a0
	subq.w	#1,d0
	bra.s	.up
.here:	move.w	d4,d0
.r:	movem.l	(sp)+,d1-d4/a0
	rts

; 0x33987 : d0.w = point -> d0 = 1 : in the system's sector shown (C6B2)
nm_in_sector:
	movem.l	d1/a0,-(sp)
	mulu.w	#NM_REC,d0
	lea	NM_POINTS(a5,d0.l),a0
	move.b	7(a0),d1
	ext.w	d1
	move.w	5(a0),d0
	beq.s	.s
	cmp.w	#5,d0
	beq.s	.s
	bsr	nm_sector_of
	cmp.w	#-1,d0
	beq.s	.y
	move.w	d0,d1
.s:	muls.w	#101,d1
	move.b	NM_SECTORS+$2d(a5,d1.l),d0
	ext.w	d0
	cmp.w	NM_SHOWN(a5),d0
	beq.s	.y
	moveq	#0,d0
	bra.s	.r
.y:	moveq	#1,d0
.r:	movem.l	(sp)+,d1/a0
	tst.w	d0
	rts

; 0xa37f : d0.w = point -> d0 = 1 : not offered
nm_a37f:
	movem.l	d1-d7/a0-a1,-(sp)
	move.w	d0,d7
	mulu.w	#NM_REC,d0
	lea	NM_POINTS(a5,d0.l),a1
	move.b	7(a1),d6		; its sector or pilot
	ext.w	d6
	moveq	#0,d5			; di
	move.w	5(a1),d0
	beq.s	.s
	cmp.w	#5,d0
	bne.s	.p
.s:	move.w	d6,d0
	muls.w	#101,d0
	tst.b	NM_SECTORS+$1e(a5,d0.l)
	beq	.yes
.p:	move.w	d7,d0
	bsr	nm_ab1f
	beq.s	.d
	move.w	d6,d0
	bsr	ms_leads
	bne.s	.d
	moveq	#1,d5
	moveq	#0,d4			; a sector in use whose list has him
.k:	move.w	d4,d0
	mulu.w	#101,d0
	lea	NM_SECTORS(a5,d0.l),a0
	tst.b	$1e(a0)
	beq.s	.kn
	moveq	#10-1,d2
.q:	cmp.w	$51(a0,d2.w*2),d6
	dbeq	d2,.q
	bne.s	.kn
	moveq	#0,d5
	bra.s	.d
.kn:	addq.w	#1,d4
	cmp.w	#10,d4
	blo.s	.k
.d:	tst.w	d5
	bne.s	.yes
	move.w	10(a1),d0		; its name or its note : "."
	and.l	#$ffff,d0
	cmp.b	#'.',(a5,d0.l)
	beq.s	.yes
	move.w	12(a1),d0
	and.l	#$ffff,d0
	cmp.b	#'.',(a5,d0.l)
	beq.s	.yes
	move.w	d7,d0
	bsr	nm_ab1f
	beq.s	.no
	move.w	d6,d0			; a pilot gone
	muls.w	#60,d0
	tst.b	NM_PILOTS+$37(a5,d0.l)
	bne.s	.yes
	move.b	NM_N(a5),d0		; (the type of the point after the list : 0)
	ext.w	d0
	mulu.w	#NM_REC,d0
	tst.w	NM_POINTS+5(a5,d0.l)
	bne.s	.no
	move.w	d6,d1
	MCALL	a_ship_of
	move.w	d0,d1
	move.w	d6,d0
	muls.w	#60,d0
	cmp.w	#7,NM_PILOTS+$1b(a5,d0.l)
	bne.s	.no
	cmp.w	#-1,d1
	beq.s	.no
.yes:	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a1
	tst.w	d0
	rts

; 0xa538 : d0.w = a place of the list (< 0 : the last) : chosen ; -> d0 = 1 if its point is offered (then the point aimed at, 6FE0)
nm_a538:
	movem.l	d1-d2,-(sp)
	move.b	NM_N(a5),d2
	ext.w	d2
	tst.w	d0
	bpl.s	.a
	moveq	#-1,d0
.l:	addq.w	#1,d0
	cmp.b	#-1,NM_ORDER(a5,d0.w)
	beq.s	.e
	cmp.w	d2,d0
	blt.s	.l
.e:	subq.w	#1,d0
.a:	cmp.w	d2,d0
	blt.s	.b
	moveq	#0,d0
.b:	cmp.b	#-1,NM_ORDER(a5,d0.w)
	bne.s	.c
	moveq	#0,d0
.c:	move.b	d0,NM_CHOICE(a5)
	moveq	#0,d1
	move.b	NM_ORDER(a5,d0.w),d1
	move.w	d1,d0
	bsr	nm_a37f
	bne.s	.no
	move.b	d1,NM_POINT(a5)
	mulu.w	#NM_REC,d1
	move.w	NM_POINTS+5(a5,d1.l),$6fe0(a5)
	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d2
	tst.w	d0
	rts

; 0xa5c0 : the next point offered (three times round the list at most ; then the first)
nm_a5c0:
	movem.l	d0-d1,-(sp)
	moveq	#0,d1
.l:	cmp.w	#3,d1
	bge.s	.z
	move.b	NM_CHOICE(a5),d0
	ext.w	d0
	addq.w	#1,d0
	bsr	nm_a538
	bne.s	.r
	tst.b	NM_CHOICE(a5)
	bne.s	.l
	addq.w	#1,d1
	bra.s	.l
.z:	clr.b	NM_CHOICE(a5)
	move.b	NM_ORDER(a5),NM_POINT(a5)
.r:	movem.l	(sp)+,d0-d1
	rts

; 0x3452f : the sector shown : the player's system's, or the point aimed at's
nm_3452f:
	move.w	NM_SYSTEM(a5),d0
	cmp.w	NM_SHOWN(a5),d0
	bne.s	.set
	moveq	#0,d0
	move.b	NM_POINT(a5),d0
	mulu.w	#NM_REC,d0
	move.b	NM_POINTS+7(a5,d0.l),d1
	ext.w	d1
	move.w	NM_POINTS+5(a5,d0.l),d0
	beq.s	.s
	cmp.w	#5,d0
	beq.s	.s
	bsr	nm_sector_of
	move.w	d0,d1
.s:	muls.w	#101,d1
	move.b	NM_SECTORS+$2d(a5,d1.l),d0
	ext.w	d0
.set:	move.w	d0,NM_SHOWN(a5)
	rts

; 0x3447e : the cursor on the point chosen (the map's place + 1Eh, 16h)
nm_cursor_point:
	moveq	#0,d0
	move.b	NM_CHOICE(a5),d0
	move.b	NM_ORDER(a5,d0.w),d0
	mulu.w	#NM_REC,d0
	move.w	NM_POINTS(a5,d0.l),d1
	move.w	NM_POINTS+2(a5,d0.l),d2
	move.w	d1,d0
	move.w	d2,d1
	bsr	nm_32e94
	add.w	#$1e,d0
	add.w	#$16,d1
	move.w	d0,nm_mx
	move.w	d1,nm_my
	rts

; 0x343ac : the point under the cursor (|dx| + |dy| < 6 on the map, or its name) chosen
nm_hover:
	movem.l	d0-d7/a0,-(sp)
	move.w	nm_mx,d6
	sub.w	#$1e,d6
	move.w	nm_my,d7
	sub.w	#$16,d7
	move.b	NM_CHOICE(a5),d5
	ext.w	d5
	moveq	#0,d4			; si
.l:	moveq	#0,d3
	move.b	NM_ORDER(a5,d4.w),d3
	cmp.b	#-1,d3
	beq	.r
	move.w	d3,d0
	bsr	nm_a37f
	bne.s	.n
	move.w	d3,d0
	bsr	nm_in_sector
	beq.s	.n
	move.w	d3,d0
	mulu.w	#NM_REC,d0
	move.w	NM_POINTS+2(a5,d0.l),d1
	move.w	NM_POINTS(a5,d0.l),d0
	bsr	nm_32e94
	sub.w	d6,d0
	bpl.s	.a
	neg.w	d0
.a:	sub.w	d7,d1
	bpl.s	.b
	neg.w	d1
.b:	add.w	d1,d0
	cmp.w	#6,d0
	blt.s	.hit
	move.w	NM_LABEL(a5,d4.w*2),d0	; (0x3364b : over its name ; the name's number by the place in the list, as the original)
	lea	NM_NAMES(a5,d0.w*8),a0
	cmp.w	(a0),d6
	blt.s	.n
	move.w	6(a0),d1
	bsr	nm_near
	moveq	#-1,d1
.c:	addq.w	#1,d1
	tst.b	(a1)+
	bne.s	.c
	lsl.w	#2,d1
	add.w	(a0),d1
	cmp.w	d6,d1
	blo.s	.n
	cmp.w	2(a0),d7
	blt.s	.n
	move.w	2(a0),d1
	addq.w	#6,d1
	cmp.w	d7,d1
	blt.s	.n
.hit:	move.w	d4,d0
	bsr	nm_a538
	cmp.w	d5,d4
	beq.s	.r
.n:	addq.w	#1,d4
	bra	.l
.r:	movem.l	(sp)+,d0-d7/a0
	rts

; --- the loop (0x346e4) ---------------------------------------------------------------------------------------------------------
; the player's point (blinking, its box not taken) and the time (its colon blinking) on the screen
nm_loop_draw:
	movem.l	d0-d7/a0-a2,-(sp)
	lea	nm_d_scr,a0
	move.l	#$00200018,D_X0(a0)
	move.l	#$012100b1,D_X1(a0)
	move.l	$4ba.w,d0		; (the original's clock D130 : 60 Hz, / 15)
	sub.l	nm_clock0,d0
	mulu.l	#3,d0
	divu.l	#10*15,d0
	move.l	d0,d7
	ifd	MAPT
	move.w	nm_test_v,d7
	endc
	move.l	a0,nm_c_names+CT_DESC
	NMC	$8a8b,d2
	btst	#0,d7
	beq.s	.c
	NMC	$8a83,d2
.c:	moveq	#0,d5
	bsr	nm_player
	move.l	a0,nm_c_panel+CT_DESC
	lsr.l	#2,d7
	and.w	#1,d7
	bsr	nm_clock
	lea	nm_d_scr,a0
	bsr	nm_full
	movem.l	(sp)+,d0-d7/a0-a2
	rts

; 0x33edf : d7.w : 1 the colon : "Standard time hh:mm" (the time of the machine : Tgettime)
nm_clock:
	move.l	#nm_c_panel,nm_ctx
	move.w	#$2c,-(sp)
	trap	#1
	addq.l	#2,sp
	ifd	MAPT
	move.w	nm_test_time,d0
	endc
	move.w	d0,d6
	lea	nm_hh,a0
	move.w	d6,d0
	lsr.w	#8,d0
	lsr.w	#3,d0
	bsr	nm_two
	clr.b	(a0)
	move.l	nm_c_panel+CT_DESC,a0
	lea	nm_args,a1
	move.w	D_X0(a0),d0
	addq.w	#2,d0
	ext.l	d0
	move.l	d0,(a1)+
	move.w	D_Y0(a0),d0
	add.w	#$8c,d0
	ext.l	d0
	move.l	d0,(a1)+
	move.l	#nm_hh,(a1)
	lea	$8038(a5),a0
	bsr	nm_printf
	move.w	nm_c_panel+CT_X,d5
	tst.w	d7
	bne.s	.b
	lea	$804d(a5),a0
	bsr	nm_printf
	bra.s	.m
.b:	addq.w	#4,nm_c_panel+CT_X
.m:	lea	nm_hh,a0
	move.w	d6,d0
	lsr.w	#5,d0
	and.w	#$3f,d0
	bsr	nm_two
	move.b	#' ',(a0)+
	move.b	#' ',(a0)+
	clr.b	(a0)
	lea	nm_hh,a0
	bsr	nm_printf
	move.w	d5,nm_c_panel+CT_X
	tst.w	d7
	beq.s	.r
	lea	$8056(a5),a0
	bsr	nm_printf
.r:	rts
; d0.w (0-99) -> two digits at a0 (advanced)
nm_two:
	ext.l	d0
	divu.w	#10,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	swap	d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	rts

; the keys and the mouse (0x1209e) -> d0 = 1 : the end (a click, Return, Space ; Escape : nm_escape) ; N : the next point
nm_input:
	movem.l	d1-d2,-(sp)
	move.w	sr,d2
	or.w	#$700,sr
	move.w	mouse_dx,d0
	move.w	mouse_dy,d1
	clr.l	mouse_dx
	move.w	d2,sr
	add.w	nm_mx,d0
	bpl.s	.x1
	moveq	#0,d0
.x1:	cmp.w	#319,d0
	ble.s	.x2
	move.w	#319,d0
.x2:	move.w	d0,nm_mx
	add.w	nm_my,d1
	bpl.s	.y1
	moveq	#0,d1
.y1:	cmp.w	#199,d1
	ble.s	.y2
	move.w	#199,d1
.y2:	move.w	d1,nm_my
	ifd	MAP_DEMO		; (100 pictures, then N, 100 more, then Escape)
	addq.w	#1,nm_demo_steps
	cmp.w	#MAP_DEMO+100,nm_demo_steps
	bne.s	.dn
	moveq	#$31,d0
	bra.s	.kd
.dn:	cmp.w	#MAP_DEMO+200,nm_demo_steps
	beq	.esc
	endc
	btst	#0,mouse_buttons
	beq.s	.up
	tst.b	nm_held
	bne.s	.key
	bra.s	.end
.up:	sf	nm_held
.key:	bsr	kb_take
	tst.w	d0
	bmi.s	.none
	tst.b	d0
	bmi.s	.key
	cmp.b	#$1c,d0			; Return, Space
	beq.s	.end
	cmp.b	#$39,d0
	beq.s	.end
	cmp.b	#$72,d0			; (Enter)
	beq.s	.end
	cmp.b	#1,d0
	beq.s	.esc
.kd:	cmp.b	#$31,d0
	bne.s	.key
	bsr	nm_a5c0			; N
	moveq	#0,d0
	move.b	NM_POINT(a5),d0
	bsr	nm_in_sector
	bne.s	.c
	bsr	nm_3452f
.c:	bsr	nm_cursor_point
	bra.s	.key
.esc:	move.w	#1,nm_escape
.end:	moveq	#1,d0
	bra.s	.r
.none:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d2
	rts

; The screen and the cursor (ARROW.VGA block 0's picture D0FF) shown in true colour : each row that differs from what this screen
; buffer shows (nm_shadow, one per buffer ; nm_whole : all rows, both buffers) ; the screens swapped (de_flip).
nm_present:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	nm_scr,a0
	lea	nm_show,a1
	move.w	#64000/16-1,d0
.cp:	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	dbra	d0,.cp
	lea	nm_d_show,a0
	move.l	#nm_show,D_BASE(a0)
	bsr	nm_full
	move.l	pp_tab+P_ARROW,a1
	move.w	$d0ff(a5),d0
	cmp.w	(a1),d0
	bhs.s	.nc
	move.l	pp_tab+P_ARROW,a2
	add.l	2(a2,d0.w*4),a1
	movem.w	nm_mx,d1-d2
	bsr	nm_image
.nc:	tst.b	nm_whole
	beq.s	.w
	sf	nm_whole
	move.w	#2,nm_fulls
.w:	lea	nm_shadow,a2
	tst.w	nm_which
	beq.s	.s0
	add.l	#64000,a2
.s0:	lea	nm_show,a0
	move.l	screen_back,a3
	move.l	pp_tab+P_PAL16,a4
	moveq	#0,d3
	move.w	#200-1,d7
.row:	tst.w	nm_fulls
	bne.s	.cv
	moveq	#80-1,d0
	movem.l	a0/a2,-(sp)
.cmp:	cmpm.l	(a0)+,(a2)+
	dbne	d0,.cmp
	movem.l	(sp)+,a0/a2
	beq.s	.skip
.cv:	movem.l	a0/a2-a3,-(sp)
	moveq	#80-1,d0
.px:	move.l	(a0)+,d4
	move.l	d4,(a2)+
	ifeq	PX-1			; (8 bits : the indexes as they are)
	move.l	d4,(a3)+
	else
	rol.l	#8,d4
	move.b	d4,d3
	move.w	(a4,d3.w*2),(a3)+
	rol.l	#8,d4
	move.b	d4,d3
	move.w	(a4,d3.w*2),(a3)+
	rol.l	#8,d4
	move.b	d4,d3
	move.w	(a4,d3.w*2),(a3)+
	rol.l	#8,d4
	move.b	d4,d3
	move.w	(a4,d3.w*2),(a3)+
	endc
	dbra	d0,.px
	movem.l	(sp)+,a0/a2-a3
.skip:	lea	320(a0),a0
	lea	320(a2),a2
	lea	LINE(a3),a3
	dbra	d7,.row
	tst.w	nm_fulls
	beq.s	.f
	subq.w	#1,nm_fulls
.f:	eor.w	#1,nm_which
	bsr	de_flip
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; --- drawing on the pages ------------------------------------------------------------------------------------------------------
; a0 = descriptor, d0.b = colour : its clipping filled (DEEA)
nm_fill:
	movem.l	d1-d3/a1,-(sp)
	move.w	D_Y0(a0),d2
.y:	cmp.w	D_Y1(a0),d2
	bgt.s	.r
	move.w	d2,d1
	mulu.w	#320,d1
	move.l	D_BASE(a0),a1
	add.l	d1,a1
	add.w	D_X0(a0),a1
	move.w	D_X1(a0),d3
	sub.w	D_X0(a0),d3
	bmi.s	.n
.x:	move.b	d0,(a1)+
	dbra	d3,.x
.n:	addq.w	#1,d2
	bra.s	.y
.r:	movem.l	(sp)+,d1-d3/a1
	rts

; a0 = descriptor, d0.w, d1.w = x, y, d2.b = colour : a point inside the clipping (DEEE)
nm_point:
	movem.l	d0-d2/a0-a1,-(sp)
	move.l	a0,p_surf
	movem.w	d0-d1,p_x
	move.w	d2,p_col
	bsr	tm_point
	movem.l	(sp)+,d0-d2/a0-a1
	rts

; a0 -> a1 (DEE6) : from the source's corner to the destination's, the smaller width and height
nm_copy:
	movem.l	d0-d5/a2-a3,-(sp)
	move.w	D_X1(a0),d2
	sub.w	D_X0(a0),d2
	move.w	D_X1(a1),d0
	sub.w	D_X0(a1),d0
	cmp.w	d0,d2
	ble.s	.w
	move.w	d0,d2
.w:	move.w	D_Y1(a0),d3
	sub.w	D_Y0(a0),d3
	move.w	D_Y1(a1),d0
	sub.w	D_Y0(a1),d0
	cmp.w	d0,d3
	ble.s	.h
	move.w	d0,d3
.h:	move.w	D_Y0(a0),d4
	move.w	D_Y0(a1),d5
.y:	move.w	d4,d0
	mulu.w	#320,d0
	move.l	D_BASE(a0),a2
	add.l	d0,a2
	add.w	D_X0(a0),a2
	move.w	d5,d0
	mulu.w	#320,d0
	move.l	D_BASE(a1),a3
	add.l	d0,a3
	add.w	D_X0(a1),a3
	move.w	d2,d0
.x:	move.b	(a2)+,(a3)+
	dbra	d0,.x
	addq.w	#1,d4
	addq.w	#1,d5
	dbra	d3,.y
	movem.l	(sp)+,d0-d5/a2-a3
	rts

; a0 = descriptor, d1.w, d2.w = x, y, a1 = a picture (make_fly.picture : -left, -top, width, height, the transparent colour, pixels) :
; drawn inside the clipping (DED6)
nm_image:
	movem.l	d0-d7/a1-a3,-(sp)
	add.w	(a1)+,d1		; its corner
	add.w	(a1)+,d2
	move.w	(a1)+,d3		; w, h
	move.w	(a1)+,d4
	move.w	(a1)+,d5		; key
	moveq	#0,d6			; y in it
.y:	cmp.w	d4,d6
	bge.s	.r
	move.w	d2,d0
	add.w	d6,d0
	cmp.w	D_Y0(a0),d0
	blt.s	.yn
	cmp.w	D_Y1(a0),d0
	bgt.s	.r
	mulu.w	#320,d0
	move.l	D_BASE(a0),a2
	add.l	d0,a2
	move.w	d6,d0
	mulu.w	d3,d0
	lea	(a1,d0.l),a3
	moveq	#0,d7			; x in it
.x:	move.w	d1,d0
	add.w	d7,d0
	cmp.w	D_X0(a0),d0
	blt.s	.xn
	cmp.w	D_X1(a0),d0
	bgt.s	.yn
	cmp.b	(a3,d7.w),d5
	beq.s	.xn
	move.b	(a3,d7.w),(a2,d0.w)
.xn:	addq.w	#1,d7
	cmp.w	d3,d7
	blt.s	.x
.yn:	addq.w	#1,d6
	bra.s	.y
.r:	movem.l	(sp)+,d0-d7/a1-a3
	rts

; --- the text (WC2.EXE's 0x15928 family, wctext.py ; the font : make_fly.font, codes 0 nothing, 1 colour 1, 2 colour 2) -------------
; the context nm_ctx ; d0.b = a character (13 : back to x0, 10 : the next line) : drawn, x advanced
nm_chr:
	movem.l	d0-d7/a0-a3,-(sp)
	move.l	nm_ctx,a2
	move.l	CT_DESC(a2),a3
	and.w	#$ff,d0
	cmp.w	#13,d0
	bne.s	.n10
	bsr	nm_return
	bra	.r
.n10:	cmp.w	#10,d0
	bne.s	.c
	bsr	nm_newline
	bra	.r
.c:	move.l	CT_FONT(a2),a0
	moveq	#0,d6
	move.b	2(a0,d0.w),d6		; width
	move.w	(a0),d5			; height
.w:	move.w	CT_X(a2),d1		; (x + [A84C] (0) - 1 beyond x1 : the next line)
	subq.w	#1,d1
	cmp.w	D_X1(a3),d1
	ble.s	.in
	bsr	nm_newline
	bra.s	.w
.in:	move.w	CT_Y(a2),d2
	move.w	d2,d1
	add.w	d5,d1
	cmp.w	D_Y1(a3),d1
	bgt.s	.r
	move.w	258(a0,d0.w*2),d1	; the glyph
	lea	(a0,d1.w),a1
	mulu.w	#320,d2
	move.l	D_BASE(a3),a0
	add.l	d2,a0
	add.w	CT_X(a2),a0
	move.b	CT_C1(a2),d3
	move.b	CT_C2(a2),d4
	subq.w	#1,d5
	bmi.s	.adv
.gy:	move.w	d6,d7
	subq.w	#1,d7
	bmi.s	.gn
	moveq	#0,d1
.gx:	move.b	(a1)+,d2
	beq.s	.gs
	move.b	d3,d0
	cmp.b	#1,d2
	beq.s	.gc
	move.b	d4,d0
.gc:	cmp.b	#$ff,d0
	beq.s	.gs
	move.b	d0,(a0,d1.w)
.gs:	addq.w	#1,d1
	dbra	d7,.gx
.gn:	lea	320(a0),a0
	dbra	d5,.gy
.adv:	move.w	CT_X(a2),d0
	add.w	d6,d0
	cmp.w	D_X1(a3),d0
	ble.s	.x
	move.w	D_X1(a3),d0
.x:	move.w	d0,CT_X(a2)
.r:	movem.l	(sp)+,d0-d7/a0-a3
	rts

; x = the descriptor's x0 (0xd8bc)
nm_return:
	move.l	a0,-(sp)
	move.l	nm_ctx,a0
	move.l	CT_DESC(a0),a0
	move.w	D_X0(a0),-(sp)
	move.l	nm_ctx,a0
	move.w	(sp)+,CT_X(a0)
	move.l	(sp)+,a0
	rts

; 0xd955 : x = x0 ; y += the font's height, or (the bottom reached : y + h >= y1) the area scrolls (0xd996)
nm_newline:
	movem.l	d0-d6/a0-a3,-(sp)
	bsr	nm_return
	move.l	nm_ctx,a2
	move.l	CT_DESC(a2),a3
	move.l	CT_FONT(a2),a0
	move.w	(a0),d5			; h
	move.w	CT_Y(a2),d0
	add.w	d5,d0
	cmp.w	D_Y1(a3),d0
	bge.s	.scroll
	move.w	d0,CT_Y(a2)
	bra.s	.r
.scroll:				; lines y0 + h to y1 up by h ; then h - 1 lines from y1 - h + 1 in colour 2
	move.w	D_X1(a3),d6
	sub.w	D_X0(a3),d6		; n - 1
	move.w	D_Y0(a3),d1
	add.w	d5,d1
.up:	cmp.w	D_Y1(a3),d1
	bgt.s	.cl
	move.w	d1,d0
	bsr.s	.line
	move.l	a0,a1
	move.w	d1,d0
	sub.w	d5,d0
	bsr.s	.line
	move.w	d6,d0
.u1:	move.b	(a1)+,(a0)+
	dbra	d0,.u1
	addq.w	#1,d1
	bra.s	.up
.cl:	move.w	D_Y1(a3),d1
	sub.w	d5,d1
	addq.w	#1,d1
	move.w	d5,d2
	subq.w	#2,d2			; (h - 1 lines)
	bmi.s	.r
.cy:	move.w	d1,d0
	bsr.s	.line
	move.w	d6,d0
.c1:	move.b	CT_C2(a2),(a0)+
	dbra	d0,.c1
	addq.w	#1,d1
	dbra	d2,.cy
.r:	movem.l	(sp)+,d0-d6/a0-a3
	rts
.line:	mulu.w	#320,d0			; d0 = y -> a0 = (x0, y)
	move.l	D_BASE(a3),a0
	add.l	d0,a0
	add.w	D_X0(a3),a0
	rts

; a0 = a format, nm_args its arguments (longs) : to the screen (0x10990)
nm_printf:
	movem.l	a3-a4,-(sp)
	lea	nm_out_chr,a4
	bsr.s	nm_format
	movem.l	(sp)+,a3-a4
	rts
nm_out_chr:
	bra	nm_chr
nm_out_buf:
	move.b	d0,(a3)+
	clr.b	(a3)
	rts

; 0x32e10 : d0.w = alignment, d1.b = colour 1 (nm_para : 8A8E), a0 = a format, nm_args : into the buffer (0x109b2), then a paragraph
nm_para:
	move.l	d1,-(sp)
	NMC	$8a8e,d1
	bsr.s	nm_para_c
	move.l	(sp)+,d1
	rts
nm_para_c:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	nm_ctx,a1
	move.b	d1,CT_C1(a1)
	move.b	d0,CT_ALIGN(a1)
	lea	nm_buf,a3
	clr.b	(a3)
	lea	nm_out_buf,a4
	bsr.s	nm_format
	lea	nm_buf,a0
	bsr	nm_paragraph
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; 0x1074e : a0 = the format, nm_args, a4 = the output (d0.b) : %X %Y the place, %F %B the colours, %J the alignment, %d %u %x %c %s
nm_format:
	movem.l	d0-d3/a0-a2,-(sp)
	lea	nm_args,a1
.l:	move.b	(a0)+,d0
	beq	.r
	cmp.b	#'%',d0
	beq.s	.pc
.o:	jsr	(a4)
	bra.s	.l
.pc:	move.b	(a0)+,d0
	move.l	nm_ctx,a2
	cmp.b	#'X',d0
	bne.s	.y
	move.l	(a1)+,d1
	move.w	d1,CT_X(a2)
	bra.s	.l
.y:	cmp.b	#'Y',d0
	bne.s	.f
	move.l	(a1)+,d1
	move.w	d1,CT_Y(a2)
	bra.s	.l
.f:	cmp.b	#'F',d0
	bne.s	.b
	move.l	(a1)+,d1
	move.b	d1,CT_C1(a2)
	bra.s	.l
.b:	cmp.b	#'B',d0
	bne.s	.j
	move.l	(a1)+,d1
	move.b	d1,CT_C2(a2)
	bra.s	.l
.j:	cmp.b	#'J',d0
	bne.s	.c
	move.l	(a1)+,d1
	move.b	d1,CT_ALIGN(a2)
	bra.s	.l
.c:	cmp.b	#'c',d0
	bne.s	.s
	move.l	(a1)+,d0
	bra.s	.o
.s:	cmp.b	#'s',d0
	bne.s	.d
	move.l	(a1)+,a2
.sl:	move.b	(a2)+,d0
	beq.s	.l
	jsr	(a4)
	bra.s	.sl
.d:	moveq	#10,d3			; %d (signed), %u, %x
	move.l	(a1),d1
	cmp.b	#'d',d0
	bne.s	.u
	ext.l	d1
	bra.s	.num
.u:	and.l	#$ffff,d1
	cmp.b	#'u',d0
	beq.s	.num
	moveq	#16,d3
	cmp.b	#'x',d0
	beq.s	.num
	jsr	(a4)			; (another : the code itself)
	bra	.l
.num:	addq.l	#4,a1
	tst.l	d1
	bpl.s	.p
	neg.l	d1
	moveq	#'-',d0
	jsr	(a4)
.p:	moveq	#0,d2			; the digits, on the stack
.dv:	divul.l	d3,d0:d1		; (d1 the quotient, d0 the digit)
	move.w	d0,-(sp)
	addq.w	#1,d2
	tst.l	d1
	bne.s	.dv
.pd:	move.w	(sp)+,d0
	add.b	#'0',d0
	cmp.b	#'9',d0
	bls.s	.pd1
	addq.b	#7,d0
.pd1:	jsr	(a4)
	subq.w	#1,d2
	bne.s	.pd
	bra	.l
.r:	movem.l	(sp)+,d0-d3/a0-a2
	rts

; 0xd596 : a0 = a string : in lines cut at the spaces before x1 ; the context's alignment : 0 left, 1 right, 2 centre (the others,
; justified : never met by the map : as 0)
nm_paragraph:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	a0,a4			; the string
	move.l	nm_ctx,a2
	move.l	CT_DESC(a2),a3
	move.l	CT_FONT(a2),a1
	moveq	#0,d4			; pos (A854)
.line:	move.w	d4,d5			; start (A856)
	move.w	d4,d0			; si
	tst.b	(a4,d0.w)
	beq.s	.e1
.s1:	move.b	(a4,d0.w),d1
	addq.w	#1,d0
	tst.b	d1
	beq.s	.e1
	cmp.b	#10,d1
	beq.s	.e1
	cmp.b	#' ',d1
	bne.s	.s1
	subq.w	#1,d0
.e1:	move.w	d0,d6			; end (A858)
	move.w	CT_X(a2),d2		; cx
	move.w	d4,d0
	moveq	#0,d3
.s2:	move.b	(a4,d0.w),d1
	beq.s	.e2
	cmp.b	#10,d1
	beq.s	.e2
	cmp.b	#' ',d1
	bne.s	.s3
	move.w	d0,d6
.s3:	addq.w	#1,d0
	move.b	d1,d3
	move.b	2(a1,d3.w),d3
	add.w	d3,d2
	cmp.w	D_X1(a3),d2
	bhs.s	.e3
	moveq	#0,d3
	bra.s	.s2
.e2:	addq.w	#1,d0
	move.w	d0,d6
.e3:	move.w	D_X1(a3),d7		; place (A861) = x1 - x + 1
	sub.w	CT_X(a2),d7
	addq.w	#1,d7
	moveq	#0,d2			; span (A863)
	move.w	d5,d0
	moveq	#0,d3
.sp:	cmp.w	d6,d0
	bhs.s	.al
	move.b	(a4,d0.w),d3
	move.b	2(a1,d3.w),d3
	add.w	d3,d2
	moveq	#0,d3
	addq.w	#1,d0
	bra.s	.sp
.al:	move.b	CT_ALIGN(a2),d0
	cmp.b	#1,d0
	bne.s	.a2
	tst.b	(a4,d5.w)
	beq.s	.a1x
	cmp.w	d7,d2
	bhi.s	.a1x
	move.w	D_X1(a3),d0
	sub.w	d2,d0
	addq.w	#1,d0
	move.w	d0,CT_X(a2)
	bra.s	.wr
.a1x:	move.w	D_X0(a3),CT_X(a2)
	bra.s	.wr
.a2:	cmp.b	#2,d0
	bne.s	.wr
	tst.b	(a4,d5.w)
	beq.s	.wr
	cmp.w	d7,d2
	bhi.s	.wr
	move.w	d7,d0
	sub.w	d2,d0
	addq.w	#1,d0
	lsr.w	#1,d0
	add.w	d0,CT_X(a2)
.wr:	move.w	d5,d1			; the line's characters
.w1:	cmp.w	d6,d1
	bhs.s	.nx
	move.b	(a4,d1.w),d0
	beq.s	.nx
	bsr	nm_chr
	addq.w	#1,d1
	bra.s	.w1
.nx:	move.w	d6,d4
	move.b	-1(a4,d6.w),d0
	beq.s	.r
	cmp.b	#10,d0
	beq	.line
	bsr	nm_newline
.sk:	cmp.b	#' ',(a4,d4.w)
	bne	.line
	addq.w	#1,d4
	bra.s	.sk
.r:	movem.l	(sp)+,d0-d7/a0-a4
	rts

; --- data ---------------------------------------------------------------------------------------------------------------------------
	section	bss
	even
nm_d_scr:	ds.w	6		; the screen (A000 : B3C6)
nm_d_win:	ds.w	6		; the window (B3F8)
nm_d_show:	ds.w	6		; the screen with the cursor
nm_c_panel:	ds.w	8		; the panel's text (C6C6)
nm_c_names:	ds.w	8		; the names' (C6B4)
nm_ctx:		ds.l	1
nm_args:	ds.l	8
nm_buf:		ds.b	512		; (BDB9 : the formatted text)
nm_hh:		ds.b	8
nm_cursor_save:	ds.b	30
nm_entry:	ds.b	1
nm_last:	ds.b	1
nm_held:	ds.b	1
nm_whole:	ds.b	1
	even
nm_xy:		ds.w	2
nm_mx:		ds.w	1		; (nm_mx, nm_my consecutive)
nm_my:		ds.w	1
nm_escape:	ds.w	1
nm_fulls:	ds.w	1
nm_which:	ds.w	1
nm_clock0:	ds.l	1
	ifd	MAP_DEMO
nm_demo_steps:	ds.w	1
	endc
	ifd	MAPT
nm_test_v:	ds.w	1
nm_test_time:	ds.w	1
	endc
nm_scr:		ds.b	64000
nm_win:		ds.b	64000
nm_show:	ds.b	64000
nm_shadow:	ds.b	2*64000
	section	text

	ifd	MAPT
; Cases of C:\MAPT.IN (navmap.py mapt : a word, its kind (0 the start, 1 the panel, 2 the loop's drawing), the loop's clock / 15,
; the time (Tgettime's) ; 2 words left ; the state (state68) ; the screen before) -> the screen after (64000 bytes) in C:\MAPT.OUT
nm_test:
	clr.w	-(sp)
	pea	nm_name_in
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,nm_h_in
	bmi	.f
	clr.w	-(sp)
	pea	nm_name_out
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,nm_h_out
	bmi	.f
.n:	lea	nm_test_head,a0
	move.l	#8,d0
	bsr.s	.read
	bne.s	.e
	move.l	a5,a0
	move.l	#$10000,d0
	bsr.s	.read
	bne.s	.e
	lea	nm_scr,a0
	move.l	#64000,d0
	bsr.s	.read
	bne.s	.e
	move.w	nm_test_head+2,nm_test_v
	move.w	nm_test_head+4,nm_test_time
	bsr	nm_desc
	move.w	nm_test_head,d0
	bne.s	.k1
	bsr	nm_start
	bra.s	.w
.k1:	subq.w	#1,d0
	bne.s	.k2
	bsr	nm_panel
	bra.s	.w
.k2:	bsr	nm_loop_draw
.w:	pea	nm_scr
	move.l	#64000,-(sp)
	move.w	nm_h_out,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	bra	.n
.e:	move.w	nm_h_out,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.f:	rts
.read:	movem.l	d0/a0,-(sp)		; a0, d0 bytes -> Z : read whole
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	nm_h_in,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	cmp.l	(sp),d0
	movem.l	(sp)+,d1/a0
	rts
	section	data
nm_name_in:	dc.b	"MAPT.IN",0
nm_name_out:	dc.b	"MAPT.OUT",0
	even
	section	bss
nm_test_head:	ds.w	4
nm_h_in:	ds.w	1
nm_h_out:	ds.w	1
	section	text
	endc
