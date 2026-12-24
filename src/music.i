; music.i - the music and the sound effects of the original on a Roland MT-32 (A52C = 1) : the sequencer of
; WC2.EXE (segment 0x1207 : Origin's MIDI files of MUSIC.A00, the 60 Hz interrupt 0x14ccc ; 32 slots of
; sound effects on channels 2-9) and the Roland driver (STRAX.DRV block 0 : MIDI messages without running
; status). Model : tools-py/wc/music.py (checked against the original : check_music.py ; this code against
; the model : check_music.py -6). State in DGROUP (a5), the original's addresses, words and longs in
; 68000 order : the far pointers are addresses (pieces, envelopes) ; the data stay as the original's bytes
; (MIDI : big-endian, the Origin events' offsets and the envelopes' times : little-endian, read byte by
; byte). The MIDI bytes : mu_buf (ring of MU_BUF bytes, mu_head written here, mu_tail : the reader's).
; The calls are not reentrant : the 60 Hz interrupt (mu_14ccc) and the game's calls are exclusive.
; Registers : d0-d3/a0-a1 destroyed, the rest kept (the driver's messages keep everything).

MU_CARD		equ	$A52C
MU_FREE		equ	$A52E		; the slots free (a mutex)
MU_POS		equ	$A530		; position (Origin event FE 3)
MU_BRANCH	equ	$A532		; branch chosen by the game (FE 4 / 5)
MU_ENDING	equ	$A534
MU_ON		equ	$A536		; music on (Ctrl S)
MU_VOL		equ	$A538
MU_VOLT		equ	$A53A		; volume target
MU_FADE		equ	$A53C		; fade step
MU_FADEL	equ	$A53E		; fade level
MU_NOSTOP	equ	$A540
MU_QUEUE	equ	$A542
MU_NEXT		equ	$A544		; next piece (long : address)
MU_PIECE	equ	$A548		; piece (long : address)
MU_SLOTS	equ	$A54C		; 32 slots of 14 bytes : flags, channel, channel 2, note, volume, pan,
					; id (word), -, time (word), record (long : address)
MU_PSENT	equ	$A70C		; program sent, per channel (bytes)
MU_CHVOL	equ	$A717
MU_CHPAN	equ	$A722
MU_PROG		equ	$A72D		; program of the music
MU_LINKS	equ	$A738		; lists of the channels 2-9 (13 bytes : next ; heads 11 free, 12 used)
MU_DRUMCH	equ	$A767		; the AdLib's drums : channel, note of each note of channel 10 (WC2.EXE's)
MU_DRUMN	equ	$A7B4
MU_PRIO		equ	$A745
MU_OWNER	equ	$A752		; 0 none, 1 the music, 2 a sound effect
MU_TICKT	equ	$A75F		; time of a MIDI tick (long, 1/65536 of a 60 Hz tick)
MU_TIME		equ	$A763		; time (long)
MU_OVER		equ	$A801
MU_FLAGS	equ	$A803
MU_TRACK	equ	$DD58		; tracks : 32 pointers (longs)
MU_STATUS	equ	$DDD8		; running status (bytes)
MU_DELTA	equ	$DDF8		; delta of each track (longs)
MU_TOVER	equ	$DE78		; track over (words)
MU_NTRACKS	equ	$DEBA
MU_FORMAT	equ	$DEB8
MU_PPQ		equ	$DEBC
MU_BUF		equ	4096

	section	text

; --- the driver : d0.w = channel (from 1), d1.w, d2.w ; all the registers kept ----------------------------
mu_byte:				; d0.b -> the ring
	movem.l	d1/a0,-(sp)
	lea	mu_buf,a0
	move.w	mu_head,d1
	move.b	d0,(a0,d1.w)
	addq.w	#1,d1
	and.w	#MU_BUF-1,d1
	move.w	d1,mu_head
	movem.l	(sp)+,d1/a0
	rts
mu_note:				; note d1, velocity d2 (entry 5 : 0x38c ; the AdLib's 0x6b5)
	cmp.w	#2,MU_CARD(a5)
	beq	ad_note
	movem.l	d0-d3,-(sp)
	move.w	#$90,d3
	bra.s	mu_m3
mu_ctl:					; controller d1, value d2 (entry 6 : 0x3c6 ; 0xac6)
	cmp.w	#2,MU_CARD(a5)
	beq	ad_ctl
	movem.l	d0-d3,-(sp)
	move.w	#$b0,d3
	bra.s	mu_m3
mu_bend:				; d1 low, d2 high (entry 7 : 0x437 ; 0x9dd)
	cmp.w	#2,MU_CARD(a5)
	beq	ad_bend
	movem.l	d0-d3,-(sp)
	move.w	#$e0,d3
mu_m3:	subq.w	#1,d0
	and.w	#$f,d0
	add.w	d3,d0
	bsr	mu_byte
	moveq	#$7f,d0
	and.w	d1,d0
	bsr	mu_byte
	moveq	#$7f,d0
	and.w	d2,d0
	bsr	mu_byte
	movem.l	(sp)+,d0-d3
	rts
mu_prog:				; program d1 (entry 8 : 0x471 ; 0xc16)
	cmp.w	#2,MU_CARD(a5)
	beq	ad_prog
	movem.l	d0-d1,-(sp)
	subq.w	#1,d0
	and.w	#$f,d0
	add.w	#$c0,d0
	bsr	mu_byte
	moveq	#$7f,d0
	and.w	d1,d0
	bsr	mu_byte
	movem.l	(sp)+,d0-d1
	rts
mu_off:					; d0.w = channel : all its notes off (controller 0x7B)
	movem.l	d1-d2,-(sp)
	moveq	#$7b,d1
	moveq	#0,d2
	bsr	mu_ctl
	movem.l	(sp)+,d1-d2
	rts

; d0.w = channel -> d2.w = its volume scaled by the general volume (imul, sar 8) ; d1 destroyed
mu_scaled:
	moveq	#0,d2
	move.b	MU_CHVOL(a5,d0.w),d2
	muls.w	(MU_VOL.l,a5),d2
	asr.w	#8,d2
	rts

; --- the channels 2-9 (lists of A738) ------------------------------------------------------------------
; d0.w = a, d1.w = b : a inserted before b (0x13a72)
mu_13a72:
	lea	MU_LINKS(a5),a0
	moveq	#0,d2
.l:	cmp.b	(a0,d2.w),d1
	beq.s	.f
	addq.w	#1,d2
	cmp.w	#13,d2
	blt.s	.l
	rts
.f:	move.b	d0,(a0,d2.w)
	move.b	d1,(a0,d0.w)
	rts

; d0.w = channel, d1.w = priority : at the end of the list in use, its slots forgotten (0x13aa6)
mu_13aa6:
	cmp.w	#2,d0
	blt	.r
	cmp.w	#9,d0
	bgt	.r
	movem.l	d3-d4,-(sp)
	move.w	d0,d3
	move.w	d1,d4
	lea	MU_LINKS(a5),a0
	moveq	#0,d2
.l:	cmp.b	(a0,d2.w),d3
	beq.s	.f
	addq.w	#1,d2
	cmp.w	#13,d2
	blt.s	.l
	bra.s	.s
.f:	move.b	(a0,d3.w),(a0,d2.w)
	move.b	d3,(a0,d3.w)
	move.w	d3,d0
	moveq	#$c,d1
	bsr	mu_13a72
	move.b	d4,MU_PRIO(a5,d3.w)
.s:	tst.w	MU_FREE(a5)
	beq.s	.e
	clr.w	MU_FREE(a5)
	lea	MU_SLOTS+1(a5),a0
	moveq	#$1f,d2
.c:	cmp.b	(a0),d3
	bne.s	.n
	clr.b	(a0)
.n:	lea	14(a0),a0
	dbra	d2,.c
	move.w	#1,MU_FREE(a5)
.e:	movem.l	(sp)+,d3-d4
.r:	rts

; d0.w = channel : free (notes off, no owner, in the free list ; 0x13b40)
mu_13b40:
	cmp.w	#2,d0
	blt	.r
	cmp.w	#9,d0
	bgt	.r
	move.l	d3,-(sp)
	move.w	d0,d3
	bsr	mu_off
	clr.b	MU_OWNER(a5,d3.w)
	lea	MU_LINKS(a5),a0
	moveq	#0,d2
.l:	cmp.b	(a0,d2.w),d3
	beq.s	.f
	addq.w	#1,d2
	cmp.w	#13,d2
	blt.s	.l
	bra.s	.e
.f:	move.b	(a0,d3.w),(a0,d2.w)
	move.b	d3,(a0,d3.w)
	move.w	d3,d0
	moveq	#$b,d1
	bsr	mu_13a72
.e:	move.l	(sp)+,d3
.r:	rts

; d0.w = priority -> d0.w = a channel for a sound effect (a free one, else the first in use of priority
; <= ; 0 : none ; 0x13b9e)
mu_13b9e:
	movem.l	d3-d4,-(sp)
	move.w	d0,d4
	moveq	#0,d3
	moveq	#0,d0
	move.b	MU_LINKS+$b(a5),d0
	cmp.w	#$b,d0
	beq.s	.u
	move.w	d0,d3
	bra.s	.t
.u:	move.b	MU_LINKS+$c(a5),d0
.w:	cmp.w	#$c,d0
	beq.s	.t
	move.b	MU_PRIO(a5,d0.w),d1
	ext.w	d1
	cmp.w	d4,d1
	bgt.s	.x
	move.w	d0,d3
	bra.s	.t
.x:	move.b	MU_LINKS(a5,d0.w),d0
	bra.s	.w
.t:	move.w	d3,d0
	move.w	d4,d1
	bsr	mu_13aa6
	move.w	d3,d0
	movem.l	(sp)+,d3-d4
	rts

; --- sound effects ---------------------------------------------------------------------------------------
; a1 = slot : its two channels' volumes and pans (stereo : the pan split) -> mu_vp (v1, p1, v2, p2)
mu_split:
	moveq	#0,d0
	move.b	4(a1),d0			; volume
	moveq	#0,d1
	move.b	5(a1),d1			; pan
	lea	mu_vp,a0
	btst	#0,(a1)
	beq.s	.m
	moveq	#$7f,d2
	cmp.w	#$20,d1
	blo.s	.a
	move.w	#$9f,d2
	sub.w	d1,d2
.a:	muls.w	d0,d2
	asr.w	#7,d2
	move.w	d2,(a0)+
	clr.w	(a0)+
	moveq	#$7f,d2
	cmp.w	#$5f,d1
	bhi.s	.b
	move.w	d1,d2
	add.w	#$20,d2
.b:	muls.w	d0,d2
	asr.w	#7,d2
	move.w	d2,(a0)+
	move.w	#$7f,(a0)
	rts
.m:	move.w	d0,(a0)+
	move.w	d1,(a0)+
	move.w	d0,(a0)+
	move.w	d1,(a0)
	rts

; d0.w = slot k : its record (8 bytes : flags, program + 1, note, velocity, time (LE), target note)
; started (0x13be9)
mu_13be9:
	tst.w	MU_CARD(a5)
	beq	.r
	ENTER
	mulu.w	#14,d0
	lea	MU_SLOTS(a5,d0.l),a2
	move.l	$a(a2),a3
	moveq	#0,d7
	move.b	1(a3),d7			; program + 1
	beq	.free
	tst.b	1(a2)
	beq	.free
	moveq	#0,d4
	move.b	2(a3),d4			; note
	moveq	#0,d5
	move.b	3(a3),d5			; velocity
	moveq	#0,d6
	move.b	5(a3),d6
	lsl.w	#8,d6
	move.b	4(a3),d6			; time
	move.l	a2,a1
	bsr	mu_split
	lea	mu_vp,a4
	moveq	#0,d3
	move.b	1(a2),d3
	bsr	.one
	btst	#0,(a2)
	beq.s	.e
	moveq	#0,d3
	move.b	2(a2),d3
	beq.s	.e
	addq.l	#4,a4
	bsr	.one
.e:	move.b	d4,3(a2)
	move.w	d6,8(a2)
	LEAVE
.free:	moveq	#0,d0
	move.b	1(a2),d0
	bsr	mu_13b40
	btst	#0,(a2)
	beq.s	.f2
	moveq	#0,d0
	move.b	2(a2),d0
	bsr	mu_13b40
.f2:	btst	#1,(a2)
	bne.s	.f3
	clr.b	1(a2)
.f3:	LEAVE
.r:	rts
.one:	move.w	d3,d0				; d3 = channel, a4 = (volume, pan)
	cmp.b	#2,MU_OWNER(a5,d3.w)
	beq.s	.o
	bsr	mu_off
	move.b	#2,MU_OWNER(a5,d3.w)
.o:	move.w	d7,d1
	subq.w	#1,d1
	bsr	mu_prog
	move.b	d1,MU_PSENT(a5,d3.w)
	moveq	#7,d1
	move.w	(a4),d2
	bsr	mu_ctl
	moveq	#$a,d1
	move.w	2(a4),d2
	bsr	mu_ctl
	move.w	d4,d1
	move.w	d5,d2
	bra	mu_note

; Each tick : the envelopes of the sound effects (record flags : 1 next record, 2 note towards the
; target, 4 held, 8 note again ; 0x13df4)
mu_13df4:
	tst.w	MU_CARD(a5)
	beq	.r
	tst.w	MU_FREE(a5)
	beq	.r
	ENTER
	moveq	#0,d7				; k
	lea	MU_SLOTS(a5),a2
.l:	move.l	$a(a2),d0
	beq	.n
	tst.b	1(a2)
	beq	.n
	move.l	d0,a3
	move.b	(a3),d6				; flags of the record
	btst	#2,d6
	bne	.n
	subq.w	#1,8(a2)
	bne	.n
	moveq	#0,d5				; again
	moveq	#0,d0
	move.b	1(a2),d0
	moveq	#0,d1
	move.b	3(a2),d1
	moveq	#0,d2
	bsr	mu_note
	btst	#0,(a2)
	beq.s	.g
	move.b	2(a2),d0
	bsr	mu_note
.g:	btst	#1,d6
	beq.s	.h
	move.b	6(a3),d0			; target
	cmp.b	3(a2),d0
	bls.s	.g1
	addq.b	#1,3(a2)
	moveq	#1,d5
	bra.s	.h
.g1:	bhs.s	.g2
	subq.b	#1,3(a2)
	moveq	#1,d5
	bra.s	.h
.g2:	move.b	2(a3),3(a2)
.h:	btst	#3,d6
	beq.s	.i
	moveq	#1,d5
.i:	tst.w	d5
	beq.s	.j
	moveq	#0,d0
	move.b	1(a2),d0
	moveq	#0,d1
	move.b	3(a2),d1
	moveq	#0,d2
	move.b	3(a3),d2
	bsr	mu_note
	moveq	#0,d0
	move.b	5(a3),d0
	lsl.w	#8,d0
	move.b	4(a3),d0
	move.w	d0,8(a2)
	bra.s	.n
.j:	btst	#0,d6
	beq.s	.k
	addq.l	#8,$a(a2)
	move.w	d7,d0
	bsr	mu_13be9
	bra.s	.n
.k:	moveq	#0,d0
	move.b	1(a2),d0
	bsr	mu_13b40
	btst	#0,(a2)
	beq.s	.k2
	moveq	#0,d0
	move.b	2(a2),d0
	bsr	mu_13b40
.k2:	btst	#1,(a2)
	bne.s	.n
	clr.b	1(a2)
.n:	lea	14(a2),a2
	addq.w	#1,d7
	cmp.w	#$20,d7
	blt	.l
	LEAVE
.r:	rts

; A sound effect (0x13f4d) : a0 = record, d0.w = flags (1 stereo : two channels, 2 slot kept), d1.w =
; volume, d2.w = pan, d3.w = id, d4.w = priority -> d0.l = the slot (DGROUP offset) or 0. The slot of the
; same id : its notes off, its channels again ; else a free slot, channels by priority (0x13b9e).
mu_13f4d:
	tst.w	MU_CARD(a5)
	beq	.z
	ENTER
	movem.w	d0-d2,mu_args
	move.l	a0,a4
	move.w	d3,d6				; id
	move.w	d4,d7				; priority
	moveq	#0,d4				; channel 1
	moveq	#0,d5				; channel 2
	moveq	#-1,d3				; a free slot
	lea	MU_SLOTS(a5),a2
	moveq	#0,d1				; k
.l:	tst.b	1(a2)
	beq.s	.fr
	cmp.w	6(a2),d6
	bne.s	.nx
	move.b	1(a2),d4
	move.b	2(a2),d5
	move.w	d4,d0
	move.w	d1,-(sp)
	moveq	#0,d1
	move.b	3(a2),d1
	moveq	#0,d2
	bsr	mu_note
	btst	#0,(a2)
	beq.s	.l1
	move.w	d5,d0
	bsr	mu_note
.l1:	move.w	(sp)+,d1
	clr.b	1(a2)
	move.w	d1,d3
	bra.s	.found
.fr:	move.w	d1,d3
.nx:	lea	14(a2),a2
	addq.w	#1,d1
	cmp.w	#$20,d1
	blt.s	.l
	tst.w	d3
	bmi.s	.no
	move.w	d7,d0
	bsr	mu_13b9e
	move.w	d0,d4
	beq.s	.no
	btst	#0,mu_args+1
	beq.s	.found
	move.w	d7,d0
	bsr	mu_13b9e
	move.w	d0,d5
.found:	tst.w	d4
	beq.s	.no
	tst.w	d5
	bne.s	.ok
	btst	#0,mu_args+1
	bne.s	.no
.ok:	move.w	d3,d0
	mulu.w	#14,d0
	lea	MU_SLOTS(a5,d0.l),a2
	move.b	mu_args+1,(a2)
	move.b	d4,1(a2)
	move.b	d5,2(a2)
	move.b	mu_args+3,4(a2)
	move.b	mu_args+5,5(a2)
	move.w	d6,6(a2)
	move.l	a4,$a(a2)
	move.w	d3,d0
	bsr	mu_13be9
	move.l	a2,d0
	sub.l	a5,d0
	LEAVE
.no:	moveq	#0,d0
	LEAVE
.z:	moveq	#0,d0
	rts

; Controller of a sound effect (0x140d5) : d0.l = slot (DGROUP offset, 0 : none), d1.w = controller (7
; volume, 0xA pan : kept, else sent), d2.w = value, d3.w = id (0 : any)
mu_140d5:
	tst.w	MU_CARD(a5)
	beq	.r
	tst.l	d0
	beq	.r
	movem.l	d4-d6/a2,-(sp)
	lea	(a5,d0.l),a2
	tst.w	d3
	beq.s	.i
	cmp.w	6(a2),d3
	bne	.e
.i:	tst.b	1(a2)
	beq	.e
	move.w	d1,d4
	move.w	d2,d5
	cmp.w	#7,d4
	bne.s	.v
	move.b	d5,4(a2)
.v:	cmp.w	#$a,d4
	bne.s	.p
	move.b	d5,5(a2)
.p:	btst	#0,(a2)
	beq.s	.c
	cmp.w	#$a,d4
	bne.s	.c
	move.l	a2,a1				; stereo, pan : the two volumes
	bsr	mu_split
	moveq	#7,d1
	moveq	#0,d0
	move.b	1(a2),d0
	cmp.b	#2,MU_OWNER(a5,d0.w)
	bne.s	.s2
	move.w	mu_vp,d2
	bsr	mu_ctl
.s2:	move.b	2(a2),d0
	cmp.b	#2,MU_OWNER(a5,d0.w)
	bne.s	.e
	move.w	mu_vp+4,d2
	bsr	mu_ctl
	bra.s	.e
.c:	moveq	#0,d0
	move.b	1(a2),d0
	move.w	d4,d1
	move.w	d5,d2
	cmp.b	#2,MU_OWNER(a5,d0.w)
	bne.s	.c2
	bsr	mu_ctl
.c2:	btst	#0,(a2)
	beq.s	.e
	move.b	2(a2),d0
	cmp.b	#2,MU_OWNER(a5,d0.w)
	bne.s	.e
	bsr	mu_ctl
.e:	movem.l	(sp)+,d4-d6/a2
.r:	rts

; d0.w = channel : given back to the music if a sound effect has it (its program, volume, pan ; 0x1424b)
mu_1424b:
	tst.w	MU_CARD(a5)
	beq.s	.r
	cmp.b	#2,MU_OWNER(a5,d0.w)
	bne.s	.r
	move.l	d3,-(sp)
	move.w	d0,d3
	bsr	mu_13b40
	move.w	d3,d0
	bsr	mu_off
	moveq	#0,d1
	move.b	MU_PROG(a5,d3.w),d1
	bsr	mu_prog
	move.b	d1,MU_PSENT(a5,d3.w)
	bsr	mu_scaled
	moveq	#7,d1
	bsr	mu_ctl
	moveq	#$a,d1
	moveq	#0,d2
	move.b	MU_CHPAN(a5,d3.w),d2
	bsr	mu_ctl
	move.b	#1,MU_OWNER(a5,d3.w)
	move.l	(sp)+,d3
.r:	rts

; A sound effect stopped (0x142b2) : d0.l = slot (DGROUP offset, 0 : none), d1.w = id (0 : any)
mu_142b2:
	tst.w	MU_CARD(a5)
	beq.s	.r
	tst.w	MU_FREE(a5)
	beq.s	.r
	clr.w	MU_FREE(a5)
	tst.l	d0
	beq.s	.e
	move.l	a2,-(sp)
	lea	(a5,d0.l),a2
	tst.w	d1
	beq.s	.i
	cmp.w	6(a2),d1
	bne.s	.x
.i:	moveq	#0,d0
	move.b	1(a2),d0
	beq.s	.x
	bsr	mu_1424b
	btst	#0,(a2)
	beq.s	.c
	moveq	#0,d0
	move.b	2(a2),d0
	bsr	mu_1424b
.c:	clr.b	1(a2)
.x:	move.l	(sp)+,a2
.e:	move.w	#1,MU_FREE(a5)
.r:	rts

; A sound effect stopped (0x14324) : d0.l = slot (0 : all), d1.w = id (0 : any)
mu_14324:
	tst.w	MU_CARD(a5)
	beq.s	.r
	tst.l	d0
	bne	mu_142b2
	movem.l	d3-d4,-(sp)
	move.w	d1,d4
	move.l	#MU_SLOTS,d3
.l:	move.l	d3,d0
	move.w	d4,d1
	bsr	mu_142b2
	add.l	#14,d3
	cmp.l	#MU_SLOTS+14*$20,d3
	blt.s	.l
	movem.l	(sp)+,d3-d4
.r:	rts

; All the sound effects stopped, channels 2-9 given back to the music (0x1436f)
mu_1436f:
	tst.w	MU_CARD(a5)
	beq.s	.r
	tst.w	MU_FREE(a5)
	beq.s	.r
	clr.w	MU_FREE(a5)
	lea	MU_SLOTS+1(a5),a0
	moveq	#$1f,d0
.c:	clr.b	(a0)
	lea	14(a0),a0
	dbra	d0,.c
	move.l	d3,-(sp)
	moveq	#2,d3
.l:	move.w	d3,d0
	bsr	mu_1424b
	addq.w	#1,d3
	cmp.w	#$a,d3
	blt.s	.l
	move.l	(sp)+,d3
	move.w	#1,MU_FREE(a5)
.r:	rts

; --- the sequencer -----------------------------------------------------------------------------------
; d0.w = track -> a1 = its pointer (address of the long : a0)
TRACK_PTR	macro
	lea	MU_TRACK(a5),a0
	lea	(a0,\1.w*4),a0
	move.l	(a0),a1
	endm

; d0.w = track -> d0.l = its variable length number (0x143ba)
mu_143ba:
	movem.l	d1-d2,-(sp)
	TRACK_PTR d0
	moveq	#0,d0
.l:	moveq	#0,d1
	move.b	(a1)+,d1
	bpl.s	.e
	and.w	#$7f,d1
	lsl.l	#7,d0
	add.l	d1,d0
	bra.s	.l
.e:	lsl.l	#7,d0
	add.l	d1,d0
	move.l	a1,(a0)
	movem.l	(sp)+,d1-d2
	rts

; d0.w = track, d1.w = kind, d2.w = length : meta event (0x51 tempo -> A75F) skipped (0x144b4)
mu_144b4:
	move.l	a2,-(sp)
	TRACK_PTR d0
	cmp.w	#$51,d1
	bne.s	.s
	moveq	#0,d0
	move.w	d2,d1
	move.l	a1,a2
	bra.s	.c
.t:	lsl.l	#8,d0
	move.b	(a2)+,d0
.c:	dbra	d1,.t
	move.w	MU_PPQ(a5),d1
	ext.l	d1
	divs.l	d1,d0
	mulu.l	#$1317,d0
	divu.l	#$4db,d0
	move.l	d0,MU_TICKT(a5)
.s:	moveq	#0,d0
	move.w	d2,d0
	add.l	d0,(a0)
	move.l	(sp)+,a2
	rts

; -> d0.w = the track whose next event is the closest ; its delta added to the time (x A75F), taken from
; all the tracks (0x14575)
mu_14575:
	movem.l	d3-d5,-(sp)
	moveq	#-1,d3				; track
	move.l	#$7fffffff,d4			; delta
	move.w	MU_NTRACKS(a5),d5
	moveq	#0,d0
	bra.s	.t
.l:	tst.w	MU_TOVER(a5,d0.w*2)
	bne.s	.n
	move.l	MU_DELTA(a5,d0.w*4),d1
	cmp.l	d4,d1
	bge.s	.n
	move.w	d0,d3
	move.l	d1,d4
.n:	addq.w	#1,d0
.t:	cmp.w	d5,d0
	blt.s	.l
	tst.l	d4
	beq.s	.z
	move.l	d4,d1
	mulu.l	(MU_TICKT.l,a5),d1
	add.l	d1,MU_TIME(a5)
.z:	moveq	#0,d0
	bra.s	.u
.s:	sub.l	d4,MU_DELTA(a5,d0.w*4)
	addq.w	#1,d0
.u:	cmp.w	d5,d0
	blt.s	.s
	move.w	d3,d0
	movem.l	(sp)+,d3-d5
	rts

; d4.w = track -> d0.w = its next byte (the pointer + 1)
mu_tb:
	lea	MU_TRACK(a5),a0
	lea	(a0,d4.w*4),a0
	move.l	(a0),a1
	moveq	#0,d0
	move.b	(a1)+,d0
	move.l	a1,(a0)
	rts

; d0.w = channel to the music (a sound effect lost it, or no owner) : notes off, program, volume, pan
mu_take:
	move.l	d3,-(sp)
	move.w	d0,d3
	bsr	mu_off
	move.b	MU_PSENT(a5,d3.w),d1
	cmp.b	MU_PROG(a5,d3.w),d1
	beq.s	.v
	moveq	#0,d1
	move.b	MU_PROG(a5,d3.w),d1
	cmp.w	#$a,d3
	beq.s	.p
	bsr	mu_prog
.p:	move.b	d1,MU_PSENT(a5,d3.w)
.v:	bsr	mu_scaled
	moveq	#7,d1
	bsr	mu_ctl
	moveq	#$a,d1
	moveq	#0,d2
	move.b	MU_CHPAN(a5,d3.w),d2
	bsr	mu_ctl
	move.b	#1,MU_OWNER(a5,d3.w)
	move.l	(sp)+,d3
	rts

; d0.w = track, d1.w = channel : Origin event FE, the pointer moved by minus the word that follows (LE ;
; the original's 16-bit offset)
mu_jump:
	or.w	#1,MU_FLAGS(a5)
	move.w	d0,-(sp)
	move.w	d1,d0
	bsr	mu_off
	move.w	(sp)+,d0
	TRACK_PTR d0
	moveq	#0,d1
	move.b	1(a1),d1
	lsl.w	#8,d1
	move.b	(a1),d1
	sub.w	d1,a1				; (16-bit offset : 0xFF44 jumps forwards ; sign-extended)
	move.l	a1,(a0)
	rts

; The events due (time < 1 tick) -> d0.w = 1 at the piece's end (0x14614)
mu_14614:
	ENTER
	moveq	#0,d7				; over
.loop:	bsr	mu_14575
	move.w	d0,d4				; track
	cmp.l	#$10000,MU_TIME(a5)
	bge	.later
	bsr	mu_tb
	move.w	d0,d5				; byte
	cmp.w	#$80,d5
	blo.s	.ns
	cmp.w	#$f0,d5
	bhs.s	.ns
	move.b	d5,MU_STATUS(a5,d4.w)
	bsr	mu_tb
	move.w	d0,d5
.ns:	moveq	#0,d6
	move.b	MU_STATUS(a5,d4.w),d6
	and.w	#$f,d6
	addq.w	#1,d6				; channel
	cmp.w	#$f0,d5
	bhs	.sys
	tst.b	MU_OWNER(a5,d6.w)
	beq.s	.tk
	tst.b	MU_PRIO(a5,d6.w)
	bpl.s	.nt
.tk:	move.w	d6,d0
	bsr	mu_take
.nt:	cmp.b	#1,MU_OWNER(a5,d6.w)
	bne.s	.mi
	move.w	d6,d0
	moveq	#0,d1
	bsr	mu_13aa6
.mi:	moveq	#0,d3				; the music plays on this channel
	tst.w	MU_ON(a5)
	beq.s	.m
	cmp.b	#1,MU_OWNER(a5,d6.w)
	bne.s	.m
	moveq	#1,d3
.m:	moveq	#0,d0
	move.b	MU_STATUS(a5,d4.w),d0
	and.w	#$f0,d0
	cmp.w	#$80,d0
	beq.s	.note0
	cmp.w	#$90,d0
	beq.s	.note
	cmp.w	#$a0,d0
	beq.s	.skip
	cmp.w	#$b0,d0
	beq.s	.ctl
	cmp.w	#$c0,d0
	beq	.prog
	cmp.w	#$e0,d0
	beq	.bend
	bra	.next
.note0:	bsr	mu_tb
	moveq	#0,d2
	bra.s	.n2
.note:	bsr	mu_tb
	move.w	d0,d2
.n2:	tst.w	d3
	beq	.next
	move.w	d6,d0
	move.w	d5,d1
	cmp.w	#$a,d0				; (the AdLib's drums : channel [A767 + n], note [A7B4 + n])
	bne.s	.n3
	cmp.w	#2,MU_CARD(a5)
	bne.s	.n3
	moveq	#0,d0
	move.b	MU_DRUMCH(a5,d5.w),d0
	moveq	#0,d1
	move.b	MU_DRUMN(a5,d5.w),d1
.n3:	bsr	mu_note
	bra	.next
.skip:	bsr	mu_tb
	bra	.next
.ctl:	bsr	mu_tb
	move.w	d0,d2
	tst.w	d3
	beq.s	.c2
	move.w	d6,d0
	move.w	d5,d1
	cmp.w	#7,d1
	bne.s	.c1
	move.w	d2,-(sp)
	muls.w	(MU_VOL.l,a5),d2
	asr.w	#8,d2
	bsr	mu_ctl
	move.w	(sp)+,d2
	bra.s	.c2
.c1:	bsr	mu_ctl
.c2:	cmp.w	#7,d5
	bne.s	.c3
	move.b	d2,MU_CHVOL(a5,d6.w)
.c3:	cmp.w	#$a,d5
	bne	.next
	move.b	d2,MU_CHPAN(a5,d6.w)
	bra	.next
.prog:	tst.w	d3
	beq.s	.p2
	move.w	d6,d0
	move.w	d5,d1
	bsr	mu_prog
	move.b	d5,MU_PSENT(a5,d6.w)
.p2:	move.b	d5,MU_PROG(a5,d6.w)
	bra	.next
.bend:	bsr	mu_tb
	move.w	d0,d2
	tst.w	d3
	beq	.next
	move.w	d6,d0
	move.w	d5,d1
	bsr	mu_bend
	bra	.next
.sys:	cmp.w	#$f0,d5
	beq.s	.sx
	cmp.w	#$f7,d5
	bne.s	.fe
.sx:	move.w	d4,d0				; sysex : skipped
	bsr	mu_143ba
	TRACK_PTR d4
	moveq	#0,d1
	move.w	d0,d1
	add.l	d1,(a0)
	bra	.next
.fe:	cmp.w	#$fe,d5
	bne	.ff
	bsr	mu_tb
	move.w	d0,d3				; kind
	bsr	mu_tb
	move.w	d0,d5				; length
	TRACK_PTR d4
	tst.w	d3
	bne.s	.k1
	tst.w	MU_QUEUE(a5)			; 0 : loop (no piece queued)
	bne	.mv
	bra	.jb
.k1:	cmp.w	#1,d3
	bne.s	.k2
	tst.w	MU_QUEUE(a5)			; 1 : end (a piece queued)
	beq	.next
	or.w	#1,MU_FLAGS(a5)
	moveq	#2,d0
.k1l:	tst.w	MU_ON(a5)
	beq.s	.k1n
	cmp.b	#1,MU_OWNER(a5,d0.w)
	bne.s	.k1n
	bsr	mu_off
.k1n:	addq.w	#1,d0
	cmp.w	#$b,d0
	blt.s	.k1l
	moveq	#1,d0
	LEAVE
.k2:	cmp.w	#2,d3
	bne.s	.k3
	tst.w	MU_QUEUE(a5)			; 2 : jump (a piece queued)
	beq.s	.mv
	bra.s	.jb
.k3:	cmp.w	#3,d3
	bne.s	.k4
	moveq	#0,d0				; 3 : the position
	move.b	(a1),d0
	move.w	d0,MU_POS(a5)
	bra.s	.mv
.k4:	cmp.w	#5,d3
	bhi.s	.mv
	moveq	#0,d0				; 4 / 5 : jump if A532 differs / equals
	move.b	2(a1),d0
	cmp.w	MU_BRANCH(a5),d0
	sne	d1
	cmp.w	#4,d3
	seq	d2
	cmp.b	d1,d2
	beq.s	.jb
.mv:	moveq	#0,d0
	move.w	d5,d0
	add.l	d0,(a0)
	bra.s	.next
.jb:	move.w	d4,d0
	move.w	d6,d1
	bsr	mu_jump
	bra.s	.next
.ff:	cmp.w	#$ff,d5
	bne.s	.next
	bsr	mu_tb
	move.w	d0,d3				; kind
	move.w	d4,d0
	bsr	mu_143ba
	move.w	d0,d2
	move.w	d4,d0
	move.w	d3,d1
	bsr	mu_144b4
	cmp.w	#$2f,d3
	bne.s	.next
	move.w	#1,MU_TOVER(a5,d4.w*2)
	moveq	#0,d0
.al:	cmp.w	MU_NTRACKS(a5),d0
	bge.s	.all
	tst.w	MU_TOVER(a5,d0.w*2)
	beq.s	.next
	addq.w	#1,d0
	bra.s	.al
.all:	moveq	#1,d7
.next:	tst.w	d7
	bne.s	.ret
	move.w	d4,d0
	bsr	mu_143ba
	add.l	d0,MU_DELTA(a5,d4.w*4)
	bra	.loop
.ret:	move.w	d7,d0
	LEAVE
.later:	moveq	#0,d0
	LEAVE

; The piece stopped (0x14c5e) ; d0-d2 destroyed
mu_14c5e:
	move.w	#1,MU_OVER(a5)
	clr.l	MU_PIECE(a5)
	or.w	#1,MU_FLAGS(a5)
	moveq	#1,d0
.l:	cmp.w	#$d,d0
	bge.s	.t
	move.b	MU_OWNER(a5,d0.w),d1
	bra.s	.c
.t:	move.l	MU_TICKT(a5),d1			; (channels 13-16 : the bytes of the original's A75F,
	move.w	d0,d2				;  little-endian)
	sub.w	#$d,d2
	lsl.w	#3,d2
	lsr.l	d2,d1
.c:	cmp.b	#1,d1
	bne.s	.n
	bsr	mu_off
.n:	addq.w	#1,d0
	cmp.w	#$10,d0
	ble.s	.l
	rts

; d0.w = volume (256 : full) to the music's channels (0x14c98)
mu_14c98:
	move.w	d0,MU_VOL(a5)
	move.l	d3,-(sp)
	moveq	#2,d3
.l:	cmp.b	#1,MU_OWNER(a5,d3.w)
	bne.s	.n
	move.w	d3,d0
	bsr	mu_scaled
	moveq	#7,d1
	bsr	mu_ctl
.n:	addq.w	#1,d3
	cmp.w	#$a,d3
	ble.s	.l
	move.l	(sp)+,d3
	rts

; The 60 Hz interrupt (0x14ccc) : the fade, the events due, the next piece ; the envelopes
mu_14ccc:
	tst.w	MU_CARD(a5)
	beq	.r
	tst.w	MU_FADE(a5)
	beq.s	.p
	tst.w	MU_OVER(a5)
	bne.s	.p
	move.w	MU_FADE(a5),d0
	add.w	d0,MU_FADEL(a5)
	bpl.s	.v
	clr.w	MU_FADE(a5)
	bra.s	.z
.v:	move.w	MU_FADEL(a5),d0
	asr.w	#8,d0
	muls.w	(MU_VOLT.l,a5),d0
	asr.w	#7,d0
	bsr	mu_14c98
.z:	tst.w	MU_FADE(a5)
	bne.s	.p
	tst.w	MU_NOSTOP(a5)
	bne.s	.s
	bsr	mu_14c5e
.s:	move.w	MU_VOLT(a5),d0
	bsr	mu_14c98
.p:	tst.w	MU_OVER(a5)
	bne.s	.q
	bsr	mu_14614
	move.w	d0,MU_OVER(a5)
	beq.s	.t
	or.w	#1,MU_FLAGS(a5)
	clr.l	MU_PIECE(a5)
.t:	sub.l	#$10000,MU_TIME(a5)
	bra.s	.e
.q:	tst.l	MU_NEXT(a5)
	beq.s	.e
	move.l	MU_PIECE(a5),-(sp)
	move.l	MU_NEXT(a5),a0
	bsr	mu_153f0
	move.l	(sp)+,d0
	btst	#2,MU_FLAGS+1(a5)
	beq.s	.e
	move.l	d0,MU_NEXT(a5)
	and.w	#~4,MU_FLAGS(a5)
.e:	bsr	mu_13df4
	ifd	MUSIC_TRACE		; (the piece and the next one at $3f0, at each tick)
	move.l	MU_PIECE(a5),$3f0.w
	move.l	MU_NEXT(a5),$3f4.w
	endc
.r:	rts

; d0.w = the single track played (-1 : all) : tracks to their start, controllers reset (0x14dec)
mu_14dec:
	movem.l	d3-d4,-(sp)
	move.w	d0,d4
	moveq	#2,d0
	moveq	#$79,d1
	moveq	#0,d2
.c:	bsr	mu_ctl
	addq.w	#1,d0
	cmp.w	#$a,d0
	ble.s	.c
	moveq	#0,d3
	bra.s	.t
.l:	clr.l	MU_DELTA(a5,d3.w*4)
	moveq	#0,d0
	cmp.w	#-1,d4
	beq.s	.o
	cmp.w	d3,d4
	beq.s	.o
	moveq	#1,d0
.o:	move.w	d0,MU_TOVER(a5,d3.w*2)
	addq.l	#8,MU_TRACK(a5,d3.w*4)
	move.w	d3,d0
	bsr	mu_143ba
	add.l	d0,MU_DELTA(a5,d3.w*4)
	addq.w	#1,d3
.t:	cmp.w	MU_NTRACKS(a5),d3
	blt.s	.l
	clr.w	MU_POS(a5)
	clr.w	MU_QUEUE(a5)
	clr.w	MU_OVER(a5)
	move.w	#1,MU_ENDING(a5)
	move.w	MU_FLAGS(a5),d0
	and.w	#~1,d0
	or.w	#2,d0
	move.w	d0,MU_FLAGS(a5)
	clr.l	MU_NEXT(a5)
	movem.l	(sp)+,d3-d4
	rts

; d0.w = n ticks -> d0.w = the fade's step (-(0x8000 / n))
mu_step:
	moveq	#0,d1
	move.w	d0,d1
	move.l	#$8000,d0
	divu.w	d1,d0
	neg.w	d0
	rts

; The piece stopped (0x14e8b : 0x149e) : d0.w = 0 at once, else faded out in d0 ticks
mu_14e8b:
	and.w	#~2,MU_FLAGS(a5)
	tst.w	MU_CARD(a5)
	beq.s	.r
	tst.w	MU_FADE(a5)
	bne.s	.a
	move.w	#$7fff,MU_FADEL(a5)
.a:	clr.l	MU_NEXT(a5)
	tst.w	d0
	beq.s	.z
	bsr	mu_step
	move.w	d0,MU_FADE(a5)
	clr.w	MU_NOSTOP(a5)
	rts
.z:	clr.w	MU_FADE(a5)
	bsr	mu_14c5e
	move.w	MU_VOLT(a5),d0
	bra	mu_14c98
.r:	rts

; a0 = piece (an Origin MIDI file : MThd, then MTrk) started -> d0.w = 1 (0 : not a MIDI file ; 0x151f1)
mu_151f1:
	ENTER
	move.l	a0,a2
	move.w	#1,MU_OVER(a5)
	move.l	a2,MU_PIECE(a5)
	moveq	#0,d7
	move.l	a2,d0			; (none : 0x15241)
	beq	.x
	moveq	#1,d7
	moveq	#0,d4				; offset (16 bits)
.h:	move.w	d4,d0
	bsr	.addr
	cmp.l	#'MThd',(a0)
	beq.s	.hd
	cmp.l	#'MTrk',(a0)
	beq.s	.bad
	bsr	.len
	add.w	d0,d4
	addq.w	#8,d4
	bra.s	.h
.bad:	moveq	#0,d7
.hd:	bsr	.len
	cmp.w	#6,d0
	beq.s	.h6
	moveq	#0,d7
.h6:	tst.w	d7
	beq	.x
	move.w	8(a0),MU_FORMAT(a5)
	move.w	$a(a0),MU_NTRACKS(a5)
	move.w	$c(a0),MU_PPQ(a5)
	cmp.w	#2,MU_FORMAT(a5)
	bgt.s	.f0
	tst.w	MU_FORMAT(a5)
	bmi.s	.f0
	cmp.w	#$20,MU_NTRACKS(a5)
	bgt.s	.f0
	tst.w	MU_NTRACKS(a5)
	bpl.s	.tr
.f0:	moveq	#0,d7
	bra.s	.x
.tr:	moveq	#0,d5				; track
	bra.s	.tt
.tw:	move.w	d4,d0
	add.w	#$e,d0
	bsr	.addr
	cmp.l	#'MTrk',(a0)
	beq.s	.tf
	bsr	.len
	add.w	d0,d4
	addq.w	#8,d4
	bra.s	.tw
.tf:	move.l	a0,MU_TRACK(a5,d5.w*4)
	bsr	.len
	add.w	d0,d4
	addq.w	#8,d4
	addq.w	#1,d5
.tt:	cmp.w	MU_NTRACKS(a5),d5
	blt.s	.tw
	moveq	#-1,d0
	bsr	mu_14dec
.x:	move.w	d7,d0
	LEAVE
.addr:	moveq	#0,d1				; d0.w = offset -> a0
	move.w	d0,d1
	lea	(a2,d1.l),a0
	rts
.len:	move.b	6(a0),d0			; the chunk's length (0x1447b : 16 bits)
	lsl.w	#8,d0
	move.b	7(a0),d0
	rts

; a0 = piece at once (0x1a5a) -> d0.w = 1 if started
mu_153f0:
	tst.w	MU_CARD(a5)
	beq.s	.z
	move.l	a0,-(sp)
	moveq	#0,d0
	bsr	mu_14e8b
	clr.w	MU_FADE(a5)
	move.l	(sp)+,a0
	bra	mu_151f1
.z:	moveq	#0,d0
	rts

; a0 = piece after a fade of d0.w ticks of the current one (0 : at once), d1.w = flags (0x1a86)
mu_1541b:
	move.w	d1,MU_FLAGS(a5)
	tst.w	MU_CARD(a5)
	beq.s	.r
	tst.w	MU_FADE(a5)
	bne.s	.a
	move.w	#$7fff,MU_FADEL(a5)
.a:	tst.w	d0
	beq.s	.z
	bsr	mu_step
	move.w	d0,MU_FADE(a5)
	move.l	a0,MU_NEXT(a5)
	clr.w	MU_NOSTOP(a5)
	clr.w	MU_ENDING(a5)
	rts
.z:	clr.w	MU_FADE(a5)
	clr.l	MU_NEXT(a5)
	bra	mu_151f1
.r:	rts

; a0 = piece at the end of the current one, d0.w = flags (4 : the current one again after it ; 0x1af2)
mu_15489:
	move.l	a0,MU_NEXT(a5)
	move.w	#1,MU_QUEUE(a5)
	clr.w	MU_ENDING(a5)
	move.w	d0,MU_FLAGS(a5)
	rts

; d0.w = general volume (256 : full ; 0x154cc)
mu_154cc:
	tst.w	MU_CARD(a5)
	beq.s	.r
	move.w	d0,MU_VOLT(a5)
	tst.w	MU_FADE(a5)
	bne.s	.a
	move.w	d0,MU_VOL(a5)
.a:	movem.l	d3-d4,-(sp)
	move.w	d0,d4
	moveq	#2,d3
.l:	cmp.b	#1,MU_OWNER(a5,d3.w)
	bne.s	.n
	moveq	#0,d2
	move.b	MU_CHVOL(a5,d3.w),d2
	muls.w	d4,d2
	asr.w	#8,d2
	move.w	d3,d0
	moveq	#7,d1
	bsr	mu_ctl
.n:	addq.w	#1,d3
	cmp.w	#$a,d3
	ble.s	.l
	movem.l	(sp)+,d3-d4
.r:	rts

; d0.w = music on / off (Ctrl S : A536 ; 0x15516)
mu_15516:
	tst.w	MU_CARD(a5)
	beq	.r
	moveq	#0,d1
	tst.w	d0
	beq.s	.b
	moveq	#1,d1
.b:	cmp.w	MU_ON(a5),d1
	beq	.r
	move.w	d0,MU_ON(a5)
	move.l	d3,-(sp)
	moveq	#2,d3
.l:	cmp.b	#1,MU_OWNER(a5,d3.w)
	bne.s	.n
	move.w	d3,d0
	tst.w	MU_ON(a5)
	beq.s	.off
	cmp.w	#$a,d3
	beq.s	.p
	moveq	#0,d1
	move.b	MU_PROG(a5,d3.w),d1
	bsr	mu_prog
.p:	move.b	MU_PROG(a5,d3.w),MU_PSENT(a5,d3.w)
	bsr	mu_scaled
	moveq	#7,d1
	bsr	mu_ctl
	moveq	#$a,d1
	moveq	#0,d2
	move.b	MU_CHPAN(a5,d3.w),d2
	bsr	mu_ctl
	bra.s	.n
.off:	bsr	mu_off
.n:	addq.w	#1,d3
	cmp.w	#$a,d3
	ble.s	.l
	move.l	(sp)+,d3
.r:	rts

; The sound stopped (0x15172) : slots, channels 2-9 given back, notes off ; the driver's entry 3
mu_15172:
	tst.w	MU_CARD(a5)
	beq.s	.r
	clr.w	MU_FREE(a5)
	move.w	#1,MU_OVER(a5)
	clr.l	MU_PIECE(a5)
	clr.l	MU_NEXT(a5)
	clr.w	MU_FLAGS(a5)
	lea	MU_SLOTS+1(a5),a0
	moveq	#$1f,d0
.c:	clr.b	(a0)
	lea	14(a0),a0
	dbra	d0,.c
	move.l	d3,-(sp)
	moveq	#2,d3
.l:	move.w	d3,d0
	bsr	mu_1424b
	addq.w	#1,d3
	cmp.w	#$a,d3
	blt.s	.l
	move.l	(sp)+,d3
	moveq	#1,d0
.o:	bsr	mu_off
	addq.w	#1,d0
	cmp.w	#$10,d0
	ble.s	.o
	cmp.w	#2,MU_CARD(a5)			; (the driver's entry 3 : the AdLib's silence)
	beq	ad_silence
	moveq	#2,d0
.o2:	bsr	mu_off
	addq.w	#1,d0
	cmp.w	#$a,d0
	ble.s	.o2
.r:	rts

	section	bss
mu_buf:		ds.b	MU_BUF		; MIDI bytes (ring)
mu_head:	ds.w	1		; next byte written
mu_tail:	ds.w	1		; next byte read (the ACIA's interrupt)
mu_vp:		ds.w	4		; volume, pan of the two channels of a sound effect
mu_args:	ds.w	3		; mu_13f4d : flags, volume, pan
	section	text
