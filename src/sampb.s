; sampb.s - SAMPB.PRG : the cost of the sampler (src/sam.a56) : NV voices (-DNV=n, default 24) of 8-bit samples streamed to
; the DSP at each tick of Timer A (59.94 Hz, the game's), resampled and mixed there, heard on the DAC (24 585 Hz ; -DRATE16 :
; 16 390 Hz). Every voice plays all the time (the worst case : a loop of 4 096 bytes, a triangle wave, its own pitch,
; at 12 500 Hz's pace and up to a fifth above, its own pan). The measure : the 68030's spare time (a counting loop) and the
; DSP's (its idle loops, sent at each tick), with the voices against with none, MEASURE_S seconds each ; the result on the
; screen at the exit, a key, and in its own NAME.TXT (SAMPB24.TXT...). docs/hardware-tests.md S. The samples go as they are, 2 bytes a word
; (move.w to the port's two low bytes : the port is 8 bits wide, a move.l costs 4 accesses for 3 bytes) ; -DNOPOLL : a voice's
; words without waiting for the port (the DSP waits for them in a loop faster than the 68030's) ; -DSINK : the voices' words
; to RAM, the DSP told none (the 68030's own cost). The DSP's waits for a voice's words are counted as used.

	include	"falcon.i"

HOST_ISR	equ	$ffffa202
HOST_DATA	equ	$ffffa204
	ifnd	NV
NV		equ	24
	endc
	ifnd	MEASURE_S
MEASURE_S	equ	5
	endc
	ifd	RATE16
OUT_RATE	equ	16390
OUT_PRESC	equ	5		; 25.175 MHz / 256 / (5 + 1)
	else
OUT_RATE	equ	24585
OUT_PRESC	equ	3		; 25.175 MHz / 256 / (3 + 1)
	endc
LOOP		equ	4096		; bytes of a voice's loop (then 2 048 more : no wrap in a tick)
TAIL		equ	2048
; a voice (68030) :
VC_POS		equ	0		; long : byte in its loop
VC_FRAC		equ	4		; long : the position's fraction, 16 bits
VC_STEP		equ	8		; long : bytes a frame, 0.16 (12 500 / OUT_RATE x 2^(k / 12))
VC_VL		equ	12		; long : left volume (24-bit fraction)
VC_VR		equ	16
VC_DATA		equ	20		; long : its bytes
VC_SIZE		equ	24

main:
	move.w	#1,exit_wait
	bsr	make_voices
	bsr	dsp_start
	move.w	#1,sb_on		; (the ticks : no voice first, the warm-up)
	clr.w	sb_nv
	bsr	timer_on
	move.l	$4ba.w,d1
	add.l	#200,d1
.wu:	cmp.l	$4ba.w,d1
	bhi.s	.wu
	clr.w	sb_nv			; (1) no voice : the spare time of both
	bsr	measure
	move.l	d7,base_cpu
	move.l	sb_idle,base_dsp
	move.l	sb_words,base_words
	move.w	#NV,sb_nv		; (2) the voices
	bsr	measure
	move.l	d7,nv_cpu
	move.l	sb_idle,nv_dsp
	move.l	sb_words,nv_words
	move.l	sb_maxn,nv_maxn
	bsr	timer_off
	bsr	dsp_stop
	bsr	report
	rts

; MEASURE_S seconds : d7 = loops of the 68030 ; sb_idle = the DSP's idle loops, sb_words = words sent
measure:
	move.l	$4ba.w,d1		; (from a tick of 200 Hz)
.s:	cmp.l	$4ba.w,d1
	beq.s	.s
	move.w	sr,-(sp)
	or.w	#$0700,sr
	clr.l	sb_idle
	clr.l	sb_words
	clr.l	sb_maxn
	move.w	(sp)+,sr
	move.l	$4ba.w,d1
	add.l	#MEASURE_S*200,d1
	moveq	#0,d7
.l:	addq.l	#1,d7
	cmp.l	$4ba.w,d1
	bhi.s	.l
	rts

; the voices : triangle waves (amplitude 100), their pitches spread over a fifth, pans across
make_voices:
	lea	voices,a0
	lea	wave,a1
	moveq	#0,d6			; voice k
.v:	move.l	a1,VC_DATA(a0)
	clr.l	VC_POS(a0)
	clr.l	VC_FRAC(a0)
	move.l	d6,d0			; step : 12 500 / OUT_RATE x (1 + k / (2 NV)) : up to 1.5
	add.l	#2*NV,d0
	mulu.l	#12500*65536/OUT_RATE,d0
	divu.l	#2*NV,d0
	move.l	d0,VC_STEP(a0)
	move.l	d6,d0			; pan : vl = (NV - 1 - k) / NV, vr = (k + 1) / NV, x 1/16
	move.l	#NV-1,d1
	sub.l	d0,d1
	mulu.l	#$80000/NV,d1
	move.l	d1,VC_VL(a0)
	addq.l	#1,d0
	mulu.l	#$80000/NV,d0
	move.l	d0,VC_VR(a0)
	moveq	#0,d1			; its triangle : period 32 + 8 k bytes
	move.w	d6,d2
	lsl.w	#3,d2
	add.w	#32,d2
	move.w	#LOOP+TAIL-1,d3
	moveq	#0,d4			; phase
.t:	move.w	d4,d0
	mulu.w	#400,d0
	divu.w	d2,d0			; 0 .. 400
	sub.w	#200,d0
	bpl.s	.p
	neg.w	d0			; |.| : 200 .. 0 .. 200
.p:	sub.w	#100,d0			; -100 .. 100
	move.b	d0,(a1)+
	addq.w	#1,d4
	cmp.w	d2,d4
	blo.s	.n
	moveq	#0,d4
.n:	dbra	d3,.t
	lea	VC_SIZE(a0),a0
	addq.w	#1,d6
	cmp.w	#NV,d6
	blo	.v
	rts

; the matrix (DSP -> DAC), the loader, sam.a56
dsp_start:
	lea	matrix,a0
	move.w	$ffff8930.w,(a0)+
	move.w	$ffff8932.w,(a0)+
	move.w	$ffff8934.w,(a0)+
	move.w	$ffff8936.w,(a0)+
	move.w	$ffff8938.w,(a0)+
	move.w	$ffff893a.w,(a0)+
	move.w	$ffff8920.w,(a0)+
	move.w	#$0091,$ffff8930.w	; source : the DSP's transmitter, 25 MHz, no handshake
	move.w	#$2000,$ffff8932.w	; destination : the DAC <- the DSP
	move.b	#OUT_PRESC,$ffff8935.w
	move.b	#2,$ffff8937.w
	clr.w	$ffff8920.w
	clr.b	$ffff8939.w
	clr.w	$ffff893a.w
	clr.w	-(sp)			; Dsp_ExecBoot(loader, 512 words), then the program
	move.l	#512,-(sp)
	pea	loader
	move.w	#110,-(sp)
	trap	#14
	lea	12(sp),sp
	clr.b	$ffffa200.w
	lea	prog,a0
	move.w	#DSP_SAM_WORDS-1,d1
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	bsr	put
	dbra	d1,.c
	moveq	#3,d0			; (the loader : the end, run it)
	bsr	put
	rts
put:	btst	#1,HOST_ISR.w
	beq.s	put
	move.l	d0,HOST_DATA.w
	rts
vput:					; (a voice's word : SINK, to RAM)
	ifd	SINK
	move.l	d0,sink
	rts
	else
	bra	put
	endc
get:	btst	#0,HOST_ISR.w
	beq.s	get
	move.l	HOST_DATA.w,d0
	and.l	#$ffffff,d0
	rts

dsp_stop:
	moveq	#2,d0
	bsr	put
	lea	matrix,a0
	move.w	(a0)+,$ffff8930.w
	move.w	(a0)+,$ffff8932.w
	move.w	(a0)+,$ffff8934.w
	move.w	(a0)+,$ffff8936.w
	move.w	(a0)+,$ffff8938.w
	move.w	(a0)+,$ffff893a.w
	move.w	(a0)+,$ffff8920.w
	rts

timer_on:
	move.l	$134.w,old_ta
	pea	tick			; Xbtimer(Timer A, prescaler 200, 205 : 59.94 Hz)
	move.w	#205,-(sp)
	move.w	#7,-(sp)
	clr.w	-(sp)
	move.w	#31,-(sp)
	trap	#14
	lea	12(sp),sp
	rts
timer_off:
	move.w	#13,-(sp)		; Jdisint(Timer A)
	move.w	#26,-(sp)
	trap	#14
	addq.l	#4,sp
	move.l	old_ta,$134.w
	rts

; Timer A : a tick of the sampler
tick:	movem.l	d0-d7/a0-a3,-(sp)
	tst.w	sb_on
	beq	.f
	moveq	#1,d0
	bsr	put
	bsr	get			; the DSP's idle loops since the last tick
	add.l	d0,sb_idle
	bsr	get			; N frames
	move.l	d0,d6
	cmp.l	sb_maxn,d0
	bls.s	.mx
	move.l	d0,sb_maxn
.mx:	moveq	#0,d0
	move.w	sb_nv,d0
	ifd	SINK
	moveq	#0,d0
	endc
	bsr	put
	moveq	#1,d5			; (words sent)
	move.w	sb_nv,d7
	beq	.e
	subq.w	#1,d7
	lea	voices,a2
.v:	move.l	VC_STEP(a2),d0		; step : integer, fraction (24 bits)
	clr.w	d0
	swap	d0
	bsr	vput
	move.l	VC_STEP(a2),d0
	lsl.l	#8,d0
	and.l	#$ffffff,d0
	bsr	vput
	move.l	VC_FRAC(a2),d0
	lsl.l	#8,d0
	bsr	vput
	move.l	VC_VL(a2),d0
	bsr	vput
	move.l	VC_VR(a2),d0
	bsr	vput
	move.l	VC_STEP(a2),d1		; C = (frac + step N) >> 16 ; the new fraction
	mulu.l	d6,d1
	add.l	VC_FRAC(a2),d1
	moveq	#0,d0
	move.w	d1,d0
	move.l	d0,VC_FRAC(a2)
	clr.w	d1
	swap	d1
	move.l	d1,d0
	bsr	vput
	addq.l	#8,d5
	move.l	VC_POS(a2),d2
	move.l	d2,d3
	add.l	d1,d3			; (the next position, in its loop)
	cmp.l	#LOOP,d3
	blo.s	.lp
	sub.l	#LOOP,d3
.lp:	move.l	d3,VC_POS(a2)
	move.l	VC_DATA(a2),a0		; its words from the one holding its first byte : W = (phase + C + 3) / 2
	moveq	#1,d0
	and.l	d2,d0			; phase
	add.l	d0,d1
	bsr	vput
	sub.l	d0,d2
	add.l	d2,a0
	addq.l	#3,d1
	lsr.l	#1,d1
	add.l	d1,d5
	move.l	d1,d0			; W
	bsr	vput
	subq.w	#1,d1
	lea	HOST_DATA+2.w,a1	; (the port's two low bytes)
	ifd	SINK
	lea	sink,a1
	endc
	ifd	NOPOLL
.w:	move.w	(a0)+,(a1)		; (the DSP is waiting in its loop, faster than this one)
	dbra	d1,.w
	else
	lea	HOST_ISR.w,a3
.w:	btst	#1,(a3)
	beq.s	.w
	move.w	(a0)+,(a1)
	dbra	d1,.w
	endc
	lea	VC_SIZE(a2),a2
	dbra	d7,.v
.e:	add.l	d5,sb_words
.f:	movem.l	(sp)+,d0-d7/a0-a3
	bclr	#5,$fffffa0f.w		; (Timer A : end of interrupt)
	rte

; the result : exit_msg and NAME.TXT
report:
	lea	sb_text,a0
	move.l	a0,exit_msg
	lea	t_head(pc),a1
	bsr	.s
	move.l	#NV,d0
	bsr	utoa
	lea	t_head2(pc),a1
	bsr	.s
	move.l	#OUT_RATE,d0
	bsr	utoa
	lea	t_cpu(pc),a1		; the 68030 : (base - nv) / base, in tenths of %
	bsr	.s
	move.l	base_cpu,d0
	move.l	nv_cpu,d1
	bsr	.pct
	lea	t_dsp(pc),a1
	bsr	.s
	move.l	base_dsp,d0
	move.l	nv_dsp,d1
	bsr	.pct
	lea	t_words(pc),a1		; words a second
	bsr	.s
	move.l	nv_words,d0
	divu.l	#MEASURE_S,d0
	bsr	.long
	lea	t_n(pc),a1
	bsr	.s
	move.l	nv_maxn,d0
	bsr	utoa
	lea	t_raw(pc),a1		; the raw counts
	bsr	.s
	move.l	base_cpu,d0
	bsr	.long
	move.b	#' ',(a0)+
	move.l	nv_cpu,d0
	bsr	.long
	move.b	#' ',(a0)+
	move.l	base_dsp,d0
	bsr	.long
	move.b	#' ',(a0)+
	move.l	nv_dsp,d0
	bsr	.long
	move.b	#13,(a0)+
	move.b	#10,(a0)+
	clr.b	(a0)
	move.l	a0,d0			; NAME.TXT
	lea	sb_text,a0
	sub.l	a0,d0
	move.l	d0,d6
	clr.w	-(sp)
	pea	name(pc)
	move.w	#60,-(sp)		; Fcreate
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.nf
	move.w	d0,d5
	pea	sb_text
	move.l	d6,-(sp)
	move.w	d5,-(sp)
	move.w	#64,-(sp)		; Fwrite
	trap	#1
	lea	12(sp),sp
	move.w	d5,-(sp)
	move.w	#62,-(sp)		; Fclose
	trap	#1
	addq.l	#4,sp
.nf:	rts
.s:	move.b	(a1)+,(a0)+
	bne.s	.s
	subq.l	#1,a0
	rts
.pct:	tst.l	d0			; (d0 - d1) / d0 in tenths of %, "x.y %"
	beq.s	.z
	sub.l	d0,d1
	neg.l	d1
	bpl.s	.pp
	moveq	#0,d1
.pp:	mulu.l	#1000,d2:d1		; (64 bits : the counts reach 40 millions)
	divu.l	d0,d2:d1
	move.l	d1,d0
	divu.w	#10,d0
	move.l	d0,d2
	bsr	utoa
	move.b	#'.',(a0)+
	swap	d2
	add.b	#'0',d2
	move.b	d2,(a0)+
	move.b	#' ',(a0)+
	move.b	#'%',(a0)+
	rts
.z:	move.b	#'?',(a0)+
	rts
.long:	movem.l	d1-d2/a1,-(sp)		; d0.l in decimal
	lea	ltmp+12,a1
.ld:	move.l	d0,d1
	divul.l	#10,d2:d1		; (d1 = d0 / 10, d2 = rest)
	add.b	#'0',d2
	move.b	d2,-(a1)
	move.l	d1,d0
	bne.s	.ld
.lc:	move.b	(a1)+,(a0)+
	cmp.l	#ltmp+12,a1
	bne.s	.lc
	movem.l	(sp)+,d1-d2/a1
	rts

t_head:		dc.b	"MEASURE sampler (sam.a56) : ",0
t_head2:	dc.b	" voices, out at ",0
t_cpu:		dc.b	" Hz",13,10,"MEASURE 68030 used : ",0
t_dsp:		dc.b	13,10,"MEASURE DSP used   : ",0
t_words:	dc.b	13,10,"MEASURE words a second to the DSP : ",0
t_n:		dc.b	13,10,"MEASURE frames a tick at most : ",0
t_raw:		dc.b	13,10,"MEASURE counts (68030 base, voices ; DSP base, voices) : ",0
name:						; (each variant its own file : no renaming on the card)
	ifd	RATE16
		dc.b	"SAMPB16L.TXT",0
	else
	ifnd	NOPOLL
		dc.b	"SAMPB24P.TXT",0
	else
	if	NV=16
		dc.b	"SAMPB16.TXT",0
	else
		dc.b	"SAMPB24.TXT",0
	endif
	endif
	endif
	even

	include	"sam_dsp.i"
	include	"loader_dsp.i"
	section	data
loader:		incbin	"loader.boot"
	dcb.b	(512-DSP_LOADER_BOOT_WORDS)*3,0
	even
prog:		incbin	"sam.dsp"
	even
	section	bss
voices:		ds.b	VC_SIZE*NV
wave:		ds.b	(LOOP+TAIL)*NV
matrix:		ds.w	7
old_ta:		ds.l	1
sb_on:		ds.w	1
sb_nv:		ds.w	1
sb_idle:	ds.l	1
sb_words:	ds.l	1
sb_maxn:	ds.l	1
base_cpu:	ds.l	1
base_dsp:	ds.l	1
base_words:	ds.l	1
nv_cpu:		ds.l	1
nv_dsp:		ds.l	1
nv_words:	ds.l	1
nv_maxn:	ds.l	1
sb_text:		ds.b	512
ltmp:		ds.b	12
sink:		ds.l	1
