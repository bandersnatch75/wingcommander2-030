; proto.s - prototype of the flight engine (docs/prototype.md) : the scene of the worst screen (front
; cockpit, 6 scaled ships including one that fills the view, 100 stars), rendered by three
; engines to compare :
;   -DENGINE=8  : 8 bits ; drawing into a chunky buffer (1 byte = 1 pixel), then conversion
;                 chunky -> interleaved planes of the windows strip (c2p8.i) ;
;   -DENGINE=16 : 16-bit true colour (RGB565) ; drawing directly into the screen, index -> colour through
;                 the palette (table of 256 words) ;
;   -DENGINE=816 : 8-bit drawing into the chunky buffer (like ENGINE=8), then the strip converted
;                 to 16 bits through the palette (common rendering core : planes on TT, 16 bits on Falcon).
; Only the strip of the cockpit's windows (lines STRIP_Y0 to STRIP_Y1) changes from one frame to the next :
; cleared, stars, ships, then the opaque parts of the cockpit on top ; the rest of the screen
; (cockpit) is set once at the start.
; Logic : one step every 2 ticks of 50 Hz (25 steps/s, docs/decisions.md 2026-10-21) ; the step
; advances in a precomputed scenario of STEP steps (tools-py/make_proto.py).
; Variants : -DBENCH=1 (each stage measured over the STEP steps, result on the console),
; -DDIRTY=1 (16 bits : dirty rectangles : only the windows of the rectangles where we
; drew the last time in this screen are cleared, and the cockpit is only set again in the rectangles of
; the frame ; identical rendering), -DSEQUENCE=1 with FREEZE (steps 0 to FREEZE rendered in a row in the
; two screens, as in the game : checks the dirty rectangles),
; -DROT=1 (ships turned by a roll angle by src/scale.i, like the original : in 16
; bits, reduced and enlarged ; in chunky, reduced only ; BENCH : also the step WORST_R,
; ship 0 reduced at its largest),
; -DFREEZE=n (step n, then the frame stays : captures compared with tools-py/proto_ref.py).
; Data : build/data/proto.bin (incbin : taken from the GOG copy ; prototype never distributed).
; Esc : quit.

	ifnd	ENGINE
ENGINE		equ	8
	endc
WIN_X0		equ	0
WIN_W	equ	320
	ifeq	ENGINE-8
SCREEN8		equ	1		; 8-bit screen in planes (else 16 bits)
VSETMODE_MODE	equ	$23		; BPS8 | PAL : 320x200, 256 colours
SCR_SIZE	equ	320*200
	else
SCREEN8		equ	0		; (falcon.i : $24 = BPS16 | PAL, screen of 128000 bytes)
	endc
	ifeq	ENGINE-16
CHUNKY		equ	0		; direct drawing into the 16-bit screen
LINE		equ	640		; bytes per line of the drawing's target
	else
CHUNKY		equ	1		; drawing into the chunky buffer
LINE		equ	320
	endc

	include	"falcon.i"
	include	"ikbd.i"
	include	"proto.i"
	ifd	ROT
SCL_BPP		equ	2-CHUNKY
SCL_LINE	equ	LINE
	include	"scale.i"
	endc

NLIGNES		equ	STRIP_Y1-STRIP_Y0+1
MAX_STEP		equ	4		; steps caught up at most per frame
WORST		equ	125		; (BENCH) step of the worst screen : ship 0 at scale 2.2 (s = $233)
REPEATS		equ	100

main:
	bsr	install_ikbd
	ifd	NO_FLOPPY		; (measure : the TOS skips the floppy handling at the VBL)
	move.w	#1,$43e.w		; flock
	endc
	ifd	VBL_BARE			; (measure : VBL reduced to the counters, like the game with the TOS cut off ;
	move.l	$70.w,vbl_tos		;  the screen is no longer changed by the TOS : measures only)
	move.l	#vbl_bare,$70.w
	endc
	move.l	a6,screen_front
	move.l	#SCR_SIZE,d0		; second screen (ST-RAM, same VGA margin)
	move.l	vga_margin,d1
	bsr	alloc_margin
	beq	.memoire
	move.l	d0,screen_back
	ifne	CHUNKY
	move.w	#3,-(sp)		; chunky buffer (320x200 bytes, any memory)
	move.l	#320*200,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq	.memoire
	move.l	d0,chunky
	endc
	ifne	SCREEN8
	move.l	palette_addr,a0		; palette : saved, then the game's (GAME.PAL)
	lea	pal_saved,a1
	move.w	#255,d0
.ps:	move.l	(a0)+,(a1)+
	dbra	d0,.ps
	bsr	vsync
	lea	payload+P_PAL8,a0
	move.l	palette_addr,a1
	move.w	#255,d0
.pp:	move.l	(a0)+,(a1)+
	dbra	d0,.pp
	endc
	ifd	ROT
	move.l	#payload+P_TRIG,scl_trig
	move.l	#payload+P_PAL16,scl_palette
	lea	scl_clip,a0		; clipping : the windows strip
	clr.w	(a0)+
	move.w	#STRIP_Y0,(a0)+
	move.w	#319,(a0)+
	move.w	#STRIP_Y1,(a0)+
	clr.w	scl_state
	clr.w	scl_flags
	endc
	move.l	screen_front,a1		; the whole cockpit in both screens
	bsr	set_cockpit
	move.l	screen_back,a1
	bsr	set_cockpit

	ifd	BENCH
	bsr	mesures
	bra	.over
	endc

	ifd	PROFILE_STEP		; (profile : step PROFILE_STEP rendered endlessly)
.pp:	move.w	#PROFILE_STEP,step
	move.l	screen_back,a0
	bsr	render
	bra.s	.pp
	endc

	ifd	FREEZE			; step FREEZE, then the frame stays until Esc
	ifd	SEQUENCE
	clr.w	step			; (steps 0 to FREEZE, alternate screens)
.su:	move.l	screen_back,a0
	bsr	render
	move.l	screen_front,d0
	move.l	screen_back,screen_front
	move.l	d0,screen_back
	cmp.w	#FREEZE,step
	beq.s	.seen
	bsr	logique
	bra.s	.su
.seen:	move.l	screen_front,a0
	else
	move.w	#FREEZE,step
	move.l	screen_back,a0
	bsr	render
	move.l	screen_back,a0
	endc
	bsr	show_screen
.freeze:	bsr	vsync
	tst.b	keys+KEY_ESC
	beq.s	.freeze
	bra	.over
	endc

	bsr	clock50
	move.l	d0,last
.loop:
	bsr	clock50		; ticks of 50 Hz elapsed (+ the rest) -> steps of 2 ticks
	move.l	d0,d1
	sub.l	last,d1
	move.l	d0,last
	add.l	rest,d1
	moveq	#1,d0
	and.l	d1,d0
	move.l	d0,rest
	lsr.l	#1,d1
	cmp.l	#MAX_STEP,d1
	bls.s	.np
	moveq	#MAX_STEP,d1
.np:	subq.w	#1,d1
	bmi.s	.render
.step:	bsr	logique
	dbra	d1,.step
	tst.b	keys+KEY_ESC
	bne.s	.over
.render:	move.l	screen_back,a0
	bsr	render
	move.l	screen_back,a0
	bsr	show_screen
	bsr	vsync
	move.l	screen_front,d0
	move.l	screen_back,screen_front
	move.l	d0,screen_back
	bra.s	.loop

.memoire:
	move.l	#msg_memory,exit_msg
	ifne	SCREEN8			; (16 bits : .exit follows directly)
	bra.s	.output
	endc
.over:
	ifne	SCREEN8
	lea	pal_saved,a0
	move.l	palette_addr,a1
	move.w	#255,d0
.pr:	move.l	(a0)+,(a1)+
	dbra	d0,.pr
	endc
.output:
	ifd	VBL_BARE
	move.l	vbl_tos,$70.w
	endc
	ifd	NO_FLOPPY
	clr.w	$43e.w
	endc
	bsr	remove_ikbd
	rts

	ifd	VBL_BARE
vbl_bare:
	addq.l	#1,$462.w		; _vbclock
	addq.l	#1,$466.w		; _frlock
	rte
	endc

; One logic step : the next step of the scenario (looping).
logique:
	move.w	step,d0
	addq.w	#1,d0
	cmp.w	#STEP,d0
	blo.s	.p
	moveq	#0,d0
.p:	move.w	d0,step
	rts

; Rendering of the state (step) into screen a0.
render:
	move.l	a0,screen_drawing
	ifne	CHUNKY
	move.l	chunky,target
	else
	move.l	a0,target
	endc
	ifd	DIRTY
	bsr	dirty_slot
	bsr	erase_dirty
	move.l	dirty_cur,a0
	clr.w	4(a0)			; (the rectangles of this frame will replace the old ones)
	else
	bsr	erase_strip
	endc
	bsr	stars
	bsr	ships
	ifd	DIRTY
	bsr	cockpit_dirty
	else
	bsr	cockpit_strip
	endc
	ifne	SCREEN8
	bsr	c2p_strip
	endc
	ifeq	ENGINE-816
	bsr	conv16_strip
	endc
	rts

; Windows strip to black (index 0 ; RGB565 0).
erase_strip:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	target,a0
	add.l	#(STRIP_Y1+1)*LINE,a0
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	sub.l	a1,a1
	sub.l	a2,a2
	sub.l	a3,a3
	sub.l	a4,a4
	move.w	#NLIGNES*LINE/48-1,-(sp)
.e:	movem.l	d0-d7/a1-a4,-(a0)
	subq.w	#1,(sp)
	bpl.s	.e
	addq.l	#2,sp
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; Stars (fixed in this prototype) : NSTARS points x, y, colour.
stars:
	movem.l	d0-d2/d7/a0-a1/a5,-(sp)
	lea	payload+P_STARS,a0
	lea	payload+P_PAL16,a5
	move.l	target,a1
	moveq	#NSTARS-1,d7
.e:	movem.w	(a0)+,d0-d2
	mulu	#LINE,d1
	ifne	CHUNKY
	add.w	d0,d1
	move.b	d2,(a1,d1.l)
	else
	ext.l	d0			; (y * 640 exceeds 65535 : 32-bit addition)
	add.l	d0,d1
	add.l	d0,d1
	move.w	(a5,d2.w*2),(a1,d1.l)
	endc
	dbra	d7,.e
	movem.l	(sp)+,d0-d2/d7/a0-a1/a5
	rts

; The NV ships of the current step (from the last to the first : ship 0, the closest when it
; fills the view, is drawn last).
ships:
	movem.l	d0-d7/a0-a6,-(sp)
	move.w	step,d0
	mulu	#NV*8,d0
	lea	payload+P_SCENARIO,a2
	add.l	d0,a2
	lea	NV*8(a2),a2
	moveq	#NV-1,d7
.v:	subq.l	#8,a2
	movem.w	(a2),d0-d3		; x, y, scale (8.8), image
	ifd	ROT
	ifne	CHUNKY			; (turned enlargement : 16 bits only)
	cmp.w	#$100,d2
	bhs	.droit
	endc
	movem.l	d0-d7/a0-a5,-(sp)	; turned (src/scale.i)
	move.w	d0,scl_x
	move.w	d1,scl_y
	move.w	d2,scl_s
	move.l	a2,d0			; angle : entry of P_ANGLES parallel to the scenario
	sub.l	#payload+P_SCENARIO,d0
	lsr.l	#2,d0
	lea	payload+P_ANGLES,a0
	move.w	(a0,d0.l),scl_angle
	ifd	ANGLE0
	clr.w	scl_angle		; (measure : without rotation, by rot_straight)
	endc
	move.l	target,scl_target
	lea	payload+P_IMAGES_R,a0
	move.l	(a0,d3.w*4),d3
	lea	payload,a0
	add.l	d3,a0
	bsr	scl_draw
	ifd	DIRTY
	tst.w	scl_nboite
	beq.s	.rv
	movem.w	scl_box,d0-d3		; box of the original + 1 pixel (the original can go out of it
	subq.w	#1,d0			; by one pixel ; at x = -1, it writes at the end of the previous
	bge.s	.r0			; line : edge of the screen -> the whole width)
	moveq	#0,d0
	move.w	#319,d2
.r0:	addq.w	#1,d2
	cmp.w	#319,d2
	ble.s	.r1
	moveq	#0,d0
	move.w	#319,d2
.r1:	subq.w	#1,d1
	cmp.w	#STRIP_Y0,d1
	bge.s	.r2
	move.w	#STRIP_Y0,d1
.r2:	addq.w	#1,d3
	cmp.w	#STRIP_Y1,d3
	ble.s	.r3
	move.w	#STRIP_Y1,d3
.r3:	bsr	note_rect
.rv:
	endc
	movem.l	(sp)+,d0-d7/a0-a5
	bra.s	.next
.droit:
	endc
	lea	payload+P_IMAGES,a0
	move.l	(a0,d3.w*4),d3
	lea	payload,a0
	add.l	d3,a0
	bsr	draw_ship
	ifd	DIRTY
	bsr	box_right
	endc
.next:	dbra	d7,.v
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; Ship scaled like the original (SUPERTM.DRV, without rotation : docs/analysis.md,
; tools-py/wc/scale.py), clipped to the strip and to the screen. a0 = image, d0.w = x, d1.w = y (hot
; spot on screen), d2.w = scale s (8.8). G, Ht : left and top extents (hot spot) ;
; X0 = x - (G*s >> 8), accx = -(G*s) & $ff ; Y0, accy the same ; column c covers
; X0 + [(c*s + accx) >> 8, ((c+1)*s + accx) >> 8[, line r the same. Keeps the registers.
draw_ship:
	movem.l	d0-d7/a0-a6,-(sp)
	move.w	d2,v_s
	move.w	4(a0),d4		; X0, accx
	mulu	d2,d4
	move.b	d4,d5
	neg.b	d5
	move.b	d5,v_accx
	lsr.l	#8,d4
	sub.w	d4,d0
	move.w	d0,v_x0
	move.w	6(a0),d4		; Y0, accy
	mulu	d2,d4
	moveq	#0,d5
	move.b	d4,d5
	neg.b	d5			; d5.l = accumulator of the lines (r*s + accy)
	lsr.l	#8,d4
	sub.w	d4,d1			; d1 = Y0
	moveq	#0,d6			; d6 = r
	moveq	#0,d2
	move.w	v_s,d2			; d2.l = s
.line:	move.l	d5,d3			; ya = Y0 + acc >> 8
	lsr.l	#8,d3
	add.w	d1,d3
	add.l	d2,d5
	move.l	d5,d4			; yb = Y0 + (acc + s) >> 8
	lsr.l	#8,d4
	add.w	d1,d4
	cmp.w	#STRIP_Y1,d3		; (the lines go down : beyond the strip, done)
	bgt.s	.over
	cmp.w	#STRIP_Y0,d3
	bge.s	.y0
	move.w	#STRIP_Y0,d3
.y0:	cmp.w	#STRIP_Y1+1,d4
	ble.s	.y1
	move.w	#STRIP_Y1+1,d4
.y1:	sub.w	d3,d4			; screen lines of line r
	ble.s	.lsuiv
	subq.w	#1,d4
.rep:	bsr.s	line_ship		; (a0 image, d6 = r, d3 = y)
	addq.w	#1,d3
	dbra	d4,.rep
.lsuiv:	addq.w	#1,d6
	cmp.w	2(a0),d6
	blo.s	.line
.over:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; Line r (d6) of image a0 at screen line y (d3), with v_x0, v_accx, v_s. Keeps the
; registers.
line_ship:
	movem.l	d0-d7/a0-a5,-(sp)
	move.l	target,a1
	mulu	#LINE,d3
	add.l	d3,a1			; a1 = screen line
	lea	payload+P_PAL16,a5
	add.w	d6,d6
	move.w	8(a0,d6.w),d6
	lea	(a0,d6.w),a2		; segments of the line
	move.w	(a2)+,d5
	subq.w	#1,d5
	bmi	.f
	move.b	v_s+1,d2		; d2.b = fraction of s, d3.w = integer part
	moveq	#0,d3
	move.b	v_s,d3
.seg:	move.w	(a2)+,d0		; sx
	move.w	(a2)+,d7		; n
	move.l	a2,a3			; pixels
	move.w	d7,d4
	addq.w	#1,d4
	and.w	#-2,d4
	add.w	d4,a2
	mulu	v_s,d0			; acc = sx*s + accx
	moveq	#0,d4
	move.b	v_accx,d4
	add.l	d4,d0
	move.b	d0,d1			; d1.b = fraction
	lsr.l	#8,d0
	add.w	v_x0,d0			; d0 = first screen column
	subq.w	#1,d7
	bmi.s	.sf
	; end of the segment = d0 + ((n*s + fraction) >> 8) : inside the screen -> fast path
	move.w	d7,d4
	addq.w	#1,d4
	mulu	v_s,d4
	moveq	#0,d6
	move.b	d1,d6
	add.l	d6,d4
	lsr.l	#8,d4
	add.w	d0,d4			; d4 = end (excluded)
	tst.w	d0
	bmi.s	.slow
	cmp.w	#320,d4
	bgt.s	.slow
	ifne	CHUNKY
	lea	(a1,d0.w),a4
.px:	move.b	(a3)+,d6
	moveq	#0,d4
	add.b	d2,d1			; X = carry of the fraction
	addx.w	d3,d4			; pixels to write = integer part + carry
	subq.w	#1,d4
	bmi.s	.pn
.pr:	move.b	d6,(a4)+
	dbra	d4,.pr
.pn:	dbra	d7,.px
	else
	lea	(a1,d0.w*2),a4
	moveq	#0,d6
.px:	move.b	(a3)+,d6
	moveq	#0,d4
	add.b	d2,d1
	addx.w	d3,d4
	subq.w	#1,d4
	bmi.s	.pn			; (pixel skipped : colour not converted)
	move.w	(a5,d6.w*2),d0		; colour
.pr:	move.w	d0,(a4)+
	dbra	d4,.pr
.pn:	dbra	d7,.px
	endc
.sf:	dbra	d5,.seg
.f:	movem.l	(sp)+,d0-d7/a0-a5
	rts
	; segment overflowing the screen : each pixel tested (d0 = current column)
.slow:	moveq	#0,d6
.lp:	move.b	(a3)+,d6
	moveq	#0,d4
	add.b	d2,d1
	addx.w	d3,d4
	subq.w	#1,d4
	bmi.s	.ln
.lr:	cmp.w	#320,d0
	bhs.s	.lx			; (unsigned : < 0 or >= 320)
	ifne	CHUNKY
	move.b	d6,(a1,d0.w)
	else
	move.w	(a5,d6.w*2),(a1,d0.w*2)
	endc
.lx:	addq.w	#1,d0
	dbra	d4,.lr
.ln:	dbra	d7,.lp
	bra.s	.sf

; Opaque parts of the cockpit in the strip, on top of space : segments y, x, n, pixels.
cockpit_strip:
	movem.l	d0-d7/a0-a1/a5,-(sp)
	lea	payload+P_COCK_STRIP,a0
	lea	payload+P_PAL16,a5
	move.w	(a0)+,d7
	subq.w	#1,d7
.s:	movem.w	(a0)+,d0-d2		; y, x, n
	move.l	target,a1
	mulu	#LINE,d0
	add.l	d0,a1
	ifne	CHUNKY
	add.w	d1,a1
	else
	add.w	d1,a1
	add.w	d1,a1
	endc
	moveq	#1,d3
	and.w	d2,d3			; padding byte if n is odd
	subq.w	#1,d2
	ifne	CHUNKY
.c:	move.b	(a0)+,(a1)+
	dbra	d2,.c
	else
	moveq	#0,d6
.c:	move.b	(a0)+,d6
	move.w	(a5,d6.w*2),(a1)+
	dbra	d2,.c
	endc
	add.w	d3,a0
	dbra	d7,.s
	movem.l	(sp)+,d0-d7/a0-a1/a5
	rts


	ifd	DIRTY
; Dirty rectangles (-DDIRTY=1, 16 bits). Each screen (two slots, recognised by their
; address) keeps the rectangles where ships were drawn the last time it was used.
; Outside these rectangles, the strip is already right (black windows, fixed stars, cockpit) : we
; only clear the windows of these rectangles (P_WINDOWS), and the cockpit (already in
; RGB565, P_COCK16) is only set again in the rectangles of the current frame. Rendering identical to the full
; clearing (scripts : SEQUENCE + comparison of the captures). Stars under the opaque cockpit : removed
; from the data (never visible, but no longer covered at each frame).
DIRTY_MAX	equ	8
SLOT_T		equ	6+DIRTY_MAX*8

; -> dirty_cur : slot of the target screen (address.l, number.w, rectangles x0, y0, x1, y1)
dirty_slot:
	lea	dirty_slots,a0
	move.l	target,d0
	cmp.l	(a0),d0
	beq.s	.ok
	cmp.l	SLOT_T(a0),d0
	beq.s	.o1
	tst.l	(a0)			; new screen (cockpit set, black windows) : empty list
	beq.s	.n
	lea	SLOT_T(a0),a0
.n:	move.l	d0,(a0)
	clr.w	4(a0)
	bra.s	.ok
.o1:	lea	SLOT_T(a0),a0
.ok:	move.l	a0,dirty_cur
	rts

; d0-d3 = rectangle (x0, y0, x1, y1, inside the strip) -> list of the current frame ; a rectangle
; that overlaps another is merged with it (bounding box), so as never to clear or
; set again the same pixels twice. Modifies d0-d4, a0, a1.
note_rect:
.re:	move.l	dirty_cur,a0
	move.w	4(a0),d4
	lea	6(a0),a1
	bra.s	.c_
.c:	cmp.w	4(a1),d0		; overlap : r.x1 >= x0, r.x0 <= x1, r.y1 >= y0, r.y0 <= y1
	bgt.s	.n
	cmp.w	(a1),d2
	blt.s	.n
	cmp.w	6(a1),d1
	bgt.s	.n
	cmp.w	2(a1),d3
	blt.s	.n
	cmp.w	(a1),d0			; merge : bounding box
	ble.s	.f0
	move.w	(a1),d0
.f0:	cmp.w	2(a1),d1
	ble.s	.f1
	move.w	2(a1),d1
.f1:	cmp.w	4(a1),d2
	bge.s	.f2
	move.w	4(a1),d2
.f2:	cmp.w	6(a1),d3
	bge.s	.f3
	move.w	6(a1),d3
.f3:	subq.w	#1,4(a0)		; r is removed (replaced by the last one), and we start again
	move.w	4(a0),d4
	lsl.w	#3,d4
	move.l	6(a0,d4.w),(a1)
	move.l	10(a0,d4.w),4(a1)
	bra.s	.re
.n:	addq.l	#8,a1
.c_:	dbra	d4,.c
	move.w	4(a0),d4
	cmp.w	#DIRTY_MAX,d4
	bhs.s	.full
	addq.w	#1,4(a0)
	lsl.w	#3,d4
	lea	6(a0,d4.w),a0
	movem.w	d0-d3,(a0)
	rts
.full:	lea	6+(DIRTY_MAX-1)*8(a0),a0	; (too many rectangles : the last one becomes the strip)
	clr.w	(a0)+
	move.w	#STRIP_Y0,(a0)+
	move.w	#319,(a0)+
	move.w	#STRIP_Y1,(a0)
	rts

; Box of a straight ship (draw_ship) : (a2) = x, y, scale, image ; X0 = x - (G x s
; >> 8), width (L x s >> 8) + 1, the same in y ; limited to the strip. Keeps the registers.
box_right:
	movem.l	d0-d7/a0,-(sp)
	movem.w	(a2),d0-d3
	lea	payload+P_IMAGES,a0
	move.l	(a0,d3.w*4),d3
	lea	payload,a0
	add.l	d3,a0
	move.w	4(a0),d4		; x0
	mulu	d2,d4
	lsr.l	#8,d4
	sub.w	d4,d0
	move.w	(a0),d5			; x1 = x0 + (L x s >> 8) + 1
	mulu	d2,d5
	lsr.l	#8,d5
	add.w	d0,d5
	addq.w	#1,d5
	move.w	6(a0),d4		; y0
	mulu	d2,d4
	lsr.l	#8,d4
	sub.w	d4,d1
	move.w	2(a0),d6		; y1
	mulu	d2,d6
	lsr.l	#8,d6
	add.w	d1,d6
	addq.w	#1,d6
	move.w	d5,d2
	move.w	d6,d3
	tst.w	d0
	bge.s	.c0
	moveq	#0,d0
.c0:	cmp.w	#STRIP_Y0,d1
	bge.s	.c1
	move.w	#STRIP_Y0,d1
.c1:	cmp.w	#319,d2
	ble.s	.c2
	move.w	#319,d2
.c2:	cmp.w	#STRIP_Y1,d3
	ble.s	.c3
	move.w	#STRIP_Y1,d3
.c3:	cmp.w	d0,d2
	blt.s	.f
	cmp.w	d1,d3
	blt.s	.f
	bsr	note_rect
.f:	movem.l	(sp)+,d0-d7/a0
	rts

; Clear the windows of the rectangles of the slot (previous drawing in this screen).
erase_dirty:
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	dirty_cur,a6
	move.w	4(a6),d7
	addq.l	#6,a6
	moveq	#0,d6
	lea	payload+P_WINDOWS,a0
	move.l	target,a5
	bra	.r_
.r:	movem.w	(a6)+,d0-d3		; x0, y0, x1, y1
	move.w	d1,d4
	mulu	#LINE,d4
	lea	(a5,d4.l),a2		; line y0
.y:	move.w	d1,d4
	sub.w	#STRIP_Y0,d4
	add.w	d4,d4
	move.w	(a0,d4.w),d4
	lea	(a0,d4.w),a1		; windows of the line
	move.w	(a1)+,d5
	bra.s	.v_
.v:	movem.w	(a1)+,d4/a4		; x, n (a4 : n, extended)
	add.w	d4,a4
	subq.w	#1,a4			; end of the window
	cmp.w	d0,d4
	bge.s	.a
	move.w	d0,d4			; start : max(x, x0)
.a:	exg	d4,a4			; (d4 = end, a4 = start)
	cmp.w	d2,d4
	ble.s	.b
	move.w	d2,d4			; end : min(end, x1)
.b:	sub.w	a4,d4			; count - 1
	bmi.s	.v_
	lea	(a2,a4.w*2),a3
	addq.w	#1,d4
	lsr.w	#1,d4
	bcc.s	.p
	move.w	d6,(a3)+
.p:	subq.w	#1,d4
	bmi.s	.v_
.l:	move.l	d6,(a3)+
	dbra	d4,.l
.v_:	dbra	d5,.v
	lea	LINE(a2),a2
	addq.w	#1,d1
	cmp.w	d3,d1
	ble.s	.y
.r_:	dbra	d7,.r
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; Cockpit (RGB565) set again in the rectangles of the current frame.
cockpit_dirty:
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	dirty_cur,a6
	move.w	4(a6),d7
	addq.l	#6,a6
	lea	payload+P_COCK16,a0
	move.l	target,a5
	bra	.r_
.r:	movem.w	(a6)+,d0-d3
	move.w	d1,d4
	mulu	#LINE,d4
	lea	(a5,d4.l),a2
.y:	move.w	d1,d4
	sub.w	#STRIP_Y0,d4
	add.w	d4,d4
	move.w	(a0,d4.w),d4
	lea	(a0,d4.w),a1		; segments of the line
	move.w	(a1)+,d5
	bra.s	.s_
.s:	move.w	(a1)+,d4		; x
	move.w	(a1)+,d6		; n
	move.l	a1,a3			; colours
	add.w	d6,a1
	add.w	d6,a1			; next segment
	add.w	d4,d6
	subq.w	#1,d6			; end
	cmp.w	d2,d6
	ble.s	.b
	move.w	d2,d6			; min(end, x1)
.b:	cmp.w	d0,d4
	bge.s	.a
	move.w	d0,a4			; start < x0 : we advance in the colours
	sub.w	d4,a4
	add.w	a4,a3
	add.w	a4,a3
	move.w	d0,d4
.a:	sub.w	d4,d6			; count - 1
	bmi.s	.s_
	lea	(a2,d4.w*2),a4
	addq.w	#1,d6
	lsr.w	#1,d6			; in longs
	bcc.s	.p
	move.w	(a3)+,(a4)+
.p:	subq.w	#1,d6
	bmi.s	.s_
.c:	move.l	(a3)+,(a4)+
	dbra	d6,.c
.s_:	dbra	d5,.s
	lea	LINE(a2),a2
	addq.w	#1,d1
	cmp.w	d3,d1
	ble.s	.y
.r_:	dbra	d7,.r
	movem.l	(sp)+,d0-d7/a0-a6
	rts
	endc

; Whole cockpit (320x200, transparent = black) into screen a1.
set_cockpit:
	movem.l	d0-d7/a0-a6,-(sp)
	lea	payload+P_COCKPIT,a0
	ifne	SCREEN8
	move.w	#320*200/32,c2p_n
	bsr	c2p_block
	else
	lea	payload+P_PAL16,a5
	move.l	#320*200-1,d7
	moveq	#0,d6
.c:	move.b	(a0)+,d6
	move.w	(a5,d6.w*2),(a1)+
	subq.l	#1,d7
	bpl.s	.c
	endc
	movem.l	(sp)+,d0-d7/a0-a6
	rts

	ifne	SCREEN8
; Windows strip : chunky buffer -> planes of the screen being drawn.
c2p_strip:
	movem.l	d0-d7/a0-a6,-(sp)
	move.l	target,a0
	add.l	#STRIP_Y0*320,a0
	move.l	screen_drawing,a1
	add.l	#STRIP_Y0*320,a1
	move.w	#NLIGNES*320/32,c2p_n
	bsr.s	c2p_block
	movem.l	(sp)+,d0-d7/a0-a6
	rts

; c2p_n times 32 pixels from a0 (chunky) -> 2 groups of 16 pixels at a1 (interleaved planes).
; Modifies d0-d7/a0-a1/a6.
c2p_block:
.l:
	include	"c2p8.i"
	lea	32(a1),a1
	subq.w	#1,c2p_n
	bne	.l
	rts
	endc

	ifeq	ENGINE-816
; Windows strip : chunky buffer -> 16-bit screen being drawn (index -> RGB565).
conv16_strip:
	movem.l	d0-d7/a0-a1/a5,-(sp)
	move.l	target,a0
	add.l	#STRIP_Y0*320,a0
	move.l	screen_drawing,a1
	add.l	#STRIP_Y0*640,a1
	lea	payload+P_PAL16,a5
	move.w	#NLIGNES*320/4-1,d7
	moveq	#0,d0
.c:	move.l	(a0)+,d1		; 4 pixels per read
	rol.l	#8,d1
	move.b	d1,d0
	move.w	(a5,d0.w*2),(a1)+
	rol.l	#8,d1
	move.b	d1,d0
	move.w	(a5,d0.w*2),(a1)+
	rol.l	#8,d1
	move.b	d1,d0
	move.w	(a5,d0.w*2),(a1)+
	rol.l	#8,d1
	move.b	d1,d0
	move.w	(a5,d0.w*2),(a1)+
	dbra	d7,.c
	movem.l	(sp)+,d0-d7/a0-a1/a5
	rts
	endc

	ifd	BENCH
; Each stage repeated over the STEP steps of the scenario (200 Hz counter, $4ba), then the full
; rendering ; results (tenths of ms per frame) in the exit message (console).
mesures:
	move.w	#1,exit_wait	; (real machine : the time to read the result)
	lea	wctext,a0
	move.l	a0,exit_msg
	lea	t_title,a1
	bsr	copy_str
	move.l	screen_back,screen_drawing
	ifne	CHUNKY
	move.l	chunky,target
	else
	move.l	screen_back,target
	endc
	ifd	DIRTY
	move.l	a0,-(sp)		; (a0 : text)
	bsr	dirty_slot		; (isolated stages : rectangles of the previous stage)
	move.l	(sp)+,a0
	endc
	lea	stages,a2
.e:	move.l	(a2)+,d0
	beq.s	.pire
	move.l	d0,a3			; routine
	move.l	(a2)+,a1		; name
	bsr	copy_str
	move.l	a0,-(sp)		; (a0 : text)
	clr.w	step
	move.l	$4ba.w,d6
.p:	move.l	screen_back,a0
	jsr	(a3)
	bsr	logique
	tst.w	step
	bne.s	.p
	move.l	$4ba.w,d0
	move.l	(sp)+,a0
	sub.l	d6,d0
	mulu	#50,d0			; ticks of 5 ms -> tenths of ms per frame
	divu	#STEP,d0
	and.l	#$ffff,d0
	divu	#10,d0
	move.l	d0,d5
	bsr	utoa
	move.b	#',',(a0)+
	swap	d5
	add.b	#'0',d5
	move.b	d5,(a0)+
	lea	t_ms,a1
	bsr	copy_str
	bra.s	.e
.pire:	lea	stages_worst,a2		; the worst step (close ship at scale 2.2), REPEATS times
.e2:	move.l	(a2)+,d0
	beq.s	.f
	move.l	d0,a3
	move.l	(a2)+,a1
	move.l	(a2)+,a4		; step measured
	bsr	copy_str
	move.l	a0,-(sp)
	move.w	#REPEATS-1,d7
	move.l	$4ba.w,d6
.p2:	move.w	a4,step
	move.l	screen_back,a0
	jsr	(a3)
	dbra	d7,.p2
	move.l	$4ba.w,d0
	move.l	(sp)+,a0
	sub.l	d6,d0
	mulu	#50,d0
	divu	#REPEATS,d0
	and.l	#$ffff,d0
	divu	#10,d0
	move.l	d0,d5
	bsr	utoa
	move.b	#',',(a0)+
	swap	d5
	add.b	#'0',d5
	move.b	d5,(a0)+
	lea	t_ms,a1
	bsr	copy_str
	bra.s	.e2
.f:	clr.b	(a0)
	rts

copy_str:	move.b	(a1)+,(a0)+
	bne.s	copy_str
	subq.l	#1,a0
	rts

	section	data
	ifd	DIRTY
stages:	dc.l	erase_dirty,t_eff
	else
stages:	dc.l	erase_strip,t_eff
	endc
	dc.l	stars,t_eto
	dc.l	ships,t_vai
	ifd	DIRTY
	dc.l	cockpit_dirty,t_coc
	else
	dc.l	cockpit_strip,t_coc
	endc
	ifne	SCREEN8
	dc.l	c2p_strip,t_c2p
	endc
	ifeq	ENGINE-816
	dc.l	conv16_strip,t_c16
	endc
	dc.l	render,t_tot
	dc.l	0
stages_worst:
	dc.l	ships,t_vai_p,WORST
	dc.l	render,t_tot_p,WORST
	ifd	ROT
	dc.l	ships,t_vai_r,WORST_R
	dc.l	render,t_tot_r,WORST_R
	endc
	dc.l	0
	ifeq	ENGINE-8
t_title:	dc.b	"MEASURE engine 8 bits (chunky + c2p), ms per frame :",13,10,0
	endc
	ifeq	ENGINE-816
t_title:	dc.b	"MEASURE engine chunky 8 bits + conversion 16 bits, ms per frame :",13,10,0
	endc
	ifeq	ENGINE-16
t_title:	dc.b	"MEASURE engine 16 bits (true color), ms per frame :",13,10,0
	endc
t_eff:	dc.b	"MEASURE  clearing the strip    : ",0
t_eto:	dc.b	"MEASURE  stars                 : ",0
t_vai:	dc.b	"MEASURE  ships                 : ",0
t_coc:	dc.b	"MEASURE  cockpit in the strip  : ",0
t_c2p:	dc.b	"MEASURE  chunky -> planes      : ",0
t_c16:	dc.b	"MEASURE  chunky -> 16 bits     : ",0
t_tot:	dc.b	"MEASURE  full rendering        : ",0
t_vai_p:	dc.b	"MEASURE  ships, worst step     : ",0
t_tot_p:	dc.b	"MEASURE  full rendering, worst : ",0
t_vai_r:	dc.b	"MEASURE  ships, step WORST_R   : ",0
t_tot_r:	dc.b	"MEASURE  full rendering, WORST_R: ",0
t_ms:	dc.b	" ms",13,10,0
	section	bss
wctext:	ds.b	1024
	endc

	section	data
msg_memory:	dc.b	"Not enough memory",13,10,0
	even
payload:	incbin	"proto.bin"
	even

	section	bss
screen_front:	ds.l	1
screen_back:	ds.l	1
screen_drawing:	ds.l	1		; screen being drawn
target:		ds.l	1
	ifd	VBL_BARE
vbl_tos:	ds.l	1
	endc
	ifd	DIRTY
dirty_cur:	ds.l	1
dirty_slots:	ds.b	2*SLOT_T
	endc		; where we draw : chunky buffer (8 bits) or the screen (16 bits)
chunky:		ds.l	1
last:	ds.l	1
rest:		ds.l	1		; tick of 50 Hz not yet used (steps of 2 ticks)
step:		ds.w	1		; state : step of the scenario
c2p_n:		ds.w	1
v_s:		ds.w	1		; (draw_ship) scale 8.8
v_x0:		ds.w	1
v_accx:		ds.b	1
		even
pal_saved:	ds.l	256
