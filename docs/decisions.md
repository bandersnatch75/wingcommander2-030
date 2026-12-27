# Decision log

Each structuring decision, dated, with its reasons and the measures that motivated it (and the
abandoned attempts: they avoid walking the same path again). The most important ones are
repeated in `CLAUDE.md` (Architecture decisions).

## 2026-12-16 : creation, the method of Wing Commander 030 reused
- Context : asked by the owner : apply what was learnt on Wing Commander to WC2 ; GOG copy, bring your own game, Falcon and TT.
- Measured : `docs/analysis.md`, "Against Wing Commander".
- Decision : a separate project (kit + WC1's analysis tools and scaler), not a mode of WC1's program : same engine, but the data
  segment, the overlays and all that is not flight differ. WC1's Python models are adapted function by function and checked
  against WC2.EXE in the bench (0 difference), then WC1's 68030 likewise.
- Steps : 25 -> **15 steps/s**, the original's own limit : 66.7 ms per step (WC1 : 40).

## 2026-12-16 : prototype of the flight engine on WC2's data
- `PROT16R.PRG` : WC1's prototype, the Ferret's cockpit, 6 fighters turned and scaled, 100 stars ; `scripts/bench.sh PROT16RB.PRG
  6000`, Hatari, Falcon 16 MHz, 16-bit, ms per frame : clearing 11.6, ships 12.8, cockpit 7.7, **whole 32.4 ; worst step 39.2**.
- Not in it : the logic, the AI, the instruments, big ships. The half of the budget left is for them.
- Still to do before the engine is decided : the same on the TT (8 bits), and Hatari flatters (no bus stealing by the Videl) :
  a measure on the real Falcon.
- Open : memory. 25.8 MB of data, 8 MB of which speech : read from the disk scene by scene, never all in memory.

## 2026-12-16 : flight model
- WC1's primitives kept as they are (same code and tables) ; the functions of the objects rewritten from WC2.EXE : records, difficulty, aces and
  moved objects differ. The model works on an image of the data segment : the test compares all of it, not chosen fields.
- Time, Hatari, Falcon 16 MHz (`VOLT.PRG`) : 10 ships turning on their three axes, driven, with the AI's servo, + 60 objects moving :
  **14.1 ms per step** (of 66.7) ; 20.6 with the paths of the 68060, still on the 68030. Artificial worst case. Hatari flatters.

## 2026-12-16 : flight loop, first free flight (`FLY.PRG`)
- Same method : model (0 gap with WC2.EXE, 800 steps alone), 68030 (0 gap, whole state, both paths), then the pixels of the windows
  against the original's screen (0 gap when each step is drawn ; images with an engine flame : see 2026-12-17).
- The projection and the scenery are computed **once per logic step**, not per image drawn : they draw random numbers and the
  original does one image per step ; the flight stays the same whatever the speed of the machine. Going above 15 images/s would mean
  interpolating between two steps in the rendering, without touching the logic.
- Time, Hatari, Falcon 16 MHz (`scripts/bench.sh FLYB.PRG`), ms, start of the mission, no AI : logic 2.3, projection and scenery 4.7,
  drawing 22.3 : **29 of the 66.7 of a step ; 15.0 images/s** in RGB and VGA. To measure on the real Falcon (Hatari flatters).
- Falcon only for now (true colour) : refused on the TT by a message.
- The data (`build/data/fly.bin` : state of the start of the mission, images) come from the copy run in the bench : a development
  step, never distributed ; the missions will have to be read from the player's files.

## 2026-12-16 : instruments of the cockpit
- Same method. Model : 0 word and 0 pixel of gap with WC2.EXE (random damage, an enemy ; 900 steps per run). 68030 : 0 gap (whole state, both
  paths, 500 steps alone) ; **the whole front view, cockpit included, identical to the original's screen** (up to 298 images per run).
- All the instruments are drawn **in each image, from the state**, not at their changes as the original does : nothing to remember per
  screen, right with two screens. Kept as pixels : only the fixed part of the screen (74 x 63), drawn again when it changes.
- Different on purpose : the target screen is always up to date (the original : up to 8 images late) ; N, T, L work while the stick is held
  on the keyboard ; the second N goes to the next point (the original opens its map : not there yet) ; a target too far for the radar
  is not drawn at the edge of the screen.
- Time, Hatari, Falcon 16 MHz, ms : logic 2.8, projection and scenery 4.9, instruments 1.1 + about 6 of drawing (22.3 -> 28.2) :
  **37 of the 66.7 of a step ; 15 images/s** in RGB and VGA.
- Left for later, with what they need : missile lock light, lead sight (weapons), radio screen, messages, damaged instruments.

## 2026-12-17 : engine flames
- Same method : model 0 gap with WC2.EXE (random states ; 300 images per run with all the ships there), 68030 0 gap (both paths), and **the
  whole picture compared in every image** : 0 pixel of gap in five runs where each step was drawn (300 to 600 images, up to 407 flames).
- The tables of the flames are data of the program (`P_FLAMES`, a table per class), not far pointers in the state.
- Time, Hatari, Falcon 16 MHz : drawing 28.2 ms at the start of the mission ; 36.8 with a ship filling a quarter of the window, its two
  flames 1.1 of it : about 46 of the 66.7 of a step, still 15 images/s.
- Left for later : smoke of the damaged ships, with the weapons (done, below).

## 2026-12-17 : weapons, collisions, damage, explosions (`src/weapons.i`)
- Same method. Model : 0 gap with WC2.EXE (~5 700 calls on random battles, fights of 800 steps alone). 68030 : 0 gap with the model, whole
  state : fights of 900 steps (68030 paths : six, 68060 paths : one), random battles.
- Pixels of a fight against the original's screen (`render_test.sh ... 3`) : the only gaps are 1 to 4 pixels in a few turned ships when one
  step in 2 to 4 is drawn (the driver's flag), and 16 pixels of the radar in the one image where the test moves the ships.
- The flash is **not a palette change** : only the empty space changes in the original ; in true colour it is the colour the view is filled
  with. Same for the six lights of the radar : their pixels are drawn (`P_HITS`). No palette write during the flight.
- Image sets by class (`P_KINDS`), no longer by object : objects change class during a fight.
- As with EMS : the player sees all the debris. The bench has none : those images are declared by hand in `make_fly.py` (`LARGE`, `SAME`) and
  are the part not compared with the original's screen.
- Stack of 32 KB (chains of explosions, 24 deep at most here ; the original may loop for ever).
- The player's death : 3 s still, then the flight from its start (state copied at startup), until the scenes are there.
- `FIGHT.PRG` : a fight made up (three enemies flying straight on, missiles), since the first flight has no enemy and no AI exists yet.
- Time, Hatari, Falcon 16 MHz, ms per step (`FIGHTB.PRG`, the player shooting all the time) : logic 5.2, projection and scenery 8.4, instruments
  0.5, drawing 38.6 : **53 of 66.7, 15 images/s** in RGB, VGA and at 32 MHz with fast RAM. An average : the image of a large explosion
  costs more. Start of the mission : 39. To measure on the real Falcon (Hatari flatters).
- Left for later, with what they need : AI and turrets, missile lock (`46CF`, `74A`) and its warning light, sounds (`w_sound`, empty), radio.

## 2026-12-17 : AI of the ships (`src/ai.i`)
- Same method : model in Python (`ai.py`, 0 gap against WC2.EXE on 87 functions and in the real first fight), then the 68030 written by hand from
  it, function by function (0 gap against the model, paths of the 68030 and of the 68060).
- What the original reads outside its tables (target -1...) is kept : same battles as the original, to the bit.
- `FIGHT.PRG` starts now at the **first real fight of the campaign** (`start_state.py fight` : the player and his wingman moved to the first
  navigation point, three Sartha just there) ; the fight made up before it is gone. Its data : `flyf.bin`.
- The map of words (`state68.py`) is checked by recording every address the model touches in random battles : a missing one would be wrong in silence.
- Time, Hatari, Falcon 16 MHz, ms per step (`FIGHTB.PRG`, the player shooting all the time) : logic with the AI 10.9, projection and scenery 8.3,
  instruments 0.9, drawing 32.4 : **53 of 66.7** on average ; 15 images/s at every moment measured, in RGB, VGA and at 32 MHz with fast RAM.
  To measure on the real Falcon (Hatari flatters).
- Played by the owner in Hatari on 2026-12-17 (`FIGHT.PRG`) : the fight "felt right". Not yet on the real Falcon.

## 2026-12-17 : missile lock, lead sight, weapons screen (`src/lock.i`)
- Same method : `lock.py` against WC2.EXE (0 gap), `src/lock.i` against it (0 gap, 68030 and 68060), then the pixels.
- The first missions' ship (Ferret) has no guided missile, no lead sight, no weapons screen : there only the LOCK light is new. The lock is seen in **a
  ship of the fifth series** : `start_state.py lock` (the original started by `Origin s5 m1`, the player and his wingman moved near four Drakhri) ->
  `flyl.bin` -> `LOCK.PRG`. The ships left behind are taken out first, else their class, given to the enemies, stops the original.
- The cockpit is no longer the Ferret's only : file and windows from `start_state.STATES`, places of the screens from the state ; both screens kept as pixels.
- Messages of the lock left for the radio's stage : same system as the damage's and the radio's.
- Time, Hatari, Falcon 16 MHz, ms per step (`LOCKB.PRG`, shooting all the time) : logic 14.3, projection and scenery 9.0, instruments 0.9, drawing 39.1 :
  **63 of 66.7** : 14.2 to 14.6 images/s at 16 MHz RGB, 15.0 in VGA and at 32 MHz with fast RAM. No margin left at 16 MHz in that fight : drawing to profile (the two
  screens copied at each image, 20 KB, are the first thing to look at). `FIGHTB.PRG` : 54 ms, 15 images/s.
- Not tried on the real Falcon.

## 2026-12-17 : drawing made faster : only what has changed (`src/tiles.i`)
- Profile of the missile fight (39.1 ms of drawing) : clearing all the windows 10.9, all the cockpit over them 9.2, the two screens 4.8.
- Each of the two screens has its record : a map of tiles of 16 x 8 where something was drawn, what its instruments show. Cleared : the tiles drawn the last
  time ; the cockpit again : the tiles drawn now. The screens : the rows touched and the line of the number ; radar, lights : what was lit or dotted.
  Scenery (dust, stars, its own size) : without the scaler. Tiles rather than WC1's rectangles : about thirty objects per image, no merging, nothing done twice.
- Another colour of the empty space (hits, explosions) : all the windows, by runs (the cockpit's pixels are no longer cleared first).
- Time, Hatari, Falcon 16 MHz, drawing in ms per image, before -> after : `FLYB` 27.9 -> 8.1 ; `FIGHTB` 32.5 -> 14.1 ; `LOCKB` 39.1 -> **18.3** (whole step :
  63 -> **42 of 66.7**) ; with another sky colour at every image, the worst : 23.2. `FIGHT`, `LOCK` : 15 images/s in RGB, VGA, 16 and 32 MHz. Not yet on the
  real Falcon.
- Check : 1 020 states (`RENDT`, `RENDTL`, now on the two screens in turn ; 556 of them consecutive images) : the same pixels as the version that drew everything, to the bit.
- Found on the way, older : in `PCSHIP.V03` light 1 out is picture 27 of a set of 27 (0 to 26) : read outside the data ; nothing is drawn now, as in the original.
- Next costs in that fight : scaler at 0 degree 6, logic 14, projection 9.

## 2026-12-17 : sound : the AdLib's music and sound effects, played by the DSP
- WC1's player taken as a model, then checked against WC2's : the sequencer and the AdLib driver (`music.i`, `adlib.i`), the OPL2 made by the DSP
  (`opl.a56`, unchanged : 24 585 Hz). The AdLib, not the Roland : the Falcon's own sound, nothing to plug in. The Roland remains possible (MIDI port, WC1's path).
- The player has its own block (`snd_dgroup`, the original's offsets A52C-DEC0) : the flight's state is copied whole at a restart, the sound must not be ;
  its handles are offsets in that block. Its bytes A70C-A800 at the start : from WC2.EXE (`music.bin`, last part). `snd_forget` at each (re)start : effects
  stopped, the game's handles cleared.
- Timer A at 59.94 Hz (the driver's tick, the sequencer, the writes to the DSP) ; the game's calls hold it off (its interrupt masked, not the IPL).
- Time, Hatari, 16 MHz, `FIGHT` : ~5 ms per image (66.7) ; still 15 images/s in RGB, VGA, 16 and 32 MHz with fast RAM. DSP : 25 % on average, the worst
  2 s 70 % (Hatari's DSP ; WC1 : about twice on the real one, estimated). Real-time in Hatari (`scripts/opl_realtime.sh`) : no gap, margin 64 of 127 words.
- Found on the way : the model of 0x151f1 searched for ever a piece the game asks for with a null pointer (no expanded memory) ; the check of the
  68030 did not mirror the effects' records ; the LOCK light read a table without end with a distance of -32768 (random states only) ; the test of 0x8224 entered it with a wrong code
  segment (its jump table) : fixed, then checked.
- Not tried on the real Falcon.

## 2026-12-18 : radio and messages (`src/radio.i`, `src/radio_draw.i`)
- The target : the GOG copy as it runs (with expanded memory) : the talking pilot's **face** in the centre screen and his **speech**, the text on the
  message line when there is no speech for it. `-DNO_SOUND` : texts (the original without EMS). Model `radio.py`, checked against WC2.EXE run with EMS
  (`BENCH_EMS=1`) and without.
- Data from the player's copy (`make_fly.py`, piece RADIO) : the texts of every pilot, the speech of the pilots of the mission's ships and records only
  (~1 MB, `COMMUNIC.Snn`), the faces (`VDU.V00` block = pilot) and the static. Another mission : its own pieces, read with it.
- Speech : the bytes sent by Timer A to the DSP with the AdLib's writes (word `$800000 | byte`), its own ring of 1 024 words (X:$1400), mixed with
  the OPL2 at 24 585 Hz, read at 10 753 Hz (a 23-bit fraction). 360 samples ahead of the time. `738` cleared at the end, as the Sound Blaster's IRQ.
- The message line : drawn on the view after the scenery, before the cockpit, kept in the windows' tiles (`tl_mark`) ; erased by them. The holes
  of colour 248 the original leaves under a text of several lines (above) : not reproduced. The front view only (the others : not drawn, as the original).
- The brackets around the ship that talks : the target's box code made a routine (`sight_box`), called for both ; the ship taken with the target
  before `instr_logic` (`sight_target`), as the original draws the sight before the radio's queue.
- The face : drawn at each image while shown (the windows' tiles cover the screen's top lines) ; a clear and up to two pictures : ~0.3 ms.
- Time, Hatari, 16 MHz : the radio's logic and line 0.06 ms per image, the face 0.07 on average (`LOCK`, profile). `FIGHTB` 12.2 logic, 15.9 drawing ;
  `LOCKB` 19.8 + 10.0 + 1.4 + 20.8 = 52 of 66.7 : the fights are not the same as before (the radio draws random numbers : taunts).
- DSP : the OPL2 unchanged (`opl_test.sh` : 0 different) ; real time (`opl_realtime.sh`, 2 000 VBL) : no gap, the ring's emptiest 91 of 127 words
  (64 before : the mixing costs at each sample).
- `FIGHT` 15.0 images/s, `LOCK` 15.2 (Hatari, 16 MHz).
- Not tried on the real Falcon.

## 2026-12-18 : messages of the screens : damage and warnings (`src/radio.i`, `src/radio_draw.i`)
- The original's fields as they are (`B200`, `B20F` : position, colour, blinks), the same routines (0x9c15, 0x90f7, 0x91c4, 0x92af) ; their callers in
  `weapons.i` ("%s HIT", "Weapon destroyed", "Fuel tanks hit", "%s FIXD", "Need Lock"). The 60 Hz clock `D130` kept in the state, 4 a step, for the blinks.
- Drawn over the kept screen (`in_text` with black behind the characters : `in_opaque`), that screen marked to be copied again (as the missile that leaves) :
  each image while a message shows, the screen copied whole and the text drawn ; once it is gone, the screen as before.
- Time, Hatari, 16 MHz : nothing without a message (`LOCKB` 19.5 + 10.0 + 1.5 + 19.3) ; with one on each screen for ever (`-DBENCH_FIELD`, `fly.s`) :
  drawing 21.8 ms per image (+2.5). A message lasts 1 to 5 s.
- `FIGHTB` 12.0 + 8.4 + 1.1 + 15.3.
- Not tried on the real Falcon (nothing new for the hardware).

## 2026-12-18 : a fighter's pictures and flames found by its file, not its class
- A new wave loads its fighter into a class (0x312fd : record, images, target picture, flames from `SHIP.Vnn`) : the data the program carries per
  class was the first wave's. Now per file for the fighters (record + 16h), in the model and the 68030 ; the other classes as before.
- Carried : the flames of the 13 fighters (17.5 KB) ; the images and target pictures of the state's fighters and of `make_fly.WAVES` (lock : the
  Jalkehi, 76 KB). The missions will say which fighters a mission needs, and read the record when a wave arrives.
- Time unchanged (`LOCKB` 19.8 + 10.0 + 1.3 + 19.5).


## 2026-12-18 : missions : sectors, waves, the pilots' ships (`src/mission.i`)
- The whole of a mission's flight is now the original's : the sector the player is in (every 32 steps), entering one (its ships, its classes,
  its events), the next wave when the last enemy fighter dies, the AI records (`INTEL.nnn`, `INTELSHP.nnn`, `ALTINT.nnn`). Model `mission.py`,
  0 gap against WC2.EXE (`test_mission.py`, journeys in the original's own flight included) ; 68030 `src/mission.i`, 0 gap against the model.
- The files a mission reads are carried, converted for the 68030 (`make_fly.mission_data`, `P_MISSION`, 11 KB) : the class records of the
  fighters (block 3) and big ships (block 26h), the AI records ; the images of every ship that the mission's sectors name
  (`make_fly.mission_files`, by file, big ships too ; `make_fly.WAVES` is gone).
- The far pointers the original allocates (images, flames, pictures of a class) : fake ones, the same bytes in the model and the 68030
  (`mission.fake`) ; the program finds the images by file, not by these.
- Kept as the original : the register of the caller passed on by 0x327fd for an area (an object placed at random), the stale register of
  0x31da8 (taken as 0 : never met).
- Left out for now : the objects of the areas of asteroids and mines (0x43a8b : the asteroids of mission 1's second navigation point), the
  scripts of the events but the end of the flight (talks).
- Checks : render `STATE=lock 600 3 2 3` 78 pixels as before, start 1 ; `loop68_test.sh` 0 (start), `FROM=lock` : 1 case of "objects" in 1370
  (an asteroid's bounce) that also differs with the missions off : an older read outside a table (found the same day : below, areas). Times `LOCKB` 17.4 + 10.3 + 1.3 + 20.8.

## 2026-12-18 : areas of asteroids and mines (`src/fields.i`)
- WC1's model (`asteroids.py`) checked function by function against WC2's overlay 0x42f60 : `fields.py`, 0 gap against WC2.EXE
  (`test_mission.py ... field`) ; the 68030 `src/fields.i`, 0 gap against the model (`ONLY=areas scripts/loop68_test.sh`).
- Images : the classes of the areas (15h mines, 16h-1Bh asteroids : `OBJECTS.VGA` Fh, 10h, 11h) and the splinters (1Ch : 16h's) always in
  `P_KINDS` (`make_fly.AREAS`). Mission 1's second navigation point : `FIELD=1 scripts/render_test.sh` 0 pixel, a fight there included.
- Left out (never in the flight) : the flight recorder (0x43f9a, `BDA2`), the credits' field (`44CB`).
- The old "objects" gap of `loop68_test.sh` found : an asteroid's maximum speed read after the table (`state68.VMAX_PC`) ; 0 gap now
  from the start and from the LOCK fight.
- Times (`FLYB` with `-DIN_AREA=1`, the player in the area, 16 MHz) : logic 9.4 ms, projection and scenery 5.3, instruments 0.9, drawing
  11.5 per image (outside : 9.6, 4.9, 1.7, 8.7).

## 2026-12-19 : VID-COM and landing (`src/vidcom.i`)
- `vidcom.py` : 0 gap against WC2.EXE (`test_vidcom.py` : the functions from random states, then the original flown with C and digits ;
  the Caernarvon targeted and locked, else the automatic targeting takes a friend away) ; `test_weapons.py` with the landing in the ships' life.
  The 68030 `src/vidcom.i` : 0 gap against the model (`ONLY=vidcom scripts/loop68_test.sh` ; `COMMS=1` : the VID-COM's keys in its flight too).
- The texts of `COMMUNIC.YOU` : in the radio's data after the pilots (`make_fly.radio_data`, 32 offsets) ; the far pointers that the original
  allocates : tokens `4000h + k` (DS 1), as `mission.fake`.
- The comparison copy of the message line's text moved from `C246` (where the VID-COM's title is) to `FF00` (the PC's stack : unused by both) :
  the old place hid `C298`-`C29F` from `loop68_test.sh`.
- Pixels : `COMMS=1 scripts/render_test.sh` (C and digits pressed in the original, the Caernarvon locked before C) : the recipients and the
  messages, 0 pixel different.
- FLY : `B0` set (landed) : the logic stops, 3 s, then the flight from its start, as after a death (the landing's scene : with the scenes).
  `-DLAND_DEMO=1` (`MAIN_SRC=fly.s scripts/variant.sh LAND`) : the home locked, the player 300 from it, stopped, the keys pressed by the
  program ; `$3e0` (`scripts/memtrace.sh`) : the step of the landing (60), the landings, the cleared flag, the menu's state.
- Found on the way : `mission.i` wrote a new ship's nerve byte at `i` instead of `i ^ 1` (`NERVE`, in the words of `A_AFRAID`).

## 2026-12-19 : jumps of the ships (model)
- `jumps.py` : jump out (0x30607), jump in (0x30489) and its flash (0x30536), the end of a ship's life (0x4932a, in `weapons.life_ship`) ;
  the AI's orders 6 and 7 call them (no more `asked`). `test_jumps.py [N [SEED [FUNCTION]]]` : the three on random states (types, sides,
  owners, navigation points, no free object) and the timers (0x48e4b) with ships at the end of their life ; the whole data segment and the
  sounds compared. Control runs (each part broken on purpose) : gaps found.
- Left out : the white flash of the view (0xdeea : drawing ; `B8` = 1 kept), the navigation list made again when the point aimed at is the
  jump point (0xa60a : `asked`, the test avoids it), the flight recorder (0x43f9a, `BDA2` = 0 in a flight), the player's jump (0x308e0, `asked`).
- `test_ai.py` no longer stubs 0x30607 / 0x30489 (only 0x308e0) : found the count of order 6 compared before its increment.
- 68030 : `src/jumps.i` (`j_out`, `j_in`, `j_arrive`, `j_end`), called by `ai.i` (orders 6 and 7) and `w_timers` (a ship's life at 0, not
  dying). `ONLY=jump scripts/loop68_test.sh` : the three and the timers on `test_jumps` states (ops 401-404) ; 0 gap (150 cases each), the
  whole suite 0 (300 steps) ; control run (the enemy count, the pilot's record, `B8` broken) : gaps. `B8` (the flash) now in `state68`'s map.

## 2026-12-19 : the player's jump
- `jumps.py` : key J (`jump_key`, 0x3071f, its four refusals), its view (`jump_view`, 0x483ce(13) ; `loop.camera` view 13 : 0x47d99), out of
  a turret (`turret_off`, 0x45600), the jump going on and the next sector (`player_jump`, 0x308e0, from `life_end`). `vidcom.key` : J (scan 24h ;
  Alt+J, 0x389fa, left out). `test_jumps.py N SEED "key J"` / `"player jump"` : random states, 0 gap (150 and 100 cases) ; `test_jumps.py 0 1
  journey` (`STEPS`) : J pressed in the original's flight (a class of the player's own with SHIP.V02's outside views, a jump point here and
  another system's sector), then the whole jump flown by both : 0 gap over 400 steps ; control (the player's fuel not halved) : a gap.
- Left out : the fades of the palette (0x40220, 0x5790f : their tables, the heap and the stack masked in the test), the white flash, the scene
  of an event waiting (0x52fc3), the flight recorder.
- 68030 : `j_key`, `j_view`, `j_camera`, `j_turret_off`, `j_player` (`src/jumps.i`), J in `instr_key`, the frame without keys while `7D52`
  (LOOPT, FLY and the model's flight in `test_loop68`). loop68 ops 405, 406 : 0 gap (150 cases), whole suite 0 ; control runs : gaps.
- FLY : mission 1's ship (a Ferret, kind 30h) does not jump. `JUMP.PRG` (`-DJUMPF`, data `flyj` from `start_state.py jump`) : the start of
  mission 1, the player in a real Broadsword (`test_jumps.jump_setup` : 0x312fd(2, 33h, 12, slot 2) run by the original, its memory kept ;
  F2, F1 : its cockpit PCSHIP.V02 loaded by the original), a jump point in sector 0, the next sector in system 1 ; J pressed at step 40,
  traced at `$3e0` (`scripts/memtrace.sh`) : the jump out, 76 steps, sector 1, view 0, fuel halved.

## 2026-12-19 : the autopilot (`src/autopilot.i`)
- `ap_key` (key A in `instr_key`), `ap_check` (0x9409 with its text ; the AUTO light keeps `autopilot`, instr.i), `ap_start` (0x2948c) :
  the 120 images by `ap_frame` (`logic_step`, `image_step`, `rd_tick`, `instr_logic`, then `ap_image`) ; `ap_image` : fly.s draws and shows
  each (`draw_show`), paced at 15 a second by `clock50` (`clock_last`, `clock_rest` : the main loop goes on after it without a burst of
  steps) ; loop_t.s : nothing. The leaps are not drawn (as the original). The sound effects stopped by `mu_1436f` (SOUND).
- Shared code changed with it : `nav_cross` (removed / made again by its conditions), `change_view` (the loaded cockpit `B24`, the
  turret, `cockpit` : a talk ends), a big ship's image changed ends a talk, `in_screens` (`in_shown` 0 and 1, `in_noise`), `vc_screen_mode`
  (d0 = the mode : 4, the VID-COM, or 5), `w_enemy_near_at` (around a place), the AE = 4 gate in `w_objects`, `j_view` through `cockpit`.
- `state68.AUTOPILOT` (and `add` now drops the duplicates of `more` too).
- Checked : `ONLY=autopilot scripts/loop68_test.sh 24 1 2` : 0 gap (a step of 19100h instead of 19000h : 3 gaps in 6) ; the whole
  loop68 (start 10 x 200, fight 4 x 200, COMMS) : 0. `AUTO.PRG` (`MAIN_SRC=fly.s scripts/variant.sh AUTO -DAUTO_DEMO=1 -DNO_SOUND=1`) :
  A at step 40 ; `$3e0` : 120 images at 15 a second (view 13, the wingman in formation), leaps 7F87h -> 2B0Fh (stopped near the enemies
  of the next point : "They're attacking us"), then the cockpit.

## 2026-12-19 : the view from outside (the jump's)
- `P_VIEWS` (`make_fly.py`) : a fifth view (4 : `G_VIEW` 13 and up) : 320 x 128 at line 24, black around it (a cockpit image all black,
  its windows transparent) ; each view also has the original's six words `B16` to `B20` (width, height, half of each, left, top), written
  by `loop_cockpit` (fly.s) at each change of view (0x1018d : the projection's width) ; the drawing is clipped to the window's rectangle.
  `start_state.STATES` : per view the window (width, height, left, top). `TL_ROWS` (tiles) : 20, generated by `make_fly.py` (the
  Broadsword's rear window ends at line 153). A window's run longer than 16 K pixels : cut in pieces.
- The player in a Broadsword : its class has type 12 but a big ship's file (41 blocks, one image each) : `make_fly` judges the format by
  the file (5 blocks : a fighter's) ; `object_image` : a file of a big ship (`P_SHIPS` without a target picture) -> the image of `LOADED`.
- The player not drawn while he jumps out (`7D52` and `7012` = 1, 0x7031) ; the flash : `B8` -> `sky` fills the windows with colour
  `8A83` for that image and clears `B8` (0x7139 ; only the jumps set `B8` in the model).
- `STATE=jump scripts/render_test.sh 200 2` (RENDTJ) : the original presses J (no other key from 0 to 90 ticks : a key repeating hides
  it, 0x6684) ; states taken at 0x736d (the frame : 0x6658 is not called during a jump), `B8` as it was at 0x7139 ; view 13 compared on the
  whole screen. **75 images of view 13 : 0 pixel** (the flash included) ; the left view : 1 pixel at the window's edge (`EDGE`, as the
  Ferret's) ; the front view : ~750 pixels of the Broadsword's panel that FLY draws and the original has not drawn again since its cockpit
  was loaded in flight (not the view from outside). Default state : the same 3 pixels ; lock : the old flicker of turned flames (one
  image in 5) ; every image of lock (`300 1`) : the hit lights, absent from the model's panel that stands for the original's there.

## 2026-12-19 : the mission scenes, first stage : the scene VM
- The in-flight scenes (a mission's scripts : `mission.script`) are played by the general scene engine of WC2 (the gameflow's scene plays the
  script's scene, op 89h) : the same engine as the base, the briefings and the story. Its VM (0x4d320, 182 handlers) is modelled first and
  whole (`scenevm.py`), the engine's functions it calls kept apart (`Mem.call`) : they are the next stages (the objects' loops 0x4c704,
  0x4c023, 0x4c9ee ; the drawing 0x4b3ea, 0x4c24f with the shape drawer DF16 : rotation, size, mirrors ; texts ; palettes ; voices and music).
- The 68030 will run the same bytecode (the player's files) : one VM for all the game's scenes, not a scene written by hand each time (WC1).
- The test follows the original op by op from its own memory before the op (no drift) : nested calls of the VM (a sequence, a scene inside
  an op), the overlay moving, the interrupts' writes (the PC out of the VM) ; an engine call is checked by its target and arguments and
  its writes are given to the model as its results.

## 2026-12-19 : the scene loader
- 0x5110f (a CSCP file -> records and objects) is modelled whole (`sceneload.py`), with the C library's huge pointers inline : the 68030
  will read the player's scene files with the same loader, not files converted ahead (the objects it makes depend on what is loaded
  before : names looked up in the older records).
- Checked twice : each function against the original (its calls masked), and the whole load as one function (`WHOLE=1` : its own
  functions chained in the model, only alloc, free and the objects' first turns taken from the original). Allocation stays the original's
  in the test ; the 68030 will need its own allocator (sizes from the calls : `alloc(name, 0, size, count)`).

## 2026-12-19 : the scenes on the 68030 : the PC's memory kept as it is
- The scenes work on the PC's own data : the player's scene files (bytecode, records), objects holding far pointers, DGROUP words.
  The 68030 keeps them byte for byte as the PC has them : a block of "PC memory" (base B : a far pointer seg:off is B + seg * 16 + off),
  words little-endian (read with `ror.w #8`), far pointers kept as seg:off pairs (never rebuilt from an address unless the original
  normalises). The VM reads the files at any offset and the objects store far pointers : a converted format would be a second
  engine, and would lose the byte-for-byte test. Cost : a ror per word ; the scenes are light next to their drawing.
- Test (`test_scene68.py`, `src/scene_t.s`) : cases taken from the original as it plays a script (the memory before a call, the
  calls it makes that are not ported : their arguments checked, their writes and results replayed) ; the 68030's writes against the
  original's, byte for byte, with the original's own segments (B = the start of a 1 MB image).
- In the game : DGROUP = a5 (shared with the flight) sits at B + DS * 16 ; the scene's heap after it, its own allocator. The scene's
  DGROUP fields stay little-endian (not in `state68.py`'s map) ; a field shared with the flight : to be listed when met.
- Order : the loader (smallest, builds the test), the VM and the engine's turns, the drawing (the scaler is ported), then the
  functions not modelled yet (resources read from the player's files, palettes, voices and music of the scenes, 0x4c023) : model, then 68030.
- 2026-12-19 : the loader ported (`src/sceneload.i`, macros and far pointers in `src/scene.i`) : `scripts/scene68_test.sh 100,101,105,113`
  : 16 loads, 0 wrong byte (control : a new sprite's level + 1 : 16 wrong). The original's calls not ported go through `sc_ext`
  (d0 = the function, its words in `sc_args`) : the test replays them, the game will call its own ports. Writes by resident code outside
  the overlays during a call (an interrupt's : 0x17b5b writes 0x2183c) are left out of the comparison, as `test_sceneeng.py` does.
- 2026-12-19 : the VM ported (`src/scenevm.i` : `vm_step` one op and the head, `vm_run` the whole 0x4d320 ; nested runs keep the VM's
  globals) : `VM=1 scripts/scene68_test.sh ...` : 2 010 ops of 14 scripts (117 op codes, `PER` of each a script), 0 wrong (control :
  add + 1 : caught). The clock read word by word as the original (`sc_clockw` : the test replays its reads in turn) ; the model made
  so too (`scenevm.clock_pair`, `clock_cmp`), which a whole run of 0x4d320 needed (`sceneeng.vm_run` : 7 236 runs, 0 gaps). A wait of
  more than 4 096 clock reads or calls (a long 7E) : left out of the test (its tables).
- 2026-12-19 : the engine's turns ported (`src/sceneeng.i` : 0x4c24f, 0x4c470, 0x4c9ee, 0x4c8e1, 0x4c704, 0x4b3ea, 0x4c517 ; a0 = the
  original's arguments, `pc_sp` its sp : the locals on the PC's stack) : `PER=12 scripts/scene68_test.sh 100,105` : 201 calls (with
  0x4d320 whole and the loader), 0 wrong (controls : a sprite's x + 1 : 18 wrong ; the subtitle's line + 1 : 2 wrong, once the function's
  own locals that a call then reads are compared : `test_scene68.LOCALS`). Everything they call (the VM included) goes through `sc_ext` :
  the game will dispatch it to the ports. Left : the drawing (the scaler DF16, TM.DRV's fill and copy, the subtitle's text) and the
  functions not modelled yet (resources, palettes, voices and music, input, the allocator), then a scene in FLY.
- 2026-12-20 : the scenes' drawing ported (`src/scenedraw.i` : DF16 the sprite drawer, DEEA / DEE6 TM.DRV's fill and copy, 0x15c76
  "%s%P" the subtitle), on the PC's 8-bit windows as they are. The sprites through the flight's scaler (`scale.i`, assembled once, in
  true colour) : drawn into a word buffer kept at FFFF with an identity palette (the word = the colour's index), then the words of its
  box written as bytes into the window and set back to FFFF : no second scaler, the cost only the box's. The images prepared into
  `scale.i`'s format at their first drawing (kept by block and number, 512 KB ; `en_flush` at a new load ; the 5 880 images of the game's
  files : their lines in order). `en_draw` gives the scaler's settings back (the flight sets its palette once). The merge's box
  limited to the window : the 68030 scaler gives a box past it for an image drawn as nothing (1 x 2 pixels at size C0h) ; to look at
  in the flight (`tl_mark`). The subtitle : `radio.layout` and `Screen.text` on the font in the PC's memory ; the original also
  formats the string into the context's buffer (+C : B238) and uses its variables A850-A864 : not reproduced (nothing reads them in
  the scenes ported). `DRAW=1 scripts/scene68_test.sh` : 711 calls of six scripts (sizes 100h, FFh, C0h, angle 360, mirrors) then 286
  of three with 16 subtitles : 0 wrong (controls : the colour + 1 : 50 of 75 wrong ; the subtitle's colour + 1 : 16 of 16).
- 2026-12-20 : the engine's helpers ported (`src/sceneeng.i` : 0x158b0, 0x4c4ed, 0x4c57b, 0x4c5b1, 0x4b3ab, 0x4af91, 0x4b4aa, 0x4cad4) :
  `PER=10 scripts/scene68_test.sh 100,2` : 233 calls (with the turns, the VM and the loader), 0 wrong (control : a character + 1 and
  93B1 left : 14 wrong). `sc_low` : arguments the 68030 compares on their low byte (pushed with a leftover ah) : the game's `sc_ext`
  needs none. The harness : `WHOLE=1` inlines the loader's own functions only when the loader is the innermost unit (0x4b4aa calls
  0x50668 inside a load) ; the C library's 0x58710 and itoa 0x38d5 inline, memset 0x586d0 a call (the VM's models ask it). Next : the
  interfaces to the PC : input (the Falcon's keys : a key skips the scene ; the original's path to model first), the images loaded from
  the player's files and the heap they live in (kept as the original's, so that the memory stays comparable), voices.
- 2026-12-20 : the scenes' input and the key that skips them : modelled (`sceneinput.py`, `scenevm.events` / `head`) and ported
  (`src/sceneinput.i` : 0x1206c, 0x12330, 0x119f0, 0x120cd, 0x1168b, 0x4b28a ; `src/scenevm.i` : `vm_head`, `vm_events`, the run ended by
  Escape). The original's queue kept in the PC's memory ; only its keyboard driver replaced (`src/scenekeys.i`, `in_keys` at D124's
  place, fed by a FIFO of key codes added to `ikbd.i`). One press a poll, its release at a later one : both at once, 0x4b28a would
  wait for a release already gone. Unlike the original : a tap between two polls is not lost. Left out : repeats, the shift state, the
  mouse moved by the arrows, Enter as its button (the scenes look for none of them ; the menus may).
  Models, 0 gaps : 0x120cd 177 291 calls, 0x1206c 79 185, 0x12330 1 878, 0x4b28a 38 (scripts 100, 105, 113). 68030, 0 wrong : 218 ops of
  112 op codes with keys, 78 cases that met a key, 4 with Escape pressed (2 scenes ended by it), 151 input calls (70 of them made up : 0x119f0 only
  runs in the driver the test masks). Controls, a bug at a time, all caught ; the first ones were not, which showed what the test
  ignored : 181CA and A354 (taken as the interrupts'), the shift state always 0, no release while skipping. `scene68_test.sh` stops its
  Hatari at the last case. Left : `in_keys` in a real scene. Next : the images from the player's files and their heap.
- 2026-12-20 : the scenes' images and their memory : modelled (`sceneheap.py`) and ported (`src/sceneheap.i`). **The heap is the original's to the
  byte** (0x18351, 0x18426, table included), so that its addresses stay comparable with the original's ; **the reading of a block (0x1361a)
  is one operation** : the same pointer, contents, DD34 and error, but the Falcon's own GEMDOS and LZW (Wing Commander 030's `cv_lzw`), without the work
  buffers the original takes for its LZW. The player's files in `hf_dir` (`GAMEDAT\` beside the program by default). On top : 0x4ff76, 0x5024d,
  0x501a5, 0x4ced1, 0x50550, 0x5081e. 68030, 0 wrong on 340 cases (141 calls of scripts 100 and 2, 199 made up : all the heap's flags, 33 blocks
  of the player's files of each kind, errors). 17 bugs put in (several a pass, never two in one path), all caught ; five were not at first, which gave the cases
  that were missing : the table full, an image shared by sprites, a memory not 0 before a clear, the file's name compared, the rounding to 16.
  The cases of the earlier stages again : one load wrong, by the harness (a memset's writes lost, `docs/analysis.md`), not by the loader ; after it :
  90 cases of 30 functions and 101 ops of the VM, 0 wrong.
  Left : the heap made at the start (0x17757), the near heap's free (0x508d, never asked here), EMS (none : as the bench without it),
  the fatal messages ; the time of the reads on a real disk. Next : the voices, then the rare functions, then a scene in FLY.
- 2026-12-20 : the scenes' speech and sound effects : modelled (`scenesay.py`) and ported (`src/scenesay.i`). **For the game there is no expanded memory** : 0x86df
  answers 0 and op B0h takes the original's other path (0x88c2, the line from its file) ; **in fact the line is read ahead** at the moment of 0x86df, into 8 buffers of
  64 KB of our own (512 KB, outside the PC's memory), else the disk would be heard before each line. The near heap is the original's to the byte, as the far one. The
  effects go to the flight's player (`mu_13f4d`...), the speech to `snd_speech`.
  68030, 0 wrong : 263 cases of the 7 functions (51 from the introduction, 212 made up), 453 ops of the introduction ; with the lines said from their files, 6 ops A2h / B0h,
  and a line still playing. The file reading was split in three (`hf_find`) : the images' cases again, 654, 0 wrong.
  22 bugs put in, all caught in the end ; two were not at first (a free block of exactly the size needed, or 8 bytes more) : `test_scenesay.exact`.
  **Heard** (`scripts/say_test.sh`, Hatari) : 4 lines read by the Falcon's code equal to the files, each said in its time (4.3 to 5.5 s, within 0.04 s) and found in the recording in
  order (correlation 0.98 to 0.99 ; the first 0.51 under two effects, 0.99 without them), no sample clipped. An LZW line : 0.375 s to read at 16 MHz.
  Left : a whole scene with its picture ; the time of the reads on a real disk ; Escape during a line. Next : the rare functions, then a scene in FLY.
- 2026-12-20 : **the Falcon follows the game with expanded memory** (the GOG copy's way, A92A = 1), the owner's decision : no feature dropped because a PC
  lacked it. No EMS pages : a second heap of our own in C0000-FFFFF of the PC's memory (256 KB, `hp_high_make`, 0x18351's flags 4 and 8), plain
  addresses. It replaces the older notes that say "no expanded memory" for the scenes. The voices still take the path of a line said from its file (0x86df answers 0), read ahead
  in our own buffers : the same thing for the player.
- 2026-12-20 : the scenes' 26 rare functions (music list, films, windows, levels freed...) : modelled (`scenerare.py`) and ported (`src/scenerare.i`). Models : 138 made-up
  states, 0 wrong (`test_scenerare.py`). 68030 : 560 cases, 2 wrong, both 0x4cc2c recorded without the film's block (the model alone gives the same). One bug found in an older
  model : a window's fill wraps at 64 KB. Not done : most of the series of bugs put in (the owner prefers programs to try).
- 2026-12-20 : **a whole scene plays on the Falcon : `SCENE.PRG`** (`src/play.s`, `scripts/scene.sh N`) : it starts from the PC's memory where the original starts the scene
  (0x4be0d, `make_scene.py`), then all is the 68030's : loader, VM, drawing, files, voices, music, keys. True colour, the PC's 8-bit screen converted through the DAC (only the
  pixels that changed) ; the palette's effects (0x400f0, 0x40220) by the time, 70 steps a second as the VGA's retraces.
  Played to their ends, nothing missing : the introduction (43 lines said), incidents 2, 100, 105 ; 16 MHz RGB ; 105 also at 32 MHz with fast RAM ; VGA : one picture.
  Found by it : the talking faces' handler (0x4ab30, `en_mouth`), that no test had asked : without it a subtitle never ends.
  The closest picture (a pilot's face, full width) : 286 ms, then 118 ms at 16 MHz : sprites straight into the window (the scaler in bytes, `SCL_BPP` 1), images at scale 1 copied by
  longs, the functions found by a hash, no poll twice in a tick (`VM_QUICK`).
  Left : the ten transitions of op A5h (0x47750 : the picture is copied at once), the cockpit's scene (op A6h), the pictures of 0x4b161 (DED6), one screen buffer (a change of scene is
  seen being drawn), `en_mouth` not compared with the original, the real machine. Next : the scenes in the flight.
  Checked again after these changes : the scaler (400 cases), the drivers in words and in bytes (40 each), the VM's ops, the functions, the heap, the voices, the input (675 cases on the 68030),
  0 wrong ; `say_test.sh` all right ; the introduction recorded : 8 of its lines found in the sound, in order, over the music. Open : on the model's side, `test_sceneeng.py 105` (ONLY=4c517) gives 7 gaps of
  364, the recorder not seeing the copy 0x504a that starts the function : probably its hooks put back when the overlay moves, not proved.
  Keys : any key skips the part playing, Escape too ; the introduction has several parts, each needs its own.
- 2026-12-20 : **clicks in the music, found by the owner in the introduction ("muffled bips and bops")** : in `opl.a56`, when 32 writes (WR_MAX) had been taken before a block,
  the code fell into the speech's branch (added for this game ; WC1 has no such branch) and put a sample of -16 384 in its ring : 5 to 8 clicks a second under the strings.
  Fixed (`jmp r_room`). Recording : 117 clicks in 22 s, then 0 ; `opl_test.sh` had not seen it (it does not go through the running loop) : for the sound, count the steps of a recording too.
  Notes and instruments of the introduction's first 24 s : the original's, tick by tick (410 of 411 ; the other : the first note, 1 step of volume), since the scene starts with the programs
  left on the channels (`pl_programs`, A70C). The GOG copy's music is the AdLib's (WC2.CFG "v a904") : FM strings. The Roland's pieces are in the copy too (MUSIC.Rnn), without its sounds.
- 2026-12-20 : **the voices over the music** (owner : the AdLib's music right now, the voices hard to hear under it). The music goes to the DAC up to its knee (75 %), the speech
  at half its range at most. `opl.a56` now lowers the music to half (`V_DK`, `DK_MIN`) while the speech's ring holds samples: down in 10 ms, back up in 250 ms. At full gain the
  block is left untouched : `opl_test.sh` 0 different, load 24.5 % (worst 69.5 %) ; `say_test.sh` all right. Owner to judge by ear.
- 2026-12-20 : **to come (owner)** : the MT-32 as an option, WC1's way : the card chosen at the start, the Roland driver (STRAX.DRV block 0) modelled and ported, the timbres
  (WING2.TIM block 0) sent to the MT-32 at the start, MUSIC.Rnn through the MIDI port. Later : the Roland's pieces played by sampled instruments on the Falcon (DSP),
  real strings without an MT-32 (owner : a good idea, kept for later).
- 2026-12-20 : **the Roland MT-32 as an option** (owner : "MT-32 option first"), WC1's way. The model and `music.i` of the Roland path were there (WC1's) : checked against
  the original with a Roland card (`check_music.py`, WC2.CFG "v r904") : intro 16 577 MIDI bytes, mission 1 20 000 ticks, model and 68030, 0 gap. The start's messages
  (`music.start_messages`) were wrong in 59 of 118 : WC2's STRAX.DRV block 0 has the display's text at 2Bh and the patch's template at 3Fh (WC1's + 2) ; now the
  original's 15 933 bytes exactly (they are not in `check_music.py`, which starts after them : compared to the bench's MPU bytes apart).
  Falcon : `snd_card` (`sound.i` ; 2 the AdLib, 1 the MT-32 ; `-DSND_CARD=1`), the MIDI bytes sent by the MIDI ACIA's interrupt (`mu_tx` through ikbd.i's `midi_tx`,
  `mu_kick` only under ikbd.i's handler : the TOS's would see the request for ever), the voices still on the DSP (opl.a56 without writes : silence + speech). The choice
  at the start : `sndmenu.i` (`-DSND_MENU` : falcon.i's pre_video, TOS text ; 1 the AdLib, 2 the MT-32, 10 s : 1 ; the MT-32's start there by Midiws, 40 ms after each
  message, ~10 s ; Esc : the AdLib). `music.bin` holds MUSIC.R00's pieces too (the flight's ; `snd_piece_at`) ; the scenes read MUSIC.Rnn themselves (0x4ff76 : A52C).
  `SCENE.PRG` reads `SCENE.INR` with the MT-32 (the original's memory run with a Roland : its channels differ) ; the channels at the scene's start are now the original's
  (A70C-A75E : programs, volumes, pans, lists, owners ; their programs, volumes and pans sent) : no reset of the channels the music owns. Checked (`-DMIDI_LOG`) : the
  introduction, 1 816 MIDI messages in a row the original's (GOG's, with expanded memory), then the scene's sound effect that comes 3.7 s late (the AdLib too : the scene's
  timing, not the sound) ; the AdLib after the change : 439 notes the original's, none apart. `FIGHTM.PRG` : the fight with the choice. Not heard : no MT-32 emulator on the
  Mac (Munt + the owner's ROMs, Hatari `--midi on`, `scripts/scene.sh` with `MIDI=1`), nor a real MT-32.
- 2026-12-20 : **the start's screen as WC1's** (owner : the machine's screen in TOS text, the choice at its bottom, the same logic) : `src/hardware.i` taken from WC1
  (machine, processor, TOS, monitor, memories, DSP ; a machine that does not fit : what it needs, a key, the desktop ; the Falcon only for now ; `measure_mhz` with it,
  WC2's falcon.i has none), `screen_sound` without Paula : 1 no sound, 2 the AdLib, 3 the MT-32 (no DSP : 1, 2 the MT-32), 10 s : 2 ; `sndmenu.i` : WC1's `pre_video` and
  `snd_mt32` (the count on that screen ; Esc : no sound, as WC1). No sound : `snd_card` 0, no player (`snd_a5` 0), A52C 0 for the scenes (no music, no voices, as the
  original without a card), a radio line ends at once (`snd_speech`). Checked : the screen in RGB and VGA (captures), the introduction without sound to 54 s.
- 2026-12-20 : **the scenes inside the flight** : the original saves its flight, plays the script's gameflow scene full screen (0x524d7), then reads its flight again.
  Here the flight stays in memory and the scene is a program of its own, `FSCENE.PRG` (play.s `-DFLIGHT_CHILD`), run by Pexec from `ms_script` (`src/flyscene.i`) : the
  scaler is configured at assembly time (the flight 16-bit, the scenes 8-bit), and the child's falcon.i saves and gives back the flight's Videl and palette. Its memory :
  one dump (make_scene.py 100), the only bytes that differ between scripts patched (7D9A, the call's argument at DS+FF8C / FF9A, var 3) and the gameflow's inputs (var 8
  the wear, 0Ch / 0Dh = 467F / 4681). Exit code var 9 -> B0. Around it : sound and keyboard removed and installed again, user mode for Pexec (the user stack set to
  the current one first), the cockpit redrawn, the clock reset. Checked : FIGHT with script 100 (`scripts/flyscene.sh`) : the talk played, then the flight again
  (captures). Left out : what the original changes in the flight after the scene (0x3a3c1 its files read again, 0x31cac the waves, 0x52ef0 ...) : to compare against
  the bench (the flight's DGROUP before and after 0x52fc3 : 2720 bytes differ, mostly far pointers of the files read again).
- 2026-12-21 : **the missions' real events start the scenes** : mission.i's paths (a sector entered : `ms_events` ; 40 steps later : `ms_pending` ; a wave over ;
  a wingman lost 4685 + 12Ch) already call `ms_script`, checked against the model ; mission 1 has no event (MODULE.000 block 1, 1010 bytes a mission : the first with
  events is index 5, 75h ; index 7 : 72h at sector 1, 67h at sector 2). One gameflow a campaign (GAMEFLOW.S00), so the one dump plays them all. The child now shares
  the pilots' table : the flight's copied into the gameflow's var 50h on before the scene, given back after it (0x52677 : a scene may take a pilot away ; 67h takes pilot 11,
  bench and Falcon). After the scene, B0 = 0 : 0x52ef0 (objects of types 1, 5, 6, 8, 11 removed but 641E 2Ch / 3Dh), the wingman removed if his pilot is gone, 0B24 = FF,
  0x483ce(0, 0) (`fl_reload`). The wingman -1 : nothing (the original calls remove(-1)). Checked : `EVENT=114` / `103 scripts/flyscene.sh 0 FLY` (autopilot to nav 1,
  the sector entered, 40 steps, the scene, the flight again : captures), `ONLY=mission scripts/loop68_test.sh` 0 gap. Not checked against the bench : fl_reload's
  removals (no state with such objects at a script).

## 2026-12-21 : the ten transitions of the scenes
- Op A5h's transitions modelled (`transitions.py`, 60 cases against the original's code, 0 differences : `test_transitions.py`) and ported
  (`src/scenetrans.i` : 153 cases of the model in SCENET, 0 wrong, `TRANS=1 scripts/scene68_test.sh` ; a planted bug : 30 wrong). `pl_change`
  (play.s) runs them as 0x4b1bb, the picture shown after each step (the circles mark the whole picture : they write into it themselves).
- The copies go through DEE6 (`pl_copy` marks the lines) ; the circles' own copies keep the original's byte order and its word at offset FFFF.
- No incident traced plays one (they are the campaign's) : `-DTRANS_DEMO` (SCENE.PRG) runs kinds 0 to 9 in turn on the scene every 3 s.


## 2026-12-23 : the installer, the mission built by the flight from the player's files (owner, as WC1)
- The conversion of the player's GOG copy runs on the Falcon (as WC1's `convert.i`). **No memory snapshot per mission** : the
  `DATA\Mssm.DAT` of the bench (~2.8 MB each, the state taken in the original) are a step of the work, not the release. The
  installer converts once WC2.EXE's data segment (68000 order) and what all missions share (pictures, sounds, music) ; FLIGHT
  builds each mission at its start from the player's files (MODULE.00n, SHIP.Vnn, PCSHIP.Vnn, ALTSHIPS.000, DIFFLEVL.000,
  STARS.000...) and the gameflow's words CAMP gives : the 68030 port of `mstart.game_state` + `mstart.setup`.
- Checked in Python : from WC2.EXE, the mission, the 32 gameflow words and a seed, the 48 missions' first step equal the
  original's on every byte the flight reads (`test_mstart.py`). Next : the 68030 port, checked against the model.
- **The split** (2026-12-23) : one file for every mission, `DATA\FLIGHT.DAT` (~8 MB : every image set of the ship, object, planet,
  missile and cockpit files, each cockpit's views, hits and pilot pictures, the palette, fonts, radio, map, the missions' tables, the
  raw blocks the mission start reads, WC2.EXE's data segment in the 68030's order) ; per mission, FLIGHT builds the state
  (`mstart.game_state` + `setup`, ported) and the tables that name image sets (KINDS, SHIPS, CLASSES, OBJECTS : from the fake far
  pointers, which name their file and block, `mission.fake`'s form), the points skipped / out (0xa37f, 0x93a1). Order : first in
  Python (the common file, the per-mission tables from the model's state, checked against today's Mssm.DAT), then the 68030.

## 2026-12-24 : the TT030 (CAMP as it is, the flight in 8 bits)

- **One CAMP for both machines** : scenes and menus are 8-bit already ; on the TT `pl_show_tt` (play.s) converts only the changed
  16-byte groups of the changed lines with Kalms' C2P (`c2p_kalms.i`, from WC1) into TT low, then `tt_show` ; the DAC to the TT palette.
  No DSP on a TT : the OPL, speech and AdLib paths skipped (`machine_tt`) ; sound : none or the MT-32. Header flags 7 for every program
  (vasm `-tos-flags=7`) : CAMP's 3.5 MB of BSS would not fit a 4 MB TT's ST-RAM. Screens stay in ST-RAM (Mxalloc mode 0).
- **The flight in 8 bits** (`FLIGHT8.PRG`, fly.s `-DSCREEN8`, `src/tt8.i` ; CAMP picks it by `machine_tt`) rather than the 16-bit flight
  shown through an RGB565 -> index table and a C2P of the whole screen (`tt565.i`, kept as the fallback of FLIGHT on a TT) :
  measured on the TT (Hatari, FIGHTB / FIGHT8B), "shown" 30.7 ms -> 5.9 ms per image ; the rest 3x faster than a 16 MHz Falcon.
  `PX` (1 or 2 bytes a pixel, `px.i` macros PXW, PXC, PXZ) through fly.s, tiles.i, instr_draw.i, radio_draw.i, navmap.i ; P_PAL16 is
  replaced by an identity table, so the colour read is the index ; the sky (colour 248, its flash) and the hit lights (F9-FE) become
  palette entries (`tt8_sky`, `tt8_hits`) instead of computed RGB565. The cockpit's pixels come from the "whole" cockpit (index bytes)
  at the tiles' offsets : no change of FLIGHT.DAT nor of the installer. Display : C2P of the changed groups (against `tt8_shadow`), then
  only the lines changed in this image or the one before copied (doubled) into the hidden TT screen.
- **Checks** : the Falcon's programs byte-identical (md5, FLY FIGHT LOCK RENDT RENDTL JUMP MAPT FIGHTB) ; `RENDT8=1 scripts/render_test.sh`
  (RENDT8, RENDTL8, RENDTJ8 : the indexes through the original's palette) : the same pixels as the 16-bit flight in all the states
  (start, damage 1-3, lock, jump, comms) ; `MACHINE=tt` campaign2.txt : FLIGHT8 flown, its gameflow variables as the Falcon's but one
  set by a timing of the test script (also on a 32 MHz Falcon) ; the installer on the TT : the 19 files identical.
- Left out on the TT at first : the AdLib music and sound effects (done below).
- **The voices on the TT** (same day) : the DMA sound (8 bits, mono, 25 033 Hz) loops over a 4 KB ring in ST-RAM ; each tick of
  Timer A (`snd_dma_send`) the 68030 fills it up to 1024 samples past where the DMA reads, the speech resampled from 10 752.7 Hz
  (linear between two samples) or silence ; 12 517 Hz gave no better match, 25 kHz moves the DAC's images higher for ~2 % of the
  CPU. The sound's choice on a TT : 1 none, 2 the voices only (`snd_card` 3 : the player's MU_CARD 0), 3 the MT-32 and the voices.
  Checks : FIGHT's radio on the TT at the Falcon's time, its envelope correlated 0.996 with the Falcon's ; `MACHINE=tt` SAYT
  (`say_test.sh`) : the four lines said in full, at their length ; Hatari puts the TT's DMA sound out inverted (not heard).

## 2026-12-24 : the AdLib on the TT : the OPL2 on the 68030 (music and sound effects)

- **What** : the TT has no DSP ; its AdLib choice (sound's screen : 1 none, 2 "68030 AD-LIB EMULATION", 3 the MT-32 ; voices with 2 and 3)
  runs the same driver (adlib.i) ; its writes (ad_buf) go each tick of Timer A to `opl68.i`, an OPL2 on the 68030 at the DMA's rate,
  12 517 Hz, mixed with the speech into the DMA's ring (`snd_dma_send`, `dma_fx` : output() of opl2.py, as opl.a56 ; the music at half
  while the speech plays, as the DSP's). Effects alone (a game option) were not worth a separate path : the music costs little more.
- **The model** : `opl2.Tt` : Light's envelopes (every 16 samples), but the operator as the chip's (`sample()` : log-sine table, the
  attenuation added, exponential table) : no multiplication, which the 68030 does slowly ; a channel whose two operators are at 384 or
  more (silent whatever the phase) is skipped (its phases moved, its feedback cleared). Against Light at the same rate : correlation
  0.99999 on the introduction. Tables from formulas (`make_opl68.py` -> `build/data/opl68tab.i`) ; the exponential, 64 K words indexed by
  sign << 15 | level, made at the first start (128 KB, any memory).
- **The 68030** : per block of 16 samples, the update, then channel by channel over the block, its state in registers, the attenuation in
  the table's address : four loops (feedback or not, the carrier modulated or added). First version sample by sample : 41 % of a 32 MHz
  TT for the introduction's music ; per block : 27 % (fuzz : 22 %).
- **Checks** : `scripts/opl68_test.sh [FIRST LAST [WRITES.pkl]]` (OPLT68.PRG, `test_opl68.py`) : 0 difference with opl2.Tt on the
  introduction's writes (ticks 49-1800 : 292 048 samples) and on random writes of every register (`test_opl.py fuzz`) ;
  `scripts/opl68_live.sh [VBL]` (FIGHT8L, `-DO68_LOG` : the writes the 68030 took and the bytes given to the DMA, read back) : FIGHT8's
  bytes as the model's up to the first speech (98 450 bytes, 7.9 s) ; SAYT with its effects on the TT : the four lines heard ;
  campaign2.txt on the TT with the AdLib : the gameflow's variables as before. FIGHT8 on the TT : 13.9 images/s with the sound, 15.1
  without (the logic : 15 steps/s). Hatari's TT DMA sound is quieter than the Falcon's DAC (8 bits ; the balance music/speech is the DSP's).

## 2026-12-24 : the pilot's hand on the stick

- The GOG copy (expanded memory) shows the pilot's right hand on the stick, its picture following the stick (docs/analysis.md "The
  pilot's hand") ; the bench without EMS never drew it, so the port had left it out. Now : `draw_hand` (instr_draw.i), in the front
  view after the speeds, as 0xcb3f : when the picture is not the one this screen shows (`SL_HAND`, tiles.i ; 0 after a cockpit drawn
  again) : the box = the cockpit's picture (`in_restore`), the hand and the arm (`in_picture`, limited to the box), the screens' parts
  in the box kept (`hand_screens` : 0xd2f7's effect). Its pictures : a fixed image set (`make_fly.FIXED_SETS` "hand" = PILOTANM.VGA
  block 3, `HAND_SET` ; FLIGHT.DAT : make_flight.FIXED and the installer's `in_fixed`) ; the box and the hot spot from the state (PC words).
- Checked : `hand.py check` (the model against WC2.EXE with EMS, 0 gap) ; `render_test.sh` draws the model's hand on the original's
  screens (the bench runs without EMS) : RENDT 3 pixels (as before, not the hand), RENDTL 86 (image 51's radar : the same with the
  hand left out, older than it), RENDTJ 2002 (as before), RENDT8 3, RENDTL8 0 ; `NO_HAND=1 test_render.py compare` : the control, gaps
  in every front view. `install_test.sh` : DATA's 19 files the same (its default VBL now 3000 : the whole run needs ~2 200) ;
  campaign2 on the Falcon : the same pictures. Drawn only when the picture changes : no measurable cost.

## 2026-12-24 : Wing Commander 030's testers' bugs, looked for in WC2 (owner : "regarde tous les bugs identifiés par des testeurs dans WC1")
Each bug found by the testers or on the owner's real Falcon in WC1 (its git history from the testers' version, b26de41, its
hardware-tests.md and decisions.md), against WC2 :
- **A crash froze the picture, music and keyboard going on** (WC1 27ba89e) : **missing here, added**. `falcon.i` traps the vectors 2-8
  around `main` (`ex_set`, `ex_trap`) : the program's undoing (`ex_clean` : fly.s and play.s give back the sound and the keyboard), the
  usual exit (video, palette, matrix), "Exception n, PC +x, address a" (68060's frame 4 too), a key, Pterm(`EX_CODE` = 99). A program
  run by another that ends so (FLIGHT, FSCENE) : the caller leaves too (`ex_leave`, campaign.i, flyscene.i). `MAIN_SRC=fly.s
  scripts/variant.sh EXT -DEX_TEST=40 -DNO_SOUND=1` : an illegal instruction at step 40 (no key awaited with EX_TEST) ; in CAMP :
  `MISSIONS=010 AUTO=3000 FLIGHT_OPTS=-DEX_TEST=40 OPTS=-DNO_INTRO=1 scripts/campaign.sh -t tools-py/wc/scripts/campaign2.txt excamp 9000`
  (FLIGHT's message, then CAMP's "Stopped", the desktop). Hardware test A9.
- **The heaps not given back at each mission, the game's data overwritten from the third** (WC1 cc1c9db) : not here : FLIGHT and FSCENE
  are children, their memory freed at their end. Measured : `FLIGHT_OPTS="-DMEM_LEFT=1 -DMEM_START=1"`, campaign2 (4 flights) : the
  memory free as each flight starts the same each time (7CB600h).
- **The program's drive forced to C:, the program in a folder** (WC1 2c4a729, 351a01b) : not here : no Dsetdrv nor Dsetpath, every
  file named from the current folder (the program's, from the desktop). `C:\` only in MSTART_TEST's files.
- **The mouse with the MT-32 quit the game** (WC1 E3c : the IPL raised by the sound) : not here : `SND_LOCK` masks Timer A only, the
  keyboard's ACIA kept served.
- **The joypad's A button, the joystick's lost "centre"** (WC1 F2, ddb038b) : not here : `ikbd.i` reads the buttons first, `ikbd_resync`
  ($16), `ikbd_check` after an overrun.
- **The radar's target point frozen by drawing every other turn** (WC1 1af1954) : not here : WC2's radar has no blinking point, the
  blinks (lock box, lights) are words of the logic.
- **Radio messages drawn over each other when catching up** (WC1 d57c0ef) : not here : the line is drawn from the state at each picture,
  its old extent erased from the record of the screen drawn (`rd_prepare`, `SL_LINE`).
- **The ejection ended the campaign** (WC1 ca19474) : not here : `CODE=2 ... ends.txt` : "You have ejected", Replay Mission / Continue
  Script, then the room again.
- **The briefing's speaker drawn with another's body** (WC1 143d8f1, a port of the briefing) : WC2 runs the original's VM and heap.
- **Asteroids that never struck** (WC1 0002627 : 0x48610, the object on the view ?) : **here in another form** : WC2's 0x42f60 (the
  same question : the object's box from SUPERTM, entry DF1E, against the view's clip BD34) is `weapons.seen` / the 68030's : "projected"
  only (SCREEN_X not HIDDEN). An asteroid, a missile or debris touching a ship while projected but outside the window : the original
  takes it out silently, the port strikes. The tests stub DF1E (always 1), as the port. **Fixed the same day** : below.
- Not for WC2 : the Secret Missions' and the floppy copy's conversions, Paula, the joypad's Pause (reverted), the 4 MB version.

## 2026-12-24 : 0x42f60, "the object on the view ?", as the original (owner : "corrige 0x42f60")
- 0x42f60 (called twice, by the collisions 0x49ce9 : a missile that touches, an asteroid or a stray missile touching a ship) :
  projected, then SUPERTM's entry DF1E(BD34, SCREEN_X + B1A, 47F4 + B1C, the images 4A24, IMAGE, 4880 angle, 4C0E scale, 4B82
  flags) : the box of the image against the clip of BD34 (BD38 : the view's window). Not seen and (front view or not the
  player) : taken out silently ; else it explodes, strikes.
- Model : `weapons.seen` with `weapons.box_of(m, i, clip)` (scale.box) ; None (no images : the random tests, loop68) : projected
  only. `test_weapons.py N 0 SEED "collision, on the view"` : the objects projected at random places, the bench's own DF1E and
  `test_weapons.bench_box` : 0 gap (200 + 2 x 300 calls) ; `NO_BOX=1`, the control : 2, 14, 7 gaps. The real flight of
  test_weapons (and test_ai, test_jumps) : `bench_box` too.
- 68030 : `w_seen` (weapons.i) ; `w_box_seen` = `fl_box_seen` (fly.s : `object_image`, then `in_box`, the box the sight's
  brackets already use, against BD38's clip) ; LOOPT has none (projected only, as the model there). RENDT* write `w_seen` of
  objects 0-67 after each image (`RENDT.SEE`) and `test_render.py` compares it with the model's on the bench's images :
  `STATE=lock scripts/render_test.sh 600 3 2 3` : 2531 objects, 154 projected but outside the window, 0 different ;
  `render_test.sh 300 3 1 3` : 1477, 56, 0. `ONLY=collision loop68` 0 gap.
- Seen on the way : `test_weapons.py 30 100 4`, part 2 (the player shoots) : 1 gap at A904, the same before this work. **The test's** :
  A904 is the second generator's state (0x16aaa) ; at that step the original drew once more, 0x9b97 from 0xb2c4 (lock.count : the
  missile's lock counting, `lock.fails`), and the test's model ran the step, the image and the repairs but not `lock.step`. Now
  `lock.step` after the image, as the loop (test_loop68.fly) : 0 gap (seeds 4 and 1 ; test_ai's fight, test_jumps' journey too).

## 2026-12-24 : the repository public, its history cleaned of the game's quotes (owner : "fais pareil pour wingcommander2-falcon")
- As Wing Commander 030's : the whole history public on github bandersnatch75/wingcommander2-030 (master -> `main`), nothing of the
  original in any commit. `audit_release.py --orig assets/extracted` over the 12 commits (orig/ and GAMEDAT's 3730 blocks unpacked) :
  27 windows, two texts of the menus quoted in CLAUDE.md, docs/analysis.md and tools-py/wc/transfer.py (the transfer's line of the
  personnel database and the path's question). Programs, data, sources : none.
- `git filter-repo` (github-migration/wc2_scrub.py, outside the repository) : in each version of a file, the quote holding a window
  replaced by "[game text removed]" (to its quotes, the rest of the line kept) : 18 versions, 27 passages. Authors, dates, messages
  the same ; the audit of the new history : 0 window (control : the old one, 27).
- The old `.git` kept outside : `~/Projets/wingcommander2-falcon.avant-nettoyage.git` (never pushed). `audit_release.py --since REF` :
  the commits not yet pushed ; before each push, `--since origin/main` : 0 window (CLAUDE.md).

## 2026-12-24 : the music with samples, its cost with the OPL2 on the same DSP (owner : "lance le chiffrage")
- **Measured, Hatari** (bare Falcon, 24 585 Hz) : the OPL2 alone (`opl_test.sh` bench) 24.5 % of the DSP (the bench's worst block, 32 writes
  each block, 69.3 %) ; the sampler alone (`SAMPB*`) 16 voices 34.8 %, 24 voices 52.3 %. The two are separate work on one DSP : they add up.
- **Hatari's DSP runs about twice as fast as the real one**, and the two counts agree with it : budget 651 instruction cycles a frame
  (16 MIPS / 24 585 Hz). The OPL2 counted by hand : 9 channels always computed (31-34 cycles each, silent or not) + the envelopes
  (~23 a frame) : ~320 (49 %) = 2 x 24.5 %. The sampler : ~20.5 instructions a voice and a frame (resample 9, mix 4, unpack and slopes
  ~7.5 at a step of 0.75) and ~10 accesses to external memory (FLUX, TEMP, RING are all external) : 2 x 34.8 % / 16 gives ~28 cycles.
- **The real Falcon, estimated** (85 % of 651 = 553 cycles kept as the limit ; the speech's mix and the interrupts ~20) :
  | OPL2 | sampler | cycles | DSP |
  |---|---|---|---|
  | all 9 channels (as now) | 16 voices | 320 + 20 + 450 | 122 % : no |
  | all 9 channels | 8 voices | 320 + 20 + 225 | 87 % : at the limit |
  | the effects' channels only, 4 playing (~34 each + 25) | 12 voices | 161 + 20 + 340 | 80 % |
  | the same | 16 voices | 161 + 20 + 450 | 97 % : no |
  | the same, sampler's resample and mix in one pass (~22 a voice) | 16 voices | 161 + 20 + 355 | 82 % |
- **Consequences** : as it is (the OPL2 computing its 9 channels for the effects), samples leave room for 8 voices : too few for the
  Roland's pieces. Needed : (1) the OPL2 skipping its silent channels (key off and envelope at the bottom) : with samples it plays only
  the effects (music.i : channels 2-9 taken from the music, a stereo effect two) ; how many play at once in a fight is still to count
  (the worst : 8, the whole OPL2 again : a cap of effects' voices in that mode, or the OPL2 at half rate for them) ; (2) the sampler's
  resample and mix fused (TEMP gone : 2 external accesses and a pass less). Then 12 to 16 voices.
- The 68030's share (Hatari's 68030 is close to the real one) : 12 % at 16 voices, 17.6 % at 24.
- Not measured together yet (a program with both : the next step if this way is kept) ; the factor 2 to be checked by the kit's tests S
  on the real Falcon (SAMPB*.TXT).

## 2026-12-24 : the effects' OPL2 channels in a fight (owner : "lance le comptage")
- `tools-py/wc/sfx_voices.py [-s SCRIPT] [TICKS]` (~30 s) : the original in the bench with the AdLib and expanded memory (`shots_ems.txt` :
  mission 1, the player shoots, launches, burns, then the autopilot to the first fight ; 3600 ticks more : 5550 ticks of flight, two fights) ;
  the OPL's writes into `opl2.Light` (opl.a56's envelopes) ; each tick, each channel's owner (the driver's MIDI channel, from 0, then
  the sequencer's A752 + channel + 1, taken while the key is on ; the drums' channels : the music) and whether it is busy :
  env (key on or an envelope above the bottom), gain (an operator reaching the output with a gain > 0 : what the DSP could skip and
  keep every bit), 48dB (that gain above GAIN[256]).
- **Effects** (flight ticks) : key on at most 5 (99 % : 3, mean 0.5) ; busy by gain at most **8** (99 % : 7, mean 1.6 ; 0 for 48 %) ;
  by 48dB at most 8 (99 % : 6, mean 1.3). Their release tails keep the channels long after the key : env 99 % 9. The busiest seconds
  hold 5.5 to 6.4 channels on average for 5 s (ticks 141-145 s) : a peak the DSP must hold, not a moment.
- **The music on the AdLib in flight** uses all 9 channels at times (99 % 9, mean 4.6) : with samples it leaves the OPL2.
- **The OPL2 for the effects only, skipping a channel with no gain** (~34 cycles a busy channel, ~33 for the envelopes and the loop) :
  8 busy 305 cycles (47 %), 7 : 271 (42 %), 6 (48dB) : 237 (36 %) ; capped at 4 effects' channels (the oldest tail stolen) : 169 (26 %).
  What it leaves the sampler (553 - 20 - OPL2) : skip by gain, the worst : 228 = **8 voices** (10 fused) ; by 48dB at its 99 % : 296 = 10 (13
  fused) ; **4 channels at most for the effects : 364 = 13 voices, 16 with the resample and mix fused**.
- So skipping silent channels alone saves nothing at the worst moments of a fight : the effects' tails fill the OPL2. With samples, the
  effects need a cap of their OPL2 channels (4 : their tails cut sooner than the original's) for 12-16 voices. One fight of mission 1,
  one run : other missions (big ships, more enemies) may hold more.
- **Then, the effects alone and two more missions** (same day, owner : "lance-le") : with the music on the OPL2, the music takes voices
  back and cuts the effects' tails : the counts above are too low for the sampler's case. `sfx_voices.py` now feeds a second
  `opl2.Light` with only the effects' voices' writes (and the key off of an effect's note whose voice the music takes in the same tick) :
  "effects alone", their tails ringing to the end. Missions started by `WC_ARGS="Origin s S m M"`, `scripts/sfx_fight.txt` (the room,
  then 6 rounds of turns, guns, burner, missiles ; 1800 ticks more) :
  | mission | effects, key on | alone, gain > 0 | alone, above 48 dB | the busiest seconds (alone, mean) |
  |---|---|---|---|---|
  | 011 (shots_ems.txt, 2 fights) | max 5, 99 % 3 | max 9, 99 % 8, mean 2.2 | max 8, 99 % 7 | 7.5 to 8 for 3 s |
  | 032 (the Concordia, carriers launching) | max 5, 99 % 4 | max 8, 99 % 7, mean 1.8 | max 6, 99 % 6 | 6.4 |
  | 051 (a short fight) | max 3 | max 5, 99 % 4 | - | 3.3 |
- **So the effects alone fill the OPL2 at the worst** (their tails, not their notes) ; above 48 dB, more than 4 channels 3.4 % (032) to 9 %
  (011) of the flight's time. The cap is the choice : 4 channels (the quietest tail stolen) : 169 cycles, the sampler 13 voices (16
  fused), tails above 48 dB cut 3-9 % of the time ; 5 : 203, 11 (15) ; 6 : 237, 10 (13) ; none : 8 (10), the whole OPL2.
- **Decided (owner : "plafond à 4")** : with samples, the effects get 4 of the OPL2's channels at most ; a fifth note steals the quietest
  of the four (a tail first). The OPL2 skips a channel with no gain. Budget kept for the sampler : 13 voices, 16 once its resample and mix are
  one pass. Not yet built.

## 2026-12-24 : the bench of the OPL2 and the sampler on one DSP (owner : "construis le banc")

- **`src/osam.a56`** : opl.a56's synthesis (split into `opl_def`, `opl_gen`, `opl_eg`, `opl_slow`, `opl_wr`, `opl_init.a56`, included by
  both ; opl.a56 the same bits : `scripts/opl_test.sh` 0 different, 3 words more for `jsr o_init`) and sam.a56's mixer. One tick protocol
  (the 68030 at its Timer A) : the DSP answers its idle count and N frames, then takes the tick's OPL2 writes, speech bytes, voices ; it
  makes N / 16 blocks (the envelopes, then only the channels with a gain, copied side by side in internal memory : `gen_act`,
  `gen16s` ; the others' phases advanced by 16 steps, their feedback cleared), the knee and speech as opl.a56's running loop, then
  mixes each voice into those frames. Memory : the code up to $0bff, the OPL2's tables from Y $0c00, the voices' bytes X/Y $2b00-$3fff.
- **Skipping a channel keeps every bit** : its two gains are zero for a whole block, so its output is zero and opl2.Light's feedback and
  last output are zero by the block's third sample ; the model is opl2.Light itself. `scripts/osam_test.sh` (OSAMT.PRG, 60 ticks :
  4 channels, two keyed off at tick 20, one on again at 40, 4 voices ; `tools-py/wc/test_osam.py`) : **0 word different** of 24 496
  frames, the OPL2's part and the voices' arithmetic.
- **sam.a56's interpolation was twice too steep** (its slope 2 d against a fraction halved : s + 2 d t) ; fixed in osam.a56 (slope d,
  no cost). sam.a56 left as measured.
- **Hatari** (OSAMB13 / OSAMB16, 4 channels holding notes, every voice playing) : the 4 channels 19.0 % of the DSP ; with 13 voices
  47.2 % (68030 8.8 %), 16 voices 53.8 % (10.8 %) : the OPL2's and the sampler's costs simply add up (sampler alone, 16 voices : 34.8 %).
  With the real DSP about twice as slow : 13 voices ~94 %, 16 ~108 %, as the costing said. On the kit for the real Falcon
  (docs/hardware-tests.md S5-S7) : its numbers set the voices' budget.
- Two traps met : a56 has no rule against `lua (r1)+n1,r1` twice in a row, but the second reads r1 before the first's result (a nop
  between) ; `dsp.py` now refuses a program whose `org`s overlap (`int_end` marks the end of the internal part).

## 2026-12-25 : the music with samples, a (BETA) choice at the start (owner : "cree une option marquée (BETA) au demarrage")

- **The choice** : `screen_sound` (hardware.i) on a Falcon (a DSP) offers `4  DIGITAL INSTRUMENTS (BETA)` ; key 4 loads
  `DATA\SAMPLES.DAT` (`sm_bank_load`, any memory) : found, the music's sequencer runs as the MT-32's (`snd_card` 1 : the Roland
  pieces, the patch memory, `n_roland`, `SCENE.INR`) with `snd_samples` 1 ; missing, the AdLib (2). Not on the TT (no DSP).
- **Two sequencers** (`sound.i` : `snd_block`, `snd_dgroup_fx`) : the music's (`snd_a5`, card 1) sends its MIDI bytes to `mu_buf`, read
  by the 68030's synthesizer (`src/sampler.i` : `sm_midi` note on / off, programs, volume, pan, bend, the release of all notes ; 13 voices,
  free -> quietest released -> oldest ; envelopes per tick) ; the effects' (`snd_a5fx`, card 2) drives the AdLib driver with 4 of its 9
  channels (`sm_cap` : voices 4-8 unlinked from the free list : the cap decided on 2026-12-24 ; the driver's own steal, the oldest). The
  effects' callers (sounds.i, scenesay.i, autopilot.i) use `snd_a5fx` (= `snd_a5` in the other modes). The DSP runs `osam.a56` : at each
  Timer A tick `sm_tick` sends the OPL2's writes, the speech's bytes (snd_speech_send's pace) and the voices (pitch by `sm_pow`, the words
  each after a poll ; the tick's 5376 bytes at most : a voice without room is not heard that tick).
- **The bank** (`tools-py/wc/make_bank.py` -> `build/data/SAMPLES.DAT`, 960 KB : 29 instruments, 123 samples at 12 500 Hz, signed bytes) :
  FluidR3_GM (MIT) through `sampler.py`'s mapping, only the programs and keys the copy's `MUSIC.R00` plays ; `smtab.i` its tables. No data
  of the copy in it (instrument numbers and key ranges). Not in the release yet (with FluidR3's licence : to decide).
- **The level** : the DSP is the model to the bit (a voice's byte << 14 x its volume, added to the ring after the OPL2's knee), but the model
  normalises its WAV : raw, its peak is 0.14. Volumes x 4 (`lsr #5`, saturated) : the title's music 0.03-0.1 RMS, the OPL2's effects as
  before. **FluidR3's stereo samples** come in left / right pairs, one kept : 103 of 123 were panned hard left ; `sampler.py` centres a
  sample panned at +-1.
- **Hatari** : the opening, title and menus, a mission from CAMP (FLIGHT, FSCENE : the card 3 on their command lines = 1 + samples, then the
  bank's address : the children use CAMP's) ; FIGHT 14.6 -> 14.0 images/s at 16 MHz (the 68030's part ~4 %). AdLib, MT-32 and the TT
  unchanged (recordings, campaign tests).
- **A crash it brought to light, not its own** : the navigation screen's cross at a point off the radar (X 0) is drawn cut by the screen
  (as the original), but its box was noted uncut (-3, -1) and `in_restore` read outside the cockpit (bus error) ; `draw_radar`'s `.box`
  now cuts it to the screen (render_test.sh : 0 pixel different). The new timing only changed the seed.
- Known limits of the BETA : the effects' steal is the AdLib driver's (oldest), not the quietest ; a voice may drop for a tick when the
  tick's bytes are full ; the real DSP is about twice as slow as Hatari's (13 voices ~94 % : docs/hardware-tests.md S5-S7 first).

## 2026-12-26 : the testers' crashes after missions 3 and 4 : CAMP's stack (a tester of 0.1, 0.3, 0.4 : frozen screens, colours, crashes in the storyline or the briefing)

- **Reproduced** : `tools-py/wc/scripts/campaign_long.txt` (a new game, then the menus only : every scene played whole ; the
  earlier campaign tests skipped them all with Esc) : CAMP stopped by a Line F exception in its first scenes, `cpusha` run on a
  68030 : `cpu_type` (falcon.i) read 40 or more.
- **Cause** : play.s (CAMP, SCENE, FSCENE) had falcon.i's default stack, 4 KB, and `cpu_type`, `exit_code`, `old_vbl70`,
  `old_crossbar` sit just below it. The scenes' VM and engine call each other as the original's do (op -> engine -> VM again,
  a dozen levels), ~300 bytes a level here against a few words on the PC : 4 to 6 KB in the introduction, more with the
  interrupts of the moment (sound, VBL, a real TOS's traps). What was overwritten decided the symptom : nothing, a wrong
  exit, a jump to $70's old value, a 68040 instruction.
- **Fix** : `STACK_SIZE` 64 KB in play.s (the flight already 32 KB). Measured by breakpoints on a7 over the introduction and the
  missions of campaign_long : under 6 KB. Not a crash of the flight (FLIGHT.PRG) : nothing to change there.
- **The transition after a mission** ("still a bit abrupt") : the original fades nothing when the flight ends (0x40220's callers :
  the jump, the death, the opening, a scene's op, a scene in the flight) ; the next scene's own transition. Left as is.

## 2026-12-26 : a bare Falcon : Wing Commander 030's choices (owner : "regarde et implemente toutes les optimisations et sacrifices ... pour WC1 ... pour la version standard uniquement")

- **Which machine** : `fl_bare` (fly.s) = not a TT and not `machine_full` (falcon.i, Wing Commander 030's : a 68040 / 68060, or 28 MHz
  and more with fast memory ; `measure_mhz` moved from hardware.i). An accelerated Falcon (the tester's DFB1X), the CT60, the TT : as
  before. `-DBARE=1 / 0` forces it (tests) ; RENDT builds with 0.
- **The pace** (WC1's `RATE_SLACK=15`, the owner's choice there) : the flight's steps 15 % fewer a second (`clock_rate` 51 instead
  of 60 per tick, `CLOCK_STEP` 200 a step) : more images for each step, fewer steps caught up without one. The flight's loop only.
- **The red flash of a hit** (WC1's `FLASH_SHORT` + `FLASH_PAINT=2`) : the original adds 30h of red to the empty space and takes 4
  away each step : twelve colours, each the windows refilled on both screens. Now (green 0, blue 8 : that flash only ; the big
  explosions' sequences unchanged) the windows keep their colour and a red frame of 6 pixels is painted along them while the red
  is 24h or more (`fl_frame`, tiles.i : the first and last 6 lines whole, the first and last 6 pixels of each piece of a line of
  the windows' runs ; its tiles marked drawn : the next image's sky clears them). Seen in Hatari (`-DFLASH_DEMO=n` : the flash
  every n steps) : the frame follows the cockpit's windows, gone on both screens after.
- **The instruments** (WC1's `INSTR_HALF` / `RIGHT_EVERY`) : with two screens drawn in turn, a gauge or radar left for an image
  shows an older value than the screen before it (the needles go back). Kept instead : a gauge is drawn on a screen only when its
  value changed since that screen showed it (`SL_GAUGES`), the radar and the screens as before (the screens already by versions).
  LOCK's fight (LOCKB, Hatari 16 MHz) : drawing 20.2 -> 18.5 ms an image. render_test.sh with BARE=1 : the same pixels.
- **Not taken** : WC1's projection by the DSP (`DSP_GEOM`, -2 ms there) : WC2's DSP plays the OPL2 (and the samples) ; the trial
  `PERF_*` of VOLPF (not kept in WC1's release either).

## 2026-12-26 : the joypad as Wing Commander 030's

- Owner : the joypad's configuration like WC1's. WC2 had only directions, A (guns) and B (missile), read once a step.
- Now (fly.s `fl_pad`, as WC1's inputs.i `ent_pad`) : the joypad's state as keys held in `loop_held` : directions = arrows, A = Space,
  B = Return, C = Tab (afterburner), Option = N (the navigation map), Pause = P, keypad 0-9 = 0-9 (the VID-COM's menu), * = keypad -,
  # = keypad + ; port 1's joystick : arrows, fire = Space. Sampled at each VBL while the flight reads (`cmd_poll` = `fl_pad_vbl`,
  ikbd.i's cmd_vbl) and accumulated until the step : WC1's fix of a joypad "slow and jerky" on the machine (a direction missed at the
  step's read). The pause (`fl_pause`) also ends on a new button of the joypad, after its Pause released, then waits for the joypad
  released (WC1's pause_wait).
- Found on the way : keypad + and - did nothing in flight, from the keyboard too (keys_step : codes above F4 went to `.out`, which ended
  every code above F9 ; the model takes them : loop.py `keys`). `.out` now sends them on to `.nv`.
- Check : `MAIN_SRC=fly.s scripts/variant.sh PADS -DNO_SOUND=1 -DPAD_SIM=1 [-DFIGHT=1] [-DPSIM_KEY=2|3] [-DPSIM_T=ticks]` : the joypad
  simulated by clock50 ticks (600 Pause, 700 A, 800-899 C, PSIM_T a keypad key : bit 2 *, bit 3 #, 1100 Option) ; `$3e0` calls, tick,
  buttons ; `$3e8` / `$3ea` steps with keypad + / - held ; `$3ec` the set point. FLY : * 14 steps : 200 -> 70, # : 200 -> 330 ; FIGHT :
  the pause's box, the afterburner. Hatari has no joypad : to try on the machine.


## 2026-12-27 : the big ships' views 17 to 36 (a tester : the Broadsword's flames alone, no Concordia at the return)

- Tester (0.5.1) : in Niven's first mission (020, a Broadsword), the autopilot's view from outside showed the ship from the front,
  then only its flames once it had passed ; back at the Concordia, often no Concordia in sight, though it answered the VID-COM.
- One cause : FLIGHT.DAT held a big ship's file as the first image of its first 17 blocks. That is all a ship of type 14 uses (loop.i's
  views + 7Ch : 0 to 16), but types 13 and 12 take the fighters' views (0 to 36) : a Broadsword (type 12, a big ship's file) and most
  big ships of type 13 (Niven's Concordia : SHIP.V18). A view above 16 had no image : nothing drawn (object_image, "unknown image").
  Seen in Hatari : mission 020's Concordia projected in the centre, view 17 (`O_LOADED` 11h), nothing on screen.
- Now : a big ship's file whose block 17 holds images keeps 37 (`make_fly.whole_blocks`, install.i `in_set` : V02, V11-V21, V25,
  V48) ; the others 17 (V23, V24, V26 : type 14). FLIGHT.DAT 4.18 -> 5.26 MB ; its version 4 : CAMP makes FLIGHT.DAT and the CPITs again
  when it finds another version (`in_flight_ok`, before only its presence was checked).
- Checks : install_test.sh (FLIGHT.DAT, CPITs, SETS.BIN : the same as Python's) ; `OPTS="-DAUTO_DEMO=1 -DNO_SOUND=1" scripts/flight_one.sh 020 V`
  (the Broadsword from behind, going away) ; `scripts/home_test.sh` (FLIGHT `-DHOME_DEMO` : the player invulnerable, the enemies of the
  first 10 destroyed, ap_check's enemies ignored, A every 100 steps ; at step 300 the last point aimed at (`HOME_POINT`), the player put
  `HOME_DX`, `HOME_DZ` before it : the return flown by the autopilot ; 020 from its last point : the Concordia ahead) ; render_test.sh
  (default, `STATE=jump`) : the same as before.
- Found on the way, not changed : under CAMP on a Falcon of 14 MB without fast RAM, FSCENE.PRG (2.6 MB) does not fit next to CAMP and
  FLIGHT : Pexec refuses it and the scene inside the flight is skipped, before this change too (FLIGHT.DAT 4.18 MB : Hatari's GEMDOS
  "Program too large"). The largest block left once FLIGHT is loaded : 570 KB (was ~1.6 MB). With fast RAM the scene plays.
  SO2's V48 : views up to 61 (`loop.so2_views`, blocks 41-65 after its target's 37-40) : how the original maps them is not read yet.


## 2026-12-27 : FLIGHT reads only the image sets of its mission (the scenes inside the flight on 14 MB)

- FLIGHT read the whole FLIGHT.DAT (5.26 MB with the big ships' 37 views) : under CAMP on a Falcon of 14 MB without fast RAM, FSCENE.PRG
  (2.6 MB) was refused by Pexec and the scenes inside the flight skipped (above).
- FLIGHT.DAT's version 5 : the recipe's sets moved to an area at the file's end (piece `IMAGES`), each set its table first, then its
  images (`make_flight.set_bytes`) : a set runs from its table to the next one's. SETS and SETDIR are written once the area is made
  (install.i : the set numbers kept first, `in_recipe` run after SO2VIEWS, Fseek back). The CPITs are made for the place right after
  the part before IMAGES.
- FLIGHT (`flycamp.i`) : camp_load reads up to IMAGES only (2.2 MB with the largest CPIT) ; camp_cockpit, once ms_tables has run,
  `camp_sets` : the sets of IMAGES named by ms_tb (KINDS, SHIPS, CLASSES, OBJECTS : every sector's ships) and by the cockpit's entry,
  read into one Mxalloc block (Fseek / Fread each), their offsets moved (still from pp_base) ; the others point to an empty set.
  0.6 MB (mission 010) to 1.5 MB (the largest) instead of 3.5 MB.
- Checks : install_test.sh (FLIGHT.DAT identical to Python's, byte for byte) ; mission_shots.sh (48 flights) ; the 48 with the autopilot
  for 4000 VBLs and `-DSET_CHECK` : no set asked that was not read (a control without KINDS's marks : mission 010 asks set 0Bh) ;
  `campaign.sh -t ... memchk` (14 MB, no fast RAM, `-DEVENT_TEST=114`) : FSCENE loaded and played, the flight after it ; TT (FLIGHT8) ;
  home_test.sh 020 (the Concordia) ; render_test.sh, mstart68_test.sh, speech_test.sh.
- campaign.sh's `MISSIONS` now runs make_missions.py with `SOURCE=x` (the bench's per-mission fly.i of the old path no longer matched).
