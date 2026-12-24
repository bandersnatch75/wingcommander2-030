#!/usr/bin/env python3
# Display of the flight in 68030 (src/pilots.i, text.i, cockpit.i, instruments.i, departure.i, with the
# logic : flight.i, ia.i, combat.i, loop.i, mission.i, and scale.i in 8 bits) executed in
# Unicorn and compared with the world of the Falcon in Python (world.py) : same starting state (the player's
# WC.EXE), same inputs ; after the TrainSim stage then after each turn : DGROUP (68000 order,
# state68.convert), screen and buffer of the view (index), far heap, DAC.
#   aff68.py [OPPONENT [TURNS [SEED]]] [-i FILE.png] (screen of the 68030 at the end ; OPPONENT :
#   0 to 3, or c : campaign mission, world.CAMPAIGN) ; SKIP=n : one
#   frame every n turns (turns without a frame : m.skip / disp_skip on both sides) ; NAV=n : every n
#   turns, player placed near the chosen navigation point (660D : arrival 0x22bb7) ; RADIO=n : every
#   n turns, radio message waiting (D236 + k) for a random ship (0x26230). Clock of
#   the original (84B4, ticks of 60 Hz) : 2.4 per turn, like VOL.PRG. NAV_CASE=n (campaign) : after
#   the stage, n arrivals at a navigation point (0x22bb7) called directly on forced states
#   (point, chosen, visited, group, ships of the point, mode 10, force), then the right screen
#   redrawn (0x24a1f, two images : blinking), compared with the model. BRIEFING=1 (campaign) : after
#   the stage, the lines of the briefing (briefing.py), one by one.
#   Campaign, end of the flight with AE = 4 : the death (mission.F_3b300 / death.i), its images, the state and the steps
#   of the fade (mission.fade) compared. CINE=folder : also the different images (both) ;
#   RANGES=1 : ranges of the gaps of the DGROUP. EJECT=n : Ctrl E at turn n ; end of the flight with AE = 2 :
#   the ejection (mission.F_3b960 / ejection.i), 0x249ea, the pilot lost (AE = 3 : F_3be82), compared ;
#   LOST=1 : AE = 3 forced after 0x249ea (the pilot is lost). LANDING=n : at turn n, player in front of the
#   carrier (check_ia -l) ; end of the flight with AE = 1 : the landing (mission.F_3c22e / landing.i),
#   the debriefing, the end of the mission ; SERIES_END=n : last mission of the series, n accumulated points ;
#   WINGMAN_DEAD=p : wingman p dead during the mission (then his funeral) ; OFFICE=2FFA=1,... : words of the
#   DGROUP written at the landing (2FFA = 1 : the colonel's office after the debriefing, its conditions). Death of the player (AE = 4) :
#   then the end of the mission (0x3f63c) and the funeral (funeral.py / funeral.i).
# Raw binary (a single section, at $1000) in build/u68/ ; images.bin : make_images.py.
import random
import struct
import subprocess
import sys
from pathlib import Path

from unicorn import Uc, UcError, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_WRITE
from unicorn.m68k_const import (UC_CPU_M68K_M68030, UC_M68K_REG_A5, UC_M68K_REG_A7,
                                UC_M68K_REG_D0, UC_M68K_REG_PC)

sys.path.insert(0, str(Path(__file__).parent))
import state68  # noqa: E402
import start_state  # noqa: E402
import ia  # noqa: E402
import mission  # noqa: E402
import world  # noqa: E402
import test_ia68  # noqa: E402
import flight  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "build/u68"
MODULES = ["flight.i", "ia.i", "combat.i", "loop.i", "mission.i", "asteroids.i", "scale.i", "pilots.i",
           "text.i", "cockpit.i", "instruments.i", "departure.i", "navmap.i", "briefing.i", "autopilot.i", "death.i", "ejection.i", "landing.i", "debriefing.i", "mission_end.i", "funeral.i", "title_menu.i", "trainsim.i", "bar.i", "barracks.i", "savegame.i", "radio.i", "intro.i", "attract.i", "ending.i"]
SYMS = ["disp_cine", "disp_fade_seen", "disp_images", "disp_screen", "disp_view", "disp_heap", "disp_map", "disp_dac", "si_6e29",
        "nm_code", "disp_script", "disp_near", "disp_far", "disp_skip", "flight_fast", "map_request", "ems_on",
        "snd_n68", "snd_log68"] + (["instr_half"] if "INSTR_HALF" in __import__("os").environ.get("DEFS", "") else [])
DGROUP, SCREEN, VIEW, HEAP, MAP, IMAGES, SCRIPT = (0x200000, 0x210000, 0x220000, 0x230000,
                                                  0x240000, 0x300000, 0xE00000)
STACK, RETURN = 0xFFFF0, 0xF00
OPS = {"init": 0, "stage": 1, "turn": 2, "mission": 3, "briefing": 4, "step": 5, "death": 6, "ejection": 7, "lost": 8, "landing": 9,
       "debrief_start": 10, "debrief_rep": 11, "debrief_end": 12,
       "fm_before": 13, "fm_after": 14, "fm_end": 15, "fu_start": 16, "fu_cer": 17, "fu_end": 18, "fm_next": 19,
       "map_start": 20, "map_draw": 21, "map_event": 22, "map_finish": 23, "turn_rest": 24,
       "fm_between": 25, "office_start": 26, "office_end": 27, "medal_start": 28, "medal_end": 29,
       "cine_start": 30, "cine_title_end": 31, "cine_end": 32, "en_victory": 33, "en_defeat": 34,
       "en_credits": 35}

ENTRY_CODE = """
	org	$1000
	bra.w	disp_entry
	dc.l	{syms}
; d0 = operation : 0 init (init_display, init_screen), 1 TrainSim stage, 2 loop turn,
; 3 campaign mission (world.CAMPAIGN), 4 line d1 of the briefing of the prepared mission (0 : screen
; cleared first), 5 one step of the briefing (brief_step -> d0)
disp_cine:				; (image of a cinematic : CINE=folder)
	rts
disp_fade:				; (fade of the death : each step compared with mission.fade)
	movem.l	d0-d7/a0-a4,-(sp)
	bsr	fade_start
	bsr	disp_fade_seen		; (start)
.l:	bsr	fade_step
	beq.s	.f
	bsr	disp_fade_seen
	bra.s	.l
.f:	movem.l	(sp)+,d0-d7/a0-a4
	rts
disp_fade_seen:
	rts
disp_entry:
	move.l	sp,nm_sp
	move.l	#.r,nm_return
	clr.w	nm_code
	move.l	#.sound,hook_sound
	move.l	#.snd,hook_snd
	move.l	#disp_hook,hook_display
	move.l	#disp_hook_r,hook_fast
	move.l	#disp_cine,hook_image
	move.l	#disp_fade,hook_fade
	move.l	#.ent,hook_entry
	tst.w	d0
	bne.s	.e
	bsr	flight_factors_ready
	bsr	init_display
	bsr	init_screen
	move.w	$8501(a5),si_6e29
	rts
.e:	cmp.w	#20,d0			; navigation map in flight (navmap.i)
	blt	.e19
	beq	map_fl_start
	cmp.w	#21,d0
	beq	map_fl_draw
	cmp.w	#22,d0
	bne.s	.e23
	move.w	d1,d0			; (d1 = class << 8 | code)
	lsr.w	#8,d0
	and.w	#$ff,d1
	bra	map_fl_event
.e23:	cmp.w	#23,d0
	beq	map_fl_finish
	cmp.w	#25,d0
	beq	fm_between		; (after the end of the mission : date, TrainSim of the other pilots)
	cmp.w	#26,d0
	beq	office_start		; (the colonel's office : 0x35e33)
	cmp.w	#27,d0
	beq	office_end
	cmp.w	#28,d0
	bne.s	.e29
	move.w	d1,d0			; (the medal ceremony : 0x33511, d1 = the medal)
	bra	medal_start
.e29:	cmp.w	#29,d0
	beq	medal_end
	cmp.w	#30,d0
	bne.s	.e31
	move.w	d1,d0			; (the cinematic : 0x4847b, d1 = c x 256 + v)
	lsr.w	#8,d0
	and.w	#$ff,d1
	bra	cine_start
.e31:	cmp.w	#31,d0
	beq	cine_title_end
	cmp.w	#32,d0
	beq	cine_end
	cmp.w	#33,d0
	beq	en_victory
	cmp.w	#34,d0
	beq	en_defeat
	cmp.w	#35,d0
	bne.s	.e36
	move.w	d1,d0			; (the credits : d1 = with fireworks)
	bra	en_credits
.e36:
	bra	loop_turn_rest
.e19:	cmp.w	#19,d0
	bne.s	.e15
	bra	fm_next
.e15:	cmp.w	#15,d0
	bne.s	.e16
	bra	F_3f63c
.e16:	cmp.w	#16,d0
	bne.s	.e17
	move.w	d1,d0
	bra	fu_start
.e17:	cmp.w	#17,d0
	bne.s	.e18
	bra	fu_ceremony
.e18:	cmp.w	#18,d0
	bne.s	.e13
	bra	fu_volleys
.e13:	cmp.w	#13,d0
	bne.s	.e14
	bra	fm_before_debrief
.e14:	cmp.w	#14,d0
	bne.s	.e10
	move.w	d1,d0
	bra	fm_after_debrief
.e10:	cmp.w	#10,d0
	bne.s	.e11
	move.w	d1,d0			; (debriefing : d1 = series << 8 | number)
	lsr.w	#8,d0
	and.w	#$ff,d1
	bra	debrief_start
.e11:	cmp.w	#11,d0
	bne.s	.e12
	move.w	d1,d0
	bra	debrief_reply
.e12:	cmp.w	#12,d0
	bne.s	.e9
	bra	debrief_end
.e9:	cmp.w	#9,d0
	bne.s	.e8
	bra	F_landing		; (landing : 0x3f459, 0x3c22e)
.e8:	cmp.w	#8,d0
	bne.s	.e7
	bra	F_3be82			; (pilot lost)
.e7:	cmp.w	#7,d0
	bne.s	.e6
	bsr	F_3b960			; (ejection, then 0x249ea : pilot rescued or lost)
	bra	F_249ea
.e6:	cmp.w	#6,d0
	bne.s	.e5
	bra	F_3b300
.e5:	cmp.w	#5,d0
	bne.s	.e4
	bra	brief_step
.e4:	cmp.w	#4,d0
	bne.s	.e0
	move.w	d1,-(sp)
	bne.s	.b0
	moveq	#{series},d0
	moveq	#{num},d1
	bsr	brief_prepare
	bsr	brief_start
.b0:	moveq	#{series},d0
	moveq	#{num},d1
	bsr	brief_mission
	move.w	(sp)+,d0
	bra	brief_play
.e0:	cmp.w	#3,d0
	bne.s	.e1
	moveq	#{series},d0
	moveq	#{num},d1
	bra	F_mission
.e1:	cmp.w	#1,d0
	bne.s	.t
	bra	F_stage_trainsim
.t:	bra	loop_turn
.r:	rts
.sound:	moveq	#0,d0
	rts
.snd:	movem.l	d6/a1,-(sp)		; (the sound's calls logged : d0-d5, a0 ; handle 0 ; 0x8465 if 654)
	cmp.l	#$8465,d0
	bne.s	.sl
	tst.w	$654(a5)
	beq.s	.sn
.sl:	move.l	snd_n68,d6
	cmp.l	#512,d6
	bhs.s	.sn
	lsl.l	#5,d6
	lea	snd_log68,a1
	add.l	d6,a1
	movem.l	d0-d5/a0,(a1)
	addq.l	#1,snd_n68
.sn:	movem.l	(sp)+,d6/a1
	cmp.l	#$7f2e,d0		; (with a card : the piece over at once, like the world)
	bne.s	.s0
	moveq	#1,d0
	tst.w	$772c(a5)
	bne.s	.s1
.s0:	moveq	#0,d0
.s1:	rts
.ent:	move.l	disp_script,a1		; (like IAT : scripted inputs)
	cmp.w	#ENT_KEYBOARD,d0
	bne.s	.p
	move.l	(a1)+,(a0)
	moveq	#0,d0
	bra.s	.f
.p:	cmp.w	#ENT_PEEK,d0
	beq.s	.ev
	cmp.w	#ENT_POLL,d0
	bne.s	.x
.ev:	move.l	(a1)+,(a0)+
	move.l	(a1)+,(a0)+
	move.l	(a1)+,(a0)+
	move.l	(a1)+,(a0)+
	move.w	-16(a1),d0
	bra.s	.f
.x:	cmp.w	#ENT_STATE,d0
	bne.s	.j
	move.w	(a1)+,d0
	bra.s	.f
.j:	moveq	#0,d0
	rts
.f:	move.l	a1,disp_script
	rts
"""


def no_sections(f, bss):
    out, in_bss = [], False
    for line in Path(f).read_text().splitlines():
        if line.startswith("\tsection"):
            in_bss = "bss" in line
            continue
        if line.startswith("\tinclude\t"):
            out += no_sections(ROOT / "src" / line.split('"')[1], bss)
            continue
        (bss if in_bss else out).append(line)
    return out


def assemble():
    FOLDER.mkdir(parents=True, exist_ok=True)
    bss = ["disp_script:\tds.l\t1", "snd_n68:\tds.l\t1", "snd_log68:\tds.b\t512*32",
           "campaign_num:\tds.w\t1", "speed_limiter:\tds.b\t1", "cheat_invul:\tds.b\t1"]
    body = []
    for m in MODULES:
        body += no_sections(ROOT / "src" / m, bss)
    defs = "".join(f"{d.split('=')[0]}\tequ\t{d.split('=')[1] if '=' in d else 1}\n"
                   for d in __import__("os").environ.get("DEFS", "").split(",") if d)   # (NAME or NAME=value)
    src = (defs + "DISPLAY\tequ\t1\nSCL_BPP\tequ\t1\nSCL_LINE\tequ\t320\n"
           + ENTRY_CODE.format(syms=",".join(SYMS), series=world.CAMPAIGN[0], num=world.CAMPAIGN[1]) + "\n".join(body)
           + "\n\tdata\ndata_mission:\n\tincbin\t\"mission.bin\"\n\teven\n" + "\n".join(bss) + "\n\teven\nfin_binaire:\n")
    (FOLDER / "aff_u.s").write_text(src.replace("\tdata\n", "\teven\n"))
    r = subprocess.run([str(ROOT / "tools/bin/vasmm68k_mot"), "-m68030", "-Fbin", "-quiet",
                        "-I", str(ROOT / "build/data"), "-L", str(FOLDER / "aff_u.lst"),
                        "-o", str(FOLDER / "aff_u.bin"), str(FOLDER / "aff_u.s")],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-6000:], r.stderr[-6000:])
        sys.exit(1)
    return (FOLDER / "aff_u.bin").read_bytes()


def symbols():
    """Labels of the listing (address, name), by address : to locate a PC."""
    import re
    t, inside, label = [], False, set()
    for line in (FOLDER / "aff_u.lst").read_text(errors="replace").splitlines():
        if line.startswith("Symbols by value:"):
            inside = True
        elif inside and len(line) > 9 and line[8] == " ":
            a = int(line[:8], 16)
            if 0x1000 <= a < DGROUP and (line[9:] in label or "." in line[9:]):
                t.append((a, line[9:]))     # (not the equ constants of the same value)
        elif not inside:
            m = re.search(r"\s\d+: ([A-Za-z_]\w*):", line)
            if m:
                label.add(m.group(1))
    return sorted(t)


def place(syms, pc):
    import bisect
    k = bisect.bisect_right(syms, (pc, "\xff")) - 1
    return f"{syms[k][1]}+{pc - syms[k][0]:#x}" if k >= 0 else hex(pc)


class ModeleDSP:
    """Host port of the DSP for DEFS=DSP_GEOM : the program geom.a56 (command 7, a projection turn)
    replaced by its model (test_geom.project) ; the 68030 reads and writes HOST_ISR / HOST_DATA."""

    def __init__(self):
        import collections
        import test_geom
        self.tg = test_geom
        self.t = test_geom.tables()
        self.output = collections.deque()
        self.words, self.state = [], "cmd"
        self.n = 0                                  # objects projected

    @staticmethod
    def value(h, b):
        return flight_s32(((h & 0xFF) << 24) | b)

    def receive(self, w):
        if self.state == "cmd":
            if w == 7:
                self.state, self.words = "header", []
            return
        self.words.append(w)
        if self.state == "header" and len(self.words) == 24:
            v = [self.value(self.words[2 * k], self.words[2 * k + 1]) for k in range(12)]
            self.lim, self.k, self.l16, self.cam = v[0], v[1], v[2], v[3:]
            self.state, self.words = "obj", []
        elif self.state == "obj":                    # (packed format : 6 words)
            if len(self.words) == 1 and w == 0xFFFFFF:
                self.state = "cmd"
            elif len(self.words) == 6:
                m = self.words
                tops = [(m[4] >> 16) & 0xFF, (m[4] >> 8) & 0xFF, m[4] & 0xFF]
                v = [self.value(tops[k], m[1 + k]) for k in range(3)]
                r = m[5] - (1 << 24) if m[5] & 0x800000 else m[5]
                rep = self.tg.project(self.t, m[0] >> 16, v, flight_s32(r << 8), m[0] & 0xFFFF,
                                       self.lim, self.k, self.l16, self.cam)
                self.output.extend(x & 0xFFFFFF for x in rep)
                self.n += 1
                self.words = []

    def write(self, mu, access, a, n, v, _):
        if a == 0xFFFFA204 and n == 4:
            self.receive(v & 0xFFFFFF)

    def read(self, mu, access, a, n, v, _):
        if a == 0xFFFFA202:
            mu.mem_write(0xFFFFA202, bytes([2 | (1 if self.output else 0)]))
        elif a == 0xFFFFA204:
            w = self.output.popleft() if self.output else 0
            mu.mem_write(0xFFFFA204, struct.pack(">L", w))


def flight_s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x & 0x80000000 else x


class Aff68:
    def __init__(self, dgroup68):
        code = assemble()
        assert 0x1000 + len(code) < DGROUP
        self.mu = mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        mu.ctl_set_cpu_model(UC_CPU_M68K_M68030)
        mu.mem_map(0, 0x1000000)
        mu.mem_write(0x1000, code)
        self.addr = dict(zip(SYMS, struct.unpack(f">{len(SYMS)}L", code[4:4 + 4 * len(SYMS)])))
        images = (ROOT / "build/data/images.bin").read_bytes()
        assert IMAGES + len(images) <= SCRIPT, "images.bin overflows into SCRIPT"
        mu.mem_write(IMAGES, images)
        for name, v in (("disp_images", IMAGES), ("disp_screen", SCREEN), ("disp_view", VIEW),
                       ("disp_heap", HEAP), ("disp_map", MAP)):
            mu.mem_write(self.addr[name], struct.pack(">L", v))
        mu.mem_write(DGROUP, dgroup68)
        fast = __import__("os").environ.get("FAST", "1") == "1"   # 64-bit paths (68030)
        mu.mem_write(self.addr["flight_fast"], bytes([1 if fast else 0]))
        ems = __import__("os").environ.get("EMS", "1") == "1"     # faces, hands (68040 / 68060)
        mu.mem_write(self.addr["ems_on"], bytes([1 if ems else 0]))
        if "instr_half" in self.addr:              # (DEFS INSTR_HALF : the 68030's pacing of the instruments)
            mu.mem_write(self.addr["instr_half"], b"\x01")
        mu.mem_write(RETURN, b"\x4e\x71")
        if "DSP_GEOM" in __import__("os").environ.get("DEFS", ""):     # projection on the DSP (model)
            from unicorn import UC_HOOK_MEM_READ
            mu.mem_map(0xFFFFA000, 0x1000)
            self.dsp = ModeleDSP()
            mu.hook_add(UC_HOOK_MEM_READ, self.dsp.read, begin=0xFFFFA202, end=0xFFFFA207)
            mu.hook_add(UC_HOOK_MEM_WRITE, self.dsp.write, begin=0xFFFFA204, end=0xFFFFA207)
            dg = {n: a for a, n in symbols()}["dsp_geom"]
            mu.mem_write(dg, b"\x01")
        self.step = 0
        # images of a cinematic (autopilot) : screen of the 68030 compared with that of the model
        # (images_model, filled by World.image) ; CINE=folder : one image in ten as PNG
        cine = __import__("os").environ.get("CINE")
        self.images_model, self.cine_gaps = [], []
        from unicorn import UC_HOOK_CODE
        self.cine_n = n = [0]

        def image(mu_, addr, size, _):
            e = self.read(SCREEN, 64000)
            if n[0] < len(self.images_model):
                d = sum(1 for a, b in zip(e, self.images_model[n[0]]) if a != b)
                if d:
                    self.cine_gaps.append((n[0], d))
                    if cine:                    # (different image : both as PNG)
                        from PIL import Image
                        pal = bytes(min(255, v * 4 + v // 16) for v in self.read(self.addr["disp_dac"], 768))
                        for name, byte_data in (("68", e), ("mod", self.images_model[n[0]])):
                            im = Image.frombytes("P", (320, 200), bytes(byte_data))
                            im.putpalette(pal)
                            im.save(Path(cine) / f"gap_{n[0]:03d}_{name}.png")
            n[0] += 1
            if cine and n[0] % 10 == 1:
                from PIL import Image
                im = Image.frombytes("P", (320, 200), e)
                im.putpalette(bytes(min(255, v * 4 + v // 16) for v in self.read(self.addr["disp_dac"], 768)))
                im.save(Path(cine) / f"cine_{n[0]:03d}.png")
        mu.hook_add(UC_HOOK_CODE, image, None, self.addr["disp_cine"], self.addr["disp_cine"])
        self.fade = f = {"ref": None, "k": 0, "gaps": 0}     # (fade : steps compared with the model)

        def fade(mu_, addr, size, _):
            dac = self.read(self.addr["disp_dac"], 768)
            if f["ref"] is None:
                import mission
                f["ref"] = mission.fade(dac, self.read(SCREEN, 64000), self.read(DGROUP + 0x2E16, 1)[0])
                f["k"], f["gaps"] = 0, 0
                return
            if f["k"] >= len(f["ref"]) or f["ref"][f["k"]] != dac:
                f["gaps"] += 1
            f["k"] += 1
        mu.hook_add(UC_HOOK_CODE, fade, None, self.addr["disp_fade_seen"], self.addr["disp_fade_seen"])
        pix = __import__("os").environ.get("PIXEL")       # PIXEL=x,y : writes of this pixel of the screen
        if pix:
            px, py = (int(v) for v in pix.split(","))
            syms_p = symbols()

            ad = SCREEN + py * 320 + px

            def pwritten(mu, access, a, n, v, _):
                if a <= ad < a + n:
                    b = (v >> 8 * (a + n - 1 - ad)) & 0xff
                    print(f"  pixel ({px},{py}) = {b:02x} : {place(syms_p, mu.reg_read(UC_M68K_REG_PC))}")
            mu.hook_add(UC_HOOK_MEM_WRITE, pwritten, begin=ad - 15, end=ad)
            if __import__("os").environ.get("PIXEL_DIRTY"):   # (and the calls of jg_dirty covering it)
                from unicorn import UC_HOOK_CODE as HC
                from unicorn.m68k_const import UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_D7

                def jd(mu, a, n, _):
                    y0, y1, x0, x1 = (mu.reg_read(r) & 0xffff for r in (UC_M68K_REG_D0, UC_M68K_REG_D1,
                                                                       UC_M68K_REG_D2, UC_M68K_REG_D3))
                    sg = lambda v: v - 0x10000 if v & 0x8000 else v
                    if sg(y0) <= py <= sg(y1) and sg(x0) <= px <= sg(x1):
                        cell = int.from_bytes(mu.mem_read(sy["jg_cells"] + 21 * 40 + 4, 8), "big")
                        print(f"  jg_dirty y {sg(y0)}-{sg(y1)} x {sg(x0)}-{sg(x1)} cell21 box {cell:016x}")

                def fd(mu, a, n, _):
                    k = mu.reg_read(UC_M68K_REG_D0) & 0xffff
                    if k == 5:
                        t = mu.mem_read(DGROUP + 0x8D48 + 8 * k, 8).hex()
                        c = mu.mem_read(sy["jg_cells"] + 21 * 40, 40).hex()
                        print(f"  field {k} table {t} cell {c}")
                sy = {n: a for a, n in syms_p}
                mu.hook_add(HC, jd, None, sy["jg_dirty"], sy["jg_dirty"])
                mu.hook_add(HC, fd, None, sy["field"], sy["field"])
        kept = __import__("os").environ.get("KEEP")       # KEEP=start-end (DGROUP) : writes
        if kept:
            lo, hi = (int(x, 16) for x in kept.split("-"))
            syms = symbols()

            def written(mu, access, a, n, v, _):
                pc = mu.reg_read(UC_M68K_REG_PC)
                print(f"  write {a - DGROUP:04X} ({n}) = {v & ((1 << 8 * n) - 1):x} : {place(syms, pc)}")
            mu.hook_add(UC_HOOK_MEM_WRITE, written, begin=DGROUP + lo, end=DGROUP + hi)

    def call(self, op, script=b"", d1=0):
        mu = self.mu
        from unicorn.m68k_const import UC_M68K_REG_D1
        mu.reg_write(UC_M68K_REG_D1, d1)
        mu.mem_write(SCRIPT, script + bytes(64))
        mu.mem_write(self.addr["disp_script"], struct.pack(">L", SCRIPT))
        mu.mem_write(STACK, struct.pack(">L", RETURN))
        mu.reg_write(UC_M68K_REG_A7, STACK)
        mu.reg_write(UC_M68K_REG_A5, DGROUP)
        mu.reg_write(UC_M68K_REG_D0, OPS[op])
        try:
            mu.emu_start(0x1000, RETURN, count=200_000_000)
        except UcError as e:
            if __import__("os").environ.get("DBG_CRASH"):
                from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_D0 as R0
                sy = symbols()
                print("regs d", [hex(mu.reg_read(R0 + k)) for k in range(8)],
                      "a", [hex(mu.reg_read(UC_M68K_REG_A0 + k)) for k in range(8)])
                sp = mu.reg_read(UC_M68K_REG_A7)
                for k in range(0, 400, 2):
                    v = struct.unpack(">L", mu.mem_read(sp + k, 4))[0]
                    if 0x1000 <= v < 0x100000:
                        print("  stack", hex(k), place(sy, v))
            raise RuntimeError(f"{op} : {e} (pc {mu.reg_read(UC_M68K_REG_PC):#x})")
        return struct.unpack(">h", mu.mem_read(self.addr["nm_code"], 2))[0]

    def function(self, name, count=50_000_000, **regs):
        """Direct call of a routine (registers d0..a6 given as longs ; count : instructions at most) -> d0."""
        from unicorn import m68k_const as K
        mu = self.mu
        if not hasattr(self, "syms"):
            self.syms = {n: a for a, n in symbols()}
        mu.mem_write(STACK, struct.pack(">L", RETURN))
        mu.reg_write(UC_M68K_REG_A7, STACK)
        mu.reg_write(UC_M68K_REG_A5, DGROUP)
        for r, v in regs.items():
            mu.reg_write(getattr(K, "UC_M68K_REG_" + r.upper()), v & 0xFFFFFFFF)
        mu.emu_start(self.syms[name], RETURN, count=count)
        if mu.reg_read(UC_M68K_REG_PC) != RETURN:
            raise RuntimeError(f"{name} : not over after {count} instructions")
        return mu.reg_read(UC_M68K_REG_D0)

    def write_var(self, name, v, f=">h"):
        if not hasattr(self, "syms"):
            self.syms = {n: a for a, n in symbols()}
        self.mu.mem_write(self.syms[name], struct.pack(f.upper(), v & (0xFFFF if "h" in f.lower() else 0xFFFFFFFF)))

    def read(self, a, n):
        return bytes(self.mu.mem_read(a, n))


def gaps(name, a, b, output, base=0, step=None):
    d = [k for k in range(min(len(a), len(b))) if a[k] != b[k]]
    if d:
        if step:
            ex = ", ".join(f"({(k % step)},{k // step}) {a[k]:02x}/{b[k]:02x}" for k in d[:8])
        else:
            ex = ", ".join(f"{base + k:04X} {a[k]:02x}/{b[k]:02x}" for k in d[:12])
        output.append(f"  {name} : {len(d)} bytes ({ex})")
        if __import__("os").environ.get("RANGES") and not step:     # (RANGES=1 : ranges of the gaps)
            pl = []
            for k in d:
                if pl and k - pl[-1][1] <= 8:
                    pl[-1][1] = k
                else:
                    pl.append([k, k])
            output.append("    plages : " + " ".join(f"{base + x:04X}-{base + y:04X}" for x, y in pl[:40]))
    return len(d)


def place_landing(m, u, gap=400, cleared=True):
    """Player in front of the carrier (ship_class 8 among 0-9) at its radius + gap, facing it, still ;
    cleared : B8 / C9C = 1 (like check_ia -l) ; else the carrier as his target, and NEAR_VISIT=k,... :
    points k visited (like check_ia -n) ; in the model and in the 68030 (68000 order)."""
    c = [m.o(ia.CLASS, s) for s in range(10)].index(8)
    av, r = m.vec(ia.FRONT + 12 * c), m.o(ia.RADIUS, c)
    vecs = {ia.POS: [ia.s32(p + x * (r + gap)) for p, x in zip(m.vec(ia.pv(c)), av)],
            ia.RIGHT: [-x for x in m.vec(ia.RIGHT + 12 * c)], ia.TOP: m.vec(ia.TOP + 12 * c),
            ia.FRONT: [-x for x in av], ia.SPEED: [0, 0, 0]}
    for a, v in vecs.items():
        m.svec(a, v)
        u.mu.mem_write(DGROUP + a, struct.pack(">3i", *v))
    if not cleared:
        m.sb(ia.TARGET, c)
        u.mu.mem_write(DGROUP + ia.TARGET, bytes([c]))
        for k in [int(x) for x in __import__("os").environ.get("NEAR_VISIT", "").split(",") if x]:
            a = 0xD25E + 0x19 * k
            m.sb(a, m.b(a) | 1)
            u.mu.mem_write(DGROUP + a, bytes([m.d[a]]))
        return
    m.sw(0xB8, 1)
    u.mu.mem_write(DGROUP + 0xB8, struct.pack(">h", 1))
    m.sb(0xC9C, 1)
    u.mu.mem_write(DGROUP + 0xC9C, b"\x01")


def play_map(m, u, t, rnd):
    """The navigation map in flight (navmap.flight_* / navmap.i map_fl_*) : MAP=n turns (default 60) :
    the clock + 2 ticks, the mouse moved (class 13) or a key (keypad, N, other) at random ; the last
    turn : Return, or Esc (MAP_ESC=1) ; compared after the start and after each turn."""
    import navmap
    import os
    n = int(os.environ.get("MAP", "60"))
    try:
        s = navmap.flight_start(m)
    except ia.NotModelled as e:
        print(f"turn {t} : map : model : {e}")
        return False
    nm = u.call("map_start")
    if nm or not compare(m, u, f"turn {t} : map start"):
        print(f"turn {t} : map start : branch not modelled {nm}") if nm else None
        return False
    for k in range(n):
        h = (m.l(0x84B4) + 2) & 0xFFFFFFFF
        m.sl(0x84B4, h)
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", h))
        if k == n - 1:
            ev = (3, 1 if os.environ.get("MAP_ESC") else 0x1C)
        else:
            x = rnd.random()
            if x < 0.4:                            # the mouse moved
                ev = (13, 0)
                for a, lim in ((0x84EE, 319), (0x84F0, 199)):
                    v = max(0, min(lim, m.w(a) + rnd.randint(-30, 30)))
                    m.sw(a, v)
                    u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
            elif x < 0.55:
                ev = (3, rnd.choice([0x47, 0x48, 0x49, 0x4B, 0x4C, 0x4D, 0x4F, 0x50, 0x51]))
            elif x < 0.6:
                ev = (3, 0x31)
            elif x < 0.62:
                ev = (3, 0x20)                     # (another key : nothing)
            else:
                ev = (0, 0)
        try:
            navmap.flight_draw(m, s)
            done = navmap.flight_event(m, s, *ev)
        except ia.NotModelled as e:
            print(f"turn {t} : map {k} : model : {e}")
            return False
        nm = u.call("map_draw") or u.call("map_event", d1=(ev[0] << 8) | ev[1])
        if nm or not compare(m, u, f"turn {t} : map {k} {ev}"):
            print(f"turn {t} : map {k} : branch not modelled {nm}") if nm else None
            return False
        if done:
            break
    navmap.flight_finish(m, s)
    nm = u.call("map_finish")
    m.map_pending = 0
    u.mu.mem_write(u.addr["map_request"], b"\0")
    if nm or not compare(m, u, f"turn {t} : map end"):
        print(f"turn {t} : map end : branch not modelled {nm}") if nm else None
        return False
    print(f"  (turn {t} : the map, {k + 1} turns, selected entry {m.b(0xC684)})")
    return True


SOUNDS = [0]                            # (sound calls compared)


def compare(m, u, when, views=False):
    """Gaps between the Python world m and the 68030 u (68030 / Python) ; views : state68.convert."""
    s = []
    expected = state68.convert(bytes(m.d[:0x10000]), views=views)
    if views and getattr(m, "views_capsule", None):   # (table of the views of the pod : words)
        a, n = m.views_capsule
        expected = bytearray(expected)
        for k in range(a, a + n, 2):
            expected[k:k + 2] = m.d[k:k + 2][::-1]
        expected = bytes(expected)
    got = u.read(DGROUP, 0x10000)
    gaps("DGROUP", got, expected, s)
    gaps("scrn", u.read(SCREEN, 64000), bytes(m.ram[0xA0000:0xA0000 + 64000]), s, step=320)
    v = world.VIEW_SEG * 16
    gaps("view", u.read(VIEW, 320 * 105), bytes(m.ram[v:v + 320 * 105]), s, step=320)
    t = world.HEAP_FAR * 16
    gaps("tas lointain", u.read(HEAP, 0x10000), bytes(m.ram[t:t + 0x10000]), s, base=t)
    gaps("DAC", u.read(u.addr["disp_dac"], 768), bytes(m.dac), s)
    n = struct.unpack(">L", u.read(u.addr["snd_n68"], 4))[0]    # the sound's calls
    got68 = []
    for k in range(min(n, 512)):
        r = struct.unpack(">7L", u.read(u.addr["snd_log68"] + 32 * k, 28))
        if r[0] == 0x8465:
            got68.append((0x8465,) + tuple(x & 0xFFFF for x in r[1:7]))
        elif r[0] in world.SOUND_CALLS:
            got68.append((r[0],) + tuple(x & 0xFFFF for x in r[1:1 + {0x7EEB: 3, 0x8494: 3, 0xB4CE: 4, 0xC9CF: 1}[r[0]]]))
    if got68 != m.snd_log:
        s.append(f"sound : 68030 {[tuple(hex(x) for x in c) for c in got68[:6]]}, python "
                 f"{[tuple(hex(x) for x in c) for c in m.snd_log[:6]]} ({len(got68)} / {len(m.snd_log)})")
    SOUNDS[0] += len(got68)
    u.mu.mem_write(u.addr["snd_n68"], bytes(4))
    m.snd_log.clear()
    if s:
        print(f"{when} :")
        print("\n".join(s))
        d = __import__("os").environ.get("DIFF_PNG")     # (DIFF_PNG=folder : both screens as PNG)
        if d:
            from PIL import Image
            pal = bytes(min(255, x * 4 + x // 16) for x in m.dac)
            for name, im in (("68030", u.read(SCREEN, 64000)), ("python", bytes(m.ram[0xA0000:0xA0000 + 64000]))):
                i = Image.frombytes("P", (320, 200), im)
                i.putpalette(pal)
                i.save(Path(d) / f"{when}_{name}.png")
    return not s


def main():
    a = sys.argv[1:]
    image = None
    if "-i" in a:                       # -i FILE.png : screen of the 68030 at the end
        k = a.index("-i")
        image = a[k + 1]
        del a[k:k + 2]
    opp = world.opponent(a[0]) if a else 0
    turns = int(a[1]) if len(a) > 1 else 20
    seed = int(a[2]) if len(a) > 2 else 1
    exe = (ROOT / "orig/gog/WC.EXE").read_bytes()
    m = world.World(start_state.state_falcon(exe, opp), flight.Tables.from_exe(exe))
    m.ems = __import__("os").environ.get("EMS", "1") == "1"
    u = Aff68(state68.convert(bytes(m.d[:0x10000])))
    world.init_screen(m)
    if __import__("os").environ.get("SOUND"):        # SOUND=1 : 772C = 1 (a card : the sound's calls)
        m.sw(0x772C, 1)
        u.mu.mem_write(DGROUP + 0x772C, struct.pack(">h", 1))
    m.si_6e29 = m.w(0x8501) & 0xFFFF
    nm = u.call("init")
    if nm or not compare(m, u, "init"):
        print("init : branch not modelled", nm) if nm else None
        return 1
    print("init : 0 gap")
    if __import__("os").environ.get("MENU"):
        return menu_case(m, u)
    if __import__("os").environ.get("NEW_CAMPAIGN"):
        return new_campaign_case(m, u)
    if __import__("os").environ.get("BAR"):
        return bar_case(m, u)
    if __import__("os").environ.get("BARRACKS"):
        return barracks_case(m, u)
    if __import__("os").environ.get("SAVE"):
        return save_case(m, u)
    if __import__("os").environ.get("INTRO"):
        return intro_case(m, u)
    if __import__("os").environ.get("DEMO"):
        return demo_case(m, u, int(__import__("os").environ["DEMO"]))
    if __import__("os").environ.get("FORCED"):      # FORCED=1 : TrainSim stage 2 of a new campaign
        for a, v in ((0x3004, 1), (0x3079, 2), (0xC178, 0x10)):   # (3004 : the wave forced ; C178 :
                                                                   #  as the title leaves it)
            m.sw(a, v)
            u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
    world.departure(m, opp)
    nm = u.call("stage" if opp is not None else "mission")
    if nm or not compare(m, u, "stage"):
        print("stage : branch not modelled", nm) if nm else None
        return 1
    print("stage : 0 gap")
    if __import__("os").environ.get("BRIEFING"):
        return briefing_case(m, u)
    if __import__("os").environ.get("NAV_CASE"):
        return case_nav(m, u, int(__import__("os").environ["NAV_CASE"]), seed)
    script = test_ia68.script_inputs(random.Random(seed), turns)
    if __import__("os").environ.get("QUIET"):    # QUIET=1 : no random key, mouse or button (like check_ia
        script = [((0, 0, 0), (0, 0, 0) + peek[3:5] + (0, 160, 80), (0, 0, 0, 0, 0),   #  -q : those of
                   [(0, 0, 0) + e[3:5] + (0, 160, 80) for e in evs if e[0] == 0])     #  KEYS, AUTO...)
                  for kb, peek, st, evs in script]
    if __import__("os").environ.get("AUTO"):     # AUTO=n : key A (autopilot) at turn n
        n = int(__import__("os").environ["AUTO"])
        for t, code in ((n, 0x1E), (n + 1, 0x9E)):
            if t < turns:
                keyboard, peek, states, evs = script[t]
                evs = [e for e in evs if e[0] != 3]
                evs.insert(0, (3, code, 0, evs[-1][3], evs[-1][4], 0, 160, 80))
                script[t] = (keyboard, peek, states, evs)
    if __import__("os").environ.get("EJECT"):    # EJECT=n : Ctrl E (ejection) at turn n
        n = int(__import__("os").environ["EJECT"])
        for t, code in ((n, 0x12), (n + 1, 0x92)):
            if t < turns:
                keyboard, peek, states, evs = script[t]
                evs = [e for e in evs if e[0] != 3]
                evs.insert(0, (3, code, 0, evs[-1][3], evs[-1][4], 0, 160, 80))
                script[t] = ((1, 0, 0), peek, states, evs)
    if __import__("os").environ.get("KEYS"):     # KEYS="t:code,..." : key code (hex) at turn t ("c1f" : Ctrl)
        for e in __import__("os").environ["KEYS"].split(","):
            k = e.split(":")[1]                  # ("c1f" : with Ctrl)
            ctrl = 1 if k.startswith("c") else 0
            n, c = int(e.split(":")[0]), int(k.lstrip("c"), 16)
            for t, code in ((n, c), (n + 1, c | 0x80)):
                if t < turns:
                    keyboard, peek, states, evs = script[t]
                    evs = [e_ for e_ in evs if e_[0] != 3]
                    evs.insert(0, (3, code, 0, evs[-1][3], evs[-1][4], 0, 160, 80))
                    script[t] = ((ctrl, 0, 0), peek, states, evs)
    jump = int(__import__("os").environ.get("SKIP", "1"))   # SKIP=n : one frame every n turns
    env = __import__("os").environ
    nav, radio = int(env.get("NAV", "0")), int(env.get("RADIO", "0"))
    land = int(env["LANDING"]) if env.get("LANDING") else None
    rnd = random.Random(seed + 100)
    for t in range(turns):
        h = (t + 1) * 12 // 5
        m.sl(0x84B4, h)
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", h))
        for e_ in env.get("SET", "").split(","):   # SET="t:addr=value,..." : a word of the DGROUP written at
            if e_ and int(e_.split(":")[0]) == t:   #  turn t (hex ; -v : negative)
                a_, v_ = e_.split(":")[1].split("=")
                v_ = -int(v_[1:], 16) if v_.startswith("-") else int(v_, 16)
                m.sw(int(a_, 16), v_)
                u.mu.mem_write(DGROUP + int(a_, 16), struct.pack(">h", v_))
        for e_ in env.get("DMG", "").split(","):   # DMG="t:sl,..." : at turn t the player's system s damaged
            if e_ and int(e_.split(":")[0]) == t:   #  to level l (D24C + s : the damage report, key D)
                sl = e_.split(":")[1]
                m.sb(0xD24C + int(sl[0]), int(sl[1]))
                u.mu.mem_write(DGROUP + 0xD24C + int(sl[0]), bytes([int(sl[1])]))
        if env.get("NEAR") and t == int(env["NEAR"]):   # NEAR=n : near the carrier, it as target (radio :
            place_landing(m, u, int(env.get("NEAR_GAP", "8000")), False)   #  landing requested)
        if land is not None and t == land:      # LANDING=n : player in front of the carrier
            place_landing(m, u)
            if env.get("WINGMAN_DEAD"):              # WINGMAN_DEAD=p : wingman p dead during the
                p = int(env["WINGMAN_DEAD"])         #  mission (9E42 ; C260 + 2 p : 4 series + mission)
                for a, v in ((0x9E42, 1), (0xC260 + 2 * p, m.b(0xC256) * 4 + m.b(0xC255))):
                    m.sw(a, v)
                    u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
            if env.get("SERIES_END"):                # SERIES_END=n : last mission of the series,
                series = (m.w(0x9A88) + (m.b(0xC256) - 1) * 0x5A) & 0xFFFF   # n accumulated points
                m.sb(0xC255, m.b(series + 2) - 1)
                u.mu.mem_write(DGROUP + 0xC255, bytes([m.d[0xC255]]))
                m.sw(0xC280, int(env["SERIES_END"]))
                u.mu.mem_write(DGROUP + 0xC280, struct.pack(">h", int(env["SERIES_END"])))
            for f in env.get("OFFICE", "").split(","):   # OFFICE=2FFA=1,2FFC=1,... : words of the DGROUP
                if f:                                    #  (the colonel's office : its conditions ; C244b=2 :
                    k_, v_ = f.split("=")                #  a byte, the medals C244, the ribbons C249)
                    a, v = int(k_.rstrip("b"), 16), int(v_, 16)
                    if k_.endswith("b"):
                        m.sb(a, v)
                        u.mu.mem_write(DGROUP + a, bytes([v & 0xFF]))
                    else:
                        m.sw(a, v)
                        u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
        if env.get("DAMAGE"):                    # DAMAGE=t:i:v,... : damage of the player's system i (D24C + i) set to
            for d_ in env["DAMAGE"].split(","):  #  v at turn t, both sides (the repairs of 0x2deda)
                dt, di, dv = (int(x, 0) for x in d_.split(":"))
                if t == dt:
                    m.sb(0xD24C + di, dv)
                    u.mu.mem_write(DGROUP + 0xD24C + di, bytes([dv & 0xFF]))
        if nav and t % nav == nav // 2:
            n = m.b(0x660D)
            if 0 <= n < m.b(0xBD18):
                x, y, z = m.vec(0xD263 + 0x19 * n)
                v = [x, y, ia.s32(z - 800)]
                m.svec(ia.pv(0), v)
                u.mu.mem_write(DGROUP + ia.pv(0), struct.pack(">3l", *v))
                print(f"  (turn {t} : player at point {n})")
        if radio and t % radio == radio // 2:
            ks = [k for k in range(1, 10) if m.w(ia.TYPE + 2 * k) >= 0xC]
            if ks:
                k, msg = rnd.choice(ks), rnd.randint(0, 10)
                m.sb(0xD236 + k, msg)
                u.mu.mem_write(DGROUP + 0xD236 + k, bytes([msg]))
        m.skip = t % jump != jump - 1
        u.mu.mem_write(u.addr["disp_skip"], bytes([1 if m.skip else 0]))
        u.images_model.clear()
        u.cine_n[0] = 0
        m.image = lambda: u.images_model.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
        m.turn(script[t])
        try:
            r = ia.loop_turn(m)
        except ia.NotModelled as e:
            print(f"turn {t} : model : {e}")
            return 0
        if env.get("STATE_LOG"):                 # STATE_LOG=file : the game's state at each turn (model) : objects'
            with open(env["STATE_LOG"], "a") as f:   #  types, states, positions ; target, AE ; to compare
                f.write(repr((t, [(m.w(ia.TYPE + 2 * k), m.w(ia.STATE + 2 * k), m.vec(ia.pv(k)))   #  pacings
                                  for k in range(32)], m.b(ia.TARGET), m.w(0xAE), r)) + "\n")
        u.cine_gaps.clear()
        nm = u.call("turn", test_ia68.encode_script([script[t]]))
        if u.images_model:
            print(f"  (turn {t} : cinematic, {len(u.images_model)} images,"
                  f" {len(u.cine_gaps)} different)" + (f" : {u.cine_gaps[:4]}" if u.cine_gaps else ""))
            if u.cine_gaps:
                return 1
        if nm:
            print(f"turn {t} : branch not modelled {nm}")
            return 1
        req = u.mu.mem_read(u.addr["map_request"], 1)[0] != 0
        if req != bool(getattr(m, "map_pending", 0)):
            print(f"turn {t} : map asked : 68030 {req}, model {getattr(m, 'map_pending', 0)}")
            return 1
        if req:                                    # key N : the navigation map, then the turn's end
            if not play_map(m, u, t, rnd):
                return 1
            r = ia.loop_turn_rest(m)
            nm = u.call("turn_rest")
            if nm:
                print(f"turn {t} : (after the map) branch not modelled {nm}")
                return 1
        if not compare(m, u, f"turn {t}"):
            return 1
        if r:
            print("end of the flight, AE =", r, "3079 =", m.w(0x3079), "307B =", m.w(0x307B))
            end_ts = env.get("TS_END")
            if end_ts and opp is not None:   # TS_END=victory / game_over : TrainSim cinematic
                import trainsim as TS
                u.images_model.clear()
                u.cine_n[0] = 0
                u.cine_gaps.clear()
                try:
                    (TS.victory if end_ts == "victory" else TS.game_over)(m)
                except ia.NotModelled as e:
                    print(end_ts, ": model :", e)
                    return 1
                u.function("ts_victory" if end_ts == "victory" else "ts_game_over")
                print(f"  ({end_ts} : {len(u.images_model)} images, 68030 {u.cine_n[0]}, {len(u.cine_gaps)} different)")
                if u.cine_gaps or u.cine_n[0] != len(u.images_model) or not compare(m, u, end_ts, views=True):
                    print(f"{end_ts} : gaps {u.cine_gaps[:4]}")
                    return 1
                print(end_ts, ": 0 gap")
            if r == 4 and opp is None:       # campaign : death of the player (0x3b300)
                import mission
                u.images_model.clear()
                u.cine_n[0] = 0
                u.cine_gaps.clear()
                try:
                    mission.F_3b300(m)
                except ia.NotModelled as e:
                    print("mort : model :", e)
                    return 1
                nm = u.call("death")
                print(f"  (death : cinematic, {len(u.images_model)} images,"
                      f" {len(u.cine_gaps)} different)" + (f" : {u.cine_gaps[:4]}" if u.cine_gaps else ""))
                fd = u.fade
                fd_ok = fd["ref"] is not None and fd["k"] == len(fd["ref"]) and not fd["gaps"]
                print(f"  (death : fade, {fd['k']} steps of {len(fd['ref'] or [])}, {fd['gaps']} different)")
                if nm or not compare(m, u, "death", views=True) or u.cine_gaps or not fd_ok:
                    print(f"death : branch not modelled {nm}") if nm else None
                    return 1
                print("mort : 0 gap")
                mission.F_3f63c(m)
                nm = u.call("fm_end")
                if nm or not compare(m, u, "end of the mission", views=True):
                    print(f"end of the mission : branch not modelled {nm}") if nm else None
                    return 1
                if funeral_case(m, u, 1):
                    return 1
            if r == 1 and opp is None:       # campaign : landing (0x3f459, 0x3c22e)
                import mission
                u.images_model.clear()
                u.cine_n[0] = 0
                u.cine_gaps.clear()
                try:
                    mission.F_3f459(m)
                    mission.F_3c22e(m, m.w(0x662E))
                    m.sw(0xAE, 0)
                    m.sw(0x662E, -1)
                    mission.F_3f63c(m)
                    mission.F_39c55(m, mission.F_6f38(m))
                    a_b = (m.b(0xC256), m.b(0xC255))
                    mission.F_40143(m)
                    mission.F_40301(m)
                except ia.NotModelled as e:
                    print("landing : model :", e)
                    return 1
                nm = u.call("landing")
                print(f"  (landing, debriefing, end of the mission : {len(u.images_model)} images, {len(u.cine_gaps)} different)"
                      + (f" : {u.cine_gaps[:4]}" if u.cine_gaps else ""))
                if nm or not compare(m, u, "landing", views=True) or u.cine_gaps:
                    print(f"landing : branch not modelled {nm}") if nm else None
                    return 1
                print(f"  (bilan : series {m.b(0xC256)}, mission {m.b(0xC255)}, ship_class {m.w(0xC242)}, 3008"
                      f" {m.w(0x3008)}, 300A {m.w(0x300A)}, medaille 3006 {m.w(0x3006)}, C27C {m.w(0xC27C)})")
                print("landing : 0 gap")
                if debriefing_case(m, u, *a_b):
                    return 1
            if r == 2 and opp is None:       # campaign : ejection (0x3b960), 0x249ea, pilot lost
                import mission
                u.images_model.clear()
                u.cine_n[0] = 0
                u.cine_gaps.clear()
                try:
                    mission.F_3b960(m)
                    mission.F_249ea(m)
                except ia.NotModelled as e:
                    print("ejection : model :", e)
                    return 1
                nm = u.call("ejection")
                if not nm and __import__("os").environ.get("LOST"):   # LOST=1 : AE = 3 forced (carrier
                    m.sw(0xAE, 3)                                     #  destroyed) : pilot lost
                    u.mu.mem_write(DGROUP + 0xAE, b"\x00\x03")
                if not nm and m.w(0xAE) == 3:
                    try:
                        mission.F_3be82(m)
                    except ia.NotModelled as e:
                        print("pilote perdu : model :", e)
                        return 1
                    nm = u.call("lost")
                print(f"  (ejection : AE = {m.w(0xAE)}, {len(u.images_model)} images,"
                      f" {len(u.cine_gaps)} different)" + (f" : {u.cine_gaps[:4]}" if u.cine_gaps else ""))
                if nm or not compare(m, u, "ejection", views=True) or u.cine_gaps:
                    print(f"ejection : branch not modelled {nm}") if nm else None
                    return 1
                print("ejection : 0 gap")
            break
    print(f"{t + 1} turns : 0 differences" + (f", {SOUNDS[0]} sound calls" if SOUNDS[0] else "") + (f" ({u.dsp.n} objects projected by the model of the DSP)" if hasattr(u, "dsp") else ""))
    if image:
        from PIL import Image
        im = Image.frombytes("P", (320, 200), u.read(SCREEN, 64000))
        im.putpalette(bytes(min(255, v * 4 + v // 16) for v in u.read(u.addr["disp_dac"], 768)))
        im.resize((640, 400)).save(image)
        print(image)
    return 0


def briefing_case(m, u):
    """Briefing of the mission (world.CAMPAIGN) : each line played step by step (animations) by the
    model (briefing.play) and by the 68030 (BRIEFING=1 : brief_play, brief_step), compared (screen,
    DGROUP, heap) at each image and at the end of the line ; same remaining steps expected."""
    import briefing
    from unicorn.m68k_const import UC_M68K_REG_D0
    reps = briefing.replies(*world.CAMPAIGN)
    codes = {briefing.IMAGE: 2, briefing.STEP: 1}
    images = 0
    for k, r in enumerate(reps):
        if r[0] == briefing.END:
            break
        if k == 0:
            briefing.prepare(m, *world.CAMPAIGN)
            briefing.begin(m)
        nm = u.call("briefing", d1=k)
        if nm:
            print(f"line {k} : branch not modelled {nm}")
            return 1
        g = briefing.play(m, r, reps[k - 1][0] if k else None)
        n = 0
        while True:
            try:
                e = codes[next(g)]
            except StopIteration:
                e = 0
            except ia.NotModelled as ex:
                print(f"reply {k} : model : {ex}")
                return 1
            nm = u.call("step")
            d0 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
            if nm or d0 != e:
                print(f"line {k}, step {n} : " + (f"branch not modelled {nm}" if nm else
                                                      f"68030 {d0}, model {e}"))
                return 1
            if e != 1 and not compare(m, u, f"reply {k}, step {n}"):
                return 1
            images += e == 2
            n += 1
            if not e:
                break
        d = __import__("os").environ.get("BRIEFING_PNG")      # (folder : screen of the 68030 per line)
        if d:
            from PIL import Image
            im = Image.frombytes("P", (320, 200), u.read(SCREEN, 64000))
            im.putpalette(bytes(min(255, v * 4 + v // 16) for v in u.read(u.addr["disp_dac"], 768)))
            im.save(Path(d) / f"replique_{k:02d}.png")
    print(f"{k} lines ({images} images) : 0 differences")
    return 0


def lines_case(m, u, reps, label):
    """Lines of the replies' engine on db_m (debriefing, office) : each line (order of the conditions : the
    68030 returns the line played) played step by step by the model (briefing.play) and the 68030
    (debrief_reply, brief_step), compared at each image -> (lines, images), None on a gap."""
    import briefing
    from unicorn.m68k_const import UC_M68K_REG_D0
    cont = briefing.cont(m, reps)
    codes = {briefing.IMAGE: 2, briefing.STEP: 1}
    k, prev, images = 0, None, 0
    for j in cont:
        nm68 = u.call("debrief_rep", d1=k)
        k68 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
        if nm68 or k68 != j:
            print(f"{label} : reply 68030 {k68} (nm {nm68}), model {j}")
            return None
        g = briefing.play(m, reps[j], prev)
        n = 0
        while True:
            try:
                e = codes[next(g)]
            except StopIteration:
                e = 0
            except ia.NotModelled as ex:
                print(f"{label}, reply {j} : model : {ex}")
                return None
            nm68 = u.call("step")
            d0 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
            if nm68 or d0 != e:
                print(f"{label}, line {j}, step {n} : " + (f"branch not modelled {nm68}" if nm68
                                                          else f"68030 {d0}, model {e}"))
                return None
            if e != 1 and not compare(m, u, f"{label}, reply {j}, step {n}", views=True):
                return None
            images += e == 2
            n += 1
            if not e:
                break
        prev, k = briefing.scene_played(reps[j], prev), j + 1
    u.call("debrief_rep", d1=k)
    if (u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF) != 0xFFFF:
        print(f"{label} : the 68030 goes on after the last line of the model")
        return None
    return cont, images


def debriefing_case(m, u, a, b):
    """After the summary : promotion and debriefing of the commander (0x406e0, 0x35cf8) : each line
    (order of the conditions : the 68030 returns the line played, compared with briefing.rest) played step by
    step by the model (briefing.play) and the 68030 (debrief_reply, brief_step), compared at each
    image ; then the end (rank, next series and mission)."""
    import briefing
    from unicorn.m68k_const import UC_M68K_REG_D0
    ns, nm, played = mission.end_before_debrief(m, a, b)
    ns &= 0xFF                           # (the next series : -1 the end of the campaign)
    nm68 = u.call("fm_before")
    j68 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
    if nm68 or j68 != played or not compare(m, u, "before the debriefing", views=True):
        print(f"before the debriefing : 68030 {j68} (nm {nm68}), model {played}")
        return 1
    if played:
        reps = briefing.replies(a, b, briefing.DEBRIEFING)
        briefing.debriefing_start(m, a, b)
        nm68 = u.call("debrief_start", d1=(a << 8) | b)
        if nm68 or not compare(m, u, "start of the debriefing", views=True):
            print(f"start of the debriefing : branch not modelled {nm68}") if nm68 else None
            return 1
        r = lines_case(m, u, reps, "debriefing")
        if r is None:
            return 1
        cont, images = r
        briefing.debriefing_end(m)
        u.call("debrief_end")
        print(f"  (debriefing of the commander : lines {cont}, {images} images)")
    mission.end_after_debrief(m, ns, nm, played)
    u.call("fm_after", d1=int(played))
    if not compare(m, u, "after the debriefing", views=True):
        return 1
    print("debriefing : 0 gap")
    if m.w(0x9E42) and ns != 0xFF:       # dead wingman, campaign not finished : his funeral (before
        if funeral_case(m, u, 0):     #  the next series and mission)
            return 1
    mission.end_next(m, ns, nm)
    u.call("fm_next")
    if not compare(m, u, "next series and mission", views=True):
        return 1
    if ns != 0xFF and m.w(0x2FFA) == 1:  # the colonel's office (0x35e33)
        briefing.office_start(m)
        nm68 = u.call("office_start")
        if nm68 or not compare(m, u, "start of the office", views=True):
            return 1
        r = lines_case(m, u, briefing.office_replies(), "office")
        if r is None:
            return 1
        briefing.office_end(m)
        u.call("office_end")
        if not compare(m, u, "end of the office", views=True):
            return 1
        print(f"  (the colonel's office : lines {r[0]}, {r[1]} images) : 0 gap")
    if m.w(0x3006) != -1:                # the medal ceremony (0x33511 ; the end of the campaign too)
        k = m.w(0x3006)
        on = briefing.medal_start(m, k)
        nm68 = u.call("medal_start", d1=k)
        if nm68 or not compare(m, u, "start of the medal", views=True):
            return 1
        if on:
            r = lines_case(m, u, briefing.medal_replies(), "medal")
            if r is None:
                return 1
            briefing.medal_end(m)
            u.call("medal_end")
            if not compare(m, u, "end of the medal", views=True):
                return 1
            print(f"  (the medal ceremony {k} : lines {r[0]}, {r[1]} images) : 0 gap")
    if ns == 0xFF:                       # the end of the campaign (ending.py / ending.i)
        return ending_case(m, u)
    if ns != 0xFF and m.w(0x3008) != -1:  # the cinematic of the end of the series (0x4847b)
        c, v = m.w(0x3008), m.w(0x300A)
        g = briefing.cinematic_start(m, c, v)
        next(g)                          # (the title : "Meanwhile...")
        nm68 = u.call("cine_start", d1=(c << 8) | v)
        if nm68 or not compare(m, u, "title of the cinematic", views=True):
            return 1
        for _ in g:                      # (its wait)
            pass
        u.call("cine_title_end")
        if not compare(m, u, "start of the cinematic", views=True):
            return 1
        r = lines_case(m, u, briefing.cinematic_replies(m, c, v), "cinematic")
        if r is None:
            return 1
        briefing.cinematic_end(m, v)
        u.call("cine_end")
        if not compare(m, u, "end of the cinematic", views=True):
            return 1
        print(f"  (the cinematic {c} {v} : lines {r[0]}, {r[1]} images) : 0 gap")
    if ns != 0xFF:
        mission.F_40473(m)               # date, the other pilots in the TrainSim (0x40c66), 1BB6
        mission.F_40c66(m)
        m.sw(0x1BB6, 1)
        u.call("fm_between")
        if not compare(m, u, "date and TrainSim of the other pilots", views=True):
            return 1
        print("date and TrainSim of the other pilots : 0 gap")
    return 0


def ending_case(m, u):
    """The end of the campaign (after the medal) : by 3008 the victory (0x40), the defeat (0x41) ; the credits
    (with fireworks after the victory) ; each image compared, then the state."""
    import ending
    c = m.w(0x3008)
    if c not in (0x40, 0x41, -1):
        print(f"end of the campaign : 3008 = {c} (a cinematic first : not driven here)")
        return 1
    for name, run, op, d1 in ((("victory", lambda: ending.victory(m), "en_victory", 0),) if c == 0x40 else
                              (("defeat", lambda: ending.defeat(m), "en_defeat", 0),) if c == 0x41 else ()) + \
            (("credits", lambda: ending.credits(m, 1 if c == 0x40 else 0), "en_credits", 1 if c == 0x40 else 0),):
        u.images_model.clear()
        u.cine_n[0] = 0
        u.cine_gaps.clear()
        m.image = lambda: u.images_model.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
        try:
            run()
        except ia.NotModelled as e:
            print(f"{name} : model : {e}")
            return 1
        nm = u.call(op, d1=d1)
        if nm:
            print(f"{name} : branch not modelled {nm}")
            return 1
        print(f"  ({name} : {len(u.images_model)} images, 68030 {u.cine_n[0]}, {len(u.cine_gaps)} different)")
        if u.cine_gaps or u.cine_n[0] != len(u.images_model) or not compare(m, u, name, views=True):
            print(f"{name} : gaps {u.cine_gaps[:4]}")
            return 1
    print("end of the campaign : 0 gap")
    return 0


def bar_case(m, u):
    """BAR=1 : the bar (bar.py / bar.i) of series 1, mission 0, after the init, compared (DGROUP,
    screen) : start, 40 steps (the mouse moved over the zones), clicks."""
    import bar as BAR
    for a, v in ((0xC256, 1), (0xC255, 0)):
        m.sb(a, v)
        u.mu.mem_write(DGROUP + a, bytes([v]))
    s = BAR.start(m)
    u.function("bar_start")
    if not compare(m, u, "bar : start"):
        return 1
    places = [(160, 100), (100, 70), (170, 85), (220, 85), (200, 60), (300, 100), (50, 150), (5, 5)]
    for n in range(40):
        x, y = places[(n // 5) % len(places)]
        for a, v in ((0x84EE, x), (0x84F0, y)):
            m.sw(a, v)
            u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
        BAR.step(m, s)
        u.function("bar_step")
        c68 = struct.unpack(">h", u.read(u.syms["bar_cursor"], 2))[0]
        if c68 != s.cursor or not compare(m, u, f"bar : step {n} (mouse {x}, {y})"):
            print("cursor : 68030", c68, "model", s.cursor)
            return 1
    for x, y in places:
        r = BAR.click(m, s, x, y)
        r68 = u.function("bar_click", d0=x, d1=y) & 0xFFFF
        if r68 != {None: 0xFFFF}.get(r, r):
            print(f"bar : click ({x}, {y}) : 68030 {r68}, model {r}")
            return 1
    for k in range(3):                   # the conversations, step by step, then a step of the bar
        if not s.img[k]:
            continue
        reps = BAR.talk_start(m, s, k)
        u.function("bar_talk_start", d0=k)
        if not compare(m, u, f"bar : talk {k}, start", views=True):
            return 1
        r = replies_case(m, u, reps, f"bar : talk {k}")
        if r is None:
            return 1
        print(f"  (talk {k} : replies {r[0]}, {r[1]} images)")
        BAR.talk_end(m, s)
        u.function("bar_talk_end")
        BAR.step(m, s)
        u.function("bar_step")
        if not compare(m, u, f"bar : talk {k}, end and a step"):
            return 1
    rnd = random.Random(5)               # the killboard : records shuffled, a wingman dead
    for p in range(9):
        r = 0x9912 + 0x26 * p
        for a, v in ((r + 0x20, rnd.randrange(60)), (r + 0x22, rnd.randrange(8) * 5)):
            m.sw(a, v)
            u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
    for a, v in ((0xC260 + 2 * 3, 5),):
        m.sw(a, v)
        u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
    for clock in (5000, 5010):           # (the second : within the double click's delay)
        m.sl(0x84B4, clock)
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", clock))
        r = BAR.killboard(m, s)
        r68 = u.function("bar_killboard") & 0xFFFF
        if r68 != int(r) or not compare(m, u, f"bar : killboard ({clock})"):
            print("killboard : 68030", r68, "model", r)
            return 1
        if r:
            BAR.killboard_end(m, s)
            u.function("bar_killboard_end")
            BAR.step(m, s)
            u.function("bar_step")
            if not compare(m, u, "bar : killboard, end and a step"):
                return 1
    print("  (killboard :", [m.w(BAR.ORDER + 2 * k) for k in range(9)], ")")
    BAR.finish(m, s)
    u.function("bar_finish")
    if not compare(m, u, "bar : finish"):
        return 1
    print("bar : 0 gap")
    return 0


def demo_case(m, u, n):
    """DEMO=n : the attract demo (attract.py / attract.i) after the init, a key at the n-th check (0x7944) :
    each image compared, then the state (DGROUP, screen) at the end."""
    import attract
    u.images_model.clear()
    u.cine_n[0] = 0
    u.cine_gaps.clear()
    m.image = lambda: u.images_model.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
    m.key_left = n
    try:
        attract.demo(m)
    except ia.NotModelled as e:
        print("demo : model :", e)
        return 1
    u.write_var("at_key_left", n, ">l")
    u.mu.mem_write(u.syms["hook_key"], struct.pack(">L", u.syms["at_key_left_hook"]))
    u.function("at_demo", count=4_000_000_000)
    nm = struct.unpack(">h", u.read(u.syms["nm_code"], 2))[0]
    if nm:
        print("demo : branch not modelled", nm)
        return 1
    print(f"  (demo : {len(u.images_model)} images, 68030 {u.cine_n[0]}, {len(u.cine_gaps)} different)")
    if u.cine_gaps or u.cine_n[0] != len(u.images_model) or not compare(m, u, "demo"):
        print("demo : gaps", u.cine_gaps[:4])
        return 1
    print("demo : 0 gap")
    return 0


def intro_case(m, u):
    """INTRO=1 : the introduction (intro.py / intro.i : the path with the music, its clock the VBLs) after
    the init : each image compared, then the state (DGROUP, screen) at the end ; the fade (0xee9b)."""
    import intro
    u.images_model.clear()
    u.cine_n[0] = 0
    u.cine_gaps.clear()
    u.fade["ref"] = None
    m.image = lambda: u.images_model.append(bytes(m.ram[0xA0000:0xA0000 + 64000]))
    try:
        intro.F_492c0(m)
    except ia.NotModelled as e:
        print("intro : model :", e)
        return 1
    u.function("F_492c0", count=2_000_000_000)
    nm = struct.unpack(">h", u.read(u.syms["nm_code"], 2))[0]
    if nm:
        print("intro : branch not modelled", nm)
        return 1
    fd = u.fade
    fd_ok = fd["ref"] is not None and fd["k"] == len(fd["ref"]) and not fd["gaps"]
    print(f"  (intro : {len(u.images_model)} images, 68030 {u.cine_n[0]}, {len(u.cine_gaps)} different ;"
          f" fade : {fd['k']} steps of {len(fd['ref'] or [])}, {fd['gaps']} different)")
    if u.cine_gaps or u.cine_n[0] != len(u.images_model) or not fd_ok or not compare(m, u, "intro"):
        print("intro : gaps", u.cine_gaps[:4])
        return 1
    print("intro : 0 gap")
    return 0


def barracks_case(m, u):
    """BARRACKS=1 : the barracks (barracks.py / barracks.i) after the init, compared (DGROUP, screen) :
    start, 400 steps (clock + 2 ticks each : the lights, the drop, the lamp ; the mouse over the
    zones), clicks with and without a game ([300C])."""
    import barracks as BK
    s = BK.start(m)
    u.function("barracks_start")
    if not compare(m, u, "barracks : start"):
        return 1
    places = [(160, 100), (300, 60), (20, 60), (230, 50), (120, 60), (140, 90), (115, 90), (200, 150),
              (5, 5), (240, 120)]
    clock = 1777
    for n in range(400):
        x, y = places[(n // 7) % len(places)]
        clock += 2
        for a, v in ((0x84EE, x), (0x84F0, y)):
            m.sw(a, v)
            u.mu.mem_write(DGROUP + a, struct.pack(">h", v))
        m.sl(0x84B4, clock)
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", clock))
        BK.step(m, s)
        u.function("barracks_step")
        c68 = struct.unpack(">h", u.read(u.syms["bar_cursor"], 2))[0]
        if c68 != s.cursor or not compare(m, u, f"barracks : step {n} (mouse {x}, {y})"):
            print("cursor : 68030", c68, "model", s.cursor)
            return 1
    codes = {None: 0xFFFF, BK.MISSION: 7, BK.BACK_TO_BAR: 8, BK.QUIT: 9, BK.FIRST: 1, BK.VIEW_MEDALS: 2}
    for game in (0, 1):
        m.sw(0x300C, game)
        u.mu.mem_write(DGROUP + 0x300C, struct.pack(">h", game))
        for x, y in places:
            r = BK.click(m, s, x, y)
            r68 = u.function("barracks_click", d0=x, d1=y) & 0xFFFF
            if isinstance(r, tuple):         # (a slot's zone : 0, the zone in br_zone)
                z68 = struct.unpack(">h", u.read(u.syms["br_zone"], 2))[0]
                r, r68 = (0, r[1]), (r68, z68)
            elif r68 != codes[r]:
                r, r68 = codes[r], r68
            else:
                continue
            if r68 != r:
                print(f"barracks : click ({x}, {y}) [300C] {game} : 68030 {r68}, model {r}")
                return 1
    print("barracks : 0 gap")
    return 0


def save_case(m, u):
    """SAVE=1 : the saved games (savegame.py / savegame.i) in the barracks after the init, compared (DGROUP,
    screen, SAVEGAME.WLD in memory and what is to be written) : the file missing (made again), a save
    (the name key by key : the model replayed from the start of the name for each prefix), loads (no ;
    yes, the DGROUP changed before ; a game of the Secret Missions : refused), a replace, an escape,
    without a game ("Load a game first."), "View your medals" (shown, too soon, again), the title menu's
    test."""
    import barracks as BK
    import savegame as SG
    import trainsim as TS
    if not hasattr(u, "syms"):
        u.syms = {n: a for a, n in symbols()}

    def set_w(a, v):
        if v < 0:
            m.sb(a, -v)
            u.mu.mem_write(DGROUP + a, bytes([-v]))
            return
        m.sw(a, v)
        u.mu.mem_write(DGROUP + a, struct.pack(">h", v))

    def file_ok(when):
        got = u.read(u.syms["sg_file"], SG.FILE_SIZE)
        if got != bytes(m.savegame):
            d = [k for k in range(SG.FILE_SIZE) if got[k] != m.savegame[k]]
            print(f"{when} : SAVEGAME.WLD : {len(d)} bytes different from {d[0]:#x} (68030 "
                  f"{got[d[0]:d[0] + 8].hex()}, model {bytes(m.savegame[d[0]:d[0] + 8]).hex()})")
            return False
        off, n = struct.unpack(">LL", u.read(u.syms["sg_wr_off"], 8))
        w = m.save_writes[-1] if getattr(m, "save_writes", None) else None
        if (n and w is None) or (w and (off, n) != (w[0], len(w[1]))):
            print(f"{when} : to be written : 68030 {off:#x} {n:#x}, model {w and (w[0], len(w[1]))}")
            return False
        u.mu.mem_write(u.syms["sg_wr_len"], bytes(4))
        m.save_writes = []
        return True

    def step(name, f68, fm, **regs):
        r = fm()
        r68 = u.function(f68, **regs) & 0xFFFF
        if r68 != (r & 0xFFFF) or (r != SG.NAME_EDIT and (not compare(m, u, name) or not file_ok(name))):
            print(f"{name} : 68030 {r68}, model {r}")
            return None
        return r

    u.mu.mem_write(u.syms["sg_size"], struct.pack(">l", -1))       # (the file missing)
    m.savegame = None
    s = BK.start(m)
    u.function("barracks_start")
    if not compare(m, u, "barracks : start (SAVEGAME.WLD made again)") or not file_ok("start"):
        return 1
    set_w(0x300C, 1)

    def name_edit(name, keys):
        """The name's editor (begin or replace done ; the 68030 has started the editor, the model starts it
        with its first key : compared from the first key) : each prefix of the keys."""
        base = (bytes(m.d[:0x10000]), bytes(m.ram[0xA0000:0xA0000 + 64000]), bytearray(m.savegame),
                m.box_saved, m.box_ctx)
        for n in range(1, len(keys) + 1):
            m.d[:0x10000], m.ram[0xA0000:0xA0000 + 64000] = base[0], base[1]
            m.savegame, m.box_saved, m.box_ctx = bytearray(base[2]), base[3], base[4]
            m.save_writes = []
            try:
                ok = TS.edit(m, SG.NAME, SG.NAME_MAX, 1, iter(keys[:n]))
                SG.close(m)
                done = SG.save(m) if ok else 2
            except ia.NotModelled:
                done = 0
            d68 = u.function("sg_name_key", d0=keys[n - 1]) & 0xFFFF
            if d68 != done or not compare(m, u, f"{name} : {n} keys") or not file_ok(f"{name} : {n} keys"):
                print(f"{name}, key {n} : 68030 {d68}, model {done}")
                return False
        return True

    def end(name):
        BK.slot_end(m, s)
        u.function("br_slot_end")
        return compare(m, u, f"{name} : end")

    def slot_zone(name, zone, keys, writes=()):
        for a, v in writes:
            set_w(a, v)
        w = step(f"{name} : begin", "sg_begin", lambda: SG.begin(m, s.used, zone), d0=zone)
        if w is None:
            return False
        if w == SG.REPLACE_ASK:
            w = step(f"{name} : answer", "sg_replace_answer", lambda: SG.replace_answer(m, keys[0]), d0=keys[0])
            keys = keys[1:]
            if w is None:
                return False
        if w == SG.LOAD_ASK:
            r = step(f"{name} : answer", "sg_load_answer", lambda: SG.load_answer(m, keys[0]), d0=keys[0])
            if r is None:
                return False
            if r and step(f"{name} : closed", "sg_close", lambda: SG.close(m) or 0) is None:
                return False
        elif w == SG.NAME_EDIT:
            if not name_edit(name, keys):
                return False
        elif w == SG.FIRST_BOX:
            if step(f"{name} : closed", "sg_close", lambda: SG.close(m) or 0) is None:
                return False
        return end(name)
    changed = ((0xC255, -2), (0xC256, -5), (0xC280, 0x1234), (0x9912 + 0x20, 7), (0x9D90, 1))   # (-n : byte)
    for name, zone, keys, writes in (
            ("save slot 0", 1, list(b"test") + [0x0D], ()),
            ("load slot 0 : no", 0, list(b"n"), changed),
            ("load slot 0", 0, list(b"Y"), ()),
            ("replace slot 0", 1, list(b"y") + [8] + list(b"x2 a") + [0x0D], ()),
            ("replace slot 0 : no", 1, list(b"N"), ()),
            ("save slot 1 : escape", 3, list(b"ab") + [0x1B], ()),
            ("save slot 4 (even zone)", 8, list(b"Long name of 20 chars") + [8, 0x0D], ()),
            ("save slot 2 : no game", 4, [], ((0x300C, 0),))):
        if not slot_zone(name, zone, keys, writes):
            return 1
    set_w(0x300C, 1)                     # a game of the Secret Missions in slot 5 : not loaded
    m.savegame[SG.SLOT * 5 + SG.USED] = 1
    m.savegame[SG.SLOT * 5 + SG.C282_AT] = 1
    u.mu.mem_write(u.syms["sg_file"], bytes(m.savegame))
    BK.slot_end(m, s)
    u.function("br_slot_end")
    if not compare(m, u, "slot 5 : Secret Missions") or not slot_zone("load slot 5 (Secret Missions)", 10,
                                                                        list(b"y")):
        return 1
    shown = []
    for n, clock in enumerate((5000, 5010, 5100)):   # "View your medals" : shown, too soon, again
        m.sl(0x84B4, clock)
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", clock))
        r = BK.medals_start(m, s)
        r68 = u.function("br_medals_start") & 0xFFFF
        if r68 != r or not compare(m, u, f"medals {n} : the uniform"):
            print(f"medals {n} : 68030 {r68}, model {r}")
            return 1
        shown.append(r)
        if r:
            BK.medals_end(m, s)
            u.function("br_medals_end")
            if not compare(m, u, f"medals {n} : the barracks again"):
                return 1
    print("  (medals shown :", shown, ")")
    r = SG.has_game(m)
    r68 = u.function("sg_has_game") & 0xFFFF
    m.savegame[SG.SLOT * 5 + SG.USED:SG.SLOT * 6] = bytes(SG.SLOT - SG.USED)
    m.savegame[:SG.FILE_SIZE] = SG.empty_file()
    u.mu.mem_write(u.syms["sg_file"], bytes(m.savegame))
    if r68 != r or (u.function("sg_has_game") & 0xFFFF) != SG.has_game(m):
        print("has_game : 68030", r68, "model", r)
        return 1
    print("save : 0 gap")
    return 0


def new_campaign_case(m, u):
    """NEW_CAMPAIGN=1 : new campaign (trainsim.py / trainsim.i) after the init, compared (DGROUP,
    screen) : reset (0x37869), score placement, name entry key by key (the model replayed from the
    start for each prefix of the keys), high score screen (table, each step of the strip)."""
    import trainsim as TS
    m.sw(0x3004, 1)
    u.mu.mem_write(DGROUP + 0x3004, b"\0\1")
    TS.F_37869(m)
    u.function("ts_37869")
    if not compare(m, u, "new campaign : reset (0x37869)"):
        return 1
    score = 5885
    k = TS.score_place(m, score)
    k68 = u.function("ts_score_place", d0=score) & 0xFFFF
    if (k & 0xFFFF) != k68 or not compare(m, u, "new campaign : score placed"):
        print("score place : 68030", k68, "model", k)
        print("  model ", [(m.b(TS.TABLE + 5 * j), TS._score(m, j)) for j in range(6)])
        t = u.read(DGROUP + TS.TABLE, 30)
        print("  68030 ", [(t[5 * j], struct.unpack_from(">i", t, 5 * j + 1)[0]) for j in range(6)])
        return 1
    base_d, base_e = bytes(m.d[:0x10000]), bytes(m.ram[0xA0000:0xA0000 + 64000])
    keys = list(b"colx") + [8] + list(b"ombani") + [0x0D] + list(b" falc") + [0x1B] + list(b"Fal con2") + [8, 0x0D]
    u.function("ts_ne_start")
    for n in range(len(keys) + 1):
        m.d[:0x10000] = base_d
        m.ram[0xA0000:0xA0000 + 64000] = base_e
        try:
            TS.name_entry(m, keys[:n])
            done = 1
        except ia.NotModelled:
            done = 0
        if n:
            d68 = u.function("ts_ne_key", d0=keys[n - 1]) & 0xFFFF
            if d68 != done:
                print(f"name entry, key {n} : 68030 {d68}, model {done}")
                return 1
        if not compare(m, u, f"new campaign : name entry, {n} keys"):
            return 1
    print("  (name entry :", bytes(m.d[0x9A42:0x9A42 + 0x1C]), ")")
    m.sb(0x9D64, 0x15)                   # (cockpit of the TrainSim : 0x419ee)
    u.mu.mem_write(DGROUP + 0x9D64, b"\x15")
    TS.hs_start(m)
    u.function("ts_hs_start")
    if not compare(m, u, "high scores : start"):
        return 1
    TS.hs_table(m)
    u.function("ts_hs_table")
    if not compare(m, u, "high scores : table"):
        return 1
    TS.hs_scroll_start(m)
    u.function("ts_hs_scroll_start")
    n = 0
    while True:
        r = TS.hs_scroll_step(m)
        r68 = u.function("ts_hs_scroll_step") & 0xFFFF
        if r68 != int(r) or not compare(m, u, f"high scores : step {n}"):
            print("step", n, "68030", r68, "model", r)
            return 1
        n += 1
        if not r:
            break
    print(f"  (high scores : {n} steps)")
    print("new campaign : 0 gap")
    return 0


def menu_case(m, u):
    """MENU=1: title menu (title_menu.py / title_menu.i) after the init, each step compared (DGROUP,
    screen; the fade of the end against mission.fade): with and without a saved game, events
    (keys, clicks inside and outside the buttons), the Secret Missions message (9A8A = 0)."""
    import title_menu as TM
    base_d, base_e = bytes(m.d[:0x10000]), bytes(m.ram[0xA0000:0xA0000 + 64000])
    cells = (                            # (saved game, Secret Missions installed, events)
        (False, 0, [(TM.KEY, 0x32, 160, 100), (TM.CLICK, 0, 10, 10), (TM.CLICK, 0, 160, 100),
                    (TM.KEY, TM.KEY_C, 0, 0), (TM.KEY, TM.KEY_ENTER, 60, 50)]),
        (True, 0, [(TM.CLICK, 0, 48, 38), (TM.KEY, TM.KEY_SPACE, 150, 150), (TM.KEY, TM.KEY_C, 0, 0)]),
        (True, 0, [(TM.KEY, TM.KEY_S, 0, 0)]),
        (True, 0, [(TM.KEY, 0x32, 160, 100), (TM.KEY, TM.KEY_C, 0, 0)]),       # (Continue Campaign)
        (True, 0, [(TM.CLICK, 0, 160, 100)]),
        (False, 1, [(TM.CLICK, 0, 160, 100)]),
    )
    for saved, secret, events in cells:
        m.d[:0x10000] = base_d
        m.ram[0xA0000:0xA0000 + 64000] = base_e
        m.sw(0x9A8A, secret)
        u.mu.mem_write(DGROUP, state68.convert(base_d))
        u.mu.mem_write(DGROUP + 0x9A8A, struct.pack(">h", secret))
        u.mu.mem_write(SCREEN, base_e)
        shown = TM.start(m, saved)
        u.function("tm_start", d0=int(saved))
        if not compare(m, u, f"menu (saved {saved}) : start"):
            return 1
        for kind, key, x, y in events:
            m.sw(0x84A4, x)
            m.sw(0x84A6, y)
            u.mu.mem_write(DGROUP + 0x84A4, struct.pack(">hh", x, y))
            c, c68 = TM.cursor(m), u.function("tm_cursor") & 0xFFFF
            r = TM.event(m, shown, kind, key, x, y)
            r68 = u.function("tm_event", d0=kind, d1=key, d2=x, d3=y) & 0xFFFF
            want = {None: 0xFFFF, "secret": 3}.get(r, r)
            if r68 != want or c68 != c:
                print(f"menu : event {kind, key, x, y} : 68030 {r68} cursor {c68}, model {r} cursor {c}")
                return 1
            if r == "secret":
                TM.secret_message(m)
                u.function("tm_message")
                # (the text, 280 bytes, runs from the buffer A8A6 over A98E..., words in state68 : the
                # same bytes on both sides, compared as such, then put back as words)
                over = m.d.index(0, 0xA8A6) + 2
                if u.read(DGROUP + 0xA8A6, over - 0xA8A6) != bytes(m.d[0xA8A6:over]):
                    print("menu : message : text buffer differs")
                    return 1
                u.mu.mem_write(DGROUP + 0xA8A6, state68.convert(bytes(m.d[:0x10000]))[0xA8A6:over])
                if not compare(m, u, "menu : message"):
                    return 1
                TM.redraw(m, shown)
                u.function("tm_redraw")
                if not compare(m, u, "menu : redrawn"):
                    return 1
            elif r is not None:
                u.fade["ref"] = None
                TM.finish(m)
                u.function("tm_finish")
                fd = u.fade
                if not (fd["ref"] is not None and fd["k"] == len(fd["ref"]) and not fd["gaps"]):
                    print("menu : fade", fd["k"], len(fd["ref"] or []), fd["gaps"])
                    return 1
                if not compare(m, u, "menu : end"):
                    return 1
                print(f"  (menu, saved {saved} : choice {r}, fade {fd['k']} steps)")
                break
    print("menu : 0 gap")
    return 0


def replies_case(m, u, reps, name):
    """Lines reps (0x34b2e) played step by step by the model (briefing.play) and by the 68030
    (debrief_reply on db_m, brief_step), compared at each image ; order of the conditions : the
    68030 returns the line played, compared with briefing.rest. -> (lines, images) or None."""
    import briefing
    from unicorn.m68k_const import UC_M68K_REG_D0
    codes = {briefing.IMAGE: 2, briefing.STEP: 1}
    k, prev, images = 0, None, 0
    cont = briefing.cont(m, reps)
    for j in cont:
        nm68 = u.call("debrief_rep", d1=k)
        k68 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
        if nm68 or k68 != j:
            print(f"{name} : reply 68030 {k68} (nm {nm68}), model {j}")
            return None
        g = briefing.play(m, reps[j], prev)
        n = 0
        while True:
            try:
                e = codes[next(g)]
            except StopIteration:
                e = 0
            except ia.NotModelled as ex:
                print(f"{name}, reply {j} : model : {ex}")
                return None
            nm68 = u.call("step")
            d0 = u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF
            if nm68 or d0 != e:
                print(f"{name}, line {j}, step {n} : " + (f"branch not modelled {nm68}" if nm68
                                                            else f"68030 {d0}, model {e}"))
                return None
            if e != 1 and not compare(m, u, f"{name}, reply {j}, step {n}", views=True):
                return None
            images += e == 2
            n += 1
            if not e:
                break
        prev, k = briefing.scene_played(reps[j], prev), j + 1
    u.call("debrief_rep", d1=k)
    if (u.mu.reg_read(UC_M68K_REG_D0) & 0xFFFF) != 0xFFFF:
        print(f"{name} : the 68030 goes on after the last line of the model")
        return None
    return cont, images


def funeral_case(m, u, p):
    """Funeral (0x3a385(p) : 1 the player, 0 a wingman) : start, first eulogy (step by step),
    ceremony, second eulogy, volleys and end (images of the cinematic and fade compared)."""
    import funeral as FU
    stages = []
    try:
        a, b = FU.begin(m, p)
        FU.eulogy_start(m)
    except ia.NotModelled as e:
        print("funeral : model :", e)
        return 1
    nm = u.call("fu_start", d1=p)
    if nm or not compare(m, u, "start of the funeral", views=True):
        print(f"funeral : branch not modelled {nm}") if nm else None
        return 1
    for reps, op, name in ((a, "fu_cer", "first eulogy"), (b, "fu_end", "second eulogy")):
        r = replies_case(m, u, reps, name)
        if r is None:
            return 1
        stages.append(f"{name} : lines {r[0]}, {r[1]} images")
        u.images_model.clear()
        u.cine_n[0] = 0
        u.cine_gaps.clear()
        u.fade["ref"] = None                # (the fade of the death : already done)
        try:
            FU.eulogy_end(m)
            if op == "fu_cer":
                FU.ceremony(m)
                FU.eulogy_start(m)
            else:
                FU.volleys(m, p)
        except ia.NotModelled as e:
            print(f"funeral ({op}) : model : {e}")
            return 1
        nm = u.call(op)
        stages.append(f"{op} : {len(u.images_model)} images, {len(u.cine_gaps)} different")
        fd_ok = True
        if op == "fu_end":
            fd = u.fade
            fd_ok = fd["ref"] is not None and fd["k"] == len(fd["ref"]) and not fd["gaps"]
            stages.append(f"fade : {fd['k']} steps of {len(fd['ref'] or [])}, {fd['gaps']} different")
        if nm or u.cine_gaps or not fd_ok or not compare(m, u, f"funeral ({op})", views=True):
            print(f"funeral ({op}) : branch not modelled {nm}" if nm else
                  f"funeral ({op}) : gaps {u.cine_gaps[:4]}, fade {fd_ok}")
            return 1
    print("  (funeral : " + " ; ".join(stages) + ")")
    print("funeral : 0 gap")
    return 0


def case_nav(m, u, n, seed):
    """Forced arrivals (0x22bb7) : starting state of the mission, fields drawn at random, written on both
    sides (DGROUP of the 68030 : that of the model converted), call, comparison ; then 0x24a1f."""
    import instruments
    import wctext as T
    rnd = random.Random(seed)
    base = bytes(m.d[:0x10000])
    scr = bytes(m.ram[0xA0000:0xA0000 + 64000])
    seen_set = set()
    for c in range(n):
        m.d[:0x10000] = base
        m.ram[0xA0000:0xA0000 + 64000] = scr
        u.mu.mem_write(SCREEN, scr)
        nn = m.b(0xBD18)
        k = rnd.randrange(nn)
        m.sb(0x660D, k if rnd.random() < 0.7 else rnd.randrange(nn))
        for j in range(nn):
            m.sb(0xD25E + 0x19 * j, rnd.choice((0, 1, 4, 5)))
            if rnd.random() < 0.3:
                m.sw(0xD25B + 0x19 * j, rnd.randrange(5))
            if rnd.random() < 0.3:
                m.sb(0xD25D + 0x19 * j, rnd.randrange(4))
        m.sb(0xC684, rnd.randrange(nn))
        if rnd.random() < 0.5:
            m.sw(0xD3E6, rnd.randrange(4))
        for s_ in range(10):
            if rnd.random() < 0.2:
                m.sw(0xAE4C + 2 * s_, rnd.choice((1, 0xA)))
            if rnd.random() < 0.2:
                m.sw(0xC974 + 2 * s_, rnd.randrange(4))
            if rnd.random() < 0.2:
                m.sb(0xC8AE + s_, rnd.randrange(4))
        if rnd.random() < 0.3:
            m.sb(0x6EA6 + 0x2A * m.w(0xD3E6), 1)
        if rnd.random() < 0.3:                   # a message already on the screen
            import cockpit
            cockpit.F_21b81(m, rnd.choice((0x8F6, 0x8E6)), m.ds, m.b(0x2E19) & 0xFF, rnd.choice((4, 0xFF)))
        force = 1 if rnd.random() < 0.2 else 0
        m.sl(0x84B4, rnd.randrange(1000))
        u.mu.mem_write(DGROUP, state68.convert(bytes(m.d[:0x10000])))
        try:
            instruments.F_22bb7(m, k, force)
            instruments.F_24a1f(m)
            m.sl(0x84B4, m.l(0x84B4) + 40)
            instruments.F_24a1f(m)
        except ia.NotModelled as e:
            print(f"case {c} : model : {e}")
            continue
        r = u.function("nav_22bb7", d0=k, d1=force)
        r = u.function("screens_24a1f")
        u.mu.mem_write(DGROUP + 0x84B4, struct.pack(">L", m.l(0x84B4)))
        r = u.function("screens_24a1f")
        if __import__("os").environ.get("NAV_CASE_DETAIL"):
            print(f"case {c} : point {k} (choisi {m.b(0x660D)}), force {force}, message "
                  f"{T.string_far(m, (m.w(0x8D3C) << 16) | (m.w(0x8D3A) & 0xFFFF))!r}")
        seen_set.add((k == m.b(0x660D), force))
        if not compare(m, u, f"case {c}"):
            return 1
    print(f"{n} arrivees : 0 gap ({sorted(seen_set)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
