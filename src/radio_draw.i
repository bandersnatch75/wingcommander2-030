; radio_draw.i - the message line of Wing Commander II drawn (0xb730 -> 0xb530 ; model : radio.py draw_line, wrapped, layout,
; checked to the pixel against the original by test_instruments.py) : over the view and the cockpit, after cockpit_tiles ;
; its tiles marked before (and those of the last time on this screen) : the windows and the cockpit put back the next time.
; Not reproduced : the original erases a line by drawing it again in colour 248 and gives back the 8 lines under its first
; line only : a text of two lines or more leaves holes in the cockpit (a text without speech, -DNO_SOUND only).
; After radio.i, tiles.i ; the program gives target, slot, payload (P_VFONT, P_PAL16).

RD_FRAME	equ	$200		; 0xb530's stack frame : the copy (0), the text ($52), the last space, y, the width, the count
RD_SRC		equ	$52
RD_SPACE	equ	$a4
RD_Y		equ	$a6
RD_PER		equ	$a8
RD_K		equ	$aa
RD_MOST		equ	400		; characters drawn at most

	section	text
; Before cockpit_tiles : the line laid out (rd_list), the tiles under it now and under the last one of this screen.
rd_prepare:
	clr.w	rd_n
	clr.w	rd_bottom
	move.w	G_VIEW(a5),d0		; (the front view and the views from outside, 0x7139 ; not the cockpit's other views, nor the
	beq.s	.l			;  jump's view, 13)
	cmp.w	#4,d0
	blo.s	.m
	cmp.w	#13,d0
	beq.s	.m
.l:	move.l	rd_text,d0
	beq.s	.m
	move.l	d0,a0
	bsr	rd_wrap
	bsr	rd_layout
.m:	move.l	slot,a2
	move.w	SL_LINE(a2),d3
	move.w	rd_bottom,SL_LINE(a2)
	cmp.w	rd_bottom,d3
	bge.s	.b
	move.w	rd_bottom,d3
.b:	tst.w	d3
	beq.s	.f
	subq.w	#1,d3
	move.w	$754(a5),d0
	move.w	$756(a5),d1
	move.w	#$13f,d2
	sub.w	d0,d2
	bra	tl_mark
.f:	rts

; After cockpit_tiles : the characters laid out.
rd_draw:
	move.w	rd_n,d7
	beq	.f
	subq.w	#1,d7
	move.l	pp_tab+P_VFONT,a3
	move.w	RD_COLOUR(a5),d0
	and.w	#$ff,d0
	move.l	pp_tab+P_PAL16,a0
	move.w	(a0,d0.w*2),d6		; the colour
	lea	rd_list,a4
.c:	movem.w	(a4)+,d2-d4		; x, y, character
	moveq	#0,d5
	move.b	2(a3,d4.w),d5		; width
	beq.s	.n
	move.w	258(a3,d4.w*2),d0
	lea	(a3,d0.w),a1
	move.l	target,a2
	mulu.w	#LINE,d3
	add.l	d3,a2
	lea	(a2,d2.w*PX),a2
	move.w	(a3),d1			; height
	subq.w	#1,d1
.y:	move.w	d5,d0
	subq.w	#1,d0
	move.l	a2,a0
.x:	cmp.b	#1,(a1)+
	bne.s	.s
	PXW	d6,(a0)
.s:	addq.l	#PX,a0
	dbra	d0,.x
	lea	LINE(a2),a2
	dbra	d1,.y
.n:	dbra	d7,.c
.f:	rts

; The centre screen in the face's mode (draw_screen) : the pictures of rd_frames (radio.i : rd_face) are the face's look from
; now on ; drawn on each image (the screen's top lines are in the windows' tiles) : cleared, then those pictures at (B470, B472)
; (0xd068 -> 0xded6).
rd_draw_face:
	move.w	rd_frames,d0
	beq.s	.v
	lea	rd_frames,a0
	lea	rd_look,a1
	moveq	#5-1,d1
.c:	move.w	(a0)+,(a1)+
	dbra	d1,.c
	clr.w	rd_frames
	lea	in_version,a0
	bsr	in_next
	move.w	d0,rd_look_version
.v:	move.l	slot,a1
	move.w	rd_look_version,d0
	bne.s	.d
	lea	in_version,a0		; (not drawn yet : a version for the cleared screen)
	bsr	in_next
	move.w	d0,rd_look_version
.d:	move.w	d0,SL_SCREEN(a1)	; (each image : its top lines are in the windows' tiles, the cockpit put back there)
	move.l	#-1,in_key_kept		; (the other modes : drawn again after it)
	movem.w	D_SCREEN(a5),d0-d3
	movem.w	d0-d3,in_area
	movem.w	d0-d3,in_clip		; (the pictures : inside the screen)
	moveq	#0,d4
	bsr	in_rect
	lea	rd_look,a2
	move.w	(a2)+,d7
	beq.s	.f
	subq.w	#1,d7
.p:	move.w	(a2)+,d0		; 0 : the face, 1 : the static
	move.w	(a2)+,d1
	movem.l	d7/a2,-(sp)
	tst.w	d0
	bne.s	.st
	move.w	RD_FACE_OF(a5),d0
	lsl.w	#4,d0
	move.l	rd_table,a0
	move.w	4(a0,d0.w),d0
	bmi.s	.n
	bra.s	.im
.st:	move.w	#RD_STATIC_SET,d0
.im:	bsr	in_image
	movem.w	$b470(a5),d2-d3
	bsr	in_picture
.n:	movem.l	(sp)+,d7/a2
	dbra	d7,.p
	bra	in_whole
.f:	rts

; d7.w = screen : its message (0x90f7, the drawing ; logic : rd_field_of), centred on its bottom line, in its colour now (black : it
; blinks), the characters on black ; over the kept screen, which is copied again at the next image. Destroys d0-d7, a0-a4.
rd_draw_field:
	move.w	d7,d0
	mulu.w	#15,d0
	lea	RD_FIELD(a5,d0.l),a0
	move.w	FD_OFF(a0),d6
	bne.s	.on
	tst.w	FD_SEG(a0)
	beq.s	.f
.on:	lea	D_WSCREEN(a5),a1
	tst.w	d7
	beq.s	.a
	lea	D_SCREEN(a5),a1
.a:	tst.w	(a1)			; (a cockpit without that screen : -99)
	bmi.s	.f
	move.l	(a1),in_area
	move.l	4(a1),in_area+4
	move.w	FD_X(a0),in_tx
	move.w	FD_Y(a0),in_ty
	move.w	FD_NOW(a0),d0
	bsr	in_colour
	move.w	d0,in_ink
	move.l	slot,a1			; (drawn over : to copy again)
	lea	SL_WEAPONS(a1),a1
	tst.w	d7
	beq.s	.t
	addq.l	#SL_SCREEN-SL_WEAPONS,a1
.t:	clr.w	(a1)
	and.l	#$ffff,d6
	lea	(a5,d6.l),a0
	bsr	in_middle
	st	in_opaque
	bsr	in_text
	sf	in_opaque
.f:	rts

; a0 = text -> rd_frame : 0xb530's copy, a line break every (box's width) / 6 characters, written as the original writes it.
rd_wrap:
	lea	rd_frame,a1
	move.w	#RD_FRAME/4-1,d0
.z:	clr.l	(a1)+
	dbra	d0,.z
	lea	rd_frame,a1
	move.w	#RD_SPACE,d0
	moveq	#-1,d1
	bsr	rd_put
	lea	RD_SRC(a1),a2
	move.w	#RD_FRAME-RD_SRC-2,d0
.t:	move.b	(a0)+,(a2)+
	dbeq	d0,.t
	move.w	#RD_Y,d0
	move.w	$756(a5),d1
	add.w	$b20(a5),d1
	bsr	rd_put
	move.w	#RD_PER,d0
	move.w	#$13f,d1
	sub.w	$754(a5),d1
	sub.w	$754(a5),d1
	ext.l	d1
	divs.w	#6,d1
	bsr	rd_put
	move.w	#RD_K,d0
	moveq	#0,d1
	bsr	rd_put
	move.w	#RD_SRC,d6		; di
	moveq	#0,d7			; si
.l:	move.b	(a1,d6.w),d2
	beq	.e
	move.b	d2,(a1,d7.w)
	cmp.b	#' ',d2
	bne.s	.ns
	move.w	#RD_K,d0
	bsr	rd_get
	move.w	d0,d1
	move.w	#RD_SPACE,d0
	bsr	rd_put
.ns:	move.w	#RD_PER,d0
	bsr	rd_get
	move.w	d0,d2
	beq.s	.nx
	move.w	#RD_K,d0
	bsr	rd_get
	move.w	d0,d3			; k
	ext.l	d0
	addq.l	#1,d0
	divs.w	d2,d0
	swap	d0
	tst.w	d0
	bne.s	.nx
	move.w	#RD_SPACE,d0
	bsr	rd_get
	cmp.w	#-1,d0
	bne.s	.sp
	addq.w	#1,d7
	and.w	#RD_FRAME-1,d7
	move.b	#10,(a1,d7.w)
	bra.s	.nx
.sp:	move.w	d7,d1
	add.w	d3,d1
	sub.w	d0,d1
	and.w	#RD_FRAME-1,d1
	move.b	#10,(a1,d1.w)
.nx:	addq.w	#1,d6
	and.w	#RD_FRAME-1,d6
	addq.w	#1,d7
	and.w	#RD_FRAME-1,d7
	move.w	#RD_K,d0
	bsr	rd_get
	move.w	d0,d1
	addq.w	#1,d1
	move.w	#RD_K,d0
	bsr	rd_put
	bra	.l
.e:	clr.b	(a1,d7.w)
	rts
; d0.w = offset in rd_frame -> d0.w = its word (little-endian) ; rd_put : d1.w there. Keep the others.
rd_get:
	move.w	d1,-(sp)
	move.b	1(a1,d0.w),d1
	lsl.w	#8,d1
	move.b	(a1,d0.w),d1
	move.w	d1,d0
	move.w	(sp)+,d1
	rts
rd_put:
	move.b	d1,(a1,d0.w)
	ror.w	#8,d1
	move.b	d1,1(a1,d0.w)
	ror.w	#8,d1
	rts

; rd_frame (from 0, up to its first 0) -> rd_list : lines cut at the spaces before the box's right side, each centred, from
; (W754, W756) in the box (W754, W756) - (319 - W754, W756 + 60) (0x15626, mode 2) ; rd_bottom : its last line + 1.
rd_layout:
	lea	rd_frame,a0
	move.l	pp_tab+P_VFONT,a3
	lea	rd_list,a4
	move.w	$754(a5),d0
	move.w	#$13f,d1
	sub.w	d0,d1
	add.w	$b1e(a5),d0		; (the driver draws in the view's window : B1E, B20 its left, top)
	add.w	$b1e(a5),d1
	move.w	d0,rd_x0
	move.w	d0,rd_x
	move.w	d1,rd_x1
	move.w	$756(a5),d0
	add.w	$b20(a5),d0
	move.w	d0,rd_y
	add.w	#$3c,d0
	move.w	d0,rd_y1
	moveq	#0,d4			; at
	move.w	#255,rd_guard
.line:	subq.w	#1,rd_guard
	bmi	.f
	move.w	d4,d5			; start
	move.w	d4,d6
	tst.b	(a0,d4.w)
	beq.s	.w1
.w0:	move.b	(a0,d6.w),d0		; the first word : on its line whatever its width
	addq.w	#1,d6
	tst.b	d0
	beq.s	.w1
	cmp.b	#10,d0
	beq.s	.w1
	cmp.b	#' ',d0
	bne.s	.w0
	subq.w	#1,d6
.w1:	move.w	rd_x,d1			; the words that fit : d6 = their end
	move.w	d4,d7
.fit:	moveq	#0,d0
	move.b	(a0,d7.w),d0
	beq.s	.nl
	cmp.b	#10,d0
	bne.s	.fs
.nl:	move.w	d7,d6
	addq.w	#1,d6
	bra.s	.room
.fs:	cmp.b	#' ',d0
	bne.s	.fw
	move.w	d7,d6
.fw:	addq.w	#1,d7
	moveq	#0,d2
	move.b	2(a3,d0.w),d2
	add.w	d2,d1
	cmp.w	rd_x1,d1
	blo.s	.fit
.room:	moveq	#0,d1			; their width
	move.w	d5,d7
.wa:	cmp.w	d6,d7
	bge.s	.wb
	moveq	#0,d0
	move.b	(a0,d7.w),d0
	moveq	#0,d2
	move.b	2(a3,d0.w),d2
	add.l	d2,d1
	addq.w	#1,d7
	bra.s	.wa
.wb:	tst.b	(a0,d5.w)
	beq.s	.draw
	move.w	rd_x1,d0		; centred : (room - width + 1) / 2 more
	ext.l	d0
	move.w	rd_x,d2
	ext.l	d2
	sub.l	d2,d0
	addq.l	#1,d0
	cmp.l	d0,d1
	bgt.s	.draw
	sub.l	d1,d0
	addq.l	#1,d0
	asr.l	#1,d0
	add.w	d0,rd_x
.draw:	move.w	d5,d7
.dc:	cmp.w	d6,d7
	bge.s	.dn
	moveq	#0,d0
	move.b	(a0,d7.w),d0
	beq.s	.dn
	bsr.s	rd_char
	addq.w	#1,d7
	bra.s	.dc
.dn:	move.w	d6,d4			; at = end
	moveq	#0,d0
	tst.w	d6
	beq.s	.last
	move.b	-1(a0,d6.w),d0
.last:	tst.b	d0
	beq.s	.f
	cmp.b	#10,d0
	beq	.line
	move.w	rd_x0,rd_x		; a new line (0x1598b), the spaces skipped
	move.w	rd_y,d0
	add.w	(a3),d0
	cmp.w	rd_y1,d0
	bge.s	.sk
	move.w	d0,rd_y
.sk:	cmp.b	#' ',(a0,d4.w)
	bne	.line
	addq.w	#1,d4
	bra.s	.sk
.f:	rts

; d0.w = a character at (rd_x, rd_y) : into rd_list if in the box (0x15928). Keeps d4-d7.
rd_char:
	cmp.w	#10,d0
	bne.s	.g
	move.w	rd_x0,rd_x
	move.w	(a3),d1
	add.w	d1,rd_y
	rts
.g:	moveq	#0,d1
	move.b	2(a3,d0.w),d1		; its width
	move.w	rd_x,d2
	add.w	d1,d2
	subq.w	#1,d2
	cmp.w	rd_x1,d2
	ble.s	.in
	move.w	rd_x0,rd_x
	move.w	(a3),d2
	add.w	d2,rd_y
.in:	move.w	rd_y,d2
	add.w	(a3),d2
	cmp.w	rd_y1,d2
	bgt.s	.n
	cmp.w	#RD_MOST,rd_n
	bhs.s	.n
	move.w	rd_x,(a4)+
	move.w	rd_y,(a4)+
	move.w	d0,(a4)+
	addq.w	#1,rd_n
	cmp.w	rd_bottom,d2
	ble.s	.n
	move.w	d2,rd_bottom
.n:	add.w	d1,rd_x
	rts

	section	bss
rd_frame:	ds.b	RD_FRAME+4
rd_list:	ds.w	3*RD_MOST	; x, y, character
rd_n:		ds.w	1
rd_bottom:	ds.w	1
rd_x0:		ds.w	1
rd_x1:		ds.w	1
rd_y1:		ds.w	1
rd_x:		ds.w	1
rd_y:		ds.w	1
rd_guard:	ds.w	1
rd_look:	ds.w	5		; the face's pictures now (as rd_frames), their version
rd_look_version:	ds.w	1
	section	text
