; scenedraw.i - the scenes' drawing (68030) : the drivers' entries the scene engine calls, on the PC's memory as it is
; (scene.i) : DF16 (SUPERTM.DRV 0x15e9 : a sprite scaled into a window), DEEA (TM.DRV 0x1930 : a window filled), DEE6
; (TM.DRV 0x1990 : a window copied). Models : scale.draw, sceneeng.fill, sceneeng.copy (test_scenedraw.py : 0 wrong
; against the original) ; this file against the original by scripts/scene68_test.sh (DRAW=1).
; Each : a0 = its arguments (words, the first one first, as sc_args). Keeps d2-d7/a1-a6.
; Needs scale.i assembled with SCL_BPP = 2 (the flight's true colour) : a sprite is drawn into en_tmp (320 x 200 words,
; all FFFF between two drawings) through the identity palette en_ident (the word = the colour's index), then the words
; of its box (scl_box) that it wrote go into the window as bytes, and back to FFFF. scl_trig : the caller's (the
; player's SUPERTM.DRV tables, |cos| then |sin|).
; The images : a SUPERTM collection block (long : its size, then the offsets of its images ; each : extents right,
; left, top, bottom, then its lines : key (n << 1 | RLE), x, y, pixels) prepared into scale.i's format at its first
; drawing (en_prep : kept by the block's address and the image's number ; en_flush forgets them : a new load).

EN_TMP_LINE	equ	640			; (= SCL_LINE)
EN_CACHE	equ	512			; images kept
EN_ARENA	equ	$80000			; their prepared bytes
EN_ROOM		equ	$50000			; room left before an image is prepared (640 x 480 at most)

; en_draw_init : en_tmp all FFFF, en_ident 0..255, no image prepared
en_draw_init:
	movem.l	d0-d1/a0,-(sp)
	lea	en_tmp,a0
	move.w	#320*200/2-1,d0
	moveq	#-1,d1
.c:	move.l	d1,(a0)+
	dbra	d0,.c
	lea	en_ident,a0
	moveq	#0,d0
.i:	move.w	d0,(a0)+
	addq.w	#1,d0
	cmp.w	#256,d0
	bne	.i
	movem.l	(sp)+,d0-d1/a0
en_flush:
	clr.w	en_nkept
	move.l	#en_arena,en_free
	rts

; en_desc : d0.w = a window's descriptor (DS) -> a1 = its buffer (B + segment * 16), a2 = its lines' table (DS), d4-d7 = x0,
; y0, x1, y1 (signed words)
en_desc:
	moveq	#0,d1
	move.w	d0,d1
	lea	(a5,d1.l),a2
	moveq	#0,d1
	RW	(a2),d1
	lsl.l	#4,d1
	move.l	pc_base,a1
	add.l	d1,a1
	RW	4(a2),d4
	RW	6(a2),d5
	RW	8(a2),d6
	RW	10(a2),d7
	moveq	#0,d1
	RW	2(a2),d1
	lea	(a5,d1.l),a2
	rts

; en_row : a1 = buffer, a2 = table, d0.w = y, d1.w = x -> a0 = the pixel (the offset in its segment : 16 bits)
en_row:	move.w	d1,-(sp)
	add.w	d0,d0
	move.w	(a2,d0.w),d1
	lsr.w	#1,d0
	ror.w	#8,d1
	add.w	(sp)+,d1
	and.l	#$ffff,d1
	lea	(a1,d1.l),a0
	rts

; --- DEEA (TM.DRV 0x1930) : (descriptor, colour) : its box filled --------------------------------------------------------
en_fill:
	movem.l	d2-d7/a1-a2,-(sp)
	move.b	3(a0),d2			; (the colour : the low byte)
	move.w	(a0),d0
	bsr	en_desc
	move.w	d5,d0
.y:	cmp.w	d7,d0
	bgt	.r
	move.w	d4,d1
	bsr	en_row
	move.w	d6,d3
	sub.w	d4,d3
	bmi	.n
	addq.w	#1,d3
	move.b	d2,d1
	lsl.w	#8,d1
	move.b	d2,d1
	move.w	d1,-(sp)
	swap	d1
	move.w	(sp)+,d1
	move.w	d3,-(sp)
	lsr.w	#2,d3
	bra	.q1
.q:	move.l	d1,(a0)+
.q1:	dbra	d3,.q
	moveq	#3,d3
	and.w	(sp)+,d3
	bra	.x1
.x:	move.b	d2,(a0)+
.x1:	dbra	d3,.x
.n:	addq.w	#1,d0
	bra	.y
.r:	movem.l	(sp)+,d2-d7/a1-a2
	rts

; --- DEE6 (TM.DRV 0x1990) : (source, destination) : from the source's corner to the destination's, the smaller width and
; height (unsigned) --------------------------------------------------------------------------------------------------------
en_copy:
	movem.l	d2-d7/a1-a6,-(sp)
	move.w	2(a0),-(sp)
	move.w	(a0),d0
	bsr	en_desc
	move.l	a1,a3				; the source
	move.l	a2,a4
	sub.w	d4,d6
	addq.w	#1,d6				; its width
	sub.w	d5,d7
	addq.w	#1,d7				; its height
	move.w	d4,en_sx
	move.w	d5,en_sy
	move.w	d6,en_w
	move.w	d7,en_h
	move.w	(sp)+,d0
	bsr	en_desc
	sub.w	d4,d6
	addq.w	#1,d6
	sub.w	d5,d7
	addq.w	#1,d7
	cmp.w	en_w,d6
	bls	.w
	move.w	en_w,d6
.w:	cmp.w	en_h,d7
	bls	.h
	move.w	en_h,d7
.h:	moveq	#0,d3				; k
.l:	cmp.w	d7,d3
	bhs	.r
	move.w	d5,d0
	add.w	d3,d0
	move.w	d4,d1
	bsr	en_row
	move.l	a0,a6				; the destination's line
	exg	a1,a3
	exg	a2,a4
	move.w	en_sy,d0
	add.w	d3,d0
	move.w	en_sx,d1
	bsr	en_row				; the source's
	exg	a1,a3
	exg	a2,a4
	move.w	d6,d2
	lsr.w	#4,d2
	bra	.q1
.q:	move.l	(a0)+,(a6)+
	move.l	(a0)+,(a6)+
	move.l	(a0)+,(a6)+
	move.l	(a0)+,(a6)+
.q1:	dbra	d2,.q
	moveq	#15,d2
	and.w	d6,d2
	bra	.c1
.c:	move.b	(a0)+,(a6)+
.c1:	dbra	d2,.c
	addq.w	#1,d3
	bra	.l
.r:	movem.l	(sp)+,d2-d7/a1-a6
	rts

; --- DF16 (SUPERTM.DRV 0x15e9) : (window, x, y, image block (off, seg), its image, angle, size, flags) ----------------------
en_draw:
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	a0,a4
	move.w	6(a4),d0
	move.w	8(a4),d1
	bsr	vm_lin
	move.w	10(a4),d0
	bsr	en_prep				; -> a0, or 0 : an image past the end : nothing drawn
	beq	.r
	move.l	a0,a3
	lea	en_keep,a0			; (the scaler's settings : the flight's, given back)
	move.l	scl_target,(a0)+
	move.l	scl_palette,(a0)+
	move.l	scl_clip,(a0)+
	move.l	scl_clip+4,(a0)+
	move.l	scl_x,(a0)+
	move.l	scl_s,(a0)+
	move.w	scl_flags,(a0)+
	move.w	#1,en_kept_on
	move.w	(a4),d0
	bsr	en_desc
	movem.w	d4-d7,scl_clip
	movem.l	a1-a2,en_win
	move.w	2(a4),scl_x
	move.w	4(a4),scl_y
	move.w	14(a4),scl_s
	move.w	12(a4),d0			; the angle : 0-359 (360 : 0)
	bpl	.a
	add.w	#360,d0
.a:	cmp.w	#360,d0
	blt	.b
	sub.w	#360,d0
.b:	move.w	d0,scl_angle
	move.w	16(a4),scl_flags
	ifeq	SCL_BPP-1			; (SCENE.PRG : the scaler writes bytes) : straight into the window
	movem.l	en_win,a1-a2
	movem.w	scl_clip,d4-d7
	move.w	d5,d0
	moveq	#0,d1
	bsr	en_row
	move.l	a0,a6				; its first line
	move.w	d7,d0
	moveq	#0,d1
	bsr	en_row
	sub.l	a6,a0
	move.w	d7,d0
	sub.w	d5,d0
	mulu.w	#SCL_LINE,d0
	cmp.l	d0,a0
	bne	.apart
	move.w	d5,d0
	muls.w	#SCL_LINE,d0
	move.l	a6,d1
	sub.l	d0,d1
	move.l	d1,scl_target
	clr.w	scl_single
	move.l	a3,a0
	bsr	scl_draw
	bra	.r
.apart:	lea	en_tmp,a6			; a window of another width : its box into en_tmp, drawn, and back
	moveq	#0,d3
	bsr	.move
	move.l	#en_tmp,scl_target
	clr.w	scl_single
	move.l	a3,a0
	bsr	scl_draw
	movem.l	en_win,a1-a2
	movem.w	scl_clip,d4-d7
	lea	en_tmp,a6
	moveq	#1,d3
	bsr	.move
	bra	.r
.move:	cmp.w	d7,d5
	bgt	.mr
	move.w	d5,d0
	move.w	d4,d1
	bsr	en_row
	move.w	d5,d0
	muls.w	#SCL_LINE,d0
	add.w	d4,d0
	lea	(a6,d0.l),a4
	tst.w	d3
	beq	.mk
	exg	a0,a4
.mk:	move.w	d6,d2
	sub.w	d4,d2
	bmi	.mn
.mc:	move.b	(a0)+,(a4)+
	dbra	d2,.mc
.mn:	addq.w	#1,d5
	bra	.move
.mr:	rts
	else
	move.l	#en_tmp,scl_target
	move.l	#en_ident,scl_palette
	clr.w	scl_single
	move.l	a3,a0
	bsr	scl_draw
	tst.w	scl_nboite
	beq	.r
	movem.l	en_win,a1-a2			; the box's words written -> the window's bytes (the box within the clip : a pixel
	movem.w	scl_box,d4-d7			; is drawn only there ; the box of an image drawn as nothing can be outside)
	lea	scl_clip,a0
	cmp.w	(a0),d4
	bge	.c0
	move.w	(a0),d4
.c0:	cmp.w	2(a0),d5
	bge	.c1
	move.w	2(a0),d5
.c1:	cmp.w	4(a0),d6
	ble	.c2
	move.w	4(a0),d6
.c2:	cmp.w	6(a0),d7
	ble	.c3
	move.w	6(a0),d7
.c3:	cmp.w	d4,d6
	blt	.r
	lea	en_tmp,a3
	move.w	d5,d0
.y:	cmp.w	d7,d0
	bgt	.r
	move.w	d0,d1
	mulu.w	#EN_TMP_LINE,d1
	lea	(a3,d1.l),a4
	move.w	d4,d1
	add.w	d1,d1
	add.w	d1,a4
	move.w	d4,d1
	bsr	en_row
	move.w	d6,d3
	sub.w	d4,d3
	moveq	#-1,d2
.x:	move.w	(a4),d1
	cmp.w	d2,d1
	beq	.s
	move.b	d1,(a0)
	move.w	d2,(a4)
.s:	addq.l	#2,a4
	addq.l	#1,a0
	dbra	d3,.x
	addq.w	#1,d0
	bra	.y
	endc
.r:	tst.w	en_kept_on
	beq	.r1
	clr.w	en_kept_on
	lea	en_keep,a0
	move.l	(a0)+,scl_target
	move.l	(a0)+,scl_palette
	move.l	(a0)+,scl_clip
	move.l	(a0)+,scl_clip+4
	move.l	(a0)+,scl_x
	move.l	(a0)+,scl_s
	move.w	(a0)+,scl_flags
.r1:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; --- 0x15c76 "%s%P" : (format off, seg, a string (DS)) : the string in the text context A83A (+0 its window, +2 x, +4 y,
; +6 its font (far), +A colour, +B the font's background colour, +10 the mode : 2 centred), as radio.layout : lines cut at
; the spaces before the box's right side ; a character drawn if its whole height is above the box's bottom. The font :
; height (word), the keys of the foreground and the background (bytes), widths (256 bytes), offsets (256 low, 256 high
; bytes), the pictures (lines of width bytes ; FF : transparent). -------------------------------------------------------
; A866 on : the other kind of font (the end credits' : a collection of images, en_text2).
en_text:
	movem.l	d2-d7/a1-a4,-(sp)
	tst.b	$a866(a5)
	beq	.one
	tst.l	$a86f(a5)
	beq	.none
	bsr	en_text2
.none:	movem.l	(sp)+,d2-d7/a1-a4
	rts
.one:
	moveq	#0,d0
	move.w	4(a0),d0
	lea	(a5,d0.l),a4			; the string
	moveq	#0,d0
	RW	$a83a(a5),d0
	lea	(a5,d0.l),a3			; the context
	RW	2(a3),d0
	move.w	d0,et_x
	RW	4(a3),d0
	move.w	d0,et_y
	move.b	$a(a3),et_c
	move.b	$b(a3),et_back
	RW	$10(a3),d0
	move.w	d0,et_mode
	RW	6(a3),d0
	RW	8(a3),d1
	bsr	vm_lin
	move.l	a0,et_font
	RW	(a3),d0
	bsr	en_desc
	movem.w	d4-d7,et_box
	move.l	et_font,a3
	RW	(a3),d0
	move.w	d0,et_high
	moveq	#0,d4				; at
.line:	move.w	d4,d5				; start
	move.w	d4,d6
	tst.b	(a4,d6.w)
	beq	.w1
.w0:	move.b	(a4,d6.w),d0			; the first word : on its line whatever its width
	addq.w	#1,d6
	tst.b	d0
	beq	.w1
	cmp.b	#10,d0
	beq	.w1
	cmp.b	#' ',d0
	bne	.w0
	subq.w	#1,d6
.w1:	move.w	et_x,d1				; the words that fit before x1 : d6 = their end
	move.w	d4,d7
.fit:	moveq	#0,d0
	move.b	(a4,d7.w),d0
	beq	.nl
	cmp.b	#10,d0
	bne	.fs
.nl:	move.w	d7,d6
	addq.w	#1,d6
	bra	.room
.fs:	cmp.b	#' ',d0
	bne	.fw
	move.w	d7,d6
.fw:	addq.w	#1,d7
	moveq	#0,d2
	move.b	4(a3,d0.w),d2
	add.w	d2,d1
	cmp.w	et_box+4,d1			; (unsigned)
	blo	.fit
.room:	moveq	#0,d1				; their width
	move.w	d5,d7
.wa:	cmp.w	d6,d7
	bge	.wb
	moveq	#0,d0
	move.b	(a4,d7.w),d0
	moveq	#0,d2
	move.b	4(a3,d0.w),d2
	add.l	d2,d1
	addq.w	#1,d7
	bra	.wa
.wb:	cmp.w	#2,et_mode
	bne	.draw
	tst.b	(a4,d5.w)
	beq	.draw
	move.w	et_box+4,d0			; room = x1 - x + 1 ; centred : x += (room - width + 1) >> 1
	ext.l	d0
	move.w	et_x,d2
	ext.l	d2
	sub.l	d2,d0
	addq.l	#1,d0
	cmp.l	d0,d1
	bgt	.draw
	sub.l	d1,d0
	addq.l	#1,d0
	asr.l	#1,d0
	add.w	d0,et_x
.draw:	move.w	d5,d7
.dc:	cmp.w	d6,d7
	bge	.dn
	moveq	#0,d0
	move.b	(a4,d7.w),d0
	beq	.dn
	bsr	et_char
	addq.w	#1,d7
	bra	.dc
.dn:	move.w	d6,d4				; at = end
	tst.w	d6
	beq	.f				; (end 0 : s[-1], the string's 0 : the end)
	move.b	-1(a4,d6.w),d0
	beq	.f
	cmp.b	#10,d0
	beq	.line
	move.w	et_box,et_x			; a new line (0x1598b), the spaces skipped
	move.w	et_y,d0
	add.w	et_high,d0
	cmp.w	et_box+6,d0
	bge	.sk
	move.w	d0,et_y
.sk:	cmp.b	#' ',(a4,d4.w)
	bne	.line
	addq.w	#1,d4
	bra	.sk
.f:	movem.l	(sp)+,d2-d7/a1-a4
	rts

; en_text2 (0x3988f, 0x39821, 0x397b4) : a0 = as en_text : the same with a font that is a collection : the image of a character : its code
; - 21h, as wide as its extents + 1 (below 21h : 5, nothing drawn) ; +10 the mode : 0 left, 1 right, 2 centred, in the window. A line
; too long : cut before its last spaces or signs (the table A93B), the rest at the same height, as the original. Destroys d0-d7/a0-a4.
en_text2:
	moveq	#0,d0
	move.w	4(a0),d0
	lea	(a5,d0.l),a4			; the string
	moveq	#0,d0
	RW	$a83a(a5),d0
	lea	(a5,d0.l),a3			; the context
	lea	et_args,a0
	RW	(a3),d0
	move.w	d0,(a0)				; en_draw's arguments : window, x, y, images (far), image, angle, scale, flags
	RW	4(a3),d0
	move.w	d0,4(a0)
	RW	6(a3),d0
	move.w	d0,6(a0)
	RW	8(a3),d1
	move.w	d1,8(a0)
	clr.w	12(a0)
	move.w	#$100,14(a0)
	clr.w	16(a0)
	bsr	vm_lin
	move.l	a0,et_font
	move.b	$10(a3),d0
	ext.w	d0
	move.w	d0,et_mode
	RW	(a3),d0
	bsr	en_desc
	movem.w	d4-d7,et_box
	sub.w	d4,d6
	addq.w	#1,d6				; d6 = the window's width
	move.l	a4,a2				; a2 = the line's start
	bra	.more
.line:	moveq	#0,d5				; d5 = its width, a1 = its end
	move.l	a2,a1
.c:	move.b	(a1),d7
	beq	.cut
	cmp.b	#10,d7
	beq	.cut
	bsr	.width
	add.w	d0,d5
	cmp.w	d6,d5
	blt	.next
	moveq	#$e,d1				; too long
	bsr	.kind
	bne	.b1
	sub.w	d0,d5
	bra	.cut
.b0:	sub.w	d0,d5
	subq.l	#1,a1
	move.b	(a1),d7
	bsr	.width
.b1:	moveq	#$c,d1
	bsr	.kind
	bne	.b0
	bra	.cut
.next:	addq.l	#1,a1
	bra	.c
.cut:	move.w	et_box,d1			; its place
	move.w	et_mode,d0
	beq	.x
	subq.w	#1,d0
	beq	.right
	subq.w	#1,d0
	bne	.go
	move.w	d6,d0
	sub.w	d5,d0
	ext.l	d0
	divs.w	#2,d0
	add.w	d0,d1
	bra	.x
.right:	move.w	et_box+4,d1
	sub.w	d5,d1
	addq.w	#1,d1
.x:	move.w	d1,et_args+2
.go:	cmp.l	a1,a2
	bhs	.done
	move.b	(a2)+,d7
	bsr	.width				; -> d0.w, d1.w = its image or -1
	move.w	d0,-(sp)
	tst.w	d1
	bmi	.nd
	move.w	d1,et_args+10
	lea	et_args,a0
	bsr	en_draw
.nd:	move.w	(sp)+,d0
	add.w	d0,et_args+2
	bra	.go
.done:	cmp.b	#10,(a1)
	bne	.more
	moveq	#0,d0				; a new line : the height of the first image + 3
	bsr	.image
	RW	4(a0),d0
	RW	6(a0),d1
	add.w	d1,d0
	addq.w	#3,d0
	add.w	d0,et_args+4
	addq.l	#1,a2
.more:	tst.b	(a2)
	bne	.line
	rts
; d7.b = a character -> d0.w = its width, d1.w = its image (-1 : none)
.width:	moveq	#5,d0
	moveq	#-1,d1
	cmp.b	#$21,d7
	blt	.wr
	moveq	#-$21,d1
	add.b	d7,d1
	ext.w	d1
	move.w	d1,d0
	bsr	.image
	RW	(a0),d0
	move.w	d2,-(sp)
	RW	2(a0),d2
	add.w	d2,d0
	addq.w	#2,d0
	move.w	(sp)+,d2
.wr:	rts
; d0.w = an image of the font -> a0 = it
.image:	move.l	d1,-(sp)
	move.l	et_font,a0
	ext.l	d0
	RL	4(a0,d0.l*4),d1
	add.l	d1,a0
	move.l	(sp)+,d1
	rts
; d7.b = a character, d1.b = bits -> Z clear : it is one of these. Keeps d0.
.kind:	movem.l	d0/a0,-(sp)
	move.b	d7,d0
	ext.w	d0
	ext.l	d0
	add.l	#$a93b,d0
	lea	(a5,d0.l),a0
	and.b	(a0),d1
	movem.l	(sp)+,d0/a0			; (keeps the flags)
	rts

; et_char : d0.w = a character at (et_x, et_y) (0x15928) : a1, a2 the window, a3 the font. Keeps d4-d7/a3-a4.
et_char:
	movem.l	d4-d7/a4,-(sp)
	cmp.w	#10,d0
	bne	.g
	move.w	et_box,et_x
	move.w	et_high,d1
	add.w	d1,et_y
	bra	.r
.g:	moveq	#0,d6
	move.b	4(a3,d0.w),d6			; its width
	move.w	et_x,d2
	add.w	d6,d2
	subq.w	#1,d2
	cmp.w	et_box+4,d2
	ble	.in
	move.w	et_box,et_x
	move.w	et_high,d2
	add.w	d2,et_y
.in:	move.w	et_y,d2
	add.w	et_high,d2
	cmp.w	et_box+6,d2
	bgt	.n
	moveq	#0,d1				; its picture
	move.b	$204(a3,d0.w),d1
	lsl.w	#8,d1
	move.b	$104(a3,d0.w),d1
	lea	(a3,d1.l),a4
	move.b	2(a3),d4			; the keys
	move.b	3(a3),d5
	move.w	et_y,d0
	move.w	et_high,d7
	bra	.y1
.y:	move.w	et_x,d1
	bsr	en_row
	move.w	d6,d3
	bra	.x1
.x:	move.b	(a4)+,d2
	cmp.b	d4,d2
	bne	.k
	move.b	et_c,d2
	bra	.p
.k:	cmp.b	d5,d2
	bne	.p
	move.b	et_back,d2
.p:	cmp.b	#$ff,d2
	beq	.t
	move.b	d2,(a0)
.t:	addq.l	#1,a0
.x1:	dbra	d3,.x
	addq.w	#1,d0
.y1:	dbra	d7,.y
.n:	add.w	d6,et_x
.r:	movem.l	(sp)+,d4-d7/a4
	rts

; en_prep : a0 = a collection block, d0.w = an image's number -> a0 = it prepared (scale.i's format), Z clear ; a0 = 0, Z
; set : past the end of the block. Keeps d2-d7/a1-a6.
en_prep:
	movem.l	d2-d5/a1-a3,-(sp)
	and.l	#$ffff,d0
	RL	4(a0),d1			; the first offset : (number + 1) * 4
	lsr.l	#2,d1
	subq.l	#1,d1
	cmp.l	d1,d0
	bhs	.none
	lea	en_kept,a1			; kept ?
	move.w	en_nkept,d1
	bra	.k1
.k:	cmp.l	(a1),a0
	bne	.k0
	cmp.w	4(a1),d0
	beq	.found
.k0:	lea	10(a1),a1
.k1:	dbra	d1,.k
	move.l	en_free,d1			; prepared now (room : else all forgotten)
	cmp.l	#en_arena+EN_ARENA-EN_ROOM,d1
	bhi	.fl
	cmp.w	#EN_CACHE,en_nkept
	blo	.p
.fl:	bsr	en_flush
	lea	en_kept,a1
.p:	move.l	a0,(a1)+
	move.w	d0,(a1)+
	move.l	en_free,a2
	move.l	a2,(a1)
	subq.l	#6,a1
	addq.w	#1,en_nkept
	lsl.l	#2,d0
	RL	4(a0,d0.l),d1
	lea	(a0,d1.l),a3			; the image
	moveq	#4-1,d2				; its extents
.e:	RW	(a3)+,d1
	move.w	d1,(a2)+
	dbra	d2,.e
.line:	RW	(a3),d3				; key
	tst.w	d3
	beq	.end
	RW	2(a3),d1
	RW	4(a3),d4
	addq.l	#6,a3
	moveq	#0,d5
	move.w	d3,d5
	lsr.w	#1,d5				; n
	move.w	d5,(a2)+
	move.w	d1,(a2)+
	move.w	d4,(a2)+
	move.l	a2,d4				; (its pixels' start)
	btst	#0,d3
	bne	.rle
	move.w	d5,d2
	bra	.r1
.r0:	move.b	(a3)+,(a2)+
.r1:	dbra	d2,.r0
	bra	.pad
.rle:	move.l	a2,d1
	sub.l	d4,d1
	cmp.l	d5,d1
	bhs	.cut
	moveq	#0,d1
	move.b	(a3)+,d1
	lsr.w	#1,d1
	bcc	.lit
	move.b	(a3)+,d2			; c >> 1 times the next byte
	bra	.f1
.f0:	move.b	d2,(a2)+
.f1:	dbra	d1,.f0
	bra	.rle
.l0:	move.b	(a3)+,(a2)+			; c >> 1 bytes
.lit:	dbra	d1,.l0
	bra	.rle
.cut:	move.l	d4,a2				; (n pixels exactly)
	add.l	d5,a2
.pad:	btst	#0,d5
	beq	.line
	clr.b	(a2)+
	bra	.line
.end:	clr.w	(a2)+
	move.l	a2,en_free
.found:	move.l	6(a1),a0
	movem.l	(sp)+,d2-d5/a1-a3
	moveq	#1,d0				; Z clear
	rts
.none:	sub.l	a0,a0
	movem.l	(sp)+,d2-d5/a1-a3
	moveq	#0,d0				; Z set
	rts

	section	bss
en_win:		ds.l	2
en_keep:	ds.w	13
en_kept_on:	ds.w	1
et_font:	ds.l	1
et_args:	ds.w	9
et_x:		ds.w	1
et_y:		ds.w	1
et_box:		ds.w	4
et_high:	ds.w	1
et_mode:	ds.w	1
et_c:		ds.b	1
et_back:	ds.b	1			; the window being drawn : its buffer, its table
en_sx:		ds.w	1
en_sy:		ds.w	1
en_w:		ds.w	1
en_h:		ds.w	1
en_nkept:	ds.w	1
en_free:	ds.l	1
en_kept:	ds.b	10*EN_CACHE		; block (long), image (word), prepared (long)
en_ident:	ds.w	256
en_tmp:		ds.w	320*200
en_arena:	ds.b	EN_ARENA
	section	text
