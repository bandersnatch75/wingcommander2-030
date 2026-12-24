; sound.i - the sound player : the original's sequencer and sound effects (music.i), its AdLib driver (adlib.i), whose writes to
; the sound chip go to the DSP, that makes the sound of an OPL2 (opl.a56) and sends it to the DAC. From Wing Commander 030.
; The card : snd_card (2 the AdLib ; 1 a Roland MT-32 on the MIDI port : the music's MIDI bytes, mu_buf, sent by the MIDI ACIA's
; transmitter interrupt, ikbd.i's midi_tx -> mu_tx, once ikbd.i's handler is in ; its start's messages : sndmenu.i). The voices :
; the DSP with either card.
; Every 1/60 s : Timer A (59.94 Hz ; mu_timer). The game's calls (sounds.i) hold it off (SND_LOCK). The player's state : its
; own block (snd_dgroup), at the original's offsets A52C-DEC0 from snd_a5 ; 0 in snd_a5 : no player.
; snd_install once the flight is ready, snd_remove before leaving.
; The TT (no DSP) : the DMA sound (snd_dma_send : a ring in ST-RAM, filled by the 68030) : the AdLib's writes to the OPL2 on the
; 68030 (opl68.i), the voices resampled, mixed.

	ifd	CAMPAIGN
MUSIC_FILE	equ	1		; (the campaign's programs read DATA\MUSIC.DAT : snd_music_load)
	endc
	ifd	CAMP_CHILD
MUSIC_FILE	equ	1
	endc
	ifd	FLIGHT_CHILD
MUSIC_FILE	equ	1
	endc

ACIA_TX_ON	equ	$b5		; MIDI ACIA : 8N1, /16, receiver's and transmitter's interrupts
ACIA_TX_OFF	equ	$95		; (the receiver's only : the TOS's setting)
MFP_ISRA	equ	$fffffa0f
MFP_IMRA	equ	$fffffa13
VEC_TIMER_A	equ	$134
SND_FIRST	equ	$a52c
SND_LAST	equ	$dec4
CV_ADLIB	equ	$2e8		; (make_music.ADLIB_STATE)

SND_LOCK	macro				; the sequencer (Timer A) held off : its interrupt masked
	move.w	sr,-(sp)			;  (not the IPL : the keyboard's bytes must stay served)
	or.w	#$0700,sr
	bclr	#5,MFP_IMRA.w
	sne	-(sp)
	move.w	2(sp),sr
	endm
SND_UNLOCK	macro
	bsr	mu_kick
	tst.b	(sp)+
	beq.s	.\@
	bset	#5,MFP_IMRA.w
.\@:	move.w	(sp)+,sr
	endm
	include	"opl68.i"			; (the TT's OPL2)
ENTER	macro
	movem.l	d4-d7/a2-a4,-(sp)
	endm
LEAVE	macro
	movem.l	(sp)+,d4-d7/a2-a4
	rts
	endm

	section	text
; a5 = a block, d0.w = its card -> a5 = the block - SND_FIRST, its sequencer's state at the start
snd_block:
	move.w	d0,d2
	move.l	a5,a0
	move.w	#(SND_LAST-SND_FIRST)/4-1,d0
.c:	clr.l	(a0)+
	dbra	d0,.c
	sub.l	#SND_FIRST,a5
	move.l	music_at,a0			; the bytes A70C-A800 of the start
	move.l	(a0),d0
	move.l	12(a0,d0.l*4),d0
	add.l	d0,a0
	lea	MU_PSENT(a5),a1
	move.w	#MU_OVER-MU_PSENT-1,d0
.b:	move.b	(a0)+,(a1)+
	dbra	d0,.b
	move.w	d2,MU_CARD(a5)			; 2 the AdLib, 1 the MT-32
	move.w	#1,MU_FREE(a5)
	move.w	#1,MU_ENDING(a5)
	move.w	#1,MU_ON(a5)
	move.w	#$c8,MU_VOL(a5)		; (200 : the game's, 0x154cc)
	move.w	#$c8,MU_VOLT(a5)
	move.l	#10000,MU_TICKT(a5)
	clr.l	MU_TIME(a5)
	move.w	#1,MU_OVER(a5)
	clr.w	mu_head
	clr.w	mu_tail
	rts

; Keeps every register.
snd_install:
	tst.w	snd_card			; (no sound : no player, snd_a5 stays 0)
	bne.s	.i
	rts
.i:	movem.l	d0-d7/a0-a6,-(sp)
	tst.w	snd_samples			; (the music with samples : its bank, else the AdLib)
	beq.s	.b
	tst.w	machine_tt
	bne.s	.b0
	bsr	sm_bank_load
	bne.s	.b
.b0:	clr.w	snd_samples
	move.w	#2,snd_card
.b:	lea	snd_dgroup,a5
	move.w	snd_card,d0
	bsr	snd_block
	move.l	a5,snd_a5fx			; (the effects : the same sequencer, but with samples : sampler.i)
	ifd	MIDI_LOG
	clr.l	$3d8.w
	move.l	#midi_log,$3dc.w
	endc
	ifd	OPL_LOG
	move.l	#opl_log,$3d8.w
	move.l	#opl_log,$3dc.w
	clr.w	opl_tick
	endc
	move.l	a5,-(sp)
	tst.w	snd_samples			; (the music with samples : the effects' sequencer, as for the AdLib, the DSP's osam.a56)
	beq.s	.nsm
	lea	snd_dgroup_fx,a5
	moveq	#2,d0
	bsr	snd_block
	move.l	a5,snd_a5fx
	bsr	sm_init
	bsr	sm_dsp_start
	bsr	snd_adlib
	bsr	sm_cap
	bra	.cd
.nsm:
	tst.w	machine_tt			; (the TT : no DSP, the DMA sound ; the AdLib : the OPL2 on the 68030)
	beq	.fa
.tt:	bsr	snd_dma_start
	cmp.w	#2,snd_card
	bne.s	.mt
	move.w	#O68_EG,o68_rd
	ifd	O68_LOG
	move.l	#o68_lgw,$3e0.w
	move.l	#o68_lgo,$3e4.w
	move.l	#o68_lgw,$3e8.w
	move.l	#o68_lgo,$3ec.w
	endc
	bsr	opl68_init
	bsr	snd_adlib
	bra.s	.cd
.fa:
	bsr	snd_opl_start			; (the voices : the DSP, either card)
	cmp.w	#2,snd_card
	bne.s	.mt
	bsr	snd_adlib
	bra.s	.cd
.mt:
	ifd	ACIA_MIDI			; (ikbd.i : the MIDI port ; else no MT-32)
	sf	mu_txon
	move.l	#mu_tx,midi_tx
	endc
.cd:	move.l	(sp),a5
	move.l	a5,snd_a5
	move.l	VEC_TIMER_A.w,snd_old_ta
	pea	mu_timer			; Xbtimer(Timer A, prescaler 200, 205 : 59.94 Hz)
	move.w	#205,-(sp)
	move.w	#7,-(sp)
	clr.w	-(sp)
	move.w	#31,-(sp)
	trap	#14
	lea	12(sp),sp
	addq.l	#4,sp
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; The sound stopped, the DSP silent, the matrix and Timer A given back. Keeps every register.
snd_remove:
	movem.l	d0-d7/a0-a6,-(sp)
	tst.l	snd_a5
	beq	.f
	move.w	#13,-(sp)			; Jdisint(Timer A)
	move.w	#26,-(sp)
	trap	#14
	addq.l	#4,sp
	move.l	snd_old_ta,VEC_TIMER_A.w
	move.l	snd_a5,a5
	bsr	mu_15172
	tst.w	snd_samples
	beq.s	.ns
	move.l	snd_a5fx,a5
	bsr	mu_15172
	bsr	sm_dsp_stop
	bra.s	.z
.ns:	tst.w	machine_tt
	beq.s	.od
	clr.b	$ffff8901.w			; (the TT : the DMA sound stopped)
	bra.s	.nd
.od:	bsr	snd_opl_stop
.nd:
	ifd	ACIA_MIDI
	cmp.w	#1,snd_card
	bne.s	.n
	tst.w	snd_samples			; (the music with samples : nothing on the MIDI port)
	bne.s	.n
	bsr	mu_kick
	bsr	snd_flush
	move.w	sr,-(sp)
	or.w	#$0700,sr
	clr.l	midi_tx
	move.b	#ACIA_TX_OFF,ACIA_MIDI.w
	sf	mu_txon
	move.w	(sp)+,sr
.n:
	endc
.z:	clr.l	snd_a5
	clr.l	snd_a5fx
.f:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; Timer A : the original's two interrupts (the driver's, then 0x14ccc), their writes sent
mu_timer:
	bclr	#5,MFP_IMRA.w			; (no re-entry) ; end of interrupt at once and the IPL down :
	bclr	#5,MFP_ISRA.w			;  the keyboard ACIA served meanwhile (a byte every 1.28 ms)
	move.w	#$2500,sr
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5,a5
	tst.w	snd_samples			; (the music with samples : the effects' sequencer, the music's, the DSP)
	beq.s	.o
	move.l	snd_a5fx,a5
	bsr	ad_tick
	bsr	mu_14ccc
	move.l	snd_a5,a5
	bsr	mu_14ccc
	bsr	sm_tick
	bra.s	.k
.o:	cmp.w	#2,MU_CARD(a5)			; (the AdLib's interrupt first : the original's int 8 chain)
	bne.s	.t
	bsr	ad_tick
.t:	bsr	mu_14ccc
	ifd	OPL_LOG
	addq.w	#1,opl_tick
	endc
	tst.w	machine_tt
	bne.s	.tt
	bsr	snd_opl_send
	bsr	snd_speech_send
	bra.s	.k
.tt:	bsr	snd_dma_send
.k:	bsr	mu_kick
	movem.l	(sp)+,d0-d7/a0-a6
	move.w	#$2600,sr
	bset	#5,MFP_IMRA.w
	rte

; d0.l = a piece of the flight (the blocks of MUSIC.A00 ; the MT-32 : MUSIC.R00's) -> a0 = its data. a5 = the player's state.
snd_piece_at:
	move.l	music_at,a0
	cmp.w	#1,MU_CARD(a5)
	beq.s	.r
	add.l	4(a0,d0.l*4),a0
	rts
.r:	movem.l	d1/a1,-(sp)
	move.l	(a0),d1
	move.l	16(a0,d1.l*4),d1
	lea	(a0,d1.l),a1
	add.l	(a1,d0.l*4),a0
	movem.l	(sp)+,d1/a1
	rts

	ifd	ACIA_MIDI
; The MIDI ACIA's transmitter free (ikbd.i's interrupt ; d0-d1/a0) : the next byte of the ring ; the ring empty : the
; transmitter's interrupt off
mu_tx:
	move.w	mu_tail,d0
	cmp.w	mu_head,d0
	beq.s	.off
	lea	mu_buf,a0
	move.b	(a0,d0.w),ACIA_MIDI+2.w
	ifd	MIDI_LOG			; (a check : the bytes sent, their count at $3d8)
	move.l	d0,-(sp)
	move.b	(a0,d0.w),d0
	move.l	$3d8.w,d1
	cmp.l	#MIDI_LOG,d1
	bhs.s	.lg
	lea	midi_log,a0
	move.b	d0,(a0,d1.l)
.lg:	addq.l	#1,$3d8.w
	move.l	(sp)+,d0
	endc
	addq.w	#1,d0
	and.w	#MU_BUF-1,d0
	move.w	d0,mu_tail
	cmp.w	mu_head,d0
	bne.s	.r
.off:	tst.b	mu_txon
	beq.s	.r
	move.b	#ACIA_TX_OFF,ACIA_MIDI.w
	sf	mu_txon
.r:	rts

; Bytes waiting : the transmitter's interrupt on (the ACIA asks at once if it is free), only under ikbd.i's handler (the TOS's
; would see the request for ever). Keeps every register and the flags.
mu_kick:
	move.w	sr,-(sp)
	move.l	d0,-(sp)
	tst.l	midi_tx
	beq.s	.f
	cmp.l	#ikbd_irq,VEC_ACIA.w
	bne.s	.f
	move.w	mu_tail,d0
	cmp.w	mu_head,d0
	beq.s	.f
	tst.b	mu_txon
	bne.s	.f
	st	mu_txon
	move.b	#ACIA_TX_ON,ACIA_MIDI.w
.f:	move.l	(sp)+,d0
	move.w	(sp)+,sr
	rts

; The ring sent (at most 1 s : nothing connected, an emulator without MIDI)
snd_flush:
	move.l	d1,-(sp)
	move.l	$4ba.w,d1
	add.l	#200,d1
.w:	move.w	mu_tail,d0
	cmp.w	mu_head,d0
	beq.s	.f
	cmp.l	$4ba.w,d1
	bhi.s	.w
	move.w	mu_head,mu_tail
.f:	move.l	(sp)+,d1
	rts
	else
mu_kick:
	rts
	endc

OPL_ISR		equ	$ffffa202	; the DSP's host port : bit 1 transmitter free
OPL_DATA	equ	$ffffa204
; The matrix to the DAC from the DSP (24 585 Hz), opl.a56 loaded, its tables, its sound started : src/opl.a56 . Falcon only ; the matrix given back by snd_opl_stop
snd_opl_start:
	movem.l	d0-d2/a0-a2,-(sp)
	lea	snd_matrix,a0
	move.w	$ffff8930.w,(a0)+
	move.w	$ffff8932.w,(a0)+
	move.w	$ffff8934.w,(a0)+
	move.w	$ffff8936.w,(a0)+
	move.w	$ffff8938.w,(a0)+
	move.w	$ffff893a.w,(a0)+
	move.w	$ffff8920.w,(a0)+
	move.w	#$0091,$ffff8930.w		; source : the DSP's transmitter, 25 MHz, no handshake
	move.w	#$2000,$ffff8932.w		; destination : the DAC <- the DSP
	move.b	#3,$ffff8935.w			; 25.175 MHz / 256 / 4 = 24 585 Hz
	move.b	#2,$ffff8937.w			; the DAC : the matrix
	clr.w	$ffff8920.w			; one stereo track
	clr.b	$ffff8939.w
	clr.w	$ffff893a.w
	clr.w	-(sp)				; Dsp_ExecBoot(loader, 512 words), then the program
	move.l	#512,-(sp)
	pea	dg_loader
	move.w	#110,-(sp)
	trap	#14
	lea	12(sp),sp
	clr.b	$ffffa200.w			; (no interrupt of the host port on the 68030's side)
	lea	opl_code,a0
	move.w	#DSP_OPL_WORDS-1,d1
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	bsr.s	.w
	dbra	d1,.c
	moveq	#3,d0
	bsr.s	.w
	moveq	#1,d0				; the tables
	bsr.s	.w
	lea	opl_tables,a0
	move.w	#OPL_TABLE_WORDS-1,d1
.t:	move.l	(a0)+,d0
	bsr.s	.w
	dbra	d1,.t
	moveq	#5,d0				; the sound
	bsr.s	.w
	movem.l	(sp)+,d0-d2/a0-a2
	rts
.w:	btst	#1,OPL_ISR.w
	beq.s	.w
	move.l	d0,OPL_DATA.w
	rts
; The writes waiting (ad_buf) to the DSP : Timer A's interrupt ; the DSP takes each at once (fast interrupt)
snd_opl_send:
	lea	ad_buf,a0
	move.w	ad_tail,d1
.l:	cmp.w	ad_head,d1
	beq.s	.f
	moveq	#100,d2				; (the port busy too long : the rest at the next tick)
.w:	btst	#1,OPL_ISR.w
	bne.s	.o
	subq.w	#1,d2
	bne.s	.w
	bra.s	.f
.o:	moveq	#0,d0
	move.w	(a0,d1.w),d0
	move.l	d0,OPL_DATA.w
	ifd	OPL_LOG				; (a check : tick << 16 | register << 8 | value ; the log's address, its end at $3d8, $3dc)
	swap	d0
	move.w	opl_tick,d0
	swap	d0
	move.l	a0,-(sp)
	move.l	$3dc.w,a0
	cmp.l	#opl_log+OPL_LOG,a0
	bhs.s	.full
	move.l	d0,(a0)+
	move.l	a0,$3dc.w
.full:	move.l	(sp)+,a0
	endc
	addq.w	#2,d1
	and.w	#2*AD_BUF-1,d1
	bra.s	.l
.f:	move.w	d1,ad_tail
	rts
; a0 = bytes (0 : not here, silence), d0.l = size, a5 = the game's state : a speech of the radio (radio.i), 10 752.7 Hz unsigned
; bytes ; its end : the game's 738 cleared. Keeps every register.
snd_speech:
	tst.l	snd_a5				; (no player : said at once)
	beq.s	.n
	tst.w	machine_tt			; (the TT : its DMA's ring, if there is one)
	beq.s	.p
	tst.l	dma_ring
	bne.s	.p
.n:
	clr.w	$738(a5)
	rts
.p:	move.w	sr,-(sp)
	or.w	#$0700,sr
	clr.w	sp_frac
	move.l	a0,sp_ptr
	move.l	d0,sp_left
	move.l	a5,sp_game
	move.w	#SP_AHEAD,sp_ahead
	move.w	(sp)+,sr
	rts
SP_TICK		equ	11756272	; samples per tick of Timer A, << 16 (10 752.7 Hz / 59.94 Hz)
SP_AHEAD	equ	360		; sent ahead at the start : the DSP's ring never empty (1024 words)
; Timer A : this tick's samples of the speech to the DSP
snd_speech_send:
	move.l	sp_left,d3
	beq.s	.f
	move.l	sp_acc,d0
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
	move.l	sp_ptr,a0
	move.l	#$800080,d0		; (silence)
	bra.s	.e
.l:	moveq	#100,d2
.w:	btst	#1,OPL_ISR.w
	bne.s	.o
	subq.w	#1,d2
	bne.s	.w
	addq.l	#1,d1			; (the port busy too long : the rest at the next tick)
	add.l	d1,d3
	bra.s	.k
.o:	cmp.w	#0,a0
	beq.s	.z
	move.b	(a0)+,d0
.z:	move.l	d0,OPL_DATA.w
.e:	dbra	d1,.l
.k:	move.l	a0,sp_ptr
	move.l	d3,sp_left
	bne.s	.f
	move.l	sp_game,a0
	clr.w	$738(a0)		; (the speech over : the game's)
.f:	rts

; The TT : the DMA sound started on its ring (ST-RAM, allocated once ; none : no sound), looped, mono, 12 517 Hz (O68_RATE), silent
DMA_RING	equ	2048		; bytes (a power of 2)
DMA_AHEAD	equ	512		; samples written ahead of the DMA's reading (41 ms ; a tick : 209)
SP_STEP		equ	56299		; the speech's samples per DMA sample, << 16 (10 752.7 / 12 517)
snd_dma_start:
	movem.l	d0-d2/a0-a2,-(sp)
	move.l	dma_ring,d0
	bne.s	.a
	clr.w	-(sp)				; Mxalloc(DMA_RING, ST-RAM)
	move.l	#DMA_RING,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	move.l	d0,dma_ring
	beq.s	.f
.a:	move.l	d0,a0
	move.w	#DMA_RING/4-1,d1
.c:	clr.l	(a0)+
	dbra	d1,.c
	clr.w	dma_wr
	move.w	#256,dma_dk
	clr.l	sp_left
	clr.b	$ffff8901.w
	move.l	d0,d1
	swap	d1
	move.b	d1,$ffff8903.w			; start
	move.l	d0,d1
	lsr.w	#8,d1
	move.b	d1,$ffff8905.w
	move.b	d0,$ffff8907.w
	add.l	#DMA_RING,d0
	move.l	d0,d1
	swap	d1
	move.b	d1,$ffff890f.w			; end
	move.l	d0,d1
	lsr.w	#8,d1
	move.b	d1,$ffff8911.w
	move.b	d0,$ffff8913.w
	move.b	#$81,$ffff8921.w		; mono, 12 517 Hz
	move.b	#3,$ffff8901.w			; played, looped
.f:	movem.l	(sp)+,d0-d2/a0-a2
	rts

; Timer A on the TT : the AdLib's writes waiting (ad_buf) to the 68030's OPL2 ; the ring filled up to DMA_AHEAD samples past the
; DMA's reading : the OPL2's samples (output() of opl2.py, as opl.a56's ; half while the speech plays, back up in 250 ms) and the
; speech (resampled : linear between two samples ; at half the range, as the DSP's) ; the speech over : the game's 738 cleared.
; Uses d0-d7/a0-a4.
snd_dma_send:
	move.l	dma_ring,d6
	beq	.f
	move.w	#128,d0				; (the music's gain : half while the speech plays, +9 a tick after)
	tst.l	sp_left
	bne.s	.dk
	move.w	dma_dk,d0
	add.w	#9,d0
	cmp.w	#256,d0
	bls.s	.dk
	move.w	#256,d0
.dk:	move.w	d0,dma_dk
	cmp.w	#2,snd_card			; the AdLib's writes
	bne.s	.nw
	tst.l	o68_expt
	beq.s	.nw
	lea	ad_buf,a0
	move.w	ad_tail,d1
.wr:	cmp.w	ad_head,d1
	beq.s	.we
	move.w	(a0,d1.w),d0
	bsr	opl68_write
	ifd	O68_LOG				; (the test : blocks made before it, the write ; scripts/opl68_live.sh)
	move.l	$3e0.w,a2
	move.l	o68_blocks,(a2)+
	move.l	d0,(a2)+
	move.l	a2,$3e0.w
	endc
	addq.w	#2,d1
	and.w	#2*AD_BUF-1,d1
	bra.s	.wr
.we:	move.w	d1,ad_tail
.nw:	move.l	dma_ring,d6
	move.l	d6,a1
	moveq	#0,d1				; where the DMA reads
	move.b	$ffff8909.w,d1
	lsl.l	#8,d1
	move.b	$ffff890b.w,d1
	lsl.l	#8,d1
	move.b	$ffff890d.w,d1
	sub.l	d6,d1
	cmp.l	#DMA_RING,d1
	blo.s	.in
	moveq	#0,d1
.in:	move.w	dma_wr,d5
	move.w	d1,d2
	add.w	#DMA_AHEAD,d2
	sub.w	d5,d2
	and.w	#DMA_RING-1,d2			; samples to write
	cmp.w	#DMA_AHEAD,d2
	bls.s	.ok
	move.w	d1,d5				; (behind the DMA : from where it reads)
	move.w	#DMA_AHEAD,d2
.ok:	bsr	dma_fx				; the OPL2's samples -> dma_mix
	lea	dma_mix,a3
	move.l	sp_left,d3
	move.l	sp_ptr,a0
	move.l	a0,d7
	move.w	sp_frac,d4
	bra.s	.e
.l:	moveq	#0,d0
	tst.l	d3
	beq.s	.put
	tst.l	d7
	beq.s	.z
	move.b	(a0),d0				; (between this sample and the next, by the fraction)
	eor.b	#$80,d0
	ext.w	d0
	cmp.l	#1,d3
	beq.s	.z
	move.b	1(a0),d1
	eor.b	#$80,d1
	ext.w	d1
	sub.w	d0,d1
	move.w	d4,d6
	lsr.w	#1,d6
	muls.w	d6,d1
	add.l	d1,d1
	swap	d1
	add.w	d1,d0
.z:	add.w	#SP_STEP,d4
	bcc.s	.put
	addq.l	#1,a0
	subq.l	#1,d3
	bne.s	.put
	move.l	sp_game,a2
	clr.w	$738(a2)			; (the speech over : the game's)
.put:	ext.l	d0				; speech x 128 + the OPL2's, 8 bits
	lsl.l	#7,d0
	move.w	(a3)+,d1
	ext.l	d1
	add.l	d1,d0
	asr.l	#8,d0
	cmp.w	#127,d0
	ble.s	.p1
	moveq	#127,d0
.p1:	cmp.w	#-128,d0
	bge.s	.p2
	moveq	#-128,d0
.p2:	move.b	d0,(a1,d5.w)
	ifd	O68_LOG				; (the bytes to the DMA)
	move.l	$3e4.w,a2
	move.b	d0,(a2)+
	move.l	a2,$3e4.w
	endc
	addq.w	#1,d5
	and.w	#DMA_RING-1,d5
.e:	dbra	d2,.l
	move.w	d5,dma_wr
	move.w	d4,sp_frac
	move.l	d3,sp_left
	tst.l	d7
	beq.s	.f
	move.l	a0,sp_ptr
.f:	rts

; d2.w = samples (at most DMA_AHEAD) : the OPL2's, as 16-bit words in dma_mix (0 : no AdLib), its gain dma_dk. Keeps d1-d7/a0-a2.
dma_fx:
	movem.l	d1-d7/a0-a2,-(sp)
	lea	dma_mix,a3
	move.w	d2,d7
	cmp.w	#2,snd_card
	bne.s	.ze
	tst.l	o68_expt
	bne	.e
	bra.s	.ze
.z:	clr.w	(a3)+				; (silence)
.ze:	dbra	d7,.z
	bra	.f
.l:	move.w	o68_rd,d0			; the next sum (a block when they are used)
	cmp.w	#O68_EG,d0
	blo.s	.h
	lea	o68_buf,a4
	bsr	opl68_block
	moveq	#0,d0
.h:	lea	o68_buf,a4
	move.l	(a4,d0.w*4),d1
	addq.w	#1,d0
	move.w	d0,o68_rd
	move.l	d1,d0				; output() : x 3, above 6000h an eighth of the rest, saturated
	bpl.s	.p
	neg.l	d0
.p:	move.l	d0,d6
	add.l	d0,d0
	add.l	d6,d0
	cmp.l	#$6000,d0
	bhs.s	.k
	lsl.l	#3,d0
	bra.s	.q
.k:	add.l	#$6000*8-$6000,d0
.q:	tst.l	d1
	bpl.s	.r
	neg.l	d0
.r:	asr.l	#3,d0
	cmp.l	#32767,d0
	ble.s	.c1
	move.l	#32767,d0
.c1:	cmp.l	#-32768,d0
	bge.s	.c2
	move.l	#-32768,d0
.c2:	muls.w	dma_dk,d0
	asr.l	#8,d0
	move.w	d0,(a3)+
.e:	dbra	d7,.l
.f:	movem.l	(sp)+,d1-d7/a0-a2
	rts

; The DSP silent, the matrix back
snd_opl_stop:
	movem.l	d0-d1/a0-a1,-(sp)
	bsr	snd_opl_send
	move.l	#20000,d1
.w:	btst	#1,OPL_ISR.w
	bne.s	.o
	subq.l	#1,d1
	bne.s	.w
	bra.s	.m
.o:	move.l	#$ffffff,OPL_DATA.w
.m:	lea	snd_matrix,a0
	move.w	(a0)+,$ffff8930.w
	move.w	(a0)+,$ffff8932.w
	move.w	(a0)+,$ffff8934.w
	move.w	(a0)+,$ffff8936.w
	move.w	(a0)+,$ffff8938.w
	move.w	(a0)+,$ffff893a.w
	move.w	(a0)+,$ffff8920.w
	movem.l	(sp)+,d0-d1/a0-a1
	rts

; The AdLib's start (0x15041 : the driver's entry 2, the timbres ; the drums' programs, channels 10-26)
snd_adlib:
	movem.l	d0-d1/a0,-(sp)
	move.l	music_at,a0			; (the AdLib's data : the offset after the messages')
	move.l	(a0),d0
	lsl.l	#2,d0
	move.l	8(a0,d0.l),d0
	add.l	d0,a0
	bsr	ad_start
	lea	snd_drums(pc),a0
	moveq	#$a,d0
.d:	moveq	#0,d1
	move.b	(a0)+,d1
	bsr	mu_prog
	addq.w	#1,d0
	cmp.w	#$1a,d0
	bls.s	.d
	movem.l	(sp)+,d0-d1/a0
	rts
snd_drums:	dc.b	$80,$72,$83,$71,$86,$87,$85,$84,$81,$88,$8d,$8f,$90,$91,$93,$8c,$8b
	even
	include	"opl_dsp.i"
	include	"loader_dsp.i"
	section	data
dg_loader:	incbin	"loader.boot"
	dcb.b	(512-DSP_LOADER_BOOT_WORDS)*3,0
	even
opl_code:	incbin	"opl.dsp"
	even
opl_tables:	incbin	"opl_tab.bin"
OPL_TABLE_WORDS	equ	(*-opl_tables)/4
	section	bss
snd_matrix:	ds.w	7
	ifd	OPL_LOG
opl_tick:	ds.w	1
opl_log:	ds.b	OPL_LOG
	even
	endc
	section	text
	section	data
	ifnd	SND_CARD
SND_CARD	equ	2
	endc
snd_card:	dc.w	SND_CARD	; 2 the AdLib, 1 the MT-32, 0 no sound (-DSND_CARD=n ; sndmenu.i : the player's choice)
	ifnd	SND_SAMPLES
SND_SAMPLES	equ	0
	endc
snd_samples:	dc.w	SND_SAMPLES	; 1 : the music with samples (BETA, sampler.i ; snd_card 1 then) (-DSND_SAMPLES=1)
	ifd	MUSIC_FILE
music_at:	dc.l	0		; DATA\MUSIC.DAT, read by snd_music_load (the installer's : install.i)
music_name:	dc.b	"DATA\MUSIC.DAT",0
	even
	else
music_at:	dc.l	music_bin	; (the tests : music.bin in the program, data of the copy : never distributed)
music_bin:	incbin	"music.bin"
	even
	endc
	section	bss
snd_a5:		ds.l	1		; the player's state - SND_FIRST
snd_a5fx:	ds.l	1		; the effects' (snd_a5, but with samples : snd_dgroup_fx's)
snd_old_ta:	ds.l	1		; Timer A's vector before us
mu_txon:	ds.b	1		; the MIDI ACIA's transmitter interrupt on
	even
	ifd	MIDI_LOG
midi_log:	ds.b	MIDI_LOG
	even
	endc
sp_ptr:		ds.l	1		; the speech : its next byte (0 : silence), bytes left, the game's state
sp_left:	ds.l	1
sp_game:	ds.l	1
sp_acc:		ds.l	1		; samples due, << 16
sp_ahead:	ds.w	1
sp_frac:	ds.w	1		; the TT : the speech's sample, fraction
dma_wr:		ds.w	1		; the TT : the next byte written in the DMA's ring
dma_ring:	ds.l	1		; its address (ST-RAM ; 0 : none)
dma_dk:		ds.w	1		; the OPL2's gain, /256
o68_rd:		ds.w	1		; the next sum of the block (O68_EG : none left)
o68_buf:	ds.l	O68_EG		; the block's sums
dma_mix:	ds.w	DMA_AHEAD	; the OPL2's samples of this tick
	ifd	O68_LOG
o68_lgw:	ds.l	2*65536
o68_lgo:	ds.b	1600000
	endc
snd_dgroup:	ds.b	SND_LAST-SND_FIRST
snd_dgroup_fx:	ds.b	SND_LAST-SND_FIRST
	section	text

; The music's data (make_music.py) : DATA\MUSIC.DAT read into memory of its own -> music_at ; Z set : not there (the programs of the
; campaign : MUSIC_FILE) ; the tests : music.bin in the program, nothing to do. All registers kept.
snd_music_load:
	ifd	MUSIC_FILE
	movem.l	d1-d7/a0-a6,-(sp)
	tst.l	music_at
	bne	.ok
	clr.w	-(sp)				; Fsfirst
	pea	music_name
	move.w	#$4e,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bne.s	.no
	move.w	#$2f,-(sp)			; (Fgetdta)
	trap	#1
	addq.l	#2,sp
	move.l	d0,a0
	move.l	26(a0),d6
	move.w	#3,-(sp)			; Mxalloc(size, any memory)
	move.l	d6,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq.s	.no
	move.l	d0,a5
	clr.w	-(sp)				; Fopen, Fread, Fclose
	pea	music_name
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi.s	.no
	move.w	d0,d7
	move.l	a5,-(sp)
	move.l	d6,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d5
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	d6,d5
	bne.s	.no
	move.l	a5,music_at
.ok:	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts
	else
	moveq	#1,d0
	rts
	endc
	include	"sampler.i"
