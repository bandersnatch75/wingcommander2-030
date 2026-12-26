; falcon.i - common system routines (include at the top of the program)
; (atari-port-kit, from Shadow of the Beast: Falcon RGB/VGA, TT, CT60)
;
; The main program defines the label `main`, called once the screen is ready
; (a6 = screen address), in supervisor mode (access to the system variables).
; When `main` returns, the video is restored, the message pointed to by `exit_msg`
; (0-terminated string) is printed if there is one (then a key is awaited if exit_wait),
; and the program quits.
;
; VGA monitor (mon_type = 2): modes are given for an RGB/TV (PAL) screen and converted
; by screen_mode (VGA, doubled lines: 200 -> 240 lines, 400 interlaced -> 480). The picture is
; centred: shown vga_margin bytes before the screen (show_screen), black margins allocated before
; and after (alloc_screen; other screens: mode_margin). In RGB, vga_margin = 0 (nothing changes).
;
; TT (cookie _MCH, machine_tt): no Videl; TT low (320x480, 256 colours, same interleaved
; planes). The program always draws in 320x200; show_screen copies the window, doubling the
; lines, into one of two TT screens (centred: TT_TOP black lines at the top). Palette: written to
; pal_shadow (palette_addr), converted at each VBL (tt_vbl) to the TT registers ($ff8400, 4 bits
; per component). VBL at ~60 Hz: vbl_60 (clock50).

	ifnd	VSETMODE_MODE
VSETMODE_MODE	equ	$24		; BPS16 (4) | PAL (32), 40 columns, RGB screen
	endc
SCR_W		equ	320
SCR_H		equ	200
	ifnd	SCR_SIZE		; (size of the screen allocated here: true colour by default)
SCR_SIZE	equ	SCR_W*SCR_H*2
	endc
; Window copied (8 bits: 1 byte = 1 pixel) by fast_to_st and tt_show: WIN_X0 first
; pixel (multiple of 16), WIN_W width (multiple of 4), WIN_H lines. Default: 288 x 200 from
; x 16 (the Amiga window, black borders); full screen: -DWIN_X0=0 -DWIN_W=320.
	ifnd	WIN_X0
WIN_X0		equ	16
	endc
	ifnd	WIN_W
WIN_W		equ	288
	endc
	ifnd	WIN_H
WIN_H		equ	200
	endc
WIN_BLOCKS	equ	WIN_W/36		; 36-byte copies (movem.l of 9 registers)
WIN_REST	equ	(WIN_W-WIN_BLOCKS*36)/4	; then longwords
WIN_SKIP	equ	320-WIN_W		; bytes skipped at the end of a line

	section	text

start:
	move.l	4(sp),a5		; basepage
	lea	stack_top,sp
	move.l	a5,basepage		; (for a later Mshrink: buffers at the end of the BSS given back)

	; Mshrink: give the unused memory back to the system
	move.l	$0c(a5),d0		; TEXT size
	add.l	$14(a5),d0		; + DATA
	add.l	$1c(a5),d0		; + BSS
	add.l	#$100,d0		; + basepage
	move.l	d0,-(sp)
	move.l	a5,-(sp)
	clr.w	-(sp)
	move.w	#$4a,-(sp)
	trap	#1
	lea	12(sp),sp

	clr.l	-(sp)			; Super(0): supervisor mode
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	d0,old_ssp
	include	"machcheck.i"		; not a target machine (ST, STE...): TOS message, key, desktop. Up
					;  to here, 68000 code only (machcheck.i: no far bsr = bsr.l)
	dc.w	$a00a			; Line-A: hide the mouse (after the check: TOS 1.62, machcheck.i)
	move.b	$484.w,old_conterm	; the TOS's key click and repeat off from the start (conterm, bits 0, 1): a
	and.b	#$fc,$484.w		;  key held at install_ikbd, its release never seen by the TOS, would repeat
					;  and click for ever (Wing Commander, 2026-11-06); given back at the exit
	ifd	PRE_VIDEO
	bsr	pre_video		; (-DPRE_VIDEO: the game's routine, before any video change, TOS text: a
	beq	quit_super		;  screen of the machine, a first installation; Z = 1 to quit)
	endc

	; save the video state
	move.w	#2,-(sp)		; Physbase
	trap	#14
	addq.l	#2,sp
	move.l	d0,old_phys
	move.w	#3,-(sp)		; Logbase
	trap	#14
	addq.l	#2,sp
	move.l	d0,old_log
	bsr	read_cpu
	move.l	#$ffff9800,palette_addr	; (Videl)
	move.w	#3,old_rez		; (Falcon: VsetScreen, mode)
	tst.w	machine_tt
	beq.s	.falcon
	move.w	#4,-(sp)		; TT: Getrez
	trap	#14
	addq.l	#2,sp
	move.w	d0,old_rez
	move.w	#1,vbl_60
	move.l	#pal_shadow,palette_addr
	bra.s	.screen
.falcon:
	move.w	#-1,-(sp)		; VsetMode(-1) = read the current mode
	move.w	#88,-(sp)
	trap	#14
	addq.l	#4,sp
	move.w	d0,old_mode
	bsr	save_videl		; the desktop's Videl registers (restore_videl at the exit)
	lea	$ffff9800.w,a0		; the desktop's palettes (Videl, ST), before any video change:
	lea	desk_pal,a1		;  given back last at the exit (desk_pal_restore)
	move.w	#255,d0
.dsk1:	move.l	(a0)+,(a1)+
	dbra	d0,.dsk1
	lea	$ffff8240.w,a0
	moveq	#15,d0
.dsk2:	move.w	(a0)+,(a1)+
	dbra	d0,.dsk2
	move.w	#89,-(sp)		; mon_type: 2 = VGA
	trap	#14
	addq.l	#2,sp
	cmp.w	#2,d0
	bne.s	.rgb
	move.w	#1,vga_monitor
	move.w	#1,vbl_60
.rgb:	move.w	#VSETMODE_MODE,d0
	bsr	screen_mode
	move.w	d0,videl_mode
.screen:
	bsr	alloc_screen
	beq	quit_super
	move.l	d0,screen
	tst.w	machine_tt
	beq.s	.vset
	bsr	tt_init
	beq	quit_super
	bra.s	.main

.vset:	; the address alone, then the mode, on a black palette (video_switch: VsetScreen with a mode
	; loads the TOS's palette, white for ~35 VBLs under EmuTOS with measure_vbl after it)
	sub.l	vga_margin,d0
	move.l	d0,a0
	move.w	videl_mode,d0
	bsr	video_switch
	bsr	clear_margins
	bsr	screen_settle		; (the address given again after the mode change: CT60 TOS 4.04)
	bsr	measure_vbl

	; save the VBL vector and the sound matrix for cleanup at exit

.main:	move.l	$70.w,old_vbl70		; exit cleanup (all programs, owner 2026-11-29): the VBL vector,
	tst.w	machine_tt		;  and on a Falcon the crossbar, given back as they were at exit
	bne.s	.mn
	bsr	save_crossbar
.mn:	move.l	screen,a6
	move.l	sp,ex_stack		; (an exception : a clean exit from here, ex_trap)
	bsr	ex_set
	bsr	main
ex_back:
	bsr	ex_restore

	; safety net: restore the VBL vector, stop any sound still playing, restore the crossbar
	move.w	sr,-(sp)
	or.w	#$0700,sr
	move.l	old_vbl70,$70.w
	move.w	(sp)+,sr
	tst.w	machine_tt
	bne.s	.nosnd
	clr.w	-(sp)			; Buffoper(0): stop DMA playback
	move.w	#136,-(sp)
	trap	#14
	addq.l	#4,sp
	bsr	restore_crossbar
	move.w	#105,-(sp)		; Dsp_Unlock (XBIOS 105; 97 is Dsp_BlkHandShake: the exit hung)
	trap	#14
	addq.l	#2,sp
.nosnd:
	tst.w	machine_tt
	beq.s	.vrest
	bsr	tt_exit
.vrest:	; restore the video: VsetScreen(log, phys, 3, mode); TT: Setscreen(log, phys, rez)
	move.w	old_mode,-(sp)
	move.w	old_rez,-(sp)
	move.l	old_phys,-(sp)
	move.l	old_log,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	tst.w	machine_tt
	bne.s	.tt_pr
	move.w	old_mode,d0		; VsetMode(desktop mode) again: VsetScreen(.., 3, mode) of TOS 4.04 keeps
	bsr	set_pal_mode		;  bits of the game's mode (VERTFLAG: an ST medium VGA desktop, $0099,
					;  read back $0199 by VsetMode(-1) after the exit, Hatari 2026-12-06)
	bsr	restore_videl		; Falcon: the desktop's Videl registers, as they were
	bsr	desk_pal_restore	; the desktop's colours once its mode is back
	bra.s	.pr
.tt_pr:	bsr	tt_palette_restore
.pr:
	move.b	old_conterm,$484.w	; (the TOS's key click and repeat as they were)
	move.l	old_ssp,-(sp)		; back to user mode
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp

	dc.w	$a009			; Line-A: show the mouse

	move.l	exit_msg,d0		; exit message (captured by Hatari --conout 2)
	beq.s	sys_exit
	move.l	d0,-(sp)
	move.w	#9,-(sp)		; Cconws
	trap	#1
	addq.l	#6,sp
	tst.w	exit_wait		; (test tools: time to read it, before the desktop
	beq.s	sys_exit		;  redraws the screen)
	bsr	wait_key
sys_exit:
	move.w	exit_code,-(sp)		; Pterm(exit_code) : 0, or what the program left there (a program run by another)
	move.w	#$4c,-(sp)
	trap	#1
; Traps on the vectors 2-8 (bus error, address error, illegal instruction, division by zero, CHK, TRAPV,
; privilege) while main runs : instead of the TOS's bombs (drawn on its screen, not shown : the image frozen,
; our interrupts going on, the music, the keyboard kept : Wing Commander 030 on a real Falcon, 2026-10-31),
; the program's undoing (ex_clean), the usual exit (video, palette, sound matrix) and "Exception n, PC +x
; (from start : a -L listing), address a" ; Pterm(EX_CODE). A program run by another that ends with EX_CODE :
; the caller leaves too (ex_leave).
EX_CODE		equ	99
ex_set:
	movem.l	d0/a0-a2,-(sp)
	lea	8.w,a0
	lea	ex_old,a1
	lea	ex_stubs(pc),a2
	moveq	#7-1,d0
.p:	move.l	(a0),(a1)+
	move.l	a2,(a0)+
	addq.l	#4,a2			; (each entry : bsr.s + nop = 4 bytes)
	dbra	d0,.p
	st	ex_on
	movem.l	(sp)+,d0/a0-a2
	rts
ex_restore:
	movem.l	d0/a0-a1,-(sp)
	tst.b	ex_on
	beq.s	.f
	move.w	sr,-(sp)
	or.w	#$0700,sr
	lea	8.w,a0
	lea	ex_old,a1
	moveq	#7-1,d0
.r:	move.l	(a1)+,(a0)+
	dbra	d0,.r
	sf	ex_on
	move.w	(sp)+,sr
.f:	movem.l	(sp)+,d0/a0-a1
	rts
ex_stubs:
	rept	7
	bsr.s	ex_trap
	nop
	endr
ex_trap:				; (sp) = return of the bsr (-> the vector), then the exception's frame
	move.w	#$2700,sr
	move.l	(sp)+,d1
	sub.l	#ex_stubs+2,d1
	lsr.l	#2,d1
	addq.l	#2,d1			; the vector's number
	move.l	2(sp),d3		; PC
	moveq	#0,d4
	move.w	6(sp),d0		; the frame's format : 4 (68060's access fault) : the address at +8 ; $a, $b (68030's
	lsr.w	#8,d0			;  bus error) : at +$10
	lsr.w	#4,d0
	cmp.w	#4,d0
	bne.s	.n4
	move.l	8(sp),d4
	bra.s	.a
.n4:	cmp.w	#$a,d0
	blo.s	.a
	move.l	$10(sp),d4
.a:	move.l	ex_stack,sp
	bsr	ex_restore
	clr.b	$fffffa0f.w		; (an exception in an interrupt : the MFP's in-service bits, ISRA and ISRB, cleared)
	clr.b	$fffffa11.w
	lea	ex_text,a0
	lea	.t1(pc),a1
	bsr.s	.str
	move.l	d1,d0
	moveq	#1,d2
	bsr.s	.hex
	lea	.t2(pc),a1
	bsr.s	.str
	move.l	d3,d0
	sub.l	#start,d0
	moveq	#6,d2
	bsr.s	.hex
	lea	.t3(pc),a1
	bsr.s	.str
	move.l	d4,d0
	moveq	#8,d2
	bsr.s	.hex
	lea	.t4(pc),a1
.c:	move.b	(a1)+,(a0)+
	bne.s	.c
	move.l	#ex_text,exit_msg
	bra	ex_out
.str:	move.b	(a1)+,(a0)+
	bne.s	.str
	subq.l	#1,a0
	rts
.hex:	move.w	d2,d5			; d0.l -> d2.w hexadecimal digits at a0
	subq.w	#1,d5
	lsl.w	#2,d2
	ror.l	d2,d0
.l:	rol.l	#4,d0
	moveq	#$f,d6
	and.w	d0,d6
	move.b	.d(pc,d6.w),(a0)+
	dbra	d5,.l
	rts
.d:	dc.b	"0123456789ABCDEF"
.t1:	dc.b	13,10,"Exception ",0
.t2:	dc.b	", PC +",0
.t3:	dc.b	", address ",0
.t4:	dc.b	13,10,"(please report it : the machine, what you did)",13,10,0
	even
; A program run by this one ended by an exception (Pterm(EX_CODE)) : this one leaves too. Supervisor mode.
ex_leave:
	move.l	ex_stack,sp
	move.l	#.m,exit_msg
	bra	ex_out
.m:	dc.b	13,10,"Stopped : the program it ran met an exception (its message was shown before).",13,10,0
	even
ex_out:	move.w	#$2300,sr
	move.l	ex_clean,d0		; (the program's sound, keyboard)
	beq.s	.n
	move.l	d0,a0
	jsr	(a0)
.n:
	ifnd	EX_TEST			; (EX_TEST, fly.s's test : no key awaited, its caller goes on)
	move.w	#1,exit_wait
	endc
	move.w	#EX_CODE,exit_code
	bra	ex_back

quit_super:				; (leaving before any video change, in supervisor mode)
	move.b	old_conterm,$484.w
	bra	sys_exit

; Allocate a screen in ST-RAM, aligned on 256 bytes, with vga_margin black bytes before and after.
; Out: d0 = address (0 on failure, Z flag set)
alloc_screen:
	move.l	#SCR_SIZE,d0
	move.l	vga_margin,d1

; Allocate d0 bytes in ST-RAM, with a black margin of d1 bytes before and after (aligned on 256).
; alloc_margin_tt: the same, in fast RAM if possible on a TT (a screen never shown by the
; video: copied by tt_show). Out: d0 = address after the margin (0 on failure, Z)
alloc_margin_tt:
	tst.w	machine_tt
	beq.s	alloc_margin
	move.w	#3,mx_mode
alloc_margin:
	movem.l	d1/a0,-(sp)
	add.l	d1,d0
	add.l	d1,d0
	move.l	d0,-(sp)
	bsr.s	alloc_stram
	clr.w	mx_mode
	move.l	(sp)+,d1		; (total size)
	tst.l	d0
	beq.s	.f
	move.l	d0,a0			; all black (Mxalloc does not clear it)
	lsr.l	#2,d1
.e:	clr.l	(a0)+
	subq.l	#1,d1
	bne.s	.e
	bsr	flush_caches		; (68040 / 68060, ST-RAM in copyback: the last 8 KB of zeros would stay
					;  in the data cache, the old memory shown below the picture; real CT60,
					;  Viewpoint 0.9.5, 2026-12-19: garbage under the screen until drawn over)
	add.l	(sp),d0
.f:	movem.l	(sp)+,d1/a0
	tst.l	d0
	rts

; d0.w = VsetMode mode meant for an RGB/TV screen -> d1.l = display margin in VGA (0 otherwise):
; 20 lines (40 with 400 lines) of the width of the mode.
mode_margin:
	moveq	#0,d1
	tst.w	vga_monitor
	beq.s	.f
	movem.l	d0/d2,-(sp)
	move.l	#320,d1			; bytes per line: 320 or 640 px (COL80) x bits per pixel / 8
	btst	#3,d0
	beq.s	.c
	add.l	d1,d1
.c:	moveq	#7,d2
	and.w	d0,d2
	lsl.l	d2,d1
	lsr.l	#3,d1
	moveq	#20,d2
	btst	#8,d0			; VERTFLAG (interlaced in RGB: 400 lines)
	beq.s	.l
	moveq	#40,d2
.l:	mulu	d2,d1
	movem.l	(sp)+,d0/d2
.f:	rts

; d0.w = VsetMode mode meant for an RGB/TV screen -> d0.w = mode for the connected monitor, and
; vga_margin (mode_margin). VGA: VGA bit, no PAL, VERTFLAG inverted (in VGA: doubled lines).
screen_mode:
	move.l	d1,-(sp)
	bsr.s	mode_margin
	move.l	d1,vga_margin
	move.l	(sp)+,d1
	tst.w	vga_monitor
	beq.s	.f
	eor.w	#$100,d0
	or.w	#$10,d0
	and.w	#$ffdf,d0
.f:	rts

; Allocate d0 bytes in ST-RAM (Mxalloc mode 0, readable by the video), aligned on 256.
; Out: d0 = address (0 on failure, Z flag set)
alloc_stram:
	add.l	#256,d0
	move.w	mx_mode,-(sp)		; (0: ST-RAM; alloc_margin_tt: 3)
	move.l	d0,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq.s	.end
	add.l	#255,d0
	and.l	#$ffffff00,d0
.end:	rts

; Show screen a0 at the next VBL: Setscreen(-1, a0 - vga_margin, -1, -1). In VGA, the
; 1024 bytes before the screen (drawing overflowing above line 0, hidden in RGB) are cleared.
; TT: copied with doubled lines into the hidden TT screen, which is shown (tt_show).
; 68040/68060: data cache pushed to memory first (if ST-RAM is in copyback mode, part of the
; picture would still be in the cache and not in the screen read by the Videl).
; Drawing buffer in fast RAM (fast_active): copied to its ST-RAM screen (fast_to_st).
show_screen:
	tst.w	machine_tt
	bne	tt_show
	bsr.s	fast_to_st
	cmp.w	#40,cpu_type
	blo.s	.v
	nop
	dc.w	$f478			; cpusha dc (not assembled with -m68030)
	nop
.v:	move.l	vga_margin,d0
	beq.s	.a
	move.l	a0,a1
	moveq	#0,d1
	move.w	#1024/16-1,d2
.e:	move.l	d1,-(a1)
	move.l	d1,-(a1)
	move.l	d1,-(a1)
	move.l	d1,-(a1)
	dbra	d2,.e
	sub.l	d0,a0
.a:	move.w	#-1,-(sp)
	move.w	#-1,-(sp)
	move.l	a0,-(sp)
	move.l	#-1,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	rts

; Falcon with fast RAM (CT60 FastRAM, TT-RAM; fast_active, set up by the program): it draws
; into two buffers in fast RAM (fast_buf1/2), which the Videl cannot read; each has its own
; ST-RAM screen (fast_st1/2), with the same layout (fast_before bytes before the address,
; fast_total in all). a0 = address to show -> a0 = address in ST-RAM: for a fast buffer, its
; window (WIN_W x WIN_H from x WIN_X0) is copied at the same offset into its screen (the
; borders stay black there); otherwise a0 unchanged. Preserves the other registers.
fast_to_st:
	tst.w	fast_active
	beq	.f
	movem.l	d0-d7/a1-a4,-(sp)
	move.l	a0,d0
	sub.l	fast_buf1,d0
	move.l	fast_st1,a1
	add.l	fast_before,d0
	cmp.l	fast_total,d0
	blo.s	.c
	move.l	a0,d0
	sub.l	fast_buf2,d0
	move.l	fast_st2,a1
	add.l	fast_before,d0
	cmp.l	fast_total,d0
	bhs	.r			; (not a fast buffer)
.c:	sub.l	fast_before,d0
	add.l	d0,a1			; same offset in the ST-RAM screen
	move.l	a1,a2
	lea	WIN_X0(a0),a0
	lea	WIN_X0(a1),a1
	move.w	#WIN_H-1,d0
.l:	rept	WIN_BLOCKS
	movem.l	(a0)+,d1-d7/a3-a4
	movem.l	d1-d7/a3-a4,(a1)
	lea	36(a1),a1
	endr
	rept	WIN_REST
	move.l	(a0)+,(a1)+
	endr
	lea	WIN_SKIP(a0),a0
	lea	WIN_SKIP(a1),a1
	dbra	d0,.l
	move.l	a2,a0
.r:	movem.l	(sp)+,d0-d7/a1-a4
.f:	rts

; The speed of a 68030, measured (Wing Commander 030's falcon.i : 0.1 s, a loop in the instruction cache against the 200 Hz clock ;
; Hatari : ~195 per MHz at 16 and 32 MHz ; the Falcon's registers do not know an accelerator) -> d0.l = MHz. Interrupts on. Keeps
; the other registers.
measure_mhz:
	movem.l	d1-d2,-(sp)
	move.l	$4ba.w,d1
.a:	cmp.l	$4ba.w,d1
	beq.s	.a
	move.l	$4ba.w,d1
	add.l	#20,d1
	moveq	#0,d0
.l:	move.w	#255,d2
.i:	dbra	d2,.i
	addq.l	#1,d0
	cmp.l	$4ba.w,d1
	bhi.s	.l
	add.l	#97,d0			; (rounded)
	divu.w	#195,d0
	and.l	#$ffff,d0
	movem.l	(sp)+,d1-d2
	rts

; An accelerated machine (Wing Commander 030's) : a 68040 / 68060, or at least 28 MHz (32 announced) with fast memory -> Z = 0 ;
; the result kept after the first call. Interrupts on, supervisor. Keeps every register.
machine_full:
	tst.b	mfull_done
	bne.s	.r
	st	mfull_done
	cmp.w	#40,cpu_type
	bhs.s	.y
	cmp.l	#$1357bd13,$5a8.w	; ramvalid : ramtop valid
	bne.s	.r
	cmp.l	#$1000000,$5a4.w	; (ramtop : fast memory above 16 MB)
	bls.s	.r
	move.l	d0,-(sp)
	bsr	measure_mhz
	cmp.l	#28,d0
	movem.l	(sp)+,d0		; (the flags kept)
	blo.s	.r
.y:	st	mfull_flag
.r:	tst.b	mfull_flag
	rts

; Processor (cookie _CPU: 30, 40, 60; 30 without the cookie) -> cpu_type; machine (cookie _MCH:
; $00020000 = TT) -> machine_tt. In supervisor mode.
read_cpu:
	move.w	#30,cpu_type
	move.l	#'_CPU',d1
	bsr.s	cookie
	bmi.s	.m
	move.w	d0,cpu_type
.m:	move.l	#'_MCH',d1
	bsr.s	cookie
	bmi.s	.f
	swap	d0
	cmp.w	#2,d0
	bne.s	.f
	move.w	#1,machine_tt
.f:	rts

; d1.l = cookie name -> d0.l = value (N = 1: missing). Changes a0.
cookie:
	move.l	$5a0.w,d0		; cookie jar
	beq.s	.no
	move.l	d0,a0
.c:	move.l	(a0)+,d0
	beq.s	.no
	cmp.l	d1,d0
	beq.s	.yes
	addq.l	#4,a0
	bra.s	.c
.yes:	move.l	(a0),d0
	and.b	#$f7,ccr		; (N = 0)
	rts
.no:	moveq	#-1,d0
	rts

; ---- TT ----
TT_LINE		equ	320			; bytes per line (TT low: 320 px, 8 planes)
TT_SCREEN	equ	TT_LINE*480
TT_TOP		equ	(480-2*WIN_H)/2		; black lines above the picture
TT_PALETTE	equ	$ffff8400		; 256 words 0000RRRRGGGGBBBB

; Two TT low screens (ST-RAM), TT low shown, palette converted at the VBL. Z = 1 on failure.
tt_init:
	move.l	#2*TT_SCREEN,d0
	moveq	#0,d1
	bsr	alloc_margin
	beq.s	.f
	move.l	d0,tt_visible
	add.l	#TT_SCREEN,d0
	move.l	d0,tt_hidden
	lea	TT_PALETTE.w,a0		; system palette (given back by tt_exit)
	lea	tt_pal_saved,a1
	move.w	#256/2-1,d0
.ps:	move.l	(a0)+,(a1)+
	dbra	d0,.ps
	move.w	#-1,-(sp)		; Setscreen(e, e, 7): TT low
	move.w	#7,-(sp)
	move.l	tt_visible,-(sp)
	move.l	tt_visible,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	move.w	sr,-(sp)
	or.w	#$0700,sr
	move.l	$70.w,tt_vbl_old
	move.l	#tt_vbl,$70.w
	move.w	(sp)+,sr
	moveq	#1,d0
.f:	rts

tt_exit:
	move.w	sr,-(sp)
	or.w	#$0700,sr
	move.l	tt_vbl_old,$70.w
	move.w	(sp)+,sr
	rts

; TT: system palette given back (after returning to the original resolution)
tt_palette_restore:
	lea	tt_pal_saved,a0
	lea	TT_PALETTE.w,a1
	move.w	#256/2-1,d0
.p:	move.l	(a0)+,(a1)+
	dbra	d0,.p
	rts

; TT: both TT screens cleared to black (after a wide screen written across the whole width: the
; borders outside the window are not copied any more afterwards)
tt_clear:
	movem.l	d0-d1/a0,-(sp)
	move.l	tt_visible,a0
	move.l	tt_hidden,d0
	cmp.l	a0,d0
	bhs.s	.a
	move.l	d0,a0			; (the first of the two, allocated together)
.a:	moveq	#0,d1
	move.l	#2*TT_SCREEN/16-1,d0
.e:	move.l	d1,(a0)+
	move.l	d1,(a0)+
	move.l	d1,(a0)+
	move.l	d1,(a0)+
	subq.l	#1,d0
	bpl.s	.e
	movem.l	(sp)+,d0-d1/a0
	rts

; TT VBL: pal_shadow (Videl format: RRRRRRxx GGGGGGxx 00000000 BBBBBBxx) -> TT palette
tt_vbl:
	movem.l	d0-d3/a0-a1,-(sp)
	lea	pal_shadow,a0
	lea	TT_PALETTE.w,a1
	move.w	#255,d3
.c:	move.l	(a0)+,d0
	move.l	d0,d1
	swap	d1			; RRRRRRxx GGGGGGxx
	move.w	d1,d2
	lsr.w	#4,d2
	and.w	#$0f00,d2		; R
	and.w	#$00f0,d1		; G
	or.w	d1,d2
	lsr.b	#4,d0			; B
	and.w	#$000f,d0
	or.w	d0,d2
	move.w	d2,(a1)+
	dbra	d3,.c
	movem.l	(sp)+,d0-d3/a0-a1
	move.l	tt_vbl_old,-(sp)
	rts

; a0 = 320x200 screen of the program -> hidden TT screen (doubled lines, from line TT_TOP),
; shown at the next VBL; the two TT screens swap roles.
tt_show:
	movem.l	d3-d7/a3-a4,-(sp)
	move.l	tt_hidden,a1
	lea	TT_TOP*TT_LINE+WIN_X0(a1),a1	; only the window (the borders stay black)
	lea	WIN_X0(a0),a0
	move.w	#WIN_H-1,d0
	tst.w	tt_scanlines
	bne	.b
.l:	rept	WIN_BLOCKS		; each line written twice
	movem.l	(a0)+,d1-d7/a3-a4
	movem.l	d1-d7/a3-a4,(a1)
	movem.l	d1-d7/a3-a4,TT_LINE(a1)
	lea	36(a1),a1
	endr
	rept	WIN_REST
	move.l	(a0),TT_LINE(a1)
	move.l	(a0)+,(a1)+
	endr
	lea	WIN_SKIP(a0),a0
	lea	TT_LINE+WIN_SKIP(a1),a1
	dbra	d0,.l
	bra	.a
.b:	rept	WIN_BLOCKS		; scanlines (SCANLINES mode): one line out of two,
	movem.l	(a0)+,d1-d7/a3-a4	;  the other stays black (copy twice as cheap)
	movem.l	d1-d7/a3-a4,(a1)
	lea	36(a1),a1
	endr
	rept	WIN_REST
	move.l	(a0)+,(a1)+
	endr
	lea	WIN_SKIP(a0),a0
	lea	TT_LINE+WIN_SKIP(a1),a1
	dbra	d0,.b
.a:	movem.l	(sp)+,d3-d7/a3-a4
	move.l	tt_hidden,a0
	move.l	tt_visible,tt_hidden
	move.l	a0,tt_visible
	move.w	#-1,-(sp)		; Setscreen(-1, a0, -1)
	move.w	#-1,-(sp)
	move.l	a0,-(sp)
	move.l	#-1,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	rts

; Flush the instruction and data caches (after code was modified). 68030:
; CI/CD bits of the CACR; 68040/68060 (CT60 card...): cpusha bc (the CACR no longer has them);
; 68060: also the branch cache (CABC bit of the CACR), which cpusha does not clear.
; In supervisor mode. Preserves the registers.
flush_caches:
	move.l	d0,-(sp)
	cmp.w	#40,cpu_type
	bhs.s	.c40
	movec	cacr,d0
	or.w	#$0808,d0
	movec	d0,cacr
	bra.s	.f
.c40:	nop
	dc.w	$f4f8			; cpusha bc (not assembled with -m68030)
	nop
	cmp.w	#60,cpu_type
	bne.s	.f
	movec	cacr,d0
	or.l	#$00400000,d0		; CABC
	movec	d0,cacr
.f:	move.l	(sp)+,d0
	rts

; a0 = address shown (margin included), d0.w = mode: the mode changes on a black screen (Dangerous
; Racing's, after Beast 030). With a mode, VsetScreen writes the TOS's palette at once, and its VBL
; routine loads it again later (white for 2 or 3 frames under EmuTOS): the address alone, the mode
; through VsetMode, and for a few VBLs the palette made black after each VBL of the TOS (video_vbl).
VIDEO_VBLS	equ	4
video_switch:
	movem.l	d0-d2/a0-a2,-(sp)
	move.w	d0,-(sp)
	bsr	pal_black256
	move.l	$70.w,video_old
	move.l	#video_vbl,$70.w
	move.w	#-1,-(sp)		; VsetScreen(a, a, -1, -1)
	move.w	#-1,-(sp)
	move.l	a0,-(sp)
	move.l	a0,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	move.w	(sp)+,d0
	bsr	set_pal_mode
	pea	video_black		; VsetRGB(0, 256, black): replaces what VsetScreen has queued
	move.w	#256,-(sp)
	clr.w	-(sp)
	move.w	#93,-(sp)
	trap	#14
	lea	10(sp),sp
	move.l	$462.w,d0
	addq.l	#VIDEO_VBLS,d0
.w:	cmp.l	$462.w,d0
	bhi.s	.w
	move.l	video_old,$70.w
	bsr	pal_black256
	movem.l	(sp)+,d0-d2/a0-a2
	rts

; The TOS's VBL first, as an interrupt, then black
video_vbl:
	clr.w	-(sp)			; (frame of format 0, for its rte)
	pea	.back(pc)
	move.w	sr,-(sp)
	move.l	video_old,-(sp)
	rts
.back:	bsr	pal_black256
	rte

; 256 colours black in palette_addr, fast movem.
pal_black256:
	movem.l	d0-d7/a0-a2,-(sp)
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	sub.l	a2,a2
	move.l	palette_addr,a1
	moveq	#256/8-1,d4
.b:	movem.l	d0-d3/d5-d7/a2,(a1)
	lea	32(a1),a1
	dbra	d4,.b
	movem.l	(sp)+,d0-d7/a0-a2
	rts

; After the mode change: the whole screen cleared again, the cache pushed, and its address given
; again by Setscreen and written into the Videl at the start of a VBL. Real CT60 (TOS 4.04 of 2019),
; Viewpoint 0.9.5 and 0.9.6: a 240-line screen showed old memory on its lines 200-239 from the mode
; change to the first picture shown; fixed by this (0.9.7, confirmed on the CT60). Not seen under
; Hatari (EmuTOS or TOS 4.04, even with the ST-RAM filled with a pattern first). Falcon only.
screen_settle:
	movem.l	d0-d2/a0-a2,-(sp)
	move.l	screen,a0
	move.l	#SCR_SIZE/16,d1
	moveq	#0,d0
.c:	move.l	d0,(a0)+
	move.l	d0,(a0)+
	move.l	d0,(a0)+
	move.l	d0,(a0)+
	subq.l	#1,d1
	bne.s	.c
	bsr	flush_caches
	move.l	screen,d0
	sub.l	vga_margin,d0
	move.l	d0,-(sp)
	move.w	#-1,-(sp)		; Setscreen(-1, screen, -1, -1)
	move.w	#-1,-(sp)
	move.l	d0,-(sp)
	move.l	#-1,-(sp)
	move.w	#5,-(sp)
	trap	#14
	lea	14(sp),sp
	move.w	#37,-(sp)		; Vsync: then the Videl's base, at the start of the blank
	trap	#14
	addq.l	#2,sp
	move.l	(sp)+,d0
	move.l	d0,d1
	swap	d1
	move.b	d1,$ffff8201.w		; (high, middle, then low: else the low byte is reset)
	move.l	d0,d1
	lsr.w	#8,d1
	move.b	d1,$ffff8203.w
	move.b	d0,$ffff820d.w
	move.w	#37,-(sp)		; Vsync
	trap	#14
	addq.l	#2,sp
	movem.l	(sp)+,d0-d2/a0-a2
	rts

; d0.w = mode already set by VsetScreen(.., 3, mode) -> VsetMode(mode) (Falcon). The original
; TOS 4.04 keeps the desktop's PAL bit in VsetScreen (NTSC desktop: mode read back as $0003 after
; VsetScreen($23), 60 Hz); VsetMode honours it (VBLTEST of beast-falcon, 2026-10-23: 50 Hz).
; Destroys d0-d2/a0-a2 (XBIOS).
set_pal_mode:
	move.w	d0,-(sp)
	move.w	#88,-(sp)
	trap	#14
	addq.l	#4,sp
	rts

; VGA: the mode change clears the whole shown screen (margins included) with the desktop's
; background colour (EmuTOS: white); the margins of the screen are made black again.
clear_margins:
	movem.l	d0-d1/a0-a1,-(sp)
	move.l	vga_margin,d1
	beq.s	.f
	lsr.l	#2,d1
	move.l	screen,a1
	move.l	a1,a0
	sub.l	vga_margin,a0
	add.l	#SCR_SIZE,a1
	moveq	#0,d0
.c:	move.l	d0,(a0)+
	move.l	d0,(a1)+
	subq.l	#1,d1
	bne.s	.c
	bsr	flush_caches		; (68040 / 68060: the zeros in memory, not in the cache)
.f:	movem.l	(sp)+,d0-d1/a0-a1
	rts

; The desktop's Videl state (Falcon only, supervisor mode), saved at startup before any video
; change; restore_videl writes it back at the exit, after the TOS's VsetMode / VsetScreen (which
; set the TOS's own variables: mode, addresses, line-A). Saved: the screen address, $ff820a,
; $ff820e, $ff8210, $ff8265, the horizontal ($ff8282-$ff8290: HHT HBB HBE HDB HDE HSS HFS HEE)
; and vertical ($ff82a2-$ff82ac: VFT VBB VBE VDB VDE VSS) timings, $ff82c0 (VCO), $ff82c2 (VDM:
; line doubling, interlace) and the shift mode ($ff8260 ST, $ff8266 Falcon). Order and waits of
; the Videl save / restore of Miro Kropacek's (mikrosk) ScummVM Atari backend
; (backends/graphics/atari/atari-graphics-asm.S, 2023), after FreeMiNT: the registers just after
; a VBL; a mode of the ST shifter (HHT <= $b0, ScummVM's test: ST low, ST medium and the Falcon's
; 4-colour modes, whose shift mode is $ff8260): $ff8266, then $ff8260, then $ff82c2, $ff8210 and
; $ff820e again (writing $ff8260 changes them); a Falcon mode (2, 16, 256 colours, true colour, ST
; high): $ff8266 cleared at a VBL and written at the next one (otherwise monochrome sync errors on
; a real Falcon: Draco / Yescrew). Also gives back SVGA modes (Screenblaster, Blowup) that
; VsetMode(-1) does not describe. (Until 2026-12-06: 17 words at shifted offsets: $ff82a0, the
; read-only VFC counter, written back; HSS and $ff82c2 never; $ff8266 written last, outside a VBL,
; $ff8260 never: from a 4-colour desktop (ST medium, Falcon 4 colours) the Videl was left reading
; 4 planes, the desktop scrambled, seen under Hatari too; testers 2026-12-06: the desktop's
; resolution not given back on a real Falcon, even booted with Control.)
VS_BASE		equ	0			; 3 bytes: $ff8201, $ff8203, $ff820d
VS_SYNC		equ	3			; $ff820a (byte)
VS_OFF		equ	4			; $ff820e
VS_WRAP		equ	6			; $ff8210
VS_HSCR		equ	8			; $ff8265 (byte)
VS_ST		equ	9			; $ff8260 (byte)
VS_SP		equ	10			; $ff8266
VS_H		equ	12			; $ff8282-$ff8290 (8 words)
VS_V		equ	28			; $ff82a2-$ff82ac (6 words)
VS_VCO		equ	40			; $ff82c0
VS_VDM		equ	42			; $ff82c2
VS_STM		equ	44			; -1: a mode of the ST shifter (HHT <= $b0), 0: a Falcon mode
VS_SIZE		equ	46
; Changes d0, a0-a2.
save_videl:
	lea	videl_saved,a1
	move.b	$ffff8201.w,VS_BASE(a1)
	move.b	$ffff8203.w,VS_BASE+1(a1)
	move.b	$ffff820d.w,VS_BASE+2(a1)
	move.b	$ffff820a.w,VS_SYNC(a1)
	move.w	$ffff820e.w,VS_OFF(a1)
	move.w	$ffff8210.w,VS_WRAP(a1)
	move.b	$ffff8265.w,VS_HSCR(a1)
	move.b	$ffff8260.w,VS_ST(a1)
	move.w	$ffff8266.w,VS_SP(a1)
	lea	$ffff8282.w,a0
	lea	VS_H(a1),a2
	moveq	#8-1,d0
.h:	move.w	(a0)+,(a2)+
	dbra	d0,.h
	lea	$ffff82a2.w,a0
	moveq	#6-1,d0
.v:	move.w	(a0)+,(a2)+
	dbra	d0,.v
	move.w	$ffff82c0.w,VS_VCO(a1)
	move.w	$ffff82c2.w,VS_VDM(a1)
	cmp.w	#$b0,$ffff8282.w	; HHT <= $b0: a mode of the ST shifter
	sle	d0
	ext.w	d0
	move.w	d0,VS_STM(a1)
	rts

; Write back the Videl state saved by save_videl (Falcon only, supervisor mode, interrupts on:
; Vsync). Preserves the registers.
restore_videl:
	movem.l	d0-d2/a0-a2,-(sp)
	bsr	.vbl			; just after a VBL (ScummVM: "avoid flickering")
	lea	videl_saved,a1
	move.b	VS_BASE(a1),$ffff8201.w	; screen address (high, middle, then low)
	move.b	VS_BASE+1(a1),$ffff8203.w
	move.b	VS_BASE+2(a1),$ffff820d.w
	lea	VS_H(a1),a2
	lea	$ffff8282.w,a0
	moveq	#8-1,d0
.h:	move.w	(a2)+,(a0)+
	dbra	d0,.h
	lea	$ffff82a2.w,a0
	moveq	#6-1,d0
.v:	move.w	(a2)+,(a0)+
	dbra	d0,.v
	move.w	VS_VCO(a1),$ffff82c0.w
	move.w	VS_VDM(a1),$ffff82c2.w
	move.w	VS_OFF(a1),$ffff820e.w
	move.w	VS_WRAP(a1),$ffff8210.w
	move.b	VS_SYNC(a1),$ffff820a.w
	move.b	VS_HSCR(a1),$ffff8265.w
	tst.w	VS_STM(a1)
	beq.s	.falc
	move.w	VS_SP(a1),$ffff8266.w	; ST shifter: Falcon shift, ST shift, then what it changed
	move.b	VS_ST(a1),$ffff8260.w
	move.w	VS_VDM(a1),$ffff82c2.w
	move.w	VS_OFF(a1),$ffff820e.w
	move.w	VS_WRAP(a1),$ffff8210.w
	bra.s	.f
.falc:	bsr.s	.vbl			; Falcon mode: $ff8266 cleared at a VBL, written at the next
	clr.w	$ffff8266.w
	bsr.s	.vbl
	move.w	videl_saved+VS_SP,$ffff8266.w
.f:	movem.l	(sp)+,d0-d2/a0-a2
	rts
.vbl:	move.w	#37,-(sp)		; Vsync
	trap	#14
	addq.l	#2,sp
	rts

; The desktop's palettes saved at startup (Falcon), written back last at the exit, once its mode
; is back (a palette saved by the game in its own mode is not the desktop's: in true colour,
; colour 0 is the border). Changes d0, a0-a1.
desk_pal_restore:
	lea	desk_pal,a0
	lea	$ffff9800.w,a1
	move.w	#255,d0
.c:	move.l	(a0)+,(a1)+
	dbra	d0,.c
	lea	$ffff8240.w,a1
	moveq	#15,d0
.c2:	move.w	(a0)+,(a1)+
	dbra	d0,.c2
	rts

; Save the Falcon's crossbar (Devconnect) and Soundcmd registers. Changes a0.
save_crossbar:
	lea	old_crossbar,a0
	move.w	$ffff8930.w,(a0)+
	move.w	$ffff8932.w,(a0)+
	move.w	$ffff8934.w,(a0)+
	move.w	$ffff8936.w,(a0)+
	move.w	$ffff8938.w,(a0)+
	move.w	$ffff893a.w,(a0)+
	move.w	$ffff8920.w,(a0)+
	rts

; Restore the Falcon's crossbar and Soundcmd registers. Changes a0.
restore_crossbar:
	lea	old_crossbar,a0
	move.w	(a0)+,$ffff8930.w
	move.w	(a0)+,$ffff8932.w
	move.w	(a0)+,$ffff8934.w
	move.w	(a0)+,$ffff8936.w
	move.w	(a0)+,$ffff8938.w
	move.w	(a0)+,$ffff893a.w
	move.w	(a0)+,$ffff8920.w
	rts

; Actual VBL rate after the first mode change (Falcon on RGB/TV; in VGA, vbl_60 is already
; set): the TOS 4.04 of a real Falcon may give 60 Hz despite the PAL bit (beast-falcon,
; 2026-10-23); logic and music would run at 60 ticks per second. 25 VBLs counted on Timer C
; (200 Hz: 100 at 50 Hz, 83 at 60 Hz): at 60 Hz, vbl_60 = 1, as in VGA (clock50, vsync). ~0.5 s
; at startup. -DVBL_60: (test) vbl_60 forced; -DNO_VBL_MEASURE: no measure.
measure_vbl:
	ifd	NO_VBL_MEASURE		; (test: former behaviour)
	rts
	endif
	ifd	VBL_60
	move.w	#1,vbl_60
	endif
	ifd	TEST_VBL_MEASURE		; (test in VGA under Hatari: the measure must find 60 Hz)
	clr.w	vbl_60
	endif
	tst.w	vbl_60
	bne.s	.f
	movem.l	d0-d1,-(sp)
	move.l	$462.w,d0
.a:	cmp.l	$462.w,d0		; start of a VBL
	beq.s	.a
	move.l	$4ba.w,d1
	move.l	$462.w,d0
	add.l	#25,d0
.b:	cmp.l	$462.w,d0
	bhi.s	.b
	move.l	$4ba.w,d0
	sub.l	d1,d0
	move.l	d0,vbl_measured
	cmp.l	#92,d0
	bhs.s	.r
	move.w	#1,vbl_60
.r:
	ifd	TEST_VBL_MEASURE		; (result at $3e0: measure.l, vbl_60.w; scripts/memtrace.sh)
	move.l	vbl_measured,$3e0.w
	move.w	vbl_60,$3e4.w
	endif
	movem.l	(sp)+,d0-d1
.f:	rts

; Wait for the VBL (Vsync). In VGA (60 Hz): one more VBL if no 50 Hz tick (clock50) has
; elapsed since the previous return: 50 returns per second, always on a VBL (loops that count
; vsyncs keep their duration; one VBL in 6 is skipped).
vsync:
	move.w	#37,-(sp)
	trap	#14
	addq.l	#2,sp
	tst.w	vbl_60
	beq.s	.f
	bsr.s	clock50
	cmp.l	vsync_tick,d0
	bne.s	.t
	move.w	#37,-(sp)
	trap	#14
	addq.l	#2,sp
	bsr.s	clock50
.t:	move.l	d0,vsync_tick
.f:	rts

; d0.l = game clock at 50 Hz: VBL counter ($462) on RGB/TV (PAL: 50 Hz); in VGA
; (60 Hz), the system 200 Hz counter ($4ba, Timer C) / 4. (Changes d0 only.)
clock50:
	tst.w	vbl_60
	bne.s	.vga
	move.l	$462.w,d0
	rts
.vga:	move.l	$4ba.w,d0
	lsr.l	#2,d0
	rts

; Key available? (Cconis) -> d0 = -1 if so, 0 otherwise
key_pressed:
	move.w	#11,-(sp)
	trap	#1
	addq.l	#2,sp
	tst.w	d0
	rts

; Convert d0.w (0..65535) to decimal ASCII at a0 (advances a0)
utoa:
	movem.l	d1-d2/a1,-(sp)
	lea	.tmp+6,a1
	and.l	#$ffff,d0
.div:	divu	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a1)
	clr.w	d0
	swap	d0
	tst.w	d0
	bne.s	.div
.cpy:	move.b	(a1)+,(a0)+
	cmp.l	#.tmp+6,a1
	bne.s	.cpy
	movem.l	(sp)+,d1-d2/a1
	rts
.tmp:	ds.b	6

; Wait for a key (Crawcin)
wait_key:
	move.w	#7,-(sp)
	trap	#1
	addq.l	#2,sp
	rts

	section	bss
desk_pal:	ds.l	256+8		; (Falcon) the desktop's Videl palette, then its ST palette

old_phys:	ds.l	1
old_log:	ds.l	1
screen:		ds.l	1
old_ssp:	ds.l	1
old_conterm:	ds.w	1		; (a byte) the TOS's conterm ($484) at the start
ex_stack:	ds.l	1		; (sp around main : ex_trap, ex_leave)
ex_old:		ds.l	7		; vectors 2-8 before ours
ex_on:		ds.b	1
		even
ex_clean:	ds.l	1		; the program's own undoing (sound, keyboard) before the exit after an exception, or 0
ex_text:	ds.b	96
exit_msg:	ds.l	1
video_old:	ds.l	1		; (video_switch) the VBL vector during the switch
video_black:	ds.l	256		; (video_switch) black for VsetRGB
exit_wait:	ds.w	1		; 1: wait for a key after the exit message
vsync_tick:	ds.l	1		; (vsync in VGA) clock50 at the previous return
vga_margin:	ds.l	1		; bytes shown before the screen (VGA: centred picture), else 0
old_mode:	ds.w	1
videl_saved:	ds.b	VS_SIZE		; the desktop's Videl state (save_videl)
videl_mode:	ds.w	1		; mode of the program (VSETMODE_MODE adapted to the monitor)
vga_monitor:	ds.w	1		; 1: VGA monitor (mon_type = 2)
vbl_measured:	ds.l	1		; Timer C (200 Hz) during 25 VBLs at startup (measure_vbl; 0 in VGA)
vbl_60:		ds.w	1		; 1: VBL at ~60 Hz (VGA, TT): clock50 on Timer C
machine_tt:	ds.w	1		; 1: TT (cookie _MCH)
basepage:	ds.l	1
mfull_done:	ds.b	1		; machine_full : measured
mfull_flag:	ds.b	1		; machine_full : accelerated
mx_mode:	ds.w	1		; Mxalloc mode of alloc_stram (0, except alloc_margin_tt)
old_rez:	ds.w	1		; (restore: 3 = Falcon, else the TT resolution)
palette_addr:	ds.l	1		; colour registers (Falcon: $ff9800; TT: pal_shadow)
tt_scanlines:	ds.w	1		; 1: scanlines (one line out of two: SCANLINES mode)
fast_active:	ds.w	1		; 1: drawing into buffers in fast RAM (fast_to_st)
fast_buf1:	ds.l	1		; buffers in fast RAM
fast_buf2:	ds.l	1
fast_st1:	ds.l	1		; their screens in ST-RAM
fast_st2:	ds.l	1
fast_before:	ds.l	1		; bytes before the address of a buffer (margins)
fast_total:	ds.l	1		; size of a buffer, margins included
tt_visible:	ds.l	1		; TT low screens (shown, hidden)
tt_hidden:	ds.l	1
tt_vbl_old:	ds.l	1
pal_shadow:	ds.l	256		; TT: palette in Videl format (converted by tt_vbl)
tt_pal_saved:	ds.w	256		; TT: system palette
cpu_type:	ds.w	1		; 30, 40 or 60 (read_cpu)
exit_code:	ds.w	1		; Pterm's code (0 : Pterm0's)
old_vbl70:	ds.l	1		; $70 at startup (safety net at exit)
old_crossbar:	ds.w	7		; Falcon crossbar + Soundcmd at startup (save_crossbar)
	ifnd	STACK_SIZE
STACK_SIZE	equ	4096
	endc
		ds.b	STACK_SIZE
stack_top:

	section	text
