; inst_t.s - INSTT.PRG : test of the installer (install.i) : the player's copy (WC2.EXE, GAMEDAT\) -> DATA\*.DAT, compared to the bit
; with the Python tools by scripts/install_test.sh. Plain GEMDOS, no video.

	section	text
start:
	move.l	4(sp),a5		; basepage : Mshrink
	lea	stack_top,sp
	move.l	$0c(a5),d0
	add.l	$14(a5),d0
	add.l	$1c(a5),d0
	add.l	#$100,d0
	move.l	d0,-(sp)
	move.l	a5,-(sp)
	clr.w	-(sp)
	move.w	#$4a,-(sp)
	trap	#1
	lea	12(sp),sp
	pea	it_dir		; Dcreate("DATA") (already there : an error, without effect)
	move.w	#$39,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	#IN_ALL,-(sp)		; Malloc : the output, the buffers
	move.w	#$48,-(sp)
	trap	#1
	addq.l	#6,sp
	tst.l	d0
	beq	.err
	move.l	d0,a0
	bsr	in_setup
	bsr	it_clock
	move.l	d0,it_t0
	bsr	in_check		; the copy recognised
	tst.l	d0
	beq.s	.ck
	bsr	in_print		; (its message)
	bra	.err
.ck:	bsr	it_clock		; its time : 1/200 s, printed
	sub.l	it_t0,d0
	lea	it_t_time+20,a0
	moveq	#6-1,d2
.dg:	divul.l	#10,d1:d0
	add.b	#'0',d1
	move.b	d1,-(a0)
	dbra	d2,.dg
	lea	it_t_time,a0
	bsr	in_print
	bsr	it_clock
	move.l	d0,it_lap0
	bsr	in_texts		; DATA\TEXTS.DAT, TEXTS1.DAT, TEXTS2.DAT
	tst.l	d0
	bne	.err
	bsr	in_texts1
	tst.l	d0
	bne	.err
	bsr	in_texts2
	tst.l	d0
	bne	.err
	bsr	in_music		; DATA\MUSIC.DAT
	tst.l	d0
	bmi	.err
	lea	in_n_music(pc),a0
	move.l	a5,a1
	bsr	in_write
	tst.l	d0
	bne	.err
	lea	it_l_music,a0
	bsr	it_lap
	lea	it_pieces,a4	; FLIGHT.DAT's pieces, each in DATA\NAME.BIN
.pc:	move.l	(a4)+,d0
	beq.s	.ok
	move.l	d0,a3
	move.w	(a4)+,d0		; (a FONTS.FNT block for in_font)
	jsr	(a3)
	tst.l	d0
	bmi	.err
	move.l	a4,a0
	move.l	a5,a1
	bsr	in_write
	tst.l	d0
	bne	.err
.nx:	tst.b	(a4)+
	bne.s	.nx
	move.l	a4,d0
	addq.l	#1,d0
	and.b	#$fe,d0
	move.l	d0,a4
	bra.s	.pc
.ok:	lea	it_l_pieces,a0
	bsr	it_lap
	lea	it_n_sets,a0		; the recipe's image sets -> DATA\SETS.BIN (from offset 0)
	bsr	in_create
	bmi	.err
	bsr	in_recipe
	move.l	d0,d7
	bsr	in_close
	or.l	d0,d7
	bne	.err
	lea	it_l_sets,a0
	bsr	it_lap
	bsr	in_flight		; DATA\FLIGHT.DAT
	tst.l	d0
	bne	.err
	lea	it_l_flight,a0
	bsr	it_lap
	clr.w	in_scg
	bsr	in_scenes		; SCENE.IN, SCENE.INR, FLYSCENE.IN, FLYSCENE.INR
	tst.l	d0
	bne	.err
	move.w	#4,in_scg
	bsr	in_scenes		; SCENE1.IN, SCENE1.INR, SCENE2.IN, SCENE2.INR
	tst.l	d0
	bne	.err
	lea	it_l_scenes,a0
	bsr	it_lap
	bsr	in_closeall
	bsr	it_clock		; the whole time
	sub.l	it_t0,d0
	lea	it_t_all+20,a0
	moveq	#6-1,d2
.dh:	divul.l	#10,d1:d0
	add.b	#'0',d1
	move.b	d1,-(a0)
	dbra	d2,.dh
	lea	it_t_all,a0
	bsr	in_print
	pea	it_t_ok
	bra.s	.out
.err:	pea	it_t_err
.out:	move.w	#9,-(sp)		; Cconws
	trap	#1
	addq.l	#6,sp
	clr.w	-(sp)
	trap	#1

	include	"gamedat.i"
	include	"install.i"

	section	data
it_pieces:	dc.l	in_pal16
		dc.w	0
		dc.b	"DATA\PAL16.BIN",0
		even
		dc.l	in_trig
		dc.w	0
		dc.b	"DATA\TRIG.BIN",0
		even
		dc.l	in_font
		dc.w	2
		dc.b	"DATA\FONT.BIN",0
		even
		dc.l	in_font
		dc.w	1
		dc.b	"DATA\VFONT.BIN",0
		even
		dc.l	in_mission
		dc.w	0
		dc.b	"DATA\MISSION.BIN",0
		even
		dc.l	in_base
		dc.w	0
		dc.b	"DATA\BASE.BIN",0
		even
		dc.l	0
it_n_sets:	dc.b	"DATA\SETS.BIN",0
it_dir:		dc.b	"DATA",0
it_t_ok:	dc.b	"INSTT : done",13,10,0
it_t_time:	dc.b	"INSTT : check 000000 / 200 s",0
it_t_all:	dc.b	"INSTT : whole 000000 / 200 s",0
	even
it_t0:	dc.l	0
it_lap0:	dc.l	0
it_t_lap:	dc.b	"INSTT : ........ 000000",0
it_l_music:	dc.b	"music   "
it_l_pieces:	dc.b	"pieces  "
it_l_sets:	dc.b	"sets    "
it_l_flight:	dc.b	"flight  "
it_l_scenes:	dc.b	"scenes  "
	even
	even
	section	text
; a0 = a phase's name (8 characters) -> "INSTT : name NNNNNN" : 1/200 s since the last lap
it_lap:
	movem.l	d0-d2/a0-a1,-(sp)
	lea	it_t_lap+8,a1
	moveq	#8-1,d1
.c:	move.b	(a0)+,(a1)+
	dbra	d1,.c
	bsr	it_clock
	move.l	d0,d1
	sub.l	it_lap0,d0
	move.l	d1,it_lap0
	lea	it_t_lap+23,a0
	moveq	#6-1,d2
.d:	divul.l	#10,d1:d0
	add.b	#'0',d1
	move.b	d1,-(a0)
	dbra	d2,.d
	lea	it_t_lap,a0
	bsr	in_print
	movem.l	(sp)+,d0-d2/a0-a1
	rts

; -> d0.l = the 200 Hz clock ($4ba, read in supervisor mode)
it_clock:
	movem.l	d1-d2/a0-a2,-(sp)
	pea	.get(pc)
	move.w	#38,-(sp)		; Supexec
	trap	#14
	addq.l	#6,sp
	movem.l	(sp)+,d1-d2/a0-a2
	rts
.get:	move.l	$4ba.w,d0
	rts
	section	data
it_t_err:	dc.b	"INSTT : error",13,10,0
	even
	section	bss
	ds.b	8192
stack_top:
