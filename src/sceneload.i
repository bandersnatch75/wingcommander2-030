; sceneload.i - the scene file loader of WC2 (68030) : 0x5110f and its functions, chained (model : tools-py/wc/sceneload.py,
; checked against WC2.EXE by test_sceneeng.py ; this file against the original by scripts/scene68_test.sh). Offsets of WC2.EXE
; in brackets. Needs scene.i. Asked through sc_ext : 0x4bbbc, alloc 0x5081e (name, 0, size, count long), free 0x50550 (its
; argument : the address of a pointer on the PC's stack : not compared by the test), the objects' first turns 0x4c9ee,
; 0x4c8e1, 0x4c704, 0x4c023, the fatal message 0x4b381.

SL_LEVEL	equ	$9509
SL_TEXTS	equ	$9d1e
SL_GLOBALS	equ	$cf3a
SL_REGS		reg	d2-d7/a2-a4

; --- records of a chunk (the original's on its stack) ---------------------------------------------------
; sl_rec : kind (word), far pointer (seg:off), count (word) : what a reader made.

; sl_alloc (0x5081e) : d0.w = name, d1.w = size, d2.w = count -> d0 = seg:off. Destroys d1.
sl_alloc:
	ARG	0,d0
	ARG	1,#0
	ARG	2,d1
	ARG	3,d2
	moveq	#0,d1
	tst.w	d2
	bpl	.p
	moveq	#-1,d1
.p:	ARG	4,d1
	ASK	$5081e,5
	swap	d1
	move.w	d0,d1
	move.l	d1,d0
	rts

; sl_end_of (the readers' end) : d3 = the chunk's start, d4 = its size -> (a3) = past the chunk, normalised
sl_end_of:
	move.l	d3,d0
	move.l	d4,d1
	addq.l	#1,d1
	and.l	#-2,d1
	addq.l	#8,d1
	bsr	hadd
	move.l	d0,(a3)
	rts

; sl_head : a3 = the cursor -> d3 = start, d4 = size (big-endian, as the IFF), d0 = past the size
sl_head:
	move.l	(a3),d3
	move.l	d3,d0
	addq.w	#4,d0
	bsr	lin
	move.l	(a0),d4
	addq.w	#4,d0
	rts

; STRC [0x51b70] : a3 = cursor. A word (an entry's size), the entries : kind 0, count, a table of pointers to them.
sl_strc:
	bsr	sl_head
	bsr	lin
	RW	(a0),d5			; an entry's size
	addq.w	#2,d0
	move.l	d0,d6			; p
	move.l	d4,d1
	subq.l	#2,d1
	moveq	#0,d0
	move.w	d5,d0
	divs.l	d0,d1			; (0x4e2a : signed)
	move.w	d1,d2			; count
	clr.w	sl_rec
	move.w	d2,sl_rec+6
	move.w	#$9f72,d0
	moveq	#4,d1
	bsr	sl_alloc
	move.l	d0,sl_rec+2
	move.l	d0,d7			; the table
	tst.w	d2
	beq	.e
.l:	move.l	d6,d0
	bsr	hnorm
	move.l	d0,-(sp)
	move.l	d7,d0
	bsr	lin
	move.l	(sp)+,d0
	WL	d0,(a0)
	addq.w	#4,d7
	move.l	d6,d0
	moveq	#0,d1
	move.w	d5,d1
	bsr	hadd
	move.l	d0,d6
	subq.w	#1,d2
	bne	.l
.e:	bsr	sl_end_of
	moveq	#1,d0
	rts

; OFST [0x51c6c] : a count, longs : offsets from each long (-1 : none) : kind 1, count, the pointers.
sl_ofst:
	bsr	sl_head
	bsr	lin
	RW	(a0),d2			; count
	addq.w	#2,d0
	move.l	d0,d6			; p
	move.w	#1,sl_rec
	move.w	d2,sl_rec+6
	move.w	#$9f8d,d0
	moveq	#4,d1
	bsr	sl_alloc
	move.l	d0,sl_rec+2
	move.l	d0,d7
	tst.w	d2
	beq	.e
.l:	move.l	d6,d0
	bsr	lin
	RL	(a0),d1
	moveq	#0,d0
	cmp.l	#-1,d1
	beq	.n
	move.l	d6,d0
	bsr	hadd
.n:	move.l	d0,-(sp)
	move.l	d7,d0
	bsr	lin
	move.l	(sp)+,d0
	WL	d0,(a0)
	addq.w	#4,d7
	addq.w	#4,d6
	subq.w	#1,d2
	bne	.l
.e:	bsr	sl_end_of
	moveq	#1,d0
	rts

; SYMB [0x51d76] : names (0 ended) : kind 2, count, a table of pointers to them.
sl_symb:
	bsr	sl_head
	move.l	d0,d6			; the first name
	move.l	d0,d5			; p
	bsr	linv
	move.l	d1,a2			; (its linear address)
	moveq	#0,d2			; count
.c:	move.l	d5,d0
	bsr	strend
	addq.w	#1,d0
	move.l	d0,d5
	addq.w	#1,d2
	bsr	linv
	sub.l	a2,d1
	cmp.l	d4,d1			; (signed)
	blt	.c
	move.w	#2,sl_rec
	move.w	d2,sl_rec+6
	move.w	#$9fa5,d0
	moveq	#4,d1
	bsr	sl_alloc
	move.l	d0,sl_rec+2
	move.l	d0,d7
	move.l	d6,d5
.l:	move.l	d5,d0
	bsr	hnorm
	move.l	d0,-(sp)
	move.l	d7,d0
	bsr	lin
	move.l	(sp)+,d0
	WL	d0,(a0)
	addq.w	#4,d7
	move.l	d5,d0
	bsr	strend
	addq.w	#1,d0
	move.l	d0,d5
	subq.w	#1,d2
	bne	.l
	bsr	sl_end_of
	moveq	#1,d0
	rts

; FILE [0x51eb9] : a word, then the data : kind 3, the word, a pointer to the data.
sl_file:
	bsr	sl_head
	bsr	lin
	RW	(a0),d1
	move.w	d1,sl_rec+6
	addq.w	#2,d0
	move.l	d0,sl_rec+2
	move.w	#3,sl_rec
	bsr	sl_end_of
	moveq	#1,d0
	rts

; sl_chunk [0x50f6d] : a1 = a cursor : the chunk there by its reader into sl_rec ; the cursor normalised. d0.b : the reader's
; result (0 : another tag, the cursor where it was).
sl_chunk:
	movem.l	SL_REGS,-(sp)
	move.l	a1,a4
	move.l	(a1),d0
	move.l	d0,sl_ccur
	bsr	lin
	move.l	(a0),d1
	lea	sl_ccur,a3
	moveq	#0,d0
	cmp.l	#'STRC',d1
	bne	.1
	bsr	sl_strc
	bra	.r
.1:	cmp.l	#'OFST',d1
	bne	.2
	bsr	sl_ofst
	bra	.r
.2:	cmp.l	#'SYMB',d1
	bne	.3
	bsr	sl_symb
	bra	.r
.3:	cmp.l	#'FILE',d1
	bne	.r
	bsr	sl_file
.r:	move.b	d0,d7
	move.l	sl_ccur,d0
	bsr	hnorm
	move.l	d0,(a4)
	move.b	d7,d0
	movem.l	(sp)+,SL_REGS
	rts

; sl_form [0x50668] : a1 = a cursor, a2 = where its end goes : a FORM there : its end, the cursor past its type
; (normalised), d0 = its type ; else d0 = 0.
sl_form:
	move.l	(a1),d0
	bsr	lin
	cmp.l	#'FORM',(a0)
	bne	.no
	addq.w	#4,d0
	bsr	lin
	move.l	(a0),d1			; the size
	addq.w	#4,d0
	move.l	d0,-(sp)
	addq.l	#1,d1
	and.l	#-2,d1
	bsr	hadd
	move.l	d0,(a2)
	move.l	(sp)+,d0
	bsr	lin
	move.l	(a0),-(sp)		; the type
	addq.w	#4,d0
	bsr	hnorm
	move.l	d0,(a1)
	move.l	(sp)+,d0
	rts
.no:	moveq	#0,d0
	rts

; sl_skip [0x50712] : a1 = a cursor at a chunk's size : past the chunk (normalised).
sl_skip:
	move.l	(a1),d0
	bsr	lin
	move.l	(a0),d1
	addq.w	#4,d0
	addq.l	#1,d1
	and.l	#-2,d1
	bsr	hadd
	move.l	d0,(a1)
	rts

; sl_resource [0x51074] : a1 = the cursor, d0 = a resource record (seg:off) : the chunk there into it : level, count,
; data and its two ends (data + count, data + 2 count : offsets), a table of count longs (none : the record freed).
sl_resource:
	movem.l	SL_REGS,-(sp)
	move.l	d0,d7
	bsr	sl_chunk
	move.l	d7,d0
	bsr	lin
	move.l	a0,a2
	move.w	sl_rec+6,d2		; count
	WW	d2,2(a2)
	move.w	SL_LEVEL(a5),(a2)
	move.l	sl_rec+2,d0
	WL	d0,4(a2)
	add.w	d2,d0
	WL	d0,8(a2)
	add.w	d2,d0
	WL	d0,$c(a2)
	move.w	#$9e80,d0
	moveq	#4,d1
	bsr	sl_alloc
	WL	d0,$10(a2)
	tst.l	d0
	bne	.r
	ARG	0,#0			; (free : the address of the original's argument)
	ARG	1,#0
	ASK	$50550,0
.r:	movem.l	(sp)+,SL_REGS
	rts

; --- objects --------------------------------------------------------------------------------------------
; Kinds : table, slots, size, alloc's name, message when full, ip, saved ip, level, turn, buffer's name (0 : none), at
SLK_TABLE	equ	0
SLK_SLOTS	equ	2
SLK_SIZE	equ	4
SLK_NAME	equ	6
SLK_FULL	equ	8
SLK_IP		equ	10
SLK_SAVED	equ	12
SLK_LEVEL	equ	14
SLK_RUN		equ	16
SLK_BUF		equ	20
SLK_BUFAT	equ	22
SLK_LEN		equ	24
sl_kinds:
	dc.l	'SPRT'
	dc.w	$93c6,$80,$4b,$9d45,$9d61,$14,$18,$47
	dc.l	$4c9ee
	dc.w	0,0
	dc.l	'PLNE'
	dc.w	$93ca,$40,$2b,$9d76,$9daf,$02,$06,$23
	dc.l	$4c8e1
	dc.w	$9d91,$10
	dc.l	'SEQU'
	dc.w	$93ce,$100,$1f,$9dc3,$9dfe,$0b,$0f,$1d
	dc.l	$4c704
	dc.w	$9de1,$03
	dc.l	'SCNE'
	dc.w	$93d2,$20,$19,$9e15,$9e51,$0b,$0f,$17
	dc.l	$4c023
	dc.w	$9e31,$03
	dc.l	0

; sl_kind : d0 = a tag -> a4 = its kind's record (+4 : the fields above), Z : none
sl_kind:
	lea	sl_kinds(pc),a4
.l:	tst.l	(a4)
	beq	.n
	cmp.l	(a4),d0
	beq	.y
	lea	4+SLK_LEN(a4),a4
	bra	.l
.y:	addq.l	#4,a4
	moveq	#1,d0
	rts
.n:	moveq	#0,d0
	rts

; sl_run : a4 = the kind, d0 = the object (seg:off) : its turn (once)
sl_run:
	move.l	SLK_RUN(a4),d1
	cmp.l	#$4c8e1,d1
	beq	.p
	cmp.l	#$4c704,d1
	beq	.s
	ARG	0,d0
	swap	d0
	ARG	1,d0
	move.l	SLK_RUN(a4),d0
	moveq	#2,d1
	bra	sc_ext
.p:	ARG	0,#0
	ARG	1,d0
	swap	d0
	ARG	2,d0
	ASK	$4c8e1,3
	rts
.s:	ARG	0,#0
	ARG	1,#0
	ARG	2,#0
	ARG	3,d0
	swap	d0
	ARG	4,d0
	ASK	$4c704,5
	rts

; sl_slot : a4 = the kind, d0.w = a slot -> a0 = where its far pointer is (the table : a far pointer in DGROUP)
sl_slot:
	move.w	d0,-(sp)
	moveq	#0,d1
	move.w	SLK_TABLE(a4),d1
	RL	(a5,d1.l),d0		; (d1 : the table's offset, < $10000)
	move.w	(sp)+,d1
	lsl.w	#2,d1
	add.w	d1,d0
	bra	lin

; sl_new [0x50883] : d0.w = i, a2 = the record (its address), d6 = the tag -> d0.w = the slot (full : the fatal message, the
; number of slots)
sl_new:
	movem.l	SL_REGS,-(sp)
	move.w	d0,d7
	move.l	d6,d0
	bsr	sl_kind
	bne	.k
	moveq	#0,d0
	bra	.r
.k:	moveq	#0,d5			; slot
.f:	moveq	#0,d1
	move.w	SLK_TABLE(a4),d1
	move.w	d5,d0
	bsr	sl_slot
	tst.l	(a0)
	beq	.free
	addq.w	#1,d5
	cmp.w	SLK_SLOTS(a4),d5
	blo	.f
	ARG	0,SLK_FULL(a4)
	ASK	$4b381,1
	move.w	d5,d0
	bra	.r
.free:	move.w	SLK_NAME(a4),d0
	move.w	SLK_SIZE(a4),d1
	moveq	#1,d2
	bsr	sl_alloc
	move.l	d0,d4			; the object
	move.w	d5,d0
	bsr	sl_slot
	WL	d4,(a0)
	move.l	d4,d0
	bsr	lin
	move.l	a0,a3
	move.w	SLK_LEVEL(a4),d1
	move.w	SL_LEVEL(a5),(a3,d1.w)
	cmp.l	#$4c9ee,SLK_RUN(a4)
	bne	.n1
	st	3(a3)
.n1:	move.b	#1,(a3)
	cmp.l	#$4c704,SLK_RUN(a4)
	beq	.n2
	cmp.l	#$4c023,SLK_RUN(a4)
	beq	.n2
	move.b	#1,1(a3)
.n2:	cmp.l	#$4c9ee,SLK_RUN(a4)
	bne	.n3
	move.w	#$0001,$33(a3)		; (100h, little-endian)
.n3:	RL	$18(a2),d0		; the record's scripts (SCRP's OFST)
	move.w	d7,d1
	lsl.w	#2,d1
	add.w	d1,d0
	bsr	lin
	move.l	(a0),d3			; (as it is : little-endian)
	move.w	SLK_IP(a4),d1
	move.l	d3,(a3,d1.w)
	move.w	SLK_SAVED(a4),d1
	move.l	d3,(a3,d1.w)
	tst.w	SLK_BUF(a4)
	beq	.nb
	move.w	SLK_BUF(a4),d0
	moveq	#1,d1
	moveq	#$10,d2
	bsr	sl_alloc
	move.w	SLK_BUFAT(a4),d1
	WL	d0,(a3,d1.w)
.nb:	move.w	SLK_SAVED(a4),d1
	tst.l	(a3,d1.w)
	beq	.nr
	move.l	d4,d0
	bsr	sl_run
.nr:	move.w	SLK_SAVED(a4),d1
	move.w	SLK_IP(a4),d0
	move.l	(a3,d1.w),(a3,d0.w)
	move.w	d5,d0
.r:	movem.l	(sp)+,SL_REGS
	rts

; sl_toupper (0x2dd5) : d0.b = a character -> d0.w (the C library's ctype table : DGROUP -56C5, bit 8 = lower case)
sl_toupper:
	and.w	#$ff,d0
	move.w	d0,d1
	sub.w	#$56c5,d1
	and.l	#$ffff,d1
	btst	#3,(a5,d1.l)
	beq	.r
	sub.w	#$20,d0
.r:	rts

; sl_strlen : d0 = seg:off -> d1.w = its length. Destroys d0, a0.
sl_strlen:
	move.w	d0,-(sp)
	bsr	strend
	sub.w	(sp)+,d0
	move.w	d0,d1
	rts

; sl_same [0x505fa] : d0, d3 = two names (seg:off) -> Z : the same (case ignored ; the same pointer : the same)
sl_same:
	movem.l	d2-d5,-(sp)
	cmp.l	d0,d3
	beq	.y
	move.l	d0,d4
	move.l	d3,d0
	bsr	sl_strlen
	move.w	d1,d2
	move.l	d4,d0
	bsr	sl_strlen
	cmp.w	d1,d2
	bne	.n
.c:	subq.w	#1,d2
	bmi	.y
	move.l	d3,d0
	add.w	d2,d0
	bsr	lin
	move.b	(a0),d0
	bsr	sl_toupper
	move.w	d0,d5
	move.l	d4,d0
	add.w	d2,d0
	bsr	lin
	move.b	(a0),d0
	bsr	sl_toupper
	cmp.w	d0,d5
	beq	.c
.n:	moveq	#1,d0			; (NZ)
	movem.l	(sp)+,d2-d5
	rts
.y:	moveq	#0,d0
	movem.l	(sp)+,d2-d5
	rts

; sl_find [0x50777] : d0 = a name (seg:off), d7.w = kind (0 : DATA's names, 1 : SCRP's), d1 = a record (seg:off) -> d0.w :
; the object's number in it or in the older ones (+2E), FFFF : none
sl_find:
	movem.l	SL_REGS,-(sp)
	move.l	d0,d6
.rec:	tst.l	d1
	beq	.none
	move.l	d1,d0
	bsr	lin
	move.l	a0,a2			; the record
	move.l	a0,a3
	tst.w	d7
	beq	.k
	lea	$16(a3),a3		; (SCRP's half)
.k:	RW	$14(a3),d5		; count (signed)
	RL	$c(a3),d4		; names
	moveq	#0,d2
.l:	cmp.w	d5,d2
	bge	.next
	move.l	d4,d0
	move.w	d2,d1
	lsl.w	#2,d1
	add.w	d1,d0
	bsr	lin
	RL	(a0),d3
	move.l	d6,d0
	bsr	sl_same
	beq	.found
	addq.w	#1,d2
	bra	.l
.found:	RL	$10(a3),d0
	add.w	d2,d0
	add.w	d2,d0
	bsr	lin
	RW	(a0),d0
	bra	.r
.next:	RL	$2e(a2),d1
	bra	.rec
.none:	moveq	#-1,d0
.r:	movem.l	(sp)+,SL_REGS
	rts

; sl_link [0x50c92] : d6 = the tag, d7.w = kind (0 / 1), d0 = the record (seg:off) : its SYMB's names, last first : no older
; record : new objects ; else each looked up (sl_find) : found : that object, its script given (and run once) if it has
; none ; else a new one. The objects' numbers into the record's table.
sl_link:
	movem.l	SL_REGS,-(sp)
	bsr	lin
	move.l	a0,a2
	move.l	a0,a3
	tst.w	d7
	beq	.k
	lea	$16(a3),a3
.k:	RW	$14(a3),d5		; count
	RL	$2e(a2),d4		; the previous record
	tst.l	d4
	bne	.old
	move.w	d5,d2
.n:	tst.w	d2
	beq	.nd
	subq.w	#1,d2
	move.w	d2,d0
	bsr	sl_new
	move.w	d0,d3
	bsr	.number
	bra	.n
.nd:	move.b	$14(a3),1(a3)
	bra	.r
.old:	move.b	(a3),d0
	add.b	d5,d0
	move.b	d0,1(a3)
	move.w	d5,d2
.o:	tst.w	d2
	beq	.r
	subq.w	#1,d2
	RL	$c(a3),d0		; the name
	move.w	d2,d1
	lsl.w	#2,d1
	add.w	d1,d0
	bsr	lin
	RL	(a0),d0
	move.l	d4,d1
	bsr	sl_find
	move.w	d0,d3
	cmp.w	#-1,d0
	bne	.f
	move.w	d2,d0
	bsr	sl_new
	move.w	d0,d3
	bsr	.number
	bra	.o
.f:	bsr	.number
	move.l	d6,d0
	bsr	sl_kind
	beq	.o
	move.w	d3,d0
	bsr	sl_slot
	RL	(a0),d0
	move.l	d0,-(sp)
	bsr	lin
	move.l	a0,a1			; the object
	move.w	SLK_SAVED(a4),d1
	tst.l	(a1,d1.w)
	bne	.has
	RL	$18(a2),d0		; the record's scripts
	move.w	d2,d1
	lsl.w	#2,d1
	add.w	d1,d0
	move.l	a1,-(sp)
	bsr	lin
	move.l	(sp)+,a1
	move.l	(a0),d0
	move.w	SLK_IP(a4),d1
	move.l	d0,(a1,d1.w)
	move.w	SLK_SAVED(a4),d1
	move.l	d0,(a1,d1.w)
	move.l	(sp)+,d0
	bsr	sl_run
	bra	.o
.has:	addq.l	#4,sp
	bra	.o
.r:	moveq	#1,d0
	movem.l	(sp)+,SL_REGS
	rts
.number:				; d3.w -> the record's numbers [d2]
	RL	$10(a3),d0
	add.w	d2,d0
	add.w	d2,d0
	bsr	lin
	WW	d3,(a0)
	rts

; sl_kindform [0x51412] : d6 = the tag, a1 = the cursor (5110f's), sl_cend = the FORM's end, d0 = the kind's record (seg:off) :
; its DATA and SCRP into the record, each SYMB linked. d0.b : 0 : a link failed.
sl_kindform:
	movem.l	SL_REGS,-(sp)
	move.l	d0,d5			; the record
	move.l	a1,-(sp)
	move.l	(a1),sl_kcur
	bsr	lin
	move.l	a0,a3
	move.l	sl_cend,d0
	bsr	hkey
	move.l	d0,d4			; the end's key
.top:	move.l	sl_kcur,d0
	bsr	hkey
	cmp.l	d4,d0
	bhs	.done
	lea	sl_kcur,a1
	lea	sl_ksub,a2
	bsr	sl_form
	move.l	d0,d3			; DATA / SCRP
	cmp.l	#'DATA',d0
	beq	.in
	cmp.l	#'SCRP',d0
	beq	.in
	lea	sl_kcur,a1
	bsr	sl_skip
	bra	.top
.in:	move.l	sl_kcur,d0
	bsr	hkey
	move.l	d0,d1
	move.l	sl_ksub,d0
	bsr	hkey
	cmp.l	d0,d1
	bhs	.top
.rd:	lea	sl_kcur,a1
	bsr	sl_chunk
	tst.b	d0
	beq	.in
	move.w	sl_rec,d0		; kind
	move.w	sl_rec+6,d2		; count
	moveq	#0,d1			; h
	cmp.l	#'DATA',d3
	beq	.d
	moveq	#$16,d1
	cmp.w	#1,d0
	beq	.tbl
	bra	.sy
.d:	tst.w	d0
	beq	.tbl
.sy:	cmp.w	#2,d0
	bne	.rd
	lea	(a3,d1.w),a2		; SYMB : names, count, numbers
	move.l	sl_rec+2,d0
	WL	d0,$c(a2)
	WW	d2,$14(a2)
	move.w	#$9eee,d0
	tst.w	d1
	beq	.s0
	move.w	#$9f2d,d0
.s0:	move.w	d1,-(sp)
	moveq	#2,d1
	bsr	sl_alloc
	WL	d0,$10(a2)
	move.w	(sp)+,d1
	moveq	#0,d7
	tst.w	d1
	beq	.s1
	moveq	#1,d7
.s1:	move.l	d5,d0
	bsr	sl_link
	tst.b	d0
	bne	.rd
	moveq	#0,d0
	addq.l	#4,sp
	bra	.r
.tbl:	lea	(a3,d1.w),a2		; STRC (DATA) / OFST (SCRP) : the table, count, numbers
	move.l	sl_rec+2,d0
	WL	d0,2(a2)
	WW	d2,$a(a2)
	move.w	#$9ed2,d0
	tst.w	d1
	beq	.t0
	move.w	#$9f11,d0
.t0:	moveq	#2,d1
	bsr	sl_alloc
	WL	d0,6(a2)
	bra	.rd
.done:	move.l	(sp)+,a1
	move.l	sl_kcur,(a1)
	moveq	#1,d0
.r:	movem.l	(sp)+,SL_REGS
	rts

; sl_load [0x5110f] : d0 = a scene file in memory (seg:off) : the kinds' and resources' records, each FORM read. d0.b :
; 1, 0 : not a CSCP.
SL_KINDS:	dc.w	$9d0e,$9d12,$9d16,$9d1a
SL_LISTS:	dc.l	'FX  ',$9d3a,'MUS ',$9d3e,'MOUS',$9d2e,'SHAP',$9d2a,'FILM',$9d36,'FONT',$9d22,'SPCH',$9d26,'PAL ',$9d32,0
SL_KTAGS:	dc.l	'SPRT','PLNE','SEQU','SCNE'
sl_load:
	movem.l	SL_REGS,-(sp)
	bsr	hnorm
	move.l	d0,sl_cur
	ASK	$4bbbc,0
	lea	sl_cur,a1
	lea	sl_end,a2
	bsr	sl_form
	cmp.l	#'CSCP',d0
	beq	.c
	moveq	#0,d0
	bra	.r
.c:	lea	SL_KINDS(pc),a2
	moveq	#4-1,d2
.k:	move.w	(a2)+,d0
	bsr	sl_kindlist
	dbra	d2,.k
	lea	SL_LISTS+4(pc),a2
	moveq	#8-1,d2
.l:	move.l	(a2),d0
	bsr	sl_reslist
	addq.l	#8,a2
	dbra	d2,.l
.top:	move.l	sl_end,d0
	bsr	hkey
	move.l	d0,d1
	move.l	sl_cur,d0
	bsr	hkey
	cmp.l	d1,d0
	bhs	.ok
	lea	sl_cur,a1
	lea	sl_cend,a2
	bsr	sl_form
	move.l	d0,d6
	lea	SL_KTAGS(pc),a2		; a kind
	moveq	#0,d1
.kt:	cmp.l	(a2,d1.w*4),d6
	beq	.kind
	addq.w	#1,d1
	cmp.w	#4,d1
	blo	.kt
	lea	SL_LISTS(pc),a2		; a resource
.lt:	tst.l	(a2)
	beq	.other
	cmp.l	(a2),d6
	beq	.res
	addq.l	#8,a2
	bra	.lt
.kind:	move.w	SL_KINDS(pc,d1.w*2),d1
	RL	(a5,d1.l),d0
	lea	sl_cur,a1
	bsr	sl_kindform
	bra	.top
.res:	move.l	4(a2),d1
	RL	(a5,d1.l),d0
	lea	sl_cur,a1
	bsr	sl_resource
	bra	.top
.other:	cmp.l	#'GLOB',d6
	beq	.glob
	cmp.l	#'TEXT',d6
	beq	.text
	move.l	sl_cend,sl_cur
	bra	.top
.glob:	lea	sl_cur,a1
	bsr	sl_chunk
	move.l	sl_rec+2,d0		; the table -> its first entry -> its first word
	bsr	lin
	RL	(a0),d0
	bsr	lin
	RW	(a0),d2
	tst.l	SL_GLOBALS(a5)
	bne	.g
	move.w	#$9e9e,d0
	moveq	#2,d1
	bsr	sl_alloc
	WL	d0,SL_GLOBALS(a5)
.g:	ARG	0,#0			; (free : the address of the table's pointer on the original's stack)
	ARG	1,#0
	ASK	$50550,0
	bra	.top
.text:	lea	sl_cur,a1
	bsr	sl_chunk
	move.w	#$9eb8,d0
	moveq	#$a,d1
	moveq	#1,d2
	bsr	sl_alloc
	move.l	d0,d3
	bsr	lin
	move.l	SL_TEXTS(a5),6(a0)
	move.w	SL_LEVEL(a5),(a0)
	move.l	sl_rec+2,d0
	WL	d0,2(a0)
	WL	d3,SL_TEXTS(a5)
	bra	.top
.ok:	moveq	#1,d0
.r:	movem.l	(sp)+,SL_REGS
	rts

; sl_kindlist [0x5168f] : d0.w = a list's head (DGROUP) : a kind's record (0x32 bytes) at its head ; after an old one : the
; level, the first numbers (+0 / +1, +16 / +17) the old one's next ones.
sl_kindlist:
	movem.l	d2-d3/a2,-(sp)
	moveq	#0,d3
	move.w	d0,d3
	move.w	#$9f50,d0
	moveq	#$32,d1
	moveq	#1,d2
	bsr	sl_alloc
	tst.l	d0
	beq	.r
	move.l	d0,d2
	bsr	lin
	move.l	(a5,d3.l),$2e(a0)	; the old head
	tst.l	(a5,d3.l)
	beq	.h
	move.w	SL_LEVEL(a5),$2c(a0)
	move.l	a0,a2
	RL	(a5,d3.l),d0
	bsr	lin
	move.b	1(a0),d0
	move.b	d0,1(a2)
	move.b	d0,(a2)
	move.b	$17(a0),d0
	move.b	d0,$17(a2)
	move.b	d0,$16(a2)
.h:	WL	d2,(a5,d3.l)
.r:	movem.l	(sp)+,d2-d3/a2
	rts

; sl_reslist [0x51024] : d0.w = a list's head (DGROUP) : a resource record (0x18 bytes) at its head
sl_reslist:
	movem.l	d2-d3,-(sp)
	moveq	#0,d3
	move.w	d0,d3
	move.w	#$9e66,d0
	moveq	#$18,d1
	moveq	#1,d2
	bsr	sl_alloc
	tst.l	d0
	beq	.r
	move.l	d0,d2
	bsr	lin
	move.w	SL_LEVEL(a5),(a0)
	move.l	(a5,d3.l),$14(a0)
	WL	d2,(a5,d3.l)
.r:	movem.l	(sp)+,d2-d3
	rts

	section	bss
sl_rec:		ds.w	4		; a chunk read : kind, far pointer, count
sl_cur:		ds.l	1		; 5110f's cursor
sl_end:		ds.l	1
sl_cend:	ds.l	1		; a FORM's end
sl_ccur:	ds.l	1		; 50f6d's cursor
sl_kcur:	ds.l	1		; 51412's cursor
sl_ksub:	ds.l	1		; an inner FORM's end
	section	text
