# Wing Commander 2 030 : Wing Commander II -> Atari Falcon030 / TT030

Port (bring your own game : nothing of the original in the programs nor in the repository ; the player brings the GOG
copy) of Wing Commander II : Vengeance of the Kilrathi (PC DOS VGA, Origin Systems 1991 ; with Special Operations 1 and 2) to the
Atari Falcon030 (then TT030, CT60), tested under Hatari on macOS. Project built with the atari-port-kit (/Users/laurent/Projets/atari-port-kit):
the method is in `/Users/laurent/Projets/atari-port-kit/FRAMEWORK.md`. Code, comments, docs and commit messages in English;
explain the choices to the owner in French.

## Commands
- `make`: assembles `src/*.s` -> `build/WC2.PRG` (the game) and `build/tests/*.PRG` (test
  variants, tools), data generated in `build/data/` (the release's data files go into a `DATA`
  subfolder, read as `DATA\NAME.EXT`: FRAMEWORK.md section 10); everything is copied to `emu/hd/` (= drive
  C: of the Falcon, flat).
- `scripts/fresh.sh [FOLDER]`: a player's first start in a window : a clean drive (`build/fresh/hd`) with only the GOG copy and the
  released programs (CAMP with the sound's choice, FLIGHT, FLIGHT8, FSCENE), no `DATA\` : install, opening, campaign (`KEEP=1` : the drive kept).
- **Release** : `scripts/release.sh VERSION` (readme.txt of that version, clean tree : `build/release/WC2/` = WC2.PRG (CAMP with SND_MENU), SO1.PRG, SO2.PRG
  (the same with `-DCM_CAMPAIGN=1`, `2` : Special Operations, as SO1.EXE, SO2.EXE), FLIGHT,
  FLIGHT8, FSCENE, README/LICENSE/LGPL.TXT ; audited ; `wingcommander2-030-VERSION.zip`), then `scripts/release-check.sh` (the install, then the 4 key
  configurations and the TT : `shots/rcheck/*.png`, look at them all ; ~10 min), `git tag -a vVERSION`, the audit `--since origin/main` at 0, `git push origin
  master:main` with the tag, `gh release create` (repository bandersnatch75/wingcommander2-030, public).
- `scripts/run.sh [PROG.PRG]`: Hatari in a window (interactive use); `JOYPAD=1`: joypad A
  emulated on the keyboard.
- `scripts/shot.sh [PROG.PRG] [VBL] [out.png]`: capture without a window after N VBLs (50/s), in
  `shots/`. **Always use it to check a visual change**, then read the PNG. The EmuTOS boot takes
  >200 VBLs: capture at 400 at least.
- `scripts/series.sh PROG.PRG VBL COUNT [STEP]`: series of captures (animation frame by frame,
  with an AUTOTEST variant).
- `scripts/machine-test.sh PROG.PRG [st|ste|megaste|tt|falcon] [TOS image]`: a machine that is not a target
  gets a TOS message (`src/machcheck.i`, settings `MACH_TARGETS`, `MACH_MSG`) and the desktop again: captures
  `shots/mach_<machine>_a.png` (message) and `_b.png` (desktop), crash or not. `tools-py/check68000.py PROG.PRG`:
  68000 code from `start` to the refusal (vasm turns a far `bsr` into a 68020 `bsr.l`).
- `scripts/keytest.sh PROG.PRG CODE`: holds a key down (decimal ST code, 77 = right) and captures
  2 frames (`KEY_WAIT=9` and later VBLs at 32 MHz). Always make a control run with a key without effect (35 = H ; no longer A : the autopilot).
- `scripts/freeze.sh [folder]`: reference captures (`-DFREEZE=n`); `tools-py/compare_png.py ref
  other`: same rendering to the pixel?
- `tools-py/audit_release.py [--head | --since REF] [--window 12] [--orig FOLDER] [FILE or FOLDER...]`: before publishing, every window
  of the original's data (`orig/` and `--orig` folders) searched in the git history and the files given (exit code 1 if found).
- **The repository is public** (github bandersnatch75/wingcommander2-030, remote `origin`, master pushed to `main` ; history cleaned of the
  game's quotes on 2026-12-24, docs/decisions.md). **Before any push** :
  `tools/venv/bin/python tools-py/audit_release.py --orig assets/extracted --since origin/main` must find 0 window (assets/extracted/gamedat :
  GAMEDAT's blocks unpacked, `container.py -x assets/extracted/gamedat/NAME orig/gog/GAMEDAT/NAME` for each file ; without them the texts
  packed in the copy are not seen). A text of the game quoted in the docs or comments : describe it, do not copy it.
- `scripts/bench.sh PROG.PRG`: measure written to the TOS console (Hatari `--conout 2`).
  **Profile before optimising.**
- `scripts/fps.sh PROG.PRG [VBL]`: frame rate (screen flips over 250 VBLs, timed by the 200 Hz
  clock). `scripts/variant.sh NAME -DOPTION...`: a variant with its symbols (emu/hd/NAME.PRG);
  `scripts/profile.sh NAME.PRG [FROM_VBL] [TO_VBL]`: Hatari's profiler, ms per frame at 16 MHz per
  routine (`FRAME=`: the routine called once a frame, default `show_screen`; `SKIP=`: Hatari's own
  costs, FRAMEWORK.md section 12).
- `scripts/sound.sh PROG.PRG [VBL] [out.wav]`: records the sound (Hatari AVI -> WAV).
- `scripts/memtrace.sh PROG.PRG VBL...`: memory `$3e0-$3ff` of a `-DDEBUG_MEM` version.
- `scripts/kit-test.sh`: this project's folder `WC2` of the shared kit `~/Projets/kit-test/` (made again with the whole kit by
  `~/Projets/kit-test.sh WC2`; `PRGS` : the tests in progress only, no data of the copy); **tests on
  real hardware: `docs/hardware-tests.md`, to extend with each feature that depends on the
  hardware**.
- `scripts/amiga.sh`: the original in FS-UAE (if Amiga); F12 > Save state for the analysis.
- `scripts/setup-tools.sh`: reinstalls the tools (vasm, vlink, a56, EmuTOS, Python venv).
- Variants: `ECHT` / `ECHT16` (scaler against the model, `scripts/scale_test.sh`), `PROT16R` (prototype of the flight engine, WC2 ships and cockpit), `PROT16RB` (its measure, `scripts/bench.sh`). `VOLT` / `VOLTS` (flight model, `scripts/flight68_test.sh`). `FLY` (free flight from the start of the first mission), `FLYB` (its times, `scripts/bench.sh`), `FIGHT` (the first fight of the campaign, with its AI ; `FIGHTB` its times ; `FIGHTM` with the sound's choice, the MT-32), `RENDT` (its pixels, `scripts/render_test.sh`), `LOCK` (a fight in a ship with guided missiles ; `LOCKB` its times, `RENDTL` its pixels), `JUMP` (the player's jump in a Broadsword ; `RENDTJ` its pixels), `AUTO` (key A at step 40 in FLY, `-DAUTO_DEMO`), `LOOPT` / `LOOPTS` (flight loop, `scripts/loop68_test.sh` ; `-DSOUND_LOG` : the sounds asked, logged in the state). `OPLT` (the DSP's OPL2, `scripts/opl_test.sh`). `SAMPB16` / `SAMPB24` / `SAMPB16L` (16 390 Hz) / `SAMPB24P` (each word after a poll of the port ; the others `-DNOPOLL`) (the cost of a sampler on the DSP : `src/sampb.s`, `src/sam.a56` ; 2 sample bytes a word by `move.w` ; `-DSINK` : the words to RAM, the 68030's own cost ; `scripts/bench.sh SAMPB24.PRG 1500`, its result also in `SAMPB24.TXT` ; docs/hardware-tests.md S ; model of the music with samples : `tools-py/wc/sampler.py render|list`, captures `midi_capture.py`, FluidR3 in `tools/soundfonts`). `OSAMB13` / `OSAMB16` (the OPL2, 4 channels, and 13 / 16 voices on one DSP : `src/osamb.s`, `src/osam.a56` ; opl.a56's parts in `src/opl_*.a56`, shared ; `OSAMT` : `scripts/osam_test.sh`, against `test_osam.py` ; the effects' OPL2 channels in a fight of the original : `tools-py/wc/sfx_voices.py`). ECHT, PROT, VOLT, FLY, FIGHT, FIGHTM, LOCK, RENDT, JUMP, RENDTJ, LAND, AUTO, SCENE (`build/scene`), FSCENE (`build/flyscene`), CAMP, FLIGHT, FLIGHT8, FLY8, FIGHT8, FIGHT8L (`build/opl68live`), RENDT8, RENDTL8, RENDTJ8, `DATA\FLIGHT.DAT`, `DATA\CPITnn.DAT` (`build/campaign`), `build/campaign/ref`, `build/data/camp_inputs.i`, `build/install` (INSTT, its drive), `build/install_fat` (its FAT16 image), OPENT (`build/opening`), DEATHD, EJECTD, LAUNCH, MAPT, MAPD, `build/navmap`, `build/transfer` (the original's pictures) and the files of LOOPT, SCENET and SAYT (`build/sayt`) contain data of the copy : never distributed (list kept up to date: name, options, what it is for).

## Analysis of WC2.EXE (tools-py/wc/)
- **Copied from Wing Commander 030 ; only these are adapted to WC2** : `container.py`, `lzw.py`, `images.py`, `overlays.py`, `calls.py`,
  `x86.py`, `manifest.py`, `bench.py`, `match.py` and `addrmap.py` (new), `mission.py`, `test_mission.py`, `fields.py`, `scene.py`, `scene_trace.py` (new), `supertm.py`, `scale.py`, `test_scale.py`, `flight.py`, `test_flight.py`, `state68.py`, `test_flight68.py`, `loop.py`, `test_loop.py`, `test_loop68.py`, `test_render.py`, `weapons.py`, `test_weapons.py`, `ai.py`, `test_ai.py`, `lock.py`, `test_lock.py`, `decomp.py`, `start_state.py`, `instruments.py`, `test_instruments.py`, `music.py`, `adlib.py`, `sounds.py`, `make_music.py`, `check_music.py`, `check_adlib.py`, `test_adlib.py`, `music68.py`, `adlib68.py`, `test_opl.py`, `opl2.py`, `radio.py`, `test_radio.py`, `test_messages.py`, `vidcom.py`, `test_vidcom.py`, `jumps.py`, `test_jumps.py`, `autopilot.py`, `test_autopilot.py`, `scenevm.py`, `test_scenevm.py`, `sceneeng.py`, `test_sceneeng.py`, `test_scenedraw.py`, `sceneload.py`, `sceneinput.py`, `test_keys68.py`, `sceneheap.py`, `test_sceneheap.py`, `scenesay.py`, `test_scenesay.py`, `test_say68.py`, `scenerare.py`, `test_scenerare.py`, `make_scene.py` (new), `transitions.py`, `trans_orig.py`, `test_transitions.py`, `opening.py` (new), `transfer.py` (new), `death.py` (new), `test_death.py` (new), `eject.py` (new), `test_eject.py` (new), `wctext.py`, `navmap.py` (new), `hand.py` (new : the pilot's hand, `hand.py check` against WC2.EXE with EMS), `pause.py` (new : the pause's box, `pause.py check`), `views.py` and `test_views.py` (new : F5-F9, the missile camera) ; `mstart.py` (new), `test_mstart.py` (new) ; `pilots.py`'s `tm_point`, `tm_frame`, `tm_line`, `tm_ellipse`, `tm_image`, `tm_fill` (proven for WC2 by `navmap.py`). **All the others still hold WC.EXE's
  addresses** (DGROUP 0x1231, header 0x1200) : models to adapt one by one, not tools to run.
- `bench.py [TICKS] -s tools-py/wc/scripts/mission1.txt [-i FOLDER] [-p states.npz]` : the original, whole, from its start to the
  first flight (~10 s). `BENCH_EXE=SO1.EXE` / `SO2.EXE` (another DGROUP : see the comment).
- `match.py WC.EXE WC2.EXE OUT` -> `data/match_wc1_wc2.txt` : function of WC1, size, function of WC2, size, ratio (file offsets).
- `addrmap.py data|func ADR...` : WC1's address (DGROUP / file) -> WC2's ; `addrmap.py pair ADR [ADR2]` : the two listings side by side.
- `test_flight.py [N [STEPS [SEED]]]` : flight model against WC2.EXE (~15 s for 200 200). `scripts/flight68_test.sh [N [SEED]]` :
  `src/flight.i`, `src/controls.i` against the model in Hatari (`PRG=VOLTS` : paths of the 68060). A word or long used by the 68030 : to
  add to the map of `state68.py`.
- `test_loop.py [N [STEPS [SEED]]]` : flight loop against WC2.EXE. `scripts/loop68_test.sh [N [STEPS [SEED]]]` : `src/loop.i` against the model.
  `scripts/render_test.sh [STEPS [EVERY [SEED [DAMAGE]]]]` : pixels of `src/fly.s`, instruments included, against the original's screen
  (`shots/render_gap.png`) ; DAMAGE 1 : gauges at random, 2 : an enemy too ; 3 : a fight around the player, who shoots (shots, missiles, explosions, debris, flash, lights).
- `test_instruments.py [STEPS [SEED [DAMAGE]]]` : instruments against WC2.EXE (words and pixels) ; `src/instr.i` is in `loop68_test.sh`.
  `start_state.py` : state, palette, images and tables of flames of the first flight from the bench -> `build/data/start.*` -> `tools-py/make_fly.py`.
- `test_weapons.py [N [STEPS [SEED [FUNCTION]]]]` : weapons (`weapons.py`) against WC2.EXE ; `src/weapons.i` is in `loop68_test.sh` (random battles,
  then a fight ; `KEEP=1` : its files kept). `decomp.py ADR...` : compact reading of functions of WC2.EXE (a help, the listing is the reference).
- `test_ai.py [N [STEPS [SEED [FUNCTION]]]]` : AI of the ships (`ai.py`) against WC2.EXE, then the real fight of the first navigation point ;
  `src/ai.i` is in `loop68_test.sh` (`ONLY=ai` or a part of a function's name ; `FROM=fight` : the flight from that fight ; `VBL` : longer for
  more cases). `start_state.py fight` : that fight's state -> `make_fly.py build/data fight` -> `FIGHT.PRG`.
- `test_lock.py [N [SEED [FUNCTION]]]` : lock of the missiles, lead sight, LOCK light (`lock.py`) against WC2.EXE ; `src/lock.i` is in
  `loop68_test.sh`. **States** (`start_state.STATES` : start, fight, lock, jump) : `start_state.py lock` -> `make_fly.py build/data lock` -> `LOCK.PRG` ;
  `STATE=lock` for `test_instruments.py` and `scripts/render_test.sh`, `FROM=lock` for `scripts/loop68_test.sh`. Another ship or mission : a line there.
- **A cockpit whose window is not at the screen's top** (mission 032's, PCSHIP.V01 : 320 x 70 at line 24) : the original's driver draws the sight,
  lead sight, symbols and the message line in the view's window (B1E, B20 added : `sight_picture`, `rd_layout`) ; dust and distant stars around
  B1A, B1C without them (fly.s). `STATE=m032 tools-py/wc/test_render.py case 20 10` then RENDT assembled with `-I build/campaign/data/032` first,
  `test_render.py compare` : left, 2 pixels of the window's last column. **Lights** (0x957d) : a light is drawn once it has been lit since the cockpit was drawn (B184 starts at 0) ; never lit : the cockpit as it is (PCSHIP.V01's pictures "off" are not its colours) : `lt_last` (instr_draw.i) ; RENDT takes the lights the original has drawn from FF60 (`test_render.lit`). The screens kept (`IN_H`) : 72 lines (PCSHIP.V01's : 67). `draw_hits` : a light without
  pixels in a cockpit (count 0) is skipped (it looped 65536 times : the freeze of mission 032).
- **The pilot's hand** (EMS only in the original : `draw_hand`, instr_draw.i ; fixed set `HAND_SET` = PILOTANM.VGA block 3) : `render_test.sh`
  draws `hand.py`'s hand on the original's screens (the bench has no EMS) ; `NO_HAND=1` : without it (a control).
- **The object on the view ?** (0x42f60, the collisions) : `weapons.seen` + `weapons.box_of` (scale.box ; None : projected only, the tests
  without images), `test_weapons.py N 0 SEED "collision, on the view"` (the bench's driver ; `NO_BOX=1` : the control) ; 68030 `w_seen` /
  `fl_box_seen` (fly.s : object_image + in_box) ; RENDT's `RENDT.SEE` against `test_render.py` (the line "0x42f60").
- **A crash** (vectors 2-8 while `main` runs) : `falcon.i` ex_trap : the program's `ex_clean`, the usual exit, "Exception n, PC +x,
  address a", Pterm(`EX_CODE` 99) ; FLIGHT or FSCENE ended so : CAMP / the flight leave too (`ex_leave`). `-DEX_TEST=n` (fly.s) : an illegal
  instruction at step n ; `-DMEM_START` (with `-DMEM_LEFT`) : the memory free as FLIGHT starts.
- **The pause** (P : "GAME PAUSED" in a box, a key or a click goes on ; Ctrl+P : no box) : `fl_pause` (fly.s), model `pause.py check` ;
  `scripts/pause_test.sh [PROG]` (`CTRL=1`, a TT : `MACHINE=tt KEY_WAIT=12 ... FIGHT8.PRG`).
- **Cheats** (ours, as Wing Commander 030's ; `loop_cheats`, set by fly.s only, never in LOOPT) : Ctrl+I the player invulnerable or not (the
  original's own switch `C0`, G_MORTAL), Ctrl+K the target destroyed (another side's ship, not dying : `w_destroy` by the player, its skill
  cleared first) ; a message on screen 1 (`cheat_say` : W[8F3]'s buffer, `j_say`). `MAIN_SRC=fly.s scripts/variant.sh CHEATD -DFIGHT=1
  -DCHEAT_DEMO=40 -DNO_SOUND=1` : Ctrl+I at step 40, Ctrl+K 30 steps later, traced at `$3e0`.
- **The views from outside** (F5 chase, again : slow ; F6 the wing, the whole screen : P_VIEWS record 5, TL_ROWS 25 ; F7 the target ; F8 the missile
  camera on or off : a missile fired is followed, view 7 ; F9 the next ship) : `views.py` (+ `loop.change_view(view, seen)`, `loop.camera`,
  `weapons.missile_key`), `test_views.py [N [SEED [FUNCTION]]]` (~1 min for 60 ; `STATE=lock` : a ship with missiles, F8 and Return in its flight ;
  `NO_F8=1`) ; `src/views.i`, `ONLY=views scripts/loop68_test.sh` (`FROM=lock`) ; `OUTSIDE=1 scripts/render_test.sh` (their pixels ; `STATE=lock` :
  missiles too). The message line is drawn in these views too (`rd_prepare`).
- **Anything new drawn in the flight** : its box to `tl_mark` (in the windows, before `cockpit_tiles`), or, on the cockpit, erased by its own
  code from the screen's record (`slot`, `src/tiles.i`) : nothing is cleared as a whole any more. Check : `RENDT`'s output before and after.
- **Sound** : `src/sound.i` (Timer A 59.94 Hz, the DSP), `music.i` (sequencer, effects), `adlib.i` (driver), `opl.a56` (the OPL2 on the DSP), `sounds.i` (which
  effect or piece, when : `sounds.py`, `flight.play`). `check_music.py -a [-6] [-s tools-py/wc/scripts/shots.txt] TICKS` (the script : the intro, a flight, shots ; ~2 min with `-6`),
  `test_adlib.py -6`, `scripts/opl_test.sh`, `scripts/opl_realtime.sh` (FIGHT : the DSP at real speed). `build/data/music.bin` (`make_music.py`) : data of the copy.
  Recording without disturbing the Mac : `SDL_AUDIODRIVER=dummy scripts/sound.sh FIGHT.PRG 1800`. **The MT-32** (A52C = 1, the original's Roland path) : `-DSND_CARD=1`, or
  `-DSND_MENU` the screen of the machine at the start with the sound's choice at its bottom (WC1's : `src/hardware.i`, `src/sndmenu.i` ; 1 none, 2 the AdLib, 3 the MT-32, 10 s : 2 ; the MT-32's 118 start messages there ; `FIGHTM.PRG`, `scripts/scene.sh` in a window ; `CARD=1` : the MT-32 without it ;
  `MIDI=1` : Hatari's MIDI out on) ; `check_music.py [-6] [-s SCRIPT] TICKS` (without `-a`) : the Roland path against the original ; `-DMIDI_LOG=bytes` : the MIDI bytes sent,
  their count at `$3d8`, the log's address at `$3dc`. `-DNO_SOUND=1` : FLY/FIGHT/LOCK silent (RENDT : always). **The music with samples (BETA)** : choice 4 of the sound's screen on a Falcon, `-DSND_CARD=1 -DSND_SAMPLES=1` (`snd_samples`) :
  the MT-32's path into `src/sampler.i` (13 voices on `osam.a56`, `DATA\SAMPLES.DAT` : `make_bank.py`, FluidR3), the effects on a second
  sequencer (`snd_a5fx`) with 4 OPL2 channels ; command lines : card 3, then the bank's address ; `-DSM_LOG=adr` : the voices each tick
  (docs/decisions.md 2026-12-25).
- **Radio** : `src/radio.i` (queue, say, face, message line's logic, speech through `snd_speech`), `src/radio_draw.i` (the line, the face) ; model
  `radio.py`, `test_radio.py`. `BENCH_EMS=1` : the original with expanded memory and a Sound Blaster (faces and speech, as the GOG copy ; script
  `tools-py/wc/scripts/mission1_ems.txt`) ; without, texts. `LINES=1 test_instruments.py` : random texts on the message line ; `ONLY=radio
  scripts/loop68_test.sh` ; `render_test.sh` : the line's text at FF00 of the state (the PC's stack ; C246 : the VID-COM's title).
  **Messages of the screens** (damage, warnings : fields `B200`, `B20F`) : `radio.py`, `test_messages.py [N [SEED [FUNCTION]]]`, `ONLY=message
  scripts/loop68_test.sh` ; `-DBENCH_FIELD` (with `-DLOCKF`, `scripts/variant.sh`, `MAIN_SRC=fly.s`) : a message for ever on each screen (its time, a capture).
- **Fighters by their file** : a fighter's class (0-6, record + 14h = 12) takes its images, target picture and flames from its `SHIP.Vnn` (record + 16h),
  as a new wave loads it (0x312fd) : `loop.fighter_file`, 68030 `fighter_file`, `P_SHIPS` (fighters and big ships of all the mission's sectors : `make_fly.mission_files`).
- **Missions** (sectors, waves, the pilots' ships, their classes and AI records) : `mission.py` (`loop.MISSION` : on in the loop, after a death, when no
  enemy is near), `test_mission.py [N [SEED [FUNCTION]]]` (entering each sector, next wave, end of a wave, journeys in the original's flight ; `DEBUG=name` :
  all the gaps ; the scene of an event, 0x52fc3, taken out of the original as in the model : `SCENES=1` plays it) ; `src/mission.i` (`ms_data` : `make_fly.mission_data`, `P_MISSION`), `ONLY=mission scripts/loop68_test.sh`. A far pointer that the
  original allocates : a fake one (`mission.fake`), compared as "zero or not" (`mission.unfake`). Left out : the scripts.
- **Areas of asteroids and mines** : `fields.py` (0x43a8b every 16 steps, 0x439ae from the scenery each image), `test_mission.py N SEED field` ;
  `src/fields.i`, `ONLY=areas scripts/loop68_test.sh` ; `FIELD=1 scripts/render_test.sh` : the original flown into mission 1's area ; `-DIN_AREA=1`
  (`MAIN_SRC=fly.s scripts/variant.sh`) : FLY / FLYB start in it.
- **VID-COM and landing** (key C, its menu on screen 1, the messages sent, the landing : `B0`) : `vidcom.py`, `test_vidcom.py [N [SEED [FUNCTION]]]`
  (without FUNCTION : then the original flown with C and digits) ; `COMMS=1` for `test_instruments.py`, `scripts/render_test.sh` and
  `scripts/loop68_test.sh` (the keys of the VID-COM in their flights) ; `src/vidcom.i`, `ONLY=vidcom scripts/loop68_test.sh` ; the menu drawn by
  `instr_draw.i` (`fixed_comms`, `in_layout`). FLY : landed (`B0`) : the logic stops, 3 s, then the flight again ; `-DLAND_DEMO=1`
  (`MAIN_SRC=fly.s scripts/variant.sh LAND`) : a landing asked by the program near the home, traced at `$3e0` (`scripts/memtrace.sh`).
- **Jumps** (ships jumping out and in, their flash, the end of their life ; the player's : key J, 0x3071f / 0x308e0) : `jumps.py`,
  `test_jumps.py [N [SEED [FUNCTION]]]` (`journey` : the player's jump flown in the original, `STEPS`) ; `src/jumps.i`, `ONLY=jump
  scripts/loop68_test.sh`. `JUMP.PRG` (`-DJUMPF`, data `flyj` : `start_state.py jump`, the player in a Broadsword, `test_jumps.jump_setup`) :
  J at step 40, traced at `$3e0` ; the view from outside (13 : `P_VIEWS` 4) ; `STATE=jump scripts/render_test.sh 200 2` (RENDTJ) : its pixels.
- **Autopilot** (key A : 0x66e9, its check 0x9409, the autopilot 0x2948c : the wing follows, 120 images of the view from outside, leaps,
  the formation) : `autopilot.py`, `test_autopilot.py [N [SEED]]` (`WHY=1`, `WATCH_AT=hex`, `ONLY=turns`) ; `src/autopilot.i`, `ONLY=autopilot
  scripts/loop68_test.sh`. `AUTO.PRG` (`MAIN_SRC=fly.s scripts/variant.sh AUTO -DAUTO_DEMO=1 -DNO_SOUND=1`) : A at step 40, traced at `$3e0`. `scripts/home_test.sh SSM VBL` (FLIGHT `-DHOME_DEMO`, `STEP`, `OPTS="-DHOME_POINT=p -DHOME_DX=x -DHOME_DZ=z"`, `EXTRA_M`) : the return to the home ship flown by the autopilot, pictures and `$3e0` in `shots/homeSSM` (docs/decisions.md 2026-12-27). **A big ship's file** : 17 views (type 14) or 37 (block 17 has images : types 13, 12) : `make_fly.whole_blocks`, install.i `in_set`.
- **Ejections** (Ctrl+E, 0x675b : B0 = 2 unless the ejection system is destroyed, a sound if it fails ; a wingman whose pilot may eject, 7170, ejects
  instead of dying, 0x46890 ; his pod when his ship's life is out, 0x4693d : class 2Ch, PILOTANM.VGA block 2 ; then the wave's script 4685 + 12Ch) :
  `eject.py`, `test_eject.py [N [SEED [FUNCTION]]]` (~10 s for 40), `src/eject.i`, `ONLY=eject scripts/loop68_test.sh`. Ctrl : D148 2800h, Alt : 300h (fly.s
  `read_keys`, seen in the bench). The campaign's flights end at once when B0 is set (ejected, landed, F10). `MAIN_SRC=fly.s scripts/variant.sh EJECTD
  -DEJECT_DEMO=40 -DEJECT_SIDE=-700` : ship 3 ahead of the stopped player, destroyed at step 40, his pod in sight ; `$3e0` : its type, class, image, place.
- **Carriers launching fighters** (0x533d6 from 0x3e523, `641E` 39h to 3Bh : the Concordia is 3Ah) : `ai.launch`, `test_ai.py N 0 SEED launch`, `a_launch`
  (`src/ai.i`), `ONLY=launch scripts/loop68_test.sh`. An enemy among the first 10 ships : every `CFBE` steps (100 for the Concordia ; its count `CFAA`) a
  fighter of the file of the first fighter of its side (the player's for the Concordia), with that fighter's pilot, radius + 500 ahead of it.
  Mission 032 (a fight at the Concordia from the start ; `LAUNCH.PRG` : fly.s assembled with `-I build/campaign/data/032` first, `scripts/run.sh LAUNCH.PRG`) : `-DLAUNCH_TRACE=2` (with `-I build/campaign/data/032`) traces the count and the ships at `$3e0`.
- **The navigation map** (N while screen 1 shows COMP NAVIGATION : 0x34599 in the overlay of file 0x32e10 ; the frame and the map of COCKPIT.VGA
  blocks 1, 2, the sector's file, the points, areas, stars and their labels, the panel's texts, the blinking point and the time ; N the next point,
  the mouse over a point chooses it, Return, Space or a click : the end, Escape : the choice given back) : `tools-py/wc/navmap.py trace` (the original
  from mission1_ems, N twice : `build/navmap`, ~15 s), `navmap.py check` (the model against its 45 steps : 0 pixel ; `png N`), `src/navmap.i` (the
  map on 8-bit pages shown in true colour, its text engine : WC2's 0x15928 family) and `src/navdraw.i` (TM.DRV's point, frame, segment, ellipse : WC1's
  pilots.i) ; data `make_fly.navmap_data` ; the fields it reads in the 68000's order : `state68.NAVMAP`. `scripts/map_test.sh` (MAPT.PRG, ~12 s : its
  44 steps against the model, `shots/mapt_*.png` on a gap). `MAIN_SRC=fly.s scripts/variant.sh MAPD -DMAP_DEMO=40 -DNO_SOUND=1` : the map at step 40,
  N 100 pictures later, Escape 100 more. Left out : the "no navigation data" message when no point is offered (the map not opened).
- **Scenes** (the missions' scripts, and all the game's cinematics) : `scene.py FILE [BLOCK...]` (IFF CSCP, the VM's bytecode disassembled),
  `scene_trace.py N` (the VM's ops while the original plays incident N). **The VM** (0x4d320, all 182 handlers) : `scenevm.py` ; the
  engine's functions it calls are asked (`Mem.call`). `test_scenevm.py [N...]` (default : the campaign's scripts ; `TICKS`,
  `SHOW`, `OPS=1`, `CALLS=1`, `DEBUG=op`) : op by op against the original, nested calls of the VM followed, the engine's calls checked
  (target, arguments) and masked. **The engine** (the objects' turns and drawing) : `sceneeng.py` ; `test_sceneeng.py [N...]` (`ONLY=hex`)
  function by function ; `test_scenedraw.py [N [TICKS]]` (`SAVE=folder`) : every sprite drawing (SUPERTM's scaler = `scale.draw`), window
  fill / copy (TM.DRV) and subtitle (`radio.layout`) against the original's pixels. **The loader** (0x5110f : a CSCP file -> the resources'
  and kinds' records, the objects its names give, run once) : `sceneload.py` ; `test_sceneeng.py` checks it function by function,
  `WHOLE=1` : the whole load as one function (its own functions chained in the model). **68030** : the PC's memory kept as it is (`src/scene.i` :
  far pointers, little-endian macros, `sc_ext` for the calls not ported) ; `src/sceneload.i` (the loader), `src/scenevm.i` (the VM :
  `vm_step` an op, `vm_run` 0x4d320 ; the clock through `sc_clockw`, read by read), `src/sceneeng.i` (the turns, the sprite and plane
  drawing, the image shown, the subtitle), `src/scenedraw.i` (the drivers' entries : sprites through `scale.i` into the 8-bit windows,
  fill, copy, the subtitle's text), `src/sceneinput.i` (the event queue, the poll ; model `sceneinput.py`), `src/scenekeys.i` (the Falcon's
  keys into that queue, from `ikbd.i`'s `kb_take` ; `test_keys68.py` : in Unicorn ; not in SCENET), `src/sceneheap.i` (the original's far heap, the blocks
  read from the player's `GAMEDAT` (`hf_dir`), the images ; model `sceneheap.py`, `test_sceneheap.py [N [SEED]]`),
  `src/scenesay.i` (the near heap, the list of effects, the speech's slots ; with `SOUND` the glue to `music.i` and `snd_speech` : lines read ahead in 8 buffers of 64 KB ; model
  `scenesay.py`, `test_scenesay.py [N [SEED]]` ; `scripts/say_test.sh` : `SAYT.PRG`, lines and effects played in Hatari and found in the recording, ~1 min) ; `scripts/scene68_test.sh N[,N...] [LIMIT]` (`test_scene68.py`, `SCENET.PRG` : `src/scene_t.s`)
  : their writes and calls against the original's, byte for byte (`PER` calls of each function a script ; `VM=1` : the VM's ops instead ; `DRAW=1` : the drivers' calls ; `INPUT=1` or
  a hex address : the input's, with made-up ones ; `KEYS=tick:name[:held],...` : keys pressed ; `VM=1 PER=0 KEYS=...` : only the ops that met a key ; `HEAP=1` : the heap's, the
  files' and the images', with made-up ones (files copied to `emu/hd/GDTEST`) ; `SAY=1` : the speech's and effects' ; **script -1 : the introduction of a new game** (spoken ; `INTRO_AT`, `NO_AHEAD=1` : each line said from its file, as on the Falcon ; also for `test_scenevm.py`, `test_sceneeng.py`) ; `REUSE=1` : the
  last cases again, for a control ;
  `KEEP=1`, `VBL` ; ~1 s a case at 16 MHz). SCENET's files hold data of the copy : never distributed.
  **The rare functions** (music list, films, windows, levels freed) : `scenerare.py`, `test_scenerare.py [PART OF A NAME]` (made-up states, ~18 s), `src/scenerare.i`, `RARE=1 scripts/scene68_test.sh`.
  **The transitions** (op A5h, ten kinds) : `transitions.py`, `test_transitions.py [KIND...]` (against the original's code : `trans_orig.py`, ~10 min all), `src/scenetrans.i`,
  `TRANS=1 VBL=60000 scripts/scene68_test.sh` (the model's 153 cases, ~2 min) ; `pl_change` in play.s ; `OPTS=-DTRANS_DEMO scripts/scene.sh -1` : the ten kinds in turn on the scene, every 3 s from 3 s after its own first picture (before it, its window B3F8 holds only leftovers).
  **The game is followed with expanded memory** (A92A = 1 ; the owner's decision, 2026-12-20) : a second heap of ours, C0000-FFFFF (`hp_high_make`) ; never drop a feature for lack of EMS.
  **A whole scene** : `scripts/scene.sh [N]` (`src/play.s`, `SCENE.PRG`, own drive `build/scene/hdN` ; N an incident, -1 the introduction of a new game) in a window ; `SHOT="VBL..."` :
  captures `shots/scene_N_VBL.png` and a trace at `$3e0` instead (polls, 738, the speech's bytes left, functions missing, pictures, lines) ; `HD=$PWD/build/scene/hdN FRAME=en_image_show
  scripts/profile.sh SCENE.PRG 1000 1200` : its times. A function it needs : a line of `t_table`. At its end it prints the functions missing. `SCL_BPP` 1 there : `OPTS=-DSCL_BPP=1
  REUSE=1 DRAW=1 scripts/scene68_test.sh` checks that path.
  **Scenes inside the flight** (a mission's scripts but 75h, 0x52fc3) : FLY / FIGHT / LOCK run `FSCENE.PRG` (`src/play.s -DFLIGHT_CHILD`, its command line : script,
  wear, 467F, 4681, card ; `DATA\FLYSCENE.IN` / `.INR` : `make_scene.py 100`'s memory, patched ; exit code : var 9 -> B0) from `src/flyscene.i` (sound, keyboard, user mode
  given back around Pexec ; the cockpit drawn again ; no FSCENE.PRG : the flight goes on) ; `scripts/flyscene.sh [N [PROG]]` (own drive `build/flyscene/hd` ;
  `-DSCENE_TEST=n` : the script n asked at step 40 ; `SHOT`, `CARD`, `MIDI` as scene.sh ; `EVENT=n scripts/flyscene.sh 0 FLY` : a real event 1 n 0 of a later mission
  (decimal : 114 = 72h, 103 = 67h, mission 7's) put in sector `ESECTOR` (1) of mission 1 (which has none), the autopilot at step 40 : the script by mission.i's own paths ;
  `$3f8` Pexec's result, `$3fc` the pilots' table's word 11 (67h : 0, as the original)). The child shares the pilots' table (W[CF98] <-> the gameflow's var 50h on, 0x52677) ;
  after it, B0 = 0 : `fl_reload` (0x52ef0's removals, the wingman, 0x483ce(0, 0)). Tests of SCENET in parallel : in copies of the project only (one `emu/hd/SCENET.*`) ; 60 cases : `VBL=15000`, HEAP and SAY (~250) : 45000.
- **The campaign** (title, personnel database, pilots' room, scenes, flights, saved games) : `scripts/campaign.sh` in a window (`src/play.s -DCAMPAIGN` + `src/campaign.i`, CAMP.PRG ;
  its drive `build/campaign/hd`, `SAVEGAME.WC2` there is the player's : never erased ; Escape or Space : a scene skipped ; in flight F10 : the mission carried out, Escape : back to the room). The flights : `FLIGHT.PRG`
  (`src/fly.s -DCAMP_CHILD`, `src/flycamp.i`) run by Pexec, the gameflow's variables' address, the card and the mission on the command line, its data read from
  `DATA\FLIGHT.DAT` and `DATA\CPITnn.DAT` (none : exit code -1, no flight ; the mission's start made by FLIGHT itself : below), exit code B0 (1 landed, 2 ejected, 3 the home ship lost, 4 died, 5 given up, 15 left) ;
  `SOURCE=x tools-py/make_missions.py [-f] [-a]` : the data (made again when make_fly.py, mstart68.py or state68.py changed ; `-f` : the states too) ; `scripts/mission_shots.sh [SSM...]` : a picture of each -> `shots/missions.png` (~70 s ; FLIGHT assembled for each with `-DCAMP_MISSION` : then the bench's gameflow words and seed, `build/data/camp_inputs.i`, `mstart68.py inputs`).
  **The mission start without the bench** (the installer, step 2) : `tools-py/wc/mstart.py capture|inputs [SSM...]` (the bench's states at 0x30ba5 and 0x7343, the flight's
  reads -> `build/campaign/data/SSM/start.npz`, `inputs.npy` : data of the copy) ; the model `mstart.game_state` (WC2.EXE, the mission, CAMP's 32 gameflow words, a seed : the segment before the mission) then `mstart.setup` ; `tools-py/wc/test_mstart.py [SSM...]` (~20 s : 0 gap on the relevant bytes
  for all 48 ; `ALL=1`, `SHOW=n`, `PRE=1` : from the bench's segment). **00BC = 1 in every bench state** (the "Origin" argument : debug keys) : 0 for the player ; `docs/analysis.md` "The mission start". Overlay code : hook at its stub, `mstart.code_offset`.
  **The flight's data from the model** : `tools-py/wc/mstate.py` (state, palette = BRIEF.PAL block 0 with colour 248 from B420, cockpit,
  image pointers from the fake pointers, skip / out) : states "xSSM" of `start_state.py` ; `SOURCE=x tools-py/make_missions.py [-f]` -> `tools-py/make_flight.py` :
  **the data split** : `DATA\FLIGHT.DAT` (~5.3 MB : what the 48 share, the COCKPITS table, SETDIR, the radio without speech ; at its end the area
  `IMAGES` : every image set of the recipe, each its table then its images),
  `DATA\CPITnn.DAT` (0.8 MB : PCSHIP.Vnn's views, lights, pilot ; made for the place right after FLIGHT.DAT's part before IMAGES, read there) and
  each mission's `Mssm.DAT` (~90 KB : "WC2M", `make_fly.MISSION_PIECES` : state, tables, flames) now only in `build/campaign/ref` : the tests' reference, FLIGHT no longer reads it ;
  FLIGHT (`flycamp.i` camp_load : FLIGHT.DAT with room for the largest CPIT ; camp_mstart : the start ; camp_cockpit : CPITnn.DAT, nn its player's class's file ; camp_sets : only the sets of IMAGES the mission uses, ms_tb's and the cockpit's, read into a block of their own, the others an empty set ; `-DSET_CHECK` : a set not read but asked, at `$3f0`) (2.2 MB + the mission's sets, 0.6 to 1.5 MB ; FSCENE fits on 14 MB without fast RAM : `FLIGHT_OPTS=-DMEM_LEFT=1` for `scripts/campaign.sh -t`), then the speech of the pilots here from the player's
  `GAMEDAT\COMMUNIC.Snn` (`src/gamedat.i` gd_speech ; gd_lzw, shared with sceneheap.i) ; `scripts/speech_test.sh [SSM...]` (`ALL=1` : every pilot, LZW too) :
  its blocks and the sum of their bytes against Python's. **The mission's start on the 68030** (`src/mstart.i` ms_start : game_state's mission part, then 0x30ba5 and
  0x728d's head, as `mstart.setup` ; data : FLIGHT.DAT's BASE (`mstart.base` in the 68000's order) and START (`tools-py/wc/mstart68.py` start_piece :
  MODULE, DIFFLEVL, OBJECTS.VGA's sizes, pilot -1's bytes, the cockpits' blocks and windows, make_fly.state_of's bytes, the screens' font's widths, the flames' tables
  (flame_dir), each made for its place) ; then `ms_tables` : KINDS, SHIPS, CLASSES, OBJECTS, POINTS, flames_data from the fake far pointers and SETDIR ; the state at the loop's top, 0x7343 :
  FLIGHT runs no image before its first step) ; the seed : the 200 Hz clock's :
  `scripts/mstart68_test.sh [STAGE [SSM...]]` (~25 s : FLIGHT `-DMSTART_TEST -DMS_STAGE=n`, the 48 starts in one Hatari, the states against the model
  stopped at `mstart.stage(n)`, byte for byte ; 0 to 9, 99 the whole, 100 (default) with state_of and the tables against `build/campaign/ref`'s : 0 gap for all 48). The state's order : a field of `state68.MAP` in the
  68000's, any other the PC's (`PRW`, `PWW`... in mstart.i) ; a PC word or long across two fields : byte by byte (79AE, 088D, 44EB).
  FLIGHT.DAT's sets : `make_flight.recipe` (every set a flight may use, from the files) ; the flames' directory too (`mstart68.flame_entries` : every fighter's block 2, big ship's block 40, missile's block 2). `scripts/flight_one.sh SSM [VBL] [hatari options]` (`WINDOW=1` : in a window, to fly it) : one
  mission's FLIGHT alone -> `shots/flight_SSM.png`. FLIGHT alone (no CAMP) keeps the state's own gameflow words (zeros removed ship 468B : 072 died).
  **A bare Falcon** (`fl_bare`, fly.s : not a TT, not `machine_full`) : the flight 15 % slower (`RATE_SLACK`), the red flash as a frame (`fl_frame`, tiles.i), gauges drawn when changed (`SL_GAUGES`) ; `-DBARE=1 / 0` forces it (RENDT : 0), `-DFLASH_DEMO=n` : the flash every n steps (docs/decisions.md 2026-12-26).
  **The joypad** (`fl_pad`, `fl_pad_vbl`, fly.s : WC1's mapping into `loop_held`, sampled at each VBL) : `-DPAD_SIM=1` (with `-DPSIM_KEY`, `-DPSIM_T`) simulates it (docs/decisions.md 2026-12-26).
  **The flight's data** (make_fly.py) : a head ("WC2F", `P_VERSION`, flags : bit 0 the weapons screen's outline, bit 1 the target's shield arcs ; the pieces' offsets in `make_fly.PIECES`'s order), then the pieces ; the code reaches them through `pp_tab` (`fly.s pp_init` : `move.l pp_tab+P_FONT,a3`, `([pp_tab+P_PAL16],d0.w*2)`), never `payload` ; the instruments' image sets at fixed numbers (`make_fly.FIXED_SETS`), so every mission's `fly.i` is the same (make_missions checks it).
  **Tests** : `scripts/campaign.sh -t SCRIPT NAME [VBLS]` (events of `tools-py/wc/scripts/menus.txt`, `campaign2.txt`, `ends.txt`, `campaign_long.txt` (every scene played whole : the stack's depth, 2026-12-26 ; ~150000 VBLs) ; own drive ; `MISSIONS="010 011"`, `AUTO=n` flights ended after n steps, `CODE=B0` another
  end, `OPTS=-DNO_INTRO=1`), then `tools-py/wc/check_menus.py sheet FOLDER OUT.png` (pictures, variables) or `compare FOLDER N=ORIGINAL.png`. `callers.py ADR`, `scenedec.py` (a CSCP script decompiled) : reading helps.
  Scripts -2 to -5 of `test_scenevm.py`, `test_sceneeng.py`, `scene68_test.sh` : the first mission's end by that B0, from `END_AT` ticks (1400 : the end credits). **A pilot of Wing Commander I** ("[game text removed]", 0x36dad : the game, the path of its `SAVEGAME.WLD` / `CRUSADE.WLD`, its pilots, his first name ; names, rank 2, missions, kills) : `cm_transfer` ;
  `scripts/transfer_test.sh` (~1 min : a made-up WLD, `tools-py/wc/transfer.py`, the original in the bench and CAMP through `tools-py/wc/scripts/transfer.txt` : 8 pictures, the pilot kept ; `BENCH_ADD=FILE=DIR/NAME` : a file put on the bench's C:).
  **The player's death** (0x37fe0, after a flight ended by B0 = 4 : the pilot burning, 8 pictures of PILOTANM.VGA over the rear cockpit ; the view 5 chasing his
  ship as it ends, 60 images ; the screen faded out) : played by the flight itself before it ends (`src/death.i`, `de_death` ; the display in `fly.s` : `de_pilot`, `de_image`,
  `de_fade` ; data `P_PILOT`, `make_fly.pilot_data`) ; FLY alone : then the flight from its start. Model `death.py`, `test_death.py [N [SEED]]` (the original in the bench,
  ~20 s for 12), `ONLY="player death" scripts/loop68_test.sh` ; `MAIN_SRC=fly.s scripts/variant.sh DEATHD -DDEATH_DEMO=40` : the player dead at step 40, traced at `$3e0`
  (its pictures of the pilot : the original's to the pixel). A key : straight to the fade, as the original.
  **The player's names** (`cm_names`, 60h bytes as DS:4629, just in front of `cm_vars`) : put by `cm_flow` into 4629 and into the copies the scenes' texts read
  (9670, 9658, 9640 : codes 89h, 85h, 86h of 0x4c5b1 ; the dump holds "CALLSIGN" there) ; FSCENE takes them from in front of CAMP's variables, FLIGHT (`camp_start`)
  into the flight's 4629 and 4668 (the radio's $C, $N, $R).
  Special Operations 1 and 2 (docs/analysis.md "Special Operations 1" ; `BENCH_EXE=SO1.EXE` bench.py, `tools-py/wc/scripts/so1_mission1.txt` ;
  `tools-py/wc/somap.py func|data ADR` : WC2's addresses -> SO1's, `-2` SO2's ; `somap.py diff` : the functions whose code differs ; `CAMPAIGN=1` for make_scene.py -1, scene.sh, test_scenevm.py, scene68_test.sh,
  campaign.sh : SO1's introduction and menus in CAMP, `-DCM_CAMPAIGN=1`, SO1's texts `CAMPAIGN=1 make_cmtext.py` -> cmtext1.i, `DATA\TEXTS1.DAT` ;
  its transfer of a WC2 pilot : `scripts/so1_transfer_test.sh`, `tools-py/wc/so1_transfer.py` ; `DECOMP_EXE=orig/gog/SO1.EXE decomp.py ADR` ; `somap.py show ADR` : the code's
  changes of a function, constants and variables included ; `BENCH_EXE=SO1.EXE test_flight.py` : the WC2 models against SO1.EXE, the data in WC2's layout : `somap.to_wc2` ; the same for test_loop, test_weapons,
  test_ai, test_eject, test_lock, test_views, test_instruments, test_mission, test_jumps : docs/analysis.md "The flight's tests on SO1.EXE" ; SO1's real changes in the models
  behind `flight.CAMPAIGN == 1`, in the 68030 behind `w_campaign` = 1 (weapons.i ; its start `-DFL_CAMPAIGN=n` ; `CAMPAIGN=1 scripts/loop68_test.sh`) ; a word holding a DGROUP offset : `somap.POINTERS` / `FAR` ; an offset given as an argument : `test_flight.WORK` ; writing a state :
  `Original.put`, a variable's address : `Original.dsa` ; SO1's start states : `build/data/so1` (data of the copy) ; SO1's missions in the campaign : `BENCH_EXE=SO1.EXE mstart.py capture`, `test_mstart.py`, `scripts/mstart68_test.sh 99`, FLIGHT.DAT's BASE1 / START1, PCSHIP.V15, the campaign in the mission word's top bits (docs/analysis.md "SO1's flights in the campaign") ; `TRACE_BLOCKS=1` : a call that does not return).
  **Special Operations 2** : the same with `BENCH_EXE=SO2.EXE`, `CAMPAIGN=2` (`-DCM_CAMPAIGN=2`, `-DFL_CAMPAIGN=2`, `w_campaign` = 2 ; SO1's rules too : models
  `flight.CAMPAIGN >= 1`, SO2's own `== 2`), its states `build/data/so2`, missions `build/campaign/data/so2`, FLIGHT.DAT's BASE2, START2, SO2VIEWS, PCSHIP.V41
  (CPIT41.DAT), `scripts/so_menus_test.sh` ; docs/analysis.md "Special Operations 2".
- **The installer** (`src/install.i`, docs/decisions.md 2026-12-23 : the player's copy converted on the Falcon, as WC1's `convert.i`) : CAMP.PRG's first start
  (`src/campinst.i`, falcon.i's pre_video, TOS text) makes what is missing from WC2.EXE, SO1.EXE, SO2.EXE and GAMEDAT\ next to it : `DATA\TEXTS.DAT`, `DATA\MUSIC.DAT`
  (`make_music.py`'s music.bin ; `in_load`, `in_block` : a file read whole, its blocks, LZW by gamedat.i's gd_lzw) ; CAMP, FLIGHT and FSCENE
  read it (`snd_music_load`, `MUSIC_FILE` ; the tests' programs keep music.bin in them). `scripts/install_test.sh` (INSTT.PRG, `src/inst_t.s`,
  its drive `build/install/hd` : the copy's files : each DATA file against Python's, byte for byte ; ~10 s) ; `INSTALL=1 scripts/campaign.sh -t ...` :
  CAMP's own first start (FLIGHT.DAT and the CPITs removed too, made by CAMP ; then compare with build/campaign/hd/DATA's). **`DATA\FLIGHT.DAT` and `DATA\CPITnn.DAT`
  are made by the 68030** (`in_flight`, make_flight.main's order ; ~1 min at 16 MHz under Hatari, its disk instant) : streamed (`in_create`, `in_piece`,
  `in_put`, Fseek for COCKPITS and the head at the end), pieces `in_pal16`, `in_trig`, `in_font`, `in_radio`, `in_navmap` (`in_picture`), `in_mission`,
  `in_base`, `in_start` (`in_cpits`, `in_flames`, `it_nopilot`, `it_patch`), the image sets (`in_recipe`, `in_set`, `in_image`), the cockpits
  (`in_cpits_all`, `in_cpit` : `in_decode`, `in_tiles`, `in_wruns`, `in_view`, `in_pilot`) ; `in_place` = make_fly.record68 (`in_convert_r`, through
  `build/data/insttab.i` : `make_insttab.py`, our tables : state68's map, the views' axes, no_pilot, flight_patch, PIECES's numbers).
  install_test.sh : FLIGHT.DAT piece by piece (`tools-py/wc/cmp_flight.py`) and the CPITs against make_missions.py's, the pieces alone
  (`make_flight.py pieces` : NAME.BIN, SETS.BIN). FLIGHT.DAT no longer depends on the missions (recipe ; `make_flight.recipe`, 164 sets).
  **`DATA\SCENE.IN(R)` and `DATA\FLYSCENE.IN(R)`** (the PC's memory at a scene's start, make_scene.py -1 and 100 ; read by SCENE, CAMP, FSCENE from `DATA\`),
  **`DATA\SCENE1.IN(R)`, `SCENE2.IN(R)`** (make_scene.py -1 with CAMPAIGN=1, 2 : SO1.PRG's, SO2.PRG's ; `in_scenes` by four, `in_scg`), **`DATA\TEXTS1.DAT`,
  `TEXTS2.DAT`** (`in_texts1`, `in_texts2` : SO1.EXE's, SO2.EXE's range)
  : made by the 68030 too (`in_scenes`, after FLIGHT.DAT ; `in_reloc` : WC2.EXE's image relocated at the bench's segment 830h) from recipes :
  `tools-py/wc/scene_recipe.py IN OUT.json` (the dump covered by pieces of WC2.EXE's image, WC2.EXE, SO1/SO2.EXE, GAMEDAT's files and blocks, 12 bytes
  at least, small fixups allowed ; the rest literal : the bench's pointers and counters, 0 window of the original ; `apply` rebuilds it, checked)
  -> `build/scene/recipe/*.json` -> `tools-py/wc/make_scenerec.py` -> `build/data/scenerec.i` (8 dumps : ~183 KB literal, 10811 pieces).
  Made again when make_scene.py's dumps change (~3 min). install_test.sh and `INSTALL=1 campaign.sh -t` : the four identical to make_scene.py's.
  **CAMP's texts of the menus** : WC2.EXE's range 0x23310-0x23810 copied by the installer into `DATA\TEXTS.DAT` (`in_texts`, first), read by CAMP into `cm_texts`
  at its start (`cm_texts_load`, campinst.i) ; each `t_` label is `cm_texts` + its offset (`build/data/cmtext.i` : `tools-py/wc/make_cmtext.py`, offsets and lengths
  only, checked against the copy ; `make_cmtext.py dat OUT` : the file for the drives without the installer). Nothing is made by Python any more.
  `audit_release.py --window 12` on CAMP.PRG : only the GAMEDAT file names the installer opens and a few common phrases of our own messages.
  **The copy's recognition** (`in_check`, first, before anything is made) : `it_sizes` (GAMEDAT's other files : their size by Fsfirst ; LOGFILE.TXT, MEM.$$$,
  README.DOC left out : `make_insttab.SKIP`) then `it_crc` (the files the installer reads, `data/install_reads.txt` : Hatari `--trace gemdos` of INSTT, existing
  files only ; size and CRC32, 14.6 MB read : 9 s at 16 MHz under Hatari, printed by INSTT) ; a message names the file missing or not the GOG copy's,
  then a key and the desktop. Checked : a byte changed in FONTS.FNT, CLOSEUP.V00 removed. A new file read by the installer : trace again, that list.
  **On a real FAT16 image** (`scripts/install_fat.sh`, ~7 min : `hdiutil` FAT16 128 MB, the copy and INSTT.PRG in `AUTO\`, EmuTOS on IDE, `--gemdos-drive skip` ;
  run install_test.sh once first : its references ; `FAT_EXTRA="--trace gemdos"` : the calls in build/install_fat/log) : DATA\'s 19 files identical. INSTT prints
  each phase's time (1/200 s). **On FAT every call and every byte read costs** (TOS reads the directory again for each name, EmuTOS's IDE copies by CPU) :
  `in_dir` (GAMEDAT\'s directory read once : `in_exists`, `in_size`, `in_open` answer from it), `in_open` (8 files kept open, `in_closeall` at the end),
  `in_get` and `in_head` (a file's table and the block asked only), `in_blen` (COMMUNIC.Snn's lengths from the table), in_put's 64 KB buffer (`in_flush`
  before each Fseek), `in_scenes` (the four dumps built together : each source read once ; small reads per piece were slower). Emulated time at 16 MHz,
  CAMP's phases (check, music, flights, scenes) : 376 s -> 113 s (2026-12-24 ; INSTT whole 554 -> 145 s). Tried, no gain : a memory cache of whole files.
  **TOS's traps may change d0-d2/a0-a2** : EmuTOS does, Hatari's GEMDOS drive does not (install_test.sh can't see it ; install_fat.sh does).
- **The opening** (0x469e0 : the orchestra, ORIGIN FX, its fireworks ; MUSIC.R00 block 19 whatever the card) : `src/opening.i` (the PC's memory as the scenes', the drivers' entries ; `DED6` now in `t_table`), run by CAMP before
  its first title (not with `CM_TEST` ; `-DNO_OPENING`) ; then the title's animation (`cm_title_anim` : WC2LOGO.VGA's frames, its effects ; the circle of 0x47750 mode 0 drawn by us, not the original's steps).
  A key : both skipped. `tools-py/wc/opening.py trace` (the original : a crc32 of each picture, A530 at each of its reads) ; `scripts/opening_test.sh` (OPENT.PRG, `-DOPEN_TEST`, ~25 s : 313 pictures against the
  original's ; `OPTS=-DOPEN_SAVE=n` : picture n into OPENT.WIN, `opening.py png` ; `opening.py pictures FOLDER N...` : the original's, slow ; `LOOK=vbl` : a picture and $3e0).
- `images.py FILE [sheet.png]`, `container.py [-x FOLDER] FILE...`, `overlays.py WC2.EXE [calls ADR]`.

## Tools
- Assembler: vasm (Motorola syntax, `tools/bin/vasmm68k_mot`), direct TOS output (`-Ftos`).
- DSP56001: a56 (`tools/bin/a56`), through `tools-py/dsp.py`. a56: no local labels, `movec`
  for the `m` registers, an address register is usable one instruction after it is loaded
  (pipeline).
- Emulator: `/Applications/Hatari.app` (v2.6.1). Options in `scripts/hatari-common.sh`:
  Falcon 16 MHz, 14 MB, RGB PAL 50 Hz, EmuTOS 1.4 FR. `MONITOR=vga`, `MACHINE=tt`,
  `CPULEVEL=6 CPUCLOCK=32` (68060), `MEMSIZE=4`, `HATARI_EXTRA="--addr24 off --ttram 64"`.
- Python: `tools/venv/bin/python` (capstone, pillow, numpy). Tools in `tools-py/`.
- Original: `orig/gog` (the `game` folder of the GOG copy), run whole in Unicorn by `tools-py/wc/bench.py` (below) ; GOG's DOSBox (emulator, archive, where the original game is).
- Analysis of the original: `docs/analysis.md` (to keep up to date).

## Layout
- `src/`: 68030 assembler sources (`falcon.i`, `ikbd.i`, `lzb.i`: base of the kit)
- `scripts/`: build, run, captures, measures
- `tools-py/`, `tools-c/`: analysis, conversion and compression tools
- `docs/`: analysis of the original, decisions, measures, tests on real hardware
- `orig/`, `assets/extracted/`, `assets/etat/`, `emu/amiga/`: data of the original game, saved
  states, ROM - **gitignored, never commit**

## Architecture decisions (to follow)
1. **Flight logic at a fixed 15 steps/s**, the original's (4 ticks of 60 Hz per step, `docs/analysis.md`), independent of
   the display ; the values per step of the original kept as they are.
2. **Rendering separate from the logic**, organised by layer: the logic produces a state, the
   rendering draws it. Going from 25 to 50 fps must remain work on the rendering only.
3. **Engine**: 16-bit true colour on the Falcon, 8 bits on the TT, as Wing Commander 030 (provisional ; first measure : `docs/decisions.md` 2026-12-16).
4. **Roadmap**: first a version faithful to the original (14 MB, few compromises), "Quality"
   reference rendering identical to the pixel; then 4 MB variant, 50 fps, TT, CT60. Do not close
   these doors (data that can be precomputed at loading time, rendering by layer).
5. **Method of Wing Commander 030** (`~/Projets/wingcommander-falcon`, its CLAUDE.md and docs/) : the original in the bench ->
   a Python model with 0 difference -> the 68030 with 0 difference. Start from WC1's model of the matching function
   (`data/match_wc1_wc2.txt`), never assume it is the same : compare both listings, then check against the bench.

## VGA monitor, TT030, CT60
Common base (`falcon.i`, see the kit): the game is written for RGB/TV PAL 50 Hz, converted at
startup for VGA (`screen_mode`, `vga_margin`, `clock50` on `$4ba`/4, `vsync` skips one VBL in
6). Desktop in NTSC (real Falcon, original TOS 4.04): `VsetScreen(.., 3, mode)` keeps the PAL bit
of the desktop (60 Hz: logic and music 20 % too fast); `set_pal_mode` (falcon.i: VsetMode after
each VsetScreen that changes the mode) brings 50 Hz back. Safety net: `measure_vbl` (at startup)
counts 25 VBLs on Timer C and sets `vbl_60` as in VGA (`vbl_measured`; `-DVBL_60`,
`-DNO_VBL_MEASURE`, `-DTEST_VBL_MEASURE`: result at `$3e0`, `scripts/memtrace.sh`: 100 in RGB,
~84 in VGA). TT: same executable (cookie `_MCH`, `machine_tt`), drawn in 320x200 and copied in
TT low (`tt_show`), palette through `palette_addr` (never `$ff9800` directly).
**WC2 on the TT** (docs/decisions.md 2026-12-24) : CAMP / SCENE / FSCENE as they are (`pl_show_tt` : C2P of the changed groups, `c2p_kalms.i`) ;
no DSP : the DMA sound (`snd_dma_send`, 12 517 Hz ring in ST-RAM) : the AdLib's writes to the OPL2 on the 68030 (`src/opl68.i` = `opl2.Tt`
to the bit : `scripts/opl68_test.sh`, `scripts/opl68_live.sh` ; tables `make_opl68.py`) mixed with the voices (sound's choice 1 none, 2 the AdLib
on the 68030, 3 MT-32 ; `SAY_VBL=2500 MACHINE=tt scripts/say_test.sh`) ; all programs assembled with `-tos-flags=7` (TT-RAM). The flight : `FLIGHT8.PRG`
(fly.s `-DSCREEN8`, `src/tt8.i`, `src/px.i` : PX bytes a pixel), run by CAMP on a TT (make_missions.py builds both) ; tests `FLY8`, `FIGHT8`,
`FIGHT8B` (times), `RENDT8` / `RENDTL8` / `RENDTJ8` (`RENDT8=1 scripts/render_test.sh ...`, run as a TT : same pixels as RENDT). The 16-bit FLIGHT on a TT
falls back to `tt565.i` (an RGB565 -> index table, slow). **Any change to the flight's drawing : keep both PX paths, then check the 16-bit
programs' md5 and RENDT8.** TT tests : `MACHINE=tt` for shot.sh, bench.sh, campaign.sh.
**Palette writes on the Falcon**: never write `palette_addr` directly with a `move.l/dbra` loop
and never call VsetRGB (XBIOS 93): at 16 MHz the TOS's own copy takes ~480 us, long enough for
the beam to reach the visible area. Use a staging buffer (`pal_buf`) and a $70 hook (`pal_vbl70`)
with fast `movem` (~212 us); the game calls `pal_set` / `pal_black` and the hook applies it at
the start of the next VBL, before the TOS handler. See `modules/palette-vbl/palette-vbl.md` for
the reference code, the API and the traps. The TT is not affected (`tt_vbl`).
**Each change of video mode, screen or palette**: apply the 12 palette safety rules
(`modules/palette-safety/palette-safety.md`): palette black before anything slow or visible, screen cleared
before palette arrives, VsetScreen without the mode (VsetMode separately), hold black 3-4 VBLs after VsetMode,
palette + screen switch atomically in the same VBL, long-word writes only, true-colour border set, VGA margins
cleared, desktop palette from falcon.i. Verify by registers at each VBL around the change in Hatari's debugger
(`$ff8200` address, `$ff8266` SPSHIFT, `$ff9800` palette), not by screenshots; in the four configurations;
then on real hardware. FRAMEWORK.md section 12 (owner's rule, 2026-12-02).
**Desktop palette at the exit**: saved by `falcon.i` before any video change, given back last
(`desk_pal_restore`); the game neither saves nor restores it (a palette read in `main` is the
game's mode's: in true colour, colour 0 is the border). Check by the palette registers before
the launch and after the exit (FRAMEWORK.md section 12). CT60:
`flush_caches`, `cpusha dc` before each screen change, no instruction missing from the 68060
(64-bit `mulu.l`, `movep`...). Never give the Videl the address of a buffer in fast RAM
(`fast_to_st`).

## Limits of Hatari (Falcon) to know
Videl rendered in one block per frame: no raster effect (palette or address changed during the
frame has no effect), `$ff820e` ignored, `VWRAP` taken as the displayed width, no bus stealing
by the video (optimistic measures), speed of a 68060 not representative, joypad not simulated
(port A). The engine renders each frame in software; the rest is checked on real hardware
(`RASTEST.PRG`, `BANCMEM.PRG`, `docs/hardware-tests.md`).

## Falcon conventions
- Visible window: 320x200 (`WIN_X0`, `WIN_W`, `WIN_H` of `falcon.i`); all drawing is clipped
  to the window.
- 8-bit 320x200 video: interleaved planes (8 words per group of 16 px, 320 bytes per line),
  VsetMode mode `$23` (BPS8|PAL), palette saved/restored. Screens in ST-RAM (Mxalloc mode 0),
  aligned on 256; data in any memory (mode 3).
- Each program does `include "falcon.i"` and defines `main` (a6 = screen, supervisor).
- Keyboard and joystick: `src/ikbd.i` (ACIA interrupt): `joy1`, `keys`, `joy_all`. The TOS path
  (`Kbdvbase`/`joyvec`) received nothing in Hatari + EmuTOS. `ikbd_resync` after `install_ikbd` and
  on entering each menu (a lost joystick event leaves a direction held).
- Constants shared by Python and the assembler: generated in `build/data/*.i`, never copied.
- numpy data for the Falcon: always `.astype(">u2")` (a scalar or an `np.concatenate` goes back
  to little-endian).
- Data by table (compressed `.DAT`, `lzb.i`), read during the loading screens like the
  original; the code reaches it through pointers.
- vasm: **do not use `elseif`** (always taken as true); an expression of several symbols defined
  further down may be computed wrongly (check in a `-L` listing); avoid labels that are
  directives (`image`, `text`...); check that a variant differs (`md5` of the .PRG).
- Video address: write `$ff8201`, `$ff8203`, then `$ff820d` (otherwise the low byte is reset
  to 0).
- MFP under TOS: software end of interrupt (`bclr #n,$fffffa0f/11`).
- Code comments in English, plain ASCII (tool compatibility).
