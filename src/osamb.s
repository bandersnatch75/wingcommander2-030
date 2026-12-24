; osamb.s - OSAMB13.PRG / OSAMB16.PRG : the cost of the music with samples on one DSP (src/osam.a56 : the OPL2 for the
; effects, 4 channels at most, and the sampler's mixer ; docs/decisions.md 2026-12-24) : at each tick of Timer A (59.94 Hz)
; the 68030 sends the OPL2's writes and NV voices (-DNV=n) of 8-bit samples (sampb.s's : triangles of 4 096 bytes, their
; pitches over a fifth, their pans) ; the DSP makes the tick's frames (24 585 Hz). The worst case : 4 OPL2 channels holding
; notes, every voice playing. The measure, MEASURE_S seconds each : (1) the base (the DSP answers its idle count, makes
; nothing), (2) the 4 channels alone, (3) the 4 channels and the voices : the 68030's spare time (a counting loop) and the
; DSP's (its idle loops) ; the result on the screen and in OSAMBnn.TXT. docs/hardware-tests.md S5-S7.
; -DOSAMT : the test (scripts/osam_test.sh) : T_TICKS ticks of command 3 (the frames sent back), notes off and on again on the
; way (the skipped channels), into C:\OSAMT.BIN (per tick : N, then 2 N words) ; tools-py/wc/test_osam.py compares it.

	include	"falcon.i"

HOST_ISR	equ	$ffffa202
HOST_DATA	equ	$ffffa204
	ifnd	NV
NV		equ	13
	endc
	ifnd	MEASURE_S
MEASURE_S	equ	5
	endc
OUT_RATE	equ	24585
OUT_PRESC	equ	3		; 25.175 MHz / 256 / (3 + 1)
T_TICKS		equ	60		; (OSAMT)
T_NMAX		equ	432
LOOP		equ	4096
TAIL		equ	2048
VC_POS		equ	0
VC_FRAC		equ	4
VC_STEP		equ	8
VC_VL		equ	12
VC_VR		equ	16
VC_DATA		equ	20
VC_SIZE		equ	24

main:
	move.w	#1,exit_wait
	bsr	make_voices
	bsr	dsp_start
	bsr	timer_on
	ifd	OSAMT
	move.b	#1,$3e0.w
	move.l	#t_buf,t_ptr
	lea	w_on,a0			; the notes, then the ticks sent back
	move.l	a0,sb_wq
	move.w	#NV,sb_nv
	move.w	#1,sb_on
.t:	cmp.w	#T_TICKS,sb_count
	blo.s	.t
	clr.w	sb_on
	bsr	timer_off
	bsr	dsp_stop
	move.b	#2,$3e0.w
	bsr	t_save
	move.b	#3,$3e0.w
	clr.w	exit_wait
	rts
	else
	clr.w	sb_on			; (1) the base
	bsr	wait1s
	bsr	measure
	move.l	d7,base_cpu
	move.l	sb_idle,base_dsp
	lea	w_on,a0			; (2) the 4 channels
	move.l	a0,sb_wq
	clr.w	sb_nv
	move.w	#1,sb_on
	bsr	wait1s
	bsr	measure
	move.l	d7,opl_cpu
	move.l	sb_idle,opl_dsp
	move.w	#NV,sb_nv		; (3) and the voices
	bsr	measure
	move.l	d7,nv_cpu
	move.l	sb_idle,nv_dsp
	move.l	sb_maxn,nv_maxn
	clr.w	sb_on
	bsr	timer_off
	bsr	dsp_stop
	bsr	report
	rts
	endc

wait1s:	move.l	$4ba.w,d1
	add.l	#200,d1
.w:	cmp.l	$4ba.w,d1
	bhi.s	.w
	rts

measure:
	move.l	$4ba.w,d1
.s:	cmp.l	$4ba.w,d1
	beq.s	.s
	move.w	sr,-(sp)
	or.w	#$0700,sr
	clr.l	sb_idle
	clr.l	sb_maxn
	move.w	(sp)+,sr
	move.l	$4ba.w,d1
	add.l	#MEASURE_S*200,d1
	moveq	#0,d7
.l:	addq.l	#1,d7
	cmp.l	$4ba.w,d1
	bhi.s	.l
	rts

; the voices : sampb.s's
make_voices:
	lea	voices,a0
	lea	wave,a1
	moveq	#0,d6
.v:	move.l	a1,VC_DATA(a0)
	clr.l	VC_POS(a0)
	clr.l	VC_FRAC(a0)
	move.l	d6,d0
	add.l	#2*NV,d0
	mulu.l	#12500*65536/OUT_RATE,d0
	divu.l	#2*NV,d0
	move.l	d0,VC_STEP(a0)
	move.l	d6,d0
	move.l	#NV-1,d1
	sub.l	d0,d1
	mulu.l	#$80000/NV,d1
	move.l	d1,VC_VL(a0)
	addq.l	#1,d0
	mulu.l	#$80000/NV,d0
	move.l	d0,VC_VR(a0)
	move.w	d6,d2
	lsl.w	#3,d2
	add.w	#32,d2
	move.w	#LOOP+TAIL-1,d3
	moveq	#0,d4
.t:	move.w	d4,d0
	mulu.w	#400,d0
	divu.w	d2,d0
	sub.w	#200,d0
	bpl.s	.p
	neg.w	d0
.p:	sub.w	#100,d0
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

; the matrix (DSP -> DAC), the loader, osam.a56, the OPL2's tables
dsp_start:
	lea	matrix,a0
	move.w	$ffff8930.w,(a0)+
	move.w	$ffff8932.w,(a0)+
	move.w	$ffff8934.w,(a0)+
	move.w	$ffff8936.w,(a0)+
	move.w	$ffff8938.w,(a0)+
	move.w	$ffff893a.w,(a0)+
	move.w	$ffff8920.w,(a0)+
	move.w	#$0091,$ffff8930.w
	move.w	#$2000,$ffff8932.w
	move.b	#OUT_PRESC,$ffff8935.w
	move.b	#2,$ffff8937.w
	clr.w	$ffff8920.w
	clr.b	$ffff8939.w
	clr.w	$ffff893a.w
	clr.w	-(sp)
	move.l	#512,-(sp)
	pea	loader
	move.w	#110,-(sp)
	trap	#14
	lea	12(sp),sp
	clr.b	$ffffa200.w
	lea	prog,a0
	move.w	#DSP_OSAM_WORDS-1,d1
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	bsr	put
	dbra	d1,.c
	moveq	#3,d0
	bsr	put
	moveq	#4,d0			; the tables
	bsr	put
	lea	tables,a0
	move.w	#OPL_TAB_WORDS-1,d1
.tb:	move.l	(a0)+,d0
	bsr	put
	dbra	d1,.tb
	rts
put:	btst	#1,HOST_ISR.w
	beq.s	put
	move.l	d0,HOST_DATA.w
	rts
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
	pea	tick
	move.w	#205,-(sp)
	move.w	#7,-(sp)
	clr.w	-(sp)
	move.w	#31,-(sp)
	trap	#14
	lea	12(sp),sp
	rts
timer_off:
	move.w	#13,-(sp)
	move.w	#26,-(sp)
	trap	#14
	addq.l	#4,sp
	move.l	old_ta,$134.w
	rts

; Timer A : a tick
tick:	movem.l	d0-d7/a0-a3,-(sp)
	tst.w	sb_on
	bne.s	.run
	moveq	#5,d0			; the base : the idle count only
	bsr	put
	bsr	get
	add.l	d0,sb_idle
	bra	.f
.run:
	ifd	OSAMT
	moveq	#3,d0
	else
	moveq	#1,d0
	endc
	bsr	put
	bsr	get
	add.l	d0,sb_idle
	bsr	get			; N
	move.l	d0,d6
	cmp.l	sb_maxn,d0
	bls.s	.mx
	move.l	d0,sb_maxn
.mx:
	ifd	OSAMT			; (the writes of this tick : notes off, on again)
	move.w	sb_count,d0
	cmp.w	#20,d0
	bne.s	.o1
	lea	w_off,a0
	move.l	a0,sb_wq
.o1:	cmp.w	#40,d0
	bne.s	.o2
	lea	w_on2,a0
	move.l	a0,sb_wq
.o2:
	endc
	move.l	sb_wq,d0		; the writes : a list (count, words) once
	beq.s	.nw
	move.l	d0,a0
	clr.l	sb_wq
	move.w	(a0)+,d1
	moveq	#0,d0
	move.w	d1,d0
	bsr	put
	subq.w	#1,d1
.wl:	moveq	#0,d0
	move.w	(a0)+,d0
	bsr	put
	dbra	d1,.wl
	bra.s	.ns
.nw:	moveq	#0,d0
	bsr	put
.ns:	moveq	#0,d0			; no speech
	bsr	put
	moveq	#0,d0
	move.w	sb_nv,d0
	bsr	put
	move.w	sb_nv,d7
	beq	.e
	subq.w	#1,d7
	lea	voices,a2
.v:	move.l	VC_STEP(a2),d0
	clr.w	d0
	swap	d0
	bsr	put
	move.l	VC_STEP(a2),d0
	lsl.l	#8,d0
	and.l	#$ffffff,d0
	bsr	put
	move.l	VC_FRAC(a2),d0
	lsl.l	#8,d0
	bsr	put
	move.l	VC_VL(a2),d0
	bsr	put
	move.l	VC_VR(a2),d0
	bsr	put
	move.l	VC_STEP(a2),d1
	mulu.l	d6,d1
	add.l	VC_FRAC(a2),d1
	moveq	#0,d0
	move.w	d1,d0
	move.l	d0,VC_FRAC(a2)
	clr.w	d1
	swap	d1
	move.l	d1,d0
	bsr	put
	move.l	VC_POS(a2),d2
	move.l	d2,d3
	add.l	d1,d3
	cmp.l	#LOOP,d3
	blo.s	.lp
	sub.l	#LOOP,d3
.lp:	move.l	d3,VC_POS(a2)
	move.l	VC_DATA(a2),a0
	moveq	#1,d0
	and.l	d2,d0
	add.l	d0,d1
	bsr	put
	sub.l	d0,d2
	add.l	d2,a0
	addq.l	#3,d1
	lsr.l	#1,d1
	move.l	d1,d0
	bsr	put
	subq.w	#1,d1
	lea	HOST_DATA+2.w,a1
.w:	move.w	(a0)+,(a1)		; (the DSP waits for them in its loop : sampb.s -DNOPOLL)
	dbra	d1,.w
	lea	VC_SIZE(a2),a2
	dbra	d7,.v
.e:
	ifd	OSAMT
	move.l	t_ptr,a0		; the frames sent back
	move.l	d6,(a0)+
	add.l	d6,d6
	subq.w	#1,d6
	bmi.s	.d2
.d:	bsr	get
	move.l	d0,(a0)+
	dbra	d6,.d
.d2:	move.l	a0,t_ptr
	addq.w	#1,sb_count
	endc
.f:	movem.l	(sp)+,d0-d7/a0-a3
	bclr	#5,$fffffa0f.w
	rte

; the notes : 4 channels, a sustained FM sound each (EGT, sustain level 1, release 15), keyed on
w_on:	dc.w	(w_on_e-w_on)/2-1
	dc.w	$0120
	dc.w	$2021,$2321,$4010,$4300,$60f2,$63f2,$801f,$831f,$e000,$e301,$c006	; (channel 0 : operators 0, 3)
	dc.w	$2121,$2421,$4110,$4400,$61f2,$64f2,$811f,$841f,$e100,$e401,$c106	; (channel 1 : operators 1, 4)
	dc.w	$2221,$2521,$4210,$4500,$62f2,$65f2,$821f,$851f,$e200,$e501,$c206	; (channel 2 : operators 2, 5)
	dc.w	$2821,$2b21,$4810,$4b00,$68f2,$6bf2,$881f,$8b1f,$e800,$eb01,$c306	; (channel 3 : operators 8, 11)
	dc.w	$a057,$b031,$a181,$b131,$a2b0,$b231,$a302,$b332	; (fnum $157, $181, $1b0, $202 ; block 4 ; key on)
w_on_e:
w_off:	dc.w	2,$b011,$b111		; (OSAMT : channels 0 and 1 off)
w_on2:	dc.w	1,$b031			; (channel 0 on again)

	ifd	OSAMT
t_save:	clr.w	-(sp)
	pea	t_name(pc)
	move.w	#60,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,d5
	bmi.s	.n
	move.l	t_ptr,d6
	sub.l	#t_buf,d6
	pea	t_buf
	move.l	d6,-(sp)
	move.w	d5,-(sp)
	move.w	#64,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d5,-(sp)
	move.w	#62,-(sp)
	trap	#1
	addq.l	#4,sp
.n:	rts
t_name:	dc.b	"OSAMT.BIN",0
	even
	else

; the result : exit_msg and NAME.TXT
report:
	lea	sb_text,a0
	move.l	a0,exit_msg
	lea	t_head(pc),a1
	bsr	.s
	move.l	#NV,d0
	bsr	.long
	lea	t_cpu1(pc),a1
	bsr	.s
	move.l	base_cpu,d0
	move.l	opl_cpu,d1
	bsr	.pct
	lea	t_dsp1(pc),a1
	bsr	.s
	move.l	base_dsp,d0
	move.l	opl_dsp,d1
	bsr	.pct
	lea	t_cpu2(pc),a1
	bsr	.s
	move.l	base_cpu,d0
	move.l	nv_cpu,d1
	bsr	.pct
	lea	t_dsp2(pc),a1
	bsr	.s
	move.l	base_dsp,d0
	move.l	nv_dsp,d1
	bsr	.pct
	lea	t_n(pc),a1
	bsr	.s
	move.l	nv_maxn,d0
	bsr	.long
	lea	t_raw(pc),a1
	bsr	.s
	lea	base_cpu,a2
	moveq	#6-1,d3
.r:	move.l	(a2)+,d0
	bsr	.long
	move.b	#' ',(a0)+
	dbra	d3,.r
	move.b	#13,(a0)+
	move.b	#10,(a0)+
	clr.b	(a0)
	move.l	a0,d0
	lea	sb_text,a0
	sub.l	a0,d0
	move.l	d0,d6
	clr.w	-(sp)
	pea	name(pc)
	move.w	#60,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi.s	.nf
	move.w	d0,d5
	pea	sb_text
	move.l	d6,-(sp)
	move.w	d5,-(sp)
	move.w	#64,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d5,-(sp)
	move.w	#62,-(sp)
	trap	#1
	addq.l	#4,sp
.nf:	rts
.s:	move.b	(a1)+,(a0)+
	bne.s	.s
	subq.l	#1,a0
	rts
.pct:	tst.l	d0
	beq.s	.z
	sub.l	d0,d1
	neg.l	d1
	bpl.s	.pp
	moveq	#0,d1
.pp:	mulu.l	#1000,d2:d1
	divu.l	d0,d2:d1
	move.l	d1,d0
	divu.w	#10,d0
	move.l	d0,d2
	and.l	#$ffff,d0
	bsr	.long
	move.b	#'.',(a0)+
	swap	d2
	add.b	#'0',d2
	move.b	d2,(a0)+
	move.b	#' ',(a0)+
	move.b	#'%',(a0)+
	rts
.z:	move.b	#'?',(a0)+
	rts
.long:	movem.l	d1-d2/a1,-(sp)
	lea	ltmp+12,a1
.ld:	move.l	d0,d1
	divul.l	#10,d2:d1
	add.b	#'0',d2
	move.b	d2,-(a1)
	move.l	d1,d0
	bne.s	.ld
.lc:	move.b	(a1)+,(a0)+
	cmp.l	#ltmp+12,a1
	bne.s	.lc
	movem.l	(sp)+,d1-d2/a1
	rts

t_head:		dc.b	"MEASURE OPL2 (4 channels) + sampler (osam.a56), voices : ",0
t_cpu1:		dc.b	13,10,"MEASURE OPL2 alone : 68030 used ",0
t_dsp1:		dc.b	", DSP used ",0
t_cpu2:		dc.b	13,10,"MEASURE OPL2 + voices : 68030 used ",0
t_dsp2:		dc.b	", DSP used ",0
t_n:		dc.b	13,10,"MEASURE frames a tick at most : ",0
t_raw:		dc.b	13,10,"MEASURE counts (68030 ; DSP : base, OPL2, voices) : ",0
name:
	if	NV=16
		dc.b	"OSAMB16.TXT",0
	else
		dc.b	"OSAMB13.TXT",0
	endif
	even
	endc

	include	"osam_dsp.i"
	include	"loader_dsp.i"
OPL_TAB_WORDS	equ	$1600
	section	data
loader:		incbin	"loader.boot"
	dcb.b	(512-DSP_LOADER_BOOT_WORDS)*3,0
	even
prog:		incbin	"osam.dsp"
	even
tables:		incbin	"opl_tab.bin"
	even
	section	bss
voices:		ds.b	VC_SIZE*NV
wave:		ds.b	(LOOP+TAIL)*NV
matrix:		ds.w	7
old_ta:		ds.l	1
sb_on:		ds.w	1
sb_nv:		ds.w	1
sb_count:	ds.w	1
sb_wq:		ds.l	1
sb_idle:	ds.l	1
sb_maxn:	ds.l	1
base_cpu:	ds.l	1		; (in this order : the report's raw counts)
opl_cpu:	ds.l	1
nv_cpu:		ds.l	1
base_dsp:	ds.l	1
opl_dsp:	ds.l	1
nv_dsp:		ds.l	1
nv_maxn:	ds.l	1
sb_text:	ds.b	512
ltmp:		ds.b	12
	ifd	OSAMT
t_ptr:		ds.l	1
t_buf:		ds.l	T_TICKS*(2*T_NMAX+1)
	endc
