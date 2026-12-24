; sampler.i - the music with samples (BETA ; docs/decisions.md 2026-12-24) : the sound's choice 4 on a Falcon. The original's
; sequencer plays the music as for a Roland MT-32 (snd_card 1 : its pieces, its scenes' memory), but its MIDI bytes (mu_buf) come
; here instead of the MIDI port : the instruments of DATA\SAMPLES.DAT (tools-py/wc/make_bank.py : FluidR3_GM's samples, MIT), SM_NV
; voices, played by the DSP (src/osam.a56 : its mixer) ; the effects : a second sequencer as for the AdLib (snd_a5fx), 4 voices of
; the OPL2 at most (the decision : the others taken out of the driver's free list), on the same DSP ; the speech too. The model :
; tools-py/wc/sampler.py (its instruments, envelopes, gains, pans ; here at the tick's pace, 59.94 Hz).
; The bank is loaded once (sm_bank_load : the choice's screen) and its address given to FLIGHT and FSCENE on their command lines.

SM_NV		equ	13		; voices (osam.a56's budget with 4 OPL2 channels : docs/hardware-tests.md S5)
SM_FLUX		equ	5376		; bytes a tick for all the voices (osam.a56's FLUX : X/Y $2b00-$3fff)
SM_TIMEOUT	equ	200000		; polls of the DSP's port before giving up (the DSP lost : the sound stops)
; a voice
VO_STAGE	equ	0		; -1 free, 0 attack, 1 decay, 2 sustain, 3 release
VO_CH		equ	2
VO_KEY		equ	4
VO_VEL		equ	6		; (its velocity squared, of 32767)
VO_ENV		equ	8		; of 32767
VO_REL		equ	10		; the release's step a tick
VO_REC		equ	12		; its sample's record
VO_DATA		equ	16		; its bytes
VO_POS		equ	20		; byte
VO_FRAC		equ	24		; its fraction (16 bits)
VO_FR		equ	26		; (this tick's : the fraction before)
VO_STEP		equ	28		; bytes a frame, 16.16
VO_AGE		equ	32
VO_PAN		equ	36		; -64 .. 63
VO_SEND		equ	38		; 1 : sent this tick ; 2 : its sample ends : free after
VO_C		equ	40		; this tick : bytes advanced, its first word's address, words, phase, volumes
VO_A0		equ	44
VO_W		equ	48
VO_PH		equ	50
VO_VL		equ	52
VO_VR		equ	56
VO_SIZE		equ	60
; the bank (make_bank.py)
BK_DRUM		equ	10
BK_RECAT	equ	12
BK_PROGS	equ	16
BK_IOFF		equ	144
SR_SIZE		equ	34
SR_DATA		equ	0
SR_END		equ	4
SR_LS		equ	8
SR_LL		equ	12
SR_STEP		equ	16
SR_ROOT		equ	20
SR_GAIN		equ	22
SR_PAN		equ	24
SR_ATT		equ	26
SR_DEC		equ	28
SR_SUS		equ	30
SR_REL		equ	32

	section	text
; The bank : DATA\SAMPLES.DAT into memory of its own (once) -> sm_bank ; Z set : not there, or not a bank. All registers kept.
sm_bank_load:
	movem.l	d0-d7/a0-a6,-(sp)
	tst.l	sm_bank
	bne	.ok
	clr.w	-(sp)				; Fopen
	pea	sm_name(pc)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.no
	move.w	d0,d7
	move.w	#2,-(sp)			; Fseek(0, handle, end) : its size
	move.w	d7,-(sp)
	clr.l	-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	move.l	d0,d6
	clr.w	-(sp)
	move.w	d7,-(sp)
	clr.l	-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	move.w	#3,-(sp)			; Mxalloc(size, any memory)
	move.l	d6,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq.s	.cl
	move.l	d0,a6
	move.l	a6,-(sp)			; Fread
	move.l	d6,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	cmp.l	d6,d0
	bne.s	.fr
	cmp.l	#'WC2B',(a6)
	bne.s	.fr
	move.l	a6,sm_bank
	bra.s	.cl
.fr:	move.l	a6,-(sp)			; Mfree
	move.w	#$49,-(sp)
	trap	#1
	addq.l	#6,sp
.cl:	move.w	d7,-(sp)			; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.ok:
.no:	movem.l	(sp)+,d0-d7/a0-a6
	tst.l	sm_bank
	rts
sm_name:	dc.b	"DATA\SAMPLES.DAT",0
	even

; The synthesiser's state : voices free, the channels as the MT-32's at its start
sm_init:
	movem.l	d0-d1/a0-a1,-(sp)
	lea	sm_voices,a0
	moveq	#SM_NV-1,d0
.v:	move.w	#-1,VO_STAGE(a0)
	lea	VO_SIZE(a0),a0
	dbra	d0,.v
	move.l	sm_bank,a1
	moveq	#16-1,d0
	lea	sm_inst,a0
.c:	move.b	BK_PROGS(a1),(a0)+		; (program 0)
	dbra	d0,.c
	lea	sm_vol,a0
	moveq	#16-1,d0
.o:	move.w	sm_sq+2*100,(a0)+
	dbra	d0,.o
	lea	sm_pan,a0
	moveq	#16-1,d0
.p:	move.w	#64,(a0)+
	dbra	d0,.p
	lea	sm_bend,a0
	moveq	#16-1,d0
.b:	clr.w	(a0)+
	dbra	d0,.b
	clr.b	sm_st
	clr.b	sm_n
	clr.b	sm_sysex
	clr.w	sm_dead
	move.w	mu_head,mu_tail
	movem.l	(sp)+,d0-d1/a0-a1
	rts

; --- the MIDI bytes : mu_buf's, from mu_tail (the Roland driver's messages : no running status, but taken anyway) -------------
sm_midi:
	lea	mu_buf,a1
	move.w	mu_tail,d3
.l:	cmp.w	mu_head,d3
	beq	.f
	moveq	#0,d0
	move.b	(a1,d3.w),d0
	addq.w	#1,d3
	and.w	#MU_BUF-1,d3
	tst.b	d0
	bpl.s	.data
	cmp.b	#$f0,d0
	bcs.s	.st
	seq	sm_sysex			; (F0 : a sysex to its end ; F7, the others : over)
	bra	.l
.st:	sf	sm_sysex
	move.b	d0,sm_st
	clr.b	sm_n
	bra	.l
.data:	tst.b	sm_sysex
	bne	.l
	moveq	#0,d1
	move.b	sm_st,d1
	beq	.l
	moveq	#15,d4
	and.w	d1,d4				; channel
	and.b	#$f0,d1
	tst.b	sm_n
	bne.s	.two
	move.b	d0,sm_d1
	cmp.b	#$c0,d1
	beq.s	.prog
	cmp.b	#$d0,d1
	beq	.l
	st	sm_n
	bra	.l
.prog:	move.l	sm_bank,a0			; the program : its instrument
	move.b	BK_PROGS(a0,d0.w),d0
	lea	sm_inst,a0
	move.b	d0,(a0,d4.w)
	bra	.l
.two:	clr.b	sm_n
	move.w	d0,d2
	moveq	#0,d0
	move.b	sm_d1,d0
	movem.l	d3/a1,-(sp)
	cmp.b	#$90,d1
	bne.s	.n8
	tst.w	d2
	beq.s	.off
	bsr	sm_note_on
	bra.s	.e
.n8:	cmp.b	#$80,d1
	bne.s	.nb
.off:	bsr	sm_note_off
	bra.s	.e
.nb:	cmp.b	#$b0,d1
	bne.s	.ne
	bsr	sm_ctl
	bra.s	.e
.ne:	cmp.b	#$e0,d1
	bne.s	.e
	lsl.w	#7,d2				; bend : (value - 8192) / 64 : 1/64 of a semitone, +-2 semitones
	or.w	d0,d2
	sub.w	#8192,d2
	asr.w	#6,d2
	lea	sm_bend,a0
	move.w	d2,(a0,d4.w*2)
.e:	movem.l	(sp)+,d3/a1
	bra	.l
.f:	move.w	d3,mu_tail
	rts

; d4.w = channel, d0.w = key, d2.w = velocity : a voice
sm_note_on:
	move.l	sm_bank,a1
	moveq	#0,d1
	cmp.w	#9,d4
	bne.s	.m
	move.w	BK_DRUM(a1),d1
	bra.s	.i
.m:	lea	sm_inst,a0
	move.b	(a0,d4.w),d1
.i:	cmp.w	#255,d1
	beq	.r
	move.l	BK_IOFF(a1,d1.w*4),d1		; its splits
	lea	(a1,d1.l),a0
	move.w	(a0)+,d1
	bra.s	.s2
.s:	cmp.b	(a0),d0
	bcs.s	.s1
	cmp.b	1(a0),d0
	bls.s	.got
.s1:	addq.l	#4,a0
.s2:	dbra	d1,.s
	bra	.r
.got:	moveq	#0,d1
	move.w	2(a0),d1
	mulu.w	#SR_SIZE,d1
	add.l	BK_RECAT(a1),d1
	lea	(a1,d1.l),a2			; its record
	lea	sm_voices,a0			; a voice : a free one ; else the quietest in release ; else the oldest
	move.l	a0,a3
	moveq	#SM_NV-1,d1
.f:	tst.w	VO_STAGE(a0)
	bmi.s	.take
	lea	VO_SIZE(a0),a0
	dbra	d1,.f
	sub.l	a3,a3
	lea	sm_voices,a0
	moveq	#SM_NV-1,d1
	move.l	#$7fffffff,d5
.q:	cmp.w	#3,VO_STAGE(a0)
	bne.s	.q1
	moveq	#0,d6
	move.w	VO_ENV(a0),d6
	cmp.l	d5,d6
	bge.s	.q1
	move.l	d6,d5
	move.l	a0,a3
.q1:	lea	VO_SIZE(a0),a0
	dbra	d1,.q
	move.l	a3,d1
	bne.s	.t3
	lea	sm_voices,a0
	move.l	a0,a3
	moveq	#SM_NV-2,d1
.o:	lea	VO_SIZE(a0),a0
	move.l	VO_AGE(a0),d5
	cmp.l	VO_AGE(a3),d5
	bcc.s	.o1
	move.l	a0,a3
.o1:	dbra	d1,.o
.t3:	move.l	a3,a0
.take:	clr.w	VO_STAGE(a0)
	move.w	d4,VO_CH(a0)
	move.w	d0,VO_KEY(a0)
	lea	sm_sq,a3
	move.w	(a3,d2.w*2),VO_VEL(a0)
	clr.w	VO_ENV(a0)
	move.l	a2,VO_REC(a0)
	move.l	SR_DATA(a2),d1
	add.l	a1,d1
	move.l	d1,VO_DATA(a0)
	clr.l	VO_POS(a0)
	clr.w	VO_FRAC(a0)
	addq.l	#1,sm_age
	move.l	sm_age,VO_AGE(a0)
	lea	sm_pan,a3			; its pan : the channel's at its start, the sample's added
	move.w	(a3,d4.w*2),d1
	sub.w	#64,d1
	add.w	SR_PAN(a2),d1
	cmp.w	#63,d1
	ble.s	.p1
	moveq	#63,d1
.p1:	cmp.w	#-64,d1
	bge.s	.p2
	moveq	#-64,d1
.p2:	move.w	d1,VO_PAN(a0)
.r:	rts

; d4.w = channel, d0.w = key : its notes released
sm_note_off:
	lea	sm_voices,a0
	moveq	#SM_NV-1,d1
.l:	move.w	VO_STAGE(a0),d2
	bmi.s	.n
	cmp.w	#3,d2
	beq.s	.n
	cmp.w	VO_CH(a0),d4
	bne.s	.n
	cmp.w	VO_KEY(a0),d0
	bne.s	.n
	bsr.s	sm_release
.n:	lea	VO_SIZE(a0),a0
	dbra	d1,.l
	rts
; a0 = voice : into its release (its step : the level now over the release's ticks)
sm_release:
	move.l	VO_REC(a0),a2
	moveq	#0,d2
	move.w	VO_ENV(a0),d2
	divu.w	SR_REL(a2),d2
	tst.w	d2
	bne.s	.s
	moveq	#1,d2
.s:	move.w	d2,VO_REL(a0)
	move.w	#3,VO_STAGE(a0)
	rts

; d4.w = channel, d0.w = controller, d2.w = value
sm_ctl:
	cmp.w	#7,d0
	bne.s	.p
	lea	sm_sq,a0
	move.w	(a0,d2.w*2),d2
	lea	sm_vol,a0
	move.w	d2,(a0,d4.w*2)
	rts
.p:	cmp.w	#10,d0
	bne.s	.a
	lea	sm_pan,a0
	move.w	d2,(a0,d4.w*2)
	rts
.a:	cmp.w	#$7b,d0
	beq.s	.all
	cmp.w	#$78,d0
	beq.s	.all
	cmp.w	#$79,d0
	bne.s	.r
	lea	sm_bend,a0
	clr.w	(a0,d4.w*2)
.r:	rts
.all:	lea	sm_voices,a0
	moveq	#SM_NV-1,d1
.l:	move.w	VO_STAGE(a0),d2
	bmi.s	.n
	cmp.w	#3,d2
	beq.s	.n
	cmp.w	VO_CH(a0),d4
	bne.s	.n
	bsr	sm_release
.n:	lea	VO_SIZE(a0),a0
	dbra	d1,.l
	rts

; --- a tick ------------------------------------------------------------------------------------------------------------
; The envelopes, then the DSP : its frames (N), the OPL2's writes of the effects, the speech, the voices
sm_tick:
	tst.w	sm_dead
	bne	.r
	bsr	sm_midi
	lea	sm_voices,a0
	moveq	#SM_NV-1,d7
.e:	move.w	VO_STAGE(a0),d0
	bmi.s	.en
	move.l	VO_REC(a0),a2
	moveq	#0,d1
	move.w	VO_ENV(a0),d1
	tst.w	d0
	bne.s	.e1
	add.w	SR_ATT(a2),d1			; attack
	cmp.l	#32767,d1
	blt.s	.es
	move.w	#32767,d1
	move.w	#1,VO_STAGE(a0)
	bra.s	.es
.e1:	cmp.w	#1,d0
	bne.s	.e3
	sub.w	SR_DEC(a2),d1			; decay
	cmp.w	SR_SUS(a2),d1
	bgt.s	.es
	move.w	SR_SUS(a2),d1
	move.w	#2,VO_STAGE(a0)
	bra.s	.es
.e3:	cmp.w	#3,d0
	bne.s	.es
	sub.w	VO_REL(a0),d1			; release
	bgt.s	.es
	move.w	#-1,VO_STAGE(a0)
	moveq	#0,d1
.es:	move.w	d1,VO_ENV(a0)
.en:	lea	VO_SIZE(a0),a0
	dbra	d7,.e
	moveq	#1,d0				; the DSP : a tick ; its idle count, N
	bsr	sm_put
	bsr	sm_get
	bsr	sm_get
	move.l	d0,d6				; N
	lea	ad_buf,a0			; the OPL2's writes
	move.w	ad_tail,d1
	move.w	ad_head,d0
	sub.w	d1,d0
	and.w	#2*AD_BUF-1,d0
	lsr.w	#1,d0
	move.w	d0,d2
	ext.l	d0
	bsr	sm_put
	bra.s	.w2
.w:	moveq	#0,d0
	move.w	(a0,d1.w),d0
	bsr	sm_put
	addq.w	#2,d1
	and.w	#2*AD_BUF-1,d1
.w2:	dbra	d2,.w
	move.w	d1,ad_tail
	bsr	sm_speech
	bsr	sm_voices_send
.r:	rts

; d0.l -> the DSP's port (a timeout : sm_dead, the rest of the tick skipped)
sm_put:
	move.l	d1,-(sp)
	move.l	#SM_TIMEOUT,d1
.w:	btst	#1,OPL_ISR.w
	bne.s	.o
	subq.l	#1,d1
	bne.s	.w
	st	sm_dead
	bra.s	.f
.o:	move.l	d0,OPL_DATA.w
.f:	move.l	(sp)+,d1
	rts
sm_get:
	move.l	d1,-(sp)
	move.l	#SM_TIMEOUT,d1
.w:	btst	#0,OPL_ISR.w
	bne.s	.o
	subq.l	#1,d1
	bne.s	.w
	st	sm_dead
	moveq	#0,d0
	bra.s	.f
.o:	move.l	OPL_DATA.w,d0
	and.l	#$ffffff,d0
.f:	move.l	(sp)+,d1
	rts

; this tick's speech : its count, then its bytes (snd_speech_send's pace)
sm_speech:
	move.l	sp_left,d3
	bne.s	.s
	moveq	#0,d0
	bra	sm_put
.s:	move.l	sp_acc,d0
	add.l	#SP_TICK,d0
	move.l	d0,d1
	clr.w	d1
	swap	d1
	and.l	#$ffff,d0
	move.l	d0,sp_acc
	add.w	sp_ahead,d1
	clr.w	sp_ahead
	cmp.l	d3,d1
	bls.s	.n
	move.l	d3,d1
.n:	sub.l	d1,d3
	move.l	d1,d0
	bsr	sm_put
	move.l	sp_ptr,a0
	move.l	#$80,d0
	bra.s	.e
.l:	cmp.w	#0,a0
	beq.s	.z
	move.b	(a0)+,d0
.z:	bsr	sm_put
.e:	dbra	d1,.l
	move.l	a0,sp_ptr
	move.l	d3,sp_left
	bne.s	.f
	move.l	sp_game,a0
	clr.w	$738(a0)			; (the speech over : the game's)
.f:	rts

; the voices : their pitch and volumes, which are sent (SM_FLUX), then their records and bytes (osam.a56's) ; d6.l = N
sm_voices_send:
	lea	sm_voices,a0
	moveq	#SM_NV-1,d7
	moveq	#0,d5				; bytes
	moveq	#0,d4				; voices sent
.v:	clr.w	VO_SEND(a0)
	tst.w	VO_STAGE(a0)
	bmi	.vn
	move.l	VO_REC(a0),a2
	move.w	VO_KEY(a0),d0			; the pitch : (key - root) x 64 + the bend, 2^(q / 768)
	sub.w	SR_ROOT(a2),d0
	lsl.w	#6,d0
	move.w	VO_CH(a0),d1
	lea	sm_bend,a1
	add.w	(a1,d1.w*2),d0
	ext.l	d0
	add.l	#768*16,d0
	divu.w	#768,d0
	move.l	d0,d1
	swap	d1				; r
	lea	sm_pow,a1
	move.w	(a1,d1.w*2),d1
	move.l	SR_STEP(a2),d2			; step x 2^(r / 768) : (high x m) << 1 + (low x m) >> 15
	move.l	d2,d3
	swap	d3
	mulu.w	d1,d3
	mulu.w	d1,d2
	lsr.l	#8,d2
	lsr.l	#7,d2
	add.l	d3,d3
	add.l	d3,d2
	sub.w	#16,d0				; octaves
	beq.s	.st
	bmi.s	.dn
	lsl.l	d0,d2
	bra.s	.st
.dn:	neg.w	d0
	lsr.l	d0,d2
.st:	move.l	d2,VO_STEP(a0)
	move.w	VO_FRAC(a0),VO_FR(a0)		; C, the new fraction
	mulu.l	d6,d2
	moveq	#0,d0
	move.w	VO_FRAC(a0),d0
	add.l	d0,d2
	move.w	d2,VO_FRAC(a0)
	clr.w	d2
	swap	d2
	move.l	d2,VO_C(a0)
	move.l	VO_DATA(a0),d0			; its first word, the phase, the words
	add.l	VO_POS(a0),d0
	moveq	#1,d1
	and.w	d0,d1
	move.w	d1,VO_PH(a0)
	sub.l	d1,d0
	move.l	d0,VO_A0(a0)
	move.l	d2,d0
	add.l	d1,d0
	addq.l	#3,d0
	lsr.l	#1,d0
	move.w	d0,VO_W(a0)
	add.l	d0,d0
	add.l	d5,d0
	cmp.l	#SM_FLUX,d0
	bhi.s	.adv				; (no room : not heard this tick)
	move.l	d0,d5
	move.w	#1,VO_SEND(a0)
	addq.w	#1,d4
	moveq	#0,d0				; the volumes : env x velocity x volume x gain, the pan
	move.w	VO_ENV(a0),d0
	mulu.w	VO_VEL(a0),d0
	moveq	#15,d1
	lsr.l	d1,d0
	move.w	VO_CH(a0),d1
	lea	sm_vol,a1
	mulu.w	(a1,d1.w*2),d0
	moveq	#15,d1
	lsr.l	d1,d0
	mulu.w	SR_GAIN(a2),d0
	lsr.l	d1,d0
	move.w	VO_PAN(a0),d1
	add.w	#64,d1
	lea	sm_panl,a1
	move.l	d0,d2				; (x 4 : the model's level is 16 dB under the OPL2's ; a voice's 1.0 = the DAC's range)
	mulu.w	(a1,d1.w*2),d2
	lsr.l	#5,d2
	cmp.l	#$7fffff,d2
	bls.s	.v1
	move.l	#$7fffff,d2
.v1:	move.l	d2,VO_VL(a0)
	lea	sm_panr,a1
	mulu.w	(a1,d1.w*2),d0
	lsr.l	#5,d0
	cmp.l	#$7fffff,d0
	bls.s	.v2
	move.l	#$7fffff,d0
.v2:	move.l	d0,VO_VR(a0)
.adv:	move.l	VO_POS(a0),d0			; the next position : in its loop, or the end
	add.l	VO_C(a0),d0
	move.l	SR_LL(a2),d1
	beq.s	.one
	move.l	SR_LS(a2),d2
	add.l	d1,d2
.lp:	cmp.l	d2,d0
	bcs.s	.ok
	sub.l	d1,d0
	bra.s	.lp
.one:	cmp.l	SR_END(a2),d0
	bcs.s	.ok
	or.w	#2,VO_SEND(a0)
.ok:	move.l	d0,VO_POS(a0)
.vn:	lea	VO_SIZE(a0),a0
	dbra	d7,.v
	ifd	SM_LOG				; (a check : each tick, N, then every voice's state, from SM_LOG on ; its end at SM_LOG - 4)
	bsr	sm_log
	endc
	moveq	#0,d0				; the DSP : their number, then each
	move.w	d4,d0
	bsr	sm_put
	lea	sm_voices,a0
	moveq	#SM_NV-1,d7
.s:	move.w	VO_SEND(a0),d0
	btst	#0,d0
	beq	.sn
	move.l	VO_STEP(a0),d0			; step : integer, fraction (24 bits)
	clr.w	d0
	swap	d0
	bsr	sm_put
	move.l	VO_STEP(a0),d0
	lsl.l	#8,d0
	and.l	#$ffffff,d0
	bsr	sm_put
	moveq	#0,d0
	move.w	VO_FR(a0),d0
	lsl.l	#8,d0
	bsr	sm_put
	move.l	VO_VL(a0),d0
	bsr	sm_put
	move.l	VO_VR(a0),d0
	bsr	sm_put
	move.l	VO_C(a0),d0
	bsr	sm_put
	moveq	#0,d0
	move.w	VO_PH(a0),d0
	bsr	sm_put
	moveq	#0,d0
	move.w	VO_W(a0),d0
	bsr	sm_put
	tst.w	sm_dead
	bne.s	.x
	move.l	VO_A0(a0),a1			; its words, each after a poll of the port
	move.w	VO_W(a0),d1
	subq.w	#1,d1
	lea	OPL_ISR.w,a3
	lea	OPL_DATA+2.w,a4
.wd:	btst	#1,(a3)
	beq.s	.wd
	move.w	(a1)+,(a4)
	dbra	d1,.wd
.sn:	btst	#1,VO_SEND+1(a0)		; (its sample over : free)
	beq.s	.sk
	move.w	#-1,VO_STAGE(a0)
.sk:	lea	VO_SIZE(a0),a0
	dbra	d7,.s
.x:	rts

	ifd	SM_LOG
sm_log:
	movem.l	d0-d1/a0-a1,-(sp)
	move.l	SM_LOG-4,a1
	cmp.l	#SM_LOG,a1
	bcc.s	.a
	lea	SM_LOG,a1
.a:	cmp.l	#SM_LOG+$100000-400,a1
	bcc.s	.f
	move.w	d6,(a1)+
	move.w	d4,(a1)+
	move.l	$466.w,(a1)+			; (_frclock)
	lea	sm_voices,a0
	moveq	#SM_NV-1,d1
.v:	move.b	VO_CH+1(a0),(a1)+
	move.b	VO_KEY+1(a0),(a1)+
	move.b	VO_STAGE+1(a0),(a1)+
	move.b	VO_SEND+1(a0),(a1)+
	move.l	VO_VL(a0),(a1)+
	move.l	VO_VR(a0),(a1)+
	move.l	VO_STEP(a0),(a1)+
	move.l	VO_C(a0),(a1)+
	move.l	VO_POS(a0),(a1)+
	move.w	VO_W(a0),(a1)+
	move.w	VO_ENV(a0),(a1)+
	lea	VO_SIZE(a0),a0
	dbra	d1,.v
	move.l	a1,SM_LOG-4
.f:	movem.l	(sp)+,d0-d1/a0-a1
	rts
	endc

; The DSP : osam.a56 loaded, its tables, its sound started (snd_opl_start's matrix)
sm_dsp_start:
	movem.l	d0-d2/a0-a2,-(sp)
	lea	snd_matrix,a0
	move.w	$ffff8930.w,(a0)+
	move.w	$ffff8932.w,(a0)+
	move.w	$ffff8934.w,(a0)+
	move.w	$ffff8936.w,(a0)+
	move.w	$ffff8938.w,(a0)+
	move.w	$ffff893a.w,(a0)+
	move.w	$ffff8920.w,(a0)+
	move.w	#$0091,$ffff8930.w
	move.w	#$2000,$ffff8932.w
	move.b	#3,$ffff8935.w
	move.b	#2,$ffff8937.w
	clr.w	$ffff8920.w
	clr.b	$ffff8939.w
	clr.w	$ffff893a.w
	clr.w	-(sp)
	move.l	#512,-(sp)
	pea	dg_loader
	move.w	#110,-(sp)
	trap	#14
	lea	12(sp),sp
	clr.b	$ffffa200.w
	lea	osam_code,a0
	move.w	#DSP_OSAM_WORDS-1,d1
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	bsr	sm_put
	dbra	d1,.c
	moveq	#3,d0
	bsr	sm_put
	moveq	#4,d0				; the OPL2's tables
	bsr	sm_put
	lea	opl_tables,a0
	move.w	#OPL_TABLE_WORDS-1,d1
.t:	move.l	(a0)+,d0
	bsr	sm_put
	dbra	d1,.t
	movem.l	(sp)+,d0-d2/a0-a2
	rts
; The DSP stopped (its ring silent), the matrix back
sm_dsp_stop:
	movem.l	d0-d1/a0,-(sp)
	tst.w	sm_dead
	bne.s	.m
	moveq	#2,d0
	bsr	sm_put
.m:	lea	snd_matrix,a0
	move.w	(a0)+,$ffff8930.w
	move.w	(a0)+,$ffff8932.w
	move.w	(a0)+,$ffff8934.w
	move.w	(a0)+,$ffff8936.w
	move.w	(a0)+,$ffff8938.w
	move.w	(a0)+,$ffff893a.w
	move.w	(a0)+,$ffff8920.w
	movem.l	(sp)+,d0-d1/a0
	rts

; The effects' sequencer : its 4 voices of the OPL2 (voices 4-8 out of the driver's free list : never taken)
sm_cap:
	movem.l	d0-d1/a4,-(sp)
	lea	ad_st,a4
	moveq	#4,d0
.l:	bsr	ad_unlink
	addq.w	#1,d0
	cmp.w	#9,d0
	bcs.s	.l
	movem.l	(sp)+,d0-d1/a4
	rts

	include	"smtab.i"
	include	"osam_dsp.i"
	section	data
osam_code:	incbin	"osam.dsp"
	even
sm_bank:	dc.l	0		; the bank (sm_bank_load, or the parent's : the command line)
	section	bss
sm_voices:	ds.b	VO_SIZE*SM_NV
sm_inst:	ds.b	16		; the channels : instrument (255 : none)
sm_vol:		ds.w	16		; volume squared, of 32767
sm_pan:		ds.w	16		; 0 .. 127
sm_bend:	ds.w	16		; 1/64 of a semitone
sm_age:		ds.l	1
sm_dead:	ds.w	1
sm_st:		ds.b	1		; the MIDI's status, its data bytes taken, its first one, in a sysex
sm_n:		ds.b	1
sm_d1:		ds.b	1
sm_sysex:	ds.b	1
	section	text
