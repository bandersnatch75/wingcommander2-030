; radio.i - radio and message line of Wing Commander II (model : tools-py/wc/radio.py ; docs/analysis.md "Radio and messages") :
; what the ships say (their queue, 6E96), the talking pilot's face in the centre screen and its voice (the game with expanded
; memory and speech, as the GOG copy runs it), else its text on the message line ; the line's time ; the end of a talk.
; a5 = state. Logic only (checked by scripts/loop68_test.sh) ; the drawing of the line and of the face : radio_draw.i.
; After loop.i, sounds.i. Each entry point destroys d0-d7/a0-a4.
; The far pointers of the original (the line's text 894, the faces 7B78, 7B7C) : tokens 1, 0 as the model ; the text : rd_text.
; Data (rd_table, offsets from rd_base : make_fly.py RADIO) : per pilot 16 bytes : blocks of COMMUNIC.Snn (word, -1 : no file),
; of COMMUNIC.Tnn, set of the face (-1 : none), 0 ; tables (longs) : per block : size, offset of its bytes (0 : not here).

RD_QUEUE	equ	$6E96		; byte per ship : the message it will say (-1 : none)
RD_PILOTS	equ	$6E8C		; byte per ship : its pilot
RD_TALKER	equ	$7B81		; the ship that talks, its pilot (twice) ; 1 : by speech
RD_TALKER2	equ	$7B83
RD_PILOT	equ	$7B85
RD_SPOKEN	equ	$7B87
RD_ENDING	equ	$074C		; 1-3 : the face goes out
RD_MSG		equ	$074E
RD_FACE		equ	$7B78		; faces loaded (tokens) ; the pilot of the face
RD_STATIC	equ	$7B7C
RD_FACE_OF	equ	$4420
RD_NO_FACE	equ	$7B77
RD_MOUTH	equ	$B376
RD_ASK_PILOT	equ	$7DA5		; a message asked out of turn : a pilot, the message
RD_ASK_MSG	equ	$7DA6
RD_LINE		equ	$0894		; the message line : text (token), colour, steps (-1 : a speech)
RD_COLOUR	equ	$B18C
RD_TIME		equ	$B17A
RD_PLAYING	equ	$0738		; speech playing (0 : over ; the sound player)
RD_EMS		equ	$A92A
RD_SPEECH	equ	$C9A8
RD_SLOT		equ	$46A6		; stacks of the screens' modes (8 bytes per screen), their tops, the mode drawn
RD_SLOT_N	equ	$46BE
RD_SHOWN	equ	$46C1
RD_PANS		equ	$088E
RD_CALLSIGNS	equ	$6EA0
RD_KNOWN	equ	$70E4
RD_ERRNO	equ	$A51A
RD_FIELD	equ	$B200		; the screens' fields (15 bytes each : context, x, y, colour, colour now, blinks, text (far))
FD_X		equ	2
FD_Y		equ	4
FD_COL		equ	6
FD_NOW		equ	8
FD_N		equ	$A
FD_OFF		equ	$B
FD_SEG		equ	$D
RD_FIELD_TEXT	equ	$B1D7		; the weapons screen's text
RD_CLOCK	equ	$D130		; the 60 Hz clock (long) : 4 a step
RD_BLACK	equ	$8A82
RD_SYSTEMS	equ	$79D6		; the names of the player's systems (offsets)
RD_FACE_MODE	equ	6

	section	text
; d0.w = screen -> d0.w = its mode (0x98ad). Keeps the others.
rd_slot:
	move.l	d1,-(sp)
	move.b	RD_SLOT_N(a5,d0.w),d1
	ext.w	d1
	lsl.w	#2,d0
	add.w	d1,d0
	add.w	d0,d0
	move.w	RD_SLOT(a5,d0.w),d0
	move.l	(sp)+,d1
	rts

; --- the messages of the screens : a line at the bottom of a screen that blinks (B200 + 15 x screen) -----------------
; d0.w = screen : its field cleared (0x91c4 : its text drawn in black, then the screen drawn again : radio_draw.i). Keeps every register.
rd_blank:
	movem.l	d0/a0,-(sp)
	mulu.w	#15,d0
	lea	RD_FIELD(a5,d0.l),a0
	clr.b	FD_N(a0)
	tst.w	FD_OFF(a0)
	bne.s	.t
	tst.w	FD_SEG(a0)
	beq.s	.f
.t:	bsr	rd_field_show
	clr.w	FD_OFF(a0)
	clr.w	FD_SEG(a0)
.f:	movem.l	(sp)+,d0/a0
	rts

; a0 = field (0x90f7, its logic) : the colour now, black 1 time in 3 (the 60 Hz clock / 40) ; a blink less when it turns black ;
; black once none is left -> d0.w = 1 : black (or not the front view). Keeps the others.
rd_field_show:
	movem.l	d1-d3,-(sp)
	moveq	#1,d0
	tst.w	G_VIEW(a5)
	bne.s	.f
	moveq	#0,d2
	move.b	RD_BLACK(a5),d2
	move.w	FD_NOW(a0),d3		; (the colour before)
	move.l	RD_CLOCK(a5),d0
	divu.l	#40,d0
	divul.l	#3,d1:d0
	move.w	FD_COL(a0),d0
	tst.l	d1
	bne.s	.c
	move.w	d2,d0
.c:	move.w	d0,FD_NOW(a0)
	cmp.b	#$ff,FD_N(a0)
	beq.s	.b
	cmp.w	d2,d0
	bne.s	.z
	cmp.w	FD_COL(a0),d3
	bne.s	.z
	move.b	FD_N(a0),d1
	subq.b	#1,d1
	bpl.s	.p
	moveq	#0,d1
.p:	move.b	d1,FD_N(a0)
.z:	tst.b	FD_N(a0)
	bne.s	.b
	move.w	d2,FD_NOW(a0)
.b:	moveq	#0,d0
	cmp.w	FD_NOW(a0),d2
	bne.s	.f
	moveq	#1,d0
.f:	movem.l	(sp)+,d1-d3
	rts

; d7.w = screen, d1.w = x, d2.w = y, d3.w = colour, d4.w = text (an offset of the state), d5.b = blinks (-1 : for ever) (0x9268).
; Keeps every register.
rd_field_set:
	movem.l	d0/a0,-(sp)
	move.w	d7,d0
	mulu.w	#15,d0
	lea	RD_FIELD(a5,d0.l),a0
	tst.w	FD_OFF(a0)
	bne.s	.b
	tst.w	FD_SEG(a0)
	beq.s	.s
.b:	move.w	d7,d0
	bsr	rd_blank
.s:	move.w	#$b424,d0		; (its text's context : the screen's)
	tst.w	d7
	beq.s	.c
	move.w	#$b446,d0
.c:	move.w	d0,(a0)
	move.w	d1,FD_X(a0)
	move.w	d2,FD_Y(a0)
	move.w	d3,FD_COL(a0)
	move.w	d3,FD_NOW(a0)
	move.w	#1,FD_SEG(a0)		; (radio.DSEG)
	move.w	d4,FD_OFF(a0)
	move.b	d5,FD_N(a0)
	movem.l	(sp)+,d0/a0
	rts

; a0 = text, d0.w = colour, d1.w = blinks : a message at the bottom of the weapons screen, if screen 0 has a mode (0x9c15) ; the
; text copied to B1D7. Keeps every register.
rd_say_weapons:
	movem.l	d0-d7/a0-a1,-(sp)
	move.w	d0,d3
	move.w	d1,d5
	moveq	#0,d0
	bsr	rd_slot
	tst.w	d0
	beq.s	.f
	tst.w	RD_FIELD+FD_OFF(a5)
	bne.s	.b
	tst.w	RD_FIELD+FD_SEG(a5)
	beq.s	.s
.b:	moveq	#0,d0
	bsr	rd_blank
.s:	lea	RD_FIELD_TEXT(a5),a1
.c:	move.b	(a0)+,(a1)+
	bne.s	.c
	moveq	#0,d7
	move.w	$b45c(a5),d1
	move.w	$b462(a5),d2
	subq.w	#6,d2
	move.w	#RD_FIELD_TEXT,d4
	bsr	rd_field_set
.f:	movem.l	(sp)+,d0-d7/a0-a1
	rts

; d0.w = system of the player, a0 = what follows its name (" HIT", " FIXD"), d1.w = blinks : "%s HIT" (0x9c63), "%s FIXD"
; (0x2d9e2), in colour 8A86 (rd_say_weapons). Keeps every register.
rd_say_system:
	movem.l	d0-d1/a0-a1,-(sp)
	lea	rd_said,a1
	add.w	d0,d0
	move.w	RD_SYSTEMS(a5,d0.w),d0	; (its name)
	and.l	#$ffff,d0
	pea	(a5,d0.l)
	move.l	(sp)+,a2
	exg	a0,a2
.n:	move.b	(a0)+,(a1)+
	bne.s	.n
	subq.l	#1,a1
	move.l	a2,a0
.x:	move.b	(a0)+,(a1)+
	bne.s	.x
	lea	rd_said,a0
	moveq	#0,d0
	move.b	$8a86(a5),d0
	bsr	rd_say_weapons
	movem.l	(sp)+,d0-d1/a0-a1
	rts

; d0.w = screen, in 0xd428 (front view, each image) : its field shown, cleared once black with no blink left (0x92af) ; a screen
; without mode (0), or screen 1 with the face (6), loses its text. Keeps every register.
rd_field_of:
	movem.l	d0-d1/a0,-(sp)
	move.w	d0,d1
	mulu.w	#15,d0
	lea	RD_FIELD(a5,d0.l),a0
	move.w	d1,d0
	bsr	rd_slot
	tst.w	d0
	beq.s	.clr
	tst.w	d1
	beq.s	.t
	cmp.w	#RD_FACE_MODE,d0
	beq.s	.clr
.t:	tst.w	FD_OFF(a0)
	bne.s	.on
	tst.w	FD_SEG(a0)
	beq.s	.f
.on:	bsr	rd_field_show
	tst.w	d0
	beq.s	.f
	tst.b	FD_N(a0)
	bne.s	.f
	move.w	d1,d0
	bsr	rd_blank
	bra.s	.f
.clr:	clr.w	FD_OFF(a0)
	clr.w	FD_SEG(a0)
.f:	movem.l	(sp)+,d0-d1/a0
	rts

; d0.w = screen, d1.w = mode : pushed (0x9951). Keeps every register.
rd_push:
	movem.l	d0/d2,-(sp)
	bsr	rd_blank
	addq.b	#1,RD_SLOT_N(a5,d0.w)
	move.b	RD_SLOT_N(a5,d0.w),d2
	ext.w	d2
	lsl.w	#2,d0
	add.w	d2,d0
	add.w	d0,d0
	move.w	d1,RD_SLOT(a5,d0.w)
	movem.l	(sp)+,d0/d2
	rts

; d0.w = screen : popped (0x9983). Keeps every register.
rd_pop:
	bsr	rd_blank
	subq.b	#1,RD_SLOT_N(a5,d0.w)
	rts

; d0.w = screen, d1.w = sound (-1 : none), d2.w = 1 : drawn again (0xc505). Keeps every register.
rd_switch:
	movem.l	d0-d4/a0,-(sp)
	move.w	d0,a0
	cmp.w	#-1,d1
	beq	.r
	move.w	d0,d2
	add.w	d2,d2
	move.w	RD_PANS(a5,d2.w),d2
	lsl.w	#3,d1
	add.w	#$540,d1
	move.w	d1,d0
	moveq	#$7f,d1
	moveq	#0,d3
	moveq	#1,d4
	bsr	snd_play
.r:	movem.l	(sp),d0-d2
	tst.w	d2
	beq	.f
	bsr	rd_slot
	tst.w	d0
	bne	.s
	move.w	a0,d0			; (an empty screen : its picture of mode 1)
	moveq	#$17,d1
	moveq	#0,d2
	bsr	rd_switch
.s:	move.w	a0,d0
	bsr	rd_slot
	move.w	a0,d1
	add.w	d1,d1
	move.w	d0,RD_SHOWN(a5,d1.w)
.f:	movem.l	(sp)+,d0-d4/a0
	rts

; --- the message line -------------------------------------------------------------------------------------
; Z = 0 : a line or a talk on (0x9a4c).
rd_talking:
	tst.w	RD_TIME(a5)
	rts

; a0 = text, d0.w = colour, d1.w = steps : on the line (0xc4bb). Keeps a0.
rd_line:
	movem.l	d0-d1/a0,-(sp)
	bsr	rd_talking
	beq	.n
	bsr	rd_talk_end
.n:	movem.l	(sp)+,d0-d1/a0
	move.w	#1,RD_LINE(a5)
	clr.w	RD_LINE+2(a5)
	move.l	a0,rd_text
	move.w	d0,RD_COLOUR(a5)
	move.w	d1,RD_TIME(a5)
	rts

; The line cleared for a speech (0xc4ea).
rd_line_speech:
	bsr	rd_talking
	beq	.n
	bsr	rd_talk_end
.n:	move.w	#-1,RD_TIME(a5)
	rts

; End of a talk (0x2ac6a).
rd_talk_end:
	clr.w	RD_TIME(a5)
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#RD_FACE_MODE,d0
	bne	.n
	bsr	rd_face_off
.n:	clr.l	RD_LINE(a5)
	clr.l	rd_text
	rts

; The face goes (0x2ac2d).
rd_face_off:
	move.l	RD_FACE(a5),d0
	beq	.n
	moveq	#1,d0
	moveq	#$17,d1
	moveq	#1,d2
	bsr	rd_switch
.n:	move.w	#-1,RD_TALKER2(a5)
	move.w	#-1,RD_TALKER(a5)
	move.w	#-1,RD_PILOT(a5)
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#RD_FACE_MODE,d0
	bne	.f
	moveq	#1,d0
	bsr	rd_pop
.f:	rts

; Each step, before the line is drawn (0x9a6a) : the line's time ; the end of a speech.
rd_tick:
	bsr	rd_talking
	beq	.f
	cmp.w	#-1,RD_TIME(a5)
	bne	.t
	tst.w	RD_PLAYING(a5)
	bne	.f
	clr.w	RD_TIME(a5)
	move.w	RD_TALKER(a5),d0
	cmp.w	#9,O_STATE(a5,d0.w*2)
	bne	rd_talk_end
	tst.l	RD_FACE(a5)
	beq	rd_talk_end
	move.w	#1,RD_ENDING(a5)
	rts
.t:	subq.w	#1,RD_TIME(a5)
	beq	rd_talk_end
.f:	rts

; --- the radio --------------------------------------------------------------------------------------------
; d1.w = pilot, d2.w = block, d3.w = 0 speech, 4 text -> d0.l = its size (-1 : none), a0 = its bytes (0 : not here) ; errno
; as the original (0x577f0 : 2 no file, 3 no such block). Keeps d1-d7.
rd_block:
	move.l	rd_table,a0
	move.w	d1,d0
	lsl.w	#4,d0
	add.w	d0,a0
	move.w	d3,d0
	lsr.w	#1,d0
	move.w	(a0,d0.w),d0
	bpl	.y
	move.w	#2,RD_ERRNO(a5)
	moveq	#-1,d0
	rts
.y:	cmp.w	d0,d2
	blo	.h
	move.w	#3,RD_ERRNO(a5)
	moveq	#-1,d0
	rts
.h:	clr.w	RD_ERRNO(a5)
	move.l	8(a0,d3.w),a0		; (+8 the speech's table, +12 the texts')
	add.l	rd_base,a0
	moveq	#0,d0
	move.w	d2,d0
	lsl.l	#3,d0
	add.l	d0,a0
	move.l	(a0)+,d0
	move.l	(a0),a0
	cmp.w	#0,a0
	beq	.f
	add.l	rd_base,a0
.f:	rts

; d0.w = ship, d1.w = message : said (0x2add0).
rd_say:
	move.w	d0,d6			; d6 = ship, d7 = message, d5 = pilot
	move.w	d1,d7
	move.w	d6,RD_TALKER(a5)
	move.b	RD_PILOTS(a5,d6.w),d5
	ext.w	d5
	move.w	d5,RD_TALKER2(a5)
	move.w	d5,RD_PILOT(a5)
	cmp.w	#-1,d5
	beq	.f
	clr.w	RD_SPOKEN(a5)
	clr.w	RD_ENDING(a5)
	tst.b	RD_NO_FACE(a5)
	bne	.nf
	cmp.w	RD_FACE_OF(a5),d5
	beq	.had
	tst.w	RD_EMS(a5)		; (0x2a4a0 : the face, the static)
	beq	.of
	move.l	rd_table,a0
	move.w	d5,d0
	lsl.w	#4,d0
	moveq	#0,d1
	tst.w	4(a0,d0.w)
	bmi	.lf
	moveq	#1,d1
.lf:	move.w	d1,RD_FACE(a5)
	clr.w	RD_FACE+2(a5)
	tst.l	RD_STATIC(a5)
	bne	.of
	move.w	#1,RD_STATIC(a5)
.of:	move.w	d5,RD_FACE_OF(a5)
.had:	tst.l	RD_FACE(a5)
	beq	.nf
	moveq	#1,d0
	moveq	#RD_FACE_MODE,d1
	bsr	rd_push
	moveq	#$17,d1
	moveq	#1,d2
	bsr	rd_switch
	clr.w	RD_MOUTH(a5)
.nf:	move.w	d7,RD_MSG(a5)
	move.w	d5,d1
	move.w	d7,d2
	moveq	#0,d3
	bsr	rd_block
	tst.w	RD_SPEECH(a5)
	beq	.text
	tst.l	d0
	ble	.text
	move.w	$732(a5),d1
	swap	d1
	move.w	$730(a5),d1
	cmp.l	d1,d0
	bhs	.text
	movem.l	d0/a0,-(sp)
	bsr	rd_line_speech
	movem.l	(sp)+,d0/a0
	bsr	rd_speak		; (0x88c2 : the block read, played)
	addq.w	#1,RD_PLAYING(a5)
	move.w	#1,RD_SPOKEN(a5)
	rts
.text:	move.w	d5,d1
	move.w	d7,d2
	moveq	#4,d3
	bsr	rd_block
	tst.l	d0
	ble	.f
	move.l	a0,a2			; "who: text"
	lea	rd_said,a1
	tst.w	RD_KNOWN(a5,d6.w*2)
	beq	.unk
	moveq	#0,d0
	move.w	RD_CALLSIGNS(a5,d6.w*2),d0
	lea	(a5,d0.l),a0
	bra	.who
.unk:	lea	rd_unknown(pc),a0
.who:	move.b	(a0)+,(a1)+
	bne	.who
	move.b	#':',-1(a1)
	move.b	#' ',(a1)+
.tx:	move.b	(a2)+,(a1)+
	bne	.tx
	lea	rd_said,a0		; the time (0x65ff) : on the text before its codes
	move.l	a1,d0
	sub.l	a0,d0
	subq.l	#1,d0
	lsr.l	#1,d0
	cmp.l	#5,d0
	bls	.mi
	moveq	#5,d0
.mi:	addq.w	#5,d0
	move.b	$7b74(a5),d1
	ext.w	d1
	addq.w	#1,d1
	muls.w	d1,d0
	move.w	d0,d7
	bsr	rd_codes
	lea	rd_shown,a0
	move.b	$8a83(a5),d0
	and.w	#$ff,d0
	move.w	d7,d1
	bra	rd_line
.f:	rts
rd_unknown:	dc.b	"UNKNOWN",0
	even

; rd_said -> rd_shown : $C the player's callsign, $N and $P his name, $R his rank (a final '.' not doubled) (0x2acba).
rd_codes:
	lea	rd_said,a0
	lea	rd_shown,a1
.l:	move.b	(a0)+,d0
	beq	.e
	cmp.b	#'$',d0
	beq	.c
	move.b	d0,(a1)+
	bra	.l
.c:	move.b	(a0)+,d0
	beq	.e
	lea	$465b(a5),a2
	cmp.b	#'C',d0
	beq	.s
	lea	$4642(a5),a2
	cmp.b	#'N',d0
	beq	.s
	cmp.b	#'P',d0
	beq	.s
	cmp.b	#'R',d0
	bne	.l
	move.w	$4668(a5),d0
	add.w	d0,d0
	sub.w	#$7e64,d0
	moveq	#0,d1
	move.w	d0,d1
	move.w	(a5,d1.l),d1
	lea	(a5,d1.l),a2
.r:	move.b	(a2)+,(a1)+
	bne	.r
	subq.l	#1,a1
	cmp.b	#'.',(a0)
	bne	.l
	cmp.l	#rd_shown,a1
	beq	.l
	cmp.b	#'.',-1(a1)
	bne	.l
	subq.l	#1,a1
	bra	.l
.s:	move.b	(a2)+,(a1)+
	bne	.s
	subq.l	#1,a1
	bra	.l
.e:	clr.b	(a1)
	rts

; d0.w = message, d1.w = ship : said if nothing stops it (0xd278).
rd_ask:
	move.w	d0,d2
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#4,d0
	beq	.f
	tst.w	$ae(a5)
	bne	.f
	tst.w	G_VIEW(a5)
	bne	.f
	bsr	rd_talking
	bne	.f
	move.w	d1,d0
	move.w	d2,d1
	bra	rd_say
.f:	rts

; Each step, in the instruments (0xcc08) : the message asked out of turn, the ships' messages, the enemies' taunts.
rd_queue:
	tst.w	$ae(a5)
	bne	.f
	move.b	RD_ASK_PILOT(a5),d0
	cmp.b	#-1,d0
	beq	.ships
	move.b	RD_PILOTS(a5),-(sp)
	move.b	$6e1f(a5),d1		; (its low byte)
	ext.w	d1
	move.w	d1,-(sp)
	move.b	d0,RD_PILOTS(a5)
	moveq	#0,d1
	lea	$7609(a5),a0
.k:	cmp.b	(a0),d0
	beq	.kf
	lea	60(a0),a0
	addq.w	#1,d1
	cmp.w	#16,d1
	blo	.k
.kf:	move.w	d1,$6e1e(a5)
	mulu.w	#60,d1
	add.w	#$75ce,d1
	move.w	d1,RD_CALLSIGNS(a5)
	moveq	#0,d0
	move.b	RD_ASK_MSG(a5),d1
	ext.w	d1
	bsr	rd_say
	move.w	$6e1e(a5),d1
	mulu.w	#60,d1
	add.w	#$75ce,d1
	move.w	d1,RD_CALLSIGNS(a5)
	move.w	(sp)+,$6e1e(a5)
	move.b	(sp)+,RD_PILOTS(a5)
	st	RD_ASK_MSG(a5)
	st	RD_ASK_PILOT(a5)
.ships:	moveq	#1,d6
.q:	bsr	rd_talking
	bne	.taunt
	tst.w	RD_ENDING(a5)
	bne	.taunt
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt	.qn
	move.b	RD_QUEUE(a5,d6.w),d0
	cmp.b	#-1,d0
	beq	.qn
	and.w	#$ff,d0
	move.w	d6,d1
	move.w	d6,-(sp)
	bsr	rd_ask
	move.w	(sp)+,d6
	st	RD_QUEUE(a5,d6.w)
.qn:	addq.w	#1,d6
	cmp.w	#9,d6
	ble	.q
.taunt:	move.w	#5000,d0
	bsr	flight_random
	cmp.w	#$1386,d0
	bls	.f
	moveq	#1,d6
.t:	cmp.w	#-1,RD_TALKER(a5)
	bne	.f
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	blt	.tn
	cmp.w	#1,O_SIDE(a5,d6.w*2)
	bne	.tn
	move.w	$6fe0(a5,d6.w*2),d0
	cmp.w	#8,d0
	beq	.ty
	cmp.w	#4,d0
	bne	.tn
.ty:	cmp.w	#5,$6e6e(a5,d6.w*2)
	beq	.go
	moveq	#100,d0
	bsr	flight_random
	cmp.w	#20,d0
	bhs	.tn
.go:	moveq	#2,d0
	bsr	flight_random
	add.b	#$19,d0
	move.b	d0,RD_QUEUE(a5,d6.w)
	rts
.tn:	addq.w	#1,d6
	cmp.w	#9,d6
	ble	.t
.f:	rts

; The centre screen in the face's mode, each step (0xd068) : the face goes out (RD_ENDING), or moves its mouth every other step.
; rd_frames : the pictures to draw (count, then per picture : 0 the face, 1 the static ; its image).
rd_face:
	move.w	RD_ENDING(a5),d0
	beq	.talk
	move.w	I_PULSE(a5),d1
	cmp.w	#1,d0
	beq	.go
	btst	#0,d1
	beq	.f
	cmp.w	#2,d0
	beq	.go
	cmp.w	#3,d0
	beq	.go
	cmp.w	#3,d0
	ble	.f
	bsr	rd_face_off
	clr.w	RD_ENDING(a5)
	rts
.go:	addq.w	#1,RD_ENDING(a5)
	cmp.w	#3,d0
	beq	.st
	moveq	#5,d1
	cmp.w	#1,d0
	beq	.two
	moveq	#6,d1
.two:	lea	rd_frames,a0
	move.w	#2,(a0)+
	clr.l	(a0)+
	clr.w	(a0)+
	move.w	d1,(a0)
	rts
.st:	lea	rd_frames,a0
	move.w	#1,(a0)+
	move.w	#1,(a0)+
	clr.w	(a0)
	rts
.talk:	move.w	RD_TALKER(a5),d6
	tst.w	RD_SPOKEN(a5)
	bne	.sp
	cmp.w	#2,O_SIDE(a5,d6.w*2)
	beq	rd_talk_end
.sp:	btst	#0,I_PULSE+1(a5)
	beq	.f
	cmp.w	#-1,RD_PILOT(a5)
	beq	.f
	tst.b	RD_NO_FACE(a5)
	bne	.f
	cmp.w	#9,O_STATE(a5,d6.w*2)
	bne	.m
	tst.w	RD_SPOKEN(a5)
	bne	.m
	move.w	$c406(a5,d6.w*2),d0
	cmp.w	#7,d0
	bge	.m
	cmp.w	#3,d0			; (below 3 : nothing drawn)
	blt	.f
	moveq	#6,d1
	cmp.w	#5,d0
	blt	.two
	moveq	#5,d1
	bra	.two
.m:	moveq	#7,d0			; random3(1, 8)
	bsr	flight_random3
	addq.w	#1,d0
	move.w	d0,RD_MOUTH(a5)
	cmp.w	#5,d0
	bge	.f
	move.w	d0,d1
	bra	.two
.f:	rts

; a0 = bytes, d0.l = size : a speech to play (the sound player : sound.i). Keeps every register.
rd_speak:
	ifd	SOUND
	bra	snd_speech
	else
	rts
	endc

	section	bss
rd_table:	ds.l	1		; RADIO : per pilot
rd_base:	ds.l	1		; the offsets' base
rd_text:	ds.l	1		; the line's text (0 : none)
rd_frames:	ds.w	5		; pictures of the face to draw
rd_said:	ds.b	256		; "who: text" before its codes
rd_shown:	ds.b	512
	section	text
