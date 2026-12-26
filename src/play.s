; play.s - SCENE.PRG : a whole scene of the game played by the 68030 code (scene*.i) : picture, palette, keys, voices, effects, music.
; C:\SCENE.IN : the PC's memory where the original starts the scene (tools-py/wc/make_scene.py) ; C:\GAMEDAT : the player's files.
; Both are data of the copy : never distributed. Run : scripts/scene.sh. Escape : the end ; another key : the rest skipped.
; The picture : the PC's screen (A0000, 320 x 200 bytes) converted to true colour through the DAC, only what changed, at each poll.
; The sound : the AdLib (the DSP) ; -DSND_CARD=1 : a Roland MT-32 on the MIDI port ; -DSND_MENU : the player's choice at the start (sndmenu.i).
; -DFLIGHT_CHILD (FSCENE.PRG) : a mission's script, run by the flight (fly.s, as 0x52fc3) : its command line, seven hexadecimal words : the
; script, the wear of the player's ship (0x7405), the flight's words 467F and 4681, the card, the flight's state's address (high, low word : the
; pilots' table, W[CF98], 32 words, read before the scene and given back after it : a scene may take a pilot away) ; C:\FLYSCENE.IN (the MT-32 : FLYSCENE.INR, the
; original's memory where its gameflow starts a script : make_scene.py) given them (var 3, 8, 0Ch, 0Dh, 7D9A, the call's argument) ; the exit
; code : var 9 (the end of the flight, B0).
; -DCAMPAIGN (CAMP.PRG) : the title, the menus and the campaign (campaign.i) ; SCENE.IN : make_scene.py -1's.

	ifd	SND_MENU
PRE_VIDEO	equ	1
	endc
	ifd	CAMPAIGN		; (the installer first : campinst.i)
	ifnd	PRE_VIDEO		; (with SND_MENU too : the release's CAMP)
PRE_VIDEO	equ	1
	endc
	endc
WIN_X0		equ	0			; (the TT : the PC's whole width copied by tt_show)
WIN_W		equ	320
STACK_SIZE	equ	65536		; (the scenes' VM and engine call each other, a dozen levels deep, ~300 bytes each : 4 KB
				;  overflowed into cpu_type in the introduction played whole, 2026-12-26)
	include	"falcon.i"
	include	"ikbd.i"
	include	"scene.i"
SCL_BPP		equ	1			; (bytes : straight into the PC's windows, scenedraw.i)
SCL_LINE	equ	320
VM_QUICK	equ	1
	include	"scale.i"
SOUND		equ	1
	include	"sound.i"
	include	"music.i"
	include	"adlib.i"
	ifd	SND_MENU
	include	"sndmenu.i"
	endc
	ifd	CAMPAIGN
	include	"campinst.i"
	endc

PC_SIZE		equ	$100000
PC_LOADED	equ	$a0000
PC_SCREEN	equ	$a0000
PL_LOCALS	equ	$80			; the PC's stack given to a function (the VM's frame : 34h)
PL_BADS		equ	8			; functions not there, noted for the end's message

CALL	macro				; a function of the original, its arguments in sc_args
	move.l	#\1,d0
	moveq	#\2,d1
	bsr	sc_ext
	endm

PL_SLOTS	equ	512
PL_HASH	macro				; \1 = a function -> \2.w = its first place
	move.l	\1,\2
	lsr.l	#8,\2
	add.w	\1,\2
	and.w	#PL_SLOTS-1,\2
	endm

main:
	move.l	#pl_ex_clean,ex_clean	; (an exception : falcon.i's ex_trap)
	move.l	#pc_mem,pc_base
	ifd	FLIGHT_CHILD
	bsr	fc_args
	endc
	bsr	pl_table
	bsr	pl_load
	bne	pl_nofile
	ifd	FLIGHT_CHILD
	bsr	fc_patch
	endc
	ifd	CAMPAIGN
	lea	dac,a0
	lea	cm_dac,a1
	bsr	pl_dac_copy
	endc
	bsr	pl_prepare
	ifd	FLIGHT_CHILD
	bsr	snd_music_load		; (DATA\MUSIC.DAT : none, no sound)
	bne.s	.mu
	clr.w	snd_card
.mu:
	endc
	bsr	snd_install
	bsr	pl_programs
	bsr	install_ikbd
	bsr	ikbd_resync
	bsr	kb_flush
	ifd	CAMPAIGN
	bsr	cm_main
	else
	RL	$d130(a5),d0
	move.l	d0,clk_start
	move.l	$4ba.w,clk_t0
	move.l	sp,pl_sp
	bsr	pl_gameflow
pl_out:	move.l	pl_sp,sp
	bsr	pl_show
	ARG	0,#0
	CALL	$14e8b,1
	ARG	0,#$ffff
	CALL	$4b626,1
	endc
	bsr	snd_remove			; (the MIDI bytes left : sent through ikbd.i's handler)
	bra	pl_leave
	ifd	CAMPAIGN
; a run of the gameflow in the memory prepared (campaign.i) ; keeps all ; stopped (sc_fail) : the same way out
pl_run:	movem.l	d0-d7/a0-a6,-(sp)
	move.l	sp,pl_sp
	bsr	pl_gameflow
pl_out:	move.l	pl_sp,sp
	bsr	pl_show
	movem.l	(sp)+,d0-d7/a0-a6
	rts
	endc
; pl_prepare : the memory as the dump's : what the engine needs around it
pl_prepare:
	move.w	pl_head+2,pc_sp
	bsr	en_draw_init
	move.w	#1,pal_new
	WI	1,$a92a(a5)			; the game with expanded memory, voices, and the card's music files
	WI	1,$c9a8(a5)
	move.w	snd_card,d0			; (the card : the scenes' music files, MUSIC.Ann or MUSIC.Rnn)
	WW	d0,$a52c(a5)
	bsr	hp_high_make
	bsr	pl_trig
	rts
; The exit after an exception (falcon.i ex_out) : the sound, the keyboard given back.
pl_ex_clean:
	bsr	snd_remove
	bra	remove_ikbd
pl_leave:
	bsr	remove_ikbd
	move.l	screen,a0			; (black before the desktop)
	move.w	#SCR_SIZE/4-1,d0
.c:	clr.l	(a0)+
	dbra	d0,.c
	ifd	FLIGHT_CHILD
	lea	$cf3a(a5),a0			; (var 9 : the end of the flight)
	bsr	vm_far
	RW	$12(a0),d0
	move.w	d0,exit_code
	move.l	fc_words+14,d0			; the campaign's variables given back
	beq	.nc
	move.l	a0,a1
	move.l	d0,a0
	bsr	fc_vars
.nc:	bsr	fc_tables
	moveq	#32-1,d1			; the pilots' table given back (0x52677 ; the flight's : 68000 order)
.t:	move.w	(a0)+,d0
	ror.w	#8,d0
	move.w	d0,(a1)+
	dbra	d1,.t
	ifnd	TRACE
	rts
	endc
	endc
	bsr	pl_report
	rts

	ifd	FLIGHT_CHILD
; fc_args : the command line (basepage + 80h : its length, then the text) : hexadecimal words -> fc_words ; the card -> snd_card (3 : 1,
; the music with samples) ; words 9, 10 : the samples' bank (sampler.i)
fc_args:
	move.l	basepage,a0
	lea	$80(a0),a0
	moveq	#0,d2
	move.b	(a0)+,d2			; (its length)
	lea	fc_words,a1
	moveq	#11-1,d3
.w:	moveq	#0,d0
	moveq	#0,d4				; (digits)
.c:	subq.w	#1,d2
	bmi.s	.e
	move.b	(a0)+,d1
	cmp.b	#' ',d1
	beq.s	.e
	sub.b	#'0',d1
	cmp.b	#9,d1
	bls.s	.d
	and.b	#$df,d1				; (a-f : A-F)
	sub.b	#'A'-'0'-10,d1
.d:	lsl.w	#4,d0
	and.w	#$f,d1
	or.w	d1,d0
	addq.w	#1,d4
	bra.s	.c
.e:	tst.w	d4
	bne.s	.s
	tst.w	d2
	bpl.s	.c				; (spaces)
.s:	move.w	d0,(a1)+
	dbra	d3,.w
	move.w	fc_words+8,d0
	cmp.w	#3,d0
	bne.s	.cd
	move.w	#1,snd_samples
	moveq	#1,d0
.cd:	move.w	d0,snd_card
	move.l	fc_words+18,sm_bank
	rts
; fc_patch : the script's words into the original's memory, as 0x52fc3 does before 0x524d7 (where make_scene.py's dumps differ)
fc_patch:
	move.l	fc_words+14,d0			; the campaign's variables, but the series, the mission and the phase
	beq	.nc
	move.l	d0,a1
	lea	$cf3a(a5),a0
	bsr	vm_far
	bsr	fc_vars
	move.l	fc_words+14,a1			; the player's names (CAMP's : 60h bytes in front of its variables, as 4629) and their copies that the
	lea	-$60(a1),a1			;  texts read (9670, 9658, 9640 : 0x361f0)
	lea	$4629(a5),a0
	moveq	#$60-1,d1
.nm:	move.b	(a1)+,(a0)+
	dbra	d1,.nm
	lea	$4629(a5),a1
	lea	$9670(a5),a0
	bsr	.cpy
	lea	$4642(a5),a1
	lea	$9658(a5),a0
	bsr	.cpy
	lea	$465b(a5),a1
	lea	$9640(a5),a0
	bsr	.cpy
.nc:
	move.w	fc_words,d0			; the script
	move.b	d0,$7d9a(a5)
	WW	d0,$ff8c(a5)			; (the call's argument, its copy)
	move.b	d0,$ff9a(a5)
	lea	$cf3a(a5),a0
	bsr	vm_far
	move.w	fc_words,d0
	WW	d0,6(a0)			; var 3 : the script
	move.w	fc_words+2,d0
	WW	d0,$10(a0)			; var 8 : the wear (0x7405)
	move.w	fc_words+4,d0
	WW	d0,$18(a0)			; var 0Ch, 0Dh : 467F, 4681
	move.w	fc_words+6,d0
	WW	d0,$1a(a0)
	bsr	fc_tables			; the flight's pilots' table into the gameflow's
	moveq	#32-1,d1
.t:	move.w	(a1)+,d0
	ror.w	#8,d0
	move.w	d0,(a0)+
	dbra	d1,.t
	rts
.cpy:	moveq	#$18-1,d1
.c:	move.b	(a1)+,(a0)+
	dbeq	d1,.c
	rts
; fc_vars : a1's 769 variables -> a0's, but 2, 3 and 4. Destroys d0, d1.
fc_vars:
	move.l	(a1)+,(a0)+			; (0, 1)
	addq.l	#6,a0
	addq.l	#6,a1
	move.w	#769-5-1,d1
.c:	move.w	(a1)+,(a0)+
	dbra	d1,.c
	rts
; fc_tables -> a0 = the pilots' table of the gameflow (its globals' var 50h on, the PC's order : 0x52677 copies them into W[CF98] after
; the scene), a1 = the flight's table (its state + its W[CF98]). Destroys d0, d1.
fc_tables:
	lea	$cf3a(a5),a0
	bsr	vm_far
	lea	$a0(a0),a0
	move.l	fc_words+10,a1
	moveq	#0,d0
	move.w	$cf98(a1),d0
	add.l	d0,a1
	rts
	endc
; The channels as the music before the scene left them (A70C-A75E of the PC's memory, the original's : programs, volumes, pans, lists,
; priorities, owners), the player's own from there ; their programs, volumes and pans sent (the original's synthesiser has them : a piece may play
; a note before its own program, and the channels it owns are not reset)
pl_programs:
	movem.l	d0-d3/a0-a2,-(sp)
	move.l	snd_a5,d0
	beq	.r
	move.l	d0,a2
	SND_LOCK
	lea	$a70c(a5),a0
	lea	MU_PSENT(a2),a1
	move.w	#MU_TICKT-MU_PSENT-1,d0		; (bytes only : the tick's time and the time after, words and longs, are the player's)
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	moveq	#2,d3
.l:	moveq	#0,d1
	move.b	MU_PSENT(a2,d3.w),d1
	cmp.b	#$ff,d1
	beq.s	.n
	move.w	d3,d0
	movem.l	d3/a2/a5,-(sp)
	move.l	a2,a5
	bsr	mu_prog
	bsr	mu_scaled			; (d2 : the volume, as the original's last)
	moveq	#7,d1
	bsr	mu_ctl
	moveq	#0,d2
	move.b	MU_CHPAN(a5,d0.w),d2
	moveq	#$a,d1
	bsr	mu_ctl
	movem.l	(sp)+,d3/a2/a5
.n:	addq.w	#1,d3
	cmp.w	#9,d3
	ble.s	.l
	SND_UNLOCK
.r:	movem.l	(sp)+,d0-d3/a0-a2
	rts
pl_nofile:
	move.l	#m_nofile,exit_msg
	ifd	FLIGHT_CHILD
	move.w	#-1,exit_code
	endc
	rts

; pl_load : SCENE.IN (the MT-32 : SCENE.INR, the original run with a Roland) -> the DAC, the memory, a5, ds_seg, pc_sp. Z : done
pl_load:
	clr.w	-(sp)
	pea	name_in
	cmp.w	#1,snd_card
	bne.s	.n
	move.l	#name_inr,(sp)
.n:
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_io
	bmi	.no
	pea	pl_head
	move.l	#4+768,-(sp)
	bsr	.read
	move.l	#pc_mem,-(sp)
	move.l	#PC_LOADED,-(sp)
	bsr	.read
	move.l	d0,d3
	move.w	h_io,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	#PC_LOADED,d3
	bne	.no
	moveq	#0,d0
	move.w	pl_head,d0
	move.w	d0,ds_seg
	move.w	pl_head+2,pc_sp
	lsl.l	#4,d0
	lea	pc_mem,a5
	add.l	d0,a5
	moveq	#0,d0
	rts
.no:	moveq	#1,d0
	rts
.read:	move.l	(sp)+,a3			; (address, size) on the stack
	move.w	h_io,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	jmp	(a3)

; the trig tables of the SUPERTM.DRV in the memory (entry 0x15e9)
pl_trig:
	RW	$df16(a5),d0
	RW	$df18(a5),d1
	bsr	vm_lin
	lea	-$15e9(a0),a0
	lea	t_trig,a1
	move.l	a1,scl_trig
	moveq	#0,d0
.t:	move.b	$10(a0,d0.w),(a1)
	move.b	$6a(a0,d0.w),360(a1)
	addq.l	#1,a1
	addq.w	#1,d0
	cmp.w	#360,d0
	bne	.t
	rts

; 0x4be0d : the gameflow's file is loaded : its first scene run (it runs the others)
pl_gameflow:
	move.b	#1,$c4(a5)
	CALL	$1436f,0
	WI	1,$a316(a5)
	move.b	#$13,$93d6(a5)
	ARG	0,#$bd56
	ARG	1,#0
	CALL	$4c4ed,2
	clr.w	$cee0(a5)
	clr.b	$93db(a5)
	move.w	#$9d1a,d0
	bsr	vm_files
	lea	$26(a0),a0
	bsr	vm_far
	moveq	#0,d2
	RW	(a0),d2
	lea	$93d2(a5),a0
	bsr	vm_far
	move.l	(a0,d2.l*4),d0
	move.l	d0,d1
	ror.w	#8,d0				; (the segment)
	ARG	1,d0
	swap	d1
	ror.w	#8,d1
	ARG	0,d1
	CALL	$4c023,2
	rts

; --- the functions -----------------------------------------------------------------------------------------------
; pl_table : t_table hashed into pl_hash (function, address ; taken : the next one)
pl_table:
	lea	t_table,a0
	lea	pl_hash,a1
.l:	move.l	(a0)+,d0
	beq	.r
	PL_HASH	d0,d2
.p:	tst.l	(a1,d2.w*8)
	beq	.s
	addq.w	#1,d2
	and.w	#PL_SLOTS-1,d2
	bra	.p
.s:	move.l	d0,(a1,d2.w*8)
	move.l	(a0)+,4(a1,d2.w*8)
	bra	.l
.r:	rts
; sc_ext : d0 = the function (file offset), its arguments in sc_args (copied : its own calls use sc_args) -> d0.w = ax, d1.w = dx,
; Z as d0.w
sc_ext:	movem.l	d2-d7/a0-a6,-(sp)
	lea	-24(sp),sp
	movem.l	sc_args,d2-d7
	movem.l	d2-d7,(sp)
	sub.w	#PL_LOCALS,pc_sp
	PL_HASH	d0,d2
	lea	pl_hash,a1
.l:	move.l	(a1,d2.w*8),d3
	beq	.bad
	addq.w	#1,d2
	cmp.l	d3,d0
	beq	.f
	and.w	#PL_SLOTS-1,d2
	bra	.l
.f:	move.l	-4(a1,d2.w*8),a2
	move.l	sp,a0
	jsr	(a2)
.e:	add.w	#PL_LOCALS,pc_sp
	lea	24(sp),sp
	movem.l	(sp)+,d2-d7/a0-a6
	tst.w	d0
	rts
.bad:	bsr	pl_note
	moveq	#0,d0
	moveq	#0,d1
	bra	.e
; pl_note : d0 = a function missing : noted once
pl_note:
	lea	pl_bad,a1
	moveq	#PL_BADS-1,d1
.l:	cmp.l	(a1),d0
	beq	.r
	tst.l	(a1)
	beq	.s
	addq.l	#4,a1
	dbra	d1,.l
	rts
.s:	move.l	d0,(a1)
.r:	rts
; sc_fail : d0 = an op or a function : the scene stops
sc_fail:
	move.l	d0,pl_failed
	bra	pl_out
; 0x4b381 (a message, DS) : the original's fatal error
pl_fatal:
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a0
	move.l	a0,pl_fatal_msg
	move.l	#$4b381,d0
	bra	sc_fail
pl_zero:
	moveq	#0,d0
	moveq	#0,d1
	rts
; 0x18174, 0x18201 : the memory left : plenty
pl_memory:
	moveq	#0,d0
	moveq	#4,d1
	rts
; 0x504a : a structure copied : the windows' descriptors (op 80)
pl_struct:
	moveq	#0,d0
	move.w	(a0),d0
	moveq	#0,d1
	move.w	4(a0),d1
	lea	(a5,d0.l),a1
	lea	(a5,d1.l),a2
	moveq	#4-1,d0
.c:	move.l	(a1)+,(a2)+
	dbra	d0,.c
	rts
; 0x586d0 (value, count, far pointer)
pl_memset:
	move.w	(a0),d2
	moveq	#0,d3
	move.w	2(a0),d3
	move.w	4(a0),d0
	move.w	6(a0),d1
	bsr	vm_lin
	bra	.n
.c:	move.b	d2,(a0)+
.n:	dbra	d3,.c
	rts
; a sprite's handler, by its byte +3 (the far pointers 93DC : only the first is there)
pl_handler:
	move.l	a0,a4
	move.w	(a0),d0
	move.w	2(a0),d1
	bsr	vm_lin
	tst.b	3(a0)
	bne	.no
	move.l	a4,a0
	bra	en_mouth
.no:	move.l	#$93dc,d0
	bsr	pl_note
	bra	pl_zero
; 0x399c3
pl_399c3:
	WI	$3e8,$a86d(a5)
	WI	$20,$a86b(a5)
	WI	$3e8,$a871(a5)
	WI	$25,$a86f(a5)
	rts
; 0x4d320 (kind, far pointer to where the ip is) : its frame : bp = sp - 2
pl_vm:	moveq	#0,d0
	move.w	pc_sp,d0
	subq.w	#2,d0
	lea	(a5,d0.l),a4
	move.w	(a0),d0
	WW	d0,6(a4)
	move.w	2(a0),d0
	WW	d0,8(a4)
	move.w	4(a0),d0
	WW	d0,10(a4)
	bra	vm_run
; 0x50668 (where the end goes, the cursor : DS, far pointers) -> dx:ax = the form's type
pl_form:
	moveq	#0,d0
	move.w	(a0),d0
	lea	(a5,d0.l),a3
	move.w	2(a0),d0
	lea	(a5,d0.l),a4
	lea	pl_tmp,a1
	RL	(a4),d0
	move.l	d0,(a1)
	lea	4(a1),a2
	bsr	sl_form
	move.l	d0,d2
	beq	pl_zero
	move.l	pl_tmp,d0
	WL	d0,(a4)
	move.l	pl_tmp+4,d0
	WL	d0,(a3)
	move.l	d2,d0
	swap	d0
	ror.w	#8,d0
	move.w	d2,d1
	ror.w	#8,d1
	rts
; 0x5110f (a file in memory : far)
pl_file:
	bsr	hp_long
	bra	sl_load
; 0x1361a : a block read : the images prepared before it may be gone
pl_block:
	bsr	en_flush
	bra	hf_block

; --- the clock : 60 ticks a second from the 200 Hz timer -----------------------------------------------------------
sc_clockw:
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	bsr	pl_clock
	move.l	(sp)+,d0
	and.l	#$ffff,d0
	RW	(a5,d0.l),d0
	move.l	(sp)+,a0
	rts
pl_clock:
	move.l	$4ba.w,d0
	cmp.l	clk_raw,d0
	bne	.new
	rts
.new:	move.l	d1,-(sp)
	move.l	d0,clk_raw
	sub.l	clk_t0,d0
	mulu.l	#3,d0
	divu.l	#10,d0
	add.l	clk_start,d0
	WL	d0,$d130(a5)
	move.l	(sp)+,d1
	rts

; --- the picture ---------------------------------------------------------------------------------------------------
; the drivers' entries, the screen marked when it is drawn into
pl_fill:
	move.w	(a0),d3
	bsr	en_fill
	bra	pl_mark
pl_copy:
	ifd	TRANS_DEMO			; (the demo : only once the scene has shown its window B3F8 itself)
	cmp.l	#$b3f8ce08,(a0)
	bne	.d
	st	tr_demo_on
.d:
	endc
	move.w	2(a0),d3
	bsr	en_copy
	bra	pl_mark
; DED6 (TM.DRV : an image, not scaled) : (descriptor, x, y, collection : far, image) as DF16 at scale 100h
pl_image:
	movem.l	d0/a1,-(sp)
	lea	pl_img_args,a1
	move.l	(a0),(a1)
	move.l	4(a0),4(a1)
	move.w	8(a0),8(a1)
	move.w	10(a0),10(a1)
	clr.w	12(a1)
	move.w	#$100,14(a1)
	clr.w	16(a1)
	move.l	a1,a0
	movem.l	(sp)+,d0/a1
pl_draw:
	ifd	CAMPAIGN
	clr.w	cm_early
	endc
	move.w	(a0),d3
	bsr	en_draw
	bra	pl_mark
; the keyboard ; the campaign : the keys struck before a run's first picture dropped, as the original, which only sees those of its polls, none
; while it loads (Escape in the first script ends the run : the mission would be to fly again)
pl_keys:
	ifd	CAMPAIGN
	tst.w	cm_early
	beq	in_keys
	bra	kb_flush
	else
	bra	in_keys
	endc
pl_text:
	bsr	en_text
	move.w	d0,-(sp)
	moveq	#0,d3
	RW	$a83a(a5),d3
	RW	(a5,d3.l),d3			; (the context's window)
	bsr	pl_mark
	move.w	(sp)+,d0
	rts
pl_mark:
	movem.l	d4-d7/a1-a2,-(sp)
	move.w	d3,d0
	bsr	en_desc				; (a1 = its buffer, d5, d7 = its lines)
	move.l	a1,d3
	sub.l	#pc_mem+PC_SCREEN,d3
	bmi	.r
	cmp.l	#320*200,d3
	bhs	.r
	divu.w	#320,d3				; (a buffer lower in the screen)
	add.w	d3,d5
	add.w	d3,d7
	and.w	#$fffe,d5
	tst.w	d5
	bpl	.a
	moveq	#0,d5
.a:	cmp.w	#199,d7
	ble	.b
	move.w	#199,d7
.b:	tst.w	dirty
	bne	.j
	move.w	d5,dirty0
	move.w	d7,dirty1
	move.w	#1,dirty
	bra	.r
.j:	cmp.w	dirty0,d5
	bge	.c
	move.w	d5,dirty0
.c:	cmp.w	dirty1,d7
	ble	.r
	move.w	d7,dirty1
.r:	movem.l	(sp)+,d4-d7/a1-a2
	rts
; 0x120cd : the poll ; the screen first
pl_poll:
	move.l	a0,-(sp)
	ifd	CM_TEST
	moveq	#2,d0
	bsr	cm_test
	endc
	ifd	TRANS_DEMO
	bsr	tr_demo
	endc
	bsr	pl_show
	bsr	pl_clock
	ifd	TRACE				; $3e0 : polls, 738, the speech's bytes left, functions missing, pictures shown, lines ($3fc : transitions)
	addq.l	#1,$3e0.w
	move.w	$738(a5),$3e4.w
	move.l	sp_left,$3e8.w
	move.l	pl_bad,$3ec.w
	move.l	pl_failed,$3f0.w
	move.l	shows,$3f4.w
	move.l	says,$3f8.w
	endc
	move.l	(sp)+,a0
	move.l	$d130(a5),d0			; (the same tick, and nothing then : nothing)
	cmp.l	poll_none,d0
	beq	.none
	bsr	in_poll
	tst.w	IN_COUNT(a5)
	bne	.r
	move.l	$d130(a5),poll_none
.r:	rts
.none:	moveq	#0,d0
	rts
; sc_idle : Z = 1 : nothing can have come since the last poll. Destroys d0.
sc_idle:
	tst.w	dirty
	bne	.r
	move.l	$4ba.w,d0
	cmp.l	clk_raw,d0
	bne	.r
	move.l	$d130(a5),d0
	cmp.l	poll_none,d0
.r:	rts
pl_say:	move.l	a0,-(sp)
	bsr	pl_show
	move.l	(sp)+,a0
	addq.l	#1,says
	bra	sy_say

; pl_show : the PC's screen to the Falcon's : all of it after a change of the palette, else the pixels that changed. Keeps all.
pl_show:
	tst.w	pal_new
	bne	.go
	tst.w	dirty
	bne	.go
	rts
.go:	addq.l	#1,shows
	tst.w	machine_tt
	bne	pl_show_tt
	movem.l	d0-d4/a0-a3,-(sp)
	lea	pc_mem+PC_SCREEN,a0
	lea	shadow,a1
	move.l	screen,a2
	lea	lut,a3
	moveq	#0,d1
	moveq	#0,d2
	clr.w	dirty
	move.w	#320*200/4-1,d4
	tst.w	pal_new
	bne	.all
	move.w	dirty1,d4			; the lines drawn
	sub.w	dirty0,d4
	bmi	.e
	addq.w	#1,d4
	mulu.w	#80,d4
	subq.w	#1,d4
	move.w	dirty0,d0
	mulu.w	#320,d0
	add.l	d0,a0
	add.l	d0,a1
	add.l	d0,d0
	add.l	d0,a2
.l:	move.l	(a0)+,d0
	cmp.l	(a1)+,d0
	bne	.p
	addq.l	#8,a2
	dbra	d4,.l
	bra	.e
.p:	move.l	d0,-4(a1)
	bsr	.four
	dbra	d4,.l
	bra	.e
.all:	bsr	pl_lut
	clr.w	pal_new
.a:	move.l	(a0)+,d0
	move.l	d0,(a1)+
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),d3
	swap	d3
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),d3
	move.l	d3,(a2)+
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),d3
	swap	d3
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),d3
	move.l	d3,(a2)+
	dbra	d4,.a
.e:	cmp.w	#40,cpu_type
	blo	.r
	bsr	flush_caches
.r:	movem.l	(sp)+,d0-d4/a0-a3
	rts
.four:	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),(a2)+
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),(a2)+
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),(a2)+
	rol.l	#8,d0
	move.b	d0,d1
	move.w	(a3,d1.w*2),(a2)+
	rts
	include	"c2p_kalms.i"
; The TT (no true colour) : the lines drawn, from the first to the last 16 pixels changed in each, to 8 planes (c2p_kalms.i) in `screen`,
; shown by tt_show (its lines doubled) ; after a change of the palette, every line, then the DAC into pal_shadow (tt_vbl : at the next VBL,
; with the picture : written after tt_show's Setscreen).
pl_show_tt:
	movem.l	d0-d7/a0-a6,-(sp)
	clr.w	dirty
	moveq	#0,d0
	move.w	#199,d1
	tst.w	pal_new
	bne.s	.y
	move.w	dirty0,d0
	move.w	dirty1,d1
	cmp.w	d0,d1
	blt	.e
.y:	move.w	d0,tt_y
	move.w	d1,tt_y1
	C2P_MASKS
.line:	move.w	tt_y,d0
	mulu.w	#320,d0
	lea	pc_mem+PC_SCREEN,a0
	add.l	d0,a0
	lea	shadow,a1
	add.l	d0,a1
	move.l	screen,a2
	add.l	d0,a2
	moveq	#0,d0				; (the first group, the last + 1)
	moveq	#20,d1
	tst.w	pal_new
	bne.s	.cp
	moveq	#0,d0				; the first group changed
.f:	movem.l	(a0,d0.w),d2/d3/d7/a3		; (16 bytes)
	cmp.l	(a1,d0.w),d2
	bne.s	.f1
	cmp.l	4(a1,d0.w),d3
	bne.s	.f1
	cmp.l	8(a1,d0.w),d7
	bne.s	.f1
	cmp.l	12(a1,d0.w),a3
	bne.s	.f1
	add.w	#16,d0
	cmp.w	#320,d0
	blo.s	.f
	bra	.next				; (the line unchanged)
.f1:	move.w	#320-16,d1			; the last
.l:	movem.l	(a0,d1.w),d2/d3/d7/a3
	cmp.l	(a1,d1.w),d2
	bne.s	.l1
	cmp.l	4(a1,d1.w),d3
	bne.s	.l1
	cmp.l	8(a1,d1.w),d7
	bne.s	.l1
	cmp.l	12(a1,d1.w),a3
	bne.s	.l1
	sub.w	#16,d1
	bra.s	.l
.l1:	lsr.w	#4,d0
	lsr.w	#4,d1
	addq.w	#1,d1
.cp:	lsl.w	#4,d0				; bytes
	lsl.w	#4,d1
	add.w	d0,a0
	add.w	d0,a1
	add.w	d0,a2
	move.w	d1,d2
	sub.w	d0,d2
	lsr.w	#2,d2
	subq.w	#1,d2
	move.l	a0,a3
.s:	move.l	(a3)+,(a1)+			; (the shadow)
	dbra	d2,.s
	move.l	a2,a1
	move.l	a3,a2				; (the end)
	bsr	c2p_run
.next:	addq.w	#1,tt_y
	move.w	tt_y,d0
	cmp.w	tt_y1,d0
	ble	.line
	move.l	screen,a0
	bsr	show_screen
	tst.w	pal_new
	beq.s	.e
	clr.w	pal_new
	lea	dac,a0				; RRRRRRxx GGGGGGxx 00000000 BBBBBBxx
	lea	pal_shadow,a1
	move.w	#255,d3
.p:	moveq	#0,d0
	move.b	(a0)+,d0
	lsl.w	#8,d0
	move.b	(a0)+,d0
	lsl.l	#8,d0
	lsl.l	#8,d0
	move.b	(a0)+,d0
	lsl.l	#2,d0
	and.l	#$fcfc00fc,d0
	move.l	d0,(a1)+
	dbra	d3,.p
.e:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; pl_lut : the DAC (6 bits a component) -> the 256 words
pl_lut:	movem.l	d0-d3/a0-a1,-(sp)
	lea	dac,a0
	lea	lut,a1
	move.w	#255,d3
.l:	moveq	#0,d0
	move.b	(a0)+,d0
	lsr.w	#1,d0
	lsl.w	#6,d0
	move.b	(a0)+,d1
	and.w	#63,d1
	or.w	d1,d0
	lsl.w	#5,d0
	move.b	(a0)+,d1
	lsr.b	#1,d1
	and.w	#31,d1
	or.w	d1,d0
	move.w	d0,(a1)+
	dbra	d3,.l
	movem.l	(sp)+,d0-d3/a0-a1
	rts

; --- the palette's effects (the DAC : 6 bits ; one step of one unit a retrace of the VGA, 70 Hz, here by the time) ----------------
; pl_used (0x57d30) : d0.w = a window : used = 1 for each colour in it
pl_used:
	movem.l	d2-d7/a1-a3,-(sp)
	lea	used,a0
	moveq	#256/4-1,d1
.z:	clr.l	(a0)+
	dbra	d1,.z
	bsr	en_desc
	lea	used,a3
	moveq	#0,d2
	bra	.y1
.y:	move.w	d5,d0
	move.w	d4,d1
	bsr	en_row
	move.w	d6,d3
	sub.w	d4,d3
	bmi	.n
.x:	move.b	(a0)+,d2
	move.b	#1,(a3,d2.w)
	dbra	d3,.x
.n:	addq.w	#1,d5
.y1:	cmp.w	d7,d5
	ble	.y
	movem.l	(sp)+,d2-d7/a1-a3
	rts
; 0x400f0 (destination, source) : the source's colours all those of the destination's first pixel, the picture copied, then to their own
pl_reveal:
	move.w	(a0),d6
	move.w	2(a0),d7
	move.w	d7,d0
	bsr	pl_used
	move.w	d6,d0
	movem.l	d6-d7,-(sp)
	bsr	en_desc
	move.w	d5,d0
	move.w	d4,d1
	bsr	en_row
	moveq	#0,d0
	move.b	(a0),d0
	movem.l	(sp)+,d6-d7
	lea	dac,a0
	lea	pal_to,a1
	bsr	pl_dac_copy
	lea	dac,a0
	lea	pal_from,a1
	bsr	pl_one
	lea	pal_from,a0
	lea	dac,a1
	bsr	pl_dac_copy
	move.w	#1,pal_new
	ARG	0,d7
	ARG	1,d6
	CALL	$dee6,2
	moveq	#1,d0
	bsr	pl_fade
	moveq	#1,d0
	rts
; 0x40220 (retraces a step, colour, window) : the window's colours to this one
pl_hide:
	move.w	(a0),d6
	move.w	2(a0),d7
	move.w	4(a0),d0
	bsr	pl_used
	lea	dac,a0
	lea	pal_from,a1
	bsr	pl_dac_copy
	move.w	d7,d0
	and.w	#$ff,d0
	lea	dac,a0
	lea	pal_to,a1
	bsr	pl_one
	move.w	d6,d0
	bsr	pl_fade
	moveq	#1,d0
	rts
; 0x578e0, 0x5790f : the DAC kept, given back
pl_keep:
	lea	dac,a0
	lea	dac_kept,a1
	bra	pl_dac_copy
pl_back:
	lea	dac_kept,a0
	lea	dac,a1
	move.w	#1,pal_new
pl_dac_copy:
	move.w	#768/4-1,d1
.c:	move.l	(a0)+,(a1)+
	dbra	d1,.c
	rts
; pl_one : a0 = a palette, a1 = where, d0.w = a colour : the used colours those of it, the others as they are
pl_one:	movem.l	d2-d3/a2-a4,-(sp)
	mulu.w	#3,d0
	lea	(a0,d0.w),a2
	lea	used,a3
	move.w	#255,d3
.l:	move.l	a0,a4
	tst.b	(a3)+
	beq	.o
	move.l	a2,a4
.o:	move.b	(a4)+,(a1)+
	move.b	(a4)+,(a1)+
	move.b	(a4)+,(a1)+
	addq.l	#3,a0
	dbra	d3,.l
	movem.l	(sp)+,d2-d3/a2-a4
	rts
; pl_fade : the DAC from pal_from to pal_to, d0.w retraces a step, as many steps as the largest difference
pl_fade:
	movem.l	d2-d7/a1-a4,-(sp)
	moveq	#0,d6
	move.w	d0,d6
	moveq	#0,d7				; the steps
	lea	pal_from,a0
	lea	pal_to,a1
	move.w	#768-1,d3
.m:	moveq	#0,d0
	move.b	(a0)+,d0
	moveq	#0,d1
	move.b	(a1)+,d1
	sub.w	d1,d0
	bpl	.p
	neg.w	d0
.p:	cmp.w	d7,d0
	bls	.q
	move.w	d0,d7
.q:	dbra	d3,.m
	move.l	$4ba.w,d5
.s:	move.l	$4ba.w,d4			; the step of now : t * 70 / 200 / retraces a step
	sub.l	d5,d4
	mulu.l	#7,d4
	move.l	d6,d0
	mulu.l	#20,d0
	beq	.end
	divu.l	d0,d4
	cmp.l	d7,d4
	bhs	.end
	lea	pal_from,a0
	lea	pal_to,a1
	lea	dac,a2
	move.w	#768-1,d3
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	moveq	#0,d1
	move.b	(a1)+,d1
	sub.w	d0,d1
	beq	.k
	muls.w	d4,d1
	divs.w	d7,d1
	add.w	d1,d0
.k:	move.b	d0,(a2)+
	dbra	d3,.c
	move.w	#1,pal_new
	bsr	pl_show
	bra	.s
.end:	lea	pal_to,a0
	lea	dac,a1
	bsr	pl_dac_copy
	move.w	#1,pal_new
	bsr	pl_show
	bsr	pl_clock
	movem.l	(sp)+,d2-d7/a1-a4
	rts
; 0x4b1bb (time, kind, source, picture) : a transition (scenetrans.i : 0x47750, 0x47846 until done, 0x478cd), the picture shown
; after each step ; in VGA only (93D6 = 13h), else (or no room for its block) the picture copied
pl_change:
	movem.l	d2-d7/a1-a4,-(sp)
	move.l	a0,a3
	ifd	TRACE				; ($3fe : the calls)
	addq.w	#1,$3fe.w
	endc
	move.b	#1,$93a4(a5)
	tst.b	$93da(a5)
	bne	.r
	tst.b	$93d7(a5)
	bne	.r
	cmp.b	#$13,$93d6(a5)
	bne	.copy
	move.l	#$82,d0
	bsr	sy_malloc
	tst.l	d0
	beq	.copy
	move.w	d0,d7				; the block
	ifd	TRACE				; ($3fc : the transitions run)
	addq.w	#1,$3fc.w
	endc
	lea	tr_args,a0
	move.w	4(a3),(a0)
	move.w	6(a3),2(a0)
	move.w	2(a3),4(a0)
	move.w	(a3),6(a0)
	move.w	#1,8(a0)
	move.w	d7,10(a0)
	bsr	tr_begin
	tst.w	d0
	beq	.end
.s:	lea	tr_args+10,a0
	bsr	tr_step
	move.w	d0,d6
	bsr	.mark
	bsr	pl_show
	tst.w	d6
	beq	.s
.end:	lea	tr_args+10,a0
	bsr	tr_end
	bsr	.mark
	bsr	pl_show
	ARG	0,d7
	CALL	$508d,1
.r:	movem.l	(sp)+,d2-d7/a1-a4
	rts
.copy:	move.w	4(a3),d0
	move.w	6(a3),d1
	ARG	0,d0
	ARG	1,d1
	CALL	$dee6,2
	bra	.r
; (the circles write into the picture by themselves : all of it marked)
.mark:	cmp.w	#8,2(a3)
	blt	.m
	move.w	6(a3),d3
	bra	pl_mark
.m:	rts

	ifd	TRANS_DEMO
; tr_demo (-DTRANS_DEMO) : every 3 s of the clock, the picture (CE08) cleared, then the scene's window (B3F8) shown on it by the next
; kind of transition (0 to 9 in turn ; $3fa : the last kind) ; the first 3 s after the scene's own first copy of B3F8 (tr_demo_on)
tr_demo:
	movem.l	d0-d7/a0-a4,-(sp)
	bsr	pl_clock
	RL	$d130(a5),d0
	move.l	d0,d1
	tst.b	tr_demo_on			; (before the scene's first picture : B3F8 not drawn yet, the memory's leftovers)
	bne	.on
	move.l	d0,tr_demo_t
	bra	.r
.on:	sub.l	tr_demo_t,d1
	cmp.l	#180,d1
	blo	.r
	move.l	d0,tr_demo_t
	moveq	#0,d0				; the picture's lines cleared
	RW	$ce0e(a5),d0
	moveq	#0,d1
	RW	$ce12(a5),d1
	sub.w	d0,d1
	bmi	.r
	mulu.w	#320,d0
	lea	pc_mem+PC_SCREEN,a0
	add.l	d0,a0
.c:	moveq	#320/16-1,d2
.c1:	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	dbra	d2,.c1
	dbra	d1,.c
	move.w	#$ce08,d3
	bsr	pl_mark
	bsr	pl_show
	move.w	tr_demo_k,d0
	ifd	TRACE
	move.w	d0,$3fa.w
	endc
	lea	tr_demo_a,a0
	move.w	#40,(a0)
	move.w	d0,2(a0)
	move.w	#$b3f8,4(a0)
	move.w	#$ce08,6(a0)
	addq.w	#1,d0
	cmp.w	#10,d0
	blo	.k
	moveq	#0,d0
.k:	move.w	d0,tr_demo_k
	bsr	pl_change
.r:	movem.l	(sp)+,d0-d7/a0-a4
	rts
	endc

; --- the end's message ---------------------------------------------------------------------------------------------
pl_report:
	lea	report,a0
	tst.l	pl_failed
	beq	.b
	lea	m_failed,a1
	bsr	.str
	move.l	pl_failed,d0
	bsr	.hex
	tst.l	pl_fatal_msg
	beq	.b
	move.l	pl_fatal_msg,a1
	bsr	.str
.b:	tst.l	pl_bad
	beq	.e
	lea	m_bad,a1
	bsr	.str
	lea	pl_bad,a2
	moveq	#PL_BADS-1,d3
.l:	move.l	(a2)+,d0
	beq	.e
	bsr	.hex
	dbra	d3,.l
.e:	lea	report,a1
	cmp.l	a0,a1
	beq	.r
	move.b	#13,(a0)+
	move.b	#10,(a0)+
	clr.b	(a0)
	move.l	a1,exit_msg
.r:	rts
.str:	move.b	(a1)+,(a0)+
	bne	.str
	subq.l	#1,a0
	rts
.hex:	move.b	#' ',(a0)+
	moveq	#5-1,d2
	lsl.l	#8,d0
	lsl.l	#4,d0
.h:	rol.l	#4,d0
	move.w	d0,d1
	and.w	#15,d1
	move.b	.dig(pc,d1.w),(a0)+
	dbra	d2,.h
	rts
.dig:	dc.b	"0123456789abcdef"

; the functions ; the most asked first
t_table:
	dc.l	$120cd,pl_poll,$12330,in_find,$4c24f,en_sprite_show,$4c9ee,en_sprite_run,$df16,pl_draw,$4d320,pl_vm
	dc.l	$4c470,en_plane_show,$4c8e1,en_plane_run,$d124,pl_keys,$d13a,pl_zero,$d112,pl_zero,$d10e,pl_zero
	dc.l	$1206c,in_clear,$dee6,pl_copy,$deea,pl_fill,$4c704,en_sequence_run,$158b0,en_text_context,$4c4ed,en_text_fill
	dc.l	$4c57b,en_text_reset,$4c517,en_text_window,$4c5b1,en_text_expand,$15c76,pl_text,$4b3ea,en_image_show
	dc.l	$4b3ab,en_shown_reset,$4af91,en_voices_on,$4b4aa,en_palette_check,$4cad4,en_kind_run,$93dc,pl_handler,$50668,pl_form
	dc.l	$1168b,in_reinstall,$4b28a,in_wait_release
	dc.l	$18351,hp_alloc,$18426,hp_give,$50550,hp_free,$5081e,hp_calloc,$1361a,pl_block,$4ff76,hp_image,$5024d,hp_image_free
	dc.l	$501a5,hp_sprite_free,$4ced1,hp_block_free,$577f0,hf_size
	dc.l	$1cd9,sy_calloc,$508d,sy_nfree,$4b587,sy_kept,$4b626,sy_stop,$4b6ce,sy_line,$4bdc8,sy_empty
	dc.l	$86df,sy_read,$88c2,pl_say,$13f4d,sy_effect,$14324,sy_effect_stop,$1436f,sy_effects_off
	dc.l	$4b7fc,rr_music_load,$4b9be,rr_music_free,$4bb30,rr_music_find,$4cb1a,rr_film_start,$4cc2c,rr_film_next
	dc.l	$4cb80,rr_films_free,$4afb7,rr_text_at,$4bd44,rr_windows_ready,$4c023,rr_scene_run,$15f10,rr_window_make
	dc.l	$161d5,rr_window_end,$4d09b,rr_window_new,$4d0bb,rr_window_free,$51617,rr_tables_free,$51706,rr_kind_free
	dc.l	$519c0,rr_resources_free,$51a2c,rr_texts_free,$51a7c,rr_level_end,$4bbbc,rr_first_level,$4b161,rr_pictures_put
	dc.l	$4b135,rr_pictures_load,$4b341,rr_bytes_out,$4c0ca,rr_sprite_copy,$4c199,rr_sprite_script,$4cf5a,rr_font_free
	dc.l	$4aee4,rr_lzw_buffer,$4acf2,rr_heap_check,$4adb6,rr_memory_log
	dc.l	$14e8b,rr_music_stop,$153f0,rr_music_play,$154cc,rr_music_volume
	dc.l	$5110f,pl_file,$504a,pl_struct,$4f3a,pl_zero,$586d0,pl_memset,$399c3,pl_399c3,$18174,pl_memory,$18201,pl_memory
	dc.l	$23b6,pl_zero,$263c,pl_zero,$4ae66,pl_zero,$4d22f,pl_zero,$4d25a,pl_zero,$4b381,pl_fatal
	dc.l	$ded6,pl_image
	dc.l	$400f0,pl_reveal,$40220,pl_hide,$578e0,pl_keep,$5790f,pl_back,$4b1bb,pl_change,0

	ifd	CAMPAIGN
	include	"campaign.i"
	endc
	section	bss
bss_engine:					; (campaign.i : cleared before each run)
	section	text
	include	"sceneload.i"
	include	"scenevm.i"
	include	"sceneeng.i"
	include	"scenedraw.i"
	include	"sceneinput.i"
	include	"scenekeys.i"
	include	"sceneheap.i"
	include	"scenesay.i"
	include	"scenerare.i"
	include	"scenetrans.i"
	ifd	CAMPAIGN
	include	"opening.i"
	endc

	section	data
	ifd	FLIGHT_CHILD
name_in:	dc.b	"DATA\FLYSCENE.IN",0
name_inr:	dc.b	"DATA\FLYSCENE.INR",0
	else
	ifd	CAMPAIGN
	if	CM_CAMPAIGN>0			; (Special Operations 1, 2 : DATA\SCENE1.IN, SCENE2.IN : make_scene.py -1 with CAMPAIGN=n, the installer's)
name_in:	dc.b	"DATA\SCENE",'0'+CM_CAMPAIGN,".IN",0
name_inr:	dc.b	"DATA\SCENE",'0'+CM_CAMPAIGN,".INR",0
	else
name_in:	dc.b	"DATA\SCENE.IN",0
name_inr:	dc.b	"DATA\SCENE.INR",0
	endc
	else
name_in:	dc.b	"DATA\SCENE.IN",0
name_inr:	dc.b	"DATA\SCENE.INR",0
	endc
	endc
m_nofile:	dc.b	"DATA\SCENE.IN : not there, or too short",13,10,0
m_failed:	dc.b	"Stopped at",0
m_bad:		dc.b	13,10,"Not ported :",0
	even
	section	bss
bss_engine_end:
pc_base:	ds.l	1
fc_words:	ds.w	11			; (FLIGHT_CHILD : the command line's)
ds_seg:		ds.w	1
h_io:		ds.w	1
sc_args:	ds.w	12
sc_low:		ds.w	1
clk_start:	ds.l	1			; D130 at the start, and the 200 Hz timer then
clk_t0:		ds.l	1
pl_sp:		ds.l	1
pl_failed:	ds.l	1
pl_fatal_msg:	ds.l	1
pl_hash:	ds.l	2*PL_SLOTS
pl_bad:		ds.l	PL_BADS
clk_raw:	ds.l	1			; the timer at the last pl_clock
poll_none:	ds.l	1			; the clock at the last poll that gave nothing
pl_tmp:		ds.l	2
shows:		ds.l	1
says:		ds.l	1			; (lines said)
pl_img_args:	ds.w	9
tr_args:	ds.w	6			; (0x47750's arguments ; +10 : the block)
	ifd	TRANS_DEMO
tr_demo_t:	ds.l	1
tr_demo_k:	ds.w	1
tr_demo_on:	ds.b	1
		even
tr_demo_a:	ds.w	4
	endc
dirty0:		ds.w	1			; (its lines)
dirty1:		ds.w	1
dirty:		ds.w	1			; the PC's screen drawn into since pl_show
pal_new:	ds.w	1			; the DAC changed
pl_head:	ds.w	2
dac:		ds.b	768			; (read from the file after pl_head)
dac_kept:	ds.b	768
pal_from:	ds.b	768
pal_to:		ds.b	768
used:		ds.b	256
lut:		ds.w	256
tt_y:		ds.w	1			; (pl_show_tt : the line, the last)
tt_y1:		ds.w	1
report:		ds.b	256
t_trig:		ds.b	720
shadow:		ds.b	320*200
pc_mem:		ds.b	PC_SIZE
