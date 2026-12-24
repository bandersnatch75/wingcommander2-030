; scenerare.i - the scenes' functions called now and then (model : tools-py/wc/scenerare.py ; docs/analysis.md, "The scenes' rare
; functions") : the music's list, the films, a text at x, y, the windows, a scene run, the levels' start and end, small ones. The functions
; take a0 = their arguments (words, BE), pc_sp the original's sp, and return d0.w = ax, d1.w = dx. Keep d2-d7/a1-a6. The log (9512) :
; never there. With SOUND, the music's glue to music.i (0x14e8b, 0x153f0, 0x154cc).

RR_REGS		reg	d2-d7/a1-a4/a6
RR_REGS5	reg	d2-d7/a1-a6
RR_HEAD		equ	$93c2			; the music's list : +0 the piece (byte), +1 its data (far), +5 the one before, +9 the next
RR_FILMS	equ	$ce58			; 15 x (a film's block, 0)
RR_LOG		equ	$9512

; rr_there (0x4accc) : d0.l = seg:off -> Z : nothing (0:0 or DS:0). Destroys d1.
rr_there:
	tst.l	d0
	beq	.r
	tst.w	d0
	bne	.r
	move.l	d0,d1
	swap	d1
	cmp.w	ds_seg,d1
.r:	rts
; rr_card : Z : a music card (A52C 1 or 2). Destroys d0.
rr_card:
	RW	$a52c(a5),d0
	cmp.w	#1,d0
	beq	.r
	cmp.w	#2,d0
.r:	rts
; rr_near : d0.w = a near address -> d0.l = DS:it
rr_near:
	swap	d0
	move.w	ds_seg,d0
	swap	d0
	rts
rr_log:	moveq	#0,d0
	move.w	#RR_LOG,d0
	bra	sc_fail

; --- the pieces of music --------------------------------------------------------------------------------------
; 0x4b7fc (n, head) : piece n read into the list, unless it is there. Only with a card and expanded memory.
rr_music_load:
	movem.l	RR_REGS,-(sp)
	move.w	(a0),d7				; n
	moveq	#0,d6
	move.w	2(a0),d6			; head
	bsr	rr_card
	bne	.r
	tst.w	HP_EMS(a5)
	beq	.r
	tst.w	d6
	beq	.r
	RL	(a5,d6.l),d5			; p
	move.l	d5,d0
	bsr	rr_there
	bne	.walk
	move.w	#$987e,d2
	bsr	.made
	bsr	.read
	move.l	d4,d0
	bsr	rr_near
	WL	d0,(a5,d6.l)
	bra	.r
.walk:	move.l	d5,d0
	bsr	lin
	RL	9(a0),d0
	bsr	rr_there
	beq	.back
	move.l	d0,d5
	bra	.walk
.back:	move.l	d5,d0
	bsr	lin
	moveq	#0,d1
	move.b	(a0),d1
	cmp.w	d7,d1
	beq	.r				; (there already)
	RL	5(a0),d0
	bsr	rr_there
	beq	.new
	move.l	d0,d5
	bra	.back
.new:	move.w	#$98b5,d2
	bsr	.made
	tst.w	d4
	beq	.r
	move.l	d5,d0
	bsr	lin
	move.l	d4,d0
	bsr	rr_near
	WL	d0,5(a0)
	WL	d0,(a5,d6.l)
	WL	d5,9(a5,d4.l)
	bsr	.read
.r:	movem.l	(sp)+,RR_REGS
	rts
; .made : d2.w = the fatal message -> d4.l : 13 bytes of 0 in the near heap
.made:	ARG	0,#1
	ARG	1,#13
	ASK	$1cd9,2
	moveq	#0,d4
	move.w	d0,d4
	bne	.m1
	ARG	0,d2
	ASK	$4b381,1
	rts
.m1:	tst.w	RR_LOG(a5)
	bne	rr_log
	rts
; .read : d4.l = the record : its piece (0x4ff76, mode 2)
.read:	move.b	d7,(a5,d4.l)
	move.w	#$9d3e,d0
	bsr	vm_files2
	ARG	0,#2
	ARG	1,d7
	ARG	2,d0
	ARG	3,d1
	ASK	$4ff76,4
	WW	d0,1(a5,d4.l)
	WW	d1,3(a5,d4.l)
	rts

; 0x4b9be (n, head) : piece n out of the list (FFh : all)
rr_music_free:
	movem.l	RR_REGS,-(sp)
	move.w	(a0),d7
	moveq	#0,d6
	move.w	2(a0),d6
	RL	(a5,d6.l),d5
	bsr	rr_card
	bne	.r
	move.l	d5,d0
	bsr	rr_there
	beq	.r
.first:	move.l	d5,d0
	bsr	lin
	RL	5(a0),d0
	bsr	rr_there
	beq	.set
	move.l	d0,d5
	bra	.first
.set:	WL	d5,(a5,d6.l)
.l:	move.l	d5,d0
	bsr	rr_there
	beq	.r
	bsr	lin
	move.l	a0,a2
	RL	9(a2),d4			; the next
	moveq	#0,d3
	move.b	(a2),d3
	cmp.w	#$ff,d7
	beq	.it
	cmp.w	d7,d3
	bne	.n
.it:	move.l	d4,d0
	bsr	rr_there
	beq	.i1
	bsr	lin
	move.l	5(a2),5(a0)
.i1:	RL	5(a2),d0
	bsr	rr_there
	beq	.i2
	bsr	lin
	move.l	9(a2),9(a0)
.i2:	RL	(a5,d6.l),d0
	cmp.l	d5,d0
	bne	.i3
	WL	d4,(a5,d6.l)
.i3:	move.w	#$9d3e,d0
	bsr	vm_files2
	ARG	0,d3
	ARG	1,d0
	ARG	2,d1
	ASK	$5024d,3
	ARG	0,d5
	ASK	$508d,1
	tst.w	RR_LOG(a5)
	bne	rr_log
	cmp.w	#$ff,d7
	bne	.r
.n:	move.l	d4,d5
	bra	.l
.r:	movem.l	(sp)+,RR_REGS
	rts

; 0x4bb30 (n) : the data of piece n (far), 0 : not in the list
rr_music_find:
	movem.l	d2-d3,-(sp)
	move.w	(a0),d3
	RL	RR_HEAD(a5),d2
	move.l	d2,d0
	bsr	rr_there
	beq	.no
.first:	move.l	d2,d0
	bsr	lin
	RL	5(a0),d0
	bsr	rr_there
	beq	.l
	move.l	d0,d2
	bra	.first
.l:	move.l	d2,d0
	bsr	rr_there
	beq	.no
	bsr	lin
	moveq	#0,d0
	move.b	(a0),d0
	cmp.w	d3,d0
	beq	.it
	RL	9(a0),d2
	bra	.l
.it:	RL	1(a0),d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d3
	bra	hp_ret

; --- the films ------------------------------------------------------------------------------------------------
; 0x4cb1a (a sprite : far, n, the record : far) : it plays film n : +3B its file's name, +3F its first block ; 0x4cc2c
rr_film_start:
	movem.l	RR_REGS,-(sp)
	move.l	a0,a4
	bsr	hp_long
	move.l	d0,d7
	bsr	lin
	move.l	a0,a2				; the sprite
	move.w	4(a4),d3			; n
	lea	6(a4),a0
	bsr	hp_long
	bsr	lin
	move.l	a0,a3				; the record
	RL	4(a3),d0
	add.w	d3,d0
	bsr	lin
	moveq	#0,d2
	move.b	(a0),d2
	RL	$c(a3),d0
	bra	.t
.s:	bsr	strend				; (the names one after the other)
	addq.w	#1,d0
.t:	dbra	d2,.s
	WL	d0,$3b(a2)
	RL	8(a3),d0
	add.w	d3,d0
	bsr	lin
	moveq	#0,d0
	move.b	(a0),d0
	WW	d0,$3f(a2)
	clr.w	$37(a2)
	clr.w	$39(a2)
	clr.w	$e(a2)
	move.w	$93d8(a5),$41(a2)
	ARG	0,d7
	swap	d7
	ARG	1,d7
	ASK	$4cc2c,2
	movem.l	(sp)+,RR_REGS
	rts

; 0x4cc2c (a sprite : far) : its image +E past its block's last (+39) : the next block (+6 ; +37 its first image), 15 read at a time ;
; past the film's (+C) : the end
rr_film_next:
	movem.l	RR_REGS,-(sp)
	bsr	hp_long
	bsr	lin
	move.l	a0,a2				; the sprite
	lea	RR_FILMS(a5),a3
	clr.l	$43(a2)
	RW	$e(a2),d0
	RW	$39(a2),d1
	cmp.w	d1,d0
	blt	.r
	RW	$c(a2),d1
	cmp.w	d1,d0
	blt	.on
	clr.b	(a2)
	ASK	$4cb80,0
	clr.l	6(a2)
	bra	.r
.on:	tst.w	d0
	beq	.nm
	ARG	0,#$b3f8
	ARG	1,#$ce08
	ASK	$dee6,2
.nm:	moveq	#0,d7				; the name copied in its locals
	move.w	pc_sp,d7
	sub.w	#$4a,d7
	RL	$3b(a2),d0
	bsr	lin
	lea	(a5,d7.l),a1
.cp:	move.b	(a0)+,(a1)+
	bne	.cp
	cmp.b	#$d,$93d6(a5)
	beq	.bad
	moveq	#0,d6
	move.w	pc_sp,d6
	subq.w	#6,d6
	move.l	6(a2),d0
	move.l	d0,(a5,d6.l)
	beq	.loop
	moveq	#14,d1
	move.l	a3,a0
.fi:	cmp.l	(a0),d0				; (one of the film's : freed)
	beq	.fr
	addq.l	#8,a0
	dbra	d1,.fi
	bra	.loop
.fr:	ARG	0,d6
	ARGDS	1
	ASK	$50550,2

.loop:	moveq	#0,d5				; 1 : read in this turn
	tst.l	(a3)
	bne	.have
	moveq	#1,d5
	clr.l	6(a2)
	moveq	#0,d6
.rd:	clr.l	4(a3,d6.w*8)
	ARG	0,#0
	ARG	1,#0
	ARG	2,#$c				; (expanded memory, else the other)
	ARG	3,#0
	ARG	4,#0
	RW	$3f(a2),d0
	add.w	d6,d0
	ARG	5,d0
	ARG	6,d7
	ARGDS	7
	ASK	$1361a,8
	WW	d0,(a3,d6.w*8)
	WW	d1,2(a3,d6.w*8)
	tst.l	(a3,d6.w*8)
	beq	.none
	tst.w	RR_LOG(a5)
	bne	rr_log
	addq.w	#1,d6
	cmp.w	#15,d6
	blo	.rd
	bra	.have
.none:	tst.w	d6
	bne	.have
	ARG	0,#$9a2d			; (the first one not there : a message, the film's end)
	ARG	1,d7
	RW	$3f(a2),d0
	ARG	2,d0
	ASK	$263c,3
	ASK	$4b28a,0
	clr.w	$39(a2)
	move.w	$c(a2),$e(a2)
.have:	tst.l	(a3)
	beq	.out
	moveq	#0,d6				; the one after the sprite's
	move.l	6(a2),d0
	beq	.i
.s:	addq.w	#1,d6
	cmp.l	-8(a3,d6.w*8),d0
	beq	.i
	cmp.w	#15,d6
	blo	.s
.i:	move.l	(a3,d6.w*8),d0			; (15 : past its table, as the original)
	beq	.over
	move.l	d0,6(a2)
	clr.l	$43(a2)
	clr.l	4(a3,d6.w*8)
	RW	$e(a2),d2
	WW	d2,$37(a2)
	RL	6(a2),d0
	bsr	lin
	RW	4(a0),d0			; its images (0x58190)
	lsr.w	#2,d0
	subq.w	#1,d0
	add.w	d2,d0
	WW	d0,$39(a2)
	RW	$3f(a2),d0
	addq.w	#1,d0
	WW	d0,$3f(a2)
	bra	.out
.over:	moveq	#0,d4				; all shown : freed, read again
.o1:	cmp.w	d6,d4
	bhs	.o2
	move.w	d4,d0
	lsl.w	#3,d0
	add.w	#RR_FILMS,d0
	ARG	0,d0
	ARGDS	1
	ASK	$50550,2
	addq.w	#1,d4
	bra	.o1
.o2:	clr.l	6(a2)
	tst.w	d5
	beq	.loop
.out:	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	$dee6,2
.r:	movem.l	(sp)+,RR_REGS
	rts
.bad:	move.l	#$4febb,d0
	bra	sc_fail

; 0x4cb80 : the films' blocks freed, the sprites that had one : off, without images
rr_films_free:
	movem.l	RR_REGS,-(sp)
	lea	RR_FILMS(a5),a3
	moveq	#14,d7
.l:	move.l	(a3),d4
	beq	.n
	lea	$93c6(a5),a0
	bsr	vm_far
	move.l	a0,a2
	moveq	#$7f,d6
.s:	RL	(a2)+,d0
	tst.l	d0
	beq	.sn
	bsr	lin
	cmp.w	#$0400,4(a0)			; (kind 4)
	bne	.sn
	cmp.l	6(a0),d4
	bne	.sn
	clr.l	6(a0)
	clr.b	(a0)
	bra	.n
.sn:	dbra	d6,.s
.n:	addq.l	#8,a3
	dbra	d7,.l
	move.w	#RR_FILMS,d6
	moveq	#29,d7
.f:	ARG	0,d6
	ARGDS	1
	ASK	$50550,2
	addq.w	#4,d6
	dbra	d7,.f
	movem.l	(sp)+,RR_REGS
	rts

; --- a text, a scene --------------------------------------------------------------------------------------------
; 0x4afb7 (x, y, window, string) : a string at x, y (-1 : where the text is) with the texts' font and colours (a context at CE40) ; the clip
; 9631 (if 9630) for this one
rr_text_at:
	movem.l	RR_REGS,-(sp)
	move.l	a0,a4
	lea	$cee0(a5),a0
	lea	$ce40(a5),a1
	moveq	#16,d0
.cp:	move.b	(a0)+,(a1)+
	dbra	d0,.cp
	move.w	4(a4),d0
	cmp.w	#4,d0
	bhi	.k
	lea	rr_windows,a0
	move.w	(a0,d0.w*2),$ce40(a5)
.k:	ARG	0,#$ce40
	ASK	$158b0,1
	moveq	#0,d0
	RW	$ce40(a5),d0
	lea	4(a5,d0.l),a2			; its window's box
	move.l	(a2),d6
	move.l	4(a2),d7
	tst.b	$9630(a5)
	beq	.nc
	moveq	#0,d3
.c:	lea	$9631(a5),a0
	RW	(a0,d3.w*2),d0
	RW	(a2,d3.w*2),d1
	cmp.w	#2,d3
	bhs	.min
	cmp.w	d1,d0
	ble	.cn
	bra	.cs
.min:	cmp.w	d1,d0
	bge	.cn
.cs:	WW	d0,(a2,d3.w*2)
.cn:	addq.w	#1,d3
	cmp.w	#4,d3
	blo	.c
.nc:	moveq	#0,d0
	RW	$a83a(a5),d0
	lea	(a5,d0.l),a1			; the context
	moveq	#0,d0
	RW	(a1),d0
	lea	4(a5,d0.l),a3
	moveq	#0,d3
.x:	move.w	(a4,d3.w*2),d0
	tst.b	$a866(a5)
	bne	.xs
	tst.w	d0
	bmi	.xn
.xs:	RW	(a3,d3.w*2),d1
	add.w	d1,d0
	WW	d0,2(a1,d3.w*2)
.xn:	addq.w	#1,d3
	cmp.w	#2,d3
	blo	.x
	ASK	$4af91,0			; (a line being said : only its own)
	tst.b	d0
	beq	.t
	RW	$cede(a5),d0
	cmp.w	6(a4),d0
	bne	.nt
.t:	ARG	0,#$97d6
	ARGDS	1
	ARG	2,6(a4)
	ASK	$15c76,3
.nt:	move.b	#1,$950d(a5)
	ARG	0,#$cee0
	ASK	$158b0,1
	moveq	#0,d0
	RW	$ce40(a5),d0
	lea	4(a5,d0.l),a2
	move.l	d6,(a2)
	move.l	d7,4(a2)
	clr.b	$9630(a5)
	movem.l	(sp)+,RR_REGS
	rts
rr_windows:					; (little-endian)
	dc.w	$08ce,$f8b3,$0ecf,$5ecf,$56bd

; 0x4bd44 : the picture's window and the texts' context, the first time
rr_windows_ready:
	movem.l	a1-a2,-(sp)
	tst.w	$ce08(a5)
	bne	.a
	lea	$bd56(a5),a0
	lea	$cf0e(a5),a1
	lea	$ce08(a5),a2
	moveq	#15,d0
.c:	move.b	(a0)+,d1
	move.b	d1,(a1)+
	move.b	d1,(a2)+
	dbra	d0,.c
.a:	tst.w	$cee0(a5)
	bne	.r
	WI	$cf5e,$cee0(a5)
	WI	$b238,$ceec(a5)
	move.b	#$f,$ceea(a5)
	clr.b	$ceeb(a5)
	move.b	#2,$cef0(a5)
	ARG	0,#$cee0
	ASK	$158b0,1
.r:	movem.l	(sp)+,a1-a2
	rts

; 0x4c023 (a scene : far) : its script run (0x4d320, kind 3) at its level ; the level, the current sprite and plane back after it
rr_scene_run:
	movem.l	RR_REGS,-(sp)
	move.w	(a0),d6
	move.w	2(a0),d7
	move.w	VM_LEVEL(a5),d5
	movem.l	$93f5(a5),d3-d4
	move.w	d6,d0
	or.w	d7,d0
	bne	.ok
	ARG	0,#$9a10
	ASK	$4b381,1
.ok:	ASK	$4bd44,0
	move.w	d6,d0
	move.w	d7,d1
	bsr	vm_lin
	move.w	$17(a0),VM_LEVEL(a5)
	tst.b	VM_SKIP(a5)
	bne	.ns
	tst.b	VM_SKIPPING(a5)
	bne	.ns
	move.w	#$d132,d0			; the clock : the high word first
	bsr	sc_clockw
	move.w	d0,d2
	swap	d2
	move.w	#$d130,d0
	bsr	sc_clockw
	move.w	d0,d2
	moveq	#0,d0
	RW	$9407(a5),d0
	add.l	d0,d2
	WL	d2,$ce04(a5)
.ns:	tst.b	VM_DONE(a5)
	bne	.nr
	ARG	0,#3
	add.w	#$f,d6
	ARG	1,d6
	ARG	2,d7
	ASK	$4d320,3
.nr:	movem.l	d3-d4,$93f5(a5)
	move.w	d5,VM_LEVEL(a5)
	movem.l	(sp)+,RR_REGS
	rts

; --- the windows ------------------------------------------------------------------------------------------------
; 0x15f10 (flags, colour, descriptor) : the pixels and the lines' table of the box, filled with a colour (-1 : not) -> 0 : no memory
rr_window_make:
	movem.l	RR_REGS,-(sp)
	move.l	a0,a4
	cmp.w	#$1300,$a488(a5)		; (the mode 13h)
	bne	.bad
	moveq	#0,d0
	move.w	4(a4),d0
	lea	(a5,d0.l),a2
	RW	4(a2),d4			; x0
	RW	6(a2),d5			; y0
	moveq	#0,d6
	RW	8(a2),d6
	sub.w	d4,d6
	addq.w	#1,d6				; its width
	moveq	#0,d7
	RW	$a(a2),d7
	sub.w	d5,d7
	addq.w	#1,d7				; its height
	move.w	d6,d0
	mulu.w	d7,d0
	move.w	(a4),d1
	addq.w	#2,d1
	bsr	hp_get
	WL	d0,$c(a2)
	tst.l	d0
	beq	.r
	move.l	d0,d3
	move.w	$e(a2),(a2)			; (its segment)
	move.w	d7,d0
	add.w	d5,d0
	add.w	d0,d0
	and.l	#$ffff,d0
	bsr	sy_malloc
	WW	d0,2(a2)
	tst.w	d0
	beq	.r
	move.w	d5,d1
	add.w	d1,d1
	add.w	d0,d1
	moveq	#0,d2
	move.w	d1,d2				; the first line's place
	sub.w	d4,d3
	bra	.t
.l:	WW	d3,(a5,d2.l)
	addq.w	#2,d2
	add.w	d6,d3
.t:	dbra	d7,.l
	cmp.w	#-1,2(a4)
	beq	.y
	ARG	0,4(a4)
	ARG	1,2(a4)
	ASK	$deea,2
.y:	moveq	#1,d0
.r:	movem.l	(sp)+,RR_REGS
	rts
.bad:	move.l	#$15f10,d0
	bra	sc_fail

; 0x161d5 (descriptor) : the lines' table and the pixels freed
rr_window_end:
	movem.l	d2/a2,-(sp)
	cmp.w	#$1300,$a488(a5)
	bne	.bad
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a2
	RL	$c(a2),d2
	RW	2(a2),d0
	tst.w	d0
	beq	.p
	move.w	d0,-(sp)
	move.l	sp,a0
	bsr	sy_nfree
	addq.l	#2,sp
	clr.w	2(a2)
.p:	move.l	d2,d0
	bsr	hp_put
	clr.w	(a2)
	clr.l	$c(a2)
	movem.l	(sp)+,d2/a2
	rts
.bad:	move.l	#$161d5,d0
	bra	sc_fail

; 0x4d09b (descriptor, colour, flags) : 0x15f10, or the fatal message
rr_window_new:
	ARG	0,4(a0)
	ARG	1,2(a0)
	ARG	2,(a0)
	ASK	$15f10,3
	tst.w	d0
	bne	.r
	ARG	0,#$9ab3
	ASK	$4b381,1
.r:	rts

; 0x4d0bb (descriptor) : 0x161d5 if there is one
rr_window_free:
	move.l	a2,-(sp)
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a2
	tst.w	(a2)
	beq	.r
	ARG	0,d0
	ASK	$161d5,1
	clr.w	(a2)
.r:	move.l	(sp)+,a2
	rts

; --- the levels -------------------------------------------------------------------------------------------------
; 0x51617 (a kind's record : far) : its eight tables freed
rr_tables_free:
	movem.l	d6-d7/a2,-(sp)
	move.w	(a0),d6
	move.w	2(a0),d7
	lea	rr_tables,a2
.l:	moveq	#0,d0
	move.b	(a2)+,d0
	beq	.r
	add.w	d6,d0
	ARG	0,d0
	ARG	1,d7
	ASK	$50550,2
	bra	.l
.r:	moveq	#1,d0
	movem.l	(sp)+,d6-d7/a2
	rts

; 0x51706 (the kind : 4 letters, the list, the level) : its first record, if it is the level's : its tables, its objects, itself
rr_kind_free:
	movem.l	RR_REGS,-(sp)
	move.l	a0,a4
	moveq	#0,d0
	move.w	4(a4),d0
	lea	(a5,d0.l),a3
	RL	(a3),d7				; the record
	move.l	d7,d0
	bsr	lin
	move.l	a0,a2
	RW	$2c(a2),d0
	cmp.w	6(a4),d0
	bne	.r
	move.l	d7,d0
	ARG	0,d0
	swap	d0
	ARG	1,d0
	ASK	$51617,2
	move.l	(a4),d0
	lea	rr_kinds,a1
.k:	tst.l	(a1)
	beq	.end
	cmp.l	(a1),d0
	beq	.kf
	lea	14(a1),a1
	bra	.k
.kf:	moveq	#0,d6				; the object
.l:	moveq	#0,d0
	move.w	4(a1),d0
	lea	(a5,d0.l),a6			; the table's pointer
	RL	(a6),d0
	bsr	lin
	RL	(a0,d6.w*4),d5
	move.l	d5,d0
	bsr	lin
	moveq	#0,d0
	move.b	8(a1),d0
	RW	(a0,d0.w),d0
	cmp.w	6(a4),d0
	bne	.n
	moveq	#0,d4
.p:	moveq	#0,d0				; what it has (one or two)
	move.b	9(a1,d4.w),d0
	beq	.pd
	add.w	d5,d0
	ARG	0,d0
	move.l	d5,d0
	swap	d0
	ARG	1,d0
	ASK	$50550,2
	addq.w	#1,d4
	cmp.w	#2,d4
	blo	.p
.pd:	RW	(a6),d0
	move.w	d6,d1
	lsl.w	#2,d1
	add.w	d1,d0
	ARG	0,d0
	RW	2(a6),d0
	ARG	1,d0
	ASK	$50550,2
.n:	addq.w	#1,d6
	cmp.w	6(a1),d6
	blo	.l
.end:	move.l	$2e(a2),(a3)
	move.l	d7,d0
	bsr	hp_put
.r:	movem.l	(sp)+,RR_REGS
	rts

; 0x519c0 (list, level) : the first record of a resource, if it is the level's : its images, their table, itself
rr_resources_free:
	movem.l	RR_REGS,-(sp)
	bsr	rr_first
	bne	.r
	move.l	d7,d6
	swap	d6
	RW	2(a2),d5
	bra	.t
.l:	ARG	0,d5
	ARG	1,d7
	ARG	2,d6
	ASK	$5024d,3
.t:	dbra	d5,.l
	move.w	d7,d0
	add.w	#$10,d0
	ARG	0,d0
	ARG	1,d6
	ASK	$50550,2
	move.l	$14(a2),(a3)
	move.l	d7,d0
	bsr	hp_put
.r:	movem.l	(sp)+,RR_REGS
	rts
; rr_first : a0 = (list, level) -> Z : its first record is the level's ; d7.l = seg:off, a2 : it ; a3 = the list's head
rr_first:
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a3
	move.w	2(a0),d5
	RL	(a3),d7
	move.l	d7,d0
	bsr	lin
	move.l	a0,a2
	RW	(a2),d0
	cmp.w	d5,d0
	rts

; 0x51a2c (list, level) : the same for the texts
rr_texts_free:
	movem.l	RR_REGS,-(sp)
	bsr	rr_first
	bne	.r
	move.l	d7,d0
	addq.w	#2,d0
	ARG	0,d0
	swap	d0
	ARG	1,d0
	ASK	$50550,2
	move.l	6(a2),(a3)
	move.l	d7,d0
	bsr	hp_put
.r:	movem.l	(sp)+,RR_REGS
	rts

; 0x51a7c (level) : all that a level has (the first : its music stays)
rr_level_end:
	movem.l	d7/a2,-(sp)
	move.w	(a0),d7
	lea	rr_kinds,a2
.k:	tst.l	(a2)
	beq	.kd
	ARG	0,(a2)
	ARG	1,2(a2)
	ARG	2,12(a2)
	ARG	3,d7
	ASK	$51706,4
	lea	14(a2),a2
	bra	.k
.kd:	lea	rr_lists,a2
	tst.w	d7
	bne	.l
	addq.l	#2,a2
.l:	move.w	(a2)+,d0
	beq	.t
	ARG	0,d0
	ARG	1,d7
	ASK	$519c0,2
	bra	.l
.t:	ARG	0,#$9d1e
	ARG	1,d7
	ASK	$51a2c,2
	movem.l	(sp)+,d7/a2
	rts

rr_kinds:					; 4 letters, the table of its objects, their number, where their level is, what they have, the list
		dc.w	$5053,$5452,$93c6,$80
		dc.b	$47,$24,0,0
		dc.w	$9d0e
		dc.w	$4c50,$454e,$93ca,$40
		dc.b	$23,$a,$10,0
		dc.w	$9d12
		dc.w	$4553,$5551,$93ce,$100
		dc.b	$1d,$13,3,0
		dc.w	$9d16
		dc.w	$4353,$454e,$93d2,$20
		dc.b	$17,$13,3,0
		dc.w	$9d1a
		dc.l	0
rr_tables:	dc.b	2,6,$c,$10,$18,$1c,$22,$26,0
		even
rr_lists:	dc.w	$9d3e,$9d3a,$9d22,$9d26,$9d2a,$9d2e,$9d32,$9d36,0

; 0x4bbbc : before the first scene file (9509 0) : the tables of the objects, the texts' buffers
rr_first_level:
	movem.l	d7/a1-a2,-(sp)
	tst.w	$9509(a5)
	bne	.r
	tst.b	$93a3(a5)
	beq	.nl
	tst.w	$c9a8(a5)
	beq	rr_log
.nl:	clr.b	$93e0(a5)
	move.b	#1,$93a2(a5)
	ASK	$4adb6,0
	clr.b	$93a2(a5)
	ASK	$399c3,0
	clr.l	$9405(a5)			; (9405, 9407)
	ASK	$18174,0
	WW	d0,$cdfa(a5)
	WW	d1,$cdfc(a5)
	ASK	$18201,0
	WW	d0,$ce54(a5)
	WW	d1,$ce56(a5)
	clr.b	$ce3f(a5)
	lea	rr_objects,a2
.l:	moveq	#0,d0
	move.w	(a2)+,d0
	beq	.b
	lea	(a5,d0.l),a1
	move.w	(a2)+,d0
	move.w	(a2)+,d7
	tst.l	(a1)
	bne	.l
	ARG	0,d0
	ARG	1,#0
	ARG	2,#4
	ARG	3,d7
	ARG	4,#0
	ASK	$5081e,5
	WW	d0,(a1)
	WW	d1,2(a1)
	bra	.l
.b:	moveq	#0,d0
	move.w	(a2)+,d0
	beq	.r
	lea	(a5,d0.l),a1
	move.w	(a2)+,d7
	tst.w	(a1)
	bne	.b
	ASK	$4adb6,0
	ARG	0,#$100
	ARG	1,#1
	ASK	$1cd9,2
	WW	d0,(a1)
	tst.w	d0
	bne	.bl
	ARG	0,d7
	ASK	$4b381,1
.bl:	tst.w	RR_LOG(a5)
	bne	rr_log
	bra	.b
.r:	movem.l	(sp)+,d7/a1-a2
	rts
rr_objects:	dc.w	$93c6,$98de,$80,$93ca,$98f8,$40,$93ce,$9911,$100,$93d2,$992c,$20,0
		dc.w	$ced2,$9945,$cedc,$996a,0

; --- the others -------------------------------------------------------------------------------------------------
; 0x4b161 (y, -) : the pictures k of 93A5 whose B18E + 2 k is 1, at their places (0758 + 4 k), y lower (DED6)
rr_pictures_put:
	movem.l	d2-d3,-(sp)
	move.w	(a0),d3
	tst.l	$93a5(a5)
	beq	.r
	moveq	#0,d2
.l:	lea	$b18e(a5),a0
	cmp.w	#$0100,(a0,d2.w*2)
	bne	.n
	lea	$758(a5),a0
	ARG	0,#$b3f8
	RW	(a0,d2.w*4),d0
	ARG	1,d0
	RW	2(a0,d2.w*4),d0
	add.w	d3,d0
	ARG	2,d0
	RW	$93a5(a5),d0
	ARG	3,d0
	RW	$93a7(a5),d0
	ARG	4,d0
	ARG	5,d2
	ASK	$ded6,6
.n:	addq.w	#1,d2
	cmp.w	#4,d2
	blo	.l
.r:	movem.l	(sp)+,d2-d3
	rts

; 0x4b135 : block 8 of the file named at C944 -> 93A5
rr_pictures_load:
	tst.l	$93a5(a5)
	bne	.r
	ARG	0,#0
	ARG	1,#0
	ARG	2,#0
	ARG	3,#0
	ARG	4,#0
	ARG	5,#8
	ARG	6,#$c944
	ARGDS	7
	ASK	$1361a,8
	WW	d0,$93a5(a5)
	WW	d1,$93a7(a5)
.r:	rts

; 0x4b341 (byte, a buffer : far, its count) : the byte out of it : what follows it (to 15 bytes) copied to the buffer's start (as the
; original) -> the count
rr_bytes_out:
	movem.l	d2-d5/a1-a3,-(sp)
	move.w	(a0),d2
	move.l	2(a0),d3			; (offset, segment)
	swap	d3
	move.w	6(a0),d4
	move.l	d3,d0
	bsr	lin
	move.l	a0,a2
	moveq	#0,d5
.l:	cmp.w	d4,d5
	bge	.r
	cmp.b	(a2,d5.w),d2
	bne	.n
	move.l	d3,d0
	add.w	d5,d0
	addq.w	#1,d0
	bsr	lin
	move.l	a2,a1
	moveq	#15,d0
	sub.w	d5,d0
	bra	.t
.c:	move.b	(a0)+,(a1)+
.t:	subq.w	#1,d0
	bpl	.c
	subq.w	#1,d4
.n:	addq.w	#1,d5
	bra	.l
.r:	move.w	d4,d0
	movem.l	(sp)+,d2-d5/a1-a3
	rts

; rr_pair : a0 = (destination, source : sprites' numbers) -> a2, a3 : them ; d6.w, d7.w the destination (offset, segment)
rr_pair:
	move.l	(a0),d3
	move.w	d3,d2
	and.w	#$ff,d2
	moveq	#0,d0
	bsr	vm_entry
	bsr	vm_lin
	move.l	a0,a3
	swap	d3
	move.w	d3,d2
	and.w	#$ff,d2
	moveq	#0,d0
	bsr	vm_entry
	move.w	d0,d6
	move.w	d1,d7
	bsr	vm_lin
	move.l	a0,a2
	rts

; 0x4c0ca (destination, source) : the sprite takes the kind and the images of the other (its own freed)
rr_sprite_copy:
	movem.l	RR_REGS,-(sp)
	bsr	rr_pair
	ARG	0,d6
	ARG	1,d7
	ASK	$501a5,2
	move.l	4(a3),4(a2)			; (+4 to +F)
	move.l	8(a3),8(a2)
	move.l	$c(a3),$c(a2)
	movem.l	(sp)+,RR_REGS
	rts

; 0x4c199 (destination, source) : the sprite runs the script of the other, at the current level ; its own script and level kept
rr_sprite_script:
	movem.l	RR_REGS,-(sp)
	bsr	rr_pair
	move.w	$47(a2),$49(a2)
	move.l	$14(a2),$10(a2)
	move.l	$14(a3),$18(a2)
	move.l	$14(a3),$14(a2)
	move.w	VM_LEVEL(a5),$47(a2)
	movem.l	(sp)+,RR_REGS
	rts

; 0x4cf5a : the texts' font freed, at its level (CED0)
rr_font_free:
	move.l	d2,-(sp)
	move.w	VM_LEVEL(a5),d2
	move.w	$ced0(a5),VM_LEVEL(a5)
	RW	$cee6(a5),d0
	ARG	0,d0
	RW	$cee8(a5),d0
	ARG	1,d0
	RW	$9d22(a5),d0
	ARG	2,d0
	RW	$9d24(a5),d0
	ARG	3,d0
	ASK	$4ced1,4
	clr.l	$cee6(a5)
	move.w	d2,VM_LEVEL(a5)
	move.l	(sp)+,d2
	rts

; 0x4aee4 : the LZW's work buffer (A524) : the hidden window's first line, if there is one
rr_lzw_buffer:
	move.l	d2,-(sp)
	moveq	#0,d2				; (as it is in the memory)
	tst.w	$b3f8(a5)
	beq	.s
	cmp.b	#$13,$93d6(a5)
	bne	.s
	tst.b	VM_SKIPPING(a5)
	bne	.s
	moveq	#0,d0
	RW	$b3fa(a5),d0
	move.w	(a5,d0.l),d2
	swap	d2
	move.w	$b3f8(a5),d2
	ASK	$4adb6,0
	ARG	0,#$93ad
	ARGDS	1
	ASK	$50550,2
	tst.w	RR_LOG(a5)
	bne	rr_log
	ASK	$4adb6,0
.s:	move.l	d2,$a524(a5)
	move.l	(sp)+,d2
	rts

; 0x4acf2, 0x4adb6 : the near heap walked, the memory left : for the log only
rr_heap_check:
	tst.b	$93a2(a5)
	beq	.r
	tst.w	RR_LOG(a5)
	bne	rr_log
.r:	rts
rr_memory_log:
	ASK	$4acf2,0
	tst.w	RR_LOG(a5)
	bne	rr_log
	rts

	ifd	SOUND
; --- the Falcon's player (music.i) --------------------------------------------------------------------------------
; 0x14e8b (ticks) : the piece stopped (0 : at once, else faded out) ; 0x153f0 (a piece : far) : played at once ; 0x154cc (volume)
rr_music_stop:
	movem.l	RR_REGS5,-(sp)
	move.w	(a0),d0
	move.l	snd_a5,d5
	beq	.r
	move.l	d5,a5
	SND_LOCK
	bsr	mu_14e8b
	SND_UNLOCK
.r:	movem.l	(sp)+,RR_REGS5
	rts
rr_music_play:
	movem.l	RR_REGS5,-(sp)
	bsr	hp_long
	bsr	lin
	moveq	#0,d0
	move.l	snd_a5,d5
	beq	.r
	move.l	d5,a5
	SND_LOCK
	bsr	mu_153f0
	SND_UNLOCK
.r:	movem.l	(sp)+,RR_REGS5
	rts
rr_music_volume:
	movem.l	RR_REGS5,-(sp)
	move.w	(a0),d0
	move.l	snd_a5,d5
	beq	.r
	move.l	d5,a5
	SND_LOCK
	bsr	mu_154cc
	SND_UNLOCK
.r:	movem.l	(sp)+,RR_REGS5
	rts
	endc
