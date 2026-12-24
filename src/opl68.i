; Copyright (C) 2026 plageman75. Licence : GNU LGPL, version 2.1 or later (LICENSE-LGPL), not the MIT licence of the rest.
; From opl2.py (its envelope written after reading Nuked OPL3, Copyright (C) 2013-2020 Nuke.YKT, LGPL 2.1 or later).
; opl68.i - the OPL2 on the 68030, for the TT (no DSP) : tools-py/wc/opl2.py's Tt, to the bit (scripts/opl68_test.sh). 9 channels
; of 2 operators at O68_RATE (12 517 Hz : the TT's DMA sound). Every O68_EG samples (opl68_eg) : the envelopes, tremolo, vibrato,
; key ons, each operator's attenuation (<< 3), wave table and phase's increment, as Light ; then per channel over the block : the
; phases (32 bits : 10 of index on top), the log-sine of the phase (o68_logw : sign << 15 | log), the attenuation added, the
; exponential (o68_expt : 64 K words, made at the first opl68_init) ; no multiplication. A channel whose two operators are at
; O68_SILENT or more : not computed (its phases moved, its feedback cleared).
; opl68_init (Z : no memory for the table), opl68_write (d0.w = register << 8 | value), opl68_block (a4 : O68_EG sums, longs),
; opl68_raw (the test : d0.w samples, a6 : their sums).

	include	"opl68tab.i"

QO_AM	equ	0		; operator (bytes unless said)
QO_VIB	equ	1
QO_EGT	equ	2
QO_KSR	equ	3
QO_MULT	equ	4		; word
QO_KSL	equ	6
QO_TL	equ	7
QO_AR	equ	8
QO_DR	equ	9
QO_SL	equ	10
QO_RR	equ	11
QO_WF	equ	12
QO_KEY	equ	13
QO_GEN	equ	14		; 0 attack, 1 decay, 2 sustain, 3 release
QO_KSLV	equ	16		; word
QO_LEV	equ	20		; long : 9.12 bits
QO_SIZE	equ	24
QC_PM	equ	0		; channel : the synthesis's fields (the modulator's, the carrier's) : phases << 8, increments << 8
QC_IM	equ	4
QC_PK	equ	8
QC_IK	equ	12
QC_WM	equ	16		; wave tables (o68_logw + wave x 2048)
QC_WK	equ	20
QC_AM	equ	24		; attenuations << 3 (words)
QC_AK	equ	26
QC_FBV	equ	28		; the feedback of the next sample, the modulator's last output (adjacent words)
QC_PREV	equ	30
QC_FBS	equ	32		; 9 - fb, 0 : none (taken at each update)
QC_CN	equ	34		; the connection (taken at each update)
QC_FNUM	equ	36		; word
QC_BLOCK	equ	38
QC_KSV	equ	39
QC_FB	equ	40
QC_CONN	equ	41
QC_OPS	equ	42		; the two operators
QC_SIZE	equ	QC_OPS+2*QO_SIZE

	section	text
opl68_init:
	movem.l	d0-d7/a0-a2,-(sp)
	tst.l	o68_expt
	bne.s	.t
	move.w	#3,-(sp)			; Mxalloc(128 KB, any memory)
	move.l	#131072,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq	.f
	add.l	#65536,d0			; (indexed by a signed word : sign << 15 | level)
	move.l	d0,o68_expt
	move.l	d0,a0
	lea	o68_exp,a1
	moveq	#0,d1
	move.w	#$ffff,d5
.g:	move.w	d1,d2				; level, at most 1FFF
	and.w	#$7fff,d2
	cmp.w	#$1fff,d2
	bls.s	.g1
	move.w	#$1fff,d2
.g1:	move.w	d2,d3
	and.w	#$ff,d3
	moveq	#0,d4
	move.w	(a1,d3.w*2),d4
	add.l	d4,d4
	lsr.w	#8,d2
	lsr.l	d2,d4
	tst.w	d1
	bpl.s	.g2
	not.w	d4
.g2:	move.w	d4,(a0,d1.w*2)
	addq.w	#1,d1
	dbra	d5,.g
.t:	lea	o68_ch,a0
	move.w	#9*QC_SIZE/2-1,d0
.z:	clr.w	(a0)+
	dbra	d0,.z
	lea	o68_ch,a0
	moveq	#9-1,d0
.c:	move.l	#o68_logw,QC_WM(a0)
	move.l	#o68_logw,QC_WK(a0)
	move.w	#1023*8,QC_AM(a0)
	move.w	#1023*8,QC_AK(a0)
	lea	QC_OPS(a0),a1
	moveq	#2-1,d1
.o:	move.w	#1,QO_MULT(a1)
	move.b	#3,QO_GEN(a1)
	move.l	#$1ff<<12,QO_LEV(a1)
	lea	QO_SIZE(a1),a1
	dbra	d1,.o
	lea	QC_SIZE(a0),a0
	dbra	d0,.c
	clr.l	o68_clock
	clr.l	o68_tq
	clr.w	o68_left
	clr.b	o68_wse
.f:	movem.l	(sp)+,d0-d7/a0-a2
	tst.l	o68_expt
	rts

; d0.w = register << 8 | value (Opl2.write). Keeps every register.
opl68_write:
	movem.l	d0-d3/a0-a1,-(sp)
	moveq	#0,d1
	move.b	d0,d1				; value
	lsr.w	#8,d0				; register
	cmp.w	#1,d0
	bne.s	.n1
	and.b	#$20,d1
	move.b	d1,o68_wse
	bra	.x
.n1:	move.w	d0,d2
	and.w	#$e0,d2
	cmp.w	#$e0,d2
	beq.s	.op
	cmp.w	#$20,d0
	blo	.x
	cmp.w	#$a0,d0
	blo.s	.op
	cmp.w	#$a8,d0
	bls	.fl
	cmp.w	#$b0,d0
	blo	.x
	cmp.w	#$b8,d0
	bls	.fh
	cmp.w	#$c0,d0
	blo	.x
	cmp.w	#$c8,d0
	bls	.fc
	bra	.x
.op:	move.w	d0,d3				; an operator
	and.w	#$1f,d3
	lea	o68_opmap(pc),a0
	move.b	(a0,d3.w),d3
	bmi	.x
	ext.w	d3
	move.w	d3,d0
	lsr.w	#1,d0
	mulu.w	#QC_SIZE,d0
	lea	o68_ch,a0
	add.l	d0,a0
	lea	QC_OPS(a0),a1
	btst	#0,d3
	beq.s	.o0
	lea	QO_SIZE(a1),a1
.o0:	cmp.w	#$20,d2
	bne.s	.r4
	move.b	d1,d0
	lsr.b	#7,d0
	move.b	d0,QO_AM(a1)
	move.b	d1,d0
	lsr.b	#6,d0
	and.b	#1,d0
	move.b	d0,QO_VIB(a1)
	move.b	d1,d0
	lsr.b	#5,d0
	and.b	#1,d0
	move.b	d0,QO_EGT(a1)
	move.b	d1,d0
	lsr.b	#4,d0
	and.b	#1,d0
	move.b	d0,QO_KSR(a1)
	and.w	#15,d1
	lea	o68_mult,a0
	move.w	(a0,d1.w*2),QO_MULT(a1)
	bra	.x
.r4:	cmp.w	#$40,d2
	bne.s	.r6
	move.b	d1,d0
	lsr.b	#6,d0
	move.b	d0,QO_KSL(a1)
	and.b	#$3f,d1
	move.b	d1,QO_TL(a1)
	bra	.x
.r6:	cmp.w	#$60,d2
	bne.s	.r8
	move.b	d1,d0
	lsr.b	#4,d0
	move.b	d0,QO_AR(a1)
	and.b	#15,d1
	move.b	d1,QO_DR(a1)
	bra	.x
.r8:	cmp.w	#$80,d2
	bne.s	.re
	move.b	d1,d0
	lsr.b	#4,d0
	cmp.b	#15,d0
	bne.s	.r81
	moveq	#31,d0
.r81:	move.b	d0,QO_SL(a1)
	and.b	#15,d1
	move.b	d1,QO_RR(a1)
	bra	.x
.re:	tst.b	o68_wse				; (E0 : the waveform, if allowed)
	beq	.x
	and.b	#3,d1
	move.b	d1,QO_WF(a1)
	bra	.x
.fl:	sub.w	#$a0,d0				; the frequency's low byte
	mulu.w	#QC_SIZE,d0
	lea	o68_ch,a0
	add.l	d0,a0
	move.w	QC_FNUM(a0),d0
	and.w	#$300,d0
	or.w	d1,d0
	move.w	d0,QC_FNUM(a0)
	bsr.s	o68_freq
	bra.s	.x
.fh:	sub.w	#$b0,d0				; its high bits, the block, the key
	mulu.w	#QC_SIZE,d0
	lea	o68_ch,a0
	add.l	d0,a0
	move.w	QC_FNUM(a0),d0
	and.w	#$ff,d0
	move.w	d1,d2
	and.w	#3,d2
	lsl.w	#8,d2
	or.w	d2,d0
	move.w	d0,QC_FNUM(a0)
	move.b	d1,d0
	lsr.b	#2,d0
	and.b	#7,d0
	move.b	d0,QC_BLOCK(a0)
	bsr.s	o68_freq
	lsr.b	#5,d1
	and.b	#1,d1
	move.b	d1,QC_OPS+QO_KEY(a0)
	move.b	d1,QC_OPS+QO_SIZE+QO_KEY(a0)
	bra.s	.x
.fc:	sub.w	#$c0,d0				; feedback, connection
	mulu.w	#QC_SIZE,d0
	lea	o68_ch,a0
	add.l	d0,a0
	move.b	d1,d0
	lsr.b	#1,d0
	and.b	#7,d0
	move.b	d0,QC_FB(a0)
	and.b	#1,d1
	move.b	d1,QC_CONN(a0)
.x:	movem.l	(sp)+,d0-d3/a0-a1
	rts
; a0 = channel : its KSV, the operators' KSL value (Opl2.frequency). Uses d0, d2-d3.
o68_freq:
	moveq	#0,d0
	move.b	QC_BLOCK(a0),d0
	add.w	d0,d0
	move.w	QC_FNUM(a0),d2
	lsr.w	#8,d2
	lsr.w	#1,d2
	and.w	#1,d2
	or.w	d2,d0
	move.b	d0,QC_KSV(a0)
	move.w	QC_FNUM(a0),d2
	lsr.w	#6,d2
	lea	o68_ksl,a1
	move.w	(a1,d2.w*2),d2
	lsl.w	#2,d2
	moveq	#8,d3
	sub.b	QC_BLOCK(a0),d3
	lsl.w	#5,d3
	sub.w	d3,d2
	bpl.s	.p
	moveq	#0,d2
.p:	move.w	d2,QC_OPS+QO_KSLV(a0)
	move.w	d2,QC_OPS+QO_SIZE+QO_KSLV(a0)
	rts
o68_opmap:
	dc.b	0,2,4,1,3,5,-1,-1,6,8,10,7,9,11,-1,-1,12,14,16,13,15,17,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1
o68_kslsh:
	dc.b	8,1,2,0
	even

; The update of the envelopes (Tt.eg_update). Uses d0-d7/a0-a1.
opl68_eg:
	move.l	o68_clock,d0
	add.l	#O68_STEPQ,d0
	and.l	#$ffffff,d0
	move.l	d0,o68_clock
	moveq	#18,d1
	lsr.l	d1,d0
	and.w	#7,d0
	move.w	d0,d6				; vibrato's position
	move.l	o68_tq,d0
	add.l	#O68_STEPQ,d0
	cmp.l	#210<<14,d0
	blo.s	.t
	sub.l	#210<<14,d0
.t:	move.l	d0,o68_tq
	moveq	#14,d1
	lsr.l	d1,d0
	cmp.w	#105,d0
	blo.s	.t2
	neg.w	d0
	add.w	#210,d0
.t2:	lsr.w	#4,d0
	move.w	d0,d7				; tremolo
	lea	o68_ch,a0
	move.w	#9-1,o68_k
.ch:	moveq	#0,d0
	move.b	QC_CONN(a0),d0
	move.w	d0,QC_CN(a0)
	moveq	#0,d0
	move.b	QC_FB(a0),d0
	beq.s	.nf
	neg.w	d0
	add.w	#9,d0
.nf:	move.w	d0,QC_FBS(a0)
	lea	QC_OPS(a0),a1
	moveq	#0,d4				; operator 0, 1
.op:	move.l	QO_LEV(a1),d0
	move.b	QO_GEN(a1),d1
	tst.b	QO_KEY(a1)
	beq.s	.nk
	cmp.b	#3,d1
	bne.s	.gk
	moveq	#0,d1				; key on : attack, the phase from 0
	clr.l	(QC_PM,a0,d4.w*8)
	cmp.b	#15,QO_AR(a1)
	bne.s	.gk
	moveq	#0,d0
	bra.s	.gk
.nk:	moveq	#3,d1				; key off : release
.gk:	moveq	#0,d2				; the stage's rate
	tst.b	d1
	bne.s	.r1
	move.b	QO_AR(a1),d2
	bra.s	.r9
.r1:	cmp.b	#1,d1
	bne.s	.r2
	move.b	QO_DR(a1),d2
	bra.s	.r9
.r2:	move.b	QO_RR(a1),d2
	cmp.b	#2,d1
	bne.s	.r9
	tst.b	QO_EGT(a1)
	beq.s	.r9
	moveq	#0,d2
.r9:	moveq	#0,d3				; rate = min((KSV >> (KSR ? 0 : 2)) + r * 4, 63)
	move.b	QC_KSV(a0),d3
	tst.b	QO_KSR(a1)
	bne.s	.k1
	lsr.w	#2,d3
.k1:	move.w	d2,d5
	lsl.w	#2,d5
	add.w	d5,d3
	cmp.w	#63,d3
	bls.s	.k2
	moveq	#63,d3
.k2:	tst.b	d1
	bne.s	.dec
	tst.w	d2				; attack : level -= level x attack >> 15
	beq.s	.a1
	moveq	#0,d5
	lea	o68_attack,a2
	move.w	(a2,d3.w*2),d5
	mulu.l	d0,d2:d5
	moveq	#15,d3
	lsr.l	d3,d5
	moveq	#17,d3
	lsl.l	d3,d2
	or.l	d2,d5
	sub.l	d5,d0
.a1:	cmp.l	#4096,d0
	bge.s	.lv
	moveq	#0,d0
	moveq	#1,d1
	bra.s	.lv
.dec:	tst.w	d2				; decay, sustain, release : level += decay
	beq.s	.lv
	lea	o68_decay,a2
	add.l	(a2,d3.w*4),d0
	cmp.b	#1,d1
	bne.s	.d1
	move.l	d0,d5
	swap	d5
	moveq	#0,d3
	move.b	QO_SL(a1),d3
	cmp.w	d3,d5
	blo.s	.d1
	moveq	#2,d1
.d1:	cmp.l	#$1f8<<12,d0
	blo.s	.lv
	move.l	#$1ff<<12,d0
.lv:	move.l	d0,QO_LEV(a1)
	move.b	d1,QO_GEN(a1)
	moveq	#12,d3				; attenuation = level + TL x 4 + KSL + tremolo, at most 1023
	lsr.l	d3,d0
	moveq	#0,d3
	move.b	QO_TL(a1),d3
	lsl.w	#2,d3
	add.w	d3,d0
	moveq	#0,d3
	move.b	QO_KSL(a1),d3
	lea	o68_kslsh(pc),a2
	move.b	(a2,d3.w),d3
	move.w	QO_KSLV(a1),d5
	lsr.w	d3,d5
	add.w	d5,d0
	tst.b	QO_AM(a1)
	beq.s	.am
	add.w	d7,d0
.am:	cmp.w	#1023,d0
	bls.s	.a9
	move.w	#1023,d0
.a9:	lsl.w	#3,d0
	move.w	d0,(QC_AM,a0,d4.w*2)
	moveq	#0,d0				; the wave
	move.b	QO_WF(a1),d0
	moveq	#11,d3
	lsl.l	d3,d0
	add.l	#o68_logw,d0
	move.l	d0,(QC_WM,a0,d4.w*4)
	move.w	QC_FNUM(a0),d0			; the increment, the vibrato in the frequency
	tst.b	QO_VIB(a1)
	beq.s	.nv
	move.w	d0,d3
	lsr.w	#7,d3
	and.w	#7,d3
	move.w	d6,d5
	and.w	#3,d5
	bne.s	.v1
	moveq	#0,d3
	bra.s	.v3
.v1:	btst	#0,d6
	beq.s	.v3
	lsr.w	#1,d3
.v3:	lsr.w	#1,d3
	btst	#2,d6
	beq.s	.v4
	neg.w	d3
.v4:	add.w	d3,d0
.nv:	ext.l	d0				; ((((f << block) >> 1) x mult) >> 1) x scale >> 8, 24 bits : here << 8
	moveq	#0,d3
	move.b	QC_BLOCK(a0),d3
	lsl.l	d3,d0
	asr.l	#1,d0
	move.w	QO_MULT(a1),d3
	ext.l	d3
	muls.l	d3,d0
	asr.l	#1,d0
	muls.l	#O68_SCALE,d0
	and.w	#$ff00,d0
	move.l	d0,(QC_IM,a0,d4.w*8)
	lea	QO_SIZE(a1),a1
	addq.w	#1,d4
	cmp.w	#2,d4
	blo	.op
	lea	QC_SIZE(a0),a0
	subq.w	#1,o68_k
	bpl	.ch
	rts

; One block (Tt.next O68_EG times, the update first) : a4 = O68_EG longs, the sums of the channels. Channel by channel over the
; block, its state in registers ; the attenuation in the exponential's address (a0, a1). Keeps every register.
opl68_block:
	movem.l	d0-d7/a0-a6,-(sp)
	addq.l	#1,o68_blocks
	move.l	a4,o68_out
	moveq	#O68_EG-1,d0
.cl:	clr.l	(a4)+
	dbra	d0,.cl
	bsr	opl68_eg
	lea	o68_ch,a0
	move.l	a0,o68_cp
	move.w	#9-1,o68_k
.ch:	move.l	o68_cp,a0
	move.l	QC_PM(a0),a5
	move.l	QC_PK(a0),a6
	move.l	QC_IM(a0),d1
	move.l	QC_IK(a0),d3
	cmp.w	#O68_SILENT,QC_AM(a0)
	blo.s	.on
	cmp.w	#O68_SILENT,QC_AK(a0)
	blo.s	.on
	lsl.l	#4,d1				; (silent : the phases moved by the block, its feedback cleared)
	add.l	d1,a5
	lsl.l	#4,d3
	add.l	d3,a6
	clr.l	QC_FBV(a0)
	bra	.st
.on:	move.l	QC_WM(a0),a2
	move.l	QC_WK(a0),a3
	move.w	QC_FBV(a0),d6
	move.w	QC_PREV(a0),d7
	move.w	QC_FBS(a0),d4
	move.w	QC_CN(a0),d2
	move.l	o68_expt,a1
	move.w	QC_AM(a0),d0
	lea	(a1,d0.w*2),a4
	move.w	QC_AK(a0),d0
	lea	(a1,d0.w*2),a1
	move.l	a4,a0
	move.l	o68_out,a4
	moveq	#O68_EG-1,d5
	tst.w	d4
	beq	.n0
	tst.w	d2
	bne.s	.fa
.l:	adda.l	d1,a5				; feedback, the carrier modulated
	move.l	a5,d0
	swap	d0
	lsr.w	#6,d0
	add.w	d6,d0
	and.w	#$3ff,d0
	move.w	(a2,d0.w*2),d0
	move.w	(a0,d0.w*2),d2
	add.w	d2,d7
	asr.w	d4,d7
	move.w	d7,d6
	move.w	d2,d7
	adda.l	d3,a6
	move.l	a6,d0
	swap	d0
	lsr.w	#6,d0
	add.w	d2,d0
	and.w	#$3ff,d0
	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	ext.l	d0
	add.l	d0,(a4)+
	dbra	d5,.l
	bra	.sv
.fa:	adda.l	d1,a5				; feedback, the two added
	move.l	a5,d0
	swap	d0
	lsr.w	#6,d0
	add.w	d6,d0
	and.w	#$3ff,d0
	move.w	(a2,d0.w*2),d0
	move.w	(a0,d0.w*2),d2
	add.w	d2,d7
	asr.w	d4,d7
	move.w	d7,d6
	move.w	d2,d7
	adda.l	d3,a6
	move.l	a6,d0
	swap	d0
	lsr.w	#6,d0
	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	add.w	d2,d0
	ext.l	d0
	add.l	d0,(a4)+
	dbra	d5,.fa
	bra	.sv
.n0:	tst.w	d6				; no feedback : its first sample with the last one's (fb just cleared)
	beq.s	.n00
	adda.l	d1,a5
	move.l	a5,d0
	swap	d0
	lsr.w	#6,d0
	add.w	d6,d0
	and.w	#$3ff,d0
	move.w	(a2,d0.w*2),d0
	move.w	(a0,d0.w*2),d7
	adda.l	d3,a6
	move.l	a6,d0
	swap	d0
	lsr.w	#6,d0
	tst.w	d2
	bne.s	.n1a
	add.w	d7,d0
	and.w	#$3ff,d0
	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	bra.s	.n1b
.n1a:	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	add.w	d7,d0
.n1b:	ext.l	d0
	add.l	d0,(a4)+
	subq.w	#1,d5
.n00:	moveq	#0,d6
	tst.w	d2
	bne.s	.na
.m:	adda.l	d1,a5				; the carrier modulated
	move.l	a5,d0
	swap	d0
	lsr.w	#6,d0
	move.w	(a2,d0.w*2),d0
	move.w	(a0,d0.w*2),d7
	adda.l	d3,a6
	move.l	a6,d0
	swap	d0
	lsr.w	#6,d0
	add.w	d7,d0
	and.w	#$3ff,d0
	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	ext.l	d0
	add.l	d0,(a4)+
	dbra	d5,.m
	bra.s	.sv
.na:	adda.l	d1,a5				; the two added
	move.l	a5,d0
	swap	d0
	lsr.w	#6,d0
	move.w	(a2,d0.w*2),d0
	move.w	(a0,d0.w*2),d7
	adda.l	d3,a6
	move.l	a6,d0
	swap	d0
	lsr.w	#6,d0
	move.w	(a3,d0.w*2),d0
	move.w	(a1,d0.w*2),d0
	add.w	d7,d0
	ext.l	d0
	add.l	d0,(a4)+
	dbra	d5,.na
.sv:	move.l	o68_cp,a0
	move.w	d6,QC_FBV(a0)
	move.w	d7,QC_PREV(a0)
.st:	move.l	a5,QC_PM(a0)
	move.l	a6,QC_PK(a0)
	add.l	#QC_SIZE,o68_cp
	subq.w	#1,o68_k
	bpl	.ch
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; d0.w = samples (a multiple of O68_EG), a6 = where : their sums (longs ; the test). Keeps every register.
opl68_raw:
	movem.l	d0/a4,-(sp)
	move.l	a6,a4
	lsr.w	#4,d0
	bra.s	.e
.s:	bsr	opl68_block
	lea	4*O68_EG(a4),a4
.e:	dbra	d0,.s
	movem.l	(sp)+,d0/a4
	rts

	section	bss
	even
o68_blocks:	ds.l	1		; blocks made (the test)
o68_expt:	ds.l	1		; the exponential's table, its middle (0 : not made)
o68_clock:	ds.l	1		; the vibrato's clock, the tremolo's (Light's clock, tq)
o68_tq:		ds.l	1
o68_left:	ds.w	1		; samples before the next update
o68_k:		ds.w	1
o68_n:		ds.w	1
o68_out:	ds.l	1		; the block's sums
o68_cp:		ds.l	1		; the channel
o68_wse:	ds.b	1		; waveforms allowed (register 1, bit 5)
	even
o68_ch:		ds.b	9*QC_SIZE
	section	text
