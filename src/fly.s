; fly.s - free flight of Wing Commander II on the Falcon : the original's flight loop (loop.i, flight.i, controls.i, checked
; to the bit) and its display in 16-bit true colour, from the start of the first mission of the campaign : guns, missiles, hits,
; explosions, AI of the ships. Its music and sound effects (sound.i,
; an AdLib played by the DSP), its radio (radio.i). Contains data of the player's copy (fly.bin,
; tools-py/make_fly.py) : never distributed.
; Keys : arrows (stick), "," "." or Insert Delete (roll), Shift (full stick), + - (speed), Backspace (stop), Tab (afterburner),
; Space (guns), Return (missile), G (next gun), W (next missile ; both on the weapons screen of the cockpit),
; F1 front, F2 left, F3 right, F4 rear, F5 chase (again : slow), F6 the wing, F7 the target, F9 the next ship (views.i),
; T (target screen, then next target), L (target kept), N (navigation screen, then next
; point), P (pause : "GAME PAUSED", a key goes on ; Ctrl+P : no box), Ctrl+I, Ctrl+K (cheats : invulnerable, the target destroyed), Esc (desktop) ; joystick or joypad : stick, button (A) : guns, B : missile.
; -DCAMP_CHILD : a mission of the campaign (flycamp.i, tools-py/make_missions.py) : Esc : left, F10 : as if carried out.
; Logic : 15 steps/s (the original's : 4 ticks of 60 Hz), timed by clock50 ; each step computes what the drawing reads
; (image_step) ; one image drawn after the steps due, as many as the machine can.
; Variants : -DNO_SOUND=1 : silent ; -DRENDT=1 : states of C:\RENDT.IN drawn, the pixels in C:\RENDT.OUT (scripts/render_test.sh) ; -DBENCH=1 : times
; of the stages, in ms, on the console (scripts/bench.sh FLYB.PRG) ; -DFIGHT=1 (FIGHT.PRG) : from the first fight of
; the campaign (flyf.bin) : three Sartha against the player and his wingman ; -DLOCKF=1 (LOCK.PRG) : from the first fight of the
; fifth series (flyl.bin), four Drakhri, in a ship with guided missiles, the weapons screen and the lead sight.

WIN_X0		equ	0
WIN_W		equ	320
	ifd	SCREEN8
MACH_TARGETS	equ	4		; the TT (tt8.i)
	else
MACH_TARGETS	equ	12		; Falcon and TT (tt565.i : the images to 8 planes)
	endc
STACK_SIZE	equ	32768		; (chains of explosions : weapons.i)
DEATH		equ	1		; (the player's death : death.i)
	ifd	SCREEN8			; (-DSCREEN8 : the TT's program, one byte a pixel, the palette's indexes : 8 planes by tt8.i)
PX		equ	1
	else
PX		equ	2		; bytes a pixel (RGB565)
	endc
SCR_SIZE	equ	320*200*PX
LINE		equ	320*PX
	include	"px.i"
	ifnd	RENDT			; (a mission's scripts : scenes, FSCENE.PRG ; flyscene.i)
	ifnd	BENCH
FLY_SCENES	equ	1
	endc
	endc
	ifd	SND_MENU		; (-DSND_MENU : the sound chosen at the start, sndmenu.i ; -DSND_CARD=1 : the MT-32 without it, its timbres not sent)
PRE_VIDEO	equ	1
	endc
NAV_MAP		equ	1		; (instr.i : the navigation map)
	include	"falcon.i"
	include	"ikbd.i"
	ifd	LOCKF
FIGHT		equ	1
	include	"flyl.i"
	else
	ifd	JUMPF
	include	"flyj.i"
	else
	ifd	FIGHT
	include	"flyf.i"
	else
	include	"fly.i"
	endc
	endc
	endc
SCL_BPP		equ	PX
SCL_LINE	equ	LINE
	include	"scale.i"
	ifnd	RENDT
	ifnd	NO_SOUND
SOUND		equ	1
	endc
	endc
	ifd	SOUND
	include	"sound.i"
	include	"music.i"
	include	"adlib.i"
	ifd	SND_MENU
	include	"sndmenu.i"
	endc
	endc
FLIGHT_SOUNDS	equ	1
	include	"flight.i"
	include	"controls.i"
	include	"loop.i"
	include	"sounds.i"
	include	"weapons.i"
	include	"ai.i"
	include	"lock.i"
	include	"instr.i"
	include	"radio.i"
	include	"vidcom.i"
	include	"jumps.i"
	include	"autopilot.i"
	include	"views.i"
	include	"death.i"
	include	"eject.i"
	include	"mission.i"
	include	"fields.i"
; (in object_image, in_image : d0.w a set ; -DSET_CHECK : a set the mission was not given read, its number at $3f0, a count at $3f2)
SET_CHECK	macro
	ifd	SET_CHECK
	ifd	CAMP_CHILD
	move.l	a0,-(sp)
	lea	camp_empty,a0
	sub.l	pp_base,a0
	cmp.l	([pp_tab+P_SETS],d0.w*4),a0
	bne.s	.sck\@
	move.w	d0,$3f0.w
	addq.w	#1,$3f2.w
.sck\@:	move.l	(sp)+,a0
	endc
	endc
	endm

	ifd	FLY_SCENES
	include	"flyscene.i"
	endc
	ifd	CAMP_CHILD
	include	"flycamp.i"
	endc

DEAD_STEPS	equ	45
MAX_STEPS	equ	4		; steps caught up at most per image
	ifd	RENDT			; (the pixels against the original's : every image drawn as the original, scripts/render_test.sh)
	ifnd	BARE
BARE		equ	0
	endc
	endc
CLOCK_STEP	equ	200		; clock_rest's units a step : 15 steps a second (CLOCK_RATE a tick of 50 Hz)
CLOCK_RATE	equ	60
	ifnd	RATE_SLACK
RATE_SLACK	equ	15		; a bare Falcon : the flight 15 % slower (Wing Commander 030's -DRATE_SLACK=15, its owner's choice)
	endc
VW_LINES	equ	0		; (P_VIEWS, per view)
VW_X		equ	2
VW_Y		equ	4
VW_TOP		equ	6		; first line of the windows (the view from outside : 24)
VW_COCKPIT	equ	8
VW_TILES	equ	12
VW_WINDOWS	equ	16
VW_ORIG		equ	20		; 6 words : the original's B16 to B20 (loop_cockpit)
VW_SIZE		equ	32

	include	"tiles.i"
	include	"instr_draw.i"
	include	"radio_draw.i"
	include	"navmap.i"
	include	"navdraw.i"
	ifd	CAMP_CHILD
	include	"gamedat.i"
	include	"mstart.i"
	endc

main:
	move.l	#fl_ex_clean,ex_clean	; (an exception : falcon.i's ex_trap)
	move.l	#fl_box_seen,w_box_seen	; (0x42f60 : the box of an object against the view, weapons.i)
	ifd	MEM_START		; (tests : the memory free as the flight starts, before its own : with MEM_LEFT)
	bsr	mem_left
	endc
	move.l	a6,screen_front
	move.l	#SCR_SIZE,d0
	move.l	vga_margin,d1
	ifd	SCREEN8			; (the TT : both screens in any memory, copied by tt8.i)
	bsr	alloc_margin_tt
	bne.s	.mem0
	move.l	#msg_memory,exit_msg
	rts
.mem0:	move.l	d0,screen_front
	move.l	#SCR_SIZE,d0
	moveq	#0,d1
	bsr	alloc_margin_tt
	else
	bsr	alloc_margin
	endc
	bne.s	.mem
	move.l	#msg_memory,exit_msg
	rts
.mem:	move.l	d0,screen_back
	ifd	CAMP_CHILD
	bsr	camp_args		; (the command line : flycamp.i)
	bsr	camp_load
	bne.s	.load
	move.l	#msg_nofile,exit_msg
	move.w	#-1,exit_code		; (CAMP.PRG : no flight for this mission)
	rts
.load:
	endc
	ifnd	CAMP_CHILD
	lea	payload,a0
	endc
	bsr	pp_init
	bne.s	.data
.nodata:
	move.l	#msg_data,exit_msg
	move.w	#-1,exit_code
	rts
.data:
	ifd	SCREEN8
	bsr	tt8_init		; (the TT : the palette, the planes)
	else
	bsr	tt565_init		; (a TT : the images to 8 planes)
	endc
	bne.s	.ttok
	move.l	#msg_memory,exit_msg
	rts
.ttok:
	ifd	CAMP_CHILD
	cmp.w	#1,w_campaign		; (Special Operations 1 : SO1.EXE's segment, MODULE.001 : BASE1, START1)
	bne.s	.c2
	move.l	pp_tab+P_BASE1,pp_tab+P_BASE
	move.l	pp_tab+P_START1,pp_tab+P_START
.c2:	cmp.w	#2,w_campaign		; (Special Operations 2 : BASE2, START2)
	bne.s	.c0
	move.l	pp_tab+P_BASE2,pp_tab+P_BASE
	move.l	pp_tab+P_START2,pp_tab+P_START
.c0:	lea	camp_state,a5		; (WC2.EXE's segment first : the factors' tree, flight_factors_ready ; then the start, camp_mstart)
	move.l	pp_tab+P_BASE,a0
	move.l	a5,a1
	move.w	#$10000/4-1,d0
.base:	move.l	(a0)+,(a1)+
	dbra	d0,.base
	else
	move.l	pp_tab+P_STATE,a5
	endc
	cmp.w	#60,cpu_type
	slo	flight_fast
	clr.w	fl_bare			; a bare Falcon (Wing Commander 030's choices, docs/decisions.md 2026-12-26) : not a TT, not
	ifd	BARE			;  accelerated (machine_full) ; -DBARE=1 / 0 : forced (tests)
	move.w	#BARE,fl_bare
	else
	tst.w	machine_tt
	bne.s	.full
	bsr	machine_full
	bne.s	.full
	move.w	#1,fl_bare
.full:
	endc
	move.w	#CLOCK_RATE,clock_rate
	tst.w	fl_bare
	beq.s	.rate
	move.w	#CLOCK_RATE*(100-RATE_SLACK)/100,clock_rate
.rate:
	move.l	#fl_pad_vbl,cmd_poll	; (the joypad sampled at each VBL while the flight reads it : read_keys)
	bsr	flight_factors_ready
	move.l	pp_tab+P_TRIG,scl_trig
	move.l	pp_tab+P_PAL16,scl_palette
	move.l	pp_tab+P_FLAMES,flames_data
	move.l	pp_base,rd_base
	move.l	pp_tab+P_MISSION,ms_data
	st	loop_cheats		; (Ctrl+I, Ctrl+K : loop.i)
	move.l	pp_tab+P_SO2VIEWS,so2_views
	move.l	pp_tab+P_RADIO,rd_table
	ifd	CAMP_CHILD
	ifnd	MSTART_TEST
	bsr	camp_mstart		; (the mission's start, made here : mstart.i ; its tables)
	bsr	camp_cockpit		; (its cockpit : DATA\CPITnn.DAT ; the mission's pieces : flycamp.i)
	bne.s	.cpit
	move.l	#msg_nofile,exit_msg
	move.w	#-1,exit_code
	rts
.cpit:
	endc
	ifnd	MSTART_TEST
	bsr	gd_speech		; (the speech of the pilots here, from their COMMUNIC.Snn : gamedat.i)
	endc
	ifd	MEM_LEFT		; (tests : the memory left once all is loaded, on the TOS console : any, then ST-RAM)
	bsr	mem_left
	endc
	endc
	ifnd	SOUND
	clr.w	RD_SPEECH(a5)		; (no sound : the radio's texts)
	endc
	move.l	pp_tab+P_POINTS,a0
	lea	in_points,a1
	moveq	#4-1,d0
.pt:	move.l	(a0)+,(a1)+
	dbra	d0,.pt
	ifd	MSTART_TEST		; (scripts/mstart68_test.sh)
	bra	ms_test
	endc
	ifd	RENDT
	bra	render_test
	endc
	ifd	MAPT
	bra	nm_test
	endc
	ifd	BENCH
	bra	measures
	endc
	ifd	SOUND
	ifd	CAMP_CHILD
	bsr	snd_music_load		; (DATA\MUSIC.DAT : none, no sound)
	bne.s	.mu
	clr.w	snd_card
.mu:
	endc
	bsr	snd_install
	endc
	bsr	snd_forget
	lea	state_start,a0
	move.l	a5,a1
	bsr	copy_state
	ifd	CAMP_CHILD
	bsr	camp_start
	endc
	ifd	LAND_DEMO		; (the home targeted and locked, the player near it, a kill : land_keys asks the landing)
	bsr	land_setup
	endc
	ifd	IN_AREA			; (the player in the area of asteroids of the second navigation point)
	lea	$72c5(a5),a0
	lea	O_POS(a5),a1
	bsr	copy_vec
	endc
	ifd	BENCH_FIELD		; (SHOW_FIELD : the same in the flight, to see them)
	bsr	field_test
	endc
	bsr	install_ikbd
	bsr	ikbd_resync
	btst	#2,pp_flags+1		; (the state at the top of the original's loop, 0x7343 : its first step before any image ;
	bne.s	.top			;  the bench's states are after one : their image first)
	bsr	image_step		; first image
	bsr	rd_tick
	bsr	lock_step
	bsr	instr_logic
.top:	bsr	sight_target
	bsr	draw_show
	bsr	clock50
	move.l	d0,clock_last
	clr.w	clock_rest
.loop:
	ifd	EX_TEST			; (tests : an illegal instruction at step EX_TEST : falcon.i's exit after an exception)
	addq.w	#1,ex_test_n
	cmp.w	#EX_TEST,ex_test_n
	bne.s	.nex
	illegal
.nex:
	endc
	ifd	CAMP_CHILD
	move.w	#15,exit_code
	tst.b	keys+$44
	beq.s	.nf10
	tst.w	$b0(a5)
	bne.s	.nf10
	bsr	camp_skip
.nf10:
	ifd	CAMP_AUTO			; (tests : F10 after so many steps)
	addq.w	#1,camp_auto
	cmp.w	#CAMP_AUTO,camp_auto
	bne.s	.nauto
	bsr	camp_skip
	ifd	CAMP_CODE			; (tests : another end : B0)
	move.w	#CAMP_CODE,$b0(a5)
	endc
.nauto:
	endc
	endc
	tst.b	keys+KEY_ESC
	bne	.end
	bsr	clock50			; steps due : 3 for 10 ticks of 50 Hz
	move.l	d0,d1
	sub.l	clock_last,d1
	beq	.wait
	move.l	d0,clock_last
	cmp.l	#20,d1
	bls.s	.a
	moveq	#20,d1
.a:	mulu.w	clock_rate,d1		; (a step : CLOCK_STEP ; 3 for 10 ticks, 15 % fewer on a bare Falcon)
	add.w	d1,clock_rest
	moveq	#0,d7
.step:	cmp.w	#CLOCK_STEP,clock_rest
	blt	.over
	sub.w	#CLOCK_STEP,clock_rest
	cmp.w	#MAX_STEPS,d7
	bge.s	.step			; (too late : steps lost)
	addq.w	#1,d7
	move.w	d7,-(sp)
	tst.w	G_PAUSE(a5)		; the player is dead : 3 s, then the flight from its start
	ifd	CAMP_CHILD
	beq.s	.cc
	addq.l	#2,sp			; (the campaign : the flight over at once, as the original leaves its loop : ejected, landed)
	bsr	camp_end
	bra	.end
.cc:
	endc
	bne.s	.count
	tst.w	$b0(a5)			; landed (B0 : the original leaves its flight loop, for the landing's scene, not here) :
	beq.s	.alive			; the logic stops, 3 s, then the flight from its start
.count:	addq.w	#1,dead
	cmp.w	#DEAD_STEPS,dead
	blo.s	.held
	clr.w	dead
	ifd	CAMP_CHILD
	addq.l	#2,sp
	bsr	camp_end
	bra	.end
	endc
	move.l	a5,a0
	bsr	snd_forget
	lea	state_start,a1
	bsr	copy_state
	clr.l	lt_last			; (the lights : as the cockpit starts)
	clr.l	lt_last+4
	bra.s	.alive
.held:	tst.w	$b0(a5)
	beq.s	.alive
	ifd	LAND_DEMO
	bsr	land_keys
	endc
	move.w	(sp)+,d7
	bra	.step
.alive:	bsr	read_keys
	ifd	FLASH_DEMO		; (-DFLASH_DEMO=n : the red flash of a hit every n steps, as 0x2734's)
	addq.w	#1,fd_steps
	cmp.w	#FLASH_DEMO,fd_steps
	blo.s	.nfd
	clr.w	fd_steps
	move.w	#$30,G_FLASH(a5)
.nfd:
	endc
	ifd	EVENT_TEST		; (-DEVENT_TEST=n : a real event of a later mission, 1 n 0 (mission 7's : 1 72h 0), put in the
	tst.w	event_put		;  first event of sector EVENT_SECTOR (default 1, the first navigation point) : the sector
	bne.s	.nev			;  entered, its script 40 steps later, by mission.i's own paths ; with AUTO_DEMO : flown there)
	st	event_put
	ifnd	EVENT_SECTOR
EVENT_SECTOR	equ	1
	endc
	move.b	#1,SECTORS+101*EVENT_SECTOR+$37(a5)
	move.b	#EVENT_TEST,SECTORS+101*EVENT_SECTOR+$38(a5)
	clr.b	SECTORS+101*EVENT_SECTOR+$39(a5)
.nev:
	endc
	ifd	SCENE_TEST		; (-DSCENE_TEST=n : the script n asked at the 40th step, as a sector's event would)
	addq.w	#1,scene_steps
	cmp.w	#40,scene_steps
	bne.s	.nst
	move.w	#SCENE_TEST,d0
	bsr	ms_script
.nst:
	endc
	ifd	LAND_DEMO
	bsr	land_keys
	endc
	ifd	JUMPF
	ifnd	RENDT
	bsr	jump_keys
	endc
	endc
	ifd	AUTO_DEMO
	bsr	auto_keys
	endc
	ifd	HOME_DEMO
	bsr	home_keys
	endc
	bsr	keyboard_step
	tst.w	$7d52(a5)		; (a jump going on : no keys, the player's AI flies him, 0x736d)
	bne.s	.nokeys
	bsr	keys_step
	bsr	instr_keys
	tst.b	loop_pause
	beq.s	.nokeys
	bsr	fl_pause
.nokeys:
	ifd	MAP_DEMO		; (-DMAP_DEMO=n : the navigation map at the step n, as N twice)
	addq.w	#1,nm_demo_steps
	cmp.w	#MAP_DEMO,nm_demo_steps
	bne.s	.nmd
	bsr	nm_map
.nmd:
	endc
	ifd	LAUNCH_TRACE		; (-DLAUNCH_TRACE=n : $3e0 the count of carrier n (CFAA), $3e2 its period (CFBE), $3e4 the types
	move.w	$cfaa+2*LAUNCH_TRACE(a5),$3e0.w	;  of the ships 0 to 9, $3f8 their sides as bits)
	move.w	$cfbe(a5),$3e2.w
	moveq	#0,d0
	moveq	#0,d1
.ltr:	move.b	O_TYPE+1(a5,d0.w*2),$3e4(d0.w)
	tst.w	O_SIDE(a5,d0.w*2)
	beq.s	.ltr1
	bset	d0,d1
.ltr1:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.ltr
	move.w	d1,$3f8.w
	move.w	G_STEPS(a5),$3fa.w
	endc
	ifd	CHEAT_DEMO		; (-DCHEAT_DEMO=n : Ctrl+I at the step n, Ctrl+K (the target : ship 1 if none) 30 steps later ;
	addq.w	#1,cheat_steps		;  $3e0 : C0, then the target, its state, the steps)
	move.w	SHIFTS(a5),-(sp)
	move.w	#EJ_CTRL,SHIFTS(a5)
	cmp.w	#CHEAT_DEMO,cheat_steps
	bne.s	.chk
	bsr	cheat_invulnerable
.chk:	cmp.w	#CHEAT_DEMO+30,cheat_steps
	bne.s	.chx
	tst.b	O_TARGET(a5)
	bgt.s	.cht
	move.b	#1,O_TARGET(a5)
.cht:	move.b	O_TARGET(a5),d0
	ext.w	d0
	move.w	d0,$3e8.w
	move.w	O_TYPE(a5,d0.w*2),$3ea.w
	move.w	O_SIDE(a5,d0.w*2),$3ec.w
	move.w	O_STATE(a5,d0.w*2),$3ee.w
	bsr	cheat_kill
	move.b	O_TARGET(a5),d0
	ext.w	d0
	move.w	O_STATE(a5,d0.w*2),$3f0.w
.chx:	move.w	(sp)+,SHIFTS(a5)
	move.w	G_MORTAL(a5),$3e0.w
	move.b	O_TARGET(a5),d0
	ext.w	d0
	move.w	d0,$3e2.w
	bmi.s	.chs
	move.w	O_STATE(a5,d0.w*2),$3e4.w
.chs:	move.w	cheat_steps,$3e6.w
	endc
	ifd	EJECT_DEMO		; (-DEJECT_DEMO=n : ship 3 brought 300 ahead of the player, its pilot able to eject, destroyed at the step n)
	addq.w	#1,eject_steps
	cmp.w	#EJECT_DEMO,eject_steps
	bne.s	.ned
	move.b	#1,$7170+3(a5)
	lea	O_POS(a5),a0
	lea	O_POS+12*3(a5),a1
	lea	O_FRONT(a5),a2
	lea	O_RIGHT(a5),a3
	moveq	#3-1,d1
.edp:	move.l	(a2)+,d0
	muls.l	#300,d0
	move.l	(a3)+,d2
	muls.l	#EJECT_SIDE,d2
	add.l	d2,d0
	add.l	(a0)+,d0
	move.l	d0,(a1)+
	dbra	d1,.edp
	clr.l	O_SETPOINT(a5)		; (the player stopped : the pod stays in sight)
	lea	O_SPEED(a5),a0
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)
	moveq	#3,d0
	moveq	#-1,d1
	bsr	w_destroy
.ned:	move.w	O_TYPE+2*3(a5),$3e0.w	; ($3e0 : ship 3's type, class, image, place on the screen, 9182)
	move.b	O_CLASS+3(a5),$3e2.w
	move.w	$46dc+2*3(a5),$3e4.w
	move.w	$4768+2*3(a5),$3e6.w
	move.w	$9182(a5),$3e8.w
	move.w	O_SCALE+2*3(a5),$3ea.w
	move.w	O_SCREEN_Y+2*3(a5),$3ec.w
	move.l	O_POINTER+4*3(a5),$3f0.w
	move.w	O_SIZE+2*3(a5),$3f4.w
	endc
	ifd	DEATH_DEMO		; (-DDEATH_DEMO=n : the player dead at the step n, as the bench's test_death ; $3e0 : the pictures)
	addq.w	#1,death_steps
	cmp.w	#DEATH_DEMO,death_steps
	bne.s	.ndd
	move.w	#4,G_PAUSE(a5)
	move.w	#1,$cc9e(a5)
	addq.l	#2,sp
	bra	.died2
.ndd:
	endc
	bsr	logic_step
	ifnd	RENDT
	cmp.w	#4,G_PAUSE(a5)		; (the player dead : the original leaves its loop at once, 0x7343, for his death, 0x37fe0)
	beq	.died
	endc
	bsr	image_step
	bsr	rd_tick			; (0x9a6a : the line's time)
	bsr	lock_step
	bsr	sight_target
	bsr	instr_logic
	move.w	(sp)+,d7
	bra	.step
.over:	tst.w	d7
	beq.s	.wait
	bsr	draw_show
	bra	.loop
	ifnd	RENDT
.died:	addq.l	#2,sp
.died2:	bsr	kb_flush
	bsr	de_death
	ifd	CAMP_CHILD
	bsr	camp_end
	bra	.end
	endc
	move.l	a5,a0			; (alone : the flight from its start)
	bsr	snd_forget
	lea	state_start,a1
	bsr	copy_state
	clr.l	lt_last			; (the lights : as the cockpit starts)
	clr.l	lt_last+4
	bsr	clock50
	move.l	d0,clock_last
	clr.w	clock_rest
	bra	.loop
	endc
.wait:	bsr	vsync
	bra	.loop
.end:
	ifd	SOUND
	bsr	snd_remove
	endc
	bra	remove_ikbd
; The exit after an exception (falcon.i ex_out) : the sound, the keyboard given back.
	ifd	EX_TEST
	section	bss
ex_test_n:	ds.w	1
	section	text
	endc
fl_ex_clean:
	ifd	SOUND
	bsr	snd_remove
	endc
	bra	remove_ikbd

	ifd	JUMPF
	ifnd	RENDT
; Each step : J held at the 40th ; $3e0 : the steps, $3e2 : going, $3e4 : its steps, $3e6 : the sector, $3e8 : the view, $3ea : 7012,
; $3ec : the player's type, $3ee : the text said (8A8A), $3f0 : the system, $3f2 : 7D50, $3f4 : the player's fuel (long).
jump_keys:
	addq.w	#1,$3e0.w
	cmp.w	#40,$3e0.w
	bne.s	.t
	st	loop_held+$24
.t:	move.w	J_GOING(a5),$3e2.w
	move.w	J_STEPS(a5),$3e4.w
	move.w	J_SECTOR(a5),$3e6.w
	move.w	G_VIEW(a5),$3e8.w
	move.w	J_JUMP(a5),$3ea.w
	move.w	O_TYPE(a5),$3ec.w
	move.w	$8a8a(a5),$3ee.w
	move.w	J_SYSTEM(a5),$3f0.w
	move.w	$7d50(a5),$3f2.w
	move.l	O_FUEL(a5),$3f4.w
	rts
	endc
	endc

	ifd	HOME_DEMO
; (a test : the mission flown to its end by the autopilot, the player invulnerable, ap_check's enemies ignored : A pressed every
; 100 steps from the 40th ; $3e0 : the steps, $3e2 : the point aimed at, $3e4 : the sector, $3e6 : the autopilot going)
home_keys:
	clr.w	G_MORTAL(a5)
	moveq	#1,d0			; (every enemy ship among the first 10 destroyed, as Ctrl+K)
.k:	cmp.w	#12,O_TYPE(a5,d0.w*2)
	blt.s	.kn
	cmp.w	#9,O_STATE(a5,d0.w*2)
	beq.s	.kn
	move.w	O_SIDE(a5,d0.w*2),d1
	cmp.w	O_SIDE(a5),d1
	beq.s	.kn
	movem.l	d0/d2-d7/a0-a4,-(sp)
	clr.w	O_SKILL(a5,d0.w*2)
	moveq	#0,d1
	bsr	w_destroy
	movem.l	(sp)+,d0/d2-d7/a0-a4
.kn:	addq.w	#1,d0
	cmp.w	#10,d0
	blo.s	.k
	addq.w	#1,$3e0.w
	cmp.w	#300,$3e0.w		; (step 300 : the point aimed at, HOME_POINT, default the last one)
	bne.s	.hp
	ifd	HOME_POINT
	move.b	#HOME_POINT,G_POINT(a5)
	else
	move.b	$44e1(a5),d0
	subq.b	#1,d0
	move.b	d0,G_POINT(a5)
	endc
	moveq	#0,d0			; (the autopilot's choice : that point too)
	move.b	$44e2(a5),d0
	move.b	G_POINT(a5),$44e3(a5,d0.w)
	bsr	point_aimed		; (the player put 20000 before it, along x)
	ifnd	HOME_DX
HOME_DX	equ	20000
HOME_DZ	equ	0
	endc
	move.l	(a4)+,d0
	add.l	#HOME_DX<<8,d0
	move.l	d0,O_POS(a5)
	move.l	(a4)+,O_POS+4(a5)
	move.l	(a4)+,d0
	add.l	#HOME_DZ<<8,d0
	move.l	d0,O_POS+8(a5)
.hp:	move.w	$3e0.w,d0
	ext.l	d0
	divu.w	#100,d0
	swap	d0
	cmp.w	#40,d0
	bne.s	.r
	st	loop_held+$1e
	bra.s	.t
.r:	cmp.w	#43,d0
	bne.s	.t
	sf	loop_held+$1e
.t:	move.b	G_POINT(a5),d0
	ext.w	d0
	move.w	d0,$3e2.w
	move.w	$441c(a5),$3e4.w
	move.w	AP_GOING(a5),$3e6.w
	move.l	a5,$3fc.w
	rts
	endc

	ifd	AUTO_DEMO
; Each step : A held at the 40th ; $3e0 : the steps, $3e2 : the autopilot going (79A0), $3e4 : the view, $3e6 : AE, $3e8 : the
; distance to the point aimed at, $3ea : the sector, $3ec : the autopilot's images, $3ee : the text said (B21A).
auto_keys:
	addq.w	#1,$3e0.w
	cmp.w	#40,$3e0.w
	bne.s	.t
	st	loop_held+$1e
.t:	move.w	AP_GOING(a5),$3e2.w
	move.w	G_VIEW(a5),$3e4.w
	move.w	AP_MODE(a5),$3e6.w
	bsr	point_aimed
	move.l	a4,a0
	moveq	#0,d0
	bsr	w_way_to
	move.w	d0,$3e8.w
	move.w	$441c(a5),$3ea.w
	move.w	$b21a(a5),$3ee.w
	rts
	endc

	ifd	LAND_DEMO
; The ship of the home pilot (VC_HOME) : targeted, locked ; the player 300 from its edge ; a kill (landing granted).
land_setup:
	moveq	#1,d7
.j:	move.w	O_PILOT(a5,d7.w*2),d0
	cmp.w	VC_HOME(a5),d0
	bne.s	.n
	cmp.w	#12,O_TYPE(a5,d7.w*2)
	bge.s	.f
.n:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.j
	rts
.f:	move.b	d7,I_TARGET(a5)
	move.w	#1,I_LOCKED(a5)
	move.b	#1,$cc88(a5)
	SVEC	O_POS,d7,a0
	lea	O_POS(a5),a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,d0
	move.w	O_RADIUS(a5,d7.w*2),d1
	add.w	#300,d1
	ext.l	d1
	lsl.l	#8,d1
	add.l	d1,d0
	move.l	d0,(a1)+
	clr.l	O_SETPOINT(a5)		; (stopped : the gap stays)
	lea	O_SPEED(a5),a1
	clr.l	(a1)+
	clr.l	(a1)+
	clr.l	(a1)+
	rts
; Each step : every 20 steps, a key for one step : C (screen 1 not in mode 4), else the option of value 3 (state 1 : the home), 9
; (state 2 : "Request Landing").
land_keys:
	tst.w	$b0(a5)			; ($3e0 : the step of the landing, $3e2 : the landings ; $3e4 : the step of the reply on the line)
	beq.s	.l
	tst.w	$3e0.w
	bne.s	.l
	move.w	land_t,$3e0.w
	addq.w	#1,$3e2.w
.l:	tst.w	RD_LINE(a5)
	beq.s	.r
	tst.w	$3e4.w
	bne.s	.r
	move.w	land_t,$3e4.w
.r:	move.b	VC_CLEARED(a5),$3e6.w	; ($3e6 : cleared, $3e8 : BE, $3ea : the gap to the home, $3ec : the speed, $3ee : its
	move.w	$be(a5),$3e8.w		; maximum, $3f0 : the state, $3f2 : the home, $3f4 : the line's queue)
	move.b	I_TARGET(a5),d1
	ext.w	d1
	moveq	#0,d0
	movem.l	d1-d7/a0-a4,-(sp)
	bsr	a_gap_of
	movem.l	(sp)+,d1-d7/a0-a4
	move.w	d0,$3ea.w
	movem.l	d1-d7/a0-a4,-(sp)
	moveq	#0,d0
	bsr	a_speed
	movem.l	(sp)+,d1-d7/a0-a4
	move.w	d0,$3ec.w
	move.b	I_INK(a5),$3ee.w		; ($3ee : the ink, $3ef : the count of options)
	move.b	VC_COUNT+1(a5),$3ef.w
	move.w	O_STATE(a5),$3f0.w
	move.w	d1,$3f2.w
	move.w	$6e96(a5),$3f4.w
	move.b	RD_SLOT_N+1(a5),$3f6.w	; ($3f6 : the modes' top of screen 1, $3f8 : its mode, $3fa : the mode drawn, $3fc : the
	moveq	#1,d0			; state of the menu, $3fd : the recipient, $3fe : the damage of the VID-COM)
	bsr	rd_slot
	move.w	d0,$3f8.w
	move.w	RD_SHOWN+2(a5),$3fa.w
	move.b	VC_STATE(a5),$3fc.w
	move.b	VC_TO(a5),$3fd.w
	move.b	DAMAGE+4(a5),$3fe.w
	addq.w	#1,land_t
	move.w	land_t,d0
	ext.l	d0
	divu.w	#20,d0
	swap	d0
	tst.w	d0
	bne.s	.f
	lea	loop_held,a1
	moveq	#1,d0
	bsr	rd_slot
	cmp.w	#VC_COMMS,d0
	beq.s	.o
	st	$2e(a1)
	rts
.o:	moveq	#3,d1
	cmp.b	#2,VC_STATE(a5)
	bne.s	.v
	moveq	#9,d1
.v:	moveq	#0,d0
.k:	cmp.w	VC_COUNT(a5),d0
	bge.s	.f
	cmp.b	VC_VALUES(a5,d0.w),d1
	beq.s	.p
	addq.w	#1,d0
	bra.s	.k
.p:	st	2(a1,d0.w)		; (1 : PC code 2)
.f:	rts
land_t:	dc.w	0
	endc

; a1 -> a0 : a state (64 KB).
copy_state:
	move.w	#$10000/16-1,d0
.c:
	rept	4
	move.l	(a1)+,(a0)+
	endr
	dbra	d0,.c
	rts

; Cockpit asked by change_view : draw_image compares the view of each screen ; the window of the view (0x1018d : B16 to B20,
; width, height, half of each, left, top : the projection's width) from P_VIEWS. Destroys d0, a0, a1.
loop_cockpit:
	bsr.s	view_record
	mulu.w	#VW_SIZE,d0
	move.l	pp_tab+P_VIEWS,a0
	lea	VW_ORIG(a0),a0
	add.l	d0,a0
	lea	G_WIDTH(a5),a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0),(a1)
	rts

; -> d0.w = the record of P_VIEWS of the view : 0-3 the cockpit's, 4 from outside (320 x 128 at line 24), 5 the wing's (view 15 with the
; cockpit's picture 6 : the whole screen, 0x1018d(5)).
view_record:
	move.w	G_VIEW(a5),d0
	cmp.w	#4,d0
	blo.s	.r
	cmp.w	#15,d0
	bne.s	.4
	cmp.b	#5,$b24(a5)		; (the wing's : its cockpit's picture, 0x2b6c0 : 6 with enough memory, else 4)
	bne.s	.4
	moveq	#5,d0
	rts
.4:	moveq	#4,d0
.r:	rts

; Keys held (ST codes), joystick, joypad -> loop_held (PC codes), the original's shifts.
read_keys:
	lea	keys+1,a0		; the main block has the PC's codes
	lea	loop_held+1,a1
	moveq	#$53-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	lea	loop_held,a1
	lea	keys,a0
	sf	$1d(a1)			; (Ctrl, Shift, Alt, Caps Lock : no events)
	sf	$2a(a1)
	sf	$36(a1)
	sf	$38(a1)
	sf	$3a(a1)
	lea	pad_keys_pc(pc),a2	; numeric pad
.p:	moveq	#0,d0
	move.b	(a2)+,d0
	beq.s	.j
	moveq	#0,d1
	move.b	(a2)+,d1
	move.b	(a0,d0.w),d0
	or.b	d0,(a1,d1.w)
	bra.s	.p
.j:	bsr	fl_pad			; joystick and joypad : keys held (Wing Commander 030's : inputs.i ent_pad)
.j6:	moveq	#0,d0
	tst.b	$2a(a0)
	beq.s	.s1
	moveq	#$60,d0
.s1:	tst.b	$36(a0)
	beq.s	.s2
	or.w	#$a0,d0
.s2:	tst.b	$1d(a0)			; Ctrl : 2800h, Alt : 300h (the original's keyboard driver, seen in the bench ; Ctrl+E : eject.i)
	beq.s	.s3
	or.w	#$2800,d0
.s3:	tst.b	$38(a0)
	beq.s	.s4
	or.w	#$300,d0
.s4:	move.w	d0,SHIFTS(a5)
	move.b	$1d(a0),d0
	or.b	$38(a0),d0
	move.b	d0,loop_alt
	rts
; Port A's joypad and port 1's joystick -> keys held in loop_held (a1, PC codes ; those of the main block are the
; ST's), as Wing Commander 030 (inputs.i ent_pad) : directions = arrows (up : the nose goes down), A = Space (guns),
; B = Return (missile), C = Tab (afterburner), Option = N (the navigation map), Pause = P, keypad 0-9 = 0-9 (the
; VID-COM's menu), * = keypad - (slower), # = keypad + (faster) ; the joystick : arrows, fire = Space. What the VBLs
; saw since the previous step added (fl_pad_vbl) : a direction or a button missed at the step's read is not lost.
; Keeps a1.
fl_pad:
	movem.l	d0-d2/a0/a2,-(sp)
	bsr	ikbd_check		; (joy1 asked again after an overrun)
	bsr	read_pad
	bsr	fl_joy
	move.w	sr,-(sp)
	or.w	#$0700,sr
	move.b	fp_pad,d0
	or.b	d0,pad
	move.b	fp_buttons,d0
	or.b	d0,pad_buttons
	move.w	fp_keys,d0
	or.w	d0,pad_keys
	clr.b	fp_pad
	clr.b	fp_buttons
	clr.w	fp_keys
	move.w	#CMD_LIFE,cmd_life	; (the VBLs go on sampling while the flight reads)
	move.w	(sp)+,sr
	lea	.map(pc),a2
	moveq	#0,d2			; (index .w)
	move.b	pad,d0			; directions
	moveq	#4-1,d1
.d:	move.b	(a2)+,d2
	lsr.b	#1,d0
	bcc.s	.d1
	st	(a1,d2.w)
.d1:	dbra	d1,.d
	move.b	pad_buttons,d0		; A, B, C, Option, Pause
	moveq	#5-1,d1
.b:	move.b	(a2)+,d2
	lsr.b	#1,d0
	bcc.s	.b1
	st	(a1,d2.w)
.b1:	dbra	d1,.b
	move.w	pad_keys,d0		; keypad : 0-9, *, #
	moveq	#12-1,d1
.k:	move.b	(a2)+,d2
	lsr.w	#1,d0
	bcc.s	.k1
	st	(a1,d2.w)
.k1:	dbra	d1,.k
	ifd	PAD_SIM			; (memtrace : steps with # held, the set speed)
	tst.b	$4e(a1)
	beq.s	.ps
	addq.w	#1,$3e8.w
.ps:	tst.b	$4a(a1)
	beq.s	.ps2
	addq.w	#1,$3ea.w
.ps2:	tst.w	pad_keys
	beq.s	.ps3
	addq.w	#1,$3f0.w
.ps3:	move.l	O_SETPOINT(a5),$3ec.w
	endc
	movem.l	(sp)+,d0-d2/a0/a2
	rts
.map:	dc.b	$48,$50,$4b,$4d		; up, down, left, right
	dc.b	$39,$1c,$0f,$31,$19	; A Space, B Return, C Tab, Option N, Pause P
	dc.b	$0b,$02,$03,$04,$05,$06,$07,$08,$09,$0a,$4a,$4e	; 0-9, * keypad -, # keypad +
	even

; cmd_poll (ikbd.i cmd_vbl, at each VBL while the flight reads) : the joypad and the joystick accumulated until the
; next step (fl_pad). -> d0.b = 0 (nothing for cmd_accum).
fl_pad_vbl:
	bsr	read_pad
	bsr	fl_joy
	move.b	pad,d0
	or.b	d0,fp_pad
	move.b	pad_buttons,d0
	or.b	d0,fp_buttons
	move.w	pad_keys,d0
	or.w	d0,fp_keys
	moveq	#0,d0
	rts

; The joystick of port 1 (joy1 : IKBD packets) added to the joypad's state : directions to pad, fire to A. Modifies d0.
fl_joy:
	ifd	PAD_SIM
	ifnd	PSIM_T
PSIM_T	equ	950
	endc
	ifnd	PSIM_KEY
PSIM_KEY	equ	3
	endc
	endc
	ifd	PAD_SIM			; (test PADS : the joypad simulated by clock50 ticks : 600-609 Pause, 700-709 A, 800-899 C,
	movem.l	d0-d1,-(sp)		;  950-999 #, 1100-1109 Option)
	bsr	clock50
	moveq	#0,d1
	cmp.l	#600,d0
	blo.s	.s
	moveq	#1<<PAD_PAUSE,d1
	cmp.l	#610,d0
	blo.s	.s
	moveq	#0,d1
	cmp.l	#700,d0
	blo.s	.s
	moveq	#1<<PAD_A,d1
	cmp.l	#710,d0
	blo.s	.s
	moveq	#0,d1
	cmp.l	#800,d0
	blo.s	.s
	moveq	#1<<PAD_C,d1
	cmp.l	#900,d0
	blo.s	.s
	moveq	#0,d1
	cmp.l	#PSIM_T,d0
	blo.s	.s
	cmp.l	#PSIM_T+50,d0
	bhs.s	.o
	bset	#PSIM_KEY,pad_keys		; (# : bit 11 of the word pad_keys, its high byte's bit 3)
	bra.s	.s
.o:	cmp.l	#1100,d0
	blo.s	.s
	cmp.l	#1110,d0
	bhs.s	.s
	moveq	#1<<PAD_OPTION,d1
.s:	or.b	d1,pad_buttons
	addq.w	#1,$3e0.w		; (memtrace : calls, the last tick, the buttons)
	move.l	d0,$3e2.w
	move.b	pad_buttons,$3e6.w
	movem.l	(sp)+,d0-d1
	endc
	move.b	joy1,d0
	bpl.s	.d
	bset	#PAD_A,pad_buttons
.d:	and.b	#$0f,d0
	or.b	d0,pad
	rts

; d0 = 0 (Z) if nothing of the joypad nor the joystick is pressed (directions, buttons, keypad).
fl_pad_any:
	bsr	ikbd_check
	bsr	read_pad
	bsr	fl_joy
	moveq	#0,d0
	move.b	pad,d0
	or.b	pad_buttons,d0
	or.w	pad_keys,d0
	rts

pad_keys_pc:
	dc.b	$66,$37, $67,$47, $68,$48, $69,$49, $6a,$4b, $6b,$4c, $6c,$4d, $6d,$4f, $6e,$50, $6f,$51, $70,$52, $71,$53, 0
	even

; Draws the state in the hidden screen, shows it.
; Each image of the autopilot's view from outside (autopilot.i) : drawn, shown, 15 a second.
ap_image:
	ifd	AUTO_DEMO
	addq.w	#1,$3ec.w
	endc
	bsr	draw_show
; Paced : 15 images a second.
pace15:
.w:	bsr	clock50
	move.l	d0,d1
	sub.l	clock_last,d1
	beq.s	.v
	move.l	d0,clock_last
	cmp.l	#20,d1
	bls.s	.a
	moveq	#20,d1
.a:	mulu.w	#CLOCK_RATE,d1
	add.w	d1,clock_rest
.v:	cmp.w	#CLOCK_STEP,clock_rest
	bge.s	.ok
	bsr	vsync
	bra.s	.w
.ok:	sub.w	#CLOCK_STEP,clock_rest
	cmp.w	#CLOCK_STEP,clock_rest
	ble.s	.r
	move.w	#CLOCK_STEP,clock_rest
.r:	rts

; The player's death (death.i) : an image of the view from outside, as the autopilot's ; a key pressed : de_abort.
de_image:
	bsr	ap_image
	bra	de_keys

; d0.w = picture k of the pilot burning (P_PILOT, make_fly.pilot_data : the rear cockpit, then k's box ; the 8th : on white), drawn
; in true colour, shown, paced as the images ; the screens' records made void (the view drawn whole afterwards). Keeps every register.
de_pilot:
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	d0,d7
	move.l	screen_back,a1
	move.l	pp_tab+P_PAL16,a2
	move.l	pp_tab+P_PILOT,a3
	moveq	#0,d0
	cmp.w	#7,d7
	beq.s	.white
	move.l	pp_base,a0
	add.l	(a3),a0
	move.w	#320*200/4-1,d1
.b:	rept	4
	move.b	(a0)+,d0
	PXC	a2,d0,(a1)+
	endr
	dbra	d1,.b
	bra.s	.box
.white:	move.w	15*2(a2),d0
	ifeq	PX-1
	move.b	d0,d2
	lsl.w	#8,d0
	move.b	d2,d0
	endc
	move.w	d0,d2
	swap	d0
	move.w	d2,d0
	move.w	#320*200*PX/4-1,d1
.wf:	move.l	d0,(a1)+
	dbra	d1,.wf
.box:	move.l	pp_base,a0
	add.l	4(a3,d7.w*4),a0
	movem.w	(a0)+,d2-d5		; x, y, width, height
	move.l	screen_back,a1
	mulu.w	#LINE,d3
	add.l	d3,a1
	ifeq	PX-2
	add.w	d2,d2
	endc
	add.w	d2,a1
	move.w	#LINE,d6
	sub.w	d4,d6
	ifeq	PX-2
	sub.w	d4,d6
	endc
	moveq	#0,d0
	subq.w	#1,d5
.y:	move.w	d4,d1
	subq.w	#1,d1
.x:	move.b	(a0)+,d0
	PXC	a2,d0,(a1)+
	dbra	d1,.x
	add.w	d6,a1
	dbra	d5,.y
	move.l	slot_back,a0		; (the next image of the view : drawn whole)
	move.w	#-1,(a0)
	move.l	slot_front,a0
	move.w	#-1,(a0)
	bsr	de_flip
	bsr	pace15
	bsr	de_keys
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; The hidden screen shown, the screens swapped.
de_flip:
	move.l	screen_back,a0
	bsr	fl_show
	bsr	vsync
	move.l	screen_front,d0
	move.l	screen_back,screen_front
	move.l	d0,screen_back
	move.l	slot_front,d0
	move.l	slot_back,slot_front
	move.l	d0,slot_back
	rts

; The pause (P : loop.i ; model tools-py/wc/pause.py) : loop_pause 1 : "GAME PAUSED" in a box over the shown image (0x37944 : lines 40
; to 60, x from 159 - w / 2 to 161 + w / 2, w the text's width in P_VFONT ; filled in 8A84, framed in 8A86, the text in 8A83 centred from
; line 46), 2 (Ctrl+P) : no box ; then until a key or a click (0x7cfa) ; the image as it was. The clock taken again : no steps owed.
PS_Y0		equ	40
PS_Y1		equ	60
fl_pause:
	movem.l	d0-d7/a0-a4/a6,-(sp)
	move.l	target,-(sp)
	move.l	in_clip,-(sp)
	move.l	in_clip+4,-(sp)
	bsr	in_whole
	move.l	screen_front,target
	cmp.b	#1,loop_pause
	bne	.wait
	move.l	pp_tab+P_VFONT,a3	; the text's width
	lea	ps_text(pc),a0
	moveq	#0,d1
.wd:	moveq	#0,d0
	move.b	(a0)+,d0
	beq.s	.wde
	moveq	#0,d2
	move.b	2(a3,d0.w),d2
	add.w	d2,d1
	bra.s	.wd
.wde:	move.w	d1,ps_w
	lsr.w	#1,d1
	move.w	#159,d0
	sub.w	d1,d0
	move.w	d0,ps_x0
	add.w	#161,d1
	move.w	d1,ps_x1
	moveq	#0,d7			; the image under it kept
	bsr	ps_keep
	move.b	$8a84(a5),d0		; filled, framed
	bsr	in_colour
	move.w	d0,d4
	movem.w	ps_x0,d0/d2
	moveq	#PS_Y0,d1
	moveq	#PS_Y1,d3
	bsr	in_rect
	move.b	$8a86(a5),d0
	bsr	in_colour
	move.w	d0,d4
	movem.w	ps_x0,d0/d2
	moveq	#PS_Y0,d1
	moveq	#PS_Y0,d3
	bsr	in_rect
	movem.w	ps_x0,d0/d2
	moveq	#PS_Y1,d1
	moveq	#PS_Y1,d3
	bsr	in_rect
	move.w	ps_x0,d0
	move.w	d0,d2
	moveq	#PS_Y0,d1
	moveq	#PS_Y1,d3
	bsr	in_rect
	move.w	ps_x1,d0
	move.w	d0,d2
	moveq	#PS_Y0,d1
	moveq	#PS_Y1,d3
	bsr	in_rect
	move.w	ps_x1,d0		; the text centred (0x15626 mode 2) : x0 + (room - w + 1) / 2
	sub.w	ps_x0,d0
	addq.w	#1,d0
	move.w	ps_w,d1
	cmp.w	d0,d1
	bgt.s	.nc
	sub.w	d1,d0
	addq.w	#1,d0
	asr.w	#1,d0
	bra.s	.cx
.nc:	moveq	#0,d0
.cx:	add.w	ps_x0,d0
	move.w	d0,ps_x
	move.b	$8a83(a5),d0
	bsr	in_colour
	move.w	d0,ps_ink
	move.b	$8a84(a5),d0
	bsr	in_colour
	move.w	d0,ps_paper
	move.l	pp_tab+P_VFONT,a3
	lea	ps_text(pc),a6
.ch:	moveq	#0,d0
	move.b	(a6)+,d0
	beq.s	.che
	moveq	#0,d5
	move.b	2(a3,d0.w),d5		; width
	move.w	2+256(a3,d0.w*2),d1	; the glyph's offset
	lea	(a3,d1.w),a0
	move.l	target,a1
	add.l	#(PS_Y0+6)*LINE,a1
	move.w	ps_x,d1
	lea	(a1,d1.w*PX),a1
	move.w	(a3),d3			; height
	subq.w	#1,d3
	bmi.s	.cn
.gy:	move.l	a1,a2
	move.w	d5,d2
	subq.w	#1,d2
	bmi.s	.gn
.gx:	move.b	(a0)+,d1
	beq.s	.g0
	cmp.b	#1,d1
	bne.s	.g2
	PXW	ps_ink+2-PX,(a2)+	; (8 bits : the word's low byte)
	bra.s	.gc
.g2:	PXW	ps_paper+2-PX,(a2)+
	bra.s	.gc
.g0:	addq.l	#PX,a2
.gc:	dbra	d2,.gx
.gn:	lea	LINE(a1),a1
	dbra	d3,.gy
.cn:	add.w	d5,ps_x
	bra.s	.ch
.che:	move.l	screen_front,a0
	bsr	fl_show
	bsr	vsync
.wait:	bsr	kb_flush		; until a key or a click (0x7cfa), or a button of the joypad (after its Pause released : WC1's)
	move.b	mouse_buttons,d6
	moveq	#0,d5			; (the joypad seen at rest)
.w:	bsr	vsync
	bsr	fl_pad_any
	beq.s	.w0
	tst.w	d5
	bne.s	.go
	bra.s	.w1
.w0:	moveq	#1,d5
.w1:	bsr	kb_take
	tst.w	d0
	bmi.s	.m
	btst	#7,d0
	beq.s	.go
	bra.s	.w
.m:	move.b	mouse_buttons,d0
	move.b	d0,d1
	not.b	d6
	and.b	d6,d1			; (a button newly down)
	move.b	d0,d6
	and.b	#3,d1
	beq.s	.w
.go:	cmp.b	#1,loop_pause
	bne.s	.e
	moveq	#1,d7			; the image again
	bsr	ps_keep
	move.l	screen_front,a0
	bsr	fl_show
	bsr	vsync
.e:	bsr	vsync			; (the joypad released : its Pause, held, would pause again)
	bsr	fl_pad_any
	bne.s	.e
	move.w	sr,-(sp)
	or.w	#$0700,sr
	clr.b	fp_pad			; (nothing of the pause for the next step)
	clr.b	fp_buttons
	clr.w	fp_keys
	move.w	(sp)+,sr
	bsr	kb_flush
	sf	loop_pause
	bsr	clock50			; (no steps owed for the pause)
	move.l	d0,clock_last
	clr.w	clock_rest
	move.l	(sp)+,in_clip+4
	move.l	(sp)+,in_clip
	move.l	(sp)+,target
	movem.l	(sp)+,d0-d7/a0-a4/a6
	rts

; The box's place in target : d7 = 0 into ps_buf, 1 back.
ps_keep:
	move.l	target,a1
	add.l	#PS_Y0*LINE,a1
	move.w	ps_x0,d0
	lea	(a1,d0.w*PX),a1
	move.w	ps_x1,d2
	sub.w	d0,d2
	addq.w	#1,d2
	mulu.w	#PX,d2
	subq.w	#1,d2
	lea	ps_buf,a3
	moveq	#PS_Y1-PS_Y0,d3
.y:	move.l	a1,a0
	move.w	d2,d0
	tst.w	d7
	bne.s	.p
.s:	move.b	(a0)+,(a3)+
	dbra	d0,.s
	bra.s	.n
.p:	move.b	(a3)+,(a0)+
	dbra	d0,.p
.n:	lea	LINE(a1),a1
	dbra	d3,.y
	rts

ps_text:	dc.b	"GAME PAUSED",0
	even

; A key pressed (not one held before the death : kb_flush at its start) -> de_abort.
de_keys:
	movem.l	d0/a0,-(sp)
.k:	bsr	kb_take
	tst.w	d0
	bmi.s	.r
	btst	#7,d0
	bne.s	.k
	move.w	#1,de_abort
.r:	movem.l	(sp)+,d0/a0
	rts

; The screen faded out (0x40220(1, 8A82, B3C6) : each colour's components towards black, one step a retrace ; here 8 steps of 8
; (6 bits), 2 VBLs at least each) : the shown screen through de_dim into the hidden one, shown. Keeps every register.
DE_FADES	equ	8
de_fade:
	ifd	SCREEN8
	bra	tt8_fade
	else
	tst.w	machine_tt
	bne	tt565_fade
	endc
	movem.l	d0-d7/a0-a4,-(sp)
	lea	de_dim,a2
	tst.w	de_dim_made
	bne.s	.go
	st	de_dim_made
	moveq	#0,d0			; (d0 : the colour ; R 5 bits - 4, G 6 bits - 8, B 5 bits - 4, at least 0)
.t:	move.w	d0,d1
	and.w	#$f800,d1
	sub.w	#4<<11,d1
	bcc.s	.t1
	moveq	#0,d1
.t1:	move.w	d0,d2
	and.w	#$07e0,d2
	sub.w	#8<<5,d2
	bcc.s	.t2
	moveq	#0,d2
.t2:	move.w	d0,d3
	and.w	#$001f,d3
	subq.w	#4,d3
	bcc.s	.t3
	moveq	#0,d3
.t3:	or.w	d2,d1
	or.w	d3,d1
	move.w	d1,(a2)+
	addq.w	#1,d0
	bne.s	.t
	lea	de_dim,a2
.go:	moveq	#DE_FADES-1,d7
.s:	move.l	screen_front,a0
	move.l	screen_back,a1
	moveq	#0,d0
	move.w	#320*200/4-1,d1
.p:	rept	4
	move.w	(a0)+,d0
	move.w	(a2,d0.l*2),(a1)+
	endr
	dbra	d1,.p
	bsr	vsync
	bsr	de_flip
	dbra	d7,.s
	move.l	slot_back,a0
	move.w	#-1,(a0)
	move.l	slot_front,a0
	move.w	#-1,(a0)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

draw_show:
	move.l	screen_back,a0
	move.l	slot_back,a1
	bsr	draw_image
	move.l	screen_back,a0
	bsr	fl_show
	bsr	vsync
	move.l	screen_front,d0
	move.l	screen_back,screen_front
	move.l	d0,screen_back
	move.l	slot_front,d0
	move.l	slot_back,slot_front
	move.l	d0,slot_back
	rts

; a0 = screen, a1 = its record (tiles.i) : the whole image (sky, objects, cockpit), only what has changed on that screen.
draw_image:
	move.l	a0,target
	move.l	a0,scl_target
	move.l	a1,slot
	move.w	G_VIEW(a5),d0
	bsr	view_record		; (from outside : 4, the window of the original's mode 4, 0x1018d : 320 x 128 at line 24, black
					;  around it ; 15, the wing's : 5, the whole screen)
	move.w	d0,d1
	mulu.w	#VW_SIZE,d1
	move.l	pp_tab+P_VIEWS,a4
	add.l	d1,a4
	move.l	a4,view
	cmp.w	(a1),d0
	beq.s	.same
	move.w	d0,(a1)+
	moveq	#(SL_SIZE-2)/2-1,d0	; everything to draw
.z:	clr.w	(a1)+
	dbra	d0,.z
	move.l	slot,a1
	st	SL_NEW(a1)		; (windows : all of them)
	bsr	cockpit_whole
.same:	lea	scl_clip,a0		; (the window's rectangle)
	move.w	VW_ORIG+8(a4),d0
	move.w	d0,(a0)+
	move.w	VW_TOP(a4),(a0)+
	add.w	VW_ORIG(a4),d0
	subq.w	#1,d0
	move.w	d0,(a0)+
	move.w	VW_LINES(a4),(a0)
	subq.w	#1,(a0)
	move.l	scl_clip,in_clip
	move.l	scl_clip+4,in_clip+4
	bsr	sky
	lea	tl_drawn,a0
	moveq	#TL_ROWS-1,d0
.t:	clr.l	(a0)+
	dbra	d0,.t
	ifne	PX-1
	bsr	fl_frame		; (a bare Falcon : the red frame of a hit, tiles.i)
	endc
	bsr	draw_objects
	bsr	sight_draw
	bsr	rd_prepare		; (the message line : its tiles, before the cockpit's)
	bsr	cockpit_tiles
	bsr	rd_draw
	bra	instr_draw

; The whole cockpit, below the windows included.
cockpit_whole:
	move.l	target,a1
	move.l	pp_base,a0
	add.l	VW_COCKPIT(a4),a0
	move.l	pp_tab+P_PAL16,a2
	move.w	#320*200/4-1,d7
	moveq	#0,d0
	moveq	#0,d1
.c:
	rept	2
	move.b	(a0)+,d0
	move.b	(a0)+,d1
	PXC	a2,d0,(a1)+
	PXC	a2,d1,(a1)+
	endr
	dbra	d7,.c
	rts

; Objects from the farthest to the nearest (0x10302) : types 2 and 4 as they are, the others turned and scaled.
draw_objects:
	bsr	draw_order
	lea	loop_list,a3
.o:	move.w	(a3)+,d4
	bmi	.f
	bne.s	.o0
	tst.w	J_GOING(a5)		; (the player jumping out : not drawn, 0x7031)
	beq.s	.o0
	cmp.w	#1,J_JUMP(a5)
	beq.s	.o
.o0:	bsr	object_image
	beq.s	.o
	cmp.w	#2,d5			; scenery : its size, not turned : drawn without the scaler
	beq.s	.small
	cmp.w	#4,d5
	beq.s	.small
	movem.l	a3/a5,-(sp)
	bsr	scl_draw
	movem.l	(sp)+,a3/a5
	tst.w	scl_nboite
	beq.s	.o
	movem.w	scl_box,d0-d3
	bsr	tl_mark
	bra.s	.o
.small:	move.l	a3,-(sp)
	movem.w	scl_x,d2-d3
	bsr	sight_picture
	move.l	(sp)+,a3
	bra.s	.o
.f:	rts

; w_seen's box (0x42f60, weapons.i) : d0.w = object (projected) -> d0.w = 1 : its image's box (in_box, as SUPERTM's DF1E) inside
; the clip of BD34 (BD38 : x0, y0, x1, y1), else 0 ; no image here : 1 (projected). Keeps every other register.
fl_box_seen:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	scl_clip,-(sp)
	move.l	scl_clip+4,-(sp)
	move.w	d0,d4
	bsr	object_image
	beq.s	.yes
	move.l	$bd38(a5),scl_clip
	move.l	$bd3c(a5),scl_clip+4
	bsr	in_box
	beq.s	.out
.yes:	moveq	#1,d0
	bra.s	.f
.out:	moveq	#0,d0
.f:	move.l	(sp)+,scl_clip+4
	move.l	(sp)+,scl_clip
	movem.l	(sp)+,d1-d7/a0-a6
	rts

; Object d4.w -> a0 = its image, scl_x, scl_y, scl_s, scl_angle, scl_flags ; Z = 1 : no image. Destroys d0, d1, d5, a1, a4.
object_image:
	moveq	#0,d0
	move.w	O_TYPE(a5,d4.w*2),d5
	cmp.w	#2,d5
	beq	.sc
	cmp.w	#4,d5
	beq	.sc
	cmp.w	#3,d5
	beq.s	.pl
	cmp.w	#7,d5
	bne.s	.cl
	moveq	#INS_FLAME,d0		; engine flame
	move.w	O_IMAGE(a5,d4.w*2),d1
	bra	.im
.pl:	move.b	([pp_tab+P_OBJECTS],d4.w),d0	; planet
	move.w	O_IMAGE(a5,d4.w*2),d1
	cmp.w	$441a(a5),d4		; cross of the navigation point : the object that loop.i found free
	bne	.se
	moveq	#INS_CROSS,d0
	bra	.se
.cl:	move.b	O_CLASS(a5,d4.w),d0
	cmp.w	#6,d5			; debris without images in memory (wreck of some ships) : nothing
	bne.s	.cl1
	tst.l	O_POINTER(a5,d4.w*4)
	beq	.no
.cl1:	cmp.b	#48,d0
	bhs	.no
	and.w	#$ff,d0
	move.w	d0,-(sp)
	bsr	fighter_file		; (a fighter : the images of its file, loop.i)
	bmi	.kd
	addq.l	#2,sp
	lea	([pp_tab+P_SHIPS],d0.w*2),a0
	move.w	O_IMAGE(a5,d4.w*2),d1
	move.b	(a0)+,d0
	cmp.b	#$ff,(a0)		; (a file of a big ship, a Broadsword's : the block of the image in memory)
	bne	.se
	move.w	O_LOADED(a5,d4.w*2),d1
	bra	.se
.kd:	move.w	(sp)+,d0
	cmp.w	#7,d0			; a big ship : the images of its file (a block per image, the one in memory)
	bhs	.kk
	move.w	d0,d1
	mulu.w	#CLASS_SIZE,d1
	cmp.w	#13,CLASSES+$14(a5,d1.l)
	blt	.kk
	move.w	CLASSES+$16(a5,d1.l),d1
	cmp.w	#NFILES,d1
	bhs	.kk
	move.b	([pp_tab+P_SHIPS],d1.w*2),d0
	move.w	O_LOADED(a5,d4.w*2),d1
	bra	.se
.kk:	lea	([pp_tab+P_KINDS],d0.w*2),a0
	move.w	O_IMAGE(a5,d4.w*2),d1
	move.b	(a0)+,d0
	tst.b	(a0)
	beq	.se
	move.w	O_LOADED(a5,d4.w*2),d1
.se:	cmp.b	#$ff,d0
	beq	.no
	bra.s	.im
.sc:	move.w	O_IMAGE(a5,d4.w*2),d1	; scenery : set 0
.im:	move.l	pp_base,a0
	SET_CHECK
	move.l	([pp_tab+P_SETS],d0.w*4),d0
	lea	(a0,d0.l),a1
	ext.l	d1
	cmp.l	(a1),d1			; (unknown image : nothing)
	bhs	.no
	add.l	4(a1,d1.w*4),a0
	move.l	view,a4
	move.w	O_SCREEN_X(a5,d4.w*2),d0
	move.w	O_SCREEN_Y(a5,d4.w*2),d1
	add.w	VW_X(a4),d0		; (the window's centre on the screen)
	add.w	VW_Y(a4),d1
	cmp.w	#2,d5			; (dust and distant stars : the original puts them without the window's left and top,
	beq.s	.scr			;  around B1A, B1C only : seen in mission 032's cockpit, the window at line 24)
	cmp.w	#4,d5
	bne.s	.scr1
.scr:	sub.w	$b1e(a5),d0
	sub.w	$b20(a5),d1
.scr1:	move.w	d0,scl_x
	move.w	d1,scl_y
	move.w	#$100,scl_s
	clr.w	scl_angle
	clr.w	scl_flags
	cmp.w	#2,d5
	beq.s	.ok
	cmp.w	#4,d5
	beq.s	.ok
	move.w	O_SCALE(a5,d4.w*2),scl_s
	move.w	O_ANGLE(a5,d4.w*2),d0
	cmp.w	#360,d0			; (360, type 3 : like 0)
	blt.s	.an
	sub.w	#360,d0
.an:	move.w	d0,scl_angle
	move.w	O_MIRROR(a5,d4.w*2),scl_flags
.ok:	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

	ifd	RENDT
; States of C:\RENDT.IN (8 bytes, 64 KB each) -> pixels (128000 bytes each) in C:\RENDT.OUT
render_test:
	clr.w	-(sp)
	pea	name_in
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_in
	bmi	.f
	clr.w	-(sp)
	pea	name_out
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_out
	bmi	.f
	clr.w	-(sp)			; (w_seen of objects 0-67 after each image : RENDT.SEE, 0x42f60 against test_render.py)
	pea	name_see
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_see
.n:	pea	in_head			; target, kept, boxed, the ship that talks (words) of the sight : those of the step before
	move.l	#8,-(sp)
	move.w	h_in,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	a5,-(sp)
	move.l	#$10000,-(sp)
	move.w	h_in,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	cmp.l	#$10000,d0
	bne	.e
	move.w	in_head,in_aim
	move.w	in_head+2,in_aim_l
	move.b	in_head+5,in_aim_box
	move.w	in_head+6,in_talker
	moveq	#7-1,d0			; (the lights the original has drawn : FF60, test_render.py)
	lea	lt_last,a0
.lt:	move.b	$ff60(a5,d0.w),d1
	or.b	d1,(a0,d0.w)
	dbra	d0,.lt
	bsr	radar			; (distances)
	bsr	radar_point
	clr.l	rd_text			; (the message line's text : at FF00, test_render.py)
	tst.b	$ff00(a5)
	beq.s	.t
	lea	$ff00(a5),a0
	move.l	a0,rd_text
.t:	move.l	screen_back,a0
	move.l	slot_back,a1
	bsr	draw_image
	lea	see_buf,a2
	moveq	#0,d6
.sv:	move.w	d6,d0
	bsr	w_seen
	sne	(a2)+
	addq.w	#1,d6
	cmp.w	#68,d6
	blo.s	.sv
	pea	see_buf
	move.l	#68,-(sp)
	move.w	h_see,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	screen_back,-(sp)
	move.l	#SCR_SIZE,-(sp)
	move.w	h_out,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	screen_front,d0		; the two screens in turn, as in the game
	move.l	screen_back,screen_front
	move.l	d0,screen_back
	move.l	slot_front,d0
	move.l	slot_back,slot_front
	move.l	d0,slot_back
	bra	.n
.e:	move.w	h_out,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	move.w	h_see,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.f:	rts
	section	data
name_in:	dc.b	"RENDT.IN",0
name_out:	dc.b	"RENDT.OUT",0
name_see:	dc.b	"RENDT.SEE",0
	even
	section	bss
h_see:		ds.w	1
see_buf:	ds.b	68
	even
in_head:	ds.w	4
h_in:	ds.w	1
h_out:	ds.w	1
	section	text
	endc

	ifd	BENCH_FIELD
field_test:
	lea	$7d44(a5),a0		; "Need Lock"
	moveq	#$2a,d0
	moveq	#-1,d1
	bsr	rd_say_weapons
	moveq	#1,d7
	move.w	$b470(a5),d1
	move.w	$b476(a5),d2
	subq.w	#6,d2
	moveq	#$2a,d3
	move.w	#$7d44,d4
	moveq	#-1,d5
	bsr	rd_field_set
	rts
	endc

	ifd	BENCH
; BENCH_N steps turning at full stick, each stage timed by the 200 Hz counter (each step drawn) : tenths of ms per step.
BENCH_N		equ	200
measures:
	ifd	BENCH_FIELD		; (a message for ever on each screen : its cost)
	bsr	field_test
	endc
	ifd	IN_AREA			; (the player in the area of asteroids of the second navigation point : 64 steps first)
	lea	$72c5(a5),a0		; (sector 2's centre)
	lea	O_POS(a5),a1
	bsr	copy_vec
	move.w	#64-1,d7
.ar:	move.w	d7,-(sp)
	bsr	b_logic
	bsr	image_step
	move.w	(sp)+,d7
	dbra	d7,.ar
	endc
	lea	bench_t,a4
	move.w	#BENCH_N-1,d7
.n:	move.w	d7,-(sp)
	ifnd	FIGHT
	move.w	#6,STICK_Y(a5)
	move.w	#4,STICK_P(a5)
	move.b	#$4d,KEY(a5)
	endc
	lea	stages(pc),a3
	lea	bench_t,a2
.s:	move.l	(a3)+,d0
	beq.s	.e
	movem.l	a2-a3,-(sp)
	move.l	d0,a0
	move.l	$4ba.w,-(sp)
	jsr	(a0)
	move.l	$4ba.w,d0
	sub.l	(sp)+,d0
	movem.l	(sp)+,a2-a3
	add.l	d0,(a2)+
	bra.s	.s
.e:	move.w	(sp)+,d7
	dbra	d7,.n
	lea	bench_text,a0
	move.l	a0,exit_msg
	lea	bench_names,a1
	lea	bench_t,a2
	moveq	#5-1,d6
.w:	move.b	(a1)+,(a0)+
	bne.s	.w
	subq.l	#1,a0
	move.l	(a2)+,d0		; ticks of 5 ms x 50 / BENCH_N = tenths of ms
	mulu.l	#50,d0
	divu.l	#BENCH_N,d0
	divu.w	#10,d0
	move.l	d0,d5
	and.l	#$ffff,d0
	bsr	utoa
	move.b	#'.',(a0)+
	swap	d5
	add.b	#'0',d5
	move.b	d5,(a0)+
	move.b	#13,(a0)+
	move.b	#10,(a0)+
	dbra	d6,.w
	clr.b	(a0)
	rts
stages:	dc.l	b_logic,image_step,b_instr,b_draw,b_show,0
b_logic:
	ifd	FIGHT			; (he shoots, a missile every 32 steps)
	bsr	w_trigger
	move.w	G_STEPS(a5),d0
	and.w	#31,d0
	bne.s	.m
	bsr	w_missile_key
.m:
	endc
	bsr	rotations_player
	bsr	logic_step
	rts
b_instr:
	bsr	rd_tick
	bsr	lock_step
	bsr	sight_target
	bra	instr_logic
b_draw:	move.l	screen_back,a0
	move.l	slot_back,a1
	bra	draw_image
b_show:	move.l	screen_back,a0		; (shown : a TT's conversion to planes and tt_show ; a Falcon : the address)
	bra	fl_show
	section	data
bench_names:
	dc.b	"MEASURE logic, ms per step   : ",0
	dc.b	"MEASURE projection, scenery  : ",0
	dc.b	"MEASURE instruments, logic   : ",0
	dc.b	"MEASURE drawing, per image   : ",0
	dc.b	"MEASURE shown, per image     : ",0
	even
	section	bss
bench_t:	ds.l	5
bench_text:	ds.b	400
	section	text
	endc

	ifd	MEM_LEFT
mem_left:
	lea	mem_text+4,a0
	moveq	#3,d1
	bsr.s	.mem
	lea	mem_text+13,a0
	moveq	#0,d1
	bsr.s	.mem
	pea	mem_text
	move.w	#9,-(sp)		; Cconws
	trap	#1
	addq.l	#6,sp
	rts
.mem:	move.w	d1,-(sp)		; d1 = the kind -> its 8 hex digits at a0
	move.l	#-1,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	moveq	#8-1,d1
.mh:	rol.l	#4,d0
	move.b	d0,d2
	and.b	#15,d2
	add.b	#'0',d2
	cmp.b	#'9',d2
	bls.s	.mh1
	addq.b	#7,d2
.mh1:	move.b	d2,(a0)+
	dbra	d1,.mh
	rts
	section	data
mem_text:	dc.b	"MEM 00000000 00000000",13,10,0
	even
	section	text
	endc

	ifd	SCREEN8
	include	"tt8.i"
	else
	include	"tt565.i"
	endc

; a0 = the data (make_fly.py : "WC2F", the version, the flags, the pieces' offsets) -> pp_base, pp_tab (the pieces' addresses), pp_flags ;
; Z set : not ours (another version)
pp_init:
	cmp.l	#"WC2F",(a0)
	bne.s	.no
	cmp.w	#P_VERSION,4(a0)
	bne.s	.no
	move.l	a0,pp_base
	move.w	6(a0),pp_flags
	lea	8(a0),a1
	lea	pp_tab,a2
	moveq	#P_COUNT-1,d0
.p:	move.l	(a1)+,d1
	add.l	a0,d1
	move.l	d1,(a2)+
	dbra	d0,.p
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

	section	bss
pp_base:	ds.l	1		; the data's start
pp_tab:		ds.l	P_COUNT		; the pieces' addresses (P_name : the offset of its long)
pp_flags:	ds.w	1		; bit 0 : the weapons screen's outline, bit 1 : the target's shield arcs, bit 2 : the state at the loop's top
	section	text

	section	data
msg_data:	dc.b	"Data of another version",13,10,0
msg_nofile:	dc.b	"No data for this mission",13,10,0
msg_memory:	dc.b	"Not enough memory",13,10,0
	even
slot_front:	dc.l	slot_a		; records of the two screens (tiles.i)
slot_back:	dc.l	slot_b
slot_a:		dc.w	-1		; (no cockpit yet)
		ds.b	SL_SIZE-2
slot_b:		dc.w	-1
		ds.b	SL_SIZE-2
	ifnd	CAMP_CHILD
payload:
	ifd	LOCKF
	incbin	"flyl.bin"
	else
	ifd	JUMPF
	incbin	"flyj.bin"
	else
	ifd	FIGHT
	incbin	"flyf.bin"
	else
	incbin	"fly.bin"
	endc
	endc
	endc
	endc
	even

	section	bss
screen_front:	ds.l	1
screen_back:	ds.l	1
target:		ds.l	1		; screen being drawn
view:		ds.l	1		; -> record of P_VIEWS
clock_last:	ds.l	1
ps_x0:		ds.w	1		; (fl_pause : the box's x0, x1, the text's width, its x, colours)
ps_x1:		ds.w	1
ps_w:		ds.w	1
ps_x:		ds.w	1
ps_ink:		ds.w	1
ps_paper:	ds.w	1
ps_buf:		ds.b	PX*320*(PS_Y1-PS_Y0+1)
clock_rest:	ds.w	1
clock_rate:	ds.w	1		; clock_rest's credit a tick (CLOCK_RATE, less on a bare Falcon)
fd_steps:	ds.w	1		; (FLASH_DEMO)
fp_keys:	ds.w	1		; the joypad's keypad seen by the VBLs since the last step (fl_pad_vbl)
fp_pad:		ds.b	1		; its directions
fp_buttons:	ds.b	1		; its buttons
fl_bare:	ds.w	1		; 1 : a bare Falcon (instruments, flash, pace : Wing Commander 030's choices)
	ifd	SCENE_TEST
scene_steps:	ds.w	1
	endc
	ifd	EVENT_TEST
event_put:	ds.w	1
	endc		; thirds of ticks, 10 per step
dead:		ds.w	1		; steps since the player's death
	ifd	EJECT_DEMO
eject_steps:	ds.w	1
	endc
	ifd	CHEAT_DEMO
cheat_steps:	ds.w	1
	endc
	ifd	DEATH_DEMO
death_steps:	ds.w	1
	endc
de_dim_made:	ds.w	1
de_dim:		ds.w	$10000		; (de_fade : a colour one step darker)
state_start:	ds.b	$10000		; the state at the start of the flight
