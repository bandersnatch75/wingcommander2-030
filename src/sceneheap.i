; sceneheap.i - the far heap of WC2.EXE, the blocks read from the player's files and the scenes' images (model :
; tools-py/wc/sceneheap.py ; docs/analysis.md, "The scenes' images and their memory"). The heap as the original's, at the
; same addresses of the PC's memory : an area from DF50 (linear ; DF54 its size), its table of 8-byte records at its end
; (DF58 the first) : +0 the address, +4 the size (20 bits), +7 bits 7 used, 4 aligned on 2, 5 on 16, 6 a mark. Expanded memory
; (A92A 1 : the game as the GOG copy plays it) : no pages here but a second heap of our own, C0000-FFFFF of the PC's memory
; (hp_high_...) : its pointers are plain addresses, their segments C000 and above as the original's. The files : those of the player's GAMEDAT, in hf_dir ; only the blocks' reading is the Falcon's own (no work
; buffer taken from the heap for the LZW).
; The functions take a0 = their arguments (words, BE), pc_sp the original's sp, and return d0.w = ax, d1.w = dx.

HP_BASE		equ	$df50
HP_SIZE		equ	$df54
HP_TABLE	equ	$df58
HP_READY	equ	$a92c
HP_RESERVED	equ	$a92e
HP_EMS		equ	$a92a
HP_GUARD	equ	$a934
HF_ERROR	equ	$a51a
HF_RESULT	equ	$dd34
HF_BUF		equ	65536			; (the greatest LZW block of the game's files : 57 311 bytes)
HP_REGS		reg	d2-d7/a1-a4/a6

; --- the heap ---------------------------------------------------------------------------------------------
; hp_take (0x17c54 ; flag 20h : 0x178fb, from the high addresses) : d0.l = size, d1.w = flags -> d0.l = seg:off, 0 : none
hp_take:
	movem.l	HP_REGS,-(sp)
	move.l	d0,d4
	ble	.none
	move.w	d1,d5
	move.l	#$80000000,d6			; the record's high bits
	moveq	#3,d0
	and.w	d5,d0
	cmp.w	#1,d0
	bne	.a2
	or.l	#$10000000,d6
	addq.l	#1,d4
	bra	.a0
.a2:	cmp.w	#2,d0
	bne	.a0
	or.l	#$20000000,d6
	add.l	#15,d4
.a0:	btst	#4,d5
	beq	.a4
	or.l	#$40000000,d6
.a4:	bsr	hp_table			; a3 the first record, a1 the end
	move.l	a3,a2
	btst	#5,d5
	beq	.l
	lea	-8(a1),a2
.l:	btst	#5,d5
	bne	.lt
	cmp.l	a1,a2
	bhs	.none
	bra	.in
.lt:	cmp.l	a3,a2
	blo	.none
.in:	RL	4(a2),d2
	tst.l	d2
	bmi	.next
	and.l	#$fffff,d2
	cmp.l	d2,d4
	bhi	.next
	beq	.exact
	RW	HP_RESERVED(a5),d0		; a record more : the table may grow down to d7
	ext.l	d0
	lsl.l	#3,d0
	move.l	a1,d7
	sub.l	d0,d7
	cmp.l	a3,d7
	blo	.room
	lea	-8(a1),a6			; (the last block, just under the table, gives 8 bytes if it can)
	RL	4(a6),d0
	tst.l	d0
	bmi	.r2
	and.l	#$fffff,d0
	RL	(a6),d1
	add.l	d0,d1
	add.l	pc_base,d1
	cmp.l	a3,d1
	bne	.r2
	cmp.l	#8,d0
	bls	.r2
	RL	4(a6),d0
	subq.l	#8,d0
	WL	d0,4(a6)
	RW	HP_RESERVED(a5),d0
	addq.w	#1,d0
	WW	d0,HP_RESERVED(a5)
	subq.l	#8,d7
.r2:	cmp.l	a3,d7
	bhs	.next
.room:	subq.l	#8,a3
	bsr	hp_settable
	move.l	a3,a6
.m:	cmp.l	a2,a6
	bhs	.md
	move.l	8(a6),(a6)+
	move.l	8(a6),(a6)+
	bra	.m
.md:	subq.l	#8,a2				; (the block split : its record twice)
	btst	#5,d5
	bne	.top
	move.l	d6,d0
	or.l	d4,d0
	WL	d0,4(a2)
	RL	8(a2),d0
	add.l	d4,d0
	WL	d0,8(a2)
	RL	12(a2),d0
	sub.l	d4,d0
	WL	d0,12(a2)
	RL	(a2),d0
	bra	.done
.top:	RL	4(a2),d0
	sub.l	d4,d0
	WL	d0,4(a2)
	and.l	#$ffffff,d0
	RL	8(a2),d1
	add.l	d1,d0
	WL	d0,8(a2)
	move.l	d6,d1
	or.l	d4,d1
	WL	d1,12(a2)
	bra	.done
.next:	btst	#5,d5
	bne	.up
	addq.l	#8,a2
	bra	.l
.up:	subq.l	#8,a2
	bra	.l
.exact:	RL	4(a2),d0
	or.l	d6,d0
	WL	d0,4(a2)
	RL	(a2),d0
.done:	tst.l	d0
	beq	.r
	moveq	#3,d1
	and.w	d5,d1
	cmp.w	#1,d1
	bne	.d2
	addq.l	#1,d0
	and.l	#-2,d0
	bra	.p
.d2:	cmp.w	#2,d1
	bne	.p
	add.l	#15,d0
	and.l	#-16,d0
.p:	bsr	hn_tail				; the linear address -> seg:off
	bra	.r
.none:	moveq	#0,d0
.r:	movem.l	(sp)+,HP_REGS
	rts

; hp_table : -> a3 = the table's first record, a1 = its end. Destroys d0-d1.
hp_table:
	RL	HP_BASE(a5),d0
	RL	HP_SIZE(a5),d1
	add.l	d1,d0
	add.l	pc_base,d0
	move.l	d0,a1
	RL	HP_TABLE(a5),d0
	add.l	pc_base,d0
	move.l	d0,a3
	rts
hp_settable:
	move.l	a3,d0
	sub.l	pc_base,d0
	WL	d0,HP_TABLE(a5)
	rts

; --- the expanded memory's heap : its blocks one after the other : +0 the size (long, this header of 16 bytes in it, aligned on 16), +4 1 :
; used --------------------------------------------------------------------------------------------------------------
HP_HIGH		equ	$c0000
HP_HIGHEND	equ	$100000
; hp_high_make : the heap made : one free block. To call once before the scenes, with A92A = 1.
hp_high_make:
	move.l	pc_base,a0
	add.l	#HP_HIGH,a0
	move.l	#HP_HIGHEND-HP_HIGH,d0
	WL	d0,(a0)
	clr.l	4(a0)
	rts
; hp_high_take : d0.l = size -> d0.l = seg:off, 0 : none. Destroys d1.
hp_high_take:
	movem.l	d2-d4/a0-a2,-(sp)
	move.l	d0,d2
	ble	.no
	cmp.l	#HP_HIGHEND-HP_HIGH-16,d2
	bgt	.no
	add.l	#31,d2
	and.l	#-16,d2
	move.l	pc_base,a0
	move.l	a0,a2
	add.l	#HP_HIGH,a0
	add.l	#HP_HIGHEND,a2
.l:	cmp.l	a2,a0
	bhs	.no
	RL	(a0),d3
	tst.l	4(a0)
	bne	.n
.j:	lea	(a0,d3.l),a1			; (the free ones after it joined)
	cmp.l	a2,a1
	bhs	.s
	tst.l	4(a1)
	bne	.s
	RL	(a1),d0
	add.l	d0,d3
	WL	d3,(a0)
	bra	.j
.s:	cmp.l	d2,d3
	blo	.n
	beq	.it
	lea	(a0,d2.l),a1
	sub.l	d2,d3
	WL	d3,(a1)
	clr.l	4(a1)
	WL	d2,(a0)
.it:	move.l	#$01000000,4(a0)
	lea	16(a0),a0
	move.l	a0,d0
	sub.l	pc_base,d0
	bsr	hn_tail
	bra	.r
.n:	add.l	d3,a0
	bra	.l
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d4/a0-a2
	rts
; hp_high_give : d1.l = a linear address : the block that starts there (another : nothing). Destroys d0-d1/a0-a1.
hp_high_give:
	move.l	pc_base,a0
	lea	-16(a0,d1.l),a1
	add.l	#HP_HIGH,a0
.l:	cmp.l	a1,a0
	bhs	.f
	RL	(a0),d0
	add.l	d0,a0
	bra	.l
.f:	bne	.r
	clr.l	4(a0)
.r:	rts

; hp_get (0x18351) : d0.l = size, d1.w = flags (4 : expanded memory ; 8 : then the other) -> d0.l = seg:off, 0 : none
hp_get:
	movem.l	d2-d4,-(sp)
	move.l	d0,d2
	tst.w	HP_READY(a5)
	beq	.bad
	btst	#2,d1
	beq	.t
	move.w	d1,d4
	tst.w	HP_EMS(a5)
	beq	.nh
	bsr	hp_high_take
	tst.l	d0
	bne	.g
.nh:	moveq	#0,d0
	btst	#3,d4
	beq	.r
	move.l	d2,d0
	move.w	d4,d1
.t:	bsr	hp_take
.g:	RL	HP_GUARD(a5),d3			; no block across this address (the pointers compared as they are)
	tst.l	d3
	beq	.r
	cmp.l	d0,d3
	blo	.r
	move.l	d0,d4
	bsr	linv
	add.l	d1,d2
	move.l	d3,d0
	bsr	linv
	move.l	d4,d0
	cmp.l	d2,d1
	bhs	.r
	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d4
	rts
.bad:	move.l	#$18351,d0
	bra	sc_fail

; 0x18351 (size : long, flags)
hp_alloc:
	move.w	4(a0),d1
	bsr	hp_long
	bsr	hp_get
	bra	hp_ret
; hp_long : a0 = two words, the low one first -> d0.l. hp_ret : d0.l = seg:off -> d0.w = off, d1.w = seg
hp_long:
	move.w	2(a0),d0
	swap	d0
	move.w	(a0),d0
	rts
hp_ret:	move.l	d0,d1
	swap	d1
	rts

; 0x18426 (far pointer) : its block freed ; its neighbours that are free joined to it
hp_give:
	bsr	hp_long
hp_put:	movem.l	HP_REGS,-(sp)			; (d0.l = seg:off)
	move.l	d0,d1
	and.l	#$c0000000,d1
	cmp.l	#$c0000000,d1
	bne	.low
	tst.w	HP_EMS(a5)
	beq	.r
	bsr	linv
	bsr	hp_high_give
	bra	.r
.low:	bsr	linv
	move.l	d1,d4
	bsr	hp_table
	lea	-8(a1),a2
.l:	cmp.l	a3,a2
	blo	.r
	RL	(a2),d0
	cmp.l	d4,d0
	bhi	.n
	RL	4(a2),d1
	and.l	#$fffff,d1
	add.l	d1,d0
	cmp.l	d4,d0
	bhi	.f
.n:	subq.l	#8,a2
	bra	.l
.f:	bclr	#7,7(a2)
	lea	8(a2),a4
	cmp.l	a1,a4
	bhs	.b
	bsr	.join
	beq	.b
	addq.l	#8,a2
.b:	cmp.l	a3,a2
	bls	.r
	subq.l	#8,a2
	bsr	.join
.r:	movem.l	(sp)+,HP_REGS
	rts
; .join (0x174d3) : a2 = a record : it and the next one made one if both are free and touch -> Z = 0 : done
.join:	btst	#7,7(a2)
	bne	.no
	btst	#7,15(a2)
	bne	.no
	RL	(a2),d0
	RL	4(a2),d1
	and.l	#$fffff,d1
	move.l	d0,d2
	add.l	d1,d2
	RL	8(a2),d3
	cmp.l	d3,d2
	bne	.no
	WL	d0,8(a2)
	RL	12(a2),d0
	add.l	d1,d0
	WL	d0,12(a2)
	move.l	a2,a4
.s:	cmp.l	a3,a4
	bls	.sd
	subq.l	#8,a4
	move.l	(a4),8(a4)
	move.l	4(a4),12(a4)
	bra	.s
.sd:	addq.l	#8,a3
	bsr	hp_settable
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

; 0x50550 (a far pointer to a far pointer) : its block freed, the pointer 0 (in DS : the near heap, 0x508d)
hp_free:
	movem.l	d2/a2,-(sp)
	bsr	hp_long
	tst.l	d0
	beq	.r
	bsr	lin
	move.l	a0,a2
	RL	(a2),d0
	tst.l	d0
	beq	.z
	move.l	a5,d2				; DS
	sub.l	pc_base,d2
	lsr.l	#4,d2
	move.l	d0,d1
	swap	d1
	cmp.w	d1,d2
	bne	.far
	ARG	0,d0
	ASK	$508d,1
	bra	.z
.far:	bsr	hp_put
.z:	clr.l	(a2)
.r:	movem.l	(sp)+,d2/a2
	rts

; 0x5081e (name, flags, size, count : long) : size x count bytes of 0 ; none : the fatal message 9D42 (name)
hp_calloc:
	movem.l	d2-d3/a2,-(sp)
	move.l	a0,a2
	lea	6(a2),a0
	bsr	hp_long
	move.w	4(a2),d1
	ext.l	d1
	muls.l	d1,d0
	move.l	d0,d2
	move.w	2(a2),d1
	bsr	hp_get
	move.l	d0,d3
	beq	.no
	bsr	lin
	bra	.t
.c:	clr.b	(a0)+
	subq.l	#1,d2
.t:	tst.l	d2
	bne	.c
	bra	.r
.no:	ARG	0,#$9d42
	ARG	1,(a2)
	ASK	$4b381,2
.r:	move.l	d3,d0
	movem.l	(sp)+,d2-d3/a2
	bra	hp_ret

; --- the files --------------------------------------------------------------------------------------------
; hf_find : a0 = a file's name, d0.w = a block -> Z : d6.w the file (open), d4.l the block's offset, d5.l its length, d2.b 0 : LZW,
; 1 : raw ; else d0.w = the error (2 no file, 3 no such block), closed. Destroys d0-d3/a0-a2.
hf_find:
	move.w	d0,-(sp)
	move.l	a0,a1				; hf_dir, then the name without its folder
.n1:	move.b	(a1)+,d0
	beq	.n2
	cmp.b	#'\',d0
	bne	.n1
	move.l	a1,a0
	bra	.n1
.n2:	move.l	hf_dir,a1
	lea	hf_name,a2
.n3:	move.b	(a1)+,(a2)+
	bne	.n3
	subq.l	#1,a2
	moveq	#13-1,d1
.n4:	move.b	(a0)+,(a2)+
	dbeq	d1,.n4
	clr.b	-(a2)
	clr.w	-(sp)
	pea	hf_name
	move.w	#$3d,-(sp)			; Fopen
	trap	#1
	addq.l	#8,sp
	move.w	(sp)+,d4
	move.w	d0,d6
	bpl	.o
	moveq	#2,d0
	rts
.o:	lea	hf_head,a2			; the file's size, the first block's entry (its offset : the table's end)
	moveq	#0,d0
	moveq	#8,d1
	bsr	hf_read
	bne	.e3
	RL	4(a2),d3
	and.l	#$ffffff,d3
	lsr.l	#2,d3
	subq.l	#1,d3				; the blocks
	ext.l	d4
	bmi	.e3
	cmp.l	d3,d4
	bge	.e3
	RL	(a2),d5				; (the last block : up to the file's end)
	moveq	#4,d1
	addq.l	#1,d4
	cmp.l	d3,d4
	beq	.lb
	moveq	#8,d1
.lb:	move.l	d4,d0
	lsl.l	#2,d0
	bsr	hf_read
	bne	.e3
	cmp.l	d3,d4
	beq	.lc
	RL	4(a2),d5
	and.l	#$ffffff,d5
.lc:	RL	(a2),d2
	move.l	d2,d4
	and.l	#$ffffff,d4
	sub.l	d4,d5
	rol.l	#8,d2				; its kind
	move.b	d2,d0
	and.b	#$3f,d0
	beq	.raw
	and.b	#$c0,d2
	cmp.b	#$c0,d2
	beq	.raw
	tst.b	d2
	bne	.bad
	cmp.l	#HF_BUF-4,d5			; (LZW : read in hf_buf, 3 bytes used past its end)
	bhi	.bad
	moveq	#0,d2
	moveq	#0,d0
	rts
.raw:	moveq	#1,d2
	moveq	#0,d0
	rts
.e3:	bsr	hf_close
	moveq	#3,d0
	rts
.bad:	move.l	#$1361a,d0
	bra	sc_fail
hf_close:
	move.w	d6,-(sp)
	move.w	#$3e,-(sp)			; Fclose
	trap	#1
	addq.l	#4,sp
	rts

; 0x1361a (a work buffer : not used ; the heap's flags ; the destination or 0 : allocated ; the block ; the file's name) :
; the block read -> its far pointer ; 0 : W[A51A] : 2 no file, 3 no such block, 4 no memory, 8 empty
hf_block:
	movem.l	HP_REGS,-(sp)
	move.l	a0,a4
	moveq	#0,d7				; (the result)
	lea	12(a4),a0
	bsr	hp_long
	bsr	lin
	move.w	10(a4),d0
	bsr	hf_find
	beq	.o
	WW	d0,HF_ERROR(a5)
	bra	.r
.o:	clr.w	HF_ERROR(a5)
	tst.b	d2
	bne	.raw
	clr.l	HF_RESULT(a5)
	lea	hf_buf,a2
	move.l	d4,d0
	move.l	d5,d1
	bsr	hf_read
	bne	.e3
	RL	(a2),d0
	bsr	.place
	beq	.e4
	WL	d7,HF_RESULT(a5)
	move.l	d7,d0
	bsr	lin
	move.l	a0,a1
	move.l	a2,a0
	lea	(a2,d5.l),a2
	bsr	gd_lzw
	bra	.c
.raw:	tst.l	d5
	bne	.ra
	moveq	#8,d0
	bra	.e
.ra:	move.l	d5,d0
	bsr	.place
	beq	.e4
	move.l	6(a4),d0			; (the destination given : DD34 not written)
	bne	.rb
	WL	d7,HF_RESULT(a5)
.rb:	move.l	d7,d0
	bsr	lin
	move.l	a0,a2
	move.l	d4,d0
	move.l	d5,d1
	bsr	hf_read
	beq	.c
.e3:	moveq	#3,d0
	bra	.e
.e4:	clr.l	HF_RESULT(a5)
	moveq	#4,d0
.e:	WW	d0,HF_ERROR(a5)
	moveq	#0,d7
.c:	bsr	hf_close
.r:	move.l	d7,d0
	movem.l	(sp)+,HP_REGS
	bra	hp_ret
; .place : d0.l = a size -> d7.l = the destination (seg:off) given, or allocated ; Z : none
.place:	move.l	d0,d7
	lea	6(a4),a0
	bsr	hp_long
	tst.l	d0
	bne	.pr
	move.l	d7,d0
	move.w	4(a4),d1
	bsr	hp_get
.pr:	move.l	d0,d7
	rts

; 0x577f0 (the block, the file's name) -> its size once read (a long) ; -1 : no file, no such block
hf_size:
	movem.l	HP_REGS,-(sp)
	move.l	a0,a4
	addq.l	#2,a0
	bsr	hp_long
	bsr	lin
	move.w	(a4),d0
	bsr	hf_find
	beq	.o
	WW	d0,HF_ERROR(a5)
	moveq	#-1,d0
	bra	.r
.o:	clr.w	HF_ERROR(a5)
	tst.b	d2
	bne	.c
	lea	hf_head,a2
	move.l	d4,d0
	moveq	#4,d1
	bsr	hf_read
	RL	(a2),d5
.c:	bsr	hf_close
	move.l	d5,d0
.r:	movem.l	(sp)+,HP_REGS
	bra	hp_ret

; hf_read_to : a0 = a file's name, d0.w = a block, a3 = where (outside the PC's memory), d1.l = the room there -> d0.l = its size, 0 : none
hf_read_to:
	movem.l	HP_REGS,-(sp)
	move.l	d1,d7
	bsr	hf_find
	bne	.no
	tst.b	d2
	beq	.lzw
	cmp.l	d7,d5
	bhi	.bad
	move.l	a3,a2
	move.l	d4,d0
	move.l	d5,d1
	bsr	hf_read
	bne	.bad
	move.l	d5,d7
	bra	.c
.lzw:	lea	hf_buf,a2
	move.l	d4,d0
	move.l	d5,d1
	bsr	hf_read
	bne	.bad
	RL	(a2),d0
	cmp.l	d7,d0
	bhi	.bad
	move.l	d0,d7
	move.l	a2,a0
	move.l	a3,a1
	lea	(a2,d5.l),a2
	bsr	gd_lzw
.c:	bsr	hf_close
	move.l	d7,d0
	bra	.r
.bad:	bsr	hf_close
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,HP_REGS
	rts

; hf_read : d6.w = the file, d0.l = an offset, d1.l = a length, a2 = where -> Z : all read. Destroys d0-d1/a0-a1.
hf_read:
	movem.l	d1-d2,-(sp)
	clr.w	-(sp)
	move.w	d6,-(sp)
	move.l	d0,-(sp)
	move.w	#$42,-(sp)			; Fseek
	trap	#1
	lea	10(sp),sp
	move.l	a2,-(sp)
	move.l	4(sp),-(sp)
	move.w	d6,-(sp)
	move.w	#$3f,-(sp)			; Fread
	trap	#1
	lea	12(sp),sp
	movem.l	(sp)+,d1-d2
	cmp.l	d0,d1
	rts

; --- the images (a level's record : +0 the level, +2 the count, +4 far : each one's file, +8 far : its block, +0Ch far : the
;     files' names one after the other, +10h far : the far pointers of what is loaded, +14h the next record) ---
; 0x4ff76 (mode, n, the record) : resource n, read if it is not there yet -> its far pointer, kept in the record. Mode 2 :
; the speech's file of the card (A, or R ; A without the block : R). 93D8 : the heap's flags (40h : a failure is fatal).
hp_image:
	movem.l	HP_REGS,-(sp)
	move.l	a0,a4
	tst.w	$9512(a5)
	bne	.bad
	addq.l	#4,a0
	bsr	hp_long
	bsr	lin
	move.l	a0,a1				; the record
	move.w	2(a4),d3			; n
	RL	$10(a1),d0
	move.w	d3,d1
	lsl.w	#2,d1
	add.w	d1,d0
	bsr	lin
	move.l	a0,a2				; its place in the table
	RL	(a2),d7
	tst.l	d7
	bne	.r
	RW	$93d8(a5),d0
	cmp.w	#4,d0
	bne	.go
	tst.w	HP_EMS(a5)
	bne	.go
	moveq	#$40,d0
	WW	d0,$93d8(a5)
	bra	.r
.go:	RL	4(a1),d0			; its file's name (0x4fe74)
	add.w	d3,d0
	bsr	lin
	move.b	(a0),d2
	ext.w	d2
	RL	$c(a1),d0
	bsr	lin
	bra	.kt
.k:	tst.b	(a0)+
	bne	.k
	subq.w	#1,d2
.kt:	tst.w	d2
	bgt	.k
	moveq	#0,d5				; copied into its locals (bp - 90h)
	move.w	pc_sp,d5
	sub.w	#$92,d5
	lea	(a5,d5.l),a3
	sub.l	a6,a6				; (its extension)
.cp:	move.b	(a0)+,d0
	move.b	d0,(a3)+
	beq	.cd
	cmp.b	#'.',d0
	bne	.cp
	move.l	a6,d1
	bne	.cp
	move.l	a3,a6
	bra	.cp
.cd:	move.w	(a4),d0
	cmp.w	#1,d0
	bne	.m2
	cmp.b	#$0d,$93d6(a5)			; (EGA)
	beq	.bad
.m2:	cmp.w	#2,d0
	bne	.m3
	moveq	#'A',d0
	RW	$a52c(a5),d1
	cmp.w	#2,d1
	beq	.ml
	moveq	#'R',d0
.ml:	bsr	.letter
.m3:	RL	8(a1),d0			; its block
	add.w	d3,d0
	bsr	lin
	move.b	(a0),d2
	ext.w	d2
	move.l	a5,d4				; DS (the name's segment)
	sub.l	pc_base,d4
	lsr.l	#4,d4
	bsr	.ask
	bne	.ok
	RW	HF_ERROR(a5),d0
	cmp.w	#8,d0
	bne	.er
	cmp.w	#2,(a4)
	bne	.em
	moveq	#'R',d0
	bsr	.letter
	bsr	.ask
	bne	.ok
.em:	ASK	$4d25a,0
	bra	.no
.er:	RW	$93d8(a5),d0
	btst	#6,d0
	beq	.no
	ARG	0,#$9c77
	ARG	1,d5
	ARG	2,d4
	ARG	3,d2
	RW	HF_ERROR(a5),d0
	ARG	4,d0
	ASK	$4b381,5
.no:	ARG	0,d2
	ARG	1,d5
	ARG	2,d4
	ASK	$577f0,3
	ARG	3,d0
	ARG	4,d1
	ARG	0,d5
	ARG	1,d4
	ARG	2,d2
	ASK	$4d25a,5
.ok:	moveq	#$40,d0
	WW	d0,$93d8(a5)
	WL	d7,(a2)
.r:	move.l	d7,d0
	movem.l	(sp)+,HP_REGS
	bra	hp_ret
.bad:	move.l	#$4ff76,d0
	bra	sc_fail
; .ask : 0x1361a -> d7.l = seg:off ; Z : none
.ask:	ARG	0,#0
	ARG	1,#0
	RW	$93d8(a5),d0
	and.w	#$7f,d0
	ARG	2,d0
	ARG	3,#0
	ARG	4,#0
	ARG	5,d2
	ARG	6,d5
	ARG	7,d4
	ASK	$1361a,8
	move.w	d1,d7
	swap	d7
	move.w	d0,d7
	tst.l	d7
	rts
; .letter : the extension's first letter = d0.b (a name with an extension)
.letter:
	move.l	a6,d1
	beq	.lr
	tst.b	(a6)
	beq	.lr
	move.b	d0,(a6)
.lr:	rts

; 0x5024d (n, the record) : resource n freed (0x50550) ; the sprites that had it : without images
hp_image_free:
	movem.l	HP_REGS,-(sp)
	move.l	a0,a4
	addq.l	#2,a0
	bsr	hp_long
	bsr	lin
	RL	$10(a0),d0
	move.w	(a4),d1
	lsl.w	#2,d1
	add.w	d1,d0
	ARG	0,d0
	move.l	d0,d2
	swap	d2
	ARG	1,d2
	bsr	lin
	move.l	(a0),d4				; (LE, as the sprites hold it)
	ASK	$50550,2
	tst.l	d4
	beq	.r
	tst.w	$9512(a5)
	bne	.bad
	moveq	#0,d3
.l:	bsr	hp_user
	bne	.n
	clr.l	6(a0)
.n:	addq.w	#1,d3
	cmp.w	#$80,d3
	blo	.l
.r:	movem.l	(sp)+,HP_REGS
	rts
.bad:	move.l	#$5024d,d0
	bra	sc_fail

; hp_user : d3.w = a sprite (0-7Fh, the table 93C6), d4.l = a block (LE) -> Z : it has these images ; a0 = the sprite,
; d2.l = its seg:off. Destroys d0-d1.
hp_user:
	RL	$93c6(a5),d0
	bsr	lin
	RL	(a0,d3.w*4),d2
	move.l	d2,d0
	beq	.no
	bsr	lin
	cmp.l	6(a0),d4
	rts
.no:	moveq	#1,d0
	rts

; 0x501a5 (a sprite) : its images freed in its level's record (0x4ced1) unless another sprite has them ; +6 = 0
hp_sprite_free:
	movem.l	HP_REGS,-(sp)
	bsr	hp_long
	move.l	d0,d5
	bsr	lin
	move.l	a0,a2
	move.w	$950b(a5),$ced8(a5)
	move.l	6(a2),d4
	beq	.free
	moveq	#0,d3
.l:	bsr	hp_user
	bne	.n
	cmp.l	d2,d5
	bne	.keep
.n:	addq.w	#1,d3
	cmp.w	#$80,d3
	blo	.l
.free:	move.w	$47(a2),$950b(a5)
	RL	6(a2),d0
	ARG	0,d0
	swap	d0
	ARG	1,d0
	RL	$9d2a(a5),d0
	ARG	2,d0
	swap	d0
	ARG	3,d0
	ASK	$4ced1,4
.keep:	move.w	$ced8(a5),$950b(a5)
	clr.l	6(a2)
	movem.l	(sp)+,HP_REGS
	rts

; 0x4ced1 (a block, the first record of a kind) : found in the record of the current level : freed there (0x50550)
hp_block_free:
	movem.l	HP_REGS,-(sp)
	bsr	hp_long
	WL	d0,hp_le
	move.l	hp_le,d4
	addq.l	#4,a0
	bsr	hp_long
.f:	tst.l	d0
	beq	.bad
	bsr	lin
	move.w	$950b(a5),d1
	cmp.w	(a0),d1
	beq	.in
	RL	$14(a0),d0
	bra	.f
.in:	RW	2(a0),d3			; the count
	RL	$10(a0),d2			; the table (seg:off)
	bra	.t
.l:	move.l	d2,d0
	bsr	lin
	cmp.l	(a0),d4
	bne	.n
	ARG	0,d2
	swap	d2
	ARG	1,d2
	ASK	$50550,2
	tst.w	$9512(a5)
	bne	.bad
	bra	.r
.n:	addq.w	#4,d2
	subq.w	#1,d3
.t:	tst.w	d3
	bgt	.l
.r:	movem.l	(sp)+,HP_REGS
	rts
.bad:	move.l	#$4ced1,d0
	bra	sc_fail

	section	data
hf_dir:		dc.l	hf_gamedat		; the folder of the player's files (with its '\')
hf_gamedat:	dc.b	"GAMEDAT\",0
	even
	section	bss
hp_le:		ds.l	1
hf_head:	ds.l	2
hf_name:	ds.b	80
hf_buf:		ds.b	HF_BUF
	even
	section	text

	include	"gamedat.i"			; (gd_lzw)
