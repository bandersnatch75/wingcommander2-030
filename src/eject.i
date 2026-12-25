; eject.i - the ejections of Wing Commander II (model : tools-py/wc/eject.py ; checked by test_eject.py, then ONLY=eject
; scripts/loop68_test.sh) : the player's (Ctrl+E, 0x675b : B0 = 2, the flight over), a wingman's (0x46890, instead of dying), his
; pod (0x4693d, when his ship's life is out : an object of class 2Ch, PILOTANM.VGA's images).

EJ_SYSTEM	equ	$4694		; (the ejection system's damage : 4 destroyed)
EJ_CTRL		equ	$1800		; (D148 : Ctrl held)

; Ctrl+E just pressed (keys_step) : ejected (B0 = 2) when 0x16ac7(0, damage) is 0, else the sound 638h ; nothing if the system is
; destroyed or without Ctrl.
ej_key:
	move.w	SHIFTS(a5),d0
	and.w	#EJ_CTRL,d0
	beq.s	.r
	moveq	#0,d0
	move.b	EJ_SYSTEM(a5),d0
	cmp.b	#4,d0
	beq.s	.r
	ext.w	d0
	bsr	flight_random3
	tst.w	d0
	bne.s	.no
	move.w	#2,$b0(a5)
.r:	rts
.no:	movem.l	d0-d4,-(sp)		; (0x9b7c)
	move.w	#$638,d0
	moveq	#$7f,d1
	moveq	#$64,d2
	moveq	#1,d3
	moveq	#1,d4
	bsr	snd_play
	movem.l	(sp)+,d0-d4
	rts

; d0.w = a ship of the wing (the first 10, not of side 1, 7170 set, a fighter) : its pilot ejects (0x46890). Keeps everything.
ej_wingman:
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	d0,d7
	moveq	#9,d1
	bsr	w_radio
	move.w	d7,$cdaa(a5)
	move.w	d7,d0
	moveq	#9,d1
	bsr	w_state
	bsr	w_agony
	move.w	d0,O_SPIN(a5,d7.w*2)
	move.w	d0,O_DEPART(a5,d7.w*2)
	move.w	O_PILOT(a5,d7.w*2),d1
	mulu.w	#60,d1			; (the PC's 16 bits : pilot -1, a ship without one, writes 75C9h)
	add.w	#$7605,d1
	and.l	#$ffff,d1
	cmp.w	#$75c9,d1		; (that byte : the high one of a word in the 68000's order, AI record 9)
	bne.s	.pm
	subq.w	#1,d1
.pm:	move.b	#3,(a5,d1.l)
	move.w	d7,d0
	bsr	w_fireball
	move.w	d7,d0			; (its class may have changed : the ship is its own explosion)
	bsr	w_rec
	move.w	$28(a0),d0
	move.w	d7,d1
	bsr	w_blast
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq.s	.s
	SOUND	4,d7,10
.s:	move.w	#1,$9180(a5)
	clr.w	$9182(a5)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; d0.w = the ship whose pilot ejected, its life out : his pod there (0x4693d : class 2Ch, still ; its images, PILOTANM.VGA : loaded
; once by the original, its far pointer 3F6B ; here : in the data, the pointer made not zero). Keeps everything.
ej_pod:
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	d0,d7
	moveq	#$2c,d0
	bsr	w_class
	tst.l	$eb(a0)
	bne.s	.l
	move.b	#$2c,$eb(a0)		; (the PC's order : not in state68's map)
.l:	move.w	d7,d0
	moveq	#$2c,d1
	moveq	#-1,d2
	bsr	w_create
	move.w	d7,d0
	mulu.w	#12,d0
	lea	O_SPEED(a5,d0.l),a0
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)
	move.w	#1,$9182(a5)
	moveq	#0,d0
	move.w	O_PILOT(a5,d7.w*2),d1
.p:	cmp.w	$c1b6(a5,d0.w*2),d1
	bne.s	.p1
	cmp.w	#7,d0
	beq.s	.p2
	or.b	#2,$cc89(a5,d0.w)
	bra.s	.p3
.p2:	or.b	#2,$cc91(a5)		; (the low byte of the word CC90 on the PC)
.p3:	cmp.w	G_WINGMAN(a5),d7
	bne.s	.p1
	move.w	#-1,G_WINGMAN(a5)
.p1:	addq.w	#1,d0
	cmp.w	#8,d0
	blo.s	.p
	movem.l	(sp)+,d0-d7/a0-a4
	rts
