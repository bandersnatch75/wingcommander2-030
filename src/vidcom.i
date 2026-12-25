; vidcom.i - the VID-COM of Wing Commander II (key C : the player's messages to the other ships, screen 1 in mode 4), the
; messages sent, the landing (model : tools-py/wc/vidcom.py ; docs/analysis.md "VID-COM and landing") ; a5 = state. Logic only
; (checked by scripts/loop68_test.sh) ; the drawing : instr_draw.i (draw_comms). After ai.i, radio.i, instr.i.
; Each entry point destroys d0-d7/a0-a4, but vc_landing (keeps d7).
; The texts of COMMUNIC.YOU : far pointers that the original allocates ; here tokens (VC_FAKE + k, 1) as the model.

VC_STATE	equ	$7B75		; byte : 0 none, 1 the recipient, 2 the message
VC_TO		equ	$7B80		; byte : the recipient
VC_COUNT	equ	$7B70
VC_VALID	equ	$7B72		; 0 : to be drawn again
VC_SILENCE	equ	$7B76		; byte
VC_TAUNT	equ	$7B6E
VC_TEXTS	equ	$C3A6		; words (offsets), 7
VC_VALUES	equ	$C2D7		; bytes, 7
VC_MESSAGES	equ	$C2DE		; far pointers (offset, segment) of the texts of COMMUNIC.YOU
VC_TITLE	equ	$C298
VC_TITLE_BUF	equ	$C29A
VC_FAKE		equ	$4000
VC_CLEARED	equ	$9384		; byte : landing cleared
VC_HOME		equ	$B1D4		; the pilot of the home (the carrier)
VC_EVENT	equ	$7D9A		; byte, and a word (odd address : in the PC's order)
VC_EVENT_ASKED	equ	$7D9D
VC_COMMS	equ	4		; the mode of the screen

	section	text

; --- the menu ----------------------------------------------------------------------------------------------
; d0.w = valid (0x2a4f0). Keeps the others.
vc_clear:
	tst.w	d0
	bne.s	.c
	movem.l	d1/a0-a1,-(sp)
	lea	VC_TEXTS(a5),a0
	lea	VC_VALUES(a5),a1
	moveq	#7-1,d1
.k:	clr.w	(a0)+
	st	(a1)+
	dbra	d1,.k
	movem.l	(sp)+,d1/a0-a1
.c:	clr.w	VC_COUNT(a5)
	move.w	d0,VC_VALID(a5)
	rts

; d0.w = text, d1.w = value : an option (another than the one there : drawn again) (0x2a536). Keeps every register.
vc_add:
	movem.l	d2-d3,-(sp)
	move.w	VC_COUNT(a5),d2
	cmp.w	#1,VC_VALID(a5)
	bne.s	.s
	cmp.w	VC_TEXTS(a5,d2.w*2),d0
	bne.s	.z
	move.b	VC_VALUES(a5,d2.w),d3
	ext.w	d3
	cmp.w	d1,d3
	beq.s	.s
.z:	clr.w	VC_VALID(a5)
.s:	move.w	d0,VC_TEXTS(a5,d2.w*2)
	move.b	d1,VC_VALUES(a5,d2.w)
	addq.w	#1,VC_COUNT(a5)
	movem.l	(sp)+,d2-d3
	rts

; d0.w = k : message k of COMMUNIC.YOU (its far pointer made the first time) (0x2a581). Keeps every register.
vc_add_message:
	movem.l	d0-d1/a0,-(sp)
	move.w	d0,d1
	lea	VC_MESSAGES(a5,d1.w*4),a0
	tst.l	(a0)
	bne.s	.a
	add.w	#VC_FAKE,d0
	move.w	d0,(a0)
	move.w	#1,2(a0)		; (radio.DSEG)
.a:	move.w	(a0),d0
	bsr.s	vc_add
	movem.l	(sp)+,d0-d1/a0
	rts

; d0.w = title, d1.w = prompt : the prompt at the bottom of screen 1 unless it is there (0x2a5c4). Keeps every register.
vc_title:
	movem.l	d0-d5/d7,-(sp)
	cmp.w	RD_FIELD+15+FD_OFF(a5),d1
	bne.s	.s
	cmp.w	#1,RD_FIELD+15+FD_SEG(a5)
	beq.s	.t
.s:	moveq	#1,d7			; (0x92de : at the bottom of the centre screen)
	move.w	d1,d4
	move.w	$b470(a5),d1
	move.w	$b476(a5),d2
	subq.w	#6,d2
	moveq	#0,d3
	move.b	$8a85(a5),d3
	moveq	#-1,d5
	bsr	rd_field_set
.t:	move.w	2(sp),VC_TITLE(a5)	; (d0's low word)
	movem.l	(sp)+,d0-d5/d7
	rts

; a0 = to, a1 = from (strcpy 0x4367, strcat 0x42c9). Keep the others.
vc_strcat:
	tst.b	(a0)+
	bne.s	vc_strcat
	subq.l	#1,a0
vc_strcpy:
	move.b	(a1)+,(a0)+
	bne.s	vc_strcpy
	rts

; -> Z = 0 : screen 1 in mode 4 (0x2a5e5). Keeps the others.
vc_is_open:
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#VC_COMMS,d0
	seq	d0
	tst.b	d0
	rts

; Mode 4 pushed, state 1 (0x2a5fe).
vc_opened:
	moveq	#1,d0
	moveq	#VC_COMMS,d1
	bsr	rd_push
	move.b	#1,VC_STATE(a5)
	rts

; (0x2a613)
vc_close:
	bsr.s	vc_is_open
	beq.s	.f
	moveq	#1,d0
	bsr	rd_pop
.f:	rts

; -> Z = 0 : a target (0x2a640 : not 0x40736). Keeps the others but d0, d1.
vc_has_target:
	move.b	I_TARGET(a5),d1
	ext.w	d1
	bsr	a_gone
	seq	d0
	tst.b	d0
	rts

; d0.w = j (0x2a671). Keeps every register.
vc_to:	move.b	d0,VC_TO(a5)
	move.b	#2,VC_STATE(a5)
	rts

; The recipients (0x2a681) : the wingman (1), the target : an enemy fighter (2), a friend (3) ; "Never mind" (0). No wingman : the
; target ; no target (or the wingman) : the wingman.
vc_recipient:
	move.w	VC_VALID(a5),d0
	bsr	vc_clear
	move.w	#$7ba6,d0
	move.w	#$7bc9,d1
	bsr	vc_title
	move.w	G_WINGMAN(a5),d2
	bpl.s	.w
	move.b	I_TARGET(a5),d0
	ext.w	d0
	bra	vc_to
.w:	bsr	vc_has_target
	beq.s	.ww
	move.b	I_TARGET(a5),d0
	ext.w	d0
	cmp.w	d2,d0
	bne.s	.both
.ww:	move.w	d2,d0
	bra	vc_to
.both:	move.w	RD_CALLSIGNS(a5,d2.w*2),d0
	moveq	#1,d1
	bsr	vc_add
	move.b	I_TARGET(a5),d2
	ext.w	d2
	bmi	.never
	cmp.w	#1,O_SIDE(a5,d2.w*2)
	bne.s	.friend
	cmp.w	#12,O_TYPE(a5,d2.w*2)
	blt	.never
	move.w	#$7bd0,d0
	tst.w	RD_KNOWN(a5,d2.w*2)
	bne.s	.e
	move.w	#$7bdd,d0
.e:	moveq	#2,d1
	bsr	vc_add
	bra	.never
.friend:
	tst.w	O_SIDE(a5,d2.w*2)
	bne	.never
	moveq	#3,d1
	cmp.w	#12,O_TYPE(a5,d2.w*2)
	blt.s	.h
	cmp.w	#10,A_ORDER(a5,d2.w*2)
	bne.s	.h
	move.w	RD_CALLSIGNS(a5,d2.w*2),d0
	bsr	vc_add
.h:	cmp.w	#12,O_TYPE(a5,d2.w*2)
	bne.s	.home
	moveq	#0,d7
	move.w	#$36b0,d0
	bsr	a_any_foe
	bne.s	.say
.home:	move.w	O_PILOT(a5,d2.w*2),d0
	cmp.w	VC_HOME(a5),d0
	bne.s	.ev
.say:	move.w	RD_CALLSIGNS(a5,d2.w*2),d0
	tst.w	RD_KNOWN(a5,d2.w*2)
	bne.s	.k
	move.w	#$7bea,d0
.k:	moveq	#3,d1
	bsr	vc_add
	bra.s	.never
.ev:	cmp.b	#-1,VC_EVENT(a5)
	beq.s	.never
	bsr	vc_event_asked
	beq.s	.never
	cmp.w	#$39,O_W641E(a5,d2.w*2)
	blt.s	.never
	move.w	RD_CALLSIGNS(a5,d2.w*2),d0
	moveq	#3,d1
	bsr	vc_add
.never:	moveq	#0,d0
	bra	vc_add_message

; -> d0.w = the word 7D9D (odd address), Z = 1 : 0. Keeps the others.
vc_event_asked:
	move.w	VC_EVENT_ASKED(a5),d0
	rts

; The messages possible to the recipient, then the title "To: <callsign>" (0x2a7c5).
vc_message:
	move.b	VC_TO(a5),d6
	ext.w	d6			; j
	move.w	VC_TAUNT(a5),d0
	and.w	#1,d0
	moveq	#$14,d1
	cmp.w	#-1,$c552(a5)
	beq.s	.tn
	move.b	RD_PILOTS(a5,d6.w),d2
	ext.w	d2
	cmp.w	$c552(a5),d2
	bne.s	.tn
	cmp.w	#1,O_SIDE(a5,d6.w*2)
	bne.s	.tn
	move.w	$c53c(a5),d1
.tn:	or.w	d1,d0
	move.w	d0,VC_TAUNT(a5)
	move.w	VC_VALID(a5),d0
	bsr	vc_clear
	tst.w	RD_KNOWN(a5,d6.w*2)
	bne.s	.known
	moveq	#10,d0
	bsr	vc_add_message
	bra	.end
.known:	cmp.w	G_WINGMAN(a5),d6
	beq.s	.wing
	cmp.w	#12,O_TYPE(a5,d6.w*2)
	bne	.ev
	tst.w	O_SIDE(a5,d6.w*2)
	bne	.ev
.wing:	cmp.w	#10,A_MODE(a5,d6.w*2)
	bne.s	.m1
	moveq	#0,d7
	move.w	#$36b0,d0
	bsr	a_any_foe
	beq.s	.m1
	moveq	#4,d0
	bsr	vc_add_message
.m1:	bsr	vc_has_target
	beq.s	.m2
	move.b	I_TARGET(a5),d1
	ext.w	d1
	cmp.w	#1,O_SIDE(a5,d1.w*2)
	bne.s	.m2
	moveq	#1,d0
	bsr	vc_add_message
.m2:	moveq	#1,d5			; a fighter on the player's tail : "help me"
.hp:	cmp.w	#12,O_TYPE(a5,d5.w*2)
	bne.s	.hn
	tst.b	O_TARGET(a5,d5.w)
	bne.s	.hn
	moveq	#0,d7
	move.w	d5,d1
	bsr	a_look
	cmp.w	#-$46,G_AHEAD(a5)
	bge.s	.hn
	cmp.w	#$5a,G_SEEN_FROM(a5)
	ble.s	.hn
	cmp.w	#$fa0,G_RANGE(a5)
	bge.s	.hn
	moveq	#2,d0
	bsr	vc_add_message
	bra.s	.m3
.hn:	addq.w	#1,d5
	cmp.w	#10,d5
	blt.s	.hp
.m3:	cmp.w	G_WINGMAN(a5),d6
	bne.s	.m4
	moveq	#5,d0
	cmp.w	#-1,A_SINCE(a5)
	bne.s	.m35
	move.w	G_WINGMAN(a5),d1
	cmp.w	#10,A_MODE(a5,d1.w*2)
	beq.s	.m4
	moveq	#6,d0
.m35:	bsr	vc_add_message
.m4:	moveq	#7,d0
	tst.b	VC_SILENCE(a5)
	beq.s	.m5
	moveq	#8,d0
.m5:	bsr	vc_add_message
	moveq	#3,d0
	bsr	vc_add_message
.ev:	bsr	vc_event_asked
	beq.s	.side0
	cmp.b	#-1,VC_EVENT(a5)
	beq.s	.side0
	tst.w	O_SIDE(a5,d6.w*2)
	bne.s	.taunts
	cmp.w	#$39,O_W641E(a5,d6.w*2)
	blt.s	.taunts
	moveq	#9,d0
	bsr	vc_add_message
	bra.s	.taunts
.side0:	tst.w	O_SIDE(a5,d6.w*2)
	bne.s	.taunts
	move.w	O_PILOT(a5,d6.w*2),d0
	cmp.w	VC_HOME(a5),d0
	beq.s	.hm
	cmp.w	$c1b0(a5),d0
	bne.s	.refuel
.hm:	tst.b	VC_CLEARED(a5)
	bne.s	.refuel
	move.b	$4b3c(a5,d6.w),d0
	ext.w	d0
	muls.w	#$f3,d0
	moveq	#9,d1
	cmp.w	#$1f4,$14d6(a5,d0.l)
	bge.s	.dk
	moveq	#11,d1
.dk:	move.w	d1,d0
	bsr	vc_add_message
.refuel:
	cmp.w	#10,A_ORDER(a5,d6.w*2)
	bne.s	.taunts
	tst.b	VC_CLEARED(a5)
	bne.s	.taunts
	moveq	#12,d0
	bsr	vc_add_message
.taunts:
	cmp.w	#1,O_SIDE(a5,d6.w*2)
	bne.s	.end
	move.w	VC_TAUNT(a5),d0
	bsr	vc_add_message
	addq.w	#1,d0
	bsr	vc_add_message
	addq.w	#1,d0
	bsr	vc_add_message
.end:	tst.w	VC_COUNT(a5)
	bne.s	.some
	bsr	vc_close
	bra.s	.open
.some:	cmp.w	#5,VC_COUNT(a5)
	bge.s	.open
	moveq	#0,d0
	bsr	vc_add_message
.open:	bsr	vc_is_open
	beq.s	.f
	lea	VC_TITLE_BUF(a5),a0
	lea	$7c0b(a5),a1
	cmp.w	#5,VC_COUNT(a5)
	blt.s	.c
	lea	$7bf7(a5),a1
.c:	bsr	vc_strcpy
	lea	VC_TITLE_BUF(a5),a0
	lea	$7c20(a5),a1
	tst.w	RD_KNOWN(a5,d6.w*2)
	beq.s	.n
	moveq	#0,d1
	move.w	RD_CALLSIGNS(a5,d6.w*2),d1
	lea	(a5,d1.l),a1
.n:	bsr	vc_strcat
	lea	VC_TITLE_BUF(a5),a0
	lea	$7c2d(a5),a1
	bsr	vc_strcat
	move.w	#VC_TITLE_BUF,d0
	move.w	#$7c2f,d1
	bra	vc_title
.f:	rts

; The menu by its state, each image in mode 4 ; changed : drawn again at the next image (0x2aa88).
vc_refresh:
	bsr	vc_is_open
	beq.s	.f
	cmp.b	#1,VC_STATE(a5)
	bne.s	.m
	bsr	vc_recipient
.m:	cmp.b	#2,VC_STATE(a5)
	bne.s	.v
	bsr	vc_message
.v:	tst.w	VC_VALID(a5)
	bne.s	.f
	clr.w	RD_SHOWN+2(a5)		; (0x9a31)
.f:	rts

; C : no talk on, someone to talk to : mode 4 pushed, state 1 (0x2aaba).
vc_open:
	bsr	vc_is_open
	beq.s	.a
	bsr	vc_close
.a:	bsr	rd_talking
	bne.s	.f
	bsr	vc_is_open
	bne.s	.f
	bsr	vc_has_target
	bne.s	.go
	tst.w	G_WINGMAN(a5)
	bmi.s	.f
.go:	bsr	vc_opened
	moveq	#0,d0
	bsr	vc_clear
	bra	vc_refresh
.f:	rts

; Mode 4 new : opened if not ; the screen black (0x99a0) and drawn (draw_comms) (0x2aaf3).
vc_draw:
	bsr	vc_is_open
	bne.s	.o
	bsr.s	vc_open
.o:	bsr	vc_is_open
	beq.s	.f
	move.w	#VC_COMMS,RD_SHOWN+2(a5)
	move.w	#1,VC_VALID(a5)
.f:	rts

; d0.w = option n : the sound ; state 1 : 0 closes, 1 the wingman, else the target ; state 2 : closed, the message sent ; a taunt :
; 7B6E & FEh (0x2ab66).
vc_choose:
	move.w	d0,d5
	PLAY	$608,#0,1,1
	move.b	VC_VALUES(a5,d5.w),d4
	ext.w	d4			; value
	move.b	VC_STATE(a5),d0
	beq	vc_close
	cmp.b	#1,d0
	bne.s	.s2
	tst.w	d4
	beq	vc_close
	move.w	G_WINGMAN(a5),d0
	cmp.w	#1,d4
	beq.s	.t
	move.b	I_TARGET(a5),d0
	ext.w	d0
.t:	bsr	vc_to
	bra	vc_refresh
.s2:	cmp.b	#2,d0
	bne.s	.f
	bsr	vc_close
	moveq	#0,d0
	move.b	VC_TO(a5),d1
	ext.w	d1
	move.w	d4,d2
	bsr	vc_send
	cmp.w	VC_TAUNT(a5),d4
	blt.s	.f
	and.w	#$fe,VC_TAUNT(a5)
.f:	rts

; d1.w = a key just pressed (0x6658) : C : a talk on : its end ; screen 1 not in mode 4 : mode 4 ; else closed. 1 to 9 (2 .. 10) :
; screen 1 in mode 4 : option k - 2 (up to the one after the last : as the original).
vc_key:
	cmp.w	#$2e,d1
	bne.s	.d
	bsr	rd_talking
	bne	rd_talk_end
	bsr	vc_is_open
	bne	vc_close
	bra.s	vc_screen
.d:	cmp.w	#2,d1
	blt.s	.f
	cmp.w	#10,d1
	bgt.s	.f
	move.w	VC_COUNT(a5),d0
	addq.w	#2,d0
	cmp.w	d0,d1
	bgt.s	.f
	tst.w	$9389(a5)
	bne.s	.f
	move.w	d1,-(sp)
	bsr	vc_is_open
	movem.w	(sp)+,d0		; (keeps Z)
	beq.s	.f
	subq.w	#2,d0
	bra	vc_choose
.f:	rts

; d0.w = screen s : it fails (0x9bce) : its noise, the screen emptied, if it is on (B45E, B472). Destroys d0-d2.
vc_screen_fails:
	move.w	d0,-(sp)
	move.w	d0,d1			; (B45E + 14h s : B472 for screen 1)
	mulu.w	#$14,d1
	tst.w	$b45e(a5,d1.l)
	ble.s	.f
	moveq	#$17,d1			; (0xc505 : its noise)
	moveq	#0,d2
	bsr	rd_switch
	move.w	(sp),d0			; (0x98c9 : one mode, 0)
	bsr	rd_slot
	tst.w	d0
	beq.s	.z
	move.w	(sp),d0
	bsr	rd_blank
.z:	move.w	(sp),d0
	clr.b	RD_SLOT_N(a5,d0.w)
	lsl.w	#3,d0
	clr.w	RD_SLOT(a5,d0.w)
.f:	addq.l	#2,sp
	rts

; Screen 1 in mode 4 (0xd694) : the screen (damage 3) or the VID-COM (damage 4) fails : its noise, the screen emptied (0x9bce) ;
; else the sound 608h, the screen's modes taken off (0xd663 : a face, its talk ended), drawn again (0x9a31), the menu, the
; screens (0xd428).
vc_screen:
	moveq	#VC_COMMS,d0
; d0.w = mode : screen 1 in this mode (0xd694) ; another than 4 : its modes taken off, then this one alone (0x98c9 : the screen
; cleared if it changes ; key A : the navigation).
vc_screen_mode:
	move.w	d0,vc_new
	tst.w	$9389(a5)
	bne	.f
	moveq	#3,d0
	bsr	damaged
	tst.w	d0
	bne.s	.broken
	cmp.w	#VC_COMMS,vc_new
	bne.s	.ok
	moveq	#4,d0
	bsr	damaged
	tst.w	d0
	beq.s	.ok
.broken:
	moveq	#1,d0
	bra	vc_screen_fails
.ok:	PLAY	$608,G_PAN_SCREEN+2(a5),1,1
.pop:	tst.b	RD_SLOT_N+1(a5)
	ble.s	.d
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#RD_FACE_MODE,d0
	bne.s	.p
	bsr	rd_talk_end
	bra.s	.pop
.p:	moveq	#1,d0
	bsr	rd_pop
	bra.s	.pop
.d:	clr.w	RD_SHOWN+2(a5)		; (0x9a31)
	move.w	vc_new,d1
	cmp.w	#VC_COMMS,d1
	bne.s	.m
	bsr	vc_draw
	bra	in_screens
.m:	moveq	#1,d0
	bsr	rd_slot
	cmp.w	d1,d0
	beq.s	.m1
	moveq	#1,d0
	bsr	rd_blank
.m1:	clr.b	RD_SLOT_N+1(a5)
	move.w	d1,RD_SLOT+8(a5)
	bra	in_screens
.f:	rts

; --- the messages (0x2b363) ---------------------------------------------------------------------------------
; d1.w = n, d2.w = bit -> Z = 0 : the point has it (0xa1d6 : 4 seen, 0xa1f9 : 1 visited ; 0xa21c : 2 done, or no point).
; Keeps the others but d0.
vc_point:
	move.w	d1,d0
	mulu.w	#26,d0
	cmp.w	#2,d2
	bne.s	.b
	cmp.w	#-1,NAVS(a5,d0.l)
	bne.s	.b
	tst.l	a5			; (Z = 0)
	rts
.b:	move.b	NAVS+4(a5,d0.l),d0
	and.b	d2,d0
	cmp.b	d2,d0
	seq	d0
	tst.b	d0
	rts

; The navigation points not done yet (0x2b040) : kinds 0, 1 : done when visited ; 2, by the pilot of the point : orders 7, 9 (an
; escort) : 7605 = 1 when its ship is near the home's, then done if seen ; 6 : done at 7605 = 2 ; others : at 0 and seen (+ 25 points) ;
; kind 4 : at 7605 = 3.
vc_objectives:
	move.w	$c1b0(a5),d1
	bsr	a_ship_of
	move.w	d0,d6			; home
	move.w	$c1ae(a5),d0
	mulu.w	#$65,d0
	move.w	$7207(a5,d0.l),d5	; the radius
	moveq	#0,d3			; n
.n:	cmp.w	#8,d3
	bge	.f
	move.w	d3,d0
	mulu.w	#26,d0
	lea	NAVS(a5,d0.l),a2
	move.w	(a2),d4			; kind
	cmp.w	#-1,d4
	beq	.f
	move.w	d3,d1
	moveq	#2,d2
	bsr	vc_point
	bne	.next
	move.b	2(a2),d0
	ext.w	d0
	move.w	d0,d7			; pilot of the point
	muls.w	#60,d0
	lea	PILOTS(a5,d0.l),a3
	cmp.w	#1,d4
	bhi.s	.k2
	moveq	#1,d2
	bsr	vc_point
	beq	.next
	bra.s	.done
.k2:	cmp.w	#2,d4
	bne.s	.k4
	move.w	$1b(a3),d0
	cmp.w	#7,d0
	beq.s	.esc
	cmp.w	#9,d0
	beq.s	.esc
	cmp.w	#6,d0
	beq.s	.o6
	tst.b	$37(a3)
	bne	.next
	bra.s	.seen
.o6:	cmp.b	#2,$37(a3)
	bne	.next
	bra.s	.score
.esc:	move.w	d7,d1
	bsr	a_ship_of
	bmi.s	.e1
	cmp.w	#-1,d6
	beq.s	.e1
	move.w	d6,d1
	bsr	a_gap_of
	cmp.w	d5,d0
	bge.s	.e1
	move.b	#1,$37(a3)
.e1:	cmp.b	#1,$37(a3)
	bne.s	.next
.seen:	move.w	d3,d1
	moveq	#4,d2
	bsr	vc_point
	beq.s	.next
.score:	or.b	#2,4(a2)
	add.w	#25,$4683(a5)
	bra.s	.next
.k4:	cmp.w	#4,d4
	bne.s	.next
	cmp.b	#3,$37(a3)
	bne.s	.next
.done:	or.b	#2,4(a2)
.next:	addq.w	#1,d3
	bra	.n
.f:	rts

; -> Z = 0 : landing granted (0x2b271) : no enemy ship ; a kill (CC88), or a point (but kind 1) done, or visited (kind not 2).
vc_granted:
	moveq	#0,d1
.e:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.n
	cmp.w	#1,O_SIDE(a5,d1.w*2)
	beq.s	.no
.n:	addq.w	#1,d1
	cmp.w	#10,d1
	blt.s	.e
	moveq	#0,d3
	tst.b	$cc88(a5)
	ble.s	.p
	moveq	#1,d3
.p:	moveq	#0,d1
.k:	move.b	$44e1(a5),d0
	ext.w	d0
	cmp.w	d0,d1
	bge.s	.f
	move.w	d1,d0
	mulu.w	#26,d0
	move.w	NAVS(a5,d0.l),d4
	cmp.w	#1,d4
	beq.s	.kn
	moveq	#2,d2
	bsr	vc_point
	bne.s	.y
	moveq	#1,d2
	bsr	vc_point
	beq.s	.kn
	cmp.w	#2,d4
	beq.s	.kn
.y:	moveq	#1,d3
.kn:	addq.w	#1,d1
	bra.s	.k
.f:	tst.w	d3
	rts
.no:	moveq	#0,d0
	rts

; d1.w = j, d0.w = 1 : "yes" (its message 0), 0 : "no" (1) (0x2b1be). Keeps d1.
vc_reply:
	eor.w	#1,d0
	exg	d0,d1
	move.w	d0,-(sp)
	bsr	w_radio
	move.w	(sp)+,d1
	rts

; d1.w = j -> Z = 0 : the wingman free for it (0x2b1dc : the task 7180 : 1 an enemy ; 2 one on the player's tail ; 3 yes ; 4 an
; enemy within 5000 of him). Keeps d1, d7.
vc_free:
	movem.w	d1/d7,-(sp)
	bsr.s	.go
	movem.w	(sp)+,d1/d7		; (keeps Z)
	rts
.go:	cmp.w	G_WINGMAN(a5),d1
	bne.s	.no
	move.w	$7180(a5),d0
	cmp.w	#1,d0
	beq.s	.t1
	cmp.w	#2,d0
	beq.s	.t2
	cmp.w	#3,d0
	beq.s	.y
	cmp.w	#4,d0
	bne.s	.no
	move.w	d1,d7
	move.w	#$1388,d0
	bra	a_any_foe
.t1:	moveq	#0,d0			; (0x407f4(0) : an enemy ship)
.e:	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d0.w*2)
	beq.s	.n
	cmp.w	#1,O_SIDE(a5,d0.w*2)
	beq.s	.y
.n:	addq.w	#1,d0
	cmp.w	#10,d0
	blt.s	.e
.no:	moveq	#0,d0
	rts
.t2:	moveq	#0,d7
	bsr	a_on_my_tail
	bmi.s	.no
.y:	moveq	#1,d0
	rts

; d1.w = j -> Z = 0 : it may return to base (0x2b2f2 : its order 6E6E <= 4, or not the wingman : yes ; else the task 717E : 1 no ;
; 2 no enemy within 10000 of the player ; 3 none within 5000 of him ; 4 yes (0x41778(0)) ; 5 its order 10). Keeps d1, d7.
vc_can_rtb:
	movem.w	d1/d7,-(sp)
	bsr.s	.go
	movem.w	(sp)+,d1/d7		; (keeps Z)
	rts
.go:	cmp.w	#4,$6e6e(a5,d1.w*2)
	ble.s	.y
	cmp.w	G_WINGMAN(a5),d1
	bne.s	.y
	move.w	$717e(a5),d0
	subq.w	#1,d0
	beq.s	.no
	subq.w	#1,d0
	beq.s	.t2
	subq.w	#1,d0
	beq.s	.t3
	subq.w	#1,d0
	beq.s	.y
	subq.w	#1,d0
	bne.s	.y
	cmp.w	#10,A_ORDER(a5,d1.w*2)
	beq.s	.y
.no:	moveq	#0,d0
	rts
.t2:	moveq	#0,d7
	move.w	#$2710,d0
	bra.s	.foe
.t3:	move.w	d1,d7
	move.w	#$1388,d0
.foe:	move.w	d1,-(sp)
	bsr	a_any_foe
	movem.w	(sp)+,d1
	beq.s	.y
	bra.s	.no
.y:	moveq	#1,d0
	rts

; d1.w = j -> Z = 0 : busy (0x2b1a6 : order 5).
vc_busy:
	cmp.w	#5,A_ORDER(a5,d1.w*2)
	seq	d0
	tst.b	d0
	rts

; d7.w = i, d0.w = mode : 0x40c91, the manoeuvre's target kept (0x40cb7). Keeps d1.
vc_mode_keep:
	move.w	d1,-(sp)
	move.w	d0,d1
	bsr	a_steady
	moveq	#-1,d0
	bsr	a_step_keep
	move.w	d1,A_MODE(a5,d7.w*2)
	move.w	(sp)+,d1
	rts

; d0.w = sender, d1.w = j, d2.w = message (0x2b363) : 1 attack my target, 2 help me, 3 return to base, 4 break and attack, 5 keep
; formation, 6 form on my wing, 7 / 8 radio silence, 9 request landing (an event that waits : its scene, left out), 10 identify
; yourself, 11 request docking, 12 refuelling, 13 damage report, 20-31 taunts.
vc_send:
	move.w	d0,d6			; sender
	move.b	O_TARGET(a5,d6.w),d5
	ext.w	d5			; t
	move.w	d1,d7			; j (d7 : for the AI)
	cmp.w	#3,d2
	beq	.rtb
	cmp.w	#1,d2
	beq	.attack
	cmp.w	#2,d2
	beq	.help
	cmp.w	#4,d2
	beq	.break
	cmp.w	#5,d2
	beq	.keep
	cmp.w	#6,d2
	beq	.form
	cmp.w	#7,d2
	beq	.silence
	cmp.w	#8,d2
	beq	.silence
	cmp.w	#9,d2
	beq	.land
	cmp.w	#10,d2
	beq	.ident
	cmp.w	#11,d2
	beq	.dock
	cmp.w	#12,d2
	beq	.refuel
	cmp.w	#13,d2
	beq	.damage
	cmp.w	#20,d2
	blt	.f
	cmp.w	#31,d2
	bgt	.f
	bsr	w_rnd100		; taunts
	cmp.w	#$46,d0
	blt.s	.tsay
	cmp.w	#5,$6e6e(a5,d7.w*2)
	bne.s	.tatt
	cmp.w	#1,O_SIDE(a5,d7.w*2)
	bne.s	.tatt
.tsay:	move.w	d2,d1
	add.w	#$19,d1
	sub.w	VC_TAUNT(a5),d1
	move.w	d7,d0
	bsr	w_radio
	or.w	#1,VC_TAUNT(a5)
.tatt:	move.b	O_TARGET(a5,d7.w),d0
	ext.w	d0
	cmp.w	d6,d0
	beq	.f
	move.w	d7,d1
	bsr	vc_busy
	bne	.f
	moveq	#8,d0
	move.w	d6,d1
	bra	a_attack_mode
.rtb:	move.w	d7,d1
	bsr	vc_can_rtb
	beq.s	.no
	bsr	vc_stays		; (0x40900 : near a big ship of its side : it stays)
	move.w	d0,-(sp)
	bsr	a_m_flee
	tst.w	(sp)+
	bne.s	.no
	clr.w	A_CALM(a5)
.yes:	moveq	#1,d0
	move.w	d7,d1
	bra	vc_reply
.no:	moveq	#0,d0
	move.w	d7,d1
	bra	vc_reply
.attack:
	move.w	#1,A_CALM(a5)
	move.w	#-1,A_SINCE(a5)
	cmp.w	d7,d5			; (0x2b23b : it will not)
	beq.s	.no
	move.w	O_SIDE(a5,d5.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.no
	move.w	d7,d1
	bsr	vc_busy
	bne.s	.no
	moveq	#19,d0
	bsr	a_has
	bpl.s	.att
	move.w	d5,d1
	bsr	a_passes
	beq.s	.no
.att:	moveq	#8,d0
	move.w	d5,d1
	bsr	a_attack_mode
	bra.s	.yes
.help:	move.w	#1,A_CALM(a5)
	move.w	#-1,A_SINCE(a5)
	moveq	#0,d1
.hd:	cmp.w	#12,O_TYPE(a5,d1.w*2)
	blt.s	.hn
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.hn
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.hn
	move.b	O_TARGET(a5,d1.w),d0
	ext.w	d0
	cmp.w	d6,d0
	beq.s	.hf
.hn:	addq.w	#1,d1
	cmp.w	#10,d1
	blt.s	.hd
	moveq	#6,d2			; nobody on the sender's tail : form on my wing
	move.w	d6,d0
	move.w	d7,d1
	bra	vc_send
.hf:	moveq	#8,d0
	bsr	a_attack_mode
	bra	.yes
.break:	move.w	#1,A_CALM(a5)
	move.w	#-1,A_SINCE(a5)
	cmp.w	#10,A_MODE(a5,d7.w*2)
	bne	.no
	moveq	#11,d0
	bsr	a_mode
	bra	.yes
.form:	clr.w	A_CALM(a5)
	move.w	d7,d1
	bsr	vc_free
	beq	.no
	moveq	#10,d0
	bsr	a_mode
	move.w	#-$96,A_SINCE(a5)
	bra	.yes
.keep:	clr.w	A_CALM(a5)
	move.w	d7,d1
	bsr	vc_free
	bne.s	.kyes
	moveq	#11,d0
	bsr	vc_mode_keep
	bra	.no
.kyes:	move.w	#-$96,A_SINCE(a5)
	bra	.yes
.silence:
	clr.b	VC_SILENCE(a5)
	moveq	#1,d0
	move.w	d7,d1
	bsr	vc_reply
	cmp.w	#7,d2
	seq	d0
	neg.b	d0
	move.b	d0,VC_SILENCE(a5)
	rts
.dock:	moveq	#$12,d4
	bra.s	.grant
.refuel:
	moveq	#$14,d4
	bra.s	.grant
.land:	cmp.b	#-1,VC_EVENT(a5)
	beq.s	.l1
	bsr	vc_event_asked
	beq.s	.l1
	st	VC_EVENT(a5)		; (0x52fc3 : its scene, left out)
	clr.w	VC_EVENT_ASKED(a5)
	rts
.l1:	move.w	O_PILOT(a5,d7.w*2),d0
	cmp.w	VC_HOME(a5),d0
	bne.s	.l2
	moveq	#$10,d4
.grant:	movem.w	d4/d7,-(sp)
	bsr	vc_objectives
	bsr	vc_granted
	movem.w	(sp)+,d4/d7		; (keeps Z)
	beq.s	.deny
	move.b	#1,VC_CLEARED(a5)
	move.w	d4,d1
	move.w	d7,d0
	bsr	w_radio
	cmp.w	#$14,d4
	bne.s	.f
	move.w	#1,$7c5a(a5)
	rts
.deny:	move.w	d4,d1
	addq.w	#1,d1
	move.w	d7,d0
	bra	w_radio
.l2:	moveq	#$11,d1
	move.w	d7,d0
	bra	w_radio
.ident:	cmp.w	#1,O_SIDE(a5,d5.w*2)
	beq.s	.f
	moveq	#$f,d1
	move.w	d7,d0
	bsr	w_radio
	move.w	#1,RD_KNOWN(a5,d7.w*2)
	rts
.damage:
	tst.w	G_WINGMAN(a5)
	bmi.s	.f
	moveq	#$f,d1
	move.w	d7,d0
	bsr	w_radio
	move.w	#1,$4696(a5)
.f:	rts

; d7.w = i -> d0.w = 1 : 0x40900 would keep it there (an enemy within 10000, a big ship of its side alive). Keeps d1, d7.
vc_stays:
	move.w	d1,-(sp)
	move.w	#10000,d0
	bsr	a_any_foe
	beq.s	.no
	moveq	#10-1,d1
.k:	cmp.w	#13,O_TYPE(a5,d1.w*2)
	blt.s	.n
	cmp.w	#9,O_STATE(a5,d1.w*2)
	beq.s	.n
	move.w	O_SIDE(a5,d1.w*2),d0
	cmp.w	O_SIDE(a5,d7.w*2),d0
	beq.s	.y
.n:	dbra	d1,.k
.no:	moveq	#0,d0
	bra.s	.f
.y:	moveq	#1,d0
.f:	movem.w	(sp)+,d1
	tst.w	d0
	rts

; --- the landing (0x493c4) ---------------------------------------------------------------------------------
; d7.w = i, at the end of its step (w_timers) : the home, landing possible (BE), cleared, the player not in state 1 nor faster
; than his maximum (0x4046b), within 700 : the flight over (B0 = 1, 4698 = i). Keeps d7.
vc_landing:
	move.w	O_PILOT(a5,d7.w*2),d0
	cmp.w	VC_HOME(a5),d0
	bne.s	.f
	tst.w	$be(a5)
	beq.s	.f
	tst.b	VC_CLEARED(a5)
	beq.s	.f
	move.w	d7,-(sp)
	moveq	#0,d7
	bsr	a_may_burn
	movem.w	(sp)+,d7
	beq.s	.f
	moveq	#0,d0
	move.w	d7,d1
	bsr	a_gap_of
	cmp.w	#$2bc,d0
	bge.s	.f
	move.w	d7,$4698(a5)
	move.w	#1,$b0(a5)
.f:	rts

	section	bss
vc_new:		ds.w	1		; (vc_screen_mode : the mode asked)
	section	text
