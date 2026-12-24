; oplt68.s - src/opl68.i (the TT's OPL2 on the 68030) against the model opl2.Tt : the case of build/data/oplt68.bin
; (tools-py/wc/test_opl68.py case : the writes before each block of O68_EG samples) ; the sums go to C:\OPLT68.BIN, after
; the time of the whole in ticks of 200 Hz and the number of samples (test_opl68.py compare ; scripts/opl68_test.sh).

MACH_TARGETS	equ	12		; Falcon and TT
	include	"falcon.i"

OUT_MAX		equ	400000		; samples

main:
	move.b	#1,$3e0.w
	bsr	opl68_init
	beq	.x
	move.b	#2,$3e0.w
	lea	case,a4
	lea	out_buf+8,a6
	move.l	(a4)+,d7		; blocks
	move.l	$4ba.w,d5
	bra.s	.b2
.b:	move.w	(a4)+,d6		; the writes before it
	bra.s	.w2
.w:	move.w	(a4)+,d0
	bsr	opl68_write
.w2:	dbra	d6,.w
	moveq	#O68_EG,d0
	bsr	opl68_raw
	lea	4*O68_EG(a6),a6
.b2:	subq.l	#1,d7
	bpl.s	.b
	move.l	$4ba.w,d0
	sub.l	d5,d0
	move.l	d0,out_buf
	move.l	a6,d0
	sub.l	#out_buf+8,d0
	lsr.l	#2,d0
	move.l	d0,out_buf+4
	move.b	#3,$3e0.w
	clr.w	-(sp)			; Fcreate("OPLT68.BIN")
	pea	name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.x
	move.w	d0,d7
	pea	out_buf			; Fwrite
	move.l	a6,d0
	sub.l	#out_buf,d0
	move.l	d0,-(sp)
	move.w	d7,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d7,-(sp)		; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.x:	rts

	include	"opl68.i"
	section	data
name:	dc.b	"OPLT68.BIN",0
	even
case:	incbin	"oplt68.bin"
	section	bss
out_buf:	ds.l	2+OUT_MAX
