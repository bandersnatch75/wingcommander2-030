; scenesay.i - the scenes' speech and sound effects (model : tools-py/wc/scenesay.py ; docs/analysis.md, "The scenes' speech and sound
; effects"). The original's records in the PC's memory, exactly : the near heap (0x1cd9, 0x508d), the list of the effects played
; (0x4b587, 0x4b626), the speech's eight slots (0x4b6ce, 0x4bdc8). Behind them, with SOUND, the Falcon's player : the effects to
; music.i (0x13f4d, 0x14324, 0x1436f), a line of speech to sound.i (0x88c2). For the game (0x86df answers 0, also with A92A = 1) a line is read when
; it is said, as the original without it ; in fact it is read ahead (sy_read, at the place of 0x86df) into buffers of our own.
; The functions take a0 = their arguments (words, BE), pc_sp the original's sp, and return d0.w = ax, d1.w = dx. Keep d2-d7/a1-a6.

SY_FIRST	equ	$ad60			; the near heap : first, last block, the free ones' ring, its end
SY_LAST		equ	$ad62
SY_FREE		equ	$ad64
SY_BREAK	equ	$9c
SY_EFFECTS	equ	$93bb			; the effects played (near) : +0 next, +2 number, +4 handle (far)
SY_COPY		equ	$ce1e			; the slots : the line read (far), its file's name (far), its block, its size
SY_NAME		equ	$cf3e
SY_BLOCK	equ	$cf76
SY_SIZE		equ	$cf88
SY_PLAYING	equ	$738
SY_REGS		reg	d2-d7/a1-a4/a6
SY_REGS5	reg	d2-d7/a1-a6			; (the player's calls : a5 its state)

; --- the near heap ------------------------------------------------------------------------------------------
; sy_sbrk (0x3029) : d0.w = how much more -> d0.l = the heap's end before ; C : no room. Destroys d1.
sy_sbrk:
	move.l	d2,-(sp)
	moveq	#0,d2
	move.w	d0,d2
	moveq	#0,d0
	RW	SY_BREAK(a5),d0
	add.l	d0,d2
	move.l	d2,d1
	add.l	#$200,d1
	cmp.l	#$10000,d1
	bhs	.no
	cmp.w	pc_sp,d1
	bhs	.no
	WW	d2,SY_BREAK(a5)
	move.l	(sp)+,d2
	and	#$fe,ccr
	rts
.no:	moveq	#8,d0
	WW	d0,$94(a5)
	move.l	(sp)+,d2
	or	#1,ccr
	rts

; sy_unlink (0x511d) : d0.l = a free block, out of the ring. Destroys d1.
sy_unlink:
	move.l	d2,-(sp)
	moveq	#0,d1
	RW	6(a5,d0.l),d1
	cmp.w	d1,d0
	bne	.n
	clr.w	SY_FREE(a5)
	bra	.r
.n:	WW	d1,SY_FREE(a5)
	moveq	#0,d2
	RW	4(a5,d0.l),d2
	WW	d2,4(a5,d1.l)
	WW	d1,6(a5,d2.l)
.r:	move.l	(sp)+,d2
	rts

; sy_malloc (0x515c) : d0.l = a size -> d0.l = a near pointer, 0 : none
sy_malloc:
	movem.l	d2-d5,-(sp)
	tst.l	d0
	beq	.no
	addq.l	#5,d0
	cmp.l	#$10000,d0
	bhs	.no
	and.w	#$fffe,d0
	cmp.l	#8,d0
	bhs	.s
	moveq	#8,d0
.s:	move.l	d0,d2
	tst.w	SY_FIRST(a5)
	bne	.ring
	moveq	#0,d0				; the first one : at an even address
	bsr	sy_sbrk
	bcs	.f
	btst	#0,d0
	beq	.f
	moveq	#1,d0
	bsr	sy_sbrk
.f:	move.l	d2,d0
	bsr	sy_sbrk
	bcs	.no
	WW	d0,SY_FIRST(a5)
	bra	.last
.ring:	moveq	#0,d3
	RW	SY_FREE(a5),d3
	move.l	d3,d4
	beq	.end
.l:	moveq	#0,d0
	RW	(a5,d3.l),d0
	cmp.l	d2,d0
	blo	.nx
	move.l	d2,d1
	addq.l	#8,d1
	cmp.l	d1,d0
	blo	.whole
	sub.l	d2,d0				; its end taken
	WW	d0,(a5,d3.l)
	move.l	d3,d5
	add.l	d0,d5
	move.l	d2,d1
	addq.w	#1,d1
	WW	d1,(a5,d5.l)
	WW	d3,2(a5,d5.l)
	move.l	d5,d1
	add.l	d2,d1
	WW	d5,2(a5,d1.l)
	move.l	d5,d0
	bra	.ok
.whole:	move.l	d3,d0
	bsr	sy_unlink
	RW	(a5,d3.l),d0
	addq.w	#1,d0
	WW	d0,(a5,d3.l)
	move.l	d3,d0
	bra	.ok
.nx:	RW	6(a5,d3.l),d3
	cmp.w	d4,d3
	bne	.l
.end:	move.l	d2,d0				; at the heap's end
	bsr	sy_sbrk
	bcs	.no
	RW	SY_LAST(a5),d1
	WW	d1,2(a5,d0.l)
.last:	WW	d0,SY_LAST(a5)
	addq.w	#1,d2
	WW	d2,(a5,d0.l)
.ok:	addq.l	#4,d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d5
	rts

; 0x1cd9 (count, size) : a block of 0, or 0
sy_calloc:
	move.l	d2,-(sp)
	move.w	(a0),d0
	mulu.w	2(a0),d0
	move.l	d0,d2
	cmp.l	#$10000,d0
	blo	.a
	moveq	#0,d0
	bra	.r
.a:	bsr	sy_malloc
	tst.l	d0
	beq	.r
	lea	(a5,d0.l),a0
.c:	clr.b	(a0)+
	subq.l	#1,d2
	bne	.c
.r:	move.l	(sp)+,d2
	rts

; 0x508d (near pointer) : freed, joined with the block before and the one after ; the last one : the heap's end brought back
sy_nfree:
	movem.l	d2-d5,-(sp)
	moveq	#0,d2
	move.w	(a0),d2
	subq.l	#4,d2
	bmi	.r
	RW	SY_LAST(a5),d0
	cmp.w	d2,d0
	bne	.mid
	RW	SY_FIRST(a5),d0
	cmp.w	d2,d0
	beq	.none
	moveq	#0,d3
	RW	2(a5,d2.l),d3			; the one before
	btst	#0,(a5,d3.l)
	beq	.two
	WW	d3,SY_LAST(a5)
	bra	.brk
.two:	move.l	d3,d2				; (free : both given back)
	RW	SY_FIRST(a5),d0
	cmp.w	d2,d0
	beq	.none
	move.l	d2,d0
	bsr	sy_unlink
	RW	2(a5,d2.l),d0
	WW	d0,SY_LAST(a5)
	bra	.brk
.none:	clr.w	SY_FIRST(a5)
	clr.w	SY_LAST(a5)
	clr.w	SY_FREE(a5)
.brk:	WW	d2,SY_BREAK(a5)
	bra	.r
.mid:	moveq	#0,d4
	RW	(a5,d2.l),d4
	subq.w	#1,d4				; its size, free
	WW	d4,(a5,d2.l)
	RW	SY_FIRST(a5),d0
	cmp.w	d2,d0
	beq	.in
	moveq	#0,d3
	RW	2(a5,d2.l),d3
	btst	#0,(a5,d3.l)
	bne	.in
	move.l	d2,d5				; joined to the one before
	add.l	d4,d5
	WW	d3,2(a5,d5.l)
	RW	(a5,d3.l),d0
	add.w	d0,d4
	WW	d4,(a5,d3.l)
	move.l	d3,d2
	bra	.after
.in:	moveq	#0,d3				; into the ring, after its head
	RW	SY_FREE(a5),d3
	beq	.alone
	moveq	#0,d5
	RW	6(a5,d3.l),d5
	WW	d2,6(a5,d3.l)
	WW	d2,4(a5,d5.l)
	WW	d5,6(a5,d2.l)
	WW	d3,4(a5,d2.l)
	bra	.after
.alone:	WW	d2,SY_FREE(a5)
	move.w	d2,d0				; (WW turns its register : never the index too)
	WW	d0,4(a5,d2.l)
	WW	d0,6(a5,d2.l)
.after:	move.l	d2,d3				; the one after, if it is free
	add.l	d4,d3
	moveq	#0,d5
	RW	(a5,d3.l),d5
	btst	#0,d5
	bne	.r
	add.w	d5,d4
	WW	d4,(a5,d2.l)
	move.l	d3,d1
	add.l	d5,d1
	WW	d2,2(a5,d1.l)
	move.l	d3,d0
	bsr	sy_unlink
.r:	movem.l	(sp)+,d2-d5
	rts

; --- the list of the effects ----------------------------------------------------------------------------------
; sy_card : Z = 1 : no card that plays them (A52C 1 or 2). Destroys d0.
sy_card:
	RW	$a52c(a5),d0
	cmp.w	#1,d0
	beq	.y
	cmp.w	#2,d0
	beq	.y
	moveq	#0,d0
	rts
.y:	moveq	#1,d0
	rts
; sy_halt : the effect of the record d3.l stopped (0x14324 : its handle, any number)
sy_halt:
	RW	4(a5,d3.l),d0
	ARG	0,d0
	RW	6(a5,d3.l),d0
	ARG	1,d0
	ARG	2,#0
	ASK	$14324,3
	rts

; 0x4b587 (number, handle : far) : an effect into the list (the same one there three times : the third stopped, its record used)
sy_kept:
	movem.l	SY_REGS,-(sp)
	move.l	a0,a4
	bsr	sy_card
	beq	.r
	tst.b	$93da(a5)
	bne	.r
	tst.b	$93d7(a5)
	bne	.r
	tst.b	$93db(a5)
	bne	.r
	moveq	#0,d4				; 0x4b54e
	moveq	#0,d3
	RW	SY_EFFECTS(a5),d3
.l:	tst.w	d3
	beq	.new
	RW	2(a5,d3.l),d0
	cmp.w	(a4),d0
	bne	.n
	addq.w	#1,d4
	cmp.w	#3,d4
	beq	.third
.n:	RW	(a5,d3.l),d3
	bra	.l
.third:	bsr	sy_halt
	bra	.set
.new:	ARG	0,#1
	ARG	1,#8
	ASK	$1cd9,2
	moveq	#0,d3
	move.w	d0,d3
	bne	.ok
	ARG	0,#$984e
	ASK	$4b381,1
.ok:	move.w	(a4),d0
	WW	d0,2(a5,d3.l)
	move.w	SY_EFFECTS(a5),(a5,d3.l)
	WW	d3,SY_EFFECTS(a5)
.set:	move.w	2(a4),d0
	WW	d0,4(a5,d3.l)
	move.w	4(a4),d0
	WW	d0,6(a5,d3.l)
.r:	movem.l	(sp)+,SY_REGS
	rts

; 0x4b626 (number ; -1 : all) : the last effect of this number stopped, out of the list
sy_stop:
	movem.l	SY_REGS,-(sp)
	move.w	(a0),d2
	bsr	sy_card
	beq	.r
	moveq	#0,d3
	RW	SY_EFFECTS(a5),d3
	cmp.w	#-1,d2
	beq	.all
	moveq	#0,d4				; (the one before)
.l:	tst.w	d3
	beq	.r
	RW	2(a5,d3.l),d0
	cmp.w	d2,d0
	beq	.it
	move.l	d3,d4
	RW	(a5,d3.l),d3
	bra	.l
.it:	bsr	sy_halt
	lea	SY_EFFECTS(a5),a0
	tst.w	d4
	beq	.h
	lea	(a5,d4.l),a0
.h:	move.w	(a5,d3.l),(a0)
	ARG	0,d3
	ASK	$508d,1
	bra	.r
.all:	tst.w	d3
	beq	.z
	bsr	sy_halt
	moveq	#0,d4
	RW	(a5,d3.l),d4
	ARG	0,d3
	ASK	$508d,1
	move.l	d4,d3
	bra	.all
.z:	clr.w	SY_EFFECTS(a5)
.r:	movem.l	(sp)+,SY_REGS
	rts

; --- the speech's slots ---------------------------------------------------------------------------------------
; sy_wait : the line that plays, to its end (738 cleared by the player, sound.i). Without the player : at once.
sy_wait:
	ifd	SOUND
	tst.l	snd_a5
	beq	.z
.w:	tst.w	SY_PLAYING(a5)
	bne	.w
	rts
	endc
.z:	clr.w	SY_PLAYING(a5)
	rts

; 0x4b6ce (line, slot) : line n of the level's SPCH record into a slot : its file's name and block, and the line read (0x86df)
sy_line:
	movem.l	SY_REGS,-(sp)
	tst.w	$c9a8(a5)
	beq	.r
	tst.b	$93d7(a5)
	bne	.r
	tst.b	$93db(a5)
	bne	.r
	move.w	(a0),d4				; line
	moveq	#0,d5
	move.w	2(a0),d5
	add.l	d5,d5				; 2 slot
	move.w	#$9d26,d0
	bsr	vm_files2
	move.l	d1,d7
	swap	d7
	move.w	d0,d7
	move.l	d7,d0
	bsr	lin
	move.l	a0,a2				; the record
	bsr	sy_wait
	lea	(a5,d5.l),a1			; (the slot's words : 2 slot, its far pointers : 4 slot)
	lea	(a1,d5.l),a3
	add.l	#SY_COPY,a3
	move.l	a3,d0
	sub.l	a5,d0
	ARG	0,d0
	ARGDS	1
	ASK	$50550,2
	add.l	#SY_BLOCK,a1
	clr.w	SY_SIZE-SY_BLOCK(a1)
	RL	8(a2),d0
	add.w	d4,d0
	bsr	lin
	moveq	#0,d2
	move.b	(a0),d2				; its block
	RL	4(a2),d0
	add.w	d4,d0
	bsr	lin
	move.b	(a0),d3
	ext.w	d3				; its file
	RL	$c(a2),d0
	move.l	d0,d6
	bsr	lin
.k:	tst.w	d3
	ble	.nm
.k1:	addq.w	#1,d6
	tst.b	(a0)+
	bne	.k1
	subq.w	#1,d3
	bra	.k
.nm:	WL	d6,SY_NAME-SY_COPY(a3)
	WW	d2,(a1)
	ARG	0,d2
	ARG	1,d6
	swap	d6
	ARG	2,d6
	swap	d6
	ASK	$577f0,3
	move.w	d0,d7				; its size
	swap	d1
	move.w	d0,d1
	tst.l	d1
	bgt	.there
	clr.l	SY_NAME-SY_COPY(a3)
	clr.w	(a1)
	bra	.r
.there:	ARG	0,d6
	swap	d6
	ARG	1,d6
	ARG	2,d2
	ARG	3,#0
	ARG	4,#0
	ASK	$86df,5
	swap	d1
	move.w	d0,d1
	WL	d1,(a3)
	tst.l	d1
	beq	.r
	WW	d7,SY_SIZE-SY_BLOCK(a1)
.r:	movem.l	(sp)+,SY_REGS
	rts

; 0x4bdc8 : the eight slots emptied
sy_empty:
	movem.l	SY_REGS,-(sp)
	moveq	#0,d2
.l:	move.w	d2,d0
	add.w	d0,d0
	add.w	d0,d0
	add.w	#SY_COPY,d0
	ARG	0,d0
	ARGDS	1
	ASK	$50550,2
	lea	(a5,d2.l*2),a1
	lea	(a5,d2.l*4),a2
	add.l	#SY_NAME,a2
	clr.l	(a2)
	add.l	#SY_BLOCK,a1
	clr.w	(a1)
	clr.w	SY_SIZE-SY_BLOCK(a1)
	addq.w	#1,d2
	cmp.w	#8,d2
	blo	.l
	movem.l	(sp)+,SY_REGS
	rts

; --- the Falcon's player --------------------------------------------------------------------------------------
	ifd	SOUND
SY_AHEAD	equ	8			; lines read ahead at most (the slots)
SY_BUF		equ	$10000			; (the longest line of the game : 64 602 bytes)

; 0x86df (file's name : far, block, 0, 0) : for the game : 0 (not in memory) ; in fact the line read ahead for sy_say
sy_read:
	move.w	4(a0),d0
	bsr	hp_long
	move.w	4(a0),d1
	bsr	sy_ahead
	moveq	#0,d0
	moveq	#0,d1
	rts

; sy_ahead : d0.l = the name (far), d1.w = the block : read into the oldest buffer -> a0 = its record
sy_ahead:
	movem.l	d2-d3/a1-a3,-(sp)
	move.w	d1,d2
	bsr	lin
	move.l	a0,a2
	moveq	#0,d3
	move.w	sy_next,d3
	move.w	d3,d0
	addq.w	#1,d0
	and.w	#SY_AHEAD-1,d0
	move.w	d0,sy_next
	move.l	d3,d0
	mulu.w	#SY_REC,d0
	lea	sy_recs,a1
	add.l	d0,a1
	move.w	d2,(a1)
	lea	6(a1),a3
	moveq	#SY_REC-7-1,d0			; its name
.c:	move.b	(a0)+,(a3)+
	dbeq	d0,.c
	clr.b	SY_REC-1(a1)
	lea	sy_bufs,a3
	mulu.l	#SY_BUF,d3
	add.l	d3,a3
	move.l	a2,a0
	move.w	d2,d0
	move.l	#SY_BUF,d1
	bsr	hf_read_to
	move.l	d0,2(a1)
	move.l	a1,a0
	move.l	a3,d1				; (its buffer)
	movem.l	(sp)+,d2-d3/a1-a3
	rts

; 0x88c2 (file's name : far, block) : a line said : the one read ahead, else read now. 738 : 1 till its end.
sy_say:
	movem.l	SY_REGS,-(sp)
	move.l	a0,a4
	bsr	hp_long
	move.l	d0,d4
	tst.l	snd_a5
	beq	.r
	bsr	lin
	move.l	a0,a2
	lea	sy_recs,a1
	moveq	#0,d2
.l:	tst.l	2(a1)
	beq	.n
	move.w	(a1),d0
	cmp.w	4(a4),d0
	bne	.n
	move.l	a2,a0
	lea	6(a1),a3
.c:	move.b	(a0)+,d0
	cmp.b	(a3)+,d0
	bne	.n
	tst.b	d0
	bne	.c
	move.l	#SY_BUF,d1
	mulu.l	d2,d1
	add.l	#sy_bufs,d1
	bra	.say
.n:	lea	SY_REC(a1),a1
	addq.w	#1,d2
	cmp.w	#SY_AHEAD,d2
	blo	.l
	move.l	d4,d0
	move.w	4(a4),d1
	bsr	sy_ahead
	move.l	a0,a1
.say:	move.l	2(a1),d0
	beq	.r
	clr.l	2(a1)				; (said once ; its buffer taken again only after the next wait)
	move.l	d1,a0
	move.w	#1,SY_PLAYING(a5)
	bsr	snd_speech
.r:	movem.l	(sp)+,SY_REGS
	rts

; 0x13f4d (record : far, flags, volume, pan, number, priority) : an effect -> its handle (far), 0 : none
sy_effect:
	movem.l	SY_REGS5,-(sp)
	move.l	a0,a2
	move.l	a5,d7
	sub.l	pc_base,d7
	lsr.l	#4,d7				; DS
	bsr	hp_long
	bsr	lin
	movem.w	4(a2),d0-d4
	move.l	snd_a5fx,d5
	beq	.no
	move.l	d5,a5
	SND_LOCK
	bsr	mu_13f4d
	SND_UNLOCK
	move.w	d7,d1
	tst.w	d0
	bne	.r
.no:	moveq	#0,d0
	moveq	#0,d1
.r:	movem.l	(sp)+,SY_REGS5
	rts

; 0x14324 (handle : far, number ; 0, 0 : all) : an effect stopped
sy_effect_stop:
	movem.l	SY_REGS5,-(sp)
	move.w	4(a0),d1
	moveq	#0,d0
	tst.l	(a0)
	beq	.a
	move.w	(a0),d0
.a:	move.l	snd_a5fx,d5
	beq	.r
	move.l	d5,a5
	SND_LOCK
	bsr	mu_14324
	SND_UNLOCK
.r:	movem.l	(sp)+,SY_REGS5
	rts

; 0x1436f : all the effects stopped
sy_effects_off:
	movem.l	SY_REGS5,-(sp)
	move.l	snd_a5fx,d5
	beq	.r
	move.l	d5,a5
	SND_LOCK
	bsr	mu_1436f
	SND_UNLOCK
.r:	movem.l	(sp)+,SY_REGS5
	rts

SY_REC		equ	38			; a line read ahead : its block (word), its size (long ; 0 : none), its file's name (32)
	section	bss
sy_next:	ds.w	1
sy_recs:	ds.b	SY_AHEAD*SY_REC
	even
sy_bufs:	ds.b	SY_AHEAD*SY_BUF
	even
	section	text
	endc
