; campinst.i - CAMP.PRG before any video change (falcon.i's pre_video, TOS text) : the installer (install.i : the player's copy
; converted, the first time), the texts read (DATA\TEXTS.DAT), the music read (sound.i snd_music_load), then the sound's choice (-DSND_MENU : sndmenu.i). -> Z = 1 : quit.

pre_video:
	ifnd	OPEN_TEST			; (OPENT.PRG : its drive holds the files made by Python, scripts/opening_test.sh)
	bsr	in_install
	beq.s	.f
	endc
	bsr	cm_texts_load
	beq.s	.f
	bsr	snd_music_load
	bne.s	.m
	lea	cm_t_nomusic(pc),a0
	bsr	in_print
	lea	in_t_key(pc),a0
	bsr	in_print
	move.w	#7,-(sp)		; Crawcin
	trap	#1
	addq.l	#2,sp
	moveq	#0,d0
	rts
.m:
	ifd	SND_MENU
	bra	snd_menu
	else
	moveq	#1,d0
	endc
.f:	rts

; -> DATA\TEXTS.DAT into cm_texts (campaign.i's texts : make_cmtext.py). Z = 0 : read ; else a message, a key, Z = 1.
cm_texts_load:
	movem.l	d1-d3/a0-a1,-(sp)
	lea	cm_n_texts(pc),a0
	moveq	#0,d0
	move.l	#CT_LEN,d1
	lea	cm_texts,a1
	bsr	in_read
	cmp.l	#CT_LEN,d0
	beq.s	.ok
	lea	cm_t_notexts(pc),a0
	bsr	in_print
	lea	in_t_key(pc),a0
	bsr	in_print
	move.w	#7,-(sp)		; Crawcin
	trap	#1
	addq.l	#2,sp
	moveq	#0,d0
	bra.s	.r
.ok:	moveq	#1,d0
.r:	movem.l	(sp)+,d1-d3/a0-a1
	rts

	ifd	CM_CAMPAIGN			; (given on the command line : campaign.i, included later, sets 0 else)
cm_n_texts:	dc.b	"DATA\TEXTS",'0'+CM_CAMPAIGN,".DAT",0	; (SO1.EXE's, SO2.EXE's range : make_cmtext.py, the installer's in_texts1, 2)
	else
cm_n_texts:	dc.b	"DATA\TEXTS.DAT",0
	endc
cm_t_notexts:	dc.b	"DATA\TEXTS.DAT : missing or unreadable.",0
cm_t_nomusic:	dc.b	"DATA\MUSIC.DAT : missing or unreadable.",0
	even

	include	"install.i"
