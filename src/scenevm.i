; scenevm.i - the scene VM of WC2 (68030) : one op of 0x4d320 (dispatch 0x4d5f4) and the head that follows it (0x4d408).
; Model : tools-py/wc/scenevm.py (checked op by op against WC2.EXE by test_scenevm.py) ; this file against the original by
; scripts/scene68_test.sh (VM=1). Needs scene.i. The program gives : pc_base, ds_seg (DGROUP's segment), sc_ext (the
; original's functions not ported), sc_clockw (d0.w = a word of the clock, D130 or D132 (DS) -> d0.w ; the test : as
; the original read it, in turn), sc_fail (d0 = the op : the original's error message ; does not return).
; vm_step : a4 = the frame (B + bp ; -2/-4 the ip, -6 the op, -0B a flag, -0C the value of a yield, -0E the expression
; stack (near, DS), +6 the kind, +8 where the ip is kept) -> d0.w : FFFF (back to the dispatch) or the value of a yield.

VM_OBJ0		equ	$93f5			; far pointers : the current sprite, plane, sequence
VM_OBJ1		equ	$93f9
VM_OBJ2		equ	$93fd
VM_LEVEL	equ	$950b
VM_SKIP		equ	$93da
VM_SKIPPING	equ	$93d7
VM_DONE		equ	$93db
VM_VARS		equ	$cf3a
VM_JUMP		equ	$cf0a
VM_RANDOM3	equ	$a904
VM_NEXT_FRAME	equ	$ce04
VM_RATE		equ	$9407
VM_CARD		equ	$a52c
VM_MUSIC	equ	$93a9
VM_COPY		equ	$dee6			; (an indirect far call : the bench gives it this target)
VM_REGS		reg	d2-d7/a1-a4

; OBJ k : a0 = the current object of kind k
OBJ	macro
	lea	VM_OBJ0+4*\1(a5),a0
	bsr	vm_far
	endm
; ASKV function,words : sc_ext, the result kept (d0.w ax, d1.w dx)
ARGDS	macro
	move.w	ds_seg,sc_args+2*(\1)
	endm

vm_step:
	movem.l	VM_REGS,-(sp)
	move.l	a4,d0
	sub.l	a5,d0
	move.w	d0,vm_bpn
	move.w	#-1,vm_ret
	moveq	#0,d7
	RW	6(a4),d7			; the kind
	bsr	vm_fetch
	move.w	d0,vm_op
	WW	d0,-6(a4)
	cmp.w	#$ba,d0
	bhs	vm_bad
	lea	vm_ops,a0
	move.l	(a0,d0.w*4),a0
	jsr	(a0)
	move.w	vm_ret,d0
	cmp.w	#-1,d0
	bne	.r
	bsr	vm_head				; (-1, or 0 : the run ends)
.r:	movem.l	(sp)+,VM_REGS
	rts
vm_bad:	move.w	vm_op,d0
	bra	sc_fail

; vm_run (0x4d320) : a4 = the frame (B + bp : +6 the kind, +8 the far pointer to where the ip is kept) : the script run till a
; yield -> d0.w its value. Nested (an op calls the engine, which runs another script) : the VM's globals kept.
vm_run:
	movem.l	VM_REGS,-(sp)
	move.w	vm_bpn,-(sp)
	move.w	vm_ret,-(sp)
	move.w	vm_op,-(sp)
	lea	8(a4),a0
	bsr	vm_far
	move.l	(a0),-4(a4)			; the ip
	move.b	#1,-$b(a4)
	move.b	#1,-$c(a4)
	move.l	a4,d0
	sub.l	a5,d0
	move.w	d0,vm_bpn
	sub.w	#$1c,d0
	WW	d0,-$e(a4)
	tst.l	-4(a4)
	beq	vm_bad
	moveq	#0,d3				; the current objects : none : the first of the file's table
.o:	tst.l	VM_OBJ0(a5,d3.w*4)
	bne	.n
	lea	vm_lists,a0
	move.w	(a0,d3.w*4),d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	moveq	#0,d2
	RW	(a0),d2
	lea	vm_lists,a0
	moveq	#0,d0
	move.w	2(a0,d3.w*4),d0
	lea	(a5,d0.l),a0
	bsr	vm_far
	lsl.l	#2,d2
	move.l	(a0,d2.l),VM_OBJ0(a5,d3.w*4)
.n:	addq.w	#1,d3
	cmp.w	#3,d3
	blo	.o
	moveq	#0,d7
	RW	6(a4),d7
	bsr	vm_head
	cmp.w	#-1,d0
	bne	.e
.l:	bsr	vm_step
	cmp.w	#-1,d0
	beq	.l
.e:	move.w	(sp)+,vm_op
	move.w	(sp)+,vm_ret
	move.w	(sp)+,vm_bpn
	movem.l	(sp)+,VM_REGS
	rts

; --- the frame ------------------------------------------------------------------------------------------
; vm_ipa : a0 = where the ip is. Destroys d0, d1.
vm_ipa:	moveq	#0,d0
	RW	-2(a4),d0
	lsl.l	#4,d0
	moveq	#0,d1
	RW	-4(a4),d1
	add.l	d1,d0
	and.l	#$fffff,d0
	move.l	pc_base,a0
	add.l	d0,a0
	rts
; vm_fetch : d0.w = the byte at ip (unsigned), ip + 1. Destroys d1, a0.
vm_fetch:
	bsr	vm_ipa
	moveq	#0,d0
	move.b	(a0),d0
vm_inc:	addq.b	#1,-4(a4)
	bcc	.r
	addq.b	#1,-3(a4)
.r:	rts
; vm_fetchw : d0.w = the word at ip, ip + 2
vm_fetchw:
	bsr	vm_ipa
	moveq	#0,d0
	RW	(a0),d0
	bsr	vm_inc
	bra	vm_inc
; vm_peek : d0.w = the byte at ip (unsigned)
vm_peek:
	bsr	vm_ipa
	moveq	#0,d0
	move.b	(a0),d0
	rts
; vm_adv : ip + d0.w. Destroys d1.
vm_adv:	RW	-4(a4),d1
	add.w	d0,d1
	WW	d1,-4(a4)
	rts
; vm_varidx : bytes FF added, then one more -> d0.w
vm_varidx:
	move.l	d2,-(sp)
	moveq	#0,d2
.l:	bsr	vm_fetch
	add.w	d0,d2
	cmp.b	#$ff,d0
	beq	.l
	move.w	d2,d0
	move.l	(sp)+,d2
	rts
; the expression stack : vm_pop -> d0.w ; vm_push d0.w ; vm_top -> d0.w ; vm_settop d0.w. Keep all but d0, a0.
vm_pop:	move.l	d1,-(sp)
	moveq	#0,d1
	RW	-$e(a4),d1
	move.w	vm_bpn,d0
	sub.w	#$1c,d0
	cmp.w	d0,d1
	bhs	vm_bad
	lea	(a5,d1.l),a0
	moveq	#0,d0
	RW	(a0),d0
	addq.w	#2,d1
	WW	d1,-$e(a4)
	move.l	(sp)+,d1
	rts
vm_push:
	movem.l	d1-d2,-(sp)
	moveq	#0,d1
	RW	-$e(a4),d1
	move.w	vm_bpn,d2
	sub.w	#$30,d2
	cmp.w	d2,d1
	bls	vm_bad
	subq.w	#2,d1
	WW	d0,(a5,d1.l)
	WW	d1,-$e(a4)
	movem.l	(sp)+,d1-d2
	rts
vm_top:	move.l	d1,-(sp)
	moveq	#0,d1
	RW	-$e(a4),d1
	moveq	#0,d0
	RW	(a5,d1.l),d0
	move.l	(sp)+,d1
	rts
vm_settop:
	move.l	d1,-(sp)
	moveq	#0,d1
	RW	-$e(a4),d1
	WW	d0,(a5,d1.l)
	move.l	(sp)+,d1
	rts
; vm_pop2 : d1.w = the value popped, d0.w = the top
vm_pop2:
	bsr	vm_pop
	move.w	d0,d1
	bra	vm_top
; vm_jump : ip += the word at ip ; CF0A = that word
vm_jump:
	bsr	vm_ipa
	RW	(a0),d0
	WW	d0,VM_JUMP(a5)
	bra	vm_adv
; vm_cond : d2.w = the value forced when skipping -> d0.w : the value popped (0 when done)
vm_cond:
	bsr	vm_pop
	tst.b	-$b(a4)
	bne	.n
	tst.b	VM_SKIP(a5)
	beq	.n
	tst.b	VM_SKIPPING(a5)
	bne	.n
	move.w	d2,d0
.n:	tst.b	VM_DONE(a5)
	beq	.r
	moveq	#0,d0
.r:	rts

; --- memory ---------------------------------------------------------------------------------------------
; vm_far : a0 = a far pointer -> a0 = where it points. Destroys d0, d1.
vm_far:	moveq	#0,d0
	RW	2(a0),d0
	lsl.l	#4,d0
	moveq	#0,d1
	RW	(a0),d1
	add.l	d1,d0
	and.l	#$fffff,d0
	move.l	pc_base,a0
	add.l	d0,a0
	rts
; vm_files (0x4b300) : d0.w = a list's head (DS) -> a0 = its record of the level playing. Destroys d0, d1.
vm_files:
	move.l	a1,-(sp)
	moveq	#0,d1
	move.w	d0,d1
	lea	(a5,d1.l),a1
.l:	tst.l	(a1)
	beq	vm_bad
	move.l	a1,a0
	bsr	vm_far
	move.w	$2c(a0),d0
	cmp.w	VM_LEVEL(a5),d0
	beq	.f
	lea	$2e(a0),a1
	bra	.l
.f:	move.l	(sp)+,a1
	rts
; vm_files2 (0x4b2c0) : d0.w = a list's head (DS) -> d0.w, d1.w : the record (offset, segment). Destroys a0.
vm_files2:
	move.l	a1,-(sp)
	moveq	#0,d1
	move.w	d0,d1
	lea	(a5,d1.l),a1
.l:	tst.l	(a1)
	beq	vm_bad
	move.l	a1,a0
	bsr	vm_far
	move.w	(a0),d0
	cmp.w	VM_LEVEL(a5),d0
	beq	.f
	lea	$14(a0),a1
	bra	.l
.f:	moveq	#0,d0
	RW	(a1),d0
	moveq	#0,d1
	RW	2(a1),d1
	move.l	(sp)+,a1
	rts
; vm_entry : d0.w = k (0 sprites, 1 planes, 2 sequences), d2.w = n -> a0 = the far pointer of object n of the file's table,
; d0.w, d1.w : it (offset, segment), d2.w : its index
vm_entry:
	add.w	d0,d0
	add.w	d0,d0
	lea	vm_lists,a0
	move.w	2(a0,d0.w),-(sp)
	move.w	(a0,d0.w),d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	moveq	#0,d0
	move.w	d2,d0
	add.l	d0,d0
	moveq	#0,d2
	RW	(a0,d0.l),d2
	moveq	#0,d0
	move.w	(sp)+,d0
	lea	(a5,d0.l),a0
	bsr	vm_far
	moveq	#0,d0
	move.w	d2,d0
	lsl.l	#2,d0
	add.l	d0,a0
	moveq	#0,d0
	RW	(a0),d0
	moveq	#0,d1
	RW	2(a0),d1
	rts
vm_lists:
	dc.w	$9d0e,$93c6,$9d12,$93ca,$9d16,$93ce
; vm_lin : d0.w = offset, d1.w = segment -> a0 (the linear address : 20 bits). Keeps d0, d1.
vm_lin:	movem.l	d0-d1,-(sp)
	and.l	#$ffff,d1
	lsl.l	#4,d1
	and.l	#$ffff,d0
	add.l	d1,d0
	and.l	#$fffff,d0
	move.l	pc_base,a0
	add.l	d0,a0
	movem.l	(sp)+,d0-d1
	rts
; vm_rand (0x16ac7) : d0.w, d1.w = the bounds -> d0.w
vm_rand:
	movem.l	d2-d4,-(sp)
	cmp.w	d1,d0
	bls.s	.s
	exg	d0,d1
.s:	RL	VM_RANDOM3(a5),d2
	move.l	d2,d3
	add.l	d3,d3
	add.l	d2,d3
	swap	d2
	clr.w	d2
	add.l	d2,d3
	WL	d3,VM_RANDOM3(a5)
	move.w	d1,d4
	sub.w	d0,d4
	moveq	#0,d2
	cmp.w	#$ffff,d4
	beq	.z
	swap	d3
	moveq	#0,d2
	move.w	d3,d2
	addq.w	#1,d4
	divu.w	d4,d2
	swap	d2
.z:	add.w	d2,d0
	movem.l	(sp)+,d2-d4
	rts
; vm_textof : text n (word operand) of the scene's file (9D1E : +2 the table) -> CF30 ; CF0C = n
vm_textof:
	bsr	vm_fetchw
	WW	d0,$cf0c(a5)
	move.w	d0,d2
	lea	$9d1e(a5),a0
	bsr	vm_far
	addq.l	#2,a0
	bsr	vm_far
	moveq	#0,d0
	move.w	d2,d0
	lsl.l	#2,d0
	move.l	(a0,d0.l),$cf30(a5)
	rts
; vm_seqend : d0.l = the end of the sequence's wait : +19 (long) + +17 (signed). Destroys d1, a0.
vm_seqend:
	OBJ	2
	RW	$17(a0),d1
	ext.l	d1
	RL	$19(a0),d0
	add.l	d1,d0
	rts
; vm_pair : d0.l = the clock (D132 read, then D130)
vm_pair:
	move.l	d1,-(sp)
	move.w	#$d132,d0
	bsr	sc_clockw
	move.w	d0,d1
	swap	d1
	move.w	#$d130,d0
	bsr	sc_clockw
	move.w	d0,d1
	move.l	d1,d0
	move.l	(sp)+,d1
	rts
; vm_cmp : d0.l = an end -> d0.w : end against the clock (-1, 0, 1) : D132 read, D130 only when the high words are equal
vm_cmp:	move.l	d2,-(sp)
	move.l	d0,d2
	swap	d2
	move.w	#$d132,d0
	bsr	sc_clockw
	cmp.w	d0,d2
	bgt	.gt
	blt	.lt
	swap	d2
	move.w	#$d130,d0
	bsr	sc_clockw
	cmp.w	d0,d2
	bhi	.gt
	blo	.lt
	moveq	#0,d0
	bra	.r
.gt:	moveq	#1,d0
	bra	.r
.lt:	moveq	#-1,d0
.r:	move.l	(sp)+,d2
	tst.w	d0
	rts
; vm_yield : the ip kept where +8 points ; the op returns d0.w
vm_yield:
	move.w	d0,vm_ret
	lea	8(a4),a0
	bsr	vm_far
	move.l	-4(a4),(a0)
	rts

; --- the ops --------------------------------------------------------------------------------------------
op_00:	bsr	vm_pop2
	add.w	d1,d0
	bra	vm_settop
op_01:	bsr	vm_pop2
	sub.w	d1,d0
	bra	vm_settop
op_02:	bsr	vm_pop2
	muls.w	d1,d0
	bra	vm_settop
op_03:	bsr	vm_pop2
	ext.l	d0
	ext.l	d1
	beq	vm_bad
	divsl.l	d1,d2:d0
	bra	vm_settop
op_04:	bsr	vm_pop2
	ext.l	d0
	ext.l	d1
	beq	vm_bad
	divsl.l	d1,d2:d0
	move.w	d2,d0
	bra	vm_settop
op_05:	bsr	vm_pop2
	tst.w	d0
	sne	d0
	tst.w	d1
	sne	d1
	and.b	d1,d0
	and.w	#1,d0
	bra	vm_settop
op_06:	bsr	vm_pop2
	tst.w	d0
	sne	d0
	tst.w	d1
	sne	d1
	or.b	d1,d0
	and.w	#1,d0
	bra	vm_settop
op_07:	bsr	vm_top
	tst.w	d0
	seq	d0
	and.w	#1,d0
	bra	vm_settop
op_08:	bsr	vm_pop				; hi
	move.w	d0,d2
	bsr	vm_pop				; lo
	WW	d0,-$10(a4)
	move.w	d2,d1
	bsr	vm_rand
	bra	vm_push
op_09:	bsr	vm_pop2
	and.w	#$ff,d1
	cmp.w	#16,d1
	blo	.s
	moveq	#0,d0
	bra	vm_settop
.s:	lsl.w	d1,d0
	bra	vm_settop
op_0a:	bsr	vm_pop2
	and.w	#$1f,d1
	cmp.w	#15,d1
	bls.s	.s
	moveq	#15,d1
.s:	asr.w	d1,d0
	bra	vm_settop
op_0b:	bsr	vm_pop2
	and.w	d1,d0
	bra	vm_settop
op_0c:	bsr	vm_pop2
	or.w	d1,d0
	bra	vm_settop
op_0d:	bsr	vm_pop2
	eor.w	d1,d0
	bra	vm_settop
op_0e:	bra	vm_jump
op_0f:	moveq	#0,d2
	bsr	vm_cond
	tst.w	d0
	beq	vm_jump
	moveq	#2,d0
	bra	vm_adv
op_10:	moveq	#1,d2
	bsr	vm_cond
	cmp.w	#1,d0
	beq	vm_jump
	moveq	#2,d0
	bra	vm_adv
CMPOP	macro
	bsr	vm_pop2
	cmp.w	d1,d0
	\1	d0
	and.w	#1,d0
	bra	vm_settop
	endm
op_17:	CMPOP	slt
op_18:	CMPOP	sgt
op_19:	CMPOP	sle
op_1a:	CMPOP	sge
op_1b:	CMPOP	seq
op_1c:	CMPOP	sne
op_1e:	bsr	vm_top
	tst.w	d0
	sne	d0
	and.w	#1,d0
	bra	vm_settop
; 1F-21 : the current object : the file's entry (byte) -> the table of the objects
OBJECT	macro
	moveq	#\1,d0
	moveq	#\1,d3
	bra	vm_object
	endm
op_1f:	OBJECT	0
op_20:	OBJECT	1
op_21:	OBJECT	2
vm_object:
	bsr	vm_peek
	move.w	d0,d2
	move.w	d3,d0
	bsr	vm_entry
	lea	VM_OBJ0(a5,d3.w*4),a1
	move.l	(a0),(a1)
	bsr	vm_inc
	cmp.w	#2,d3				; (the sequence's : the plane tested, as written)
	bne	.t
	moveq	#1,d3
.t:	tst.l	VM_OBJ0(a5,d3.w*4)
	beq	vm_bad
	rts
op_22:	clr.b	-$c(a4)
	rts
op_23:	moveq	#0,d0
	bra	vm_yield
op_24:	bsr	vm_fetch
	ext.w	d0
	bra	vm_push
op_25:	bsr	vm_fetchw
	bra	vm_push
; the variables (far pointer CF3A)
vm_var:	move.w	d0,d2				; d0.w = n -> a0 = variable n
	lea	VM_VARS(a5),a0
	bsr	vm_far
	moveq	#0,d0
	move.w	d2,d0
	add.l	d0,d0
	add.l	d0,a0
	rts
op_26:	bsr	vm_varidx
	bsr	vm_var
	RW	(a0),d0
	bra	vm_push
op_28:	bsr	vm_varidx
	move.w	d0,d3
	bsr	vm_pop
	move.w	d0,d4
	move.w	d3,d0
	bsr	vm_var
	WW	d4,(a0)
	rts
op_27:	bsr	vm_fetchw
	move.w	d0,d3
	bsr	vm_pop
	add.w	d3,d0
	bsr	vm_var
	RW	(a0),d0
	bra	vm_push
op_29:	bsr	vm_fetchw
	move.w	d0,d3
	bsr	vm_pop
	add.w	d0,d3
	bsr	vm_pop
	move.w	d0,d4
	move.w	d3,d0
	bsr	vm_var
	WW	d4,(a0)
	rts
op_2a:	OBJ	0
	RW	$e(a0),d0
	RW	$c(a0),d1
	subq.w	#1,d1
	cmp.w	d1,d0
	bge	.z
	addq.w	#1,d0
	WW	d0,$e(a0)
	rts
.z:	clr.w	$e(a0)
	rts
op_2b:	OBJ	0
	RW	$e(a0),d0
	beq	.c
	subq.w	#1,d0
	WW	d0,$e(a0)
	rts
.c:	RW	$c(a0),d0
	subq.w	#1,d0
	WW	d0,$e(a0)
	rts
; the objects' fields
FPUSHB	macro
	OBJ	\1
	move.b	\2(a0),d0
	ext.w	d0
	bra	vm_push
	endm
FPUSHW	macro
	OBJ	\1
	moveq	#0,d0
	RW	\2(a0),d0
	bra	vm_push
	endm
FSETB	macro
	bsr	vm_pop
	move.w	d0,d2
	OBJ	\1
	move.b	d2,\2(a0)
	rts
	endm
FSETW	macro
	bsr	vm_pop
	move.w	d0,d2
	OBJ	\1
	WW	d2,\2(a0)
	rts
	endm
op_2c:	FPUSHB	0,0
op_2d:	FPUSHB	0,1
op_2e:	FPUSHW	0,4
op_2f:	FPUSHW	0,$a
op_30:	FPUSHW	0,$e
op_31:	FPUSHW	0,$c
op_32:	FPUSHW	0,$1c
op_33:	FPUSHW	0,$22
op_34:	FPUSHW	0,$2b
op_35:	FPUSHW	0,$2d
op_36:	FPUSHW	0,$2f
op_37:	FPUSHW	0,$31
op_38:	FPUSHW	0,$33
op_39:	FPUSHW	0,$35
op_3a:	FPUSHB	0,$28
op_3b:	FPUSHB	0,$29
op_3c:	FPUSHB	0,$2a
op_50:	FPUSHB	1,0
op_51:	FPUSHB	1,1
op_52:	FPUSHW	1,$17
op_53:	FPUSHW	1,$19
op_54:	FPUSHW	1,$1b
op_55:	FPUSHW	1,$1d
op_56:	FPUSHW	1,$1f
op_58:	FPUSHW	1,$21
op_59:	FPUSHB	1,$14
op_5a:	FPUSHB	1,$15
op_5b:	FPUSHB	1,$16
op_68:	FPUSHB	2,0
op_ab:	FPUSHW	1,$25
op_3e:	FSETB	0,0
op_3f:	FSETB	0,1
op_40:	FSETW	0,4
op_41:	FSETW	0,$a
op_42:	FSETW	0,$e
op_43:	FSETW	0,$c
op_45:	FSETW	0,$22
op_46:	FSETW	0,$2b
op_47:	FSETW	0,$2d
op_48:	FSETW	0,$2f
op_49:	FSETW	0,$31
op_4a:	FSETW	0,$33
op_4b:	FSETW	0,$35
op_4c:	FSETB	0,$28
op_4d:	FSETB	0,$29
op_4e:	FSETB	0,$2a
op_5c:	FSETB	1,0
op_5d:	FSETB	1,1
op_5e:	FSETW	1,$17
op_5f:	FSETW	1,$19
op_60:	FSETW	1,$1b
op_61:	FSETW	1,$1d
op_62:	FSETW	1,$1f
op_64:	FSETW	1,$21
op_65:	FSETB	1,$14
op_66:	FSETB	1,$15
op_67:	FSETB	1,$16
op_69:	FSETB	2,0
; the objects' arrays (a far pointer, a byte index)
OLOCAL	macro					; kind, the pointer's offset -> a0
	OBJ	\1
	lea	\2(a0),a0
	bsr	vm_far
	move.l	a0,a1
	bsr	vm_fetch
	add.w	d0,d0
	lea	(a1,d0.w),a0
	endm
op_3d:	OLOCAL	0,$24
	RW	(a0),d0
	bra	vm_push
op_57:	OLOCAL	1,$a
	RW	(a0),d0
	bra	vm_push
op_4f:	bsr	vm_pop
	move.w	d0,d2
	OLOCAL	0,$24
	WW	d2,(a0)
	rts
op_63:	bsr	vm_pop
	move.w	d0,d2
	OLOCAL	1,$a
	WW	d2,(a0)
	rts
; the sequence's locals (+13)
op_70:	OLOCAL	2,$13
	RW	(a0),d0
	bra	vm_push
op_71:	bsr	vm_pop
	move.w	d0,d2
	OLOCAL	2,$13
	WW	d2,(a0)
	rts
; 44 (sprite) / AA (plane) : its wait and the clock ; the object's own script : a yield
OBJWAIT	macro					; kind, wait, clock
	bsr	vm_pop
	tst.b	VM_SKIP(a5)
	beq	.v\@
	moveq	#0,d0
.v\@:	move.w	d0,d2
	OBJ	\1
	move.l	a0,a1
	WW	d2,\2(a1)
	bsr	vm_pair
	WL	d0,\3(a1)
	cmp.w	#\1,d7
	bne	.r\@
	moveq	#0,d0
	move.b	-$c(a4),d0
	bra	vm_yield
.r\@:	rts
	endm
op_44:	OBJWAIT	0,$1c,$1e
op_aa:	OBJWAIT	1,$25,$27
op_6a:	OBJ	2
	tst.b	VM_SKIP(a5)
	beq	.p
	clr.w	$17(a0)
.p:	moveq	#0,d0
	RW	$17(a0),d0
	bra	vm_push
op_6b:	bsr	vm_pop
	move.w	d0,d2
	tst.w	d2
	beq	.s
	tst.b	VM_SKIP(a5)
	bne	.s
.w:	bsr	vm_seqend			; (the end of the last wait)
	bsr	vm_cmp
	bgt	.w
.s:	OBJ	2
	move.l	a0,a1
	WW	d2,$17(a1)
	bsr	vm_pair
	WL	d0,$19(a1)
	rts
; 7C : the next image shown
op_7c:	tst.b	VM_SKIPPING(a5)
	bne	.r
	tst.b	VM_SKIP(a5)
	bne	.r
.w:	bsr	vm_pair				; (the time of the next image)
	RL	VM_NEXT_FRAME(a5),d1
	cmp.l	d1,d0
	blt	.w
	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	$4b3ea,2
	tst.w	$9512(a5)
	beq	.n
	ASK	$4ae66,0
.n:	ASK	$4c517,0
	move.b	#1,$ce3e(a5)
	tst.w	VM_RATE(a5)
	beq	.r
	bsr	vm_pair
	RW	VM_RATE(a5),d1
	and.l	#$ffff,d1
	add.l	d1,d0
	WL	d0,VM_NEXT_FRAME(a5)
.r:	rts
op_b8:	bsr	vm_pop
	move.b	#1,-$b(a4)
	rts
op_b9:	bsr	vm_pop
	move.w	d0,d3
	bsr	vm_textof
	tst.w	$9512(a5)
	beq	.r
	RW	$9512(a5),d0
	ARG	0,d0
	ARG	1,#$9bc2
	RW	$cf30(a5),d0
	ARG	2,d0
	RW	$cf32(a5),d0
	ARG	3,d0
	ARG	4,d3
	ASK	$23b6,5
.r:	rts
; ENTRYK k : the object of kind k whose index is the next byte (fetched) -> d0, d1 (offset, segment)
ENTRYK	macro
	bsr	vm_fetch
	move.w	d0,d2
	moveq	#\1,d0
	bsr	vm_entry
	endm
; CALLOS function, first : arguments first.. (set before), then offset, segment (d0, d1) at k, k + 1
OSARGS	macro
	ARG	\1,d0
	ARG	\1+1,d1
	endm
op_88:	ENTRYK	2
	ARG	0,#1
	ARG	1,#0
	ARG	2,#0
	OSARGS	3
	ASK	$4c704,5
	tst.b	VM_SKIP(a5)
	beq	.r
	cmp.w	#3,d7
	bne	.r
	clr.b	VM_SKIP(a5)
.r:	rts
op_6d:	tst.b	$93e0(a5)
	bne	.go
	tst.b	VM_SKIP(a5)
	bne	.adv
	tst.b	VM_SKIPPING(a5)
	beq	.go
.adv:	bra	vm_inc
.go:	bsr	vm_fetch
	move.w	d0,d3
	clr.l	$963c(a5)
	cmp.w	#$ff,d3
	beq	.cur
	move.w	d3,d2
	moveq	#0,d0
	bsr	vm_entry
	bra	.do
.cur:	moveq	#0,d0
	RW	VM_OBJ0(a5),d0
	moveq	#0,d1
	RW	VM_OBJ0+2(a5),d1
	tst.l	VM_OBJ0(a5)
	beq	.end
.do:	move.w	d0,d4
	move.w	d1,d5
	OSARGS	0
	ASK	$4c9ee,2
	ARG	0,d4
	ARG	1,d5
	ASK	$4c24f,2
.end:	move.l	VM_OBJ1(a5),$963c(a5)
	rts
; 77 : a file of shapes for the current object
op_77:	bsr	vm_fetch
	ARG	0,#$9b8a
	ARG	1,#0
	ARG	2,#2
	ARG	3,d0
	ARG	4,#0
	ASK	$5081e,5
	WW	d0,$ced4(a5)
	WW	d1,$ced6(a5)
	cmp.w	#2,d7
	bhi	.r
	tst.l	VM_OBJ0(a5,d7.w*4)
	beq	vm_bad
	lea	VM_OBJ0(a5,d7.w*4),a0
	bsr	vm_far
	move.l	a0,a1
	lea	.at(pc),a0
	move.w	(a0,d7.w*2),d3
	tst.l	(a1,d3.w)
	beq	.k
	bsr	.free
.k:	tst.w	d7
	bne	.set
	tst.l	$10(a1)
	beq	.set
	bra	.free
.set:	move.l	$ced4(a5),(a1,d3.w)
.r:	rts
.free:	ARG	0,#$ced4
	ARGDS	1
	ASK	$50550,2
	rts
.at:	dc.w	$24,$a,$13
; 79 : a byte of the file's table to an object's buffer
op_79:	tst.b	VM_SKIPPING(a5)
	beq	.go
	moveq	#2,d0
	bra	vm_adv
.go:	bsr	vm_fetch
	ext.w	d0
	bmi	.r
	cmp.w	#3,d0
	bhi	.r
	bne	.k
	bra	vm_inc
.k:	move.w	d0,d3
	lea	.hold(pc),a0
	move.w	(a0,d3.w*2),d4			; the holder (DS)
	moveq	#0,d0
	move.w	d4,d0
	tst.l	(a5,d0.l)
	beq	vm_bad
	lea	vm_lists,a0
	move.w	(a0,d3.w*4),d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	move.l	a0,a1
	bsr	vm_peek
	add.w	d0,d0
	move.b	(a1,d0.w),d5			; v
	moveq	#0,d0
	move.w	d4,d0
	lea	(a5,d0.l),a0
	bsr	vm_far
	move.l	a0,a1				; o
	moveq	#$10,d2				; buf, count
	moveq	#$e,d6
	tst.w	d3
	beq	.b
	moveq	#3,d2
	moveq	#1,d6
.b:	RW	(a1,d6.w),d4
	addq.w	#1,d4
	WW	d4,(a1,d6.w)
	subq.w	#1,d4
	lea	(a1,d2.w),a0
	bsr	vm_far
	and.l	#$ffff,d4
	move.b	d5,(a0,d4.l)
	bra	vm_inc
.r:	rts
.hold:	dc.w	VM_OBJ1,VM_OBJ2,$9401
; 78 : the current sprite : its kind and images
op_78:	OBJ	0
	tst.l	$10(a0)
	beq	.l
	move.w	VM_LEVEL(a5),$ced8(a5)
.l:	tst.l	VM_OBJ0(a5)
	bne	.h
	lea	$93c6(a5),a0
	bsr	vm_far
	move.l	(a0),VM_OBJ0(a5)
.h:	tst.l	VM_OBJ0(a5)
	beq	vm_bad
	OBJ	0
	move.l	a0,a1
	bsr	vm_fetch
	WW	d0,4(a1)
	bsr	vm_fetch
	WW	d0,$a(a1)
	bsr	vm_fetch
	WW	d0,$c(a1)
	clr.w	$e(a1)
	bsr	vm_varidx
	move.w	d0,d3				; n
	tst.l	$10(a1)
	beq	.f
	move.w	$47(a1),VM_LEVEL(a5)
.f:	move.w	#$9d2a,d0
	bsr	vm_files2
	move.w	d0,d4
	move.w	d1,d5
	RW	4(a1),d0
	cmp.w	#4,d0
	beq	.k4
	ARG	0,#1
	ARG	1,d3
	ARG	2,d4
	ARG	3,d5
	ASK	$4ff76,4
	WW	d0,6(a1)
	WW	d1,8(a1)
	bra	.e
.k4:	RW	VM_OBJ0(a5),d0
	ARG	0,d0
	RW	VM_OBJ0+2(a5),d0
	ARG	1,d0
	ARG	2,d3
	ARG	3,d4
	ARG	4,d5
	ASK	$4cb1a,5
.e:	tst.l	$10(a1)
	beq	.r
	move.w	$ced8(a5),VM_LEVEL(a5)
.r:	rts
; 7F : the picture's window from line n
op_7f:	bsr	vm_fetch
	ext.w	d0
	move.w	d0,d3
	WW	d0,$ce52(a5)
	move.w	$cf5e(a5),d0
	cmp.w	$b3f8(a5),d0
	bne	.w
	clr.w	$cf5e(a5)
.w:	clr.w	$ce0c(a5)
	WW	d3,$ce0e(a5)
	WI	$13f,$ce10(a5)
	move.w	d3,d0
	add.w	#$7d,d0
	WW	d0,$ce12(a5)
	WI	$10,$cf12(a5)
	addq.w	#1,d0
	WW	d0,$cf14(a5)
	WI	$12f,$cf16(a5)
	WI	$c7,$cf18(a5)
	ARG	0,#$b3f8
	ASK	$4d0bb,1
	clr.l	$b3fc(a5)
	WI	$13f,$b400(a5)
	WI	$7d,$b402(a5)
	ARG	0,#$b3f8
	ARG	1,#0
	ARG	2,#0
	ASK	$4d09b,3
	ASK	$4aee4,0
	ARG	0,#$cf5e
	ASK	$4d0bb,1
	clr.l	$cf62(a5)
	WI	$11f,$cf66(a5)
	WI	$24,$cf68(a5)
	ARG	0,#$cf5e
	ARG	1,#0
	ARG	2,#0
	ASK	$4d09b,3
	rts
op_81:	bsr	vm_pop
	cmp.b	#$d,$93d6(a5)
	bne	.s
	add.w	#$9409,d0
	and.l	#$ffff,d0
	move.b	(a5,d0.l),d0
.s:	move.b	d0,$ceea(a5)
	rts
op_82:	bsr	vm_fetch
	move.w	d0,d3
	move.w	#$9d22,d0
	bsr	vm_files2
	ARG	0,#1
	ARG	1,d3
	OSARGS	2
	ASK	$4ff76,4
	WW	d0,$cee6(a5)
	WW	d1,$cee8(a5)
	bsr	vm_fetch
	move.b	d0,$a866(a5)
	move.w	VM_LEVEL(a5),$ced0(a5)
	rts
op_83:	tst.b	VM_SKIPPING(a5)
	bne	vm_bad
	bsr	vm_fetch
	move.w	d0,d3
	move.w	#$9d32,d0
	bsr	vm_files2
	WW	d0,$cdfe(a5)
	WW	d1,$ce00(a5)
	ARG	0,#1
	ARG	1,d3
	OSARGS	2
	ASK	$4ff76,4
	WW	d0,$cf72(a5)
	WW	d1,$cf74(a5)
	bsr	vm_fetch
	move.w	d0,d4
	bsr	vm_fetch
	addq.w	#1,d0
	ARG	0,#0
	ARG	1,d0
	ARG	2,d4
	ASK	$4b4aa,3
	ARG	0,d3
	RW	$cdfe(a5),d0
	ARG	1,d0
	RW	$ce00(a5),d0
	ARG	2,d0
	ASK	$5024d,3
	clr.l	$cf72(a5)
	rts
; vm_card : Z clear : a card that plays the voices (A52C 1, 2)
vm_card:
	RW	VM_CARD(a5),d0
	cmp.w	#1,d0
	beq	.y
	cmp.w	#2,d0
.y:	rts
op_84:	bsr	vm_fetch
	move.w	d0,d3
	bsr	vm_card
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ASK	$1436f,0
	ARG	0,#$93be
	ARGDS	1
	ASK	$50550,2
	move.w	#$9d3a,d0
	bsr	vm_files2
	ARG	0,#3
	ARG	1,d3
	OSARGS	2
	ASK	$4ff76,4
	WW	d0,$93be(a5)
	WW	d1,$93c0(a5)
.r:	rts
; 89 : a scene played
op_89:	WI	$40,$93d8(a5)
	bsr	vm_fetch
	move.w	d0,d3
	tst.b	VM_SKIPPING(a5)
	bne	.r
	move.w	#$9d36,d0
	bsr	vm_files2
	ARG	0,#0
	ARG	1,d3
	OSARGS	2
	ASK	$4ff76,4
	move.w	d0,d4
	move.w	d1,d5
	move.l	$9d36(a5),d6			; (saved)
	clr.b	$93e0(a5)
	clr.b	VM_SKIP(a5)
	RW	$9509(a5),d0
	addq.w	#1,d0
	WW	d0,$9509(a5)
	WW	d0,VM_LEVEL(a5)
	ARG	0,d4
	ARG	1,d5
	ASK	$5110f,2
	ASK	$4acf2,0
	ARG	0,#0
	ARG	1,#2
	RW	$ced2(a5),d0
	ARG	2,d0
	ARGDS	3
	ASK	$586d0,4
	ASK	$4c57b,0
	ARG	0,#$cf0e
	ARG	1,#0
	ASK	$4c4ed,2
	move.w	#$9d1a,d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	moveq	#0,d2
	RW	(a0),d2
	lea	$93d2(a5),a0
	bsr	vm_far
	lsl.l	#2,d2
	add.l	d2,a0
	RW	(a0),d0
	ARG	0,d0
	RW	2(a0),d0
	ARG	1,d0
	ASK	$4c023,2
	RW	$9509(a5),d0
	ARG	0,d0
	ASK	$51a7c,1
	move.l	d6,$9d36(a5)
	RW	$9509(a5),d0
	subq.w	#1,d0
	WW	d0,$9509(a5)
	WW	d0,VM_LEVEL(a5)
	clr.b	VM_SKIP(a5)
	move.w	#$9d36,d0
	bsr	vm_files2
	ARG	0,d3
	OSARGS	1
	ASK	$5024d,3
	clr.b	$93e0(a5)
.r:	rts
op_91:	bsr	vm_fetch
	move.w	d0,d3
	tst.b	VM_SKIP(a5)
	bne	.p
	tst.b	VM_SKIPPING(a5)
	beq	.go
.p:	bra	vm_pop
.go:	bsr	vm_pop
	move.w	d0,d4
	RW	$93be(a5),d0
	move.w	d3,d1
	lsl.w	#3,d1
	add.w	d1,d0
	ARG	0,d0
	RW	$93c0(a5),d0
	ARG	1,d0
	ARG	2,#0
	ARG	3,d4
	moveq	#0,d0
	move.b	$93bd(a5),d0
	ARG	4,d0
	ARG	5,d3
	ARG	6,#1
	ASK	$13f4d,7
	ARG	0,d3
	OSARGS	1
	ASK	$4b587,3
	rts
op_9a:	move.w	#$9d2a,d0
	bsr	vm_files2
	WW	d0,$cdfe(a5)
	WW	d1,$ce00(a5)
	lea	$cdfe(a5),a0
	bsr	vm_far
	move.w	2(a0),$ce52(a5)
.l:	RW	$ce52(a5),d3
	move.w	d3,d0
	subq.w	#1,d0
	WW	d0,$ce52(a5)
	tst.w	d3
	beq	.r
	ARG	0,d0
	RW	$cdfe(a5),d0
	ARG	1,d0
	RW	$ce00(a5),d0
	ARG	2,d0
	ASK	$5024d,3
	bra	.l
.r:	rts
op_b2:	bsr	vm_fetch
	move.w	d0,d3
	bsr	vm_card
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ARG	0,d3
	ASK	$154cc,1
.r:	rts
op_85:	bsr	vm_fetch
	move.w	d0,d3
	bsr	vm_card
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ARG	0,d3
	ARG	1,#$93c2
	ASK	$4b7fc,2
.r:	rts
op_6e:	bsr	vm_pop
	move.w	d0,d3				; y
	bsr	vm_pop
	move.w	d0,d4				; x
	bsr	vm_fetch
	ARG	0,d4
	ARG	1,d3
	ARG	2,d0
	RW	$cedc(a5),d0
	ARG	3,d0
	ASK	$4afb7,4
	rts
op_99:	bsr	vm_varidx
	move.w	d0,d3
	move.w	#$9d2a,d0
	bsr	vm_files2
	ARG	0,d3
	OSARGS	1
	ASK	$5024d,3
	rts
op_ad:	ENTRYK	0
	OSARGS	0
	ASK	$501a5,2
	rts
op_6c:	tst.b	$93e0(a5)
	bne	.go
	tst.b	VM_SKIP(a5)
	bne	.adv
	tst.b	VM_SKIPPING(a5)
	beq	.go
.adv:	bra	vm_inc
.go:	bsr	vm_fetch
	cmp.w	#$ff,d0
	beq	.cur
	move.w	d0,d2
	moveq	#1,d0
	bsr	vm_entry
	bra	.do
.cur:	tst.l	VM_OBJ1(a5)
	beq	.r
	moveq	#0,d0
	RW	VM_OBJ1(a5),d0
	moveq	#0,d1
	RW	VM_OBJ1+2(a5),d1
.do:	move.w	d0,d4
	move.w	d1,d5
	ARG	0,#1
	OSARGS	1
	ASK	$4c8e1,3
	ARG	0,d4
	ARG	1,d5
	ASK	$4c470,2
.r:	rts
op_6f:	bsr	vm_textof
	RW	$cf30(a5),d0
	ARG	0,d0
	RW	$cf32(a5),d0
	ARG	1,d0
	RW	$cedc(a5),d0
	ARG	2,d0
	ARGDS	3
	ASK	$4c5b1,4
	move.w	$cedc(a5),$950e(a5)
	move.w	ds_seg,d0
	WW	d0,$9510(a5)
	rts
op_87:	bsr	vm_textof
	ENTRYK	2
	move.w	d0,d4
	move.w	d1,d5
	ARG	0,#1
	RW	$cf30(a5),d0
	ARG	1,d0
	RW	$cf32(a5),d0
	ARG	2,d0
	ARG	3,d4
	ARG	4,d5
	ASK	$4c704,5
	tst.b	VM_SKIP(a5)
	beq	.r
	cmp.w	#2,d7
	blo	.r
	cmp.w	#3,d7
	bhi	.r
	clr.b	VM_SKIP(a5)
.r:	rts
op_90:	tst.l	VM_MUSIC(a5)
	beq	.n
	ARG	0,#0
	ASK	$14e8b,1
.n:	bsr	vm_fetch
	move.w	d0,d3
	tst.b	VM_SKIP(a5)
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ARG	0,d3
	ASK	$4bb30,1
	WW	d0,VM_MUSIC(a5)
	WW	d1,VM_MUSIC+2(a5)
	OSARGS	0
	ASK	$153f0,2
.r:	rts
op_92:	bsr	vm_fetchw
	ARG	0,d0
	ASK	$14e8b,1
	clr.l	VM_MUSIC(a5)
	rts
op_94:	bsr	vm_pop
	move.w	d0,d3
	bsr	vm_fetch
	cmp.w	#4,d0
	bhi	.r
	lea	.scr(pc),a0
	ARG	0,(a0,d0.w*2)
	ARG	1,d3
	ASK	$4c4ed,2
.r:	rts
.scr:	dc.w	$ce08,$b3f8,$cf0e,$cf5e,$bd56
op_9d:	moveq	#2,d0
	tst.b	VM_DONE(a5)
	bne	.p
	moveq	#1,d0
	tst.b	VM_SKIP(a5)
	bne	.p
	moveq	#0,d0
.p:	bra	vm_push
op_8b:	bsr	vm_pop
	tst.b	VM_SKIP(a5)
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ARG	0,#$ce08
	ARG	1,d0
	ASK	$4c4ed,2
	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	$400f0,2
	ARG	0,#$b3f8
	ARG	1,#$ce08
	ASK	VM_COPY,2
.r:	rts
op_8c:	bsr	vm_pop
	move.w	d0,d3
	ASK	$578e0,0
	ARG	0,#1
	ARG	1,d3
	ARG	2,#$bd56
	ASK	$40220,3
	ARG	0,#$bd56
	ARG	1,d3
	ASK	$4c4ed,2
	ASK	$5790f,0
	rts
op_a2:	bsr	vm_pop
	move.w	d0,d3
	bsr	vm_fetch
	ARG	0,d0
	ARG	1,d3
	ASK	$4b6ce,2
	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	VM_COPY,2
	rts
op_a4:	bsr	vm_pop
	cmp.w	#-2,d0
	bne	.1
	move.b	#1,VM_DONE(a5)
	move.b	#1,VM_SKIP(a5)
	rts
.1:	cmp.w	#-1,d0
	bne	.2
	move.b	#1,VM_SKIP(a5)
	rts
.2:	cmp.w	#1,d0
	bhi	.r
	tst.w	d0
	bne	.3
	clr.b	VM_DONE(a5)
.3:	clr.b	VM_SKIP(a5)
	ARG	0,#-1
	ASK	$120cd,1
	ASK	$1206c,0
.r:	rts
op_a5:	bsr	vm_fetch
	ext.w	d0
	move.w	d0,d3
	bsr	vm_pop
	ARG	0,d0
	ARG	1,d3
	ARG	2,#$b3f8
	ARG	3,#$ce08
	ASK	$4b1bb,4
	rts
op_a7:	bsr	vm_pop
	move.w	d0,d3
	bsr	vm_pop
	tst.b	VM_SKIP(a5)
	bne	.r
	ARG	0,d3
	ARG	1,d0
	ASK	$4b161,2
.r:	rts
op_ac:	move.l	#$4c0ca,d4
	bra	vm_a8
op_a8:	move.l	#$4c199,d4
vm_a8:	bsr	vm_fetch
	move.w	d0,d3
	bsr	vm_fetch
	ARG	0,d0
	ARG	1,d3
	move.l	d4,d0
	moveq	#2,d1
	bra	sc_ext
op_ae:	bsr	vm_fetch
	cmp.w	#3,d0
	bhi	.s
	move.w	d0,d3
	bsr	vm_pop
	add.w	d3,d3
	lea	$9631(a5),a0
	WW	d0,(a0,d3.w)
.s:	move.b	#1,$9630(a5)
	rts
; 7E : waits n ticks, ended by skipping or by an input event of kind 2 or 5
op_7e:	bsr	vm_pop
	ext.l	d0
	move.l	d0,d3
	bsr	vm_pair
	add.l	d0,d3				; the end
.l:	bsr	vm_pair
	cmp.l	d3,d0
	bge	.r
	tst.b	VM_SKIP(a5)
	bne	.r
	tst.b	VM_SKIPPING(a5)
	bne	.r
	ARG	0,#-1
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
op_80:	move.w	$ce52(a5),d3
	clr.w	$ce0c(a5)
	move.w	d3,$ce0e(a5)
	WI	$13f,$ce10(a5)
	WI	$c7,$ce12(a5)
	clr.l	$cf12(a5)
	WI	$13f,$cf16(a5)
	WI	$c7,$cf18(a5)
	ARG	0,#$b3f8
	ASK	$4d0bb,1
	clr.l	$b3fc(a5)
	WI	$13f,$b400(a5)
	WI	$c7,$b402(a5)
	ARG	0,#$b3f8
	ARG	1,#0
	ARG	2,#0
	ASK	$4d09b,3
	ASK	$4aee4,0
	ARG	0,#$cf5e
	ASK	$4d0bb,1
	ARG	0,#$b3f8
	ARGDS	1
	ARG	2,#$cf5e
	ARGDS	3
	ASK	$504a,4
	rts
op_8a:	WI	1,$cf86(a5)
	bsr	vm_peek
	move.w	d0,d2
	moveq	#0,d0
	bsr	vm_entry
	move.l	(a0),$93e1(a5)
	move.w	d0,d3
	move.w	d1,d4
	bsr	vm_inc
	tst.l	$93e1(a5)
	beq	vm_bad
	move.w	d3,d0
	move.w	d4,d1
	bsr	vm_lin
	clr.b	3(a0)
	rts
op_8f:	bsr	vm_fetchw
	WW	d0,$ce52(a5)
	ext.l	d0
	beq	vm_bad
	moveq	#$3b,d1
	divsl.l	d0,d2:d1
	WW	d1,VM_RATE(a5)
	rts
; 74 / 75 : the scene object's (9401) array of longs (far pointer +13), a byte index
vm_scenelocal:
	lea	$9401(a5),a0
	bsr	vm_far
	move.l	a0,a1				; (read before the call, as the original)
	ASK	$4f3a,0
	lea	$13(a1),a0
	bsr	vm_far
	move.l	a0,a1
	bsr	vm_fetch
	lsl.w	#2,d0
	move.l	a1,d1
	sub.l	pc_base,d1
	add.l	d0,d1
	and.l	#$fffff,d1
	move.l	pc_base,a0
	add.l	d1,a0
	rts
op_74:	bsr	vm_scenelocal
	RW	(a0),d0
	bra	vm_push
op_75:	bsr	vm_scenelocal
	move.l	a0,a1
	bsr	vm_pop
	WW	d0,(a1)
	rts
; B0 : the line of a slot said
op_b0:	tst.w	$738(a5)			; (the line before : to its end)
	beq	.go
	bsr	sy_wait
.go:
	bsr	vm_pop
	and.l	#$ffff,d0
	move.l	d0,d3
	lsl.l	#2,d3				; 4 n
	lea	$ce1e(a5),a1
	add.l	d3,a1				; face
	lea	$cf3e(a5),a2
	add.l	d3,a2				; sound
	add.l	d0,d0
	move.l	d0,d4				; 2 n
	tst.l	(a1)
	beq	.s
	tst.l	(a2)
	beq	.s
	RW	(a1),d0
	ARG	0,d0
	RW	2(a1),d0
	ARG	1,d0
	lea	$cf88(a5),a0
	RW	(a0,d4.l),d0
	ARG	2,d0
	ASK	$8746,3
	bra	.e
.s:	tst.l	(a2)
	beq	.e
	RW	(a2),d0
	ARG	0,d0
	RW	2(a2),d0
	ARG	1,d0
	lea	$cf76(a5),a0
	RW	(a0,d4.l),d0
	ARG	2,d0
	ASK	$88c2,3
	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	VM_COPY,2
	clr.l	(a1)
	lea	$cf88(a5),a0
	clr.w	(a0,d4.l)
.e:	clr.l	(a2)
	lea	$cf76(a5),a0
	clr.w	(a0,d4.l)
	rts
; A9 : 1 if the player's ship has more than half its class's hull - 1
op_a9:	RW	$468b(a5),d3			; p
	move.w	d3,d0
	add.w	#$4b3c,d0
	and.l	#$ffff,d0
	move.b	(a5,d0.l),d0
	ext.w	d0
	muls.w	#$f3,d0
	add.w	#$14e2,d0
	and.l	#$ffff,d0
	RW	(a5,d0.l),d1
	asr.w	#1,d1
	ext.l	d1
	subq.l	#1,d1				; full - 1
	add.w	d3,d3
	add.w	#$6306,d3
	and.l	#$ffff,d3
	RW	(a5,d3.l),d0
	ext.l	d0
	cmp.l	d1,d0
	sge	d0
	and.w	#1,d0
	bra	vm_push
op_b3:	bsr	vm_pop
	move.w	d0,d3				; y
	bsr	vm_pop
	move.w	d0,d4				; x
	bsr	vm_pop
	WW	d0,$ceda(a5)
	bsr	vm_textof
	RW	$cf30(a5),d0
	ARG	0,d0
	RW	$cf32(a5),d0
	ARG	1,d0
	RW	$cede(a5),d0
	ARG	2,d0
	ARGDS	3
	ASK	$4c5b1,4
	ARG	0,d4
	ARG	1,d3
	ARG	2,#4
	RW	$cede(a5),d0
	ARG	3,d0
	ASK	$4afb7,4
	rts
op_a6:	bsr	vm_fetch
	move.w	d0,d3
	bsr	vm_textof
	tst.b	VM_SKIP(a5)
	bne	.r
	ARG	0,d3
	RW	$cf30(a5),d0
	ARG	1,d0
	RW	$cf32(a5),d0
	ARG	2,d0
	ASK	$4cf93,3
.r:	rts
op_b1:	bsr	vm_fetchw
	move.w	d0,d3
	tst.w	$9512(a5)
	beq	.r
	RW	$9512(a5),d0
	ARG	0,d0
	ARG	1,#$9bd9
	ARG	2,d3
	ASK	$23b6,3
	ASK	$4adb6,0
.r:	rts
; 7A : an object's script started again
op_7a:	bsr	vm_fetch
	ext.w	d0
	cmp.w	#3,d0
	bne	.k
	bra	vm_inc
.k:	bhi	.r
	tst.w	d0
	bmi	.r
	move.w	d0,d3				; k
	bsr	vm_peek
	move.w	d0,d2
	move.w	d3,d0
	bsr	vm_entry
	move.w	d0,d4				; off
	move.w	d1,d5				; seg
	lea	.hold(pc),a1
	move.w	(a1,d3.w*2),d0
	and.l	#$ffff,d0
	move.l	(a0),(a5,d0.l)
	bsr	vm_inc
	move.w	d4,d0
	or.w	d5,d0
	beq	vm_bad
	move.w	d4,d0
	move.w	d5,d1
	bsr	vm_lin
	move.l	a0,a1				; o
	sf	d6				; current
	RW	VM_OBJ0(a5,d3.w*4),d0
	cmp.w	d4,d0
	bne	.c
	RW	VM_OBJ0+2(a5,d3.w*4),d0
	cmp.w	d5,d0
	seq	d6
.c:	tst.w	d3
	bne	.pl
	tst.l	$10(a1)				; a sprite
	beq	.n
	move.l	$10(a1),$14(a1)
	tst.b	d6
	beq	.z
	tst.w	d7
	beq	vm_bad
.z:	clr.l	$10(a1)
.n:	tst.b	d6
	beq	.n2
	tst.w	d7
	bne	.n2
	OBJ	0
	move.l	$14(a0),-4(a4)
.n2:	move.l	$14(a1),$18(a1)
	clr.w	$22(a1)
	clr.w	$1c(a1)
	ARG	0,d4
	ARG	1,d5
	ASK	$501a5,2
	move.w	$49(a1),$47(a1)
	rts
.pl:	moveq	#2,d1				; src, dst
	moveq	#6,d2
	cmp.w	#1,d3
	beq	.p1
	moveq	#$b,d1
	moveq	#$f,d2
.p1:	tst.b	d6
	beq	.p2
	cmp.w	#1,d7
	bne	.p2
	move.w	d1,-(sp)
	lea	VM_OBJ0(a5,d3.w*4),a0
	bsr	vm_far
	move.w	(sp)+,d1
	move.l	(a0,d1.w),-4(a4)
.p2:	move.l	(a1,d1.w),(a1,d2.w)
.r:	rts
.hold:	dc.w	$93e1,$93e5,$93e9
; 7B : an object's count
op_7b:	tst.b	VM_SKIPPING(a5)
	beq	.go
	moveq	#2,d0
	bra	vm_adv
.go:	bsr	vm_fetch
	ext.w	d0
	bmi	.r
	cmp.w	#6,d0
	bhi	.r
	cmp.w	#2,d0
	beq	.skip
	cmp.w	#3,d0
	bne	.k
.skip:	bra	vm_inc
.k:	move.w	d0,d3
	cmp.w	#4,d3
	blo	.buf
	lea	.hold4(pc),a0
	move.w	-8(a0,d3.w*2),d0
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
	tst.l	(a0)
	beq	vm_bad
	bsr	vm_far
	moveq	#1,d0
	cmp.w	#4,d3
	bne	.c
	moveq	#$e,d0
.c:	clr.w	(a0,d0.w)
	rts
.buf:	tst.l	VM_OBJ1(a5,d3.w*4)
	beq	vm_bad
	lea	vm_lists,a0
	move.w	(a0,d3.w*4),d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	move.l	a0,a1
	bsr	vm_peek
	add.w	d0,d0
	RW	(a1,d0.w),d4			; v
	WW	d4,$ce52(a5)
	bsr	vm_inc
	lea	VM_OBJ1(a5,d3.w*4),a0
	bsr	vm_far
	move.l	a0,a1				; o
	moveq	#$e,d5				; count, buf
	moveq	#$10,d6
	tst.w	d3
	beq	.b
	moveq	#1,d5
	moveq	#3,d6
.b:	and.w	#$ff,d4
	ARG	0,d4
	RW	(a1,d6.w),d0
	ARG	1,d0
	RW	2(a1,d6.w),d0
	ARG	2,d0
	RW	(a1,d5.w),d0
	ARG	3,d0
	ASK	$4b341,4
	WW	d0,(a1,d5.w)
.r:	rts
.hold4:	dc.w	VM_OBJ1,VM_OBJ2,$9401
op_93:	bsr	vm_fetch
	ext.w	d0
	ARG	0,d0
	ASK	$4b626,1
	rts
op_96:	ASK	$4cf5a,0
	rts
op_98:	ASK	$1436f,0
	ARG	0,#$93be
	ARGDS	1
	ASK	$50550,2
	rts
op_86:	bsr	vm_pop
	move.b	d0,$93e0(a5)
	rts
op_97:	bsr	vm_fetch
	ARG	0,d0
	ARG	1,#$93c2
	ASK	$4b9be,2
	rts
op_af:	RW	$a83a(a5),d0
	and.l	#$ffff,d0
	add.l	#$10,d0
	move.l	d0,d3
	bsr	vm_fetch
	move.b	d0,(a5,d3.l)
	rts
op_b4:	bsr	vm_pop
	WW	d0,$a532(a5)
	rts
op_b7:	ARG	0,#$ce08
	ARG	1,#$b3f8
	ASK	VM_COPY,2
	rts
op_7d:	ASK	$4b28a,0
	rts
op_8d:	bsr	vm_pop
	WW	d0,VM_RATE(a5)
	rts
op_8e:	bsr	vm_pop
	WW	d0,$9405(a5)
	rts
op_95:	bsr	vm_fetch
	move.b	d0,$9688(a5)
	rts
op_9c:	moveq	#0,d0
	RW	$cf86(a5),d0
	bra	vm_push
op_9f:	bsr	vm_pop
	move.b	d0,$93bd(a5)
	rts
op_a1:	ARG	0,#$9bf6
	ASK	$4d22f,1
	ASK	$4adb6,0
	rts
op_a3:	move.b	$bc(a5),d0
	ext.w	d0
	bra	vm_push
op_b5:	bsr	vm_pop
	ARG	0,d0
	ASK	$4b135,1
	rts
op_b6:	ARG	0,#$93a5
	ARGDS	1
	ASK	$50550,2
	rts
op_9b:	RW	$b402(a5),d0
	addq.w	#1,d0
	bra	vm_push
op_9e:	bsr	vm_fetch
	move.b	d0,$93d8(a5)
	rts

; --- the head (0x4d408), after each op that does not return ----------------------------------------------
vm_head:
	tst.b	VM_DONE(a5)
	beq	.d
	move.b	#1,VM_SKIP(a5)
.d:	tst.b	VM_SKIP(a5)
	bne	.sk
	tst.b	VM_SKIPPING(a5)
	beq	.go
.sk:	tst.b	VM_SKIP(a5)			; skipping : a key or a button released : no more
	beq	.r
	ARG	0,#-1
	ASK	$120cd,1
	tst.w	d0
	beq	.r
	ASK	$1168b,0
	ARG	0,#5
	ASK	$12330,1
	tst.w	d0
	bne	.un
	ARG	0,#2
	ASK	$12330,1
	tst.w	d0
	beq	.r
.un:	clr.b	VM_SKIP(a5)
.r:	moveq	#-1,d0
	rts
.go:
	ifd	VM_QUICK			; (the program's : sc_idle : Z = 1 : the same tick as the last poll, that gave nothing)
	bsr	sc_idle
	beq	.seq
	endc
	ARG	0,#-1
	ASK	$120cd,1
	tst.w	d0
	beq	.seq
	bsr	vm_events
	tst.w	d0
	beq	.end
.seq:	cmp.w	#2,d7
	bne	.r
	ifd	VM_QUICK
	OBJ	2
	tst.w	$17(a0)				; (no wait left : nothing to end)
	beq	.s2
	endc
	bsr	vm_seqend
	bsr	vm_cmp
	bge	.s2
	OBJ	2
	clr.w	$17(a0)
.s2:	tst.b	VM_SKIP(a5)			; (a key just skipped : its wait over)
	beq	.r
	OBJ	2
	clr.w	$17(a0)
	bra	.r
.end:	rts					; (d0 0 : the run returns 0)

; vm_events (0x4d43c) : an input event waiting -> d0.w : 0 the run ends (Escape), else -1. A key 1-5 (scan codes 2-6) :
; 9618 ; else (W[738] 0) a key down or a button : the scene skipped (0x4cb80, 0x4b626(-1)) ; the flag 1801:1BA (Escape) :
; 0x4bdc8, 9619 0, skip and end, the flag 0, the end ; else 0x4b28a (its release), CF86, 9616, 9614 0, skip, the next image now.
VM_END_KEY	equ	$181ca				; (linear : 1801:1BA)
vm_events:
	ASK	$1168b,0
	ARG	0,#4
	ASK	$12330,1
	WW	d0,$cf34(a5)
	tst.w	d0
	beq	.n
	and.l	#$ffff,d0
	addq.l	#4,d0
	RW	(a5,d0.l),d0			; its scan code
	cmp.w	#$11,d0
	beq	vm_bad
	cmp.w	#$19,d0
	beq	vm_bad
	subq.w	#2,d0
	cmp.w	#4,d0
	bhi	.n
	add.b	d0,d0
	move.b	d0,$9618(a5)
	bra	.r
.n:	tst.w	$738(a5)
	bne	.r
	ARG	0,#4
	ASK	$12330,1
	tst.w	d0
	bne	.key
	ARG	0,#1
	ASK	$12330,1
	tst.w	d0
	beq	.r
.key:	ASK	$4cb80,0
	ARG	0,#-1
	ASK	$4b626,1
	move.l	pc_base,a0
	tst.b	VM_END_KEY(a0)
	beq	.skip
	ASK	$4bdc8,0
	clr.b	$9619(a5)
	move.b	#1,VM_SKIP(a5)
	move.b	#1,VM_DONE(a5)
	move.l	pc_base,a0
	clr.b	VM_END_KEY(a0)
	moveq	#0,d0
	rts
.skip:	ASK	$4b28a,0
	clr.w	$cf86(a5)
	clr.w	$9616(a5)
	clr.w	$9614(a5)
	move.b	#1,VM_SKIP(a5)
	bsr	vm_pair				; (the clock : its high word read first)
	WL	d0,VM_NEXT_FRAME(a5)
.r:	moveq	#-1,d0
	rts

; --- the table of the ops -------------------------------------------------------------------------------
	section	data
vm_ops:
	dc.l	op_00,op_01,op_02,op_03,op_04,op_05,op_06,op_07,op_08,op_09,op_0a,op_0b,op_0c,op_0d,op_0e,op_0f
	dc.l	op_10,op_10,op_10,op_10,op_10,op_10,op_10,op_17,op_18,op_19,op_1a,op_1b,op_1c,op_07,op_1e,op_1f
	dc.l	op_20,op_21,op_22,op_23,op_24,op_25,op_26,op_27,op_28,op_29,op_2a,op_2b,op_2c,op_2d,op_2e,op_2f
	dc.l	op_30,op_31,op_32,op_33,op_34,op_35,op_36,op_37,op_38,op_39,op_3a,op_3b,op_3c,op_3d,op_3e,op_3f
	dc.l	op_40,op_41,op_42,op_43,op_44,op_45,op_46,op_47,op_48,op_49,op_4a,op_4b,op_4c,op_4d,op_4e,op_4f
	dc.l	op_50,op_51,op_52,op_53,op_54,op_55,op_56,op_57,op_58,op_59,op_5a,op_5b,op_5c,op_5d,op_5e,op_5f
	dc.l	op_60,op_61,op_62,op_63,op_64,op_65,op_66,op_67,op_68,op_69,op_6a,op_6b,op_6c,op_6d,op_6e,op_6f
	dc.l	op_70,op_71,vm_bad,vm_bad,op_74,op_75,vm_bad,op_77,op_78,op_79,op_7a,op_7b,op_7c,op_7d,op_7e,op_7f
	dc.l	op_80,op_81,op_82,op_83,op_84,op_85,op_86,op_87,op_88,op_89,op_8a,op_8b,op_8c,op_8d,op_8e,op_8f
	dc.l	op_90,op_91,op_92,op_93,op_94,op_95,op_96,op_97,op_98,op_99,op_9a,op_9b,op_9c,op_9d,op_9e,op_9f
	dc.l	vm_bad,op_a1,op_a2,op_a3,op_a4,op_a5,op_a6,op_a7,op_a8,op_a9,op_aa,op_ab,op_ac,op_ad,op_ae,op_af
	dc.l	op_b0,op_b1,op_b2,op_b3,op_b4,op_b5,op_b6,op_b7,op_b8,op_b9
	section	bss
vm_bpn:		ds.w	1			; bp (near, DS)
vm_ret:		ds.w	1
vm_op:		ds.w	1
	section	text
