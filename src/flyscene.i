; flyscene.i - a mission's script in the flight (0x52fc3(n, 1), n not 75h) : the original saves its flight, gives the gameflow's
; globals the script (var 2 = 1000, var 3 = n, var 8 the wear 0x7405, vars 0Ch / 0Dh = 467F / 4681), runs the gameflow's scene
; (0x524d7 : a scene of the whole game, full screen), then takes its flight again ; B0 = var 9 (the end of the flight). Here : the
; flight stays in memory ; the scene is SCENE.PRG's engine, run as a program of its own (FSCENE.PRG, play.s -DFLIGHT_CHILD : its
; scaler draws bytes into the PC's screen, the flight's 16-bit pixels : two configurations of scale.i), given the five words on its
; command line, its exit code var 9. The sound, the keyboard and the supervisor mode given back to the TOS around it ; its falcon.i
; gives back the flight's video. Without FSCENE.PRG (or FLYSCENE.IN, GAMEDAT) : no scene, the flight goes on.
; Left out : what the original does after the scene (0x5321c : the flight's files read again ; to compare with the bench).

; d0.w = the script ; a5 = the flight. Keeps every register.
fl_scene:
	movem.l	d0-d7/a0-a6,-(sp)
	lea	fl_cmd+1,a1			; the command line : "nnnn wwww xxxx yyyy cccc aaaa aaaa"
	bsr	fl_hex
	bsr	snd_danger			; var 8 : the wear (0x7405 : 0 under 5, 1 under 40, 2 under 70, else 3 ; the armours :
	moveq	#3,d1				;  never above their class's, nothing)
	cmp.w	#70,d0
	bge.s	.w
	moveq	#2,d1
	cmp.w	#40,d0
	bge.s	.w
	moveq	#1,d1
	cmp.w	#5,d0
	bge.s	.w
	moveq	#0,d1
.w:	move.w	d1,d0
	bsr	fl_hex
	move.b	$4680(a5),d0			; 467F, 4681 : the PC's words (not in state68's map : little-endian)
	lsl.w	#8,d0
	move.b	$467f(a5),d0
	bsr	fl_hex
	move.b	$4682(a5),d0
	lsl.w	#8,d0
	move.b	$4681(a5),d0
	bsr	fl_hex
	ifd	SOUND
	move.w	snd_card,d0
	tst.w	snd_samples			; (3 : the music with samples, sampler.i)
	beq.s	.cd
	moveq	#3,d0
.cd:
	else
	moveq	#0,d0
	endc
	bsr	fl_hex
	move.l	a5,d0				; the flight's state (the pilots' table : W[CF98], read and given back by the scene)
	swap	d0
	bsr	fl_hex
	move.l	a5,d0
	bsr	fl_hex
	ifd	CAMP_CHILD			; (the campaign's variables : the results so far, their address ; else 0)
	bsr	camp_results
	move.w	camp_vars,d0
	bsr	fl_hex
	move.w	camp_vars+2,d0
	bsr	fl_hex
	else
	moveq	#0,d0
	bsr	fl_hex
	bsr	fl_hex
	endc
	ifd	SOUND				; (the samples' bank : high, low)
	move.l	sm_bank,d0
	else
	moveq	#0,d0
	endc
	swap	d0
	bsr	fl_hex
	swap	d0
	bsr	fl_hex
	clr.b	-(a1)				; (the last space)
	move.l	a1,d0
	sub.l	#fl_cmd+1,d0
	move.b	d0,fl_cmd
	ifd	SOUND
	bsr	snd_remove
	endc
	bsr	remove_ikbd
	move.l	old_ssp,-(sp)			; user mode (Pexec from the supervisor's mode : not every TOS), on this stack, its
	move.w	#$20,-(sp)			;  arguments included (the user's pointer still where falcon.i's Super(0) left it :
	move.l	sp,a0				;  above this frame)
	move.l	a0,usp
	trap	#1
	addq.l	#6,sp
	clr.l	-(sp)				; Pexec(0, FSCENE.PRG, the line, the environment)
	pea	fl_cmd
	pea	fl_name
	clr.w	-(sp)
	move.w	#$4b,-(sp)
	trap	#1
	lea	16(sp),sp
	move.l	d0,d7
	clr.l	-(sp)				; the supervisor again
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	d0,old_ssp
	dc.w	$a00a				; (its falcon.i showed the mouse : hidden)
	move.l	d7,fl_result
	bsr	install_ikbd
	bsr	ikbd_resync
	ifd	SOUND
	bsr	snd_install
	endc
	move.l	a5,a0
	bsr	snd_forget
	move.l	slot_front,a0			; the whole image drawn again (its view : none)
	move.w	#-1,(a0)
	move.l	slot_back,a0
	move.w	#-1,(a0)
	bsr	clock50				; (the time of the scene : no steps due for it)
	move.l	d0,clock_last
	ifd	EVENT_TEST			; ($3f8 : Pexec's result, $3fc : the pilots' table's word 11)
	move.l	d7,$3f8.w
	moveq	#0,d0
	move.w	$cf98(a5),d0
	move.w	22(a5,d0.l),$3fc.w
	endc
	cmp.l	#EX_CODE,d7			; (FSCENE met an exception : the flight leaves too, falcon.i)
	beq	ex_leave
	tst.l	d7
	bmi.s	.f				; (no such program, or no file for it : nothing)
	move.w	d7,$b0(a5)			; B0 = var 9
	bne.s	.f
	bsr	fl_reload
.f:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; The flight taken again (0x52fc3 after the scene, B0 = 0 ; 0x3a3c1, 0x3ab66, 0x3a24d, 0x31cac, 0x5a69 : the files read again, far pointers :
; here the flight stayed in memory) : 0x52ef0 : the objects of types 1, 5, 6, 8, 11 removed (but 641E = 2Ch : its image's file read again,
; and 3Dh) ; the wingman removed if the pilots' table (W[CF98], the scene may change it) no longer has his pilot ; 0B24 = FF ; 0x483ce(0, 0).
fl_reload:
	moveq	#0,d7
.o:	move.w	O_TYPE(a5,d7.w*2),d0
	subq.w	#1,d0
	cmp.w	#10,d0
	bhi.s	.n
	move.w	#%10010110001,d1		; (types - 1 : 0, 4, 5, 7, 10)
	btst	d0,d1
	beq.s	.n
	move.w	O_W641E(a5,d7.w*2),d0
	cmp.w	#$2c,d0
	beq.s	.n
	cmp.w	#$3d,d0
	beq.s	.n
	move.w	d7,d0
	bsr	w_remove
.n:	addq.w	#1,d7
	cmp.w	#70,d7
	blo.s	.o
	move.w	$468b(a5),d0			; (the wingman ; -1 none : nothing, the original's remove(-1) left out)
	bmi.s	.w
	moveq	#0,d1
	move.b	$6e8c(a5,d0.w),d1
	add.w	d1,d1
	add.w	$cf98(a5),d1			; (a near pointer : unsigned)
	tst.w	(a5,d1.l)
	bne.s	.w
	bsr	w_remove
.w:	st	$b24(a5)
	moveq	#0,d0
	bra	ap_view
; d0.w -> 4 hexadecimal digits and a space at (a1)+
fl_hex:
	moveq	#4-1,d2
.d:	rol.w	#4,d0
	moveq	#$f,d1
	and.w	d0,d1
	move.b	.h(pc,d1.w),(a1)+
	dbra	d2,.d
	move.b	#' ',(a1)+
	rts
.h:	dc.b	"0123456789ABCDEF"

	section	data
fl_name:	dc.b	"FSCENE.PRG",0
	even
	section	bss
fl_cmd:		ds.b	56			; (length, text, 0 : 7 words, 9 with the campaign's)
fl_result:	ds.l	1			; (Pexec's, the last one : a check)
	section	text
