; hardware.i - the screen of the machine at the start (Wing Commander 030's, model : tempest-falcon, beast-falcon src/hardware.i) :
; machine, processor, TOS, monitor, memories, DSP, then the sound's choice below (screen_sound) ; a machine
; that does not fit : what is missing, a key, back to the desktop. Written as TOS text (Cconws, VT52
; sequences) before any video change : it works in every desktop resolution, monochrome included.
; Called by falcon.i (pre_video), in supervisor mode. Return : Z = 1 if the machine does not fit ; mt_line :
; the first free line (sndmenu.i : the MT-32's start, on this screen). Requirements : a Falcon030, a colour monitor.

MT_COL		equ	11		; column of the values (after the names)
MT_WIDTH		equ	38		; width of the block (centering)
TT_RAM_MAGIC	equ	$1357bd13	; ramvalid ($5a8): ramtop ($5a4) valid
	section	text
screen_hardware:
	movem.l	d1-d7/a0-a6,-(sp)
	dc.w	$a000			; Line-A: text columns (V_CEL_MX, -44)
	move.w	-44(a0),d0
	addq.w	#1,d0
	sub.w	#MT_WIDTH,d0
	asr.w	#1,d0
	bpl.s	.c0
	moveq	#0,d0
.c0:	move.w	d0,mt_c0
	; --- detection
	move.w	#30,mt_cpu		; processor: cookie _CPU (30 without cookie)
	move.l	#'_CPU',d1
	bsr	mt_cookie
	bmi.s	.cpu
	move.w	d0,mt_cpu
.cpu:	clr.w	mt_machine		; machine: 0 ST (no cookie), 1 STE, 2 Mega STE, 3 TT, 4 Falcon, 5 other
	move.l	#'_MCH',d1
	bsr	mt_cookie
	bmi.s	.mch
	move.l	d0,d2
	swap	d2
	moveq	#0,d1
	cmp.w	#0,d2
	beq.s	.m
	moveq	#1,d1
	cmp.w	#1,d2
	bne.s	.m2
	cmp.w	#$10,d0
	bne.s	.m
	moveq	#2,d1
	bra.s	.m
.m2:	moveq	#3,d1
	cmp.w	#2,d2
	beq.s	.m
	moveq	#4,d1
	cmp.w	#3,d2
	beq.s	.m
	moveq	#5,d1			; (other: unknown)
.m:	move.w	d1,mt_machine
.mch:	; monitor: Falcon mon_type (0 mono, 1 RGB, 2 VGA, 3 TV); TT: monochrome detection by the MFP
	clr.w	mt_monitor
	cmp.w	#4,mt_machine
	bne.s	.mtt
	move.w	#89,-(sp)
	trap	#14
	addq.l	#2,sp
	move.w	d0,mt_monitor
	bra.s	.mf
.mtt:	move.w	#4,mt_monitor		; (TT, ST: colour, nothing more, except monochrome detection)
	btst	#7,$fffffa01.w
	bne.s	.mf
	clr.w	mt_monitor
.mf:	; memories: ST-RAM (phystop); fast (TT-RAM / FastRAM: ramtop - $1000000)
	move.l	$42e.w,mt_st
	clr.l	mt_fast
	cmp.l	#TT_RAM_MAGIC,$5a8.w
	bne.s	.mr
	move.l	$5a4.w,d0
	sub.l	#$1000000,d0
	bls.s	.mr
	move.l	d0,mt_fast
.mr:
	; --- display
	lea	mt_clear(pc),a0
	bsr	mt_txt
	moveq	#1,d0
	lea	mt_title(pc),a0
	bsr	mt_centre
	moveq	#2,d0
	lea	mt_subtitle(pc),a0
	cmp.w	#3,mt_machine
	bne.s	.st
	lea	mt_subtt(pc),a0
.st:	bsr	mt_centre
	moveq	#5,d7			; line
	; machine
	move.w	d7,d0
	lea	mt_n_machine(pc),a0
	bsr	mt_name
	move.w	mt_machine,d0
	lea	mt_machines(pc),a0
	bsr	mt_list
	bsr	mt_txt
	addq.w	#1,d7
	; processor
	move.w	d7,d0
	lea	mt_n_cpu(pc),a0
	bsr	mt_name
	lea	mt_buf,a1
	move.b	#'6',(a1)+
	move.b	#'8',(a1)+
	move.b	#'0',(a1)+
	move.w	mt_cpu,d0
	ext.l	d0
	bsr	mt_dec_buf
	bsr	mt_mhz			; frequency (known)
	tst.l	d0
	beq.s	.mz0
	move.b	#',',(a1)+
	move.b	#' ',(a1)+
	bsr	mt_dec_buf
	lea	mt_mhz_txt(pc),a0
.mz:	move.b	(a0)+,(a1)+
	bne.s	.mz
	bra.s	.mz1
.mz0:	clr.b	(a1)
.mz1:
	lea	mt_buf,a0
	bsr	mt_txt
	addq.w	#1,d7
	; TOS
	move.w	d7,d0
	lea	mt_n_tos(pc),a0
	bsr	mt_name
	bsr	mt_tos
	addq.w	#1,d7
	; monitor
	move.w	d7,d0
	lea	mt_n_monitor(pc),a0
	bsr	mt_name
	move.w	mt_monitor,d0
	lea	mt_monitors(pc),a0
	bsr	mt_list
	bsr	mt_txt
	addq.w	#1,d7
	; ST-RAM, fast memory
	move.w	d7,d0
	lea	mt_n_st(pc),a0
	bsr	mt_name
	move.l	mt_st,d0
	bsr	mt_ko
	addq.w	#1,d7
	move.w	d7,d0
	lea	mt_n_fast(pc),a0
	bsr	mt_name
	move.l	mt_fast,d0
	bne.s	.rk
	lea	mt_none(pc),a0
	bsr	mt_txt
	bra.s	.rf
.rk:	bsr	mt_ko
.rf:	addq.w	#1,d7
	; DSP
	move.w	d7,d0
	lea	mt_n_dsp(pc),a0
	bsr	mt_name
	lea	mt_dsp_yes(pc),a0
	cmp.w	#4,mt_machine
	beq.s	.d
	lea	mt_dsp_no(pc),a0
.d:	bsr	mt_txt
	addq.w	#1,d7
	addq.w	#1,d7

	; --- does the machine fit?
	moveq	#0,d6			; bits : 0 machine, 1 monitor
	cmp.w	#4,mt_machine		; (the Falcon ; the TT : 8 bits, no DSP)
	beq.s	.k1
	cmp.w	#3,mt_machine
	beq.s	.k1
	bset	#0,d6
.k1:	tst.w	mt_monitor
	bne.s	.k2
	bset	#1,d6
.k2:	tst.w	d6
	bne.s	.refused
	move.w	d7,mt_line
	bsr	mt_empty
	moveq	#1,d0			; (Z = 0)
	movem.l	(sp)+,d1-d7/a0-a6
	rts
.refused:	move.w	d7,d0
	lea	mt_sorry(pc),a0
	bsr	mt_centre
	addq.w	#1,d7
	btst	#0,d6
	beq.s	.r1
	addq.w	#1,d7
	move.w	d7,d0
	lea	mt_il_machine(pc),a0
	bsr	mt_centre
.r1:	btst	#1,d6
	beq.s	.r2
	addq.w	#1,d7
	move.w	d7,d0
	lea	mt_il_monitor(pc),a0
	bsr	mt_centre
.r2:	addq.w	#3,d7
	move.w	d7,d0
	lea	mt_key_txt(pc),a0
	bsr	mt_centre
	bsr	mt_empty
	move.w	#2,-(sp)		; Bconin(2): a key
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
	moveq	#0,d0			; (Z = 1)
	movem.l	(sp)+,d1-d7/a0-a6
	rts

SS_WAIT		equ	2000		; ticks of 200 Hz without a key : the default choice
; The choice of the sound (pre_video, the choice's lines below mt_line). A Falcon : keys 1 no sound, 2 the AdLib on the DSP,
; 3 the MT-32, 4 the music with samples (BETA : sampler.i ; DATA\SAMPLES.DAT missing : 2) ; without a key, in 10 s : 2. No DSP : 1 no sound, 2 the MT-32 ; without a key : 1. -> snd_card ; mt_line : after the lines
screen_sound:
	movem.l	d1-d7/a0-a2,-(sp)
	move.w	mt_line,d7
	lea	ss_lines(pc),a2
	moveq	#8-1,d6
	cmp.w	#4,mt_machine
	beq.s	.t
	lea	ss_no_dsp(pc),a2
	moveq	#7-1,d6
.t:	move.w	d7,d0
	move.l	a2,a0
	bsr	mt_centre
	addq.w	#1,d7
.t2:	tst.b	(a2)+
	bne.s	.t2
	dbra	d6,.t
	move.w	d7,mt_line
	bsr	mt_empty
	move.l	$4ba.w,d5
	add.l	#SS_WAIT,d5
.w:	bsr	mt_key
	bne.s	.k
	cmp.l	$4ba.w,d5
	bhi.s	.w
	moveq	#'2',d0			; (the time : the default, the AdLib ; the TT : the voices)
	bra.s	.c
.k:	move.w	#2,-(sp)		; Bconin(2)
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
.c:	cmp.b	#'1',d0
	bne.s	.c2
	clr.w	snd_card
	bra.s	.x
.c2:	cmp.b	#'2',d0
	bne.s	.c3
	move.w	#2,snd_card			; (the AdLib : the DSP ; the TT : the 68030)
	bra.s	.x
.c3:	cmp.b	#'4',d0
	bne.s	.c4
	cmp.w	#4,mt_machine			; (a DSP only)
	bne.s	.w
	bsr	sm_bank_load			; (no bank : the AdLib)
	beq.s	.c2a
	move.w	#1,snd_samples
	bra.s	.mt
.c2a:	move.w	#2,snd_card
	bra.s	.x
.c4:	cmp.b	#'3',d0
	bne.s	.w
.mt:	move.w	#1,snd_card
.x:	bsr	mt_empty
	movem.l	(sp)+,d1-d7/a0-a2
	rts
ss_lines:
	dc.b	"SOUND",0
	dc.b	0
	dc.b	"1  NO SOUND                  ",0
	dc.b	"2  DSP AD-LIB EMULATION      ",0
	dc.b	"3  MT-32 OVER MIDI           ",0
	dc.b	"4  DIGITAL INSTRUMENTS (BETA)",0
	dc.b	0
	dc.b	"PRESS 1, 2, 3 OR 4",0
ss_no_dsp:
	dc.b	"SOUND",0
	dc.b	0
	dc.b	"1  NO SOUND               ",0
	dc.b	"2  68030 AD-LIB EMULATION ",0
	dc.b	"3  MT-32 OVER MIDI        ",0
	dc.b	0
	dc.b	"PRESS 1, 2 OR 3",0
	even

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

; Cookie d1 -> d0 (N = 1: missing). Modifies a0.
mt_cookie:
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

; TOS: "4.04 (1993)" or "EMUTOS 1.4 (4.04, 2025)"
mt_tos:
	move.l	$4f2.w,a2		; _sysbase: TOS header
	lea	mt_buf,a1
	clr.w	d3			; EmuTOS?
	cmp.l	#'ETOS',$2c(a2)
	bne.s	.n
	moveq	#1,d3
	lea	mt_emutos(pc),a0
.c:	move.b	(a0)+,(a1)+
	bne.s	.c
	subq.l	#1,a1
	cmp.l	#'OSXH',$34(a2)
	bne.s	.p
	moveq	#0,d0
	move.b	$3c(a2),d0
	bsr	mt_dec_buf
	move.b	#'.',(a1)+
	moveq	#0,d0
	move.b	$3d(a2),d0
	bsr	mt_dec_buf
	moveq	#0,d0
	move.b	$3e(a2),d0
	beq.s	.p
	move.b	#'.',(a1)+
	bsr	mt_dec_buf
.p:	move.b	#' ',(a1)+
	move.b	#'(',(a1)+
.n:	move.w	2(a2),d0		; version: $0404 -> 4.04
	move.w	d0,d4
	lsr.w	#8,d0
	moveq	#1,d1
	bsr	mt_hexa_buf
	move.b	#'.',(a1)+
	move.w	d4,d0
	and.w	#$ff,d0
	moveq	#2,d1
	bsr	mt_hexa_buf
	tst.w	d3
	beq.s	.pa
	move.b	#',',(a1)+
	move.b	#' ',(a1)+
	bra.s	.an
.pa:	move.b	#' ',(a1)+
	move.b	#'(',(a1)+
.an:	move.l	$18(a2),d0		; os_date: $MMDDYYYY (BCD)
	and.l	#$ffff,d0
	moveq	#4,d1
	bsr	mt_hexa_buf
	move.b	#')',(a1)+
	clr.b	(a1)
	lea	mt_buf,a0
	bra	mt_txt

; d0.l bytes -> "n KB"
mt_ko:	lsr.l	#8,d0
	lsr.l	#2,d0
	lea	mt_buf,a1
	bsr	mt_dec_buf
	move.b	#' ',(a1)+
	move.b	#'K',(a1)+
	move.b	#'B',(a1)+
	clr.b	(a1)
	lea	mt_buf,a0
	bra	mt_txt

; Processor frequency -> d0.l (MHz; 0: unknown), from the hardware: ST, STE 8; Mega STE $ffff8e21 bit 0 (16 / 8);
; TT 32; Falcon $ffff8007 bit 0 (16 / 8: STE mode). 68040, 68060 (CT60...): 0 (no reliable measurement under Hatari).
mt_mhz:
	moveq	#0,d0
	cmp.w	#40,mt_cpu
	bhs.s	.f
	moveq	#32,d0
	move.w	mt_machine,d1
	cmp.w	#3,d1			; TT
	beq.s	.f
	moveq	#16,d0
	cmp.w	#4,d1			; Falcon
	bne.s	.mste
	btst	#0,$ffff8007.w
	bne.s	.fa
	moveq	#8,d0
	rts
.fa:	bsr	measure_mhz		; (an accelerator : the register still says 16)
	cmp.l	#28,d0
	bhs.s	.f
	moveq	#16,d0
	rts
.mste:	cmp.w	#2,d1			; Mega STE
	bne.s	.eight
	btst	#0,$ffff8e21.w
	bne.s	.f
.eight:	moveq	#8,d0
.f:	rts

; d0.l -> decimal at (a1)+ (advances a1). Modifies d0-d1/a3. (68000: 32/16 divisions in two steps;
; the screen must be able to tell an ST that it needs a Falcon)
mt_dec_buf:
	lea	mt_digits+12,a3
	clr.b	-(a3)
.d:	moveq	#0,d1
	swap	d0
	move.w	d0,d1			; high word / 10
	divu	#10,d1
	move.w	d1,d0
	swap	d0
	move.w	d0,d1			; (remainder: high word) low word / 10
	divu	#10,d1
	move.w	d1,d0
	swap	d1
	add.b	#'0',d1
	move.b	d1,-(a3)
	tst.l	d0
	bne.s	.d
.c:	move.b	(a3)+,(a1)+
	bne.s	.c
	subq.l	#1,a1
	rts

; d0 -> d1 hexadecimal digits (BCD: versions, years) at (a1)+. Modifies d0-d2.
mt_hexa_buf:
	move.w	d1,d2
	subq.w	#1,d2
	lsl.w	#2,d1
	ror.l	d1,d0			; (most significant digit first)
.h:	rol.l	#4,d0
	move.b	d0,d1
	and.b	#15,d1
	add.b	#'0',d1
	cmp.b	#'9',d1
	bls.s	.o
	addq.b	#7,d1
.o:	move.b	d1,(a1)+
	dbra	d2,.h
	rts

; a0 = list of strings (end: empty string, followed by "UNKNOWN"), d0.w = index -> a0 (beyond: "UNKNOWN")
mt_list:
.l:	tst.b	(a0)
	beq.s	.inc			; end of the list
	tst.w	d0
	beq.s	.ok
.s:	tst.b	(a0)+
	bne.s	.s
	subq.w	#1,d0
	bra.s	.l
.inc:	addq.l	#1,a0
.ok:	rts

; name of a line: a0 at line d0.w, column mt_c0; then cursor at the values column
mt_name:	move.w	d0,-(sp)
	move.w	mt_c0,d1
	bsr	mt_pos
	bsr	mt_txt
	move.w	(sp)+,d0
	move.w	mt_c0,d1
	add.w	#MT_COL,d1
	bra	mt_pos

; text a0 centred on line d0.w (in the block of MT_WIDTH columns)
mt_centre:
	move.l	a0,a1
	moveq	#-1,d2
.l:	addq.w	#1,d2
	tst.b	(a1)+
	bne.s	.l
	move.w	#MT_WIDTH,d1
	sub.w	d2,d1
	asr.w	#1,d1
	bpl.s	.p
	moveq	#0,d1
.p:	add.w	mt_c0,d1
	bsr	mt_pos
	bra	mt_txt

; cursor at line d0.w, column d1.w (ESC Y)
mt_pos:	move.l	a0,-(sp)
	lea	mt_esc_y,a0
	add.b	#32,d0
	add.b	#32,d1
	move.b	d0,2(a0)
	move.b	d1,3(a0)
	bsr	mt_txt
	move.l	(sp)+,a0
	rts

; Cconws(a0). Preserves a0-a1, d0-d1 destroyed by the TOS (d2 kept by EmuTOS and the TOS)
mt_txt:	movem.l	d1-d2/a0-a2,-(sp)
	move.l	a0,-(sp)
	move.w	#9,-(sp)
	trap	#1
	addq.l	#6,sp
	movem.l	(sp)+,d1-d2/a0-a2
	rts

; Z = 0 if a key is waiting (Bconstat(2))
mt_key:
	move.w	#2,-(sp)
	move.w	#1,-(sp)
	trap	#13
	addq.l	#4,sp
	tst.w	d0
	rts

mt_empty:
.v:	bsr.s	mt_key
	beq.s	.f
	move.w	#2,-(sp)
	move.w	#2,-(sp)
	trap	#13
	addq.l	#4,sp
	bra.s	.v
.f:	rts

; Clears the screen from the first free line (mt_line) down
mt_below:
	move.w	mt_line,d0
	moveq	#0,d1
	bsr	mt_pos
	lea	mt_erase(pc),a0
	bra	mt_txt

mt_erase:	dc.b	27,'J',0
mt_clear:	dc.b	27,'E',27,'f',0
mt_cursor:	dc.b	27,'E',0
mt_title:	dc.b	27,'p'," WING COMMANDER II 030 ",27,'q',0
mt_subtitle:	dc.b	"ATARI FALCON030 VERSION",0
mt_subtt:	dc.b	"ATARI TT030 VERSION",0
mt_n_machine:	dc.b	"MACHINE",0
mt_n_cpu:	dc.b	"CPU",0
mt_n_tos:	dc.b	"TOS",0
mt_n_monitor:	dc.b	"MONITOR",0
mt_n_st:	dc.b	"ST-RAM",0
mt_n_fast:	dc.b	"FAST RAM",0
mt_n_dsp:	dc.b	"DSP",0
mt_machines:	dc.b	"ATARI ST",0,"ATARI STE",0,"ATARI MEGA STE",0,"ATARI TT030",0,"ATARI FALCON030",0,0
		dc.b	"UNKNOWN",0
mt_monitors:	dc.b	"MONOCHROME",0,"COLOUR (RGB)",0,"VGA",0,"TV",0,"COLOUR",0,0
		dc.b	"UNKNOWN",0
mt_none:	dc.b	"NONE",0
mt_mhz_txt:	dc.b	" MHZ",0
mt_dsp_yes:	dc.b	"YES",0
mt_dsp_no:	dc.b	"NO",0
mt_emutos:	dc.b	"EMUTOS ",0
mt_sorry:	dc.b	"SORRY, THIS GAME NEEDS:",0
mt_il_machine:	dc.b	"AN ATARI FALCON030",0
mt_il_monitor:	dc.b	"A COLOUR MONITOR (RGB, TV OR VGA)",0
mt_key_txt:	dc.b	"PRESS A KEY TO RETURN TO THE DESKTOP",0
	even

	section	data
mt_esc_y:	dc.b	27,'Y',32,32,0
	even
	section	bss
mt_c0:		ds.w	1		; column of the block (centre)
mt_cpu:		ds.w	1		; 30, 40, 60 (cookie _CPU)
mt_line:	ds.w	1		; the first free line (sound.i)
mt_machine:	ds.w	1
mt_monitor:	ds.w	1
mt_st:		ds.l	1
mt_fast:	ds.l	1
mt_buf:		ds.b	80
mt_digits:	ds.b	12
	even
	section	text
