; scene.i - the scenes on the 68030 : the PC's memory kept as it is (docs/decisions.md, 2026-12-19). pc_base = B : a far
; pointer seg:off is B + seg * 16 + off ; a5 = DGROUP (B + DS * 16). The PC's words and longs are little-endian : read and
; written through the macros below. In registers a far pointer is a long seg:off (segment in the high word).
; The calls to functions not ported (yet) go through sc_ext : d0.l = the function (file offset of WC2.EXE), d1.w = its
; number of words of arguments, in sc_args (words, as the original pushes them : the first is the nearest) ; returns
; d0.w = ax, d1.w = dx. The test (scene_t.s) replays the original's ; the game : its ported functions.

; RW src,dn : a word of the PC -> dn.w
RW	macro
	move.w	\1,\2
	ror.w	#8,\2
	endm
; WW dn,dst : dn.w -> a word of the PC (dn kept)
WW	macro
	ror.w	#8,\1
	move.w	\1,\2
	ror.w	#8,\1
	endm
; RL src,dn : a long of the PC (a far pointer : seg:off) -> dn
RL	macro
	move.l	\1,\2
	ror.w	#8,\2
	swap	\2
	ror.w	#8,\2
	endm
; WL dn,dst : dn -> a long of the PC (dn kept)
WL	macro
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	move.l	\1,\2
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	endm
; WI value,dst : a constant -> a word of the PC
WI	macro
	move.w	#((\1)&$ff)<<8|(((\1)>>8)&$ff),\2
	endm
; ARG k,src : the word src -> argument k of the next sc_ext
ARG	macro
	move.w	\2,sc_args+2*(\1)
	endm
; ASK function,words : sc_ext
ASK	macro
	move.l	#\1,d0
	moveq	#\2,d1
	bsr	sc_ext
	endm

; --- far pointers ---------------------------------------------------------------------------------------
; lin : d0 = seg:off -> a0 = its address. Destroys d1.
lin:	move.l	d0,d1
	clr.w	d1
	swap	d1
	lsl.l	#4,d1
	add.l	pc_base,d1
	move.l	d1,a0
	moveq	#0,d1
	move.w	d0,d1
	add.l	d1,a0
	rts
; linv : d0 = seg:off -> d1 = seg * 16 + off (the PC's linear address)
linv:	move.l	d0,d1
	clr.w	d1
	swap	d1
	lsl.l	#4,d1
	move.l	d2,-(sp)
	moveq	#0,d2
	move.w	d0,d2
	add.l	d2,d1
	move.l	(sp)+,d2
	rts
; hnorm (0x588b0) : d0 = seg:off -> d0 normalised (offset 0-15). Destroys d1.
hnorm:	moveq	#0,d1
	move.w	d0,d1
	clr.w	d0
	swap	d0
	lsl.l	#4,d0
	add.l	d1,d0
hn_tail:
	move.l	d0,d1
	lsr.l	#4,d1
	and.l	#15,d0
	swap	d1
	clr.w	d1
	or.l	d1,d0
	rts
; hadd (0x4fc2, 0x4f3a) : d0 = seg:off, d1 = a long -> d0 = the sum, normalised. Destroys d1.
hadd:	move.l	d2,-(sp)
	moveq	#0,d2
	move.w	d0,d2
	add.l	d1,d2
	clr.w	d0
	swap	d0
	lsl.l	#4,d0
	add.l	d2,d0
	move.l	(sp)+,d2
	bra	hn_tail
; hkey (0x4e06) : d0 = seg:off -> d0 : the huge pointers' order (unsigned)
hkey:	move.l	d1,-(sp)
	move.w	d0,d1
	lsr.w	#4,d1
	swap	d0
	add.w	d1,d0
	swap	d0
	and.w	#15,d0
	move.l	(sp)+,d1
	rts
; strend (strchr 0x588f0 for 0) : d0 = seg:off -> d0 at the string's 0 (the offset wraps in 16 bits). Destroys d1, a0.
strend:	bsr	lin
.s:	tst.b	(a0)+
	beq	.f
	addq.w	#1,d0
	bne	.s
	bsr	lin
	bra	.s
.f:	rts
