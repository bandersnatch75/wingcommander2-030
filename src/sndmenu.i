; sndmenu.i - before any video change (-DSND_MENU : falcon.i's pre_video, TOS text) : the screen of the machine (hardware.i), the
; sound's choice below it (screen_sound : 1 no sound, 2 the AdLib on the DSP, 3 a Roland MT-32 on the MIDI port, 4 the music with
; samples, BETA ; 10 s : 2), then the
; MT-32's start on that screen (snd_mt32) ; Wing Commander 030's. -> Z = 1 : the machine does not fit (quit).

SND_WAIT	equ	8		; ticks of 200 Hz after each start message (40 ms ; the original : 240 ms, 28 s)

	ifnd	CAMPAIGN
pre_video:				; (CAMP.PRG's : campinst.i, the installer first)
	bsr	snd_music_load
	endc
snd_menu:
	bsr	screen_hardware
	beq.s	.f
	bsr	screen_sound
	cmp.w	#1,snd_card
	bne.s	.d
	tst.w	snd_samples			; (the music with samples : no MT-32 to start)
	bne.s	.d
	bsr	snd_mt32
.d:	moveq	#1,d0				; (Z = 0 : go on)
.f:	rts

; The MT-32's start : the original's 118 messages of music.bin (the driver's byte to 7F007F, its text to the display, the 59 timbres of
; WING2.TIM block 0 and their patches ; make_music.py) by Midiws, each followed by SND_WAIT ticks of 200 Hz (the MT-32 needs ~40 ms
; after a long message) ; their number shown ; Esc : the rest skipped (no MT-32) : no sound.
snd_mt32:
	movem.l	d3-d7/a4-a6,-(sp)
	move.w	mt_line,d0
	addq.w	#1,d0
	lea	snd_t_start(pc),a0
	bsr	mt_centre
	move.w	mt_line,d0
	addq.w	#2,d0
	lea	snd_t_esc(pc),a0
	bsr	mt_centre
	move.l	music_at,a4
	move.l	(a4),d0
	lsl.l	#2,d0
	move.l	4(a4,d0.l),d0
	lea	(a4,d0.l),a4
	move.w	(a4)+,d6			; messages
	moveq	#0,d5				; sent
.m:	bsr	mt_esc				; (Esc : at once, before each message)
	bne	.x
	move.w	(a4)+,d4			; length
	move.l	a4,-(sp)			; Midiws(length - 1, bytes)
	move.w	d4,d0
	subq.w	#1,d0
	move.w	d0,-(sp)
	move.w	#12,-(sp)
	trap	#14
	addq.l	#8,sp
	add.w	d4,a4
	btst	#0,d4
	beq.s	.e
	addq.l	#1,a4
.e:	addq.w	#1,d5
	move.w	mt_line,d0			; "n / 118"
	addq.w	#4,d0
	moveq	#0,d1
	move.w	mt_c0,d1
	add.w	#MT_WIDTH/2-4,d1
	bsr	mt_pos
	lea	mt_buf,a1
	moveq	#0,d0
	move.w	d5,d0
	bsr	mt_dec_buf
	move.b	#' ',(a1)+
	move.b	#'/',(a1)+
	move.b	#' ',(a1)+
	moveq	#0,d0
	move.w	d6,d0
	bsr	mt_dec_buf
	clr.b	(a1)
	lea	mt_buf,a0
	bsr	mt_txt
	move.l	$4ba.w,d7
	add.l	#SND_WAIT,d7
.w:	bsr	mt_esc				; (Esc : the rest skipped)
	bne.s	.x
	cmp.l	$4ba.w,d7
	bhi.s	.w
	cmp.w	d6,d5
	blt	.m
	bra.s	.y
.x:	clr.w	snd_card			; (Esc : no MT-32 : no sound)
.y:	bsr	mt_empty			; (the text stays until the game's screen)
	movem.l	(sp)+,d3-d7/a4-a6
	rts
; the keys waiting read (Bconin) -> Z = 0 if one of them is Esc
mt_esc:
	move.l	d3,-(sp)
	moveq	#0,d3
.k:	bsr	mt_key
	beq.s	.f
	move.w	#2,-(sp)
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
	swap	d0
	cmp.b	#1,d0
	bne.s	.k
	moveq	#1,d3
	bra.s	.k
.f:	tst.w	d3
	movem.l	(sp)+,d3		; (movem : the flags kept)
	rts
snd_t_start:	dc.b	"PREPARING THE ROLAND MT-32 (MIDI)",0
snd_t_esc:	dc.b	"(ESC : SKIP, NO SOUND)",0
	even
	include	"hardware.i"
