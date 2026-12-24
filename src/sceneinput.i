; sceneinput.i - the input of WC2.EXE as the scenes use it (model : tools-py/wc/sceneinput.py ; docs/analysis.md,
; "The scenes' input"). The original's event queue is kept in the PC's memory, as it is : a ring of 16-byte records from
; D12E to CFE6 (DS), CFE4 the oldest, CFEA the next free, D11E the count ; a record : +0 its kind (4 a key down, 5 a key
; up, 1 / 2 a button down / up), +2 the character, +4 the scan code, +6 / +8 the clock, +A the shift state (D148), +C / +E
; the mouse (through A328). 1801:1BC (linear 181CC) : busy while the queue changes ; 1801:1BA (181CA) : Escape seen.
; The functions take a0 = their arguments (words, BE) and return d0.w, as the engine's (sceneeng.i).
; The Falcon's keyboard : ikbd.i puts each key's code in kb_fifo (its interrupt) ; in_keys (scenekeys.i : the keyboard's
; driver, D124's place : the poll calls it) queues them as the original's driver (0x11b00) does.

IN_START	equ	$d12e
IN_END		equ	$cfe6
IN_OLDEST	equ	$cfe4
IN_FREE		equ	$cfea
IN_COUNT	equ	$d11e
IN_SHIFTS	equ	$d148
IN_BUSY		equ	$181cc			; (linear)
IN_END_KEY	equ	$181ca			; (linear)

; IN_SET_BUSY dn : the word 1801:1BC = dn.w
IN_SET_BUSY	macro
	move.l	pc_base,a1
	WW	\1,IN_BUSY(a1)
	endm

; 0x1206c : the queue emptied ; D146 = the shift state
in_clear:
	move.l	a1,-(sp)
	moveq	#1,d0
	IN_SET_BUSY d0
	clr.w	IN_COUNT(a5)
	move.w	IN_START(a5),d0
	move.w	d0,IN_FREE(a5)
	move.w	d0,IN_OLDEST(a5)
	move.w	IN_SHIFTS(a5),$d146(a5)
	moveq	#0,d0
	IN_SET_BUSY d0
	move.l	(sp)+,a1
	rts

; 0x12330 (kind) : the first event of that kind -> d0.w its near address, or 0 (then BUSY is left 1, as the original)
in_find:
	movem.l	d2-d3/a1,-(sp)
	move.w	(a0),d1				; the kind (LE in the PC)
	ror.w	#8,d1
	moveq	#0,d2
	move.w	IN_OLDEST(a5),d2
	ror.w	#8,d2
	RW	IN_COUNT(a5),d3
	moveq	#1,d0
	IN_SET_BUSY d0
	bra	.t
.l:	move.w	(a5,d2.l),d0
	cmp.w	d1,d0
	beq	.f
	add.w	#$10,d2
	RW	IN_END(a5),d0
	cmp.w	d0,d2
	bne	.w
	RW	IN_START(a5),d2
.w:	subq.w	#1,d3
.t:	tst.w	d3
	bne	.l
	moveq	#0,d0
	bra	.r
.f:	moveq	#0,d0
	IN_SET_BUSY d0
	move.w	d2,d0
.r:	movem.l	(sp)+,d2-d3/a1
	rts

; 0x119f0 : d0.w the kind, d1.w the character, d2.w the scan code : an event queued (full : over the oldest)
in_add:
	movem.l	d0-d3/a0-a1,-(sp)
	move.l	pc_base,a1
	addq.b	#1,IN_BUSY(a1)			; (inc word : 0 or 1 here, never a carry)
	moveq	#0,d3
	RW	IN_FREE(a5),d3
	lea	(a5,d3.l),a0
	WW	d0,(a0)
	move.w	$d130(a5),6(a0)
	move.w	$d132(a5),8(a0)
	move.w	IN_SHIFTS(a5),$a(a0)
	WW	d1,2(a0)
	WW	d2,4(a0)
	moveq	#0,d0
	moveq	#0,d1
	RW	$a328(a5),d3
	tst.w	d3
	beq	.m
	move.w	(a5,d3.l),d0
	move.w	2(a5,d3.l),d1
.m:	move.w	d0,$c(a0)
	move.w	d1,$e(a0)
	RW	IN_FREE(a5),d0
	tst.w	IN_COUNT(a5)
	beq	.n
	RW	IN_OLDEST(a5),d1
	cmp.w	d1,d0
	bne	.n
	bsr	.next
	WW	d0,IN_OLDEST(a5)
	WW	d0,IN_FREE(a5)
	bra	.e
.n:	bsr	.next
	WW	d0,IN_FREE(a5)
	RW	IN_COUNT(a5),d0
	addq.w	#1,d0
	WW	d0,IN_COUNT(a5)
.e:	move.l	pc_base,a1
	subq.b	#1,IN_BUSY(a1)
	movem.l	(sp)+,d0-d3/a0-a1
	rts
.next:	add.w	#$10,d0				; d0 : the next record
	RW	IN_END(a5),d1
	cmp.w	d1,d0
	blo	.x
	RW	IN_START(a5),d0
.x:	rts

; 0x120cd (mask) : the queue emptied (0x1206c) ; before the next poll (A356:A354) : 0 ; else the drivers of the mask
; (2 D124, 1 D13A, 4 D112 ; 8 : D10E once the clock is past D118:D116, then D118:D116 = the clock + CFC2) ; the next
; poll = the clock + A316 ; 1
in_poll:
	movem.l	d2-d3/a1,-(sp)
	move.w	(a0),d3				; the mask
	ASK	$1206c,0
	bsr	vm_pair
	RL	$a354(a5),d1
	move.l	d0,d2
	swap	d2
	swap	d1
	cmp.w	d1,d2				; (the high words, signed)
	blt	.no
	bne	.go
	swap	d1
	cmp.w	d1,d0
	blo	.no
.go:	moveq	#1,d0
	IN_SET_BUSY d0
	btst	#1,d3
	beq	.d1
	ASK	$d124,0
.d1:	btst	#0,d3
	beq	.d4
	ASK	$d13a,0
.d4:	btst	#2,d3
	beq	.d8
	ASK	$d112,0
.d8:	btst	#3,d3
	beq	.e
	bsr	vm_pair
	RL	$d116(a5),d1
	move.l	d0,d2
	swap	d2
	swap	d1
	cmp.w	d1,d2
	blt	.e
	bne	.late
	swap	d1
	cmp.w	d1,d0
	bls	.e
.late:	ASK	$d10e,0
	bsr	vm_pair
	RW	$cfc2(a5),d1
	ext.l	d1
	add.l	d1,d0
	WL	d0,$d116(a5)
.e:	moveq	#0,d0
	IN_SET_BUSY d0
	bsr	vm_pair
	RW	$a316(a5),d1
	ext.l	d1
	add.l	d1,d0
	WL	d0,$a354(a5)
	moveq	#1,d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d3/a1
	rts

; 0x1168b : the drivers put back when CFE2 or CFE8 (another program ran) : never on the Falcon
in_reinstall:
	tst.b	$cfe2(a5)
	bne	.b
	tst.b	$cfe8(a5)
	bne	.b
	moveq	#0,d0
	rts
.b:	move.w	#$1168,d0
	bra	sc_fail

; 0x4b28a : till a key or a button is released : a button up queued ; else polls (0x120cd(-1)) till one says an event
; came, 0x1168b, then a button up or a key up queued
in_wait_release:
	ARG	0,#2
	ASK	$12330,1
	tst.w	d0
	bne	.r
.l:	ARG	0,#-1
	ASK	$120cd,1
	tst.w	d0
	beq	.l
	ASK	$1168b,0
	ARG	0,#2
	ASK	$12330,1
	tst.w	d0
	bne	.r
	ARG	0,#5
	ASK	$12330,1
	tst.w	d0
	beq	.l
.r:	rts

