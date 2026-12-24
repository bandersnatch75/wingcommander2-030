; opening.i - the opening of the game (0x469e0, played by the title 0x38e51 the first time) : TITLE.VGA's orchestra before the Earth,
; the conductor and his taps, the players flying out, the ORIGIN FX logo coming in, its fireworks ; the music : MUSIC.R00 block 19 (the
; AdLib's too : MUSIC.A00 has none). The PC's memory as the scenes' (scene.i : a5 = DS) ; the drawing through the drivers' entries
; (en_draw : DED6, DF16 ; DEE6, DEEA, the fades : play.s). Each part : the function of the original named in its comment.
; Escape, another key or a button : the rest skipped (the flag B0:1BA, op_skip ; the title's animation skipped too, as the original).
; The pictures : one each 1/70 s at most (0x16264 waits for the VGA's retrace).
; -DOPEN_TEST (OPENT.PRG, tools-py/wc/opening.py) : no key ; the music's position A530 as the original's at each key check (OPENT.IN) ;
; a crc32 of each picture (the window's 320 x 128 bytes, then the DAC) -> OPENT.OUT.

OP_FIELD	equ	$920d			; the far pointers : FIELD.V00 block 1
OP_PLAYERS	equ	$cdac			; TITLE.VGA blocks 1 to 12 (1 : the logo ; 2-10 : the players ; 11 : the conductor ; 12 : fireworks)
OP_EARTH	equ	$cddc			; TITLE.VGA block 0
OP_TUNE		equ	$cde0			; MUSIC.R00 block 19
OP_FIRE		equ	$c720			; (a copy of block 12's : 0x382b0's)
OP_SLOTS	equ	$c724			; fireworks : 30 of 12 bytes : frame (-1 : free), x, y, kind, the effect's handle (far)
OP_REC		equ	$91bd			; the players' places : x, y, dx, dy ; the ninth : the conductor's ($9205)
OP_FRAMES	equ	$91a9			; their frames : a string each, 'a' = 0
OP_BATON	equ	$9192			; the conductor's frames ('p' : a tap, 'q' : its end)

; --- 0x469e0 ---------------------------------------------------------------------------------------------------------
op_main:
	movem.l	d0-d7/a0-a6,-(sp)
	WI	0,$a331(a5)
	move.l	$4ba.w,op_t0
	clr.l	op_shown
	move.w	#$935b,d0			; "music.r00"
	moveq	#$13,d1
	bsr	op_load
	lea	OP_TUNE(a5),a1
	bsr	op_put
	move.w	#$9365,d0			; "field.v00"
	moveq	#1,d1
	bsr	op_load
	lea	OP_FIELD(a5),a1
	bsr	op_put
	moveq	#0,d7
.b:	move.w	#$936f,d0			; "title.vga"
	move.w	d7,d1
	addq.w	#1,d1
	bsr	op_load
	lea	OP_PLAYERS(a5,d7.w*4),a1
	bsr	op_put
	addq.w	#1,d7
	cmp.w	#12,d7
	blo	.b
	move.l	OP_PLAYERS+44(a5),OP_FIRE(a5)
	move.w	#$9379,d0
	moveq	#0,d1
	bsr	op_load
	lea	OP_EARTH(a5),a1
	bsr	op_put
	bsr	op_screen			; 0x521ac
	clr.b	op_skip
	RW	OP_TUNE(a5),d0
	ARG	0,d0
	RW	OP_TUNE+2(a5),d0
	ARG	1,d0
	CALL	$153f0,2
	bsr	op_tuning			; 0x46bc7
	bsr	op_playing			; 0x46c15
	tst.b	op_skip
	bne	.end
	bsr	op_conductor			; 0x46d94
	tst.b	op_skip
	bne	.end
	bsr	op_fly				; 0x47103
	tst.b	op_skip
	bne	.end
	bsr	op_logo_in			; 0x47246 -> d7 : the logo's y
	bsr	op_music_card
	beq	.f
.w:	bsr	op_pos
	cmp.w	#3,d0
	bge	.f
	bsr	op_key
	tst.b	op_skip
	beq	.w
.f:	tst.b	op_skip
	bne	.end
	move.w	d7,d0
	bsr	op_fireworks			; 0x473e6
.end:	ARG	0,#0
	CALL	$14e8b,1
	ARG	0,#1
	moveq	#0,d0
	move.b	$8a82(a5),d0
	ARG	1,d0
	ARG	2,#$bd56
	CALL	$40220,3
	ARG	0,#$bd56
	moveq	#0,d0
	move.b	$8a82(a5),d0
	ARG	1,d0
	CALL	$deea,2
	CALL	$5790f,0
	moveq	#0,d7				; the blocks given back (0x18426 ; 0x7598 : FIELD's, its pointer cleared)
.g:	lea	OP_PLAYERS(a5,d7.w*4),a1
	bsr	op_give
	addq.w	#1,d7
	cmp.w	#13,d7
	blo	.g
	lea	OP_FIELD(a5),a1
	bsr	op_give
	clr.l	OP_FIELD(a5)
	lea	OP_TUNE(a5),a1
	bsr	op_give
	ARG	0,#$b3f8			; 0x5221d
	CALL	$161d5,1
	WI	0,$b3cc(a5)
	WI	$c7,$b3d0(a5)
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; d0.w = a file's name (DS), d1.w = a block -> d0 = seg:off (0x79c0 : 0x1361a ; none : the original's fatal error)
op_load:
	ARG	0,#0
	ARG	1,#0
	ARG	2,#0
	ARG	3,#0
	ARG	4,#0
	ARG	5,d1
	ARG	6,d0
	ARGDS	7
	CALL	$1361a,8
	swap	d1
	move.w	d0,d1
	move.l	d1,d0
	bne	.r
	ARG	0,#$528				; ("cannot load" : 0x7615's message)
	CALL	$4b381,1
.r:	rts
; d0 = seg:off -> (a1) : a far pointer of the PC
op_put:	move.l	d0,d1
	WL	d1,(a1)
	rts
; (a1) : a far pointer : its block given back (0x18426), if any
op_give:
	tst.l	(a1)
	beq	.r
	RW	(a1),d0
	ARG	0,d0
	RW	2(a1),d0
	ARG	1,d0
	CALL	$18426,2
.r:	rts

; 0x521ac : the screen filled ; the window B3F8 : 320 x 128, shown at line 24 (the screen's descriptor B3C6 : lines 24-151)
op_screen:
	ARG	0,#$bd56
	moveq	#0,d0
	move.b	$8a82(a5),d0
	ARG	1,d0
	CALL	$deea,2
	tst.w	$b3f8(a5)
	beq	.n
	ARG	0,#$b3f8
	CALL	$161d5,1
.n:	WI	$18,$b3cc(a5)
	WI	$97,$b3d0(a5)
	WI	0,$b3fc(a5)
	WI	$13f,$b400(a5)
	WI	0,$b3fe(a5)
	WI	$7f,$b402(a5)
	ARG	0,#0
	moveq	#0,d0
	move.b	$8a82(a5),d0
	ARG	1,d0
	ARG	2,#$b3f8
	CALL	$15f10,3
	tst.w	d0
	bne	.r
	ARG	0,#$52c
	CALL	$4b381,1
.r:	rts

; --- drawing ---------------------------------------------------------------------------------------------------------
; op_image : a1 = a far pointer of the PC (an image collection), d0.w = its image, d1.w, d2.w = where, in B3F8 (DED6) ;
; op_scaled : d3.w = the scale (DF16, angle and flags 0). Keeps all.
op_image:
	move.l	d3,-(sp)
	move.w	#$100,d3
	bsr	op_scaled
	move.l	(sp)+,d3
	rts
op_scaled:
	movem.l	d0/a0,-(sp)
	lea	op_args,a0
	move.w	#$b3f8,(a0)
	move.w	d1,2(a0)
	move.w	d2,4(a0)
	move.w	d0,10(a0)
	RW	(a1),d0
	move.w	d0,6(a0)
	RW	2(a1),d0
	move.w	d0,8(a0)
	clr.w	12(a0)
	move.w	d3,14(a0)
	clr.w	16(a0)
	bsr	en_draw
	movem.l	(sp)+,d0/a0
	rts
; 0x46b90 (y) : the field, the Earth at (160, d2)
op_back:
	movem.l	d0-d2/a1,-(sp)
	move.w	d2,-(sp)
	lea	OP_FIELD(a5),a1
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	op_image
	lea	OP_EARTH(a5),a1
	move.w	#$a0,d1
	move.w	(sp)+,d2
	bsr	op_image
	movem.l	(sp)+,d0-d2/a1
	rts
; the field alone
op_field:
	movem.l	d0-d2/a1,-(sp)
	lea	OP_FIELD(a5),a1
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	op_image
	movem.l	(sp)+,d0-d2/a1
	rts
; d5.w = player k (0-9) : its place -> d1, d2 ; its image collection -> a1
op_player:
	lea	OP_REC(a5),a0
	RW	(a0,d5.w*8),d1
	RW	2(a0,d5.w*8),d2
	lea	OP_PLAYERS+4(a5,d5.w*4),a1
	rts
; d5.w = player k, d6.w = the place in its string -> d0.w : its frame
op_frame:
	moveq	#0,d0
	RW	OP_FRAMES(a5,d5.w*2),d0
	add.w	d6,d0
	move.b	(a5,d0.l),d0
	sub.w	#$61,d0
	ext.w	d0
	rts
; d7.w = the logo's y, d3.w = its scale (0x47077) : ORIGIN, FX, tm, around the box of FX at x 162
op_logo:
	movem.l	d0-d2/a1,-(sp)
	lea	OP_PLAYERS(a5),a1
	moveq	#1,d0
	move.w	#$a2,d1
	move.w	d7,d2
	bsr	op_box				; -> op_b : x0, y0, x1, y1
	moveq	#0,d0
	move.w	op_b,d1
	bsr	op_scaled
	moveq	#1,d0
	move.w	#$a3,d1
	bsr	op_scaled
	moveq	#2,d0
	move.w	op_b+4,d1
	addq.w	#1,d1
	bsr	op_scaled
	movem.l	(sp)+,d0-d2/a1
	rts

; DF1E (SUPERTM.DRV : the box of a drawing, angle 0, no mirror) : a1 = far pointer, d0.w = image, d1.w, d2.w = where, d3.w = scale ->
; op_b (x0, y0, x1, y1 : the bounds, not clipped ; as instr_draw.i's in_box, 0x708 of the driver). Keeps all.
op_box:
	movem.l	d0-d7/a0-a1,-(sp)
	move.w	d1,op_bx
	move.w	d2,op_by
	move.w	d3,op_bs
	move.w	d0,-(sp)
	RW	(a1),d0
	RW	2(a1),d1
	bsr	vm_lin
	move.w	(sp)+,d0
	bsr	en_prep				; -> a0 : extents right, left, top, bottom
	beq	.r
	movem.w	(a0),d4-d7
	move.w	d5,d2				; left
	move.w	d6,d3				; top
	add.w	d5,d4				; widths
	addq.w	#1,d4
	move.w	d6,d5
	add.w	d7,d5
	addq.w	#1,d5
	lea	op_b,a1
	move.w	op_bx,d0
	bsr	.axis
	addq.l	#2,a1
	move.w	op_by,d0
	move.w	d3,d2
	move.w	d5,d4
	bsr	.axis
.r:	movem.l	(sp)+,d0-d7/a0-a1
	rts
; d0 = place, d2 = extent, d4 = length, d3.w (op_s) = scale -> (a1), 4(a1)
.axis:	move.w	op_bs,d6
	cmp.w	#$100,d6
	bhs	.big
	and.l	#$ff,d2
	and.l	#$ff,d4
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
	bra	.put
.big:	and.l	#$ffff,d2
	and.l	#$ffff,d4
	mulu.w	d6,d2
	move.l	d2,d1
	lsr.l	#8,d1
	sub.w	d1,d0
	neg.l	d2
	and.l	#$ff,d2
	mulu.w	d6,d4
	add.l	d2,d4
	lsr.l	#8,d4
	subq.w	#1,d4
.put:	move.w	d0,(a1)
	add.w	d4,d0
	move.w	d0,4(a1)
	rts

; --- 0x5b45 : the window shown (each 1/70 s at most), the screen converted ------------------------------------------------
op_show:
	movem.l	d0-d7/a0-a4,-(sp)
	ifd	OPEN_TEST
	bsr	op_crc
	clr.l	op_reads
	else
.w:	move.l	$4ba.w,d0			; (picture n : not before n x 200 / 70 ticks of the 200 Hz clock)
	sub.l	op_t0,d0
	mulu.l	#7,d0
	move.l	op_shown,d1
	mulu.l	#20,d1
	cmp.l	d1,d0
	blo	.w
	endc
	addq.l	#1,op_shown
	ARG	0,#$b3f8
	ARG	1,#$b3c6
	CALL	$dee6,2
	bsr	pl_show
	movem.l	(sp)+,d0-d7/a0-a4
	rts
; --- 0x7cfa : a key or a button : op_skip set -------------------------------------------------------------------------
op_key:
	movem.l	d0-d1,-(sp)
	ifd	OPEN_TEST
	addq.l	#1,op_checks
	else
.k:	bsr	kb_take
	tst.w	d0
	bmi	.m
	btst	#7,d0
	bne	.k
	st	op_skip
.m:	tst.b	mouse_buttons
	beq	.r
	st	op_skip
	endc
.r:	movem.l	(sp)+,d0-d1
	rts
; -> d0.w : A530, the music's position ; Z : card 0 or 3 (no position : 0x469e0's tests)
op_pos:
	ifd	OPEN_TEST
	movem.l	d1/a0,-(sp)
	bsr	op_follow
	addq.l	#1,op_reads
	move.l	op_reads,$3e4.w
	move.w	op_a530,d0
	movem.l	(sp)+,d1/a0
	else
	moveq	#0,d0
	move.l	snd_a5,d1
	beq	.r
	move.l	d1,a0
	move.w	MU_POS(a0),d0			; (the player's block : the 68030's order, not the PC's)
	endc
.r:	rts
; Z = 0 : the card plays the music (A52C 1 or 2)
op_music_card:
	move.l	d0,-(sp)
	RW	$a52c(a5),d0
	cmp.w	#1,d0
	beq	.y
	cmp.w	#2,d0
	beq	.y
	moveq	#0,d0
	bra	.r
.y:	moveq	#1,d0
.r:	movem.l	(sp)+,d0			; (Z kept)
	rts
; 0x16ac7 (d0.w, d1.w) : a random number between them, from the generator A904 (32 bits : x 3, the low word added to the high one)
op_rnd:
	movem.l	d1-d4,-(sp)
	move.w	d0,d3
	move.w	d1,d4
	RW	$a904(a5),d0
	RW	$a906(a5),d1
	swap	d1
	move.w	d0,d1				; d1 = the state
	move.l	d1,d2
	add.l	d1,d1
	add.l	d2,d1
	swap	d0
	clr.w	d0
	add.l	d0,d1
	WW	d1,$a904(a5)
	swap	d1
	WW	d1,$a906(a5)			; d1.w = ax
	cmp.w	d4,d3
	bhs	.o
	exg	d3,d4
.o:	sub.w	d4,d3
	addq.w	#1,d3
	moveq	#0,d0
	tst.w	d3
	beq	.z
	and.l	#$ffff,d1
	divu.w	d3,d1
	swap	d1
	move.w	d1,d0
.z:	add.w	d4,d0
	movem.l	(sp)+,d1-d4
	rts
; B2 - 1 : Z = 1 when a picture is to be made (B2 back to B4)
op_due:
	move.l	d0,-(sp)
	RW	$b2(a5),d0
	subq.w	#1,d0
	WW	d0,$b2(a5)
	cmp.w	#1,d0
	bge	.n
	move.w	$b4(a5),$b2(a5)
	move.l	(sp)+,d0
	move.w	#4,ccr				; Z
	rts
.n:	move.l	(sp)+,d0
	move.w	#0,ccr
	rts

; --- 0x46bc7 : the orchestra (frames 0), revealed -------------------------------------------------------------------
op_tuning:
	moveq	#$18,d2
	bsr	op_back
	moveq	#0,d5
.l:	bsr	op_player
	moveq	#0,d0
	bsr	op_image
	addq.w	#1,d5
	cmp.w	#10,d5
	blo	.l
	ARG	0,#$b3c6
	ARG	1,#$b3f8
	CALL	$400f0,2
	rts
; the ten (the ninth the conductor) at the place d6 of their strings, the Earth at 24, shown
op_band:
	moveq	#$18,d2
	bsr	op_back
	moveq	#0,d5
.l:	bsr	op_player
	bsr	op_frame
	bsr	op_image
	addq.w	#1,d5
	cmp.w	#10,d5
	blo	.l
	bra	op_show

; --- 0x46c15 : the orchestra plays its strings forward, then back to a random place, until the music's position 1 --------
op_playing:
	movem.l	d2-d7,-(sp)
	moveq	#0,d3				; v2 : where the next run starts
	moveq	#0,d4				; v4 : the pictures
	WI	1,$b2(a5)
.run:	move.w	d3,d6
.f:	cmp.w	#$20,d6
	bge	.back
	bsr	.one
	bne	.r
	addq.w	#1,d6
	bra	.f
.back:	moveq	#$d,d0
	moveq	#0,d1
	bsr	op_rnd
	add.w	#9,d0
	move.w	d0,d3
	moveq	#$1f,d6
.b:	cmp.w	d3,d6
	blt	.e
	bsr	.one
	bne	.r
	subq.w	#1,d6
	bra	.b
.e:	RW	$a52c(a5),d0
	beq	.c
	cmp.w	#3,d0
	bne	.run
.c:	cmp.w	#$1e,d4
	ble	.run
.r:	movem.l	(sp)+,d2-d7
	rts
; a step : Z = 0 : the end (the position 1, or a key)
.one:	bsr	op_due
	bne	.k
	bsr	op_band
.k:	bsr	op_key
	bsr	op_pos
	cmp.w	#1,d0
	bge	.x
	tst.b	op_skip
	bne	.x
	addq.w	#1,d4
	cmp.w	d0,d0
	rts
.x:	moveq	#1,d0
	rts

; --- 0x46d94 : the conductor's twenty frames (p : a tap, q : its end, on the card's drums), then the music's position 2 -----
op_conductor:
	movem.l	d2-d7,-(sp)
	WI	1,$b2(a5)
	moveq	#0,d7
.l:	move.b	OP_BATON(a5,d7.w),d0
	cmp.b	#$70,d0
	bne	.q
	move.w	#$60,d2
	bsr	op_tap
	beq	.d
	WI	1,$b2(a5)
	bra	.d
.q:	cmp.b	#$71,d0
	bne	.d
	moveq	#0,d2
	bsr	op_tap
	beq	.d
	WI	1,$b2(a5)
.d:	bsr	op_due
	bne	.k
	moveq	#$18,d2
	bsr	op_back
	moveq	#$1f,d6
	moveq	#0,d5
.p:	bsr	op_player
	bsr	op_frame
	bsr	op_image
	addq.w	#1,d5
	cmp.w	#9,d5
	blo	.p
	bsr	op_player
	moveq	#0,d0
	move.b	OP_BATON(a5,d7.w),d0
	sub.w	#$61,d0
	bsr	op_image
	bsr	op_show
.k:	bsr	op_key
	tst.b	op_skip
	bne	.r
	addq.w	#1,d7
	cmp.w	#20,d7
	blo	.l
	moveq	#$18,d2				; the last picture : drawn, shown once the music is there
	bsr	op_back
	moveq	#$1f,d6
	moveq	#0,d5
.e:	bsr	op_player
	bsr	op_frame
	bsr	op_image
	addq.w	#1,d5
	cmp.w	#9,d5
	blo	.e
	bsr	op_player
	moveq	#0,d0
	move.b	OP_BATON+20(a5),d0
	sub.w	#$61,d0
	bsr	op_image
	bsr	op_music_card
	beq	.r
.w:	bsr	op_key
	bsr	op_pos
	cmp.w	#2,d0
	bge	.s
	tst.b	op_skip
	beq	.w
.s:	bsr	op_show
.r:	movem.l	(sp)+,d2-d7
	rts
; a tap of the baton : d2.w = its velocity (0 : off) ; the AdLib : channel 18, note 30h ; the MT-32 : channel 10, note 25h (side stick) -> Z : no card
op_tap:
	movem.l	d0-d2/a5,-(sp)
	RW	$a52c(a5),d0
	cmp.w	#2,d0
	beq	.a
	cmp.w	#1,d0
	bne	.no
	moveq	#10,d0
	moveq	#$25,d1
	bra	.p
.a:	moveq	#18,d0
	moveq	#$30,d1
.p:	ifnd	OPEN_TEST
	move.l	snd_a5,d3
	beq	.y
	move.l	d3,a5
	SND_LOCK
	bsr	mu_note
	SND_UNLOCK
	endc
.y:	movem.l	(sp)+,d0-d2/a5
	moveq	#1,d3				; (Z = 0)
	rts
.no:	movem.l	(sp)+,d0-d2/a5
	cmp.w	d0,d0
	rts

; --- 0x47103 : the players fly out, growing (their last frames) --------------------------------------------------------
op_fly:
	movem.l	d2-d7,-(sp)
	WI	1,$b2(a5)
	moveq	#1,d7				; si
.l:	cmp.w	#$78,d7
	bge	.r
	bsr	op_due
	bne	.k
	moveq	#$18,d2
	bsr	op_back
	moveq	#0,d5
.p:	bsr	op_player
	lea	OP_REC(a5),a0
	RW	4(a0,d5.w*8),d0
	muls.w	d7,d0
	add.w	d0,d1
	RW	6(a0,d5.w*8),d4
	move.w	d4,d0
	muls.w	d7,d0
	add.w	d0,d2
	move.w	d7,d3
	lsl.w	#2,d3
	muls.w	d4,d3
	add.w	#$100,d3
	cmp.w	#9,d5
	beq	.c
	moveq	#$1f,d6
	bsr	op_frame
	bra	.d
.c:	moveq	#0,d0
	move.b	OP_BATON+21(a5),d0
	sub.w	#$61,d0
.d:	bsr	op_scaled
	addq.w	#1,d5
	cmp.w	#10,d5
	blo	.p
	bsr	op_show
.k:	bsr	op_key
	tst.b	op_skip
	bne	.r
	move.w	d7,d0				; si + si / 4 + 1
	asr.w	#2,d0
	add.w	d0,d7
	addq.w	#1,d7
	bra	.l
.r:	movem.l	(sp)+,d2-d7
	rts

; --- 0x47246 : ORIGIN FX comes in (its scale 256000 / di), the Earth goes down (120000 / di), di from 5000 to 1000 -> d7 : its y
op_logo_in:
	movem.l	d2-d6,-(sp)
	moveq	#0,d4				; vE : the logo in front of the Earth
	moveq	#$3b,d7				; si : the logo's y
	WI	1,$b2(a5)
	move.w	#5000,d6			; di
	clr.w	op_v8
	clr.w	op_va
.l:	cmp.w	#1000,d6
	blt	.end
	moveq	#0,d5				; vC
	tst.w	op_v8
	bne	.a
	moveq	#1,d5
	move.l	#120000,d0
	divs.w	d6,d0
	move.w	d0,op_ey
	move.w	#200,op_v8
.a:	tst.w	op_va
	bne	.b
	moveq	#1,d5
	move.l	#256000,d0
	divs.w	d6,d0
	move.w	d0,op_s
	subq.w	#2,d7
	cmp.w	#3000,d6
	bgt	.c
	addq.w	#4,d7
.c:	move.w	#100,op_va
.b:	tst.w	d5
	beq	.k
	bsr	op_due
	bne	.k
	bsr	op_field
	lea	OP_PLAYERS(a5),a1
	moveq	#1,d0
	move.w	#$a2,d1
	move.w	d7,d2
	move.w	op_s,d3
	bsr	op_box
	move.w	op_b+6,d0
	cmp.w	op_ey,d0
	bge	.f
	moveq	#1,d4
.f:	tst.w	d4
	bne	.g
	bsr	op_logo
	bsr	op_earth
	bra	.s
.g:	bsr	op_earth
	bsr	op_logo
.s:	bsr	op_show
.k:	bsr	op_key
	tst.b	op_skip
	bne	.r
	subq.w	#1,d6
	subq.w	#1,op_v8
	subq.w	#1,op_va
	bra	.l
.end:	bsr	op_field
	move.w	op_s,d3
	bsr	op_logo
	bsr	op_show
.r:	movem.l	(sp)+,d2-d6
	rts
op_earth:
	movem.l	d0-d2/a1,-(sp)
	lea	OP_EARTH(a5),a1
	moveq	#0,d0
	move.w	#$a0,d1
	move.w	op_ey,d2
	bsr	op_image
	movem.l	(sp)+,d0-d2/a1
	rts

; --- 0x473e6 (d0.w : the logo's y) : fireworks around the logo, then thirty at once -------------------------------------
op_fireworks:
	movem.l	d2-d7,-(sp)
	move.w	d0,op_ly
	moveq	#0,d6				; di : the end asked
	clr.w	op_v8b				; v8 : the pictures
	CALL	$1436f,0
	lea	OP_SLOTS(a5),a0			; 0x38290 : all free
	moveq	#30-1,d0
.z:	move.w	#-1,(a0)
	lea	12(a0),a0
	dbra	d0,.z
.l:	tst.w	d6
	bne	.n
	bsr	op_music_card
	beq	.o
	bsr	op_pos
	cmp.w	#4,d0
	bge	.o
	moveq	#5,d0				; (one chance in six)
	bra	.t
.o:	moveq	#0,d0
.t:	moveq	#0,d1
	bsr	op_rnd
	tst.w	d0
	seq	d0
	and.w	#1,d0
	move.w	d0,op_v6
.n:	tst.w	op_v6
	beq	.d
	tst.w	d6
	bne	.d
	moveq	#0,d5				; a free slot among the first five : a new one
.f:	move.w	d5,d0
	bsr	op_slot
	cmp.w	#-1,(a0)
	beq	.new
	addq.w	#1,d5
	cmp.w	#5,d5
	blo	.f
	bra	.d
.new:	bsr	op_launch
.d:	bsr	op_field
	moveq	#5,d0
	bsr	op_bursts			; -> d0 : the slots free
	move.w	d0,d4
	move.w	op_ly,d7
	move.w	#$100,d3
	bsr	op_logo
	bsr	op_show
	addq.w	#1,op_v8b
	cmp.w	#1,d6
	bne	.e
	cmp.w	#5,d4
	beq	.last
.e:	bsr	op_music_card
	beq	.c
	bsr	op_pos
	cmp.w	#5,d0
	blt	.k
	bra	.end
.c:	cmp.w	#$a,op_v8b
	ble	.k
.end:	moveq	#1,d6
.k:	bsr	op_key
	tst.b	op_skip
	beq	.l
	bra	.r
.last:	moveq	#0,d5				; 29 at once, the thirtieth 4 pictures later
.a:	move.w	d5,d0
	bsr	op_slot
	bsr	op_launch
	addq.w	#1,d5
	cmp.w	#29,d5
	blo	.a
	moveq	#0,d5				; v2
.b:	addq.w	#1,d5
	cmp.w	#4,d5
	bne	.p
	moveq	#29,d0
	bsr	op_slot
	bsr	op_launch
.p:	bsr	op_field
	moveq	#30,d0
	bsr	op_bursts
	move.w	d0,d4
	move.w	op_ly,d7
	move.w	#$100,d3
	bsr	op_logo
	bsr	op_show
	bsr	op_key
	tst.b	op_skip
	bne	.r
	cmp.w	#30,d4
	bne	.b
	moveq	#29,d5				; (their sounds stopped)
.s:	move.w	d5,d0
	bsr	op_slot
	cmp.w	#-1,(a0)
	beq	.s1
	move.w	8(a0),d0
	ror.w	#8,d0
	ARG	0,d0
	move.w	10(a0),d0
	ror.w	#8,d0
	ARG	1,d0
	ARG	2,d5
	CALL	$14324,3
.s1:	subq.w	#1,d5
	bpl	.s
.r:	movem.l	(sp)+,d2-d7
	rts
; d0.w = a slot -> a0 (its words : the PC's order)
op_slot:
	mulu.w	#12,d0
	lea	OP_SLOTS(a5),a0
	add.l	d0,a0
	rts
; a0 = a slot : launched : frame 0, x, y, kind at random
op_launch:
	move.l	a0,-(sp)
	WI	0,(a0)
	move.w	#$13f,d0
	moveq	#0,d1
	bsr	op_rnd
	move.l	(sp),a0
	WW	d0,2(a0)
	moveq	#$7f,d0
	moveq	#0,d1
	bsr	op_rnd
	move.l	(sp),a0
	WW	d0,4(a0)
	moveq	#2,d0
	moveq	#0,d1
	bsr	op_rnd
	move.l	(sp)+,a0
	WW	d0,6(a0)
	rts
; 0x382b0 (B3F8, n) : the n slots, from the last : drawn (frame + 8 x kind), their next frame ; after the seventh : free, its sound
; stopped ; at the first : its sound (668h, panned by x ; the thirty with the AdLib : only the first eight) -> d0.w : the slots free
op_bursts:
	movem.l	d1-d7/a0-a2,-(sp)
	move.w	d0,d6				; n
	moveq	#0,d7				; free
	move.w	d6,d5
.l:	subq.w	#1,d5
	bmi	.r
	move.w	d5,d0
	bsr	op_slot
	move.l	a0,a2
	RW	(a2),d0
	cmp.w	#-1,d0
	bne	.on
	addq.w	#1,d7
	bra	.l
.on:	RW	6(a2),d1
	lsl.w	#3,d1
	add.w	d1,d0
	RW	2(a2),d1
	RW	4(a2),d2
	lea	OP_FIRE(a5),a1
	bsr	op_image
	RW	(a2),d0
	move.w	d0,d1
	addq.w	#1,d1
	WW	d1,(a2)
	cmp.w	#7,d0
	bne	.one
	WI	-1,(a2)
	tst.l	8(a2)
	beq	.l
	RW	8(a2),d0
	ARG	0,d0
	RW	10(a2),d0
	ARG	1,d0
	ARG	2,d5
	CALL	$14324,3			; (0x8577 : only a handle)
	bra	.l
.one:	cmp.w	#1,d1
	bne	.l
	cmp.w	#30,d6
	bne	.snd
	RW	$a52c(a5),d0
	cmp.w	#2,d0
	bne	.snd
	cmp.w	#7,d5
	bgt	.l
.snd:	tst.w	$70e(a5)			; (0x8548 : the effects on)
	beq	.l
	RW	2(a2),d0			; pan : 7Fh - x x 7Fh / 13Fh
	ext.l	d0
	mulu.l	#$7f,d0
	divs.l	#$13f,d0
	moveq	#$7f,d1
	sub.b	d0,d1
	ext.w	d1
	ARG	0,#$668
	ARGDS	1
	ARG	2,#0
	ARG	3,#$7f
	ARG	4,d1
	ARG	5,d5
	ARG	6,#1
	CALL	$13f4d,7
	WW	d0,8(a2)
	WW	d1,10(a2)
	bra	.l
.r:	move.w	d7,d0
	movem.l	(sp)+,d1-d7/a0-a2
	rts

	ifd	OPEN_TEST
; --- the test : OPENT.IN (words : A904, A906, A52C, B4, n, then n changes of A530 : picture (word), the checks since it (long),
; the value (word)) ; OPENT.OUT : the pictures (long), their crc32 (longs) --------------------------------------------
op_test:
	lea	op_crc_tab,a0			; the crc's table
	moveq	#0,d0
.t:	move.l	d0,d1
	moveq	#8-1,d2
.b:	lsr.l	#1,d1
	bcc	.n
	eor.l	#$edb88320,d1
.n:	dbra	d2,.b
	move.l	d1,(a0)+
	addq.w	#1,d0
	cmp.w	#256,d0
	bne	.t
	lea	op_in_name,a0
	lea	op_in,a1
	move.l	#OP_IN,d1
	bsr	cm_read_file
	lea	op_in,a0
	move.w	(a0)+,d0
	WW	d0,$a904(a5)
	move.w	(a0)+,d0
	WW	d0,$a906(a5)
	move.w	(a0)+,d0
	WW	d0,$a52c(a5)
	move.w	(a0)+,d0
	WW	d0,$b4(a5)
	addq.l	#2,a0
	move.l	a0,op_next
	clr.w	op_a530
	clr.l	op_reads
	clr.l	op_crcs
	bsr	op_main
	clr.w	-(sp)			; OPENT.OUT written
	pea	op_out_name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.r
	move.w	d0,d3
	move.l	op_crcs,d1
	addq.l	#1,d1
	lsl.l	#2,d1
	pea	op_crcs
	move.l	d1,-(sp)
	move.w	d3,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d3,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.r:	rts
; op_pos's : A530 as the original's code read it then (the pictures shown, the reads since the last)
op_follow:
	move.l	a0,-(sp)
	move.l	op_next,a0
.l:	move.w	(a0),d0
	cmp.w	#-1,d0
	beq	.r
	move.l	op_crcs,d1
	cmp.w	d1,d0
	bhi	.r
	blo	.y
	move.l	2(a0),d1
	cmp.l	op_reads,d1			; (the reads since the last picture : from 0)
	bhi	.r
.y:	move.w	6(a0),op_a530
	addq.l	#8,a0
	bra	.l
.r:	move.l	a0,op_next
	move.l	(sp)+,a0
	rts
; the window B3F8's lines, then the DAC -> a crc32 more
op_crc:
	movem.l	d0-d7/a0-a3,-(sp)
	move.w	#$b3f8,d0
	bsr	en_desc				; (a1, a2 ; d4-d7 : x0, y0, x1, y1)
	movem.w	d4-d7,op_win
	lea	op_crc_tab,a3
	moveq	#-1,d7
	move.w	op_win+2,d3
.y:	move.w	d3,d0
	move.w	op_win,d1
	bsr	en_row
	move.w	op_win+4,d2
	sub.w	op_win,d2
.x:	bsr	op_crc_byte
	dbra	d2,.x
	addq.w	#1,d3
	cmp.w	op_win+6,d3
	ble	.y
	lea	dac,a0
	move.w	#768-1,d2
.d:	bsr	op_crc_byte
	dbra	d2,.d
	not.l	d7
	ifd	OPEN_SAVE			; (picture n : its window's bytes and the DAC -> OPENT.WIN)
	cmp.l	#OPEN_SAVE,op_crcs
	bne	.ns
	bsr	op_save
.ns:
	endc
	lea	op_crcs,a0
	move.l	(a0),d0
	addq.l	#1,(a0)
	move.l	d7,4(a0,d0.l*4)
	move.l	(a0),$3e0.w			; (the pictures, the checks, A530 : for a look in Hatari)
	move.l	op_checks,$3e4.w
	move.w	op_a530,$3e8.w
	movem.l	(sp)+,d0-d7/a0-a3
	rts
	ifd	OPEN_SAVE
op_save:
	movem.l	d0-d7/a0-a3,-(sp)
	lea	op_win_buf,a3
	move.w	op_win+2,d3
.y:	move.w	d3,d0
	move.w	op_win,d1
	bsr	en_row
	move.w	#320-1,d2
.x:	move.b	(a0)+,(a3)+
	dbra	d2,.x
	addq.w	#1,d3
	cmp.w	#127,d3
	ble	.y
	lea	dac,a0
	move.w	#768-1,d2
.d:	move.b	(a0)+,(a3)+
	dbra	d2,.d
	clr.w	-(sp)
	pea	op_win_name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,d3
	pea	op_win_buf
	move.l	#320*128+768,-(sp)
	move.w	d3,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d3,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	movem.l	(sp)+,d0-d7/a0-a3
	rts
	endc
op_crc_byte:
	moveq	#0,d0
	move.b	(a0)+,d0
	eor.b	d7,d0
	lsr.l	#8,d7
	move.l	(a3,d0.w*4),d1
	eor.l	d1,d7
	rts

	section	data
op_in_name:	dc.b	"OPENT.IN",0
op_out_name:	dc.b	"OPENT.OUT",0
op_win_name:	dc.b	"OPENT.WIN",0
	even
	section	bss
OP_IN		equ	64000
OP_PICS		equ	1000
op_crc_tab:	ds.l	256
op_in:		ds.b	OP_IN
op_crcs:	ds.l	1+OP_PICS
op_next:	ds.l	1
op_checks:	ds.l	1
op_reads:	ds.l	1
op_a530:	ds.w	1
op_win:		ds.w	4
	ifd	OPEN_SAVE
op_win_buf:	ds.b	320*128+768
	endc
	section	text
	endc

	section	bss
op_t0:		ds.l	1
op_shown:	ds.l	1
op_args:	ds.w	9
op_b:		ds.w	4
op_bx:		ds.w	1
op_by:		ds.w	1
op_bs:		ds.w	1
op_s:		ds.w	1
op_ey:		ds.w	1
op_ly:		ds.w	1
op_v6:		ds.w	1
op_v8:		ds.w	1
op_va:		ds.w	1
op_v8b:		ds.w	1
op_skip:	ds.b	1
	even
	section	text
