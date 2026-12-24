; flight.i - flight model of Wing Commander II : 24.8 fixed-point primitives and motion of the objects, to the bit like
; the original (model : tools-py/wc/flight.py ; docs/analysis.md "Flight model"). Checked against the Python model by
; build/tests/VOLT.PRG (scripts/flight68_test.sh). The primitives are Wing Commander 030's (same code and same tables in
; the two games) ; the functions of the objects follow WC2.EXE.
;
; Flight state : 64 KB block pointed to by a5, at the same addresses as the data segment of WC2.EXE (DGROUP), but in
; 68000 order (big-endian words and longs : tools-py/wc/state68.py). Tables read from the player's WC2.EXE. No
; instruction missing from the 68060 (64-bit mulu.l / divu.l), except in the fast paths of flight_fmul / flight_fdiv,
; taken only if flight_fast (set by the program on 68030 / 68040 ; same result to the bit).
;
; Conventions : arguments and result in d0 / d1 (vectors : a0, a1 ; output a2) ; d2-d6 destroyed unless stated ;
; a5 = state.

; Sounds (sounds.i) : the program calls them if FLIGHT_SOUNDS is defined before this file.
FLIGHT_PLAY	macro				; record, at the centre
	ifd	FLIGHT_SOUNDS
	movem.l	d0-d4,-(sp)
	move.w	#\1,d0
	moveq	#$7f,d1
	moveq	#$40,d2
	moveq	#1,d3
	moveq	#1,d4
	bsr	snd_play
	movem.l	(sp)+,d0-d4
	endc
	endm
FLIGHT_STOP	macro				; d0.l = handle, d1.w = id
	ifd	FLIGHT_SOUNDS
	bsr	snd_stop
	endc
	endm

T_COS		equ	$0BD4		; 91 words : cos 0..90 degrees (256 = 1)
T_LINKS		equ	$0E96		; bytes : left / right children of the nodes (2 per node)
T_KEYS		equ	$0F4A		; words : keys of the nodes
T_KEY0		equ	$0FA2		; key of the starting node
T_FACTORS	equ	$0FFE		; words : factors (8.8) of the nodes
T_FACTOR0	equ	$10B0		; factor when A = 0
E_RANDOM	equ	$0B12		; long : state of the shift register (high, low)

; d0 = a, d1 = b (24.8) -> d0 = (|a| x |b|) >> 8 (32 bits kept), sign put back (0x10442).
flight_fmul:
	tst.b	flight_fast
	bne	flight_fmul_r
	move.l	d0,d4
	eor.l	d1,d4			; bit 31 : different signs
	tst.l	d0
	bpl.s	.a
	neg.l	d0
.a:	tst.l	d1
	bpl.s	.b
	neg.l	d1
.b:	move.w	d0,d2
	mulu.w	d1,d2			; al x bl
	move.l	d0,d3
	swap	d3
	move.w	d3,d5			; ah
	mulu.w	d1,d3			; ah x bl
	swap	d1
	mulu.w	d1,d5			; ah x bh
	mulu.w	d0,d1			; al x bh
	add.l	d1,d3			; middle terms (carry : bit 48)
	bcc.s	.c
	add.l	#$10000,d5
.c:	move.l	d3,d6
	swap	d6
	clr.w	d6			; middle << 16 (low)
	swap	d3
	and.l	#$ffff,d3		; middle >> 16 (high)
	add.l	d6,d2
	addx.l	d3,d5			; 64-bit product = d5:d2
	lsr.l	#8,d2
	swap	d5
	clr.w	d5
	lsl.l	#8,d5			; (d5:d2) >> 8, low 32 bits
	or.l	d5,d2
	move.l	d2,d0
	tst.l	d4
	bpl.s	.s
	neg.l	d0
.s:	rts

; d0 = a, d1 = b -> d0 = (|a| x 256) / |b|, sign put back (0x103b4 : long division of the original,
; leading zeros skipped, 32 turns then 8, the remainder kept on 32 bits).
flight_fdiv:
	tst.b	flight_fast
	bne	flight_fdiv_r
flight_fdiv_l:
	move.l	d0,d4
	eor.l	d1,d4
	tst.l	d0
	bpl.s	.a
	neg.l	d0
.a:	tst.l	d1
	bpl.s	.b
	neg.l	d1
.b:	moveq	#0,d2			; remainder
	moveq	#32,d3
.zero:	lsl.l	#1,d0
	bcs.s	.turn
	subq.w	#1,d3
	bne.s	.zero
	moveq	#0,d0			; a = 0
	bra.s	.s
.turn:	roxl.l	#1,d2			; remainder = remainder << 1 | bit shifted out
	cmp.l	d1,d2
	bcs.s	.t1
	sub.l	d1,d2
	or.b	#1,d0
.t1:	subq.w	#1,d3
	beq.s	.huit
	lsl.l	#1,d0
	bra.s	.turn
.huit:	moveq	#8-1,d3
.h:	lsl.l	#1,d0
	lsl.l	#1,d2
	cmp.l	d1,d2
	bcs.s	.h1
	sub.l	d1,d2
	or.b	#1,d0
.h1:	dbra	d3,.h
.s:	tst.l	d4
	bpl.s	.f
	neg.l	d0
.f:	rts

; flight_fmul by 64-bit muls.l (68030 / 68040) : product d5:d0, bits 8 to 39.
flight_fmul_r:
	muls.l	d1,d5:d0		; (signed 64-bit product : FM_SUM, ia.i)
	bpl.s	.p
	add.l	#255,d0
	bcc.s	.p
	addq.l	#1,d5
.p:	move.b	d5,d0
	ror.l	#8,d0
	rts

; flight_fdiv by 64-bit divs.l (68030 / 68040) : (a << 8) / b truncated towards zero = sign x
; (|a| << 8) / |b| of the original ; b zero or quotient beyond 32 signed bits : the division of
; the original (flight_fdiv_l), with the original arguments.
flight_fdiv_r:
	tst.l	d1
	beq	flight_fdiv_l
	movem.l	d0-d1,-(sp)
	move.l	d0,d3			; 64-bit dividend d3:d0 = a << 8 (sign extended)
	moveq	#24,d4
	asr.l	d4,d3
	lsl.l	#8,d0
	divs.l	d1,d3:d0
	bvs.s	.v
	addq.l	#8,sp
	rts
.v:	movem.l	(sp)+,d0-d1
	bra	flight_fdiv_l

; d0 = A, d1 = B (unsigned) -> d0.w = factor (8.8) such that hyp(A, B) ~ A x f >> 8 (0x106ee) :
; ratio B / A in 8.8 (16-bit division), then the closest of the keys of the tree.
flight_factor:
	moveq	#8,d2			; cl
	move.l	d0,d3
	clr.w	d3
	tst.l	d3
	beq.s	.a16
.r1:	bfffo	d0{0:32},d3		; A >= 2^16 : A and B are shifted while A >= 2^16 (by 16 -
	sub.w	#16,d3			;  leading zeros of A, at once)
	neg.w	d3
	lsr.l	d3,d0
	lsr.l	d3,d1
.r2:	bfffo	d1{0:32},d3		; then while B >= 2^16
	sub.w	#16,d3
	bge.s	.rcl
	neg.w	d3
	lsr.l	d3,d0
	lsr.l	d3,d1
.rcl:	lsr.l	d2,d0
	bra.s	.div
.a16:	tst.l	d0
	beq	flight_factor_f0
	move.l	d1,d3
	clr.w	d3
	tst.l	d3
	bne.s	.r2			; B >= 2^16
	bfffo	d1{16:16},d3		; B << 1 while its bit 15 is zero, at most 8 times (d2 = 8) :
	sub.w	#16,d3			; d3 = leading zeros of B.w (16 if zero), bounded to 8
	cmp.w	d2,d3
	bls.s	.n1
	move.w	d2,d3
.n1:	lsl.w	d3,d1
	sub.w	d3,d2
	bra.s	.rcl
.div:	tst.l	d0
	beq	flight_factor_f0
	and.l	#$ffff,d1
	divu.w	d0,d1			; q = B / A (A < 2^16, B < 2^16)
	tst.b	fac_ready		; (table of the 65 536 quotients : flight_factors_ready)
	beq.s	fac_tree
	moveq	#0,d0
	move.w	d1,d0
	move.w	(fac_table,d0.l*2),d0
	rts
; d1.w = q -> d0.l = factor of the closest node (tree of the original). Destroys d2-d6.
fac_tree:
	moveq	#$2a,d5			; best node
	move.w	T_KEY0(a5),d3
	move.w	d1,d6
	sub.w	d3,d6			; d = q - key
	cmp.w	d3,d1
	bcc.s	.d1
	neg.w	d6
	move.b	T_LINKS+$54(a5),d0	; left child
	bra.s	.d2
.d1:	move.b	T_LINKS+$55(a5),d0	; right child
.d2:	move.w	d6,d4			; best gap
.tree:	cmp.b	#$ff,d0
	beq.s	.over
	and.w	#$ff,d0
	move.w	d0,d2
	add.w	d2,d2
	move.w	T_KEYS(a5,d2.w),d3
	move.w	d1,d6
	sub.w	d3,d6
	cmp.w	d3,d1
	bcc.s	.a1
	neg.w	d6
	move.b	T_LINKS(a5,d2.w),d3
	bra.s	.a2
.a1:	move.b	T_LINKS+1(a5,d2.w),d3
.a2:	cmp.w	d4,d6
	bcc.s	.a3
	move.w	d6,d4
	move.w	d0,d5
.a3:	move.b	d3,d0
	bra.s	.tree
.over:	add.w	d5,d5
	moveq	#0,d0
	move.w	T_FACTORS(a5,d5.w),d0
	rts

; Table of the factors for the 65 536 quotients (fac_tree of each), once at the launch (tables
; of the tree in a5) : flight_factor then only does a read. Same result by construction.
flight_factors_ready:
	movem.l	d0-d7/a0,-(sp)
	lea	fac_table,a0
	moveq	#0,d7			; (fac_tree destroys d2-d6)
.q:	move.w	d7,d1
	move.l	a0,-(sp)
	bsr	fac_tree
	move.l	(sp)+,a0
	move.w	d0,(a0)+
	addq.l	#1,d7
	cmp.l	#$10000,d7
	blo.s	.q
	st	fac_ready
	movem.l	(sp)+,d0-d7/a0
	rts
flight_factor_f0:
	moveq	#0,d0
	move.w	T_FACTOR0(a5),d0
	rts

; d0 (32 bits unsigned) x d1.w (unsigned) >> 8 -> d0 (low 32 bits). Destroys d2, d3.
mul32x16_8:
	move.w	d0,d2
	mulu.w	d1,d2			; low
	swap	d0
	mulu.w	d1,d0			; high
	lsr.l	#8,d2
	lsl.l	#8,d0
	add.l	d2,d0
	rts

; a0 -> vector (3 longs) ; d0 = approximate length (0x107bd) : successive hypotenuses
; from the largest component (x max : z then y ; y max : x then z ; z max : x then y).
flight_length:
	tst.b	fac_ready		; (table of the factors : flight_length_r, which keeps more
	bne	flight_length_r		;  registers than this one)
	movem.l	d7/a1,-(sp)
	move.l	(a0),d0
	bpl.s	.x
	neg.l	d0
.x:	move.l	4(a0),d1
	bpl.s	.y
	neg.l	d1
.y:	move.l	8(a0),d2
	bpl.s	.z
	neg.l	d2
.z:	cmp.l	d1,d0			; x > y ?
	bls.s	.yx
	cmp.l	d0,d2			; z > x ?
	bls.s	.xz
	exg	d0,d2			; (z, x, y)
	exg	d1,d2
	bra.s	.order
.xz:	exg	d1,d2			; (x, z, y)
	bra.s	.order
.yx:	cmp.l	d1,d2			; z > y ?
	bls.s	.yxz
	exg	d0,d2			; (z, x, y)
	exg	d1,d2
	bra.s	.order
.yxz:	exg	d0,d1			; (y, x, z)
.order:	move.l	d2,-(sp)		; b2
	move.l	d0,d7			; m
	bsr	flight_factor		; factor(m, b1)
	move.w	d0,d1
	move.l	d7,d0
	bsr	mul32x16_8		; h
	move.l	d0,d7
	move.l	(sp)+,d1
	bsr	flight_factor		; factor(h, b2)
	move.w	d0,d1
	move.l	d7,d0
	bsr	mul32x16_8
	movem.l	(sp)+,d7/a1
	rts

; flight_length with the table of the factors (fac_ready) : same computation, without saving registers
; or calling mul32x16_8 (memory : each bus word counts on the real 030). Keeps d4-d7/a0-a1 ;
; d0-d3 destroyed. (m_long, m_norm.)
MUL16_8	macro				; d0 x d1.w >> 8 -> d0 (like mul32x16_8) ; destroys d2
	move.w	d0,d2
	mulu.w	d1,d2
	swap	d0
	mulu.w	d1,d0
	lsr.l	#8,d2
	lsl.l	#8,d0
	add.l	d2,d0
	endm
; flight_factor in place, table of the factors ready (fac_ready) : d0 = A, d1 = B -> d0.l = factor ;
; destroys d1-d3 (same steps as flight_factor).
FACTOR_R	macro
	moveq	#8,d2
	move.l	d0,d3
	clr.w	d3
	tst.l	d3
	beq.s	.a\@
	bfffo	d0{0:32},d3
	sub.w	#16,d3
	neg.w	d3
	lsr.l	d3,d0
	lsr.l	d3,d1
.b\@:	bfffo	d1{0:32},d3
	sub.w	#16,d3
	bge.s	.c\@
	neg.w	d3
	lsr.l	d3,d0
	lsr.l	d3,d1
.c\@:	lsr.l	d2,d0
	bra.s	.d\@
.a\@:	tst.l	d0
	beq.s	.z\@
	move.l	d1,d3
	clr.w	d3
	tst.l	d3
	bne.s	.b\@
	bfffo	d1{16:16},d3
	sub.w	#16,d3
	cmp.w	d2,d3
	bls.s	.n\@
	move.w	d2,d3
.n\@:	lsl.w	d3,d1
	sub.w	d3,d2
	bra.s	.c\@
.d\@:	tst.l	d0
	beq.s	.z\@
	and.l	#$ffff,d1
	divu.w	d0,d1
	moveq	#0,d0
	move.w	d1,d0
	move.w	(fac_table,d0.l*2),d0
	bra.s	.x\@
.z\@:	moveq	#0,d0
	move.w	T_FACTOR0(a5),d0
.x\@:
	endm
flight_length_r:
	ifd	LEN_STATS		; (test : calls at $3e0, same vector as one of the 8 previous at $3e4)
	movem.l	d0-d2/a1-a2,-(sp)
	addq.l	#1,$3e0.w
	lea	ls_ring,a1
	moveq	#8-1,d2
.ls:	move.l	(a0),d0
	cmp.l	(a1),d0
	bne.s	.ln
	move.l	4(a0),d0
	cmp.l	4(a1),d0
	bne.s	.ln
	move.l	8(a0),d0
	cmp.l	8(a1),d0
	bne.s	.ln
	addq.l	#1,$3e4.w
	bra.s	.lz
.ln:	lea	12(a1),a1
	dbra	d2,.ls
	move.w	ls_k,d0
	addq.w	#1,d0
	and.w	#7,d0
	move.w	d0,ls_k
	mulu	#12,d0
	lea	ls_ring,a1
	add.l	d0,a1
	move.l	(a0),(a1)+
	move.l	4(a0),(a1)+
	move.l	8(a0),(a1)
.lz:	movem.l	(sp)+,d0-d2/a1-a2
	section	bss
ls_ring:	ds.l	3*8
ls_k:		ds.w	1
	section	text
	endc
	move.l	a1,-(sp)
	move.l	(a0),d0
	bpl.s	.rx
	neg.l	d0
.rx:	move.l	4(a0),d1
	bpl.s	.ry
	neg.l	d1
.ry:	move.l	8(a0),d2
	bpl.s	.rz
	neg.l	d2
.rz:	cmp.l	d1,d0			; x > y ?
	bls.s	.yx
	cmp.l	d0,d2			; z > x ?
	bls.s	.xz
	exg	d0,d2			; (z, x, y)
	exg	d1,d2
	bra.s	.order
.xz:	exg	d1,d2			; (x, z, y)
	bra.s	.order
.yx:	cmp.l	d1,d2			; z > y ?
	bls.s	.yxz
	exg	d0,d2			; (z, x, y)
	exg	d1,d2
	bra.s	.order
.yxz:	exg	d0,d1			; (y, x, z)
.order:	move.l	a0,-(sp)
	move.l	d2,a0			; b2
	move.l	d0,a1			; m
	bsr.s	.fac			; factor(m, b1)
	move.w	d0,d1
	move.l	a1,d0
	MUL16_8				; h
	move.l	d0,a1
	move.l	a0,d1
	bsr.s	.fac			; factor(h, b2)
	move.w	d0,d1
	move.l	a1,d0
	MUL16_8
	move.l	(sp)+,a0
	move.l	(sp)+,a1
	rts
.fac:	FACTOR_R			; (once : the routine in less than the 256 bytes of the instruction cache)
	rts

; a0, a1 -> vectors ; d0 = sum of the fmul of the components (0xdff2). Destroys d1-d7.
flight_dot:
	move.l	(a0),d0
	move.l	(a1),d1
	bsr	flight_fmul
	move.l	d0,d7
	move.l	4(a0),d0
	move.l	4(a1),d1
	bsr	flight_fmul
	add.l	d0,d7
	move.l	8(a0),d0
	move.l	8(a1),d1
	bsr	flight_fmul
	add.l	d7,d0
	rts

; a0 = a, a1 = b, a2 = output (may be a or b) : a x b (0xe08d). Destroys d0-d7.
flight_cross:
	move.l	4(a0),d0		; x = a.y b.z - a.z b.y
	move.l	8(a1),d1
	bsr	flight_fmul
	move.l	d0,d7
	move.l	8(a0),d0
	move.l	4(a1),d1
	bsr	flight_fmul
	sub.l	d0,d7
	move.l	d7,-(sp)
	move.l	8(a0),d0		; y = a.z b.x - a.x b.z
	move.l	(a1),d1
	bsr	flight_fmul
	move.l	d0,d7
	move.l	(a0),d0
	move.l	8(a1),d1
	bsr	flight_fmul
	sub.l	d0,d7
	move.l	d7,-(sp)
	move.l	(a0),d0			; z = a.x b.y - a.y b.x
	move.l	4(a1),d1
	bsr	flight_fmul
	move.l	d0,d7
	move.l	4(a0),d0
	move.l	(a1),d1
	bsr	flight_fmul
	sub.l	d0,d7
	move.l	d7,8(a2)
	move.l	(sp)+,4(a2)
	move.l	(sp)+,(a2)
	rts

; a0 -> vector normalised in place (length 256, 0xe14e) ; d0 = 0 if zero (unchanged), 1
; else. Destroys d1-d7.
flight_normalise:
	bsr	flight_length
	tst.l	d0
	beq.s	.nul
	move.l	d0,d7
	moveq	#3-1,d6
	move.l	a0,-(sp)
.c:	move.l	(a0),d0
	move.l	d7,d1
	move.l	d6,-(sp)
	bsr	flight_fdiv
	move.l	(sp)+,d6
	move.l	d0,(a0)+
	dbra	d6,.c
	move.l	(sp)+,a0
	moveq	#1,d0
.nul:	rts

; d0.w = n (unsigned) -> d0.w = number from 0 to n (0x1014c : shift register, E_RANDOM).
flight_random:
	and.l	#$ffff,d0
	beq.s	.f
	moveq	#0,d1			; bits of n
	move.w	d0,d2
.nb:	addq.w	#1,d1
	lsr.w	#1,d2
	bne.s	.nb
	moveq	#-1,d3
	lsl.l	d1,d3
	not.l	d3			; mask
	move.l	E_RANDOM(a5),d4
.shot:	move.w	d1,d2
	subq.w	#1,d2
.dec:	lsl.l	#1,d4
	bcc.s	.d1
	eor.w	#$b400,d4
.d1:	dbra	d2,.dec
	move.l	d4,d2
	swap	d2
	and.l	d3,d2
	cmp.w	d0,d2
	bhi.s	.shot
	move.l	d4,E_RANDOM(a5)
	move.l	d2,d0
.f:	rts

; d0.w = angle (degrees, -360..359) -> d0.w = cosine (256 = 1) (0x1050d) ; flight_sin : sine (0x104b1).
flight_cos:
	ext.l	d0
	bpl.s	.p
	add.w	#360,d0
.p:	cmp.w	#90,d0
	bge.s	.q2
	bra.s	flight_table
.q2:	cmp.w	#180,d0
	bge.s	.q3
	neg.w	d0
	add.w	#180,d0
	bra.s	flight_table_neg
.q3:	cmp.w	#270,d0
	bge.s	.q4
	sub.w	#180,d0
	bra.s	flight_table_neg
.q4:	neg.w	d0
	add.w	#360,d0
	bra.s	flight_table
flight_sin:
	ext.l	d0
	bpl.s	.p
	add.w	#360,d0
.p:	cmp.w	#90,d0
	bge.s	.q2
	neg.w	d0
	add.w	#90,d0
	bra.s	flight_table
.q2:	cmp.w	#180,d0
	bge.s	.q3
	sub.w	#90,d0
	bra.s	flight_table
.q3:	cmp.w	#270,d0
	bge.s	.q4
	neg.w	d0
	add.w	#270,d0
	bra.s	flight_table_neg
.q4:	sub.w	#270,d0
flight_table_neg:
	add.w	d0,d0
	move.w	T_COS(a5,d0.w),d0
	neg.w	d0
	ext.l	d0
	rts
flight_table:
	add.w	d0,d0
	move.w	T_COS(a5,d0.w),d0
	ext.l	d0
	rts

; --- one object : rotations, movement, actuator, set point, afterburner ---------------------------
; Arrays at the original's addresses : 70 objects, or the 10 ships only (*).
O_POS		equ	$56FE		; vectors (3 longs)
O_SPEED		equ	$5A46
O_RIGHT		equ	$4D26
O_TOP		equ	$506E
O_FRONT		equ	$53B6
O_TYPE		equ	$64AA		; words
O_PITCH		equ	$60D6
O_YAW		equ	$6162
O_ROLL		equ	$61EE
O_W641E		equ	$641E		; $33 : no afterburner
O_SPIN		equ	$5D8E
O_STATE		equ	$6752		; (*) 1 afterburner, 3 stop, 5 drift, 6 braking, 8 spin, -1 normal
O_TIMER		equ	$670C		; (*)
O_SIDE		equ	$672A		; (*)
O_FLAGS		equ	$7044		; (*)
O_VMAX		equ	$7030		; (*)
O_HELD		equ	$6FFE		; (*) 1 : speed not driven
O_SKILL		equ	$6E6E		; (*) skill of the pilot
O_AIMED_P	equ	$661C		; (*) remaining angles of the AI
O_AIMED_Y	equ	$6630
O_AIMED_R	equ	$6644
O_SETPOINT	equ	$5FBE		; longs
O_FUEL		equ	$677A		; (*)
O_CLASS		equ	$4B3C		; bytes
O_DRAW		equ	$67A2		; (*) drawing of the engines : 0, 2, 3
CLASSES		equ	$14BC		; records of the classes, 0xF3 bytes
CLASS_SIZE	equ	$F3
C_SPEED		equ	$2A
C_ACC		equ	$32		; (long)
C_YAW		equ	$36
C_PITCH		equ	$38
C_ROLL		equ	$3A
G_ACC		equ	$469A		; speed step of the player (vector)
G_SERIES	equ	$AE00
G_MISSION	equ	$ADA0
G_LEVEL		equ	$C52C
T_DIFFICULTY	equ	$4338		; 8 bytes per series, a word per mission

; d0.w = object -> vo_i, and pointers vo_pos, vo_speed, vo_right, vo_top, vo_front ; a4 = record
; of the class. Destroys d0, d1.
flight_object:
	move.w	d0,vo_i
	move.w	d0,d1
	mulu.w	#12,d1
	lea	O_POS(a5,d1.l),a4
	move.l	a4,vo_pos
	lea	O_SPEED(a5,d1.l),a4
	move.l	a4,vo_speed
	lea	O_RIGHT(a5,d1.l),a4
	move.l	a4,vo_right
	lea	O_TOP(a5,d1.l),a4
	move.l	a4,vo_top
	lea	O_FRONT(a5,d1.l),a4
	move.l	a4,vo_front
	move.b	O_CLASS(a5,d0.w),d0	; a4 = record of the class (signed byte)
	ext.w	d0
	muls.w	#CLASS_SIZE,d0
	lea	CLASSES(a5,d0.l),a4
	rts

; Index of the current object : word (x 2) or long (x 4) in \1.
IW	macro
	move.w	vo_i,\1
	add.w	\1,\1
	endm
IL	macro
	move.w	vo_i,\1
	add.w	\1,\1
	add.w	\1,\1
	endm

; d0.w = angle, a0 = vector a, a1 = vector b, d1.w = 0 (pitch, roll) or 1 (yaw) :
; a, b turned (0xe240 / 0xe3c9 / 0xe552). Destroys d0-d7.
flight_rotate:
	move.w	d1,vt_yaw
	move.w	d0,-(sp)
	bsr	flight_cos
	move.l	d0,vt_c
	move.w	(sp)+,d0
	bsr	flight_sin
	move.l	d0,vt_s
	moveq	#0,d7			; (component ; flight_fmul keeps d7)
.k:	move.l	(a0,d7.w),d0		; a.c
	move.l	vt_c,d1
	bsr	flight_fmul
	move.l	d0,vt_ac
	move.l	(a1,d7.w),d0		; b.s
	move.l	vt_s,d1
	bsr	flight_fmul
	move.l	d0,vt_bs
	move.l	(a1,d7.w),d0		; b.c
	move.l	vt_c,d1
	bsr	flight_fmul
	move.l	d0,vt_bc
	move.l	(a0,d7.w),d0		; a.s
	move.l	vt_s,d1
	bsr	flight_fmul
	tst.w	vt_yaw
	bne.s	.yaw
	move.l	vt_ac,d1		; a = a.c - b.s ; b = a.s + b.c
	sub.l	vt_bs,d1
	add.l	vt_bc,d0
	bra.s	.written
.yaw:	move.l	vt_bc,d2		; a = a.c + b.s ; b = b.c - a.s
	sub.l	d0,d2
	move.l	vt_ac,d1
	add.l	vt_bs,d1
	move.l	d2,d0
.written:	move.l	d1,(a0,d7.w)
	move.l	d0,(a1,d7.w)
	addq.w	#4,d7
	cmp.w	#12,d7
	bne	.k
	rts

; Axes of the current object re-orthonormalised (0xe836). Destroys d0-d7, a0-a2.
flight_reorthonormalise:
	move.l	vo_top,a0		; right = top x front
	move.l	vo_front,a1
	move.l	vo_right,a2
	bsr	flight_cross
	move.l	vo_front,a0		; top = front x right
	move.l	vo_right,a1
	move.l	vo_top,a2
	bsr	flight_cross
	move.l	vo_right,a0
	bsr	flight_normalise
	move.l	vo_top,a0
	bsr	flight_normalise
	move.l	vo_front,a0
	bra	flight_normalise

; d0.w = object : pitch, yaw, roll rotations applied if not zero, each brought from
; 1 towards 0 (0x49606).
flight_rotations:
	bsr	flight_object
	lea	rot_axes(pc),a3
.axis:	moveq	#0,d2
	move.w	(a3)+,d2		; array of the speed
	beq.s	.over
	IW	d3
	add.w	d3,d2			; (address >= 0x8000 : long index)
	move.w	(a5,d2.l),d0
	beq.s	.next
	move.l	d2,-(sp)
	move.w	(a3)+,d3
	move.l	(a3)+,a0
	move.l	(a0),a0			; vector a
	move.l	(a3)+,a1
	move.l	(a1),a1			; vector b
	move.w	d3,d1
	move.l	a3,-(sp)
	bsr	flight_rotate
	bsr	flight_reorthonormalise
	move.l	(sp)+,a3
	move.l	(sp)+,d2
	move.w	(a5,d2.l),d0		; brought from 1 towards 0
	bpl.s	.pos
	addq.w	#1,d0
	bra.s	.scr
.pos:	subq.w	#1,d0
.scr:	move.w	d0,(a5,d2.l)
	bra.s	.axis
.next:	lea	10(a3),a3
	bra.s	.axis
.over:	rts
rot_axes:
	dc.w	O_PITCH,0
	dc.l	vo_top,vo_front
	dc.w	O_YAW,1
	dc.l	vo_right,vo_front
	dc.w	O_ROLL,0
	dc.l	vo_right,vo_top
	dc.w	0

; d0.w = maximum -> d0.w = strength of the enemies in percent, between 80 and the maximum (0x2bb5b). Destroys d1, d2.
flight_percent:
	move.w	G_SERIES(a5),d1
	lsl.w	#3,d1
	add.w	G_MISSION(a5),d1
	add.w	G_MISSION(a5),d1
	move.w	T_DIFFICULTY(a5,d1.w),d1
	move.w	G_LEVEL(a5),d2
	muls.w	d2,d1
	ext.l	d1			; (product kept on 16 bits)
	divs.w	#5,d1
	cmp.w	#80,d1			; (0 -> 1 and the maximum of 200 of the original : inside these bounds)
	bge.s	.a
	moveq	#80,d1
.a:	cmp.w	d0,d1
	bge.s	.f
	move.w	d1,d0
.f:	rts

; Current object : Z = 0 if the difficulty applies (fighter, type 12, of another side than the player's) ; d1 destroyed.
flight_scaled:
	IW	d1
	cmp.w	#12,O_TYPE(a5,d1.w)
	bne.s	.n
	move.w	O_SIDE(a5,d1.w),d1
	cmp.w	O_SIDE(a5),d1
	rts
.n:	cmp.w	d1,d1			; Z = 1
	rts

; Current object : Z = 1 if the pilot is an ace (skill 5, side 1 : a third more) ; d1 destroyed.
flight_ace:
	IW	d1
	cmp.w	#5,O_SKILL(a5,d1.w)
	bne.s	.f
	cmp.w	#1,O_SIDE(a5,d1.w)
.f:	rts

; Current object : d0.w = maximum speed (0xd778). Destroys d1-d3.
flight_speed_max:
	move.w	C_SPEED(a4),d3
	bsr	flight_scaled
	beq.s	.a
	move.w	#150,d0
	bsr	flight_percent
	muls.w	d0,d3
	ext.l	d3			; (16 bits)
	divs.w	#100,d3
.a:	bsr	flight_ace
	bne.s	.f
	move.w	d3,d1
	ext.l	d1
	divs.w	#3,d1
	add.w	d1,d3
.f:	move.w	d3,d0
	rts

; Current object : d0 = acceleration (0xd8cd). Destroys d1-d6.
flight_acceleration:
	move.l	C_ACC(a4),d0
	bsr	flight_scaled
	beq.s	.a
	move.l	d0,-(sp)
	move.w	#150,d0
	bsr	flight_percent
	moveq	#0,d1
	move.w	d0,d1
	lsl.l	#8,d1
	move.l	(sp)+,d0
	bsr	flight_fmul
	move.l	#$6400,d1
	bsr	flight_fdiv
.a:	bsr	flight_ace
	bne.s	.f
	move.l	d0,d1
	divs.l	#3,d1
	add.l	d1,d0
.f:	rts

; d0 = delta : set point += delta, bounded by the maximum speed << 8 then by 0 (0x2c7f5).
flight_setpoint:
	IL	d1
	add.l	O_SETPOINT(a5,d1.w),d0
	IW	d2
	move.w	O_VMAX(a5,d2.w),d2
	ext.l	d2
	lsl.l	#8,d2
	cmp.l	d2,d0
	ble.s	.m
	move.l	d2,d0
.m:	tst.l	d0
	bpl.s	.p
	moveq	#0,d0
.p:	move.l	d0,O_SETPOINT(a5,d1.w)
	rts

; d0 = wanted speed : set point towards it by at most the acceleration (x 2 if flag 1) (0x2c87a).
flight_setpoint_to:
	IL	d1
	sub.l	O_SETPOINT(a5,d1.w),d0	; d
	move.l	d0,-(sp)
	bsr	flight_acceleration	; a
	IW	d1
	btst	#0,O_FLAGS+1(a5,d1.w)
	beq.s	.d
	add.l	d0,d0
.d:	move.l	(sp)+,d1
	move.w	d1,d2			; |low word of d|, 16 bits
	bpl.s	.abs
	neg.w	d2
.abs:	ext.l	d2
	cmp.l	d0,d2
	ble.s	.ok
	move.l	d0,d2			; d = fmul(sign(d), a)
	moveq	#0,d0
	tst.l	d1
	beq.s	.sg
	move.l	#256,d0
	tst.l	d1
	bpl.s	.sg
	neg.l	d0
.sg:	move.l	d2,d1
	bsr	flight_fmul
	move.l	d0,d1
.ok:	move.l	d1,d0
	bra	flight_setpoint

; d0.w = state s : 0x40d6e (state < 7 or < s -> s ; 8 with flag 1 -> -1).
flight_state:
	IW	d1
	move.w	O_STATE(a5,d1.w),d2
	cmp.w	#7,d2
	blt.s	.e
	cmp.w	d0,d2
	bge.s	.v
.e:	move.w	d0,O_STATE(a5,d1.w)
.v:	cmp.w	#8,O_STATE(a5,d1.w)
	bne.s	.f
	btst	#0,O_FLAGS+1(a5,d1.w)
	beq.s	.f
	move.w	#-1,O_STATE(a5,d1.w)
.f:	rts

; d0.w = object, d1.w = n : afterburner (0x2f945) : word 641E other than $33 and |speed| < 5 x maximum speed : state 1 and
; timer n (0 if the state is not 1).
flight_afterburner:
	move.w	d1,-(sp)
	bsr	flight_object
	move.w	(sp)+,d1
	IW	d2
	cmp.w	#$33,O_W641E(a5,d2.w)
	beq.s	.f
	move.w	d1,-(sp)
	move.l	vo_speed,a0
	bsr	flight_length
	move.l	d0,d7			; |speed|
	bsr	flight_speed_max
	ext.l	d0
	lsl.l	#8,d0
	move.l	d0,d1
	add.l	d0,d0
	add.l	d0,d0
	add.l	d1,d0			; 5 x (v << 8)
	move.w	(sp)+,d3
	cmp.l	d0,d7
	bge.s	.f
	moveq	#1,d0
	bsr	flight_state
	IW	d2
	cmp.w	#1,O_STATE(a5,d2.w)
	beq.s	.m
	moveq	#0,d3
.m:	move.w	d3,O_TIMER(a5,d2.w)
.f:	rts

; d0.w = object : speed then position (0x49691) : states 5 (drift) and 6 (braking) ; ships (type >= 11, state < 5,
; 6FFE != 1) : aimed speed (afterburner, state 3, set point), bounded speed step ; every object : position += speed.
flight_motion:
	bsr	flight_object
	IW	d0
	cmp.w	#11,O_TYPE(a5,d0.w)
	blt	.pos
	move.w	O_STATE(a5,d0.w),d1
	cmp.w	#5,d1
	bne.s	.e6
	move.w	vo_i,d1			; state 5 : drift, end 1 time in 10
	clr.b	O_DRAW(a5,d1.w)
	moveq	#100,d0
	bsr	flight_random
	cmp.w	#10,d0
	bge	.pos
	bra.s	.normal
.e6:	cmp.w	#6,d1
	bne.s	.ship
	moveq	#0,d0			; state 6 : braking
	bsr	flight_setpoint_to
	move.l	vo_speed,a0
	bsr	flight_normalise
	IL	d1
	move.l	O_SETPOINT(a5,d1.w),vm_k
	move.l	vo_speed,a0
	moveq	#3-1,d7
.f6:	move.l	(a0),d0
	move.l	vm_k,d1
	bsr	flight_fmul
	move.l	d0,(a0)+
	dbra	d7,.f6
	tst.l	vm_k
	bne	.pos
.normal:
	moveq	#-1,d0
	bsr	flight_state
.ship:	IW	d0			; ship in flight ?
	move.w	O_STATE(a5,d0.w),d1
	cmp.w	#5,d1
	bge	.pos
	cmp.w	#1,O_HELD(a5,d0.w)
	beq	.pos
	clr.l	vm_acc
	clr.l	vm_acc+4
	clr.l	vm_acc+8
	cmp.w	#1,d1			; states 1 (afterburner), 3
	beq.s	.e13
	cmp.w	#3,d1
	bne	.cons
.e13:	subq.w	#1,O_TIMER(a5,d0.w)
	bne.s	.e13b
	move.w	#-1,O_STATE(a5,d0.w)
	cmp.w	#1,d1			; end of the player's afterburner : its sound stopped (0x8577)
	bne.s	.cons
	tst.w	vo_i
	bne.s	.cons
	movem.l	d0-d1,-(sp)
	move.l	$c41a(a5),d0		; (G_SOUND_AB, sounds.i)
	moveq	#0,d1
	FLIGHT_STOP
	movem.l	(sp)+,d0-d1
	clr.l	$c41a(a5)
	bra.s	.cons
.e13b:	IL	d2
	cmp.w	#1,d1
	bne.s	.e3
	move.w	C_SPEED(a4),d1		; aim = front x ((v x 2 + 40) << 8)
	add.w	d1,d1
	add.w	#40,d1
	ext.l	d1
	lsl.l	#8,d1
	sub.l	#200,O_FUEL(a5,d2.w)
	move.w	vo_i,d3
	move.b	#3,O_DRAW(a5,d3.w)
	bra.s	.aim
.e3:	sub.l	#140,O_FUEL(a5,d2.w)
	clr.l	vm_d			; zero aim
	clr.l	vm_d+4
	clr.l	vm_d+8
	bra.s	.gap
.cons:	IL	d2
	move.l	O_SETPOINT(a5,d2.w),d1
.aim:	move.l	d1,vm_k
	move.l	vo_front,a0
	lea	vm_d,a1
	moveq	#3-1,d7
.v:	move.l	(a0)+,d0
	move.l	vm_k,d1
	bsr	flight_fmul
	move.l	d0,(a1)+
	dbra	d7,.v
.gap:	lea	vm_d,a0			; d = aim - speed
	move.l	vo_speed,a1
	moveq	#3-1,d6
.e:	move.l	(a1)+,d0
	sub.l	d0,(a0)+
	dbra	d6,.e
	lea	vm_d,a0
	bsr	flight_length
	move.l	d0,vm_n
	ble	.addv			; (|d| <= 0, signed)
	bsr	flight_acceleration
	IW	d1
	btst	#0,O_FLAGS+1(a5,d1.w)
	beq.s	.a1
	cmp.l	#$500,d0
	bge.s	.a1
	move.l	#$500,d0
.a1:	move.w	O_STATE(a5,d1.w),d2
	cmp.w	#1,d2
	beq.s	.a2
	cmp.w	#3,d2
	bne.s	.a3
.a2:	add.l	d0,d0
.a3:	move.l	d0,vm_a
	lea	vm_d,a0			; cos = (d . front) / |d|
	move.l	vo_front,a1
	bsr	flight_dot
	move.l	vm_n,d1
	bsr	flight_fdiv
	add.l	#$200,d0
	move.l	d0,d1
	move.l	vm_a,d0
	bsr	flight_fmul
	asr.l	#1,d0			; (sar / rcr : signed)
	move.l	vm_n,d1
	bsr	flight_fdiv
	cmp.l	#$100,d0
	ble.s	.r
	move.l	#$100,d0
.r:	move.l	d0,vm_k
	lea	vm_d,a0
	lea	vm_acc,a1
	moveq	#3-1,d7
.acc:	move.l	(a0)+,d0
	move.l	vm_k,d1
	bsr	flight_fmul
	move.l	d0,(a1)+
	dbra	d7,.acc
	IW	d1
	cmp.w	#1,O_STATE(a5,d1.w)
	beq.s	.addv
	move.w	vo_i,d1
	move.b	#2,O_DRAW(a5,d1.w)
.addv:	lea	vm_acc,a0		; speed += step
	move.l	vo_speed,a1
	moveq	#3-1,d6
.aj:	move.l	(a0)+,d0
	add.l	d0,(a1)+
	dbra	d6,.aj
	tst.w	vo_i			; player : speed step kept
	bne.s	.pos
	movem.l	vm_acc,d0-d2
	movem.l	d0-d2,G_ACC(a5)
.pos:	move.l	vo_speed,a0		; position += speed (every object)
	move.l	vo_pos,a1
	moveq	#3-1,d6
.p:	move.l	(a0)+,d0
	add.l	d0,(a1)+
	dbra	d6,.p
	rts

; d0.w = speed, d1.w = aimed angle, d2.w = effort, d3.w = maximum -> d0.w, d1.w (0x2c439).
flight_servo:
	tst.w	d2
	beq	.aimed
	cmp.w	#180,d1
	ble.s	.a
	sub.w	#360,d1
.a:	cmp.w	#-180,d1
	bge.s	.b
	add.w	#360,d1
.b:	move.w	d0,d4			; step = max(|speed - aimed| x maximum / effort, 1)
	sub.w	d1,d4
	bpl.s	.c
	neg.w	d4
.c:	muls.w	d3,d4
	ext.l	d4			; (product kept on 16 bits)
	divs.w	d2,d4
	ext.l	d4
	cmp.l	#1,d4
	bge.s	.d
	moveq	#1,d4
.d:	cmp.w	d0,d1			; already equal and |speed| <= step : nothing
	bne.s	.e
	move.w	d0,d5
	ext.l	d5
	bpl.s	.d1
	neg.l	d5
.d1:	cmp.l	d4,d5
	ble.s	.aimed
.e:	move.w	d4,d5
	neg.w	d5			; -step
	tst.w	d1
	ble.s	.neg
	move.w	d1,d6			; min(aimed, step) - speed, bounded to [-step, step]
	cmp.w	d4,d6
	ble.s	.p1
	move.w	d4,d6
.p1:	sub.w	d0,d6
	cmp.w	d4,d6
	ble.s	.p2
	move.w	d4,d6
.p2:	cmp.w	d5,d6
	bge.s	.ajd
	move.w	d5,d6
	bra.s	.ajd
.neg:	move.w	d1,d6			; max(aimed, -step) - speed, bounded to [-step, step]
	cmp.w	d5,d6
	bge.s	.n1
	move.w	d5,d6
.n1:	sub.w	d0,d6
	cmp.w	d5,d6
	bge.s	.n2
	move.w	d5,d6
.n2:	cmp.w	d4,d6
	ble.s	.ajd
	move.w	d4,d6
.ajd:	add.w	d6,d0
.aimed:	tst.w	d1			; the remaining angle decreases without changing sign
	beq.s	.f
	bmi.s	.vn
	sub.w	d0,d1
	bpl.s	.f
	moveq	#0,d1
	rts
.vn:	sub.w	d0,d1
	ble.s	.f
	moveq	#0,d1
.f:	rts

; d0.w = object : actuator of the AI (0x2c51d) : state 8 (spin) ; else effort = sum of the |speed - remaining angle|,
; each axis controlled (maxima of the class ; the original computes them x difficulty and does not use the result).
flight_actuator:
	bsr	flight_object
	IW	d0
	cmp.w	#8,O_STATE(a5,d0.w)
	bne.s	.act
	btst	#0,O_FLAGS+1(a5,d0.w)
	beq.s	.spin
	moveq	#-1,d0
	bsr	flight_state
	bra.s	.act
.spin:	cmp.w	#-1,O_SPIN(a5,d0.w)
	bne.s	.f
	move.w	O_SKILL(a5,d0.w),d0	; 0x413ce : the pilot recovers : skill >= 5, else random(skill + 4) not zero
	cmp.w	#5,d0
	bge.s	.over
	addq.w	#4,d0
	bsr	flight_random
	tst.w	d0
	beq.s	.f
.over:	IW	d0
	move.w	#-1,O_STATE(a5,d0.w)
.f:	rts
.act:	IW	d3			; effort
	moveq	#0,d2
	lea	act_axes(pc),a3
.ef:	move.w	(a3),d0
	beq.s	.efok
	add.w	d3,d0
	move.w	(a5,d0.w),d4
	move.w	2(a3),d0
	add.w	d3,d0
	sub.w	(a5,d0.w),d4
	bpl.s	.ef1
	neg.w	d4
.ef1:	add.w	d4,d2
	addq.l	#6,a3
	bra.s	.ef
.efok:	move.w	d2,vm_effort
	lea	act_axes(pc),a3
.ax:	move.w	(a3),d6
	beq.s	.f
	IW	d3
	add.w	d3,d6
	move.w	2(a3),d7
	add.w	d3,d7
	move.w	(a5,d6.w),d0
	move.w	(a5,d7.w),d1
	move.w	vm_effort,d2
	move.w	4(a3),d3
	move.w	(a4,d3.w),d3
	movem.w	d6-d7,-(sp)
	bsr	flight_servo
	movem.w	(sp)+,d6-d7
	move.w	d0,(a5,d6.w)
	move.w	d1,(a5,d7.w)
	addq.l	#6,a3
	bra.s	.ax
act_axes:
	dc.w	O_PITCH,O_AIMED_P,C_PITCH
	dc.w	O_YAW,O_AIMED_Y,C_YAW
	dc.w	O_ROLL,O_AIMED_R,C_ROLL
	dc.w	0

	section	bss
flight_fast:	ds.b	1		; 1 : 64-bit mulu.l / divu.l (68030, 68040 ; not the 68060)
fac_ready:	ds.b	1		; 1 : fac_table filled (flight_factors_ready)
	even
fac_table:	ds.w	$10000		; factor of each quotient (flight_factor)
	even
vo_i:		ds.w	1
vo_pos:		ds.l	1
vo_speed:		ds.l	1
vo_right:	ds.l	1
vo_top:	ds.l	1
vo_front:	ds.l	1
vt_c:		ds.l	1
vt_s:		ds.l	1
vt_ac:		ds.l	1
vt_bs:		ds.l	1
vt_bc:		ds.l	1
vt_yaw:	ds.w	1
vm_d:		ds.l	3
vm_acc:		ds.l	3
vm_n:		ds.l	1
vm_a:		ds.l	1
vm_state0:	ds.w	1
vm_effort:	ds.w	1
vm_k:		ds.l	1
	section	text
