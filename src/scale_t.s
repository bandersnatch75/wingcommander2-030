; scale_t.s - test of src/scale.i (rotated reduction) against the Python model :
; the cases of build/data/echt.bin (tools-py/wc/test_scale.py case) are drawn one by one into a
; buffer (background $ff, or $00ff in 16 bits with an identity palette), written with the final state to
; C:\ECHT.BIN ; then test_scale.py compare (scripts/scale_test.sh).
; -DECH_BPP=2 : 16-bit output ; -DBENCH=1 : measure (16 bits, on the screen, no file) : every
; case REPET times, time per case on the console.

	ifnd	SCL_BPP
SCL_BPP		equ	1
	endc
	ifd	BENCH
SCL_LINE	equ	640		; the 16-bit screen
REPET		equ	20
	else
SCL_LINE	equ	320*SCL_BPP
	endc

	include	"falcon.i"
	include	"scale.i"

main:
	lea	payload,a0
	lea	2(a0),a1
	move.l	a1,scl_trig
	lea	palette,a1		; identity palette (16 bits : the word = the index)
	move.l	a1,scl_palette
	moveq	#0,d0
.pal:	move.w	d0,(a1)+
	addq.w	#1,d0
	cmp.w	#256,d0
	bne.s	.pal
	ifd	BENCH
	move.l	a6,scl_target
	bra	mesure
	else
	move.l	#buffer,scl_target
	clr.w	-(sp)			; Fcreate("ECHT.BIN")
	pea	name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.w	d0
	bmi	.over
	move.w	d0,fname
	moveq	#0,d7			; case
.case:	cmp.w	payload,d7
	beq.s	.ferme
	lea	buffer,a0		; background
	ifeq	SCL_BPP-1
	move.l	#$ffffffff,d0
	else
	move.l	#$00ff00ff,d0
	endc
	move.w	#320*200*SCL_BPP/4-1,d1
.f:	move.l	d0,(a0)+
	dbra	d1,.f
	move.w	d7,d0
	move.w	d7,-(sp)
	bsr	set_case
	bsr	scl_draw
	move.w	(sp)+,d7
	move.l	#320*200*SCL_BPP,d0
	lea	buffer,a0
	bsr	write
	moveq	#2,d0
	lea	scl_state,a0
	bsr	write
	addq.w	#1,d7
	bra.s	.case
.ferme:	move.w	fname,-(sp)		; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.over:	rts

; d0.l bytes from a0 -> file (Fwrite). Keeps d7.
write:	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	fname,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	rts
	endc

; d0.w = number of the case -> variables of scale.i, a0 = image. Keeps d7.
set_case:
	lea	payload,a1		; (no "payload+722" : computed wrongly by vasm in TOS output)
	lea	2+720(a1),a1
	mulu	#24,d0
	add.l	d0,a1
	lea	payload,a0
	add.l	(a1)+,a0
	move.w	(a1)+,scl_x
	move.w	(a1)+,scl_y
	move.w	(a1)+,scl_s
	move.w	(a1)+,scl_angle
	move.w	(a1)+,scl_flags
	lea	scl_clip,a2
	move.l	(a1)+,(a2)+
	move.l	(a1)+,(a2)+
	move.w	(a1)+,scl_state
	rts

	ifd	BENCH
; Every case REPET times on the screen (no erasing) ; counter at 200 Hz ($4ba).
mesure:
	move.w	#1,exit_wait
	move.l	$4ba.w,d6
	move.w	#REPET-1,d5
.r:	moveq	#0,d7
.c:	cmp.w	payload,d7
	beq.s	.s
	move.w	d7,d0
	movem.l	d5-d7,-(sp)
	bsr	set_case
	bsr	scl_draw
	movem.l	(sp)+,d5-d7
	addq.w	#1,d7
	bra.s	.c
.s:	dbra	d5,.r
	move.l	$4ba.w,d0
	sub.l	d6,d0			; ticks of 5 ms
	mulu	#5000,d0		; -> us
	move.w	payload,d1
	mulu	#REPET,d1
	divu.l	d1,d0			; us per case
	lea	wctext,a0
	move.l	a0,exit_msg
	lea	t_mes,a1
.t:	move.b	(a1)+,(a0)+
	bne.s	.t
	subq.l	#1,a0
	bsr	utoa
	lea	t_us,a1
.t2:	move.b	(a1)+,(a0)+
	bne.s	.t2
	rts

	endc

	section	data
name:	dc.b	"ECHT.BIN",0
	ifd	BENCH
t_mes:	dc.b	"MEASURE turned reduction, 16 bits : ",0
t_us:	dc.b	" us per image (average of the cases)",13,10,0
	endc
	even
payload:	incbin	"echt.bin"
	even

	section	bss
fname:	ds.w	1
palette:	ds.w	256
	ifd	BENCH
wctext:		ds.b	256
	else
buffer:		ds.b	320*200*SCL_BPP
	endc
