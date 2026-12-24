; oplt.s - src/opl.a56 (the OPL2's synthesis on the DSP) against the model opl2.Light : the case of build/data/oplt.bin
; (tools-py/wc/test_opl.py case : the tables, the writes before each block) ; the samples go to C:\OPLT.BIN, with the
; time of OPLT_BENCH blocks without output, in ticks of 200 Hz (test_opl.py compare ; scripts/opl_test.sh).

	include	"falcon.i"

HOST_ISR	equ	$ffffa202
HOST_DATA	equ	$ffffa204
OPLT_BENCH	equ	15365		; (10 s of samples)
OPLT_WORST	equ	3073		; (2 s : the worst block, opl.a56 command 6)

main:
	move.b	#1,$3e0.w		; (progress, scripts/memtrace.sh : stage, blocks done)
	clr.w	-(sp)			; Dsp_ExecBoot(loader), then the program through the host port
	move.l	#512,-(sp)
	pea	chargeur
	move.w	#110,-(sp)
	trap	#14
	lea	12(sp),sp
	clr.b	$ffffa200.w
	lea	prog,a0
	move.w	#DSP_OPL_WORDS-1,d1
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	bsr	dsp_write
	dbra	d1,.c
	moveq	#3,d0
	bsr	dsp_write
	move.b	#2,$3e0.w
	lea	case,a4
	moveq	#1,d0			; the tables
	bsr	dsp_write
	move.l	(a4)+,d7
	subq.l	#1,d7
.t:	move.l	(a4)+,d0
	bsr	dsp_write
	subq.l	#1,d7
	bpl.s	.t
	move.b	#3,$3e0.w
	lea	out_buf+16,a3
	move.l	(a4)+,d7		; blocks
	bra.s	.b2
.b:	move.w	(a4)+,d6		; the writes before it
	bra.s	.w2
.w:	moveq	#2,d0
	bsr	dsp_write
	moveq	#0,d0
	move.w	(a4)+,d0
	bsr	dsp_write
.w2:	dbra	d6,.w
	moveq	#3,d0
	bsr	dsp_write
	moveq	#16-1,d6
.r:	bsr	dsp_read
	lsl.l	#8,d0			; (24 signed bits)
	asr.l	#8,d0
	move.l	d0,(a3)+
	dbra	d6,.r
.b2:	addq.l	#1,$3e4.w
	subq.l	#1,d7
	bpl.s	.b
	move.b	#4,$3e0.w
	moveq	#4,d0			; the bench
	bsr	dsp_write
	move.l	#OPLT_BENCH,d0
	bsr	dsp_write
	move.l	$4ba.w,d5
	bsr	dsp_read
	move.l	$4ba.w,d0
	sub.l	d5,d0
	move.l	d0,out_buf
	move.l	#OPLT_BENCH,out_buf+4
	moveq	#6,d0			; the worst block
	bsr	dsp_write
	move.l	#OPLT_WORST,d0
	bsr	dsp_write
	move.l	$4ba.w,d5
	bsr	dsp_read
	move.l	$4ba.w,d0
	sub.l	d5,d0
	move.l	d0,out_buf+8
	move.l	#OPLT_WORST,out_buf+12
	move.b	#5,$3e0.w
	clr.w	-(sp)			; Fcreate("OPLT.BIN")
	pea	name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.x
	move.w	d0,d7
	pea	out_buf			; Fwrite
	move.l	a3,d0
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

dsp_write:
.w:	btst	#1,HOST_ISR.w
	beq.s	.w
	move.l	d0,HOST_DATA.w
	rts
dsp_read:
	move.l	#120000000,d4		; (a limit : the bench can last)
.w:	btst	#0,HOST_ISR.w
	bne.s	.o
	subq.l	#1,d4
	bne.s	.w
	moveq	#-1,d0
	rts
.o:	move.l	HOST_DATA.w,d0
	and.l	#$ffffff,d0
	rts

	include	"loader_dsp.i"
	include	"opl_dsp.i"

	section	data
name:	dc.b	"OPLT.BIN",0
	even
chargeur:	incbin	"loader.boot"
	dcb.b	(512-DSP_LOADER_BOOT_WORDS)*3,0
	even
prog:	incbin	"opl.dsp"
	even
case:	incbin	"oplt.bin"

	section	bss
out_buf:	ds.b	4000000
