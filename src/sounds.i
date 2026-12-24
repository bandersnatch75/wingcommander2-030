; sounds.i - the sounds of the flight : which effect, when, how loud, on which side (0x8548, 0x8577, 0x8595, 0x8388 of WC2.EXE) ;
; which piece of music (0x8293, 0x817c). Model :
; flight.py (play, stop, play_at), sounds.py, checked against the original ; this code : scripts/loop68_test.sh.
; The driver behind : sound.i (music.i, adlib.i, opl.a56) ; without it (SOUND not defined) : nothing.
; -DSOUND_LOG=1 (LOOPT.PRG) : the calls written in the state instead, A54C (12 bytes each : record or -1 stop, flags, volume, pan, id,
; priority ; SND_MOST at most), their number at A70C ; the
; pieces asked for at A710 (number, mode ; 16 at most), their number at A70E.

G_SOUND_ON	equ	$70e		; effects on
G_COMBAT	equ	$712		; a fight (pieces 0 to 5) ; the music on
G_MUSIC_ON	equ	$714
G_PASSING	equ	$718		; ship whose engine is heard, -1 : none ; then steps before the next one
G_ENGINE	equ	$552		; record 2 : note (+0), time (+2), target (+4)
G_PAN_SCREEN	equ	$88e		; pan of the keys of each screen of the cockpit
G_LAUNCHES	equ	$ae4e
G_ALARM		equ	$b17c		; handles : shield alarm, afterburner
G_SOUND_AB	equ	$c41a
SND_LIST	equ	$a54c
SND_MOST	equ	36
EFFECTS		equ	$540

PLAY	macro				; record, pan, id, priority : every register kept
	movem.l	d0-d4,-(sp)
	move.w	\2,d2
	move.w	#\1,d0
	moveq	#\3,d3
	moveq	#\4,d4
	moveq	#$7f,d1
	bsr	snd_play
	movem.l	(sp)+,d0-d4
	endm

; d0.w = record, d1.w = volume, d2.w = pan, d3.w = id, d4.w = priority (0x8548) -> d0.l = handle, 0 : none. Keeps the others.
snd_play:
	tst.w	G_SOUND_ON(a5)
	beq	.no
	ifd	SOUND_LOG
	movem.l	d5/a0,-(sp)
	move.w	$a70c(a5),d5
	cmp.w	#SND_MOST,d5
	bhs.s	.l
	addq.w	#1,$a70c(a5)
	mulu.w	#12,d5
	lea	SND_LIST(a5,d5.l),a0
	move.w	d0,(a0)+
	clr.w	(a0)+
	movem.w	d1-d4,(a0)
.l:	movem.l	(sp)+,d5/a0
	move.l	#SND_LIST,d0
	rts
	endc
	ifd	SOUND
	movem.l	d1-d7/a0-a6,-(sp)
	moveq	#0,d5
	move.w	d0,d5
	lea	(a5,d5.l),a0
	move.l	snd_a5fx,d0
	beq.s	.off
	move.l	d0,a5
	moveq	#0,d0
	SND_LOCK
	bsr	mu_13f4d
	SND_UNLOCK
.off:	movem.l	(sp)+,d1-d7/a0-a6
	rts
	endc
.no:	moveq	#0,d0
	rts

; d0.l = handle (0 : nothing), d1.w = id (0 : any) : stopped (0x8577). Keeps every register.
snd_stop:
	tst.l	d0
	beq	.f
	ifd	SOUND_LOG
	movem.l	d5/a0,-(sp)
	move.w	$a70c(a5),d5
	cmp.w	#SND_MOST,d5
	bhs.s	.l
	addq.w	#1,$a70c(a5)
	mulu.w	#12,d5
	lea	SND_LIST(a5,d5.l),a0
	move.w	#-1,(a0)+
	clr.l	(a0)+
	clr.w	(a0)+
	move.w	d1,(a0)+
	clr.w	(a0)
.l:	movem.l	(sp)+,d5/a0
	endc
	ifd	SOUND
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5fx,d2
	beq.s	.off
	move.l	d2,a5
	SND_LOCK
	bsr	mu_14324
	SND_UNLOCK
.off:	movem.l	(sp)+,d0-d7/a0-a6
	endc
.f:	rts

; d0 = effect << 16 | priority, d1.w = object (0x8595) : its volume with the distance, its pan with the side. Keeps every register.
w_sound:
	tst.w	G_SOUND_ON(a5)
	beq	.r
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	d0,-(sp)
	move.w	d1,-(sp)
	muls.w	#12,d1
	lea	O_POS(a5,d1.l),a0
	lea	O_POS+12*67(a5),a1
	lea	snd_v,a2
	bsr	v_sub
	move.l	a2,a0
	bsr	v_len
	divs.l	#500,d0
	asr.l	#8,d0
	moveq	#$7f,d1
	sub.w	d0,d1
	cmp.w	#10,d1
	blt.s	.f
	move.w	d1,-(sp)
	bsr	v_norm
	lea	O_RIGHT+12*67(a5),a1
	bsr	v_dot
	asl.l	#6,d0
	asr.l	#8,d0
	moveq	#$40,d2
	sub.w	d0,d2			; pan
	move.w	(sp)+,d1		; volume
	move.w	(sp),d3			; id : the object
	movem.w	2(sp),d0/d4
	cmp.w	#8,d0
	bne.s	.i
	moveq	#1,d3			; (guns of the turrets : two voices in turn)
	and.w	G_LAUNCHES(a5),d3
	add.w	#$40,d3
	addq.w	#1,G_LAUNCHES(a5)
.i:	lsl.w	#3,d0
	add.w	#EFFECTS,d0
	bsr	snd_play
.f:	addq.l	#6,sp
	movem.l	(sp)+,d0-d7/a0-a4
.r:	rts

; Each step (0x8388) : the music ; a ship near, in the view, that will be behind the camera in 20 steps : its engine is heard.
snd_passing:
	bsr	snd_music
	tst.w	G_SOUND_ON(a5)
	beq	.r
	moveq	#0,d7
.l:	move.w	O_TYPE(a5,d7.w*2),d0
	cmp.w	G_PASSING(a5),d7
	bne.s	.t
	cmp.w	#12,d0
	bge.s	.t
	move.w	#-1,G_PASSING(a5)
.t:	sub.w	#12,d0
	cmp.w	#2,d0
	bhi	.n
	cmp.w	#HIDDEN,O_SCREEN_X(a5,d7.w*2)
	beq	.n
	cmp.w	#$4f6,O_DEPTH(a5,d7.w*2)
	bhs	.n
	cmp.w	#-1,G_PASSING(a5)
	bne	.on
	move.w	d7,d1
	muls.w	#12,d1
	lea	O_POS(a5,d1.l),a0
	lea	O_POS+12*67(a5),a1
	lea	snd_v,a2
	bsr	v_sub
	lea	O_SPEED(a5,d1.l),a0
	lea	snd_w,a2
	move.l	#20<<8,d0
	bsr	v_times
	lea	snd_w,a0
	lea	snd_v,a1
	bsr	v_add			; (a2 = snd_w : where it will be, from the camera)
	bsr	v_dot
	cmp.l	#$dd,d0
	bge.s	.n
	tst.w	d7
	bne.s	.go
	tst.w	$7d52(a5)
	bne.s	.n
.go:	move.w	d7,G_PASSING(a5)
	move.w	#6,G_PASSING+2(a5)
	move.b	#12,G_ENGINE(a5)
	move.w	#$0200,G_ENGINE+2(a5)	; (bytes of the PC : 2)
	move.b	#$70,G_ENGINE+4(a5)
	move.w	d7,d1
	move.l	#2<<16|8,d0
	bsr	w_sound
	bra.s	.n
.on:	cmp.w	G_PASSING(a5),d7
	bne.s	.n
	subq.w	#1,G_PASSING+2(a5)
	bne.s	.n
	move.w	#-1,G_PASSING(a5)
.n:	addq.w	#1,d7
	cmp.w	#70,d7
	blt	.l
.r:	rts

; Shields nearly gone in a worn out ship, each step : the alarm, again every 10 steps (0x96bf) ; over : snd_alarm_off.
snd_alarm:
	tst.l	G_ALARM(a5)
	beq.s	.go
	move.w	G_STEPS(a5),d0
	ext.l	d0
	divs.w	#10,d0
	swap	d0
	tst.w	d0
	bne.s	.f
.go:	move.w	#$640,d0
	moveq	#$7f,d1
	moveq	#$40,d2
	moveq	#1,d3
	moveq	#1,d4
	bsr	snd_play
	move.l	d0,G_ALARM(a5)
.f:	rts
snd_alarm_off:
	move.l	G_ALARM(a5),d0
	beq.s	.f
	moveq	#1,d1
	bsr	snd_stop
	clr.l	G_ALARM(a5)
	clr.b	$b175(a5)
.f:	rts

; --- music ---------------------------------------------------------------------------------------------
; The piece that suits the situation, one step in 16 or when a piece is over (0x8293). a5 = state.
snd_music:
	tst.w	G_MUSIC_ON(a5)
	beq	.r
	moveq	#15,d0
	and.w	G_STEPS(a5),d0
	beq.s	.due
	bsr	snd_over
	beq	.r
.due:	tst.w	G_COMBAT(a5)
	beq.s	.calm
	movem.l	d2-d7/a2-a4,-(sp)
	clr.w	$710(a5)
	moveq	#0,d7
	moveq	#3,d6			; a missile after the player
	bsr	a_missile_after
	bne.s	.got
	moveq	#1,d6			; an enemy on his tail
	bsr	a_on_my_tail
	bpl.s	.got
	moveq	#2,d6			; he is on the tail of his target
	move.b	O_TARGET(a5),d7
	ext.w	d7
	move.w	d7,d1
	bsr	a_gone
	bne.s	.wear
	moveq	#0,d1
	bsr	a_look
	cmp.w	#-70,G_AHEAD(a5)
	bge.s	.wear
	cmp.w	#90,G_SEEN_FROM(a5)
	ble.s	.wear
	cmp.w	#4000,G_RANGE(a5)
	blt.s	.got
.wear:	bsr	snd_danger
	moveq	#0,d6
	cmp.w	#5,d0
	blt.s	.got
	moveq	#5,d6
	cmp.w	#$28,d0
	blt.s	.got
	moveq	#4,d6
.got:	tst.w	$718a(a5)		; (the mission's own)
	beq.s	.own
	move.w	$718a(a5),d6
.own:	moveq	#0,d7
	bsr	a_enemies_near
	bne.s	.on
	clr.w	G_COMBAT(a5)
.on:	move.w	d6,d0
	movem.l	(sp)+,d2-d7/a2-a4
	bra.s	.ask
.calm:	moveq	#$2f,d0
	tst.w	$7d52(a5)
	bne.s	.here
	bsr.s	snd_situation
.here:	moveq	#0,d1			; an enemy that attacks : the fight
.j:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.n
	cmp.w	#1,O_SIDE(a5,d1.w*2)
	bne.s	.n
	move.w	A_MODE(a5,d1.w*2),a0
	cmp.w	#4,a0
	beq.s	.war
	cmp.w	#8,a0
	beq.s	.war
.n:	addq.w	#1,d1
	cmp.w	#10,d1
	blo.s	.j
	bra.s	.ask
.war:	move.w	#1,G_COMBAT(a5)
.ask:	moveq	#1,d1
	bra	snd_piece_ask
.r:	rts

; -> d0.w = wear of the player's ship (0x7405 : 5, 28h, 46h : its levels). Destroys d1, a0.
snd_danger:
	moveq	#0,d0
	move.b	O_CLASS(a5),d0
	mulu.w	#CLASS_SIZE,d0
	move.w	CLASSES+$26(a5,d0.l),d1
	move.b	$67c0(a5),d0
	ext.w	d0
	muls.w	#30,d0
	tst.w	d1
	beq.s	.z
	divs.w	d1,d0
.z:	move.w	$6306(a5),d1
	muls.w	#5,d1
	add.w	d1,d0
	rts

; -> d0.w = piece of a flight without enemies, by the player's order (0x8224). Destroys d1, a0.
snd_situation:
	move.w	A_ORDER(a5),d1
	move.b	$4426(a5),d0
	ext.w	d0
	muls.w	#26,d0
	cmp.w	#1,$44f0(a5,d0.l)
	beq.s	.home
	moveq	#$f,d0
	cmp.w	#8,d1
	bhi.s	.r
	move.b	.pieces(pc,d1.w),d0
.r:	rts
.home:	moveq	#$d,d0			; towards the base : its order carried out (0x41778)
	tst.w	d1
	beq.s	.r
	cmp.w	#4,d1
	bhi.s	.no
	moveq	#1,d0			; dead ?
	move.w	A_WHO(a5),a0
	cmp.w	#-1,a0
	beq.s	.dead
	move.w	a0,d0
	mulu.w	#60,d0
	cmp.b	#3,$7605(a5,d0.l)
	seq	d0
	and.w	#1,d0
.dead:	cmp.w	#2,d1
	beq.s	.two
	eor.w	#1,d0
.two:	tst.w	d0
	beq.s	.no
	moveq	#$e,d0
	rts
.no:	moveq	#$c,d0
	rts
.pieces:	dc.b	$f,$12,$11,$10,$f,$f,$f,$f,$10,0

; d0.w = ship destroyed, d1.w = by whom : a few bars (0x817c), then back to the piece. Keeps every register.
snd_kill:
	movem.l	d0-d7/a0-a4,-(sp)
	tst.w	G_MUSIC_ON(a5)
	beq	.f
	move.w	d0,d6
	move.w	d1,d5
	move.w	O_SIDE(a5,d6.w*2),d4
	cmp.w	#1,d4
	bne.s	.ours
	moveq	#0,d7
	bsr	a_enemies_near
	bne.s	.more
	moveq	#10,d0			; the last one
	moveq	#1,d1
	bra.s	.ask
.more:	tst.w	d5
	bne.s	.f
	cmp.b	#-1,$6e8c(a5,d6.w)
	bne.s	.nine
	moveq	#3,d0
	bsr	w_rnd3
	tst.w	d0
	beq.s	.nine
	moveq	#6,d0
	bra.s	.back
.nine:	moveq	#9,d0
	bra.s	.back
.ours:	moveq	#8,d0			; the wingman
	cmp.w	G_WINGMAN(a5),d6
	beq.s	.back
	tst.w	d4
	bne.s	.f
	moveq	#7,d0
	move.w	A_ORDER(a5),d1
	cmp.w	#3,d1
	beq.s	.who
	cmp.w	#1,d1
	bne.s	.back
.who:	move.w	O_PILOT(a5,d6.w*2),d1
	cmp.w	A_WHO(a5),d1
	bne.s	.back
	moveq	#11,d0			; the one to protect
.back:	moveq	#3,d1
.ask:	bsr.s	snd_piece_ask
.f:	movem.l	(sp)+,d0-d7/a0-a4
	rts

; Z = 0 : the sequencer has nothing more to play.
snd_over:
	ifd	SOUND_LOG
	tst.w	$a801(a5)
	rts
	endc
	ifd	SOUND
	move.l	snd_a5,d0
	beq.s	.r
	move.l	d0,a0
	tst.w	MU_OVER(a0)
.r:	rts
	endc
	moveq	#0,d0
	rts

; d0.w = piece, -1 : none, d1.w = mode (0x806d) : 1 after the one being played, 3 the same, then back to it. Nothing if it is that
; one, or if another one waits (0x7efd).
snd_piece_ask:
	cmp.w	#-1,d0
	beq	.r
	ifd	SOUND_LOG
	movem.l	d5/a0,-(sp)
	move.w	$a70e(a5),d5
	cmp.w	#16,d5
	bhs.s	.l
	addq.w	#1,$a70e(a5)
	lea	$a710(a5,d5.w*4),a0
	movem.w	d0-d1,(a0)
.l:	movem.l	(sp)+,d5/a0
	endc
	ifd	SOUND
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5,d2
	beq.s	.off
	move.l	d2,a5
	SND_LOCK
	tst.l	MU_NEXT(a5)
	bne.s	.no
	and.l	#$ffff,d0
	bsr	snd_piece_at
	cmp.l	MU_PIECE(a5),a0
	beq.s	.no
	moveq	#0,d0
	cmp.w	#3,d1
	bne.s	.one
	moveq	#4,d0
.one:	bsr	mu_15489
.no:	SND_UNLOCK
.off:	movem.l	(sp)+,d0-d7/a0-a6
	endc
.r:	rts

; d0.w = piece, d1.w = ticks : it after a fade of the one being played (0x806d mode 2 : the player's death). Nothing if a piece waits,
; or if it is that one (0x7efd). Keeps every register.
snd_piece_now:
	ifd	SOUND_LOG
	movem.l	d5/a0,-(sp)
	move.w	$a70e(a5),d5
	cmp.w	#16,d5
	bhs.s	.l
	addq.w	#1,$a70e(a5)
	lea	$a710(a5,d5.w*4),a0
	move.w	d0,(a0)+
	move.w	#2,(a0)
.l:	movem.l	(sp)+,d5/a0
	endc
	ifd	SOUND
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5,d2
	beq.s	.off
	move.l	d2,a5
	SND_LOCK
	tst.l	MU_NEXT(a5)
	bne.s	.no
	and.l	#$ffff,d0
	bsr	snd_piece_at
	cmp.l	MU_PIECE(a5),a0
	beq.s	.no
	move.w	d1,d0
	moveq	#0,d1
	bsr	mu_1541b
.no:	SND_UNLOCK
.off:	movem.l	(sp)+,d0-d7/a0-a6
	endc
	rts

; The sounds forgotten (a flight starts again, or from a state taken in the middle of one) : a5 = state.
snd_forget:
	clr.l	G_ALARM(a5)
	clr.l	G_SOUND_AB(a5)
	move.w	#-1,G_PASSING(a5)
	ifd	SOUND
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	snd_a5fx,d2
	beq.s	.off
	move.l	d2,a5
	SND_LOCK
	bsr	mu_1436f
	SND_UNLOCK
.off:	movem.l	(sp)+,d0-d7/a0-a6
	endc
	rts

	section	bss
snd_v:		ds.l	3
snd_w:		ds.l	3
	section	text
