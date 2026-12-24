; adlib.i - the AdLib driver of the original (STRAX.DRV block 1 ; A52C = 2), on the 68030 : the model
; tools-py/wc/adlib.py (its header : the variables and the timbres), checked by test_adlib.py -6. The state : the
; driver's first CV_ADLIB bytes (MUSIC.DAT, from the player's copy : variables and tables), in the PC's byte order
; (words little-endian, read by ad_rdw / written by ad_wrw), at ad_st (a4 in the routines). The timbres :
; WING2.TIM block 1 at ad_tim (a count, records of 48 bytes) ; a timbre is named by a segment as on the PC,
; AD_TSEG + 3 x its index (the original's state kept byte for byte ; a segment outside the records : zeros, as
; the PC's low memory where the programs' first value, the count, points). The OPL's writes : the ring ad_buf (words : register << 8 | value, ad_head ;
; read by the synthesis, ad_tail). Entries (as music.i's driver : d0.w = channel from 1, d1.w, d2.w ; all the
; registers kept) : ad_note (note d1, velocity d2), ad_ctl (controller d1, value d2), ad_bend (d1 low, d2 high),
; ad_prog (program d1), ad_silence, ad_tick (the 60 Hz interrupt), ad_start (a0 = the AdLib's data of MUSIC.DAT).

AD_TSEG		equ	$2000
AD_BUF		equ	1024		; (words ; 201 writes in a tick at most, seen)
AD_TOFF		equ	$2e		; the timbres : offset (word), segment, count
AD_TSEGV	equ	$30
AD_COUNT	equ	$32
AD_VOICES	equ	$35
AD_BD		equ	$36
AD_NOTE		equ	$37
AD_KEY		equ	$42
AD_TIMB		equ	$58
AD_STAGE	equ	$6e
AD_LINKS	equ	$79
AD_CHAN		equ	$86
AD_PROG		equ	$91
AD_ENV		equ	$d1
AD_BEND		equ	$e7
AD_VIB		equ	$127
AD_PHASE	equ	$13d
AD_SPEED	equ	$148
AD_DEPTH	equ	$168
AD_VOL		equ	$1a8
AD_RHYTHM	equ	$1e2
AD_CAR		equ	$1ed
AD_MOD		equ	$201
AD_FNUM		equ	$215
AD_SEGT		equ	$22f
AD_FREE		equ	11
AD_USED		equ	12

	section	text

; (a0) -> d0.w : a little-endian word
ad_rdw:
	move.b	1(a0),d0
	lsl.w	#8,d0
	move.b	(a0),d0
	rts
; d0.w -> (a0), little-endian
ad_wrw:
	move.b	d0,(a0)
	ror.w	#8,d0
	move.b	d0,1(a0)
	rol.w	#8,d0
	rts

; d0.b = register, d1.b = value -> the ring (0x26a)
ad_opl:
	movem.l	d2/a0,-(sp)
	lea	ad_buf,a0
	move.w	ad_head,d2
	move.b	d0,(a0,d2.w)
	move.b	d1,1(a0,d2.w)
	addq.w	#2,d2
	and.w	#2*AD_BUF-1,d2
	move.w	d2,ad_head
	movem.l	(sp)+,d2/a0
	rts

; d0.w = segment -> a1 = its record (byte k : k(a1) ; the original : seg:[28] + k)
ad_rec:
	movem.l	d0-d1/a0,-(sp)
	move.w	d0,d1
	lea	AD_TSEGV(a4),a0			; (the timbres' segment : AD_TSEG, as ad_start sets it)
	bsr	ad_rdw
	sub.w	d0,d1
	move.w	d1,d0
	moveq	#0,d1
	move.b	AD_COUNT(a4),d1
	mulu.w	#3,d1
	cmp.w	d1,d0
	bcs.s	.i
	lea	ad_zero,a1			; (outside the records : zeros, as the PC's low memory there,
	bra.s	.f				;  0x4f1 for the programs' first value)
.i:	and.l	#$ffff,d0
	lsl.l	#4,d0
	move.l	ad_tim,a1
	add.l	d0,a1
	lea	AD_TOFF(a4),a0
	bsr	ad_rdw
	add.w	d0,a1
.f:	movem.l	(sp)+,d0-d1/a0
	rts

; d0.w = voice -> d0.w its carrier / modulator operator (0x3b0, 0x3cc ; + 9 in the rhythm mode)
ad_carrier:
	cmp.b	#9,AD_VOICES(a4)
	bcc.s	.n
	add.w	#9,d0
.n:	move.b	AD_CAR(a4,d0.w),d0
	and.w	#$ff,d0
	rts
ad_modulator:
	cmp.b	#9,AD_VOICES(a4)
	bcc.s	.n
	add.w	#9,d0
.n:	move.b	AD_MOD(a4,d0.w),d0
	and.w	#$ff,d0
	rts

; d0.w = voice, d1.w = segment : the timbre into the voice (0x3e8)
ad_load:
	movem.l	d0-d4/a0-a1,-(sp)
	move.w	d0,d2
	move.w	d1,d0
	bsr	ad_rec
	move.w	d2,d0
	bsr	ad_modulator
	move.w	d0,d3
	move.l	a1,a0
	bsr.s	.five
	cmp.b	#9,AD_VOICES(a4)
	beq.s	.c
	cmp.b	#7,$b(a1)
	bcc.s	.f
.c:	move.w	d2,d0
	bsr	ad_carrier
	move.w	d0,d3
	lea	5(a1),a0
	bsr.s	.five
	moveq	#$c0-$100,d0
	add.b	d2,d0
	move.b	$a(a1),d1
	bsr	ad_opl
.f:	movem.l	(sp)+,d0-d4/a0-a1
	rts
.five:	moveq	#0,d4				; a0 = 5 bytes of the timbre, d3 = the operator
.r:	move.b	.regs(pc,d4.w),d0
	add.b	d3,d0
	move.b	(a0,d4.w),d1
	bsr	ad_opl
	addq.w	#1,d4
	cmp.w	#5,d4
	bcs.s	.r
	rts
.regs:	dc.b	$20,$40,$60,$80,$e0
	even

; d0.w = voice : out of its list (0x4f9)
ad_unlink:
	movem.l	d1-d2,-(sp)
	moveq	#0,d1
.l:	cmp.b	AD_LINKS(a4,d1.w),d0
	bne.s	.n
	move.b	AD_LINKS(a4,d0.w),AD_LINKS(a4,d1.w)
	move.b	d0,AD_LINKS(a4,d0.w)
.n:	addq.w	#1,d1
	cmp.w	#13,d1
	bcs.s	.l
	movem.l	(sp)+,d1-d2
	rts
; d0.w = voice, d1.w = head : the voice at the end of its list (0x529)
ad_link:
	move.l	d2,-(sp)
	moveq	#0,d2
.l:	cmp.b	AD_LINKS(a4,d2.w),d1
	bne.s	.n
	move.b	d0,AD_LINKS(a4,d2.w)
	move.b	d1,AD_LINKS(a4,d0.w)
	bra.s	.f
.n:	addq.w	#1,d2
	cmp.w	#13,d2
	bcs.s	.l
.f:	move.l	(sp)+,d2
	rts

; The voice of a note (0x55a) : d0.w = segment, d1.w = velocity (0 : off), d2.w = note, d3.w = channel (from 0)
; -> d0.w = voice (-1 : none) ; a new channel or timbre : the timbre loaded (0x668)
ad_voice:
	movem.l	d1-d6/a0-a1,-(sp)
	move.w	d0,d4				; seg
	moveq	#-1,d5				; v
	tst.w	d1
	beq.s	.off
	moveq	#0,d5				; on : the first free voice
	move.b	AD_LINKS+AD_FREE(a4),d5
	cmp.b	#AD_FREE,d5
	beq.s	.steal
	move.b	AD_LINKS(a4,d5.w),AD_LINKS+AD_FREE(a4)
	bra.s	.take
.steal:	moveq	#-1,d5				; none free : the oldest in use (not for a layer)
	lea	AD_PROG(a4,d3.w),a0
	add.w	d3,a0
	bsr	ad_rdw
	cmp.w	d4,d0
	bne	.end
	moveq	#0,d5
	move.b	AD_LINKS+AD_USED(a4),d5
	move.b	AD_LINKS(a4,d5.w),AD_LINKS+AD_USED(a4)
	move.w	d5,d0
	moveq	#AD_USED,d1
	bsr	ad_link
	move.w	#$a0,d0
	add.w	d5,d0
	moveq	#0,d1
	bsr	ad_opl
	move.w	#$b0,d0
	add.w	d5,d0
	bsr	ad_opl
	bra.s	.on
.take:	move.w	d5,d0
	moveq	#AD_USED,d1
	bsr	ad_link
.on:	move.b	#2,AD_STAGE(a4,d5.w)
	move.b	d2,AD_NOTE(a4,d5.w)
	bra.s	.end
.off:	moveq	#0,d5				; off : the voice of that note, channel, timbre
.o:	moveq	#0,d0
	move.b	AD_VOICES(a4),d0
	cmp.w	d5,d0
	ble.s	.o2
	cmp.b	#1,AD_STAGE(a4,d5.w)
	bls.s	.on2
	cmp.b	AD_NOTE(a4,d5.w),d2
	bne.s	.on2
	cmp.b	AD_CHAN(a4,d5.w),d3
	bne.s	.on2
	lea	AD_TIMB(a4,d5.w),a0
	add.w	d5,a0
	bsr	ad_rdw
	cmp.w	d4,d0
	bne.s	.on2
	clr.b	AD_STAGE(a4,d5.w)
	move.w	d5,d0
	bsr	ad_unlink
	moveq	#AD_FREE,d1
	bsr	ad_link
	bra.s	.end
.on2:	addq.w	#1,d5
	bra.s	.o
.o2:	moveq	#-1,d5
.end:	tst.w	d5				; (0x668)
	bmi.s	.x
	cmp.b	AD_CHAN(a4,d5.w),d3
	bne.s	.ld
	lea	AD_TIMB(a4,d5.w),a0
	add.w	d5,a0
	bsr	ad_rdw
	cmp.w	d4,d0
	beq.s	.x
.ld:	move.w	d5,d0
	move.w	d4,d1
	bsr	ad_load
	move.b	d3,AD_CHAN(a4,d5.w)
	lea	AD_TIMB(a4,d5.w),a0
	add.w	d5,a0
	move.w	d4,d0
	bsr	ad_wrw
.x:	move.w	d5,d0
	movem.l	(sp)+,d1-d6/a0-a1
	rts

; d0.w = pitch ((note << 8) + fraction) -> d0.w = B0 << 8 | A0 : block and F-number (0x6a5)
ad_pitch:
	movem.l	d1-d4/a0,-(sp)
	move.w	d0,d3
	move.w	d0,d1
	asr.w	#8,d1				; hi
	move.w	d1,d0
	addq.w	#6,d0
	ext.l	d0
	divs.w	#12,d0				; (towards 0, the remainder of the dividend's sign : as idiv)
	move.w	d0,d2
	subq.w	#2,d2
	cmp.w	#7,d2
	ble.s	.o1
	moveq	#7,d2
.o1:	tst.w	d2
	bge.s	.o2
	moveq	#0,d2
.o2:	swap	d0
	add.w	d0,d0
	lea	AD_FNUM(a4),a0
	add.w	d0,a0
	bsr	ad_rdw
	move.w	d0,d4				; f
	tst.b	d3
	beq.s	.f
	move.w	d1,d0				; interpolated towards the next one
	sub.w	#18,d0
	ext.l	d0
	divs.w	#12,d0
	swap	d0
	add.w	d0,d0
	lea	AD_FNUM+2(a4),a0
	add.w	d0,a0
	bsr	ad_rdw
	sub.w	d4,d0
	moveq	#0,d1
	move.b	d3,d1
	muls.w	d1,d0
	asr.w	#8,d0
	add.w	d0,d4
.f:	move.w	d2,d0
	lsl.w	#8,d0
	lsl.w	#2,d0
	add.w	d4,d0
	movem.l	(sp)+,d1-d4/a0
	rts

; d0.w = voice, d1.w = channel (from 0), d2.w = detune -> d0.w = the pitch of the voice : its key, the bend, the
; envelope, the vibrato, the detune, as B0 << 8 | A0
ad_vpitch:
	movem.l	d3-d4/a0,-(sp)
	move.w	d0,d3
	add.w	d3,d3
	lea	AD_KEY(a4,d3.w),a0
	bsr	ad_rdw
	move.w	d0,d4
	lea	AD_BEND(a4,d1.w),a0
	add.w	d1,a0
	bsr	ad_rdw
	add.w	d0,d4
	lea	AD_ENV(a4,d3.w),a0
	bsr	ad_rdw
	add.w	d0,d4
	lea	AD_VIB(a4,d3.w),a0
	bsr	ad_rdw
	add.w	d0,d4
	add.w	d2,d4
	move.w	d4,d0
	bsr	ad_pitch
	movem.l	(sp)+,d3-d4/a0
	rts

; d1.w = the OPL's channel, d2.w = B0 << 8 | A0 : the two writes
ad_freq:
	movem.l	d0-d1,-(sp)
	moveq	#$a0-$100,d0
	add.b	d1,d0
	move.b	d2,d1
	bsr	ad_opl
	moveq	#$b0-$100,d0
	add.b	7(sp),d0			; (the channel : d1.b saved)
	move.w	d2,d1
	lsr.w	#8,d1
	bsr	ad_opl
	movem.l	(sp)+,d0-d1
	rts

; entry 5 (0x74d) : d0.w = channel (from 1), d1.w = note, d2.w = velocity (0 : off)
ad_note:
	movem.l	d0-d7/a0-a1/a4,-(sp)
	lea	ad_st,a4
	move.w	d0,d7
	subq.w	#1,d7				; c
	move.w	d1,d4				; n
	move.w	d2,d5				; vel
	lea	AD_PROG(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_rdw
	move.w	d0,d6				; seg
.l:	cmp.w	#$ffff,d6
	beq	.x
	move.w	d6,d0
	move.w	d5,d1
	move.w	d4,d2
	move.w	d7,d3
	bsr	ad_voice
	tst.w	d0
	bmi.s	.nx
	bsr.s	ad_nvoice
.nx:	move.w	d6,d0
	bsr	ad_rec
	tst.b	$26(a1)				; (a layer : the next record too)
	beq.s	.e
	addq.w	#3,d6
	bra.s	.l
.e:	moveq	#-1,d6
	bra.s	.l
.x:	movem.l	(sp)+,d0-d7/a0-a1/a4
	rts

; The note on its voice (0x7a1-0xa3f) : d0.w = voice, d4 = note, d5 = velocity, d6 = segment, d7 = channel
ad_nvoice:
	movem.l	d0-d7/a0-a1,-(sp)
	move.w	d0,d3				; v
	move.w	d0,d1				; ch : the OPL's channel
	cmp.w	#8,d1
	ble.s	.c
	moveq	#$11,d1
	sub.w	d3,d1
.c:	move.w	d6,d0
	bsr	ad_rec
	lea	$24(a1),a0
	bsr	ad_rdw
	move.w	d0,d2				; detune
	tst.w	d5
	beq.s	.k
	move.w	d3,d0				; on : the vibrato, the envelope from their start
	add.w	d0,d0
	clr.w	AD_VIB(a4,d0.w)
	clr.b	AD_PHASE(a4,d3.w)
	move.b	$12(a1),AD_ENV(a4,d0.w)
	move.b	$13(a1),AD_ENV+1(a4,d0.w)
.k:	move.w	d4,d0				; the key tracked : (n - 60) << 8 >> (+27), + 60 << 8
	sub.w	#$3c,d0
	lsl.w	#8,d0
	moveq	#0,d6
	move.b	$27(a1),d6
	bpl.s	.k1
	neg.w	d0
	not.b	d6
.k1:	asr.w	d6,d0
	add.w	#$3c00,d0			; (ah + 0x3c : the carry out of the word lost, as add ah)
	move.w	d3,d6
	add.w	d6,d6
	lea	AD_KEY(a4,d6.w),a0
	bsr	ad_wrw
	move.w	d1,-(sp)			; (ch)
	move.w	d3,d0
	move.w	d7,d1
	bsr	ad_vpitch
	move.w	d0,d2				; f
	move.w	(sp)+,d1
	moveq	#0,d6
	move.b	$b(a1),d6			; rhythm
	tst.w	d5
	bne.s	.on
	moveq	#0,d0				; off : the key off
	move.b	AD_VOICES(a4),d0
	cmp.w	d3,d0
	bge.s	.ko
	cmp.w	#6,d3
	ble.s	.ko
	move.b	AD_RHYTHM(a4,d3.w),d0
	not.b	d0
	and.b	d0,AD_BD(a4)
	bra	.bd
.ko:	move.w	d3,d0
	bsr	ad_freq
	bra	.bd
.on:	tst.b	$c(a1)				; the carrier's level from the velocity, the volume
	bne.s	.v1
	lea	AD_VOL(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_rdw
	cmp.w	#$100,d0
	bge.s	.v2
.v1:	moveq	#$3f,d0
	sub.w	d5,d0
	moveq	#7,d4
	sub.b	$c(a1),d4
	asr.w	d4,d0
	moveq	#$3f,d4
	and.b	6(a1),d4
	add.w	d4,d0				; x
	moveq	#$3f,d4
	sub.w	d0,d4				; 0x3f - x
	lea	AD_VOL(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_rdw
	muls.w	d4,d0
	asr.w	#8,d0
	moveq	#$3f,d4
	sub.w	d0,d4
	bsr	ad_clamp
	move.w	d3,d0
	bsr	ad_carrier
	add.w	#$40,d0
	move.w	d1,-(sp)
	moveq	#-$40,d1
	and.b	6(a1),d1
	add.b	d4,d1
	bsr	ad_opl
	move.w	(sp)+,d1
.v2:	tst.b	$d(a1)				; the modulator's from the velocity
	beq.s	.v3
	moveq	#$3f,d0
	sub.w	d5,d0
	moveq	#7,d4
	sub.b	$d(a1),d4
	asr.w	d4,d0
	moveq	#$3f,d4
	and.b	1(a1),d4
	add.w	d0,d4
	bsr	ad_clamp
	move.w	d3,d0
	bsr	ad_modulator
	add.w	#$40,d0
	move.w	d1,-(sp)
	moveq	#-$40,d1
	and.b	1(a1),d1
	add.b	d4,d1
	bsr	ad_opl
	move.w	(sp)+,d1
.v3:	tst.w	d6				; the key on (melodic ; the bass drum : its frequency)
	beq.s	.v4
	cmp.w	#6,d3
	bne.s	.v5
	bra.s	.v6
.v4:	add.w	#$2000,d2
.v6:	move.w	d3,d0
	bsr	ad_freq
.v5:	tst.w	d6
	beq.s	.bd
	move.b	AD_RHYTHM(a4,d3.w),d0		; (the register BD's image only : never written, 0xa39)
	or.b	d0,AD_BD(a4)
.bd:	movem.l	(sp)+,d0-d7/a0-a1
	rts
ad_clamp:				; d4.w -> 0..0x3f
	cmp.w	#$3f,d4
	ble.s	.a
	moveq	#$3f,d4
.a:	tst.w	d4
	bge.s	.b
	moveq	#0,d4
.b:	rts

; entry 7 (0xa75) : d0.w = channel (from 1), d1.w = low, d2.w = high
ad_bend:
	movem.l	d0-d7/a0-a1/a4,-(sp)
	lea	ad_st,a4
	move.w	d0,d7
	subq.w	#1,d7
	lea	AD_PROG(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_rdw
	bsr	ad_rec
	moveq	#0,d3
	move.b	$e(a1),d3			; the range
	move.w	d2,d0
	lsl.w	#7,d0
	add.w	d1,d0
	add.w	#$e000,d0
	muls.w	d3,d0
	asr.l	#8,d0
	lea	AD_BEND(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_wrw
	moveq	#0,d5				; v
.v:	moveq	#0,d0
	move.b	AD_VOICES(a4),d0
	cmp.w	d5,d0
	ble.s	.x
	cmp.b	#1,AD_STAGE(a4,d5.w)
	bls.s	.n
	cmp.b	AD_CHAN(a4,d5.w),d7
	bne.s	.n
	lea	AD_TIMB(a4,d5.w),a0
	add.w	d5,a0
	bsr	ad_rdw
	moveq	#0,d2
	cmp.w	#$ffff,d0
	beq.s	.d
	bsr	ad_rec
	lea	$24(a1),a0
	bsr	ad_rdw
	move.w	d0,d2
.d:	move.w	d5,d0
	move.w	d7,d1
	bsr	ad_vpitch
	add.w	#$2000,d0
	move.w	d0,d2
	move.w	d5,d0
	move.w	d5,d1
	bsr	ad_freq
.n:	addq.w	#1,d5
	bra.s	.v
.x:	movem.l	(sp)+,d0-d7/a0-a1/a4
	rts

; entry 6 (0xb61) : d0.w = channel (from 1), d1.w = controller, d2.w = value
ad_ctl:
	movem.l	d0-d7/a0-a1/a4,-(sp)
	lea	ad_st,a4
	cmp.w	#10,d0				; (channel 10 : also 11 to 26)
	bne.s	.c
	moveq	#11,d0
.b:	bsr	ad_ctl
	addq.w	#1,d0
	cmp.w	#$1a,d0
	bls.s	.b
	moveq	#10,d0
.c:	move.w	d0,d6				; (from 1)
	move.w	d0,d7
	subq.w	#1,d7
	cmp.w	#1,d1
	beq.s	.mod
	cmp.w	#7,d1
	beq.s	.vol
	cmp.w	#$79,d1
	beq.s	.reset
	cmp.w	#$7b,d1
	beq.s	.off
	bra	.x
.mod:	lea	AD_PROG(a4,d7.w),a0		; the modulation : the vibrato's depth
	add.w	d7,a0
	bsr	ad_rdw
	bsr	ad_rec
	moveq	#0,d0
	move.b	$f(a1),d0
	muls.w	d2,d0
	asr.w	#7,d0
	moveq	#0,d1
	move.b	$11(a1),d1
	add.w	d1,d0
	lea	AD_DEPTH(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_wrw
	bra	.x
.vol:	move.w	d2,d0
	add.w	#$80,d0
	lea	AD_VOL(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_wrw
	bra	.x
.reset:	move.w	d6,d0				; the controllers reset
	moveq	#1,d1
	moveq	#0,d2
	bsr	ad_ctl
	moveq	#7,d1
	moveq	#$7f,d2
	bsr	ad_ctl
	moveq	#0,d1
	moveq	#$40,d2
	bsr	ad_bend
	bra.s	.x
.off:	moveq	#0,d5				; notes off
.o:	cmp.b	#1,AD_STAGE(a4,d5.w)
	bls.s	.on
	cmp.b	AD_CHAN(a4,d5.w),d7
	bne.s	.on
	move.w	d6,d0
	moveq	#0,d1
	move.b	AD_NOTE(a4,d5.w),d1
	moveq	#0,d2
	bsr	ad_note
.on:	addq.w	#1,d5
	cmp.w	#11,d5
	bcs.s	.o
.x:	movem.l	(sp)+,d0-d7/a0-a1/a4
	rts

; entry 8 (0xcac) : d0.w = channel (from 1), d1.w = program
ad_prog:
	movem.l	d0-d7/a0-a1/a4,-(sp)
	lea	ad_st,a4
	move.w	d0,d7
	subq.w	#1,d7
	lea	AD_TSEGV(a4),a0			; the timbre of that program (0x726 ; else the first)
	bsr	ad_rdw
	move.w	d0,d6
	move.w	d0,d3
	moveq	#0,d2
	move.b	AD_COUNT(a4),d2
	bra.s	.s2
.s:	move.w	d3,d0
	bsr	ad_rec
	cmp.b	$2f(a1),d1
	beq.s	.s3
	addq.w	#3,d3
.s2:	dbra	d2,.s
	bra.s	.s4
.s3:	move.w	d3,d6
.s4:	moveq	#0,d5				; its voices : their notes off, no channel, no timbre
.v:	cmp.b	AD_CHAN(a4,d5.w),d7
	bne.s	.vn
	move.w	d7,d0
	addq.w	#1,d0
	moveq	#0,d1
	move.b	AD_NOTE(a4,d5.w),d1
	moveq	#0,d2
	bsr	ad_note
	st	AD_CHAN(a4,d5.w)
	move.w	d5,d0
	add.w	d0,d0
	st	AD_TIMB(a4,d0.w)
	st	AD_TIMB+1(a4,d0.w)
.vn:	addq.w	#1,d5
	cmp.w	#11,d5
	bcs.s	.v
	lea	AD_PROG(a4,d7.w),a0
	add.w	d7,a0
	move.w	d6,d0
	bsr	ad_wrw
	move.w	d6,d0
	bsr	ad_rec
	move.b	$10(a1),AD_SPEED(a4,d7.w)
	lea	AD_DEPTH(a4,d7.w),a0
	add.w	d7,a0
	moveq	#0,d0
	move.b	$11(a1),d0
	bsr	ad_wrw
.x:	movem.l	(sp)+,d0-d7/a0-a1/a4
	rts

; entry 3 (0x379) : the silence
ad_silence:
	movem.l	d0-d2/a4,-(sp)
	lea	ad_st,a4
	clr.b	AD_VOICES(a4)
	move.w	#$bd,d0
	moveq	#0,d1
	bsr	ad_opl
	moveq	#0,d2
.v:	move.w	#$a0,d0
	add.w	d2,d0
	bsr	ad_opl
	add.w	#$10,d0
	bsr	ad_opl
	addq.w	#1,d2
	cmp.w	#9,d2
	bcs.s	.v
	movem.l	(sp)+,d0-d2/a4
	rts

; entry 2 (0x28d) : a0 = the AdLib's data of MUSIC.DAT (the driver's first CV_ADLIB bytes, the timbres) :
; the state from them, the timbres at AD_TSEG:0
ad_start:
	movem.l	d0-d2/a0-a1/a4,-(sp)
	lea	ad_st,a4
	move.l	a4,a1
	move.w	#CV_ADLIB-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	move.l	a0,ad_tim
	clr.w	ad_head
	clr.w	ad_tail
	move.b	#9,AD_VOICES(a4)
	moveq	#1,d0
	moveq	#$20,d1
	bsr	ad_opl
	move.w	#$bd,d0
	moveq	#0,d1
	bsr	ad_opl
	moveq	#8,d0
	bsr	ad_opl
	move.b	(a0),AD_COUNT(a4)
	move.w	#AD_TSEG,d0
	lea	AD_TSEGV(a4),a0
	bsr	ad_wrw
	moveq	#1,d0
	lea	AD_TOFF(a4),a0
	bsr	ad_wrw
	moveq	#0,d0				; (the programs : the count, as the original's ax)
	move.b	AD_COUNT(a4),d0
	lea	AD_PROG(a4),a0
	moveq	#32-1,d2
.p:	bsr	ad_wrw
	addq.l	#2,a0
	dbra	d2,.p
	movem.l	(sp)+,d0-d2/a0-a1/a4
	rts

; entry 4 (0xddd) : the 60 Hz interrupt : the envelopes, the vibrato ; the voices changed or detuned rewritten
ad_tick:
	movem.l	d0-d7/a0-a1/a4,-(sp)
	lea	ad_st,a4
	moveq	#0,d5				; v
.v:	moveq	#0,d0
	move.b	AD_VOICES(a4),d0
	cmp.w	d5,d0
	ble	.x
	moveq	#0,d6				; changed
	moveq	#0,d7
	move.b	AD_CHAN(a4,d5.w),d7		; c
	moveq	#0,d4
	move.b	AD_STAGE(a4,d5.w),d4
	move.b	AD_SEGT(a4,d4.w),d4		; e : the envelope's segment
	move.w	d5,d3
	add.w	d3,d3
	lea	AD_TIMB(a4,d3.w),a0
	bsr	ad_rdw
	moveq	#0,d2				; det
	cmp.w	#$ffff,d0
	bne.s	.t
	lea	AD_TSEGV(a4),a0
	bsr	ad_rdw
	bsr	ad_rec
	bra.s	.e
.t:	bsr	ad_rec
	lea	$24(a1),a0
	bsr	ad_rdw
	move.w	d0,d2
.e:	tst.w	d4
	beq.s	.vib
	move.w	d4,d0				; rate, target
	add.w	d0,d0
	lea	-$10(a1,d0.w),a0
	bsr	ad_rdw
	move.w	d0,d1				; rate
	lea	2(a0),a0
	bsr	ad_rdw
	move.w	d0,d4				; target
	lea	AD_ENV(a4,d3.w),a0
	bsr	ad_rdw				; cur
	move.w	d4,d6
	cmp.w	d0,d4
	ble.s	.g1
	sub.w	d0,d6				; |target - cur|
	bra.s	.g2
.g1:	move.w	d0,d6
	sub.w	d4,d6
.g2:	cmp.w	d1,d6
	bcc.s	.g3
	move.w	d4,d0				; reached : the next segment
	bsr	ad_wrw
	addq.b	#1,AD_STAGE(a4,d5.w)
	bra.s	.g5
.g3:	cmp.w	d4,d0
	bge.s	.g4
	add.w	d1,d0
	bsr	ad_wrw
	bra.s	.g5
.g4:	sub.w	d1,d0
	bsr	ad_wrw
.g5:	moveq	#1,d6
.vib:	cmp.w	#$20,d7
	bcc.s	.w
	move.b	AD_SPEED(a4,d7.w),d0
	beq.s	.w
	add.b	d0,AD_PHASE(a4,d5.w)		; the vibrato : a triangle
	move.b	AD_PHASE(a4,d5.w),d0
	ext.w	d0
	cmp.w	#$3f,d0
	bgt.s	.tr
	cmp.w	#-$40,d0
	bge.s	.tr2
.tr:	move.b	#$80,d1
	sub.b	d0,d1
	move.b	d1,d0
	ext.w	d0
.tr2:	move.w	d0,d1
	lea	AD_DEPTH(a4,d7.w),a0
	add.w	d7,a0
	bsr	ad_rdw
	muls.w	d1,d0
	asr.w	#4,d0
	lea	AD_VIB(a4,d3.w),a0
	bsr	ad_wrw
	moveq	#1,d6
.w:	tst.w	d6
	bne.s	.w1
	tst.w	d2
	beq.s	.n
.w1:	move.w	d5,d0
	move.w	d7,d1
	bsr	ad_vpitch
	cmp.b	#1,AD_STAGE(a4,d5.w)
	bls.s	.w2
	add.w	#$2000,d0
.w2:	move.w	d0,d2
	move.w	d5,d0
	move.w	d5,d1
	bsr	ad_freq
.n:	addq.w	#1,d5
	bra	.v
.x:	movem.l	(sp)+,d0-d7/a0-a1/a4
	rts

	section	bss
ad_st:		ds.b	CV_ADLIB+1
	even
ad_tim:		ds.l	1
ad_zero:	ds.b	64
ad_head:	ds.w	1
ad_tail:	ds.w	1
ad_buf:		ds.w	AD_BUF
	section	text
