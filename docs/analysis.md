# Analysis of the original: Wing Commander II

Living document: everything learnt about the original (formats, routines, memory maps,
values). A deduction made from the static code only is marked **to be confirmed** until it is
observed (emulator of the original, saved state, test by the owner).

## Source
- GOG release (Mac package, `Contents/Resources/game`) : `WC2.EXE` (363 696 bytes, "4.0 Aug 19 1991"), `SO1.EXE`, `SO2.EXE`
  (Special Operations 1 and 2), `GAMEDAT/` ; 342 files, 27.2 MB ; fingerprints : `data/gog_manifest.txt`.
- Not compressed : MZ, header 0x1A00, Borland C++ 1991, VROOMM overlays (`FBOV` at 0x291E0 ; 0x291C0 in SO2 : 91 overlays,
  124 in the two others, 185 KB of code). DGROUP 0x1976 (SO1 0x1989, SO2 0x1924).

## Against Wing Commander (measured, 2026-12-16)
- `SUPERTM.DRV` block 0 (VGA scaling and rotation) : **the same 30 053 bytes** as WC1's. WC1's model (`scale.py`) and 68030
  (`src/scale*.i`) are therefore right for WC2 : 800 drawn cases on WC2's images, 8 and 16 bits, 0 difference (Hatari).
- `TM.DRV` (images without scale, lines...) : another build (58 % of the 12-byte windows of WC1's block 0 found) : to check.
- Functions (`match.py`, instructions with the numbers masked) : 25 % of WC1's instructions are in functions found again at a
  ratio >= 0.85, 47 % at >= 0.70, 66 % at >= 0.50. A static indicator, not a proof. Identical : fdiv 0x103B4, fmul 0x10442,
  length of a vector 0x107BD ; projection 0x0F857 (0.74), choice of the view 0x0FD0A (0.70), flight step 0x05B68 (0.83,
  confirmed in the bench). Rewritten : menus, ready room, scenes between the missions.
- `SO1.EXE` / `SO2.EXE` : 95 % / 88 % of WC2's 16-instruction sequences : one program on the Falcon, data per campaign.

## Main loop and interrupts
- Counter of 60 Hz ticks for the waits : `[0xD134]` (32 bits), deadline `[0xCFDC]` ; `arm(n)` 0x12042, `wait_deadline` 0x12036.
- **Flight loop 0x07343-0x073AC** : keys 0x6658, step **0x5B68**, drawing 0x7139, then `wait_deadline` (call at 0x73A2).
  Step : at most one every 4 ticks = **15 steps/s**. WC1 has the same routine but never calls it.
- Measured in the bench (first mission, calm flight, 10 s) : 2 000 cycles 6.9 steps/s, 4 000 : 14.8, 8 000 (GOG's setting) : 15.0,
  20 000 : 15.0 with exactly 4 ticks between steps. In a heavy fight at 8 000 cycles : to measure.
- Keyboard : through int 15h AH=4F when the BIOS announces it (int 15h AH=C0), else its own int 9.

## Flight model (`tools-py/wc/flight.py`, 68030 : `src/flight.i`, `src/controls.i`)
24.8 fixed point ; angles in whole degrees ; everything per step (15 per second). 70 objects (WC1 : 62), the first 10 are the ships.
- **Same as WC1 to the instruction** : fmul, fdiv, length, sine, cosine, random, and their tables to the byte ; the algorithms of
  the rotations, of the re-orthonormalisation and of the AI's servo.
- **An object** (0x49691) : speed brought towards front x set point, by a step bounded by the acceleration of the class x (2 + cosine
  of the angle) / 2 ; then position += speed. WC2 moves every object, WC1 only those of type > 3.
- **Afterburner** (state 1) : aims at 2 x speed + 40, acceleration doubled, 200 of fuel per step ; 8 steps per press, 2 more while held.
- **Class records** : DGROUP 14BC, **0xF3 bytes** (WC1 : 49DC, 0x6F) ; +2A speed, +32 acceleration (long), +36 yaw, +38 pitch, +3A roll
  (degrees per step). The class of an object is a byte (WC1 : a word).
- **New : difficulty** (0x2BB5B) : table 4338 (series, mission) x C52C / 5 : speed and acceleration of the enemy fighters (type 12, another
  side than the player's) x 80 to 150 %. The original also computes their rotation maxima (100 to 180 %) but passes the plain ones to the
  servo : the result has no effect, kept so.
- **New : aces** : skill 5 and side 1 : a third more speed and acceleration (WC1 : objects 0-9 with a byte above 8).
- **Stick** (0x5E67, 0x6246) : notches -9..9 (keyboard), -8..8 (mouse) ; rotation = maximum x notch / 8. Right button : roll and throttle.
- **Damaged engine** (0x9B97) : at each use, throttle - 2 or no afterburner, when the damage squared exceeds a random number of 0 to 15.
- Empty tank : the test that should slow the ship (0xD870 -> 0xD7FF) looks at an address instead of the fuel, so never runs. Kept.

**Checks** : `test_flight.py` : primitives and 13 functions on random arguments and states, then each call of 600 real steps (mouse and keyboard at
random) ; the whole data segment compared after each call, except the stack, the sound driver (A54C-A759, and C41A where a sound
starts) and what the interrupts write (clock D130-D137, keys D150-D1D7) : 0 gap, 4 seeds. `scripts/flight68_test.sh` : the 68030 against
the model, 0 gap (two seeds of 25 000 cases ; 15 000 for the 68060 paths, `PRG=VOLTS`, run on the emulated 68030).
**Not in it** : the AI's decisions (own section), the key handler 0x6658 and the event queue (who calls the functions above), the
joystick, the sounds. Spin, drift, braking, aces : checked on random states, not met in the real steps.

## Flight loop (`tools-py/wc/loop.py`, 68030 : `src/loop.i`)
- **The loop** (0x7343) : keys 0x6658, step 0x5B68, drawing 0x7139, wait for 4 ticks of 60 Hz. A step = an image.
- **Keyboard driver** : per key, event 4 at the press, nothing at the next step, then event 6 at each step, 5 at the release ; a press
  and its release inside one step : the release only (the press is lost). In the order of the PC codes. Release : the stick goes back to
  the centre at once.
- **Step** (0x5B68) : countdowns 0x48E4B, objects 0x4942A (rotations, AI, actuator, motion, shields, fuel, energy), camera 0x47A0E
  (object 67 ; view `9389` : 0 front, 1 right, 2 left, 3 rear, others from outside), counter `43C3`.
- **Projection** (0xF857) : from the centre of the view, half width 160 ; nearest distance `6300` = the radius of the player (it is also
  the radius of object 67) ; scale 8.8 up to 0x2000 ; depth `4C9A` (0 : not drawn). Type 3 (nebulae, distant objects) : image turned
  (0xFC45), its angle goes up to **360** : drawn like 0. Ships (0xFD0A) : 62 views -> image and mirrors by tables `10B6`, `1170`.
- **Big ships** : `SHIP.Vnn` (nn = word + 0x16 of the class), blocks 0 to 16 = one image each, loaded when the view changes (`6E32`).
- **Navigation cross** (0xBB35) : object `441A`, type 3, on point `4426` (records of 26 bytes at `44F9`).
- **Scenery** (0x48B27, each image, after the projection) : 8 grains of dust (objects 0x28-0x2F), 7 distant stars (0x30-0x36) ; at most
  one hidden object put back in front per image. 0x48A2C : all of it when the view changes.
- **Drawing** (0x101E1, 0x10302) : from the farthest ; types 2 and 4 as they are, the others by SUPERTM.DRV. Centre of the view and lines
  of the windows per view : (160, 68) 136, (160, 66) 133 twice, (160, 52) 104. Cockpit `PCSHIP.V00`, block = view. Empty space :
  colour 248, set by the mission (pink in `WC2PAL`).
- **Left out** (free flight) : AI, collisions, shots, trails of the damaged ships (0x49B09 : objects of classes 28 to 2A), views
  from outside, asteroids, instruments, radio, mouse (its model exists).
- **Checks** : `test_loop.py` (whole data segment after each function ; a flight where the model is never put back on the original),
  `scripts/loop68_test.sh` (the same for the 68030), `scripts/render_test.sh` (pixels against the original's screen) : 0 gap, except, in
  turned images, a pixel from a flag the driver keeps between two images when the test does not draw them all.

## Engine flames (`loop.flames`, `loop.place_attached`, 68030 : `src/loop.i`)
- **A flame lives one image** : made by 0x2FA32 after the scenery, placed by 0x2FC65, drawn like a ship (SUPERTM.DRV), removed by the
  countdowns of the next step (0x48E4B -> 0xF227). Object of type 7, class and word 641E = 2B, in the first free object from 10 on
  (0xF1F9 ; none left : no more flames), attached to its ship (byte `6392`).
- **Condition** : type >= 11, on the screen, set point of speed (`5FBE`) not zero, not cloaked, state other than 5 and 9.
- **Table** : far pointer `6536 + 4 i` = + 0x2E of the class ; block 2 of `SHIP.V00`, block 40 of `SHIP.V23` (that one empty : no flame).
  A word per image of the ship (offset in bytes, -1 : none), then 6 words per flame : length (0-3), size, depth, angle, x, y ; -1 : end.
- **Size** : + 0 to 0x20 at random (big ships 0x10 to 0x30), - 0x20 when the ship does not accelerate (`67A2` = 0). **Image**
  (`OBJECTS.VGA` block 0, 20 images) : 3 x length + 0 to 2 with the afterburner, else 12 + 2 x length + 0 or 1.
- **Place** : scale, mirrors and roll of the ship. Same routine for class 0C ; words 3E, 3F : in front of, behind the owner.
- The draws use the generator `A904`, like the scenery : without the flames, the dust of the following images differs.

## Instruments (`tools-py/wc/instruments.py`, 68030 : `src/instr.i`, drawing : `src/instr_draw.i`)
0xD584, after each image ; each instrument drawn over the cockpit of the screen when it changes. In its order :
- **Target** (0xC7E7) : kept while it is an enemy in sight, or locked (46D8, key L) ; else the nearest enemy, else the nearest ship. In
  sight (0xC568) : type >= 12, on the screen, nearer than 0x2EE0 ; 71BC : number, 71BD : objects, 71C7 : distances. T (0xC75F) : the next one.
- **Gauges** 0x8E4C(percentage, n), 16 bytes each at 0792 : kind (0, 1 from the bottom, 2, 3 from the right), x, y, x1, y1, length, pictures
  before and after the limit. 0 fuel, 1 power, 2-5 armour (front, rear, sides : 66A8 / class + E3, E5, E9, E7), 6, 7 shields.
- **Lights** 0x957D : places 0768, 0776, pictures off / on 0784, 078B, state B172 + n ; a picture drawn only when the state differs from the one drawn last (B184, 0 when the cockpit is drawn) : a light never lit shows the cockpit (in PCSHIP.V01 the pictures off are other colours). 0, 1 shields (blinking faster as they fall, out from
  20 %), 2 missile lock, 3 eject, 4 autopilot possible (0x9409), 6 fuel ; -99 : not in this cockpit.
- **Radar** 0xAE64, disc at 0832 : x = centre + azimuth / 4 (/ 6 from 45 degrees), y = centre - elevation / 3 ; colour by side and type
  (0xADB6), darker at 0x138800 and 0x61A800 (0xAD5D) ; nothing from 0xEA6000. Target : a cross, shaded by the distance of object 10 (bug).
- **Speeds** 0x9B02 : wanted, real, in tens. **Screens** 0xD428 : mode of each = top of its stack (46A6) : 3 target (0x2A020), 4 radio, 5 navigation
  (0xA326), others weapons and damage. **The Ferret has one screen only** : no weapons nor damage display.
- **Sight and box of the target** (0xC144, 0xB7C0), in the windows, before all that : the target is the one of the step before. The driver's
  bounds of a reduced image are 2 pixels larger than the image.
- Pictures : PCSHIP.V00 block 10 (gauges, lights), COCKPIT.VGA block 0 (sight 0, navigation 2), target : class + EF. Font : FONTS.FNT block 2.
- The target screen's title and picture are drawn again 1 image in 8 : up to 8 images late.
- A key counts as new only if no other one repeats at that step (0x6684) : T is lost while an arrow is held.

## Weapons (`tools-py/wc/weapons.py`, 68030 : `src/weapons.i`)
Order of a step (0x05B68) : lights of the hits (0x5C8B), lives and ends (0x48E4B), objects (0x4942A : script, collision, rotations, pilot,
motion). Each image : script of the classes, flash (0x7031), repairs (0x2DA32).
- **Firing** 0x2F267(ship, slot) : slots of 10 bytes at `67D4 + A1 x ship` (kind, place, chosen, class) ; power `66F8`. Space : all the guns
  chosen (0x2F8E3) ; Return : the missile chosen (0x2F821), held 5 steps then free (`6FFE` = 4). A guided one needs `46CF` (locked).
  G, W : only when the weapons screen is shown ; the Ferret has none.
- **Objects made** 0x2BF7C(class) : shots 7 to 14, missiles F to 13h, debris 1Ch to 23h, explosions 24h to 2Ah, flame 2Bh. No free object for a
  shot of the player : a grain of dust gives its place (0x2BC26).
- **Damage** 0x2CB48 : a shot hurts in proportion to the life it has left ; shield front or rear, then one of four armours, then the systems
  (0x2D23B ; player : table 7C74, 0x2D6C9). A shield of 1000 and more stops the guns. Player's end : `B0` = 4 (hull, or no stabiliser left, 6E82).
- **End of a ship** 0x2E2E7 : state 9, then 0x2DC86 : 7 pieces, 8 sparks ; its explosion hurts its neighbours (0x2E034, strength / distance2).
- **Collisions** 0xEF6C, bounce : speeds exchanged by mass, rotations, damage by the square of the speed.
- **Missiles** : 0x3E702 (heat : a decoy, its target, else the hottest engine), 0x3E88B (image recognition), both stopped by decoys within 3000.
- **Flash** : colour 248 only (the empty space) : `B41E`, `B420`, `B422` (6 bits) ; hit 30h then - 4 an image, great explosion : table 0110.
  **Lights of the hits** : colours F9 to FE, around the radar : `BD7E`, 6 x 3 words, 38h then - 4 a step.
- **White brackets** (0xc221, in the sight 0xc144, before the target's box) : while a line or a talk is on (`B17A` not 0) and `7B81` not -1 : the
  target's box routine 0xb7c0 for ship `7B81` (kept in `B1D6` to be erased by 0xc418), 2 pixels out instead of 1, corners only, colour `8A83`.
- **Images** : with EMS only (GOG's DOSBox has it, the bench not), classes 1D, 1E, 21, 22 (images of 23h), 25, 26 (`OBJECTS.VGA` 2, 3) and
  wrecks (class 20h : block 4 of `SHIP.Vnn`).
- **Oddities of the original** : a chain of explosions may never end (explosions that set off each other) ; a few words read before they
  are set or outside their tables (target -1, asteroid as the author of a hit) ; the distance shown jumps by about 1 % (its length is computed from a coarse table).

## AI of the ships (`tools-py/wc/ai.py`, 68030 : `src/ai.i`)
Root 0x4A663 (from the step of the objects) : fighters (type 12) 0x3DB1E, big ships (13) 0x3E523, type 14 0x3DD33 ; type 1 (a ship not there
yet, appears near the player) 0x3E69C ; tail turrets of a fighter (weapon kind 11, word 9129) 0x44BC3.
- **A step** (0x3F06B) : a danger of collision first (0x3EFF4 : time before contact of the 10 ships and of the asteroids seen, under 30 steps :
  it dodges), else the pilot decides every 6770 + 1 steps ; at each step if the difficulty is at 120 % and at most two enemies fly.
- **Order** (6EC8) : 0 on its own, 1 protect, 2 destroy a ship, 3 patrol round a ship, 4 formation (the player's side : wingman, 0x3CD68),
  5 flight, 6 travel then jump, 7 arrive by a jump, 8 join, 9 home, 12 follow to the landing ; -1 none. In an order : a mode (6FE0 : 1 on
  the way, 4 / 8 fight, 7 guard, 10 formation, 11 scatter) or a step (`HELD` of `flight.py`).
- **Fight** (0x3FDC0) : situation (8E2A : 0 ordinary, 1 slow target, 2 far, 3 an enemy behind it, 4 face to face, 5 behind its target, 6 missile,
  7 hurt, 8 target dying) -> aggressiveness (715C, 0 to 40 : three levels, high : it flees) -> manoeuvre : table C9EE [pilot's style 6E46]
  [situation][level] : chance, two numbers ; or the list of its skill (8E66).
- **50 manoeuvres** (7012, table of 0x42C9A, stage 7080, counter 708A) : chase, behind the target, loop, drifts, breaks, rolls, weave,
  missile run, cloak (47), flee (21)... ; at each step a chance (8E80) that it gives up.
- **Shooting** (0x2E854) : never more shots in flight than C52C (grows with the player's results) ; each gun its cosine ; 1 in 20 steps a missile, by
  kind (dumb : straight ahead, no friend in the way ; heat : behind the target ; torpedo : big ships only).
- **Big ships** : flak (kind 12) against torpedoes first, then fighters near ; missiles ; duel of capital ships : salvoes of eight (kind 13), big
  shot (kind 14) announced 20 steps before.
- **Oddities of the original, kept** : 0xEE68 "above the target" uses the top axis ; a target -1 reads in front of the tables (place, right, radius of
  -1) ; the last bytes of 7152 (words) are also 715C (bytes) ; the tail turrets look at the side of a ship whose number was never written (a
  register : 0 in flight) ; a turret shot without a free object writes the place of the object 69 ; the words 4404-4408 that the dodge reads are
  also written by the choice of the music (0x8293, every 16 steps : `sounds.music`).
- **Left out** (next stages) : leaving and entering by a jump (0x30607, 0x30489), navigation lists
  (0xA60A, 0xA715), next wave (0x2DBB6), what the radio says (its orders are written).

**Check** : `test_ai.py` : 87 functions on random battles, then the real fight of the first navigation point, the model alone : 0 gap.
`scripts/loop68_test.sh` : the 68030 against the model : the same functions, then flights (`FROM=fight` : that fight) : 0 gap.

## Missile lock, lead sight, weapons screen (`tools-py/wc/lock.py`, `instruments.py`, 68030 : `src/lock.i`, `src/instr.i`, drawing : `src/instr_draw.i`)
0xC144, each image of the front view, before the instruments :
- **Lock** `46CF` : -1 none, n steps left, 0 locked (the missile may go), below -1 jammed (10 to 40 steps, after a failure of the damaged computer
  `4692`, whose chance is level squared in 16). Counts (0xB376) while the target is an enemy less than 60 pixels from the centre. By missile :
  **10h Javelin** 12 steps, only from behind the target ; **12h Spiculum** 22 steps ; **13h torpedo** 300 steps, big ships only, target kept (L), and
  it must come nearer ; 11h Pilum and 0Fh Dart : no lock. An enemy with shields of 1000 : never.
- **Symbol** (picture 1 of `COCKPIT.VGA` 0) : turns round the target at 2 x n pixels (torpedo : n / 4), angle `46D1` + the player's rotations : it closes in
  on it. Locked : the box blinks, 1 image in 2. Not drawn when the target's picture is outside the windows.
- **Lead sight** (ITTS, 0xBE07, picture 5) : where to shoot, with the fastest gun ; only in ships that have it (`88D` = 1 ; the Ferret : 0), target kept (L)
  and in range of a gun. Less than 8 pixels from the centre : the sight becomes picture 4, the guns converge at the target's distance.
- **Light LOCK** (2) : not the player's lock : **a missile follows him** (0xC9E2) ; it blinks faster as it comes (500, 1000, 2000, 4000, 8000).
- **Weapons screen** 0x9E5F (first screen `B458`, mode 1) : missile, gun, outline of the ship (pictures `BD7A`, places `B132`) ; the missile fired goes up
  it (0x9D84). **Target screen** : its shields, three strengths (`COCKPIT.VGA` 4, `B3C2`) ; not in the Ferret. **Numbers of the shields** (fields 4, 5).
- **Two-screen cockpit** : `PCSHIP.V03` (fifth series) : 74 x 66 pixels at (56, 91) and (189, 91) ; the Ferret's : 74 x 63 at (122, 99).
- **Oddities of the original** : the symbol's angle goes beyond its table (0 to 359) ; black stays on the right of a shield's number after a wider one ; a
  light put out shows its own picture, not quite the cockpit's ; the hits' lights come on one image later than here (palette).
- **Left out** (message system 0x9268, two lines that blink, with the radio's stage) : MISSILE LOCKED, Need Lock, OUT OF RANGE, ITTS ENGAGED ; turrets ;
  sounds (5E8h a step, 5F0h locked), torpedo's music : noted in `asked`.

**Check** : `test_lock.py` : 2 300 random cases, 0 gap ; `STATE=lock test_instruments.py` : five flights of 600 steps, 0 pixel of the cockpit
(22.8 million per flight), 1 word at one step of seed 2 (71BC, number of ships in sight, just after a key L ; right again at the next image ; not explained) ; sight : only the messages and the brackets of the radio. `FROM=lock scripts/loop68_test.sh` : 500 steps of that fight,
the 68030 alone : 0 gap. `STATE=lock scripts/render_test.sh` : 507 images : the hits' lights, 1 image early, nothing else.
Known gap of the weapons' model (not of the lock) : `test_weapons.py 300 0 1 timers` : 1 case in 276, a chain of explosions started by the end of
a ship goes on longer than the original's, in a random battle.

## Sound (`tools-py/wc/music.py`, `adlib.py`, `flight.py`, `sounds.py` ; 68030 : `src/music.i`, `src/adlib.i`, `src/sounds.i`, `src/sound.i`, DSP : `src/opl.a56`)
- **Player** (segment 0x1207, WC1's with WC2's addresses, state A52C-A804 and DD42-DEC1) : Origin's MIDI sequencer (0x14ccc, 60 Hz),
  32 slots of sound effects on channels 2-9 by priority (0x13f4d ; stopped : 0x14324), pieces queued, faded, back to the one before.
  The card : `A52C` (2 the AdLib, driver `STRAX.DRV` block 1, timbres `WING2.TIM` block 1 ; 1 the Roland). General volume 200 of 256.
  The AdLib's drums : channels 10-26, one timbre each (0x15041).
- **Effects of the flight** (records of 8 bytes in the data segment from 540 : flags, program + 1, note, velocity, time, target note) :
  0x8548 play (record, volume, pan, id, priority), 0x8577 stop, 0x8595 at an object (volume by distance, pan by side, the object's number
  as id). Guns by class fired, hits (the player's : priority 10), explosions (a torpedo's : 26h), missiles, afterburner (5A0h, id 0,
  stopped at its end), throttle 558h, lock (step 5E8h, locked 5F0h, jammed 578h), keys of the screens 608h (pan by screen, `88E`, `890`),
  shield alarm 640h every 10 steps, engine of a ship passing near (0x8388 : record 2's note and time changed with the distance).
- **Music of the flight** (0x8293, each step, acts 1 step in 16 or when the piece is over ; `714` on, `712` a fight) : in a fight, 3 a missile
  after the player, 1 an enemy on his tail, 2 he is on his target's tail, else by the wear of his ship (0x7405 : 0, 5, 4) ; `718A` : the
  mission's own ; the fight ends with no enemy within 16 000. Calm : 2Fh if `7D52`, else by the order (0x8224 : 12h, 11h, 10h, Fh), home
  (Ch, Dh, Eh by the order carried out) ; an enemy in mode 4 or 8 starts the fight. A kill (0x817c) : 0Ah the last enemy, 9 or 6 (a few
  bars, then back), 8 the wingman, 7 / 0Bh a friend. Asked by 0x806d / 0x7efd : nothing if a piece waits or the same one plays.
- Without expanded memory (the bench, and the Falcon's choice) the game asks for a piece not loaded : a null pointer, that 0x151f1 refuses (0x15241).
- **Left out** : the explosion of an instrument (0xcf44, 618h), the screens' sounds (0xc505), take-off, landing, the radio's speech.

**Check** : `check_music.py -a -s tools-py/wc/scripts/shots.txt 6000` (intro, a flight that shoots, burns, locks : sequencer, effects and AdLib
driver against the original's calls and writes, 7 228 events) 0 gap ; `-6` (the 68030, its writes to the OPL2) 0 gap ;
`test_adlib.py -6` 0 gap ; `test_flight.py`, `test_loop.py`, `test_weapons.py`, `test_lock.py`, `test_instruments.py`, `test_ai.py` (`music`,
`music of a kill` : 500 cases) : the sounds and the pieces asked, 0 gap ; `scripts/loop68_test.sh` (their logs, `-DSOUND_LOG`) : 0 gap ;
`scripts/opl_test.sh` : 82 352 samples of the DSP against the model, 0 different.

## Radio and messages (found 2026-12-18)
- **Expanded memory changes the game** : `A92A` = EMS present (0x16cb7). The GOG copy runs with EMS (its DOSBox : `ems=true`), the bench
  without, unless `BENCH_EMS=1` (bench.py : EMS 4.0 driver, functions 40-48, frame E000, 960 pages ; a Sound Blaster at 220 : reset, 40, 14,
  D1, IRQ 5 at the end of each block ; `bench.speech` : the blocks played ; script `scripts/mission1_ems.txt`, the files being kept in EMS
  `until FILE` cannot work : fixed times, `until flight`). With EMS : the talking ship's **face** in the centre screen, its **speech**, **no
  text** ; the pilot's **hand** on the stick (not drawn without EMS) ; "Speech Enabled." `C9A8` (0x3b241 : a digital card `8B26`, EMS, the
  free memory, the card's test).
- **Message line** (0xc4bb = 0x73c:0x36fb, text far, colour, time) : one line at the top of the view, `894/896` the text, `B18C` its colour,
  `B17A` its time in steps (0x9a5f), -1 while a speech plays. Drawn 0x73c:0x2970 (0x718f), erased 0x29a8. Users : "OUT OF RANGE" (0xbf7d,
  20 steps), "ITTS ENGAGED" (0xc1d6), "MISSILE LOCKED" (A70), "Need Lock", damage ("Weapon destroyed", "Fuel tanks hit", "%s FIXD"),
  "Enemy near", "Capacitors Empty", the radio's text. 0xc4ea : the line cleared, `B17A` = -1.
- **Radio queue** (0xcc08, each step, nothing if `AE`) : a message asked out of turn (`7DA5` pilot, `7DA6` message : the pilot looked for in
  the 16 records of 60 bytes from 75CE, byte +3B) ; then for ships 1-9 (type >= 12) the message waiting in `6E96+i` (asked by 0xcb81,
  `weapons.radio`) -> 0xd278 (not if screen 1 is the comms one (4), `AE`, a view, or a talk on) -> **say** ; then, 1 time in 2 500
  (rnd(5000) > 4998), an enemy fighter in mode 8 or 4 (if 6E6E != 5 : 1 in 5) gets a taunt 19h or 1Ah, while nobody talks (`7B81` -1).
- **Say** (0x2add0 = overlay 0x1751 entry 0x3e, file 0x2a4a0 + 0x930 ; ship, message) : `7B81` ship, `7B85` its pilot (`6E8C+i`, -1 :
  nothing), `7B87` 0, `74C` 0 ; its face (with EMS : `VDU.V00` block = pilot, 0x2a4a0 -> `7B78`, block 1Ch the static -> `7B7C`) drawn frames 0
  then 1 in the centre screen (0xb46c, by `DED6`) with the sound of a screen (0xc505 : 1, 3, `8A87`, 17h, 1) ; with speech : block
  message of `COMMUNIC.Snn` (nn the pilot) if its size < `730/732` : 0xc4ea, played (0x88c2), `7B87` 1 ; else the text : block of
  `COMMUNIC.Tnn`, "%s: %Fs" (callsign `6EA0+2i` if `70E4+2i`, else "UNKNOWN"), its codes `$C $N $P $R` (0x2acba), shown for as many
  steps as characters (0x2ac91 -> 0xc4bb, colour `8A83`).
- **Speech** : `COMMUNIC.Snn` blocks of 8-bit unsigned PCM without header, played by the Sound Blaster's DMA (command 14h) at time constant
  A3h (0x8c4c) : **10 753 Hz** ; blocks of 4 000 bytes (`732`) in two buffers. `738` : blocks playing ; the talk ends (0x9a6a, each step)
  when it is 0 : faces of a ship in state 9 (dying) `74C` 1, else 0x2ac6a.
- **Face** (0xd068, each step) : `74C` 1-3 : the end (frames 0+5, then 0+6, then the static `7B7C`, then 0x2ac2d, 2 steps each) ; else
  every other step (`43C5` odd) while a pilot talks : a ship in state 9 with speech : frames by its damage `C406+2i` ; else rnd3(8, 1)
  -> `B376`, a mouth frame (0-4) drawn over frame 0 if < 5.
- **End of a talk** (0x2ac6a, overlay entry 0x25) : the screen's sound back, `7B81`, `7B83`, `7B85` -1, screen 1 given back if it was
  the face's (6), the message line cleared. 0x2ac2d (entry 0x89) : the same without the line.
- `COMMUNIC.Tnn` / `Snn` : 01 03 04 06 08 09 11 12 14-29 36 37 (pilots), `.YOU` / `.YU2` / `.YU3` : the player's orders (VID-COM menu,
  `C`). 4.4 MB of speech in all.
- **Drawing the line** (each image, 0x7139) : 0x7151 first erases the old one if `898:89A` (the text drawn last) differs from `894:896` (0xb768) ;
  then, the view drawn, 0x717a draws it (0xb730 -> 0xb530) if `894` is not 0. Box : x0 = `754` (18), y0 = `756` (14), x1 = 0x13F - x0,
  y1 = y0 + 0x3C ; wrapped every (x1 - x0) // 6 = 47 characters in a buffer of 0x200 bytes where the copy (at 0) and the text (at 0x52)
  overlap the frame's words (space 0xA4, y 0xA6 = y0 + `B20`, per 0xA8, k 0xAA, little-endian) : a long text is cut where those words say
  (`radio.wrapped`) ; layout 0x15626 mode 2 (centred lines), characters 0x15928 (wrapped at x1, drawn if y + high <= y1). Font : `FONTS.FNT`
  block 1 (8 lines), background transparent. Into the view's bitmap, not the screen.
- **Erasing it** (0xb768, if `918` : a band saved) : the old text drawn again in colour `8A91` (248), then the 8 lines saved when it was
  drawn (0xb6d0, 320 x 8 from y0 + `B20`) put back (0xb6ff) : a text of several lines leaves holes of colour 248 in the cockpit's lines below
  the band, until the cockpit is drawn again. Words longer than the box : the characters pile up at its end (no real text has one).
- Checks (2026-12-18) : `test_instruments.py` with `LINES=1` (random texts of 1 to 6 lines, colours 15 and 71, at C246 : 0 pixel over 459
  images), `STATE=fight` (58 lines) ; `scripts/loop68_test.sh` : `rd_queue`, `rd_say`, `rd_ask`, `rd_tick`, `rd_face`, `rd_talk_end` and
  the flight, texts compared ; `scripts/render_test.sh ... 3` and `STATE=lock` : the line on the original's screen (its text at C246 of the
  state), the same pixels. Speech : `scripts/sound.sh FIGHT.PRG 1500` : Shadow's block 3 of `COMMUNIC.S11` found in the recording (0.85
  correlated, its rate right). Faces : by captures against the EMS bench's (not to the pixel yet).
- Found on the way, not explained : `scripts/loop68_test.sh 40 300 11` : 1 case of `fire` (28 : two objects made in another order) and 1 of
  `objects` (27 : positions) differ between the 68030 and the model ; neither changed with the radio, seed 11 never run before.
- Brackets (2026-12-18) : `scripts/render_test.sh 600 3 2 3` : 9 images with a ship that talks, the same pixels (the ship that talks at the sight's
  time : in the head of each state) ; `STATE=lock` : 16 ; `test_instruments.py` (`STATE=fight`, `lock`) : 0 pixel of the sight. Left : 1 pixel, the image
  after a line ends (the original puts back the band saved under it : a newer star in it wiped, as the holes above).
- The pilot's hand (EMS) : below, "The pilot's hand". The player's orders : VID-COM, below.

## Messages of the screens : damage and warnings (`radio.py`, 68030 : `src/radio.i`, drawing : `src/radio_draw.i` ; found 2026-12-18)
- **A field per screen**, 15 bytes : `B200` (screen 0, the weapons screen), `B20F` (screen 1, the centre one) : +0 the text's context (`B424`, `B446` :
  the screen's), +2 x, +4 y, +6 colour, +8 colour now, +A blinks left (byte, -1 : for ever), +B text (far ; 0 : none). The weapons screen's text is
  copied to `B1D7`.
- **0x9c15** (text, colour, blinks) : nothing if screen 0 has no mode ; the field cleared first if it has a text, the text copied to `B1D7`, set
  (0x9268) at x = `B45C`, y = `B462` - 6 (the screen's last line). **0x92de** : the same on the centre screen (`B470`, `B476`) ; 0x9300 : only if the
  text differs (no caller).
- **0x90f7** (shown, each image) : nothing out of the front view ; the colour now black when (`D130` / 40) mod 3 = 0 (`D130` : the 60 Hz clock), else
  the colour ; a blink less each time it turns black ; none left : black. Drawn by 0x7c82 (layout 0x15626 mode 2 : centred in the screen's box), the
  characters on black. -> 1 if black. **0x91c4** (cleared) : blinks 0, drawn in black, text 0 ; the weapons screen drawn again (0x9e5f) if front view and
  screen 0 in mode 1. **0x92af** : shown ; cleared once black with no blink left. In 0xd428 (front view, each image) : screen 0 : 0x92af unless it has
  no mode (then its text dropped) ; screen 1 : the same, its text also dropped in the face's mode (6). Pushing or popping a screen's mode clears its field.
- **The messages** : "%s HIT" (0x9c63, a system of the player damaged, if screen 0 shows the weapons or the damage : `79D6` the systems' names, colour
  `8A86`, 5 blinks) ; "Weapon destroyed" (0x2d881, `8A86`, 8) ; "Fuel tanks hit" (0x2d993, 8) ; "%s FIXD" (0x2d9e2, repaired, 8) ; "Need Lock" (0x2f8a8,
  a guided missile fired without lock, screen 0 in mode 1, `8A85`, 3). On the centre screen : "Enemy near", "Capacitors Empty" (0x3075d, the autopilot
  refused : not in the port). "%d Unit%c Damaged" : the damage screen's own drawing (not in the port). "MISSILE LOCKED" (`A70`) : not used. The keys of
  the message line (video images, missile camera, "Dynamic Intelligence") : not in the port.
- The longest text (72 pixels) fits in both screens (73, 74) : always one line.
- In the port : `D130` advanced by 4 at each step (the original's interrupt). Drawn over the kept screen, which is copied again at the next image (as the
  missile that leaves). A cockpit without the weapons screen (`B45C` = -99, the Ferret) : not drawn (the original draws it out of the screen).
- Checks (2026-12-18) : `test_messages.py 300` (0x9c15, 0x92de, 0x92af, 0x91c4, 0x9c63, 0x2d9e2 on random fields, the whole data segment : 0 gap ;
  0x9bce, the screens' interference, taken out) ; `test_instruments.py` (fields and `B1D7` compared, the screens' last line no longer left out) :
  `STATE=lock` 104 images with a message, `STATE=fight` 25 : 0 word, 0 pixel (a word left out when the clock passes a blink during 0xd584) ;
  `scripts/loop68_test.sh` : `message weapons`, `system`, `field`, `blank` and the flights (`FROM=lock` too) : 0 gap ; `STATE=lock scripts/render_test.sh
  600 3 2 3` : 32 images with a message, the screens the same.
- Found on the way : the pilots' records (`75CE`, 60 bytes) are 17, not 21 : the 18th would be the systems' names (`state68.py`).

## A new wave : a fighter loaded into a class (found 2026-12-18)
- **0x312fd** (file `a6`, kind `a8`, type `a10`, class `a12`) : for a fighter (type 0Bh, 0Ch) it reads `SHIP.Vnn` : block 3 = the class's record
  (243 bytes, at `14BC` + 243 x class), block 0 = its images (record + EB), block 1 = its picture on the target screen (+ EF), block 2 = its table of
  engine flames (+ 2E), with EMS block 4 too ; `45BB` + 22 x class : the file. The ships of the class are then given the images (`4A24`).
- Seen in `STATE=lock scripts/render_test.sh 600 3 2 3` : the Drakhri (`SHIP.V06`) destroyed, the next wave brings Jalkehi (`SHIP.V07`) into class 1 at
  image 136 ; the 68030 still drew the Drakhri's pictures (41 205 pixels, looking like a reddish ship).
- The 13 fighter files (`SHIP.V00`-`V10`, `V36`, `V41`, `V50`) : 5 blocks, the record's word + 14h = 12, + 16h = the file's own number. The big ships
  (type 13 and more) : another path of 0x312fd ("Sectors and waves").
- In the port : a fighter's class (0 to 6, + 14h = 12) finds its images, target picture and flames **by its file** (+ 16h), not by its class :
  `loop.fighter_file`, `ship_block`, `flame_table` ; 68030 `fighter_file` (`loop.i`), `P_SHIPS` (images and target picture per file : the state's
  fighters and those of the mission's sectors : `make_fly.mission_files`), `flames_data` (a long per class, then per file : all 13 fighters' tables, 17.5 KB). The loading itself (the record
  from the file when a wave arrives) : with the missions.
- Checks : `STATE=lock scripts/render_test.sh 600 3 2 3` : 78 pixels left (1 known, 77 the hits' light at image 160) ; `test_loop.py` flames 0 gap ;
  `test_instruments.py` (`lock`, `fight`) 0 ; `test_ai.py` 0 ; `scripts/loop68_test.sh` (and `FROM=lock`) 0 ; the other renders as before.

## Sectors and waves (`tools-py/wc/mission.py`, 68030 : `src/mission.i` ; found 2026-12-18)
- **Sectors** : 10 records of 101 bytes at `71DC`. +1E : wave number (1 : the first, there now ; FF : done) ; +1F : position (3 longs) ; +2B :
  radius (word) ; +2D : group (`C5F8`) ; +2F/+30 : four pairs (wave, sector : the wave number given to that sector when this one is entered) ;
  +37 : three events of 3 bytes (kind, a, b) ; +3F : 3 class files (words), +45 : their types, +4B : their kinds (641E) ; +51 : 10 pilots (words).
  `441C` : the sector we are in, `441E` : its next wave (-1 : none).
- **Pilots** : records of 60 bytes at `75CE`. +13 : own file (not seen) ; +14 : class file ; +15 : kind (word) ; +17 : side ; +19 : 7170 ;
  +1B : order ; +1D : sector ; +1E : place in it ; +2A, +2C, +2E : yaw, pitch, roll ; +30 : place in the formation ; +31 : speed ; +35 : the
  pilot's order (6E6E) ; +37 : gone (3) ; +38 : his leader (pilot) ; +39 : formation (tables of words at `7DA7` : 8 x 8 places) ; +3A : who ;
  +3B : intel number (6E8C : also the face).
- **Entering a sector** (0x32021, every 32 steps by 0x726b/0x722b : the first sector of wave 1, of the player's group, whose radius holds
  him) : its events (0x31ea5), its next wave, the ships of the last sector taken out (destroyed if seen), the areas' objects taken out (0x43118),
  its classes loaded (0x31da8), its pilots' ships made (0x327fd), the waves of other sectors set, the navigation points (0xa253, 0xa683), no
  target (0x306e7), the screens' messages cleared (0x9241).
- **Next wave** (0x32306) : sector `441C + 441E - 1` must have wave `441E` ; its events, classes, ships ; each placed at random 5000 to 10000
  around the player, away from the others (0x322ca, 0x32244). Called by **the end of a wave** (0x2dbb6) : after a ship's death (0x2dc86) and
  when no enemy is near (0x407f4), if no enemy fighter is left : the navigation point of kind 5 done (0x2db50), the pending event, the next wave.
- **Classes** (0x31da8, 0x312fd, 0x3196e) : 5 slots at `45BB` (22 bytes : file, kind, type, far pointers : images, flames, picture, pieces).
  A fighter : `SHIP.Vnn` block 3 = record, 0 = images, 2 = flames, 1 = picture (4 : the wreck's pieces, with EMS). A big ship : block 26h =
  record, 25h = picture, 28h = flames ; 0 to 24h : its views (one in memory). Asteroids (kind 5) : `OBJECTS.VGA` 10h, 11h ; mines (6) : Fh ;
  kind 3Dh : 13h ; kind 2Ch : `PILOTANM.VGA` 2.
- **A pilot's ship** (0x327fd, 0x324d3) : the class slot of its file (0x2bf7c with 1), its place (0x30b10), axes, side, speed, orders, its
  formation (0x323e3), the clock of its decisions (0x3279b), its AI record (0x3298c) : `INTEL.nnn` (pilot +3B, order 5) or `INTELSHP.nnn` (its
  file, order < 5), 81 bytes at `C9EE` + 81 x style (6E46 ; 6E5A : the file it came from, shared) ; block 1 : 12 bytes at `717E` for the
  wingman (and his face), else its words 8 and 10 -> `718A`, `C53C`/`C552`. Kinds 5 and 6 : an area (20 bytes at `4429`, 7 at most) ; its
  objects : below.
- **Events** (0x31ea5) : kind 0 : the AI record of a ship from `ALTINT.nnn` ; 1 : an event pending (`7D9A`, counters `7D9B`-`7DA3`), its script
  40 steps after the wave ends (0x5c1d) ; 2 : `7DA5`, `7DA6`. Scripts (0x52fc3) : talks, and 75h : the end of the flight (`B0`) ; left out but 75h.
- **A register of the caller** : for an area (kinds 5, 6) 0x327fd returns the caller's `di`, which 0x32306 passes on to 0x322ca : that object is
  then placed at random (0x2dc86 : its number of sparks ; 0x407f4 : 1). Kept, in the model and the 68030.
- Checks : `test_mission.py` (entering every sector, from the start and from the LOCK fight ; the next wave ; the end of a wave ; journeys
  through the mission in the original's own flight) 0 gap ; `ONLY=mission scripts/loop68_test.sh` (and `FROM=lock`) 0.

## Areas of asteroids and mines (`tools-py/wc/fields.py`, 68030 : `src/fields.i` ; found 2026-12-18)
- WC1's (`asteroids.py`, overlay 0x48610) moved to the overlay 0x42f60 ; each function compared with WC2's listing. An area (0x43a43) : 20
  bytes at `4429` (+0 kind 5 asteroids / 6 mines, +2 centre, +E and +10 radius : the pilot's speed + 3000, +12 his order), `4427` their
  number. `44C9` : the area the player is in (its address), `44CD` : 20 places (objects, -1 free), `8FB2` : objects of the areas, `8FB0` :
  the player's speed, `44CB` : the credits' field (the camera's ; not here).
- **Every 16 steps** (0x43a8b, from 0x5c86) : not in an area : the first whose radius + 10CCh holds the player is entered (0x43a16 : its
  old objects out, three new ones in places 1 to 3) ; in one : left when he is out of it (0x43118 : its objects taken out, 0x430e6).
- **Each image** (the scenery 0x48b27, if `44C9` and not `8FCB`) : the dust put back no more (0x43819 : type 4 -> 0) ; then 0x439ae : the
  player's speed ; each place followed one image in 20 (0x438cf, `43C5` % 20) : out beyond 10CCh (not seen : 10CCh to C1Ch as the speed
  goes from 0 to 20), a mine seen, deeper than 5DCh and slower than 20 rushes at where the player will be (0x43838) ; a free place : a new
  object when random(D7h) < speed + 30.
- **A new object** (0x437c6) : a free object (0xf1f9), its place (0x435e4 : the player's axes turned by -20..20 and -35..35 degrees at
  random, + 10 x his pitch and yaw ; at BEAh ahead ; beyond 3000 from him and inside the area ; "ahead" : in the front view's cone `84B` /
  `84C` with 60 %, other views 5 to 20 degrees with 30 %), then 0x432d1 : an asteroid (classes 16h + random(5)) or a mine (15h, towards the
  player, speed 2, its place to a multiple of 200 : the low words) ; ahead : towards where the player will be in `84A` + random steps,
  speed to meet him there ; else towards the centre, its axes turned (0x43175), speed 0 (20 %) or 10 to 20 ; none with an enemy within
  3E80h ; moved back by up to 1000 along its front (0x5DC for kind 5 : never, the class is compared).
- The asteroids' splinters (class 1Ch, 0x42fdc) take the images of class 16h (`2A89` = its record + EBh) : none outside an area.
- **A word after the table of maximum speeds** : the bounce of a ship and an asteroid (`w_bounce`) reads `7030 + 2 j` for the asteroid j
  (objects 10 to 66) : words of other arrays, some of bytes : in the 68030 those are in the PC's order (`state68.VMAX_PC`).
- Checks : `test_mission.py 10 3 field` (journeys in the original's flight in mission 1's area, 0x43a8b and the scenery caught ; chains of
  40 images, asteroids and mines ; 0x43a8b around the areas) 0 gap ; `ONLY=areas scripts/loop68_test.sh`, `ONLY=scenery` 0 ;
  `FIELD=1 scripts/render_test.sh` (the original flown into the area) 0 pixel.

## Scripts of the missions = in-flight scenes (`tools-py/wc/scene.py` ; found 2026-12-18 ; the VM : `scenevm.py`, 2026-12-19)
- A sector's event of kind 1 (a, b) : `script(a)` = 0x52fc3(a, 1) (40 steps after the wave, or at once). 75h : the end of the flight
  (`B0`). Any other number : the flight saved (`TEMPGLOB.000`), the gameflow's globals (far pointer `CF3A`) : var 2 = 1000, var 3 = the
  number, vars 0Ch/0Dh = `467F`/`4681` ; the gameflow's scene (`GAMEFLOW.S00`, SCNE `_tester`) run by 0x524d7 ; then the flight reloaded
  (cockpit, objects, ships) and `B0` = var 9 (the end of the flight if set).
- **The gameflow** (var 2 = 1000) maps the number to a scene (op 89h n) : 1 -> 151 (a wingman launching : `LAUNCH.V00`, `WINGMAN.V00`), 2
  -> 54 (a Kilrathi capital ship : `MIDGAME.V00`), 25-49 -> 121, 50-74 -> 159/160, 100-133 -> a scene each with var 4 (2, 3 ...),
  300-399, 500-524, 1000, 2000, 5000 ; other numbers (0 in mission 1's first sector, 3, 8) : nothing (the screen black ~1 s, the flight
  reloaded). The scenes are those of the whole game (`INCIDENT.Snn`, `SERIES.Snn`, `CAMPAIGN.Snn`), the same engine as the base's and the
  story's : a full screen, 320x200, its own palette (`BRIEF.PAL`), sprites, planes, sequences, text, speech and music.
- **Files** : IFF, FORM CSCP : FORM SHAP (FILE : images), FORM FILM (FILE : where the symbols marked -1 come from, `series.s00`), then FORMs
  SPRT (8 slots and `__ship__`), PLNE (`backdrop`), SEQU (routines : removeall, showslot, setupmediumslot, talking, vidit, printit ...),
  SCNE (`doit`), each a FORM SCRP : OFST (count, count longs : entries, relative to 2 + 4 (count - 1) ; -1 imported) and SYMB (names).
- **The VM** : 0x4d320(kind si 0-3 : sprite, plane, sequence, scene ; far pointer to the ip), one op per pass (0x4d5f4), handlers at cs:51D0
  of the overlay 0x4ab30 (0xBA ops, 178 handlers ; 11 KB). An expression stack of words (bp-1Ch..bp-0Eh : pop 0x4d27c, push 0x4d2cd) ;
  ops 0-0Dh arithmetic and logic, 0Eh jmp, 0Fh jz, 10h-16h jnz (relative words from the operand), 17h-1Ch comparisons (1Bh =, 1Ah >=,
  1Ch <> ...), 23h yield (the ip kept, back to the engine), 24h/25h push a byte/word, 26h/28h load/store a variable (index : bytes FFh added,
  then one), 27h/29h the same indexed, 2Ch-3Ch the current object's fields pushed, 3Eh-4Eh set, 77h a file, 78h-7Bh images, 88h wait, 89h
  play a scene, B9h a value to the engine ; 72h, 73h, 76h, A0h : none (an error message). `scene.py FILE [BLOCK]` disassembles : 1074 of the
  1077 scripts of all the `.Snn` files decode to their end (the 3 others : a jump after an op 89h, never reached).
- Cost (incident 1, bench) : 28 000 ops of the VM, the engine's overlay 0x4ab30 (22 KB, 637 blocks run) and 0x50550 (5.5 KB), drawing in
  code that is found more than once. `scene_trace.py N` : each op of the VM while the original plays incident N.

## The scene VM (`tools-py/wc/scenevm.py`, `test_scenevm.py` ; 2026-12-19)
- **Which scripts the campaign runs** (`MODULE.000` block 1 : 64 x 10 sector records of 101 bytes, the events +37) : 100-107, 112-115,
  118, 119, 130-133, 144, 161, 230, 249 (and 117 = 75h : the end of the flight, 114 ; 14, 131 : others) ; SO1 (`MODULE.001`) 200-209,
  SO2 (`MODULE.002`) 210-215. They are the gameflow's (var 2 = 1000) : its scene plays the script's scene (op 89h) inside its own.
- **0x4d320(si, far pointer to the ip)** : one call runs one object's script until a yield (23h : the ip kept, returns 0 ; 44h / AAh :
  a sprite's / plane's wait, returns the flag bp-0C) ; the frame : bp-2/-4 the ip, -0B the flag "jz/jnz as written" (B8h sets it), -0C
  (22h clears it), -0E the stack's pointer (near, SS = DS ; words from bp-1E down to bp-30). Before each op (0x4d408) : 93DB (the end
  asked) -> 93DA (skip) ; not skipping : an input event (0x120cd, 0x1168b, 0x12330(4) : kinds 2-6 -> 9618 ; a key : the scene skipped,
  93DA) ; a sequence (si 2) : its wait (+17) over when the clock (D130, long) passes +19 (long) + +17.
- **Skipping** (93DA, or 93D7) : jz taken / jnz not (unless bp-0B), waits and images not done, lines not said.
- **Objects** : the current sprite / plane / sequence = far pointers 93F5 / 93F9 / 93FD (ops 1Fh-21h : byte n -> the file's table
  (0x4b300 : the list 9D0E / 9D12 / 9D16 of the files loaded, the one of the level 950B ; +26 the table) -> the objects' table 93C6 /
  93CA / 93CE) ; fields pushed and set by ops 2Ch-68h (sprite : +0, +1 bytes, +4 kind, +A, +C count, +E frame, +1C, +22, +2B-+35, +28-+2A
  ; plane : +0, +1, +14-+16 bytes, +17-+21, +25 ; sequence +0) ; 70h / 71h a sequence's locals (far pointer +13, byte index).
- **Variables** : the far pointer CF3A (the gameflow's globals : 26h/28h by number, 27h/29h indexed).
- **Ops that call the engine** (the model asks them : `Mem.call`, the test checks them and their arguments) : 6Bh the sequence's wait,
  7Ch an image shown (waits for CE04 = the last + 9407 ticks ; 0x4b3ea the scene drawn, 0x4c517), 77h a shapes file (0x5081e), 78h a
  sprite's images (0x4ff76, kind 4 : 0x4cb1a), 6Dh a sprite shown (0x4c9ee, 0x4c24f), 6Eh a shape at x, y (0x4afb7), 79h a byte to a
  buffer, 7Fh the picture's window (from line n : B3F8, CF5E), 81h a colour (CEEA), 82h a font, 83h a palette faded (0x4b4aa), 84h /
  91h / 98h the sound effects (FX.000, effect n : 0x13f4d, all stopped), A2h / B0h the speech (a line into a slot, said), 88h a sequence run (0x4c704 : its own loop of 0x4d320(2) and images), 89h a scene
  (0x4ff76(0, n), level + 1, 0x5110f, ..., 0x4c023 : 0x4d320(3) on its scene), 93h 0x4b626, 96h 0x4cf5a, 99h / 9Ah / ADh images freed,
  B2h 0x154cc, B9h a log line (9512 : none).
- **What the engine does for a script** (script 100, the original, 2 400 ticks : 143 847 ops) : 316 images (0x4b3ea + 0x4c517), 3 116
  sequence turns (0x4c704), 712 plane turns (0x4c8e1, 0x4c470), 156 sprite turns (0x4c9ee, 0x4c24f), 200 images loaded (0x4ff76), 1 563
  freed (0x5024d), 3 scenes (0x4c023), 135 095 input polls (0x120cd : a wait polls). A sprite is drawn by the far pointer DF16 (the screen
  B3F8, x, y, its images, frame, rotation 0-359, size 0-4000h, mirrors), a plane (0x4c470) the same way ; the image copied by DEE6.
- `test_scenevm.py [N...]` : the original plays script N (as `mission.script`) ; each op of each call of 0x4d320 (nested ones : a stack
  of frames) : the model from the memory before it, its writes against the original's from one dispatch to the next ; the engine's calls
  masked (their writes given to the model as their results), the interrupts' writes ignored (the PC out of the VM, the clock).

## The scene engine (`tools-py/wc/sceneeng.py`, `test_sceneeng.py`, `test_scenedraw.py` ; 2026-12-19)
- **What a mission's scene shows** (script 100) : a full-screen cutscene (the window 320 x 126 shown at line 24 of the VGA screen :
  Maverick's ship, then a pilot in his cockpit), a subtitle under it (x 16-303, lines 150-199), then the cockpit answering, then the flight
  again. The colours : the flight's palette (no DAC write by the scene ; 0x4b4aa only checks a palette resource named by CF72 : kind 4).
- **The objects' turns** (0 gaps against the original on the 22 campaign scripts : ~98 000 sprite drawings) :
  0x4c704 a sequence (`sequence_run`) : its text set up once (0x4c57b, 0x4c5b1 the string into CED2 ; no voice playing (0x4af91) : printed
  by 0x15c76) ; then each image : the wait for CE04 (the clock read until then), B2 = 0, its script (0x4d320 kind 2) ; its planes' turns
  (0x4c8e1, the count re-read each time), their drawing (0x4c470), 0x4b4aa, the image shown (0x4b3ea), the subtitle (0x4c517), CE04 =
  the clock + 9407 ; again while the script did not end it (al 0) ; 950B the sequence's level (+1D) meanwhile.
  0x4c8e1 a plane (`plane_run`) : its wait (+25, a word of ticks from the long +27 ; the clock's high word, then the low one) ; else its
  script (kind 1) ; its sprites' turns (0x4c9ee), its speeds +14-+16 added to +17-+1B. 0x4c9ee a sprite (`sprite_run`) : its count down
  (+22) or its wait (+1C) ; else 0x4cad4 (+3 >= 0), its script (kind 0), its speeds +28-+2A added to +2B-+2F. 0x4c470 a plane drawn :
  963C = the plane, its sprites drawn (0x4c24f). 0x4c24f a sprite drawn (`sprite_show`) : x, y, angle, size, flags + its plane's (+17,
  +19, +1D, +1F, flags xored) ; angle mod 360, size 0-4000h ; flags bit 0 : mirrors made here (x = 320 - x, y = 200 - y) ; kinds 0 / 2 :
  frames +A and +A + +E + 1 (a picture and its overlay), 1 / 3 : +A + +E, 4 : +E - +37 (then CF72/CF74 = +43/+45, 0x4cc2c).
- **The drawing** (`test_scenedraw.py` : every call against the models, 0 wrong) : the sprites by SUPERTM.DRV's scaler (DF16 = entry
  0x15e9, `scale.draw` : sizes 100h, C0h, 80h, 40h, mirrors 10h ; no rotation seen), into the window B3F8 (its table of lines : only its
  126 lines) ; TM.DRV block 0 : 0x1930 (DEEA) a window filled with a colour, 0x1990 (DEE6) a window copied (from the source's corner to
  the destination's, the smaller width and height) : B3F8 -> CE08 (the screen, A000) each image ; the subtitle : CF5E (a buffer 288 x
  37) -> CF0E (the screen's subtitle box) moved down to centre the text's height ; the text printed once in CF5E ("%s%P" in the text
  context CE40 : `radio.layout` mode 2 with its font, colour 96h, background 0 : the radio line's code).
- `test_sceneeng.py [N...]` : each call of a modelled engine function is a unit : the memory before it, its calls (every call site of the
  overlay, DF16 / DEE6) masked until they return, its clock reads ; the model at its return against the original's writes and calls.
  A frame past the end of a sprite's collection : the scaler draws nothing (script 112). All 22 campaign scripts : 0 wrong pixels.
- **0x4d320 whole** (`sceneeng.vm_run`) : the frame (bp-2/-4 the ip from where +8 points ; an ip 0 : an error), -0B and -0C = 1, the
  stack empty (bp-1C) ; no current sprite, plane or sequence (93F5, 93F9, 93FD) : the first of its file's table (0x4b300 at 9D0E / 9D12
  / 9D16, its +26 table, its objects' table 93C6 / 93CA / 93CE) ; the head (0x4d408 = overlay 0x28d8) ; the ops till a yield (al).
  Script 100 : 7 236 runs, 0 gaps.
- **The clock, read by read** : the original reads the clock word by word (D132, then D130) : 7C waits by reading both words until
  the next image's time (CE04), then reads both again for the next one ; 7E reads both words at its start (after the pop) and at each turn
  of its loop ; 44 / AA read both ; 6B (the end of the last wait) and the head of a sequence read D132, and D130 only when the high words
  are equal. `scenevm.clock_pair` / `clock_cmp` read them so (`Mem.clock_word`) : a run of several ops replays the original's reads in
  turn ; a wait whose reads are all used : not modelled (`spent`), never a loop for ever.
- **The engine's helpers** (`sceneeng.py`, 0 gaps on scripts 100, 105, 2) : 0x158b0 the text context A83A set ; 0x4c4ed a window
  filled (DEEA) with a colour's byte (mode 0Dh : through the table 9409) ; 0x4c57b the context's window filled with its background,
  its x, y = the window's x0, y0 (the colour pushed with the caller's ah : compared on its low byte, `scenevm.LowByte`) ; 0x4c5b1 a
  string expanded (memset 0x586d0 of 100h bytes, then '@' the number CEDA, 85h / 86h / 89h the strings 9658 / 9640 / 9670, 87h / 88h
  the gameflow's numbers +6C / +6E (itoa 0x38d5 into its locals, copied by 0x58710 : to the end's 0), 8Ah and above : a byte skipped ;
  its source pointer incremented in its argument) ; 0x4b3ab the sprites' drawn counts (+2) and 93B1 cleared ; 0x4af91 a voice
  playing (the 8 far pointers CF3E) ; 0x4b4aa the palette resource CF72 checked (FORM "PAL " (0x50668), CMAP of 256 x 3 bytes, else
  the fatal message 984B), freed if asked : no DAC here ; 0x4cad4 a sprite's kind handler (the far pointer 93DC + 4 x its byte +3 :
  `lcall [bp-4]`, named 93DC by the harness, `test_sceneeng.BP_CALLS`).
- **The rest the scenes call** (`CALLS=1 test_scenevm.py 100 105 113 2`, per script) : the input polls (0x120cd ~135 000 : the head's,
  0x1168b, 0x12330, 0x1206c : "The scenes' input" below), images loaded (0x4ff76 ~200 : the
  resource read from the files, 0x1361a) and freed (0x5024d ~1 500), the heap (0x5081e, 0x50550, 0x501a5), sound effects (0x13f4d), and
  rare ones : 0x4b161, 0x4afb7, 0x4acf2, 0x4c0ca, 0x4d09b / 0x4d0bb, 0x51a7c, 0x4b135, 0x4b626, 0x4cf5a, 0x1436f, 0x14e8b, 0x153f0,
  0x154cc, 0x4aee4, 0x4b7fc, 0x4b9be, 0x4bb30, 0x4b587, 0x4c023 (a scene run), 0x4cb1a / 0x4cc2c (kind 4's images).
- **Harness notes** : the VM's helpers (0x4d27c pop, 0x4d2cd push : their bounds normalised by 0x588b0, 0x4b300, 0x4b2c0) are inline
  with their own calls (`BODIES`) ; random3 (0x16ac7, linear 1d3c7) calls its generator at 1d3aa, before its start : its writes (A904)
  are the unit's (`rnd3`), as in `test_scenevm.py`.

## The scenes' input (`tools-py/wc/sceneinput.py`, `scenevm.events` / `head` ; 2026-12-20)
- **The event queue** (DS) : a ring of 20 records of 16 bytes from D12E to CFE6, CFE4 the oldest, CFEA the next free, D11E the count.
  A record : +0 the kind (4 a key down, 5 up, 6 repeated ; 1 / 2 a button down / up ; 3 the mouse moved), +2 the character, +4 the scan
  code, +6 / +8 the clock, +A the shift state (D148), +C / +E the mouse (through A328). 0x119f0 (ax, cx, dx) adds one (full : over
  the oldest) ; 0x1206c empties it ; 0x12330 (kind) finds the first of a kind, or 0. 1801:1BC (linear 181CC) : busy.
- **0x120cd (mask)** : the queue emptied, then, every A316 ticks (A354), the drivers of the mask (2 D124 the keyboard's, 1 D13A, 4 D112,
  8 D10E at its own rate) : 1 ; else 0. So an event lives from one poll to the next. 0x1168b : the drivers put back when CFE2 or CFE8.
- **The keyboard's driver** (0x11b00, from the states the interrupt 0x1180e leaves at D184, one a key) : down 4, held 6, up 5 ; 1Bh
  also sets 1801:1BA (linear 181CA). A key pressed and released between two polls : its release only. Enter is also a button, the
  arrows move the mouse. (The bench : `KEYS=tick:name[:held]`, 4 ticks by default : often such a tap.)
- **In a scene** (0x4d43c, at the head of the VM when a poll answers) : scan codes 2-6 : 9618 = 0, 2, 4, 6, 8 ; 11h and 19h : debug ; else,
  W[738] 0, a key down or a button down : 0x4cb80, 0x4b626(-1), then Escape (1801:1BA) : 0x4bdc8, 9619 = 0, the scene ends (the run
  returns 0) ; another key : 0x4b28a (waits for a release), CF86, 9616, 9614 = 0, 93DA = 1 : skipping, the next image now ; a release
  while skipping : 93DA = 0.
- **Harness** : Unicorn translates a block once : the resident code, run before the test, kept none of its hooks (no block, no read
  seen) : `ctl_remove_cache` at the start of `test_sceneeng.Run`.

## The scenes' images and their memory (`tools-py/wc/sceneheap.py`, 68030 : `src/sceneheap.i` ; 2026-12-20)
- **The far heap** : one area, linear, from L[DF50], L[DF54] bytes ; at its end a table of 8-byte records in the order of the addresses, which
  grows down : L[DF58] the first. A record : +0 the address, +4 the size (20 bits), then the high bits : 80000000 used, 10000000 aligned
  on 2, 20000000 on 16, 40000000 a mark (flag 10h). W[A92E] : the records the last free block has given room for (8 bytes each time).
- **0x18351 (size long, flags)** : W[A92C] 0 : the heap made first (0x17757, not modelled) ; flag 4 : the EMS heap (none : W[A92A] 0 -> 0), 8 : then
  this one ; 0x17c54 : the first free block large enough from the low addresses ; 20h : 0x178fb, from the high ones, taken at the block's
  end ; 1 / 2 : size + 1 / + 15, the address rounded up. A block that would cross the far pointer L[A934] : 0 returned, and the block
  stays taken. 0x18426 (far pointer, anywhere in the block) : freed, joined with the next then the previous free one (0x174d3).
  0x50550 (the address of a far pointer) : freed (segment = DS : the near heap, 0x508d), the pointer 0. 0x5081e (name, flags, size,
  count long) : cleared ; none : the fatal message 9D42.
- **0x1361a (work buffer, flags, destination, block, file name)** : a block of a file -> its far pointer, also at DD34 ; the block's flags & 3Fh 0
  or C0h : raw ; else LZW. No destination : allocated. 0 : W[A51A] = 3 no such block, 4 no memory, 8 an empty block. In the game's 321
  block files : flags E0, C1, FF (raw) and 20 (LZW, 70 blocks, 57 311 bytes packed at most, 64 640 unpacked).
- **0x4ff76 (mode, n, resource record)** : resource n, read once, its pointer kept in the record's table (+10h). The record : +0 the level, +2 the
  count, +4 far : the file of each (a byte), +8 far : its block (a byte), +0Ch far : the files' names, +14h the next one. Mode 2 (speech) : the
  extension's first letter A (W[A52C] 2) or R ; A without the block : R. W[93D8] : the heap's flags for this image, 40h after it (40h :
  a failure is fatal ; 4 without EMS : nothing read).
- **0x5024d (n, record)** : resource n freed, and +6 of each of the 128 sprites (L[93C6]) that had it. **0x501a5 (sprite)** : its images freed unless
  another sprite has them, in the record of its own level (+47h ; 0x4ced1 finds the block's place in the table), +6 = 0.
- **Harness** : DOS's reads are written by the bench, unseen by Unicorn's hooks : a block's contents are compared through the model's writes. What lies in a
  free block is not compared, nor the files' and the LZW's private words of DS.
- **Checks, 0 gaps** : `test_sceneeng.py` on scripts 2, 100, 101, 105, 113 (`ONLY=18351,18426,50550,5081e,1361a,4ff76,5024d,501a5,4ced1`) : 0x18351
  2 080 calls, 0x18426 823, 0x50550 6 623, 0x5081e 1 886, 0x1361a 181, 0x4ff76 633, 0x5024d 5 088, 0x501a5 51, 0x4ced1 50. `test_sceneheap.py [N [SEED]]` :
  the original's heap called with 3 000 random allocations and frees (every flag, memory full, table full, guard), and the images' functions
  on 17 records made here, for what the scenes do not show (speech A and R, empty blocks, an image shared by sprites).
- The C library's memset and copies, called by a helper, are known by their first bytes (`LIBRARY`) : else their writes pass for an interrupt's and
  are missing from the records of the calls around (the model, which reads the live memory, sees nothing ; the 68030 does : a table still full
  after it was freed). `test_scene68.record` plays each case in the model on its own image and records alone, and says `INCOMPLETE` if not enough.
- An overlay's function called by itself in the bench : by its overlay's entry (`Original.stub`) ; its code may be there at its start and
  under another overlay further on (0x4ab30 and 0x50550 overlap in memory).

## The scenes' speech and sound effects (`tools-py/wc/scenesay.py`, 68030 : `src/scenesay.i` ; 2026-12-20)
- **Two different things** : the sound effects (`FX.000`, ops 84h load, 91h play, 93h stop by number, 98h all off ; earlier notes called them "voices")
  and the digitised speech (`SPEECH.Snn`, record list 9D26, ops A2h load, B0h say).
- **Who speaks** : op A2h is only in INCIDENT.S00 block 105, S01 blocks 0 and 16, S02 block 15, SERIES.S00 blocks 0 (43 lines : the introduction after "Start
  New Game"), 11, 22, 41, SERIES.S01 0, SERIES.S02 0. The flight deck's scene before the first flight has subtitles only.
- **Effects** : 8-byte records (flags, program + 1, note, velocity, time, target) at 93BE ; 0x13f4d gives a handle (a slot of the sequencer, A54C + 14 k),
  kept by **0x4b587 (number, handle)** in a list in the near heap, head 93BB : +0 next, +2 number, +4 handle ; the same number there three times : the third
  stopped, its record used again (0x4b54e). **0x4b626 (number, -1 all)** : the last one of that number stopped (0x14324), unlinked, freed. Both : only with a
  card (A52C 1 or 2) ; 0x4b587 not while skipping (93DA, 93D7, 93DB).
- **Speech** : eight slots : CE1E + 4 i the line in memory, CF3E + 4 i its file's name, CF76 + 2 i its block, CF88 + 2 i its size. **0x4b6ce (line, slot)** : nothing
  without speech (C9A8) or skipping ; waits for the line that plays (738), frees the slot, writes name, block and (0x577f0, the block's size once read ; <= 0 : slot
  empty) the line itself with 0x86df : read ahead in expanded memory, 0 without it. **Op B0h (slot)** : waits for 738 ; the line from memory (0x8746) or,
  not there, from its file (0x88c2) ; name and block cleared. 738 : the Sound Blaster's blocks of 4 000 bytes, 0 at the end. 0x4bdc8 : all slots emptied (Escape).
  0x4af91 : 1 if any slot holds a name (no subtitle then). 8-bit unsigned samples, 10 752.7 Hz, 64 602 bytes at most (a block of S10 ; S10 and S22 are LZW).
- **The near heap** (Borland's malloc : 0x1cd9 calloc, 0x515c, 0x508d free ; in DS) : blocks of even size, +0 the size | 1 used, +2 the block before ; free : +4 / +6 a ring,
  head AD64 ; first and last block AD60 / AD62 ; the end 9C, to 200h under the stack. A free block with 8 bytes more than needed gives its end ; else whole.
- **Checks, 0 gaps** : `test_sceneeng.py -1` (**script -1 : the introduction**, `BENCH_EMS`, from `INTRO_AT` ticks, 4100) : 0x4b587 11, 0x4b626 2, 0x4b6ce 6, 0x1cd9 15, 0x508d 18 ;
  `test_scenevm.py -1` : 82 159 ops. `test_scenesay.py [N [SEED]]` : the original's functions called on states made here : near heap 1 536 calls, 80 block sizes, 27 of the
  slots' and the list's. The model takes 0x86df's answer without expanded memory (0) ; with it the original only differs by that answer (replayed).
  `NO_AHEAD=1` makes the original answer 0 there, so that it takes the Falcon's path (0x88c2) : 82 305 ops, 0 gaps. While a line plays (738 not 0) a key does not skip the
  scene (the VM's head) ; Escape's flag does.

## The scene loader (`tools-py/wc/sceneload.py`, `test_sceneeng.py` ; 2026-12-19)
- **0x5110f** (the overlay at file 0x50550, seg 1864 ; its chunk readers in the overlay at 0x51b70) : an IFF CSCP file in memory (its far
  pointer, normalised) : 0x4bbbc first ; not a CSCP : 0. Four kinds' records (0x5168f, 0x32 bytes) at the heads of 9D0E (sprites),
  9D12 (planes), 9D16 (sequences), 9D1A (scenes) ; eight resource records (0x51024, 0x18 bytes) at the heads of 9D3A (FX), 9D3E (MUS),
  9D2E (MOUS), 9D2A (SHAP), 9D36 (FILM), 9D22 (FONT), 9D26 (SPCH), 9D32 (PAL). Each top FORM (0x50668 : its end, its type) : SPRT, PLNE,
  SEQU, SCNE -> 0x51412 with that kind's record ; the eight resources -> 0x51074 (the FORM's first chunk : level, count, data and the
  ends data + count, data + 2 count, a table of count longs) ; GLOB -> the globals' words (CF3A, allocated once : the first STRC entry's
  first word) ; TEXT -> a record (0xA bytes : level, the table, next) at the head of 9D1E ; another : skipped (the cursor = its end).
- **Chunks** (0x50f6d, by tag) : STRC 0x51b70 (a word = an entry's size ; (size - 2) / it entries, a table of their pointers ; record
  kind 0), OFST 0x51c6c (a count, longs : offsets from each long, -1 = none ; kind 1), SYMB 0x51d76 (names, 0 ended ; kind 2), FILE
  0x51eb9 (a word, a pointer to what follows ; kind 3). An unknown tag : 0, the cursor not moved. Record : +0 kind, +2 far pointer, +6 count.
- **A kind's FORM** (0x51412) : inner FORMs DATA (STRC -> +2 / +A, numbers +6 ; SYMB -> +C / +14, +10) and SCRP (the same at +16 : OFST =
  the scripts +18 / +20, +1C ; SYMB +22 / +2A, +26) ; each SYMB linked (0x50c92) : names last first ; no older record (+2E) : a new
  object for each (0x50883) ; else each name looked up in the older records (0x50777, case ignored) : found : its number, and an object
  without a script (+18 sprite, +6 plane, +F sequence / scene) gets the record's OFST script of that index and runs once ; not found : a
  new object. +1 = +0 + count (the next number). New object (0x50883) : the first free slot of 93C6 (128 sprites, 0x4B bytes), 93CA (64
  planes, 0x2B), 93CE (256 sequences, 0x1F), 93D2 (32 scenes, 0x19) ; its level (9509), flags, its script (ip and saved ip), a 16-byte
  buffer (planes +10, sequences and scenes +3) ; run once (0x4c9ee, 0x4c8e1, 0x4c704, 0x4c023), its ip back at the start. Full : a fatal message.
- The C library inline : huge pointers (0x4e06 compare, 0x4fc2 / 0x4f3a add, 0x5022 difference, 0x588b0 normalise), 0x4e2a long
  division, 0x505aa (IFF sizes : a long's bytes reversed), 0x505fa (names : strlen 0x58990, toupper 0x2dd5), 0x588f0 strchr.
- `test_sceneeng.py` : each function a unit (0 gaps : scripts 100, 101, 105, 113 ; ~4 loads each) ; `WHOLE=1` : 0x5110f as one unit, its
  own functions chained in the model, the rest (alloc 0x5081e, free 0x50550, the objects' runs) taken from the original : 0 gaps on
  the 16 loads of those scripts (control : a new sprite's level wrong -> a gap at each load that makes sprites). Not seen yet : 0x50712
  (an inner FORM neither DATA nor SCRP), a full table, an alloc that fails.
- The harness : call sites found from every function's start (tables in the code break a linear disassembly) ; a helper called
  inline is known by where its code is (an interrupt during it is not the unit's) ; a fresh overlay's first block is lost only if it
  holds a call to mask.

## A whole scene, from outside (2026-12-20 ; `src/play.s`, `make_scene.py`)

- **0x52fc3 (n, 1)** plays incident n : the flight saved, the gameflow's globals at far CF3A (var 2 = 3E8h, var 3 = n), 0x524d7, then **0x52704 (W[C9AE])** : GAMEFLOW.Snn read,
  0x5110f (it loads, and gives the objects their first turns), **0x4be0d** : its first scene (the first entry of 9D1A's record +26h, in the table 93D2) run by 0x4c023, which runs the
  others by op 89h ; then all freed. Afterwards 0x40220 (1, 0, BD56), and the flight read again.
- **The palette's effects** (one step a VGA retrace, 0x16264) : 0x57d30 the colours used in a window -> CB84 ; 0x57da0 a step : each component towards its end, in as many steps as the
  largest difference ; **0x400f0 (destination, source)** : the source's colours all made the destination's first pixel's, the picture copied, then faded to their own ;
  **0x40220 (retraces a step, colour, window)** : the window's colours faded to one ; 0x578e0 / 0x5790f : the DAC kept in D38E / given back.
- **0x4ab30 (a sprite)** : the handler 0 of 93DC (93DC has no other) : a talking face. CF86 = 0 : nobody talks. Else its image (+0E) from the next letter of the subtitle (9616:9614,
  from 9510:950E) by the table 9514 (FFh : 0Bh, closed, for 2-4 ticks), its wait (+1C) by 9594 x 9618 (the keys 1-5 ; 0 while a voice plays) ; the text's end, or the voice's (738),
  puts CF86 back to 0 : the line is over. The case "TH" is never taken (the same letter is read twice).
- **Expanded memory in the scenes** : op 9Eh puts 93D8 = 12 before the music (548) and 4 before 36 resources of the campaign ; films are read 15 blocks ahead (flags 0Ch).
- **Op A5h (time, kind)** : 0x4b1bb (time, kind, B3F8, CE08) : 93A4 = 1 ; 93DA or 93D7 : nothing ; 93D6 = 13h (VGA) : a block of 82h bytes (0x515c), 0x47750
  (source, picture, kind, time, 1, block) begins, 0x47846 (block) steps until it gives 1, 0x478cd ends, the block freed ; else (or no room) DEE6 copies the window.
  **The ten kinds** (`tools-py/wc/transitions.py` : the block's words in its docstring ; `doshow` in CAMPAIGN.S0x : var 388 1-10 -> kinds 8 9 3 1 0 2 7 4 5 6 ; var 390,
  the time, always 40 ticks) : 0 rows from the top, 1 columns from the right, 2 rows from the bottom, 3 columns from the left (DEE6 of the strip grown), 4-7 a rectangle
  from a corner TL, TR, BR, BL (two strips a step ; kinds 6, 7 end one row lower than their steps), 8 a circle growing from the centre, 9 a ring closing to it (0x535f0 :
  midpoint table of half widths ; 0x536c0 : the ring between two tables, `rep movsw` right then backward left, a word at FFFF crossing the segment ; 0x291f0 : isqrt).
  Each step waits for the clock D130 to move ; ticks + 1 when more than one ; a DDA of steps (58/5A/5C) and one of units. Mode 0 (never used) : not modelled.
  Played by none of the incidents traced (1-10, 20, 30, 100-114) : the campaign's own scenes (briefing, launch, landing).
  The introduction of a new game (script -1) plays one : kind 3 (columns from the left), at tick 5282 of the bench, about 3580 ticks after the click that starts it (tick 1700 or so ; 2026-12-21).

## The campaign (2026-12-21 ; 0x3c0de, 68030 : `src/campaign.i`, `src/flycamp.i`)
- **A script drives it** (`GAMEFLOW.S00`, importing CAMPAIGN.S00 and SERIES.S00) on 769 words (far CF3A ; a new game : `STARTGLB.000`) : 2 series, 3 mission, 4 phase, 5 next phase, 6 phase after the flight,
  7 room, 8 wear, 9 the flight's result (B0), 11 more phases, 12/13 the mission flown, 14-21 points done, 22-29 seen, 38-53 pilots dead, 54 kills, 62 flags, 80-111 pilots' table. The next mission is set at the
  very end of the after-flight phase. 47 missions (7-3 does not exist : 7-2 leads to 8-0 ; its slot holds an empty flight) ; series 13 : the end of the story.
- **Loop** : the script in silence (which room, which exits), the room, the flight, the script again. B0 : 1 landed ; 2 ejected (script 25 + sector) ; 3 the home ship lost (500 + sector) ; 4 died (0x37fe0) ; 5 given up. 2 and 4 :
  "Replay Mission / Continue Script" (0x3bf11 (1) or (0)). The death continued : script 5000, then the end credits.
- **A key pressed before a run's first picture** : the original only sees the keys of its own polls, none while it loads ; Escape in the run's first script ends the whole run, and the mission would be to fly again
  (seen in the original too, with Escape within ~2 s of the landing). The port drops those keys (`pl_keys`).
- **Second kind of font** (A866 on ; 0x399c3, 0x3988f, 0x39821 : the end credits) : a collection of images, one a character from 21h ; its width : extents + 2 ; `en_text2`, 48 texts of 48 as the original's.
- **Results** 0x524d7 (the flight -> the variables) ; the pilots' table 0x52677. **Cockpit's windows** : in PCSHIP.Vnn, block 4 + view, words at the offset of word 1 : width, height, left, top. A far pointer with the
  offset 772Eh is the text ".wNN" (a big ship's images read on demand).
- Checks : names, room, database, list of games : 0 pixel different ; the title : its random stars only ; the 48 flights start (`shots/missions.png`).

## The transfer of a Wing Commander I pilot (2026-12-22 ; 0x36dad in 0x36ada, 68030 : `cm_transfer` in `src/campaign.i`)
- The personnel database of a new game (0x36ada) offers "[game text removed]" (y 48-67, key T) above "[C]reate"
  (68-87, key C) ; the cursor is the cross only over a line (0x52d9f), the arrow elsewhere.
- 0x3678b : "Transfer a character from:" (60, 30), three lines at (80, 46 + 20 k) : [W]ing Commander, [S]ecret Missions 1,
  [C]rusade:Secret Missions 2 (mouse x 31-223, y 38-97 by 20) -> 0, 1, 2 ; Escape, or Enter / a click on no line : back to the database.
- 0x3693a, in font 2 and dim : "[game text removed]" (50, 40), "your %s saved game file." (52, the game's name : 8212),
  "Example: c:\wing\gamedat" (64), "Path name: " (80) then 25 letters (0x37cb7 / 0x37a77 with its last argument 1 : letters, digits,
  ':' and a backslash ; the typing in the dim colour). A letter or digit at its end : a backslash added ; then savegame.wld (WC1, SM1) or
  crusade.wld (SM2) (820B). ':' first, or no such file (findfirst) : "No valid characters found." (80, 60 ; 0x36aaa), until an event.
  The original's wait (0x7d77) takes the event of the Enter that ended the path : the message is gone at once ; ours waits a key or a click.
- 0x36e0c : the file read as 8 records of 33Ch into the same buffer (a short read leaves the record before) ; a record is listed when its
  byte 11h is not 0 and its word 1AAh is the game. At +142h (the pointer +168h of WC1's memory) its pilot : last name (0), callsign (0Eh),
  rank (1Eh, the short names of 81A6 : 2ND LT, 1ST LT, CAPT., MAJOR, LT COL), missions (20h), kills (22h).
- 0x35b68 : "Select a character to transfer" (50, 15), "Missions Kills" (186, 22) in font 2 ; then in font 1, line k at y 30 + 10 k :
  k (50), rank "callsign" last name (60), missions (196), kills (218). Mouse x 41-235 over the lines shown ; keys 0-7 (the original
  takes any of them, also past the lines shown : its buffers' leftovers ; ours only those shown) ; Escape, or Enter / a click on no line : back.
  An Enter still in the event queue (its release not yet come) leaves the list at once in the original (the bench : `key enter 1`).
- The pilot chosen : the record read again (seek k x 33Ch) ; "rank last name's first name?" (50, 50, lit, font 1), 12 letters at (50, 60)
  (Escape : no first name). Then 9670 / 4629 the first name, 9658 / 4642 the last, 9640 / 465B the callsign, 4668 = 2 (captain, as a new
  pilot), 466A the missions, 466C the kills ; 0x3c531(0), 0x52874, 0x352f4(1) as a new pilot : the game kept.
- Test : `scripts/transfer_test.sh` (a made-up WLD : WC1 pilots, one of SM1, one unused) : the 8 pictures of the original (bench, the
  WLD in GAMEDAT\WC1, path "wc1") and of CAMP (C:\WC1) : 0 different ; the pilot kept : the same 46h bytes as the original's 4629.

## The mission start (2026-12-23 ; model `tools-py/wc/mstart.py`, check `tools-py/wc/test_mstart.py`)
The campaign loop 0x3c0de starts a flight by 0x3b6d1, 0x352f4(1) (the save), **0x30ba5(series, mission)**, 0x4bd9a (the recorder
freed), 0x728d(-1) (the flight : its head up to its loop 0x7343). 0x30ba5 and most of its callees are in overlays : hook them at their
stub (`Original.stub`), never at `Original.lin` (it knows 3 overlays only ; `mstart.code_offset` finds overlay code by its bytes).
- `mstart.py capture SSM...` : the bench's memory at 0x30ba5's stub ("pre"), at 0x7343 ("loop", the target) and at the first step
  -> `build/campaign/data/SSM/start.npz` ; `mstart.py inputs` : the bytes the flight's model reads before it writes them, 3000 steps
  with random keys from each loop state -> `SSM/inputs.npy`. **The relevant bytes** : those, plus every field of `state68.MAP`
  (26,087 bytes) ; `test_mstart.py [SSM...]` : the model run on pre against loop on them (`ALL=1` : every byte, `SHOW=n`). The stack,
  the 60 Hz clock (D130) and far / near pointers of allocations (fakes : `FAKED`, `NEAR_FAKED`, compared as zero or not) left out.
  **48 missions : 0 gap.** Left out (not relevant) : the near heap's blocks (the cockpit's pictures 0x39b67 loads at 12B8, ~1.8 KB),
  the drivers' words.
- The model : `mission_start` (0x30ba5 : MODULE.00n's 7 blocks, `objects_start` 0x3ab08 with the planets 0x3a24d and the common
  classes 0x3ab66, the load tables 0x399f0 / 0x39a78 (88AC : loaded while memory is left, C994), DIFFLEVL.000, `player` 0x3108a,
  `cockpit` 0x3a3c1), `flight_start` (0x728d's head : `ms.enter`, 0x483ce(0, 0) the front view, the view's window 0x1018e and
  BD34 0x5a69, the screens' modes 0x98c9 (weapons 1, navigation 5), the navigation screen's texts 0xa326 / 0xa269 (only where they
  end : B346, B34C, 0905), the mouse 0x12e0b in the view's centre).
- **Ships of their own file** (pilot +13 = k) : 0x30ef8(c, k) makes class record 4 (1888) block k of ALTSHIPS.nnn (nnn = C9AE),
  keeping the name, file c and far pointers of the slot loaded with c ; 0x30cb8(i) makes ship i again from that record (class 4) ;
  the player's own-file ship gets only 0x30cb8 (not 0x2bf7c). `mission.own_file`, `mission.own_ship`.
- Quirks kept : the wingmen are entered with sector C1AE (0x327fd(p, C1AE)) ; C1B6.. may hold -2 (mission 033 : a pilot record in
  front of the table, a big ship) ; a formation whose leader has no ship copies the axes of "object -1" (0x323e3) ; a navigation
  point of type > 6 (073, no point) : 0x93a1 reads a register of its caller (taken as "in the system") ; no point offered : "NONE".
- **The start without the bench** (`mstart.game_state(exe, series, mission, gameflow, seed)`) : WC2.EXE's data segment (its 98 far
  pointers into the program relocated : `exe_dgroup`), then what the game's start (0x3b14e) makes : the 62 views' axes B47C / B764 /
  BA4C (0x3b7d5, as WC1's), STARS.000 block 0 in the near heap (C6E2 = E366), the whole screen's window (B3CE, B3D0), the mouse's
  cursor (D0FF = 1), no ship talking (7B81), the far memory left (C994, C998 : GOG's DOSBox, `MACHINE`) ; the gameflow's 32 words from
  var 50h (CF98 = E56A ; CAMP's) ; 467F / AE00 the series, 4681 / ADA0 the mission ; A904 the random generator (any value in the
  game). **48 missions : 0 gap** from it (`test_mstart.py` ; `PRE=1` : from the bench's segment). 00BC is the "Origin" argument the
  bench gives (0x3b9e0 : debug keys in the flight 0x6cf3, logs) : 1 in every bench state, 0 for the player.

- **The flight's data from the model** (mstate.py, 2026-12-23) : all 48 missions' palettes, cockpits, image pointers, skip / out as the bench's
  (0 difference) ; the flight's palette is BRIEF.PAL block 0 (0x3b040 : 0x12c13 per colour, 8 bits / 4) with colour 248 from B420 (0x39af0).
  Found on the way : a fighter class (type 12) whose file is laid out as a big ship's (SHIP.V02, kind 33h : mission 072) takes its flames
  (block 28h) and target picture (block 25h) from its class's pointers, not blocks 2 and 1 : `loop.fighter_file` answers only for
  `loop.FIGHTERS` (the 68030 : no per-file table / picture -> the class's) ; 0x30b10 reads a pilot's sector (+1D) signed (cbw) ; a leader
  with no ship : the axes of "object -1" (RIGHT's bytes are O_DEPTH's last 6 words, swapped into the PC's longs on the 68030).
  Left : `loop68_test.sh` "launch" 2 cases of 30 : random states whose "object -1" axes are far beyond a unit vector (flight_normalise
  against normalise there) ; the real ones are small (mission 033).

## The navigation map (2026-12-23 ; 0x34599 in the overlay of file 0x32e10, model `tools-py/wc/navmap.py`, 68030 `src/navmap.i`)
- Opened by 0xd694 when N is pressed while screen 1's mode is already 5 (COMP NAVIGATION) : instead of the next point. The overlay's
  linear address : cs * 16 + (file offset - 0x32e10) ; seg 1790 there.
- 0x34599 : D0F0 (the mouse's state, 29 bytes) saved ; the screen B3C6 filled with 8A82, COCKPIT.VGA block 1 drawn at 0, 0 ; C6B2 (the
  system shown) = C5F8 ; 0x34291 : block 2 loaded (7FCA), the window B3F8 (260 x 156, clip 0, 0 - 103h, 9Bh) made and filled, 0xa683 for each
  pilot's point ; 0x344de -> 0x3409c (8172 "ConFed Nav Scan", 1) : the panel's paragraphs (context C6C6, font 1, colour 8A8E : the title,
  "Sector: %s" from the system's SECTOR.00n read at W[7FD2], C1C6, BEA2, the mission's type 7FD4[75E9 + 60 C1B4], the note of 4426 : 7FEE if
  its sector is not shown, '?' and '.' notes), the flight path's lines (8A85), the map 0x33b89, "Location" ; the window copied to (1E, 16).
- The map (0x33b89, context C6B4, font 2, colour 2 FFh) : block 2's picture at (1, 1), clip (2, 2, 98h, 89h) ; 0x32f94 the extent of the
  points (pilots at their ships first) and the player -> centre C5F4, C5F6 and scale 7F50 (x / 100 >> 8 ; the larger of 1.5 w / 96h, 1.5 h / 87h ;
  100 if 0) ; the stars of C0D0 (25h-byte records) ; the areas of asteroids (8A90, "Asteroids") and mines (8A86) of the sectors shown : an
  ellipse (radius / (scale 100), 7/8) ; the points offered (0xa37f) in the sector shown (0x33987) : a dot unless reached, a shape of 7F52[type]
  (square, ellipse, triangle, cross), its name (8A85 if aimed at ; one label per sector and kind : 0x335ed) ; the player (8A83) and his name
  (465B). The labels (0x3345e) : 12 rounds of 5 places (right, below centred, left, below, above centred) that cross no box taken (C612 : the
  shapes under 5 pixels, the labels), the last round forced inside ; then all drawn (0x336ac, "%X%Y%F%s").
- The loop : 44E2 changed : sound 608h, the panel again ; the player's point blinking (D130 / 15, odd : 8A83 else 8A8B ; the box left
  unset) ; "Standard time hh:mm" (C0CC ; the colon blinking every 4) ; N : 0xa5c0, the sector shown follows the point (0x3452f), the mouse on
  it (0x3447e) ; the mouse within 6 (|dx| + |dy|) of a point or over its label chooses it (0x343ac) ; a click, Return, Space : the end ;
  Escape : 44E2 given back (0xa538). After : sound 608h, D0F0 back, the cockpit drawn again (0x483ce(0, 0)).
- Text : WC1's engine moved by +276E (context A83A) ; the glyph [A844] = TM.DRV 0x2bfb with its table cs:2AEF ; TM.DRV entries DED6 image,
  DEE6 copy, DEEA fill, DEEE point, DEF6 line, DF06 frame, DF0A ellipse : WC1's pilots.py algorithms, 0 difference.

## Carriers launching fighters (2026-12-22 ; `ai.launch`, 68030 `a_launch`)
- 0x3e523 (a ship of type 13) calls 0x533d6 when `641E` >= 39h (39h, 3Ah : the Concordia, 3Bh ; the table of 0x533d6 also has 35h : 300 and 38h :
  250, never reached from there). 0x533a0 : an object of type 12 or more among the first 10, of another side ; else nothing.
- Its period `CFBE` (39h : 150, 3Ah : 100, 3Bh : 75 steps) ; its count `CFAA + 2i`, compared **before** its increment (`mov ax, [..] ; inc [..]
  ; cmp ax, [CFBE]`) : a launch every period + 1 steps.
- The first fighter (type 12) of its side among the first 10 : its class's file (record + 16h ; 10 : nothing) ; 0x2bd2e(1, -1, file) : the free
  ship slot (1 to 9), the class slot that holds that file (0x2bf7c's first argument set), side 2 ; 0x324d3(slot, that fighter's pilot, `441C`).
  Then `6EC8` = 0, its target 0, `6FE0` = 8, `6EB4` = -1, `7170` = 0 (its pilot cannot eject), `6EA0` = its class record's near address, its order
  (`6E6E`) 4 at most, its face (`6E8C`) 1Ah for side 1, else 14h or 15h (0x1014c(1)) ; its place moved by radius + 500 along the carrier's front
  (0xda1c) ; its set point = class record + 2Ah << 8, its speed the carrier's front times it.
- The Concordia's first fighter of side 0 is the player : it launches copies of the player's ship, with the player's pilot.

## Ejections (2026-12-22 ; `eject.py`, `test_eject.py`, 68030 `src/eject.i`)
- **The player** (0x6658 case E, 0x675b) : E just pressed with Ctrl (`D148 & 1800h` ; the driver sets 2800h for Ctrl, 300h for Alt) and the
  ejection system (`4694`, one of the damaged systems, 4 : destroyed) not destroyed : 0x16ac7(`4694`, 0) = 0 -> `B0` = 2 ; else 0x9b7c, the
  sound 638h (vol 7F, pan 64h, id 1, prio 1). The flight loop then ends ; the gameflow (0x3c0de, 0x728d = 2) plays the mission's script
  `4685` + 19h (0x38940), 0xd2cb (the home ship's pilot record 3 : `B0` = 3, then its script `4685` + 1F4h), then "You have ejected" (0x3bf11(1)).
- **A wingman** (0x2e589 : a ship of the first 10, not of side 1, `7170 + i` set ; type 13 and more : 0, nothing ; type 12 : 0x46890) :
  radio message 9 ("Ejecting!"), `CDAA` = i, state 9, `SPIN` = `C406` = 8 (4 without the great explosion's images, `39B9`), his pilot's
  record `7605 + 60 x 6E1E` = 3, 0x2e1dc (his explosion) and 0x2e034 (its blast, with the class he now has), sound 4 if on the screen,
  `9180` = 1, `9182` = 0. Unlike 0x2e2e7 : no wing flags, the wingman kept.
- **His pod** (0x48e4b at 0x49318 : after 0x2dc86, `B0` = 0, `9180` set, i = `CDAA` -> 0x4693d) : PILOTANM.VGA loaded once (0x79c0 mode 2 ;
  the far pointer of class 2Ch, `3F6B`, points into block 2 : 10 images), `create(0, -1, 2Ch, i)` (type 6, an animation script : images 0 to
  9), speed 0, `9182` = 1, the wing's pilots that are him : `CC89 + j` | 2, the wingman -1 if him. A wave over with `9180` and `9182` set :
  the script `4685` + 12Ch (0x2db50, mission.py).

## The player's death (2026-12-22 ; 0x37fe0, 68030 : `src/death.i` ; `tools-py/wc/death.py`)
The flight loop is left at once when a step ends with B0 = 4 (0x7343 : no image). The gameflow (0x3c0de -> 0x3c2fa) then calls 0x37fe0 :
- AE = 1, 86E4 = 0, 86E6 = 1 ; the nav cross removed (0xbb1f) ; 0x31c81 frees the big images and classes of the 4 slots (45BB + 22n) ;
  objects of kind 2Ch removed ; ADAE = 1. Music 0x806d(20h, 2, 1) (mode 2 : after a fade of 1) ; effect 0x8548(0x560, 0, 7F, 40h, 1Eh, 0Ah).
- 0x48451(10, 0) : view 10 (the rear cockpit ; 39b67(6) -> B24 = 5). 8 pictures, k = 0..7 : a step (B0 = 4 : no image), the rear
  cockpit (block 3) drawn at 0,0 (k = 7 : the screen white, colour 15), PILOTANM.VGA block 0 picture k at its hot spot 160,199, shown.
- Then B0 = 0, ADAE = 0, view 5 : 0x48770 puts the camera (object 67) 1200 behind the player, 0x47a32 chases him each step :
  to = POS_t - POS67 ; v = (to - 700 x normalised to) / 25 (500 and 7 when 938B is set), its length at most long 938D ; FRONT67 =
  fit(to), re-orthonormalised ; the roll of 0xeb63 : |r| <= 4 and not 0 : TOP67 = the player's, else the servo 0x47990 towards
  43C8..43CC (maxima 43CE..43D2) ; POS67 += v. 60 steps and images (B2 counted down as the loop's) ; at the third, 0x2e2e7(0) :
  the player's ship ends.
- B0 = 4, 0x31c81 again, B3CC = 0, B3D0 = C7, 0x40220(1, B[8A82], B3C6) : the palette faded to black, one step per retrace ; 86E4 = 1,
  86E6 = 0. A key (es:[B0:1BA]) during the pictures or the chase : straight to the end.
On the Falcon : the pictures composed by `make_fly.pilot_data` (P_PILOT, 8-bit through P_PAL16 ; checked against the bench's
pictures, 0 pixel), the fade by a table of 65536 colours one step darker (8 steps). Model : `test_death.py` (0 gap) ; 68030 : `ONLY="player death"
scripts/loop68_test.sh` (0 gap).

## The opening (2026-12-22 ; 0x469e0, 68030 : `src/opening.i` ; `tools-py/wc/opening.py`)
- Called by the title 0x38e51 when W[8DDC] is set (the first time). Its data : MUSIC.R00 block 19 (16 tracks ; MUSIC.A00 has no block 19 : the AdLib plays the Roland's), FIELD.V00 block 1,
  TITLE.VGA blocks 0 (the Earth) to 12 (1 the ORIGIN FX logo : images 0 ORIGIN (hot spot right), 1 the text under it, 2 FX (hot spot left) ; 2-10 the players ; 11 the conductor ; 12 fireworks, 8 frames x 3 kinds).
  The window B3F8 : 320 x 128 shown at line 24 (B3C6's clip 24-151 meanwhile ; 0x521ac, 0x5221d). B0:1BA : a key struck : all the rest skipped, the title's animation too.
- Parts : 0x46bc7 the ten at frame 0, revealed (0x400f0) ; 0x46c15 their strings (9211..., 'a' = frame 0) forward, back to 9 + rnd3(13), until A530 = 1 (no card : 30 pictures) ;
  0x46d94 the conductor's 20 frames (9192 : 'p' a tap, 'q' its end : the driver's note entry [AE54] : AdLib channel 18 note 30h, MT-32 channel 10 note 25h, velocity 60h / 0), then A530 = 2 ;
  0x47103 the players fly out (place + si x (dx, dy), scale 100h + 4 si dy ; si = si + si / 4 + 1 to 120) ; 0x47246 ORIGIN FX (scale 256000 / di, the Earth at y 120000 / di, di 5000 to 1000,
  a picture each 100 ; the logo's y - 2 then + 2 under 3000 ; in front of the Earth once its box's bottom (DF1E) is above it) ; A530 = 3 ; 0x473e6 fireworks (0x382b0 : 5 slots, one in six a picture,
  all from A530 = 4 ; effect 668h at their second frame, panned by x) until A530 = 5 and none left, then 30 at once (the AdLib : the first eight heard).
- The random numbers : 0x16aaa, 32 bits at A904 : x 3, its low word added to its high one ; 0x16ac7 (a, b) : the high word modulo |a - b| + 1, + the smaller.
- Checks : `scripts/opening_test.sh` : the 313 pictures (window and DAC) of the 68030 against the original's, A530 given as the original's code read it : 0 different (2026-12-22).
- The title's animation (0x38e51 before 0x38d6f) : WC2LOGO.VGA block 0 frames 0-25 (effect 680h), 25 held 10 pictures (560h), 26-31 over 25 (570h), held (560h), then 20h through a
  circle growing from the centre (0x47750 kind 8, 60 ticks, mode 0 : the stars go on meanwhile ; effect 670h) ; 0x12018(4) between pictures. The 68030 (`cm_title_anim`) : not compared by pixels.

## VID-COM and landing (`tools-py/wc/vidcom.py`, 68030 : `src/vidcom.i`, drawing : `src/instr_draw.i` ; found 2026-12-18)
- **Key C** (0x6658 -> 0x6721) : a talk on : its end ; screen 1 not in mode 4 : 0xd694(1, 4) (damage 3 or 4 : its noise, the screen
  emptied ; else sound 608h, its modes taken off, the menu opened : 0x2aaf3) ; in mode 4 : closed. **1 to 9** (PC codes 2-10, 0x681b) :
  screen 1 in mode 4, `9389` = 0, k <= count + 2 : option k - 2 (0x2ab66).
- **The menu** : state `7B75` (1 the recipient, 2 the message), recipient `7B80`, count `7B70`, `7B72` 0 : to draw again ; options : texts
  `C3A6` (7 offsets), values `C2D7` (7 bytes) ; title `C298` (`C29A` : "VID-COM SYSTEM\nTo: name\n") ; prompt "SELECT" / "CHOOSE" on screen
  1's field (0x9304). Recipients (0x2a681) : the wingman (1), the target : an enemy fighter (2), a friend (3 : its callsign, or "UNIDENTIFIED")
  ; "Never mind..." (0) ; no wingman : the target at once ; no target : the wingman. Messages (0x2a7c5) : the texts of `COMMUNIC.YOU` (block k
  = message k, far pointers `C2DE + 4k` loaded once by 0x7905) : break and attack, attack my target, help me, form on my wing / keep formation,
  radio silence, return to base ; to the home or `C1B0`'s ship : request landing (9) or docking (11, its class's 14D6 < 500), not when
  cleared ; refuelling (12) ; to an enemy : 3 taunts from `7B6E` ; unknown : identify yourself. Fewer than 5 : "Never mind..." added.
- **Sent** (0x2b363 : sender, j, message) : the answers by the radio (0 yes, 1 no ; 10h cleared to land, 11h not the home, 12h docking,
  14h refuelling, 0Fh identified) ; landing (9) : 0x2b040 (the navigation points done) then 0x2b271 (no enemy ship, a kill `CC88` or a point
  done) -> `9384` = 1 ; an event waiting (`7D9A`, `7D9D`) : its scene instead (0x52fc3, left out).
- **The landing** (0x493c4, each ship's life in 0x48e4b) : the ship of the home pilot (`B1D4`), `BE` != 0, cleared (`9384`), the player not
  in state 1 and not faster than his maximum (0x4046b), within 700 (edge to edge) : `4698` = the ship, **`B0` = 1** : the flight over (after
  a death, 0x48e4b returns at once if `B0` is set) ; the original then leaves its flight loop for the landing's scene.
- The drawing (0x2aaf3) : the screen black, the title from its top centred (0x15626 mode 2), the options "\n%d.%s" from there (the mode of
  `B456`) ; 0x2aa88 each image makes the options again, drawn again only if they changed.

## Jumps (2026-12-19 ; `jumps.py`, `test_jumps.py`, 68030 `src/jumps.i` ; the ships' and the player's)
- `7012` is the word of the manoeuvre (`ai.MANOEUVRE`) : a jump uses it (1 going out, -1 coming in / a ship made again, 0x40d22).
- Order 6 step 6 (0x3d332) : `708A++ == 4` (the count compared BEFORE the increment : the jump at the 5th step ; the decompiler shows
  it after).
- **A ship jumps out** (0x30607, from the AI's order 6, step 6, its count at 4 before the step) : sound 34h, a flash (class 2Dh, `create(0, owner, 2Dh,
  slot)`) at its place and speed, `7012` = 1, its life (`SPIN`) 6 ; no free slot : the ship itself becomes the flash ; then 0x43f9a (the
  flight recorder, `BDA2` = 0 in the flight : nothing) ; an enemy : `7D4E` + 1. While its life lasts, `7012` = 1 halves its size each step.
- **A ship jumps in** (0x30489, order 7, step 7) : 0x30440 (the navigation point of kind 0 ...), 0xa253 / 0xa60a (the navigation lists), placed
  around the player (0x322ca : 0xdefe random places from 2000 to 5000 until 0x32244 finds one clear of every object of type 8 and more), its
  order again (0x40c2a ; side 0 and others alike), else `6EC8` = `HELD` = -1 ; 0x30536 : sound 34h, a flash (2Dh) owned by it, `7012` = -1,
  life 6 (no free slot : its class kept in `7026`, the ship becomes the flash ; the player : `7012` = 0) ; set point = its maximum << 8,
  0x2c963 (its speed along its front).
- **The end of a ship's life** (0x4932a, `SPIN` run out, not dying) : `7012` = 1 : side 2 nothing ; not the player nor the wingman : its pilot's
  record `7605` = 2, removed, 0x43f9a ; the player : 0x308e0 (below). `7012` = 0 : order 7 step 7 nothing ; the flash of another : removed ;
  its own (the ship became the flash) : `create(1, -1, 7026, i)`, 0x40d22(i, -1) (`7012` = -1, 7080, 708A cleared). Then the landing check.
- **The player's jump, key J** (0x3071f) : the player's class kind (`641E`) 33h only, `7D52` = 0 (none going on) ; an enemy fighter among the
  10 : "Enemy near" ; `C532 + C5F8` set : "Capacitors Empty" ; a big ship of order 6 in this sector (`6EDC` = `441C`) not yet at the point
  (0xdbf0) : "Wait for %s" (its callsign) ; the sector has no jump point (`720A` + 101 x `441C`) : "No jump point" (all on screen 1, `8A85`,
  3 blinks, 0x92de) ; an event waiting : its scene (0x52fc3). Then 0x806d(2Fh, 1, 0), 0x483ce(0Dh), `7D50` = 1, `C532 + C5F8` + 1,
  `7D52` = 1, `7D54` = 0, `C538` = the player's life (`C53A` its sign), the player's order 6 step 1 (`708A` = 0) : his own AI flies him to
  the jump (0x3d271, then 0x30607) ; the wingman the same (`C52E`, `C530`).
- **The player's jump going on** (0x308e0, each step once his life is out) : `7D54` + 1, his life 1, up to 75 steps ; then 0x40220(1, `8A82`,
  B3C6h), 0xdeea, 0x5790f, the sector chosen (the first of `71FA` set, its `7209` not `C5F8`, `720A` set), half his fuel (`677A`), type 12,
  0x48451(0), 0x32021(sector) with `79A0` = 1 (entering it), his place = the sector's (`71FB`) + its radius in x, size from his class, `7D50`
  = 0, `7012` = -1, his life back (`C538`) ; the wingman : half his fuel, life `C52E`, order 4 mode 10, the player's place and set point,
  his size ; 0xdeea(BD34h), `B8` = 1, `7D52` = 0.
- The sector table of the jumps : `71FA` + 101k = the mission's sector record (`71DC`, `mission.sector`) + 1Eh : +0 its wave byte (set : a
  sector), +1 its place (3 longs, `71FB`), +0Dh a word added to x (`7207`), +0Fh its system (byte, `7209`), +10h its jump point (byte, `720A`).
  No sector of another system with a jump point : the original's fatal error (altint 255). Mission 1 : no jump point at all ("No jump point").
- **0x483ce(13), the jump's view** : nothing while `8F1` < 8 (`8F1` : the images since the flight started, + 1 at 0xcf87 ; not a detail
  level) ; `VIEW` = -1, out of a turret (0x45600) if in one, `43C7` = `74A` = 0, `VIEW` = 13, `NEAR` = max(radius, 10), no cockpit
  (0x39b67(4)), the camera (67) = the player's axes, 2000 ahead along his front (0xda64 : the normalised axis x n << 8), speed 0, turned
  towards him (0xd9a5) ; then each image (0x47d99) : it drifts 0A00h to its left plus its own speed, turned towards him again.
- **Drawing the view from outside** (13) : 0x39b67(4) (`0B24` = 4) : no cockpit ; 0x1018d(4) : the window of `0B25` (320 x 128 at 0, 24 ;
  `B16` to `B20` : width, height, half of each, left, top ; the cockpits' : from the loaded cockpit, e.g. the Broadsword's PCSHIP.V02 :
  front 320 x 116, sides 304 x 101 at 8, 43, rear 238 x 135 at 40, 18 : the projection's width changes with the view) ; 0x5aa1 copies
  the view's buffer from line 24 on, black around it. The player's ship (kind 33h : a big ship's file, a block per image, `6E32`) is drawn
  like the others, hidden (`TYPE` = 0 for the drawing, 0x7031) while `7D52` and `7012` = 1 (jumping out).
- **The flash of a jump** (0x30536, 0x308e0) : 0xdeea(BD34h, `8A83`) fills the view's buffer in white (colour 15), `B8` = 1 ; that frame
  draws its objects over it ; then 0x7139 : `B8` -> 0, the buffer filled with the empty space (`8A91`, 248) instead of the objects'
  wiping (0x10260). Other fills with `B8` : 0x5bff (`8A86`), 0x464a7, 0x48fc5 (not modelled).
- The player's class : 0x39b67 at each change of view loads `PCSHIP.V0` + its class's file (+16h) : the cockpit of his ship ; at the
  view from outside his image is freed and its block loaded in its place : a pointer still shared (the Ferret's images, by the wingman)
  then points to it (the bench's jump setup clears the player's pointer first, as 0x312fd does for a big ship's objects).
- While `7D52` is set the frame does not read the keys (0x736d : `8FCB` = 0 and `7D52` = 0 -> 0x6658) : the player's AI flies him. The
  bench: the player's ship must have its outside views (blocks 15 and 21 of its `SHIP.Vnn`) : the Ferret's has none ("allocating memory").
- Carriers launching fighters (0x533d6, the AI of type 13 with `641E` >= 39h) : done, below.

## Autopilot (2026-12-19 ; `autopilot.py`, `test_autopilot.py`, 68030 `src/autopilot.i`)
- **Key A** (0x6658, case 0x66e9 : a key just pressed, not with Alt, `D148 & 600h`) : `DC` = 0 ; screen 1 not on the navigation ->
  0xd694(1, 5) (its sound 608h, its modes taken off, then 0x98c9 : mode 5 alone, the screen cleared if it changes ; 0xd428) ; then the
  autopilot, overlay 0x2948c (stub 1743:2Ah).
- **0x9409, may it start** : 0 at once without points (`44E1`), the player of side 1, in the first 8 images (`8F1`). Else a text, each
  test after replacing the one before : the point aimed at out of the system (0x93a1) "Jump Point" (96Eh) ; a ship of type 13+ of order 6
  in this sector whose goal (`6568`) is not the point : sprintf(`W[8F3]`, "Wait for %s", its callsign `6EA0`) ; the distance (0xe9df,
  writes `43F8`) < 1F40h "Already Near" (985h), else an enemy within 3E80h (0x934c) "Enemy Near" (992h), else asteroids (`44C9`) "Hazard
  Near" (99Dh). The text said at the bottom of the centre screen (0x9304 -> 0x92de, 3 blinks) only if it is not already there
  (`B21A`/`B21C`). Returns text = 0. The AUTO light (`instruments.autopilot`, every 4 images) is the same test without the text.
- **0x2948c** : `79A0` = 1 (left at 1 by a refusal) ; the target = the point of `44E3[44E2]` ; 0x9409 with its text ; a pending event
  (`7D9A`, `7D9F`) : its scene (0x52fc3, not modelled), and nothing more if it landed (`B0` = 1). `restore` = 0 when the point is within the
  sector's radius + 19h of its centre (the point in this sector : the ships not of the wing kept). Type 0Bh objects removed ; no target
  (0x306e7 : `46D8`, the player's and the wingman's `6FF4`, `717C` = -1, the wingman's AI mode 10) ; the screens' fields cleared (0x9241) ;
  the sound effects stopped (0x84dc -> 0x1436f) ; `C41A`, `C41C`, `B17C`, `B17E` = 0. Each ship 0-9 : setpoint and speed 0 ; a ship of
  type 12+, alive, side 0 : of the wing (0x3276c : its pilot `6E1E` is `C1B4` or one of `C1B6` x 8) and no enemy within 2710h of it ->
  follows (its angles and aims 0, `STATE` -1 ; `799E` counts those that are not the wingman), else removed if `restore`. The player turned
  to the point (0xd9a5), setpoint 3Ch. How each follower follows : 1 (the wingman, `6EB4` = 0 ; or a ship within 4E20h whose goal is the
  point), 2 (farther, its goal the point, same side), 3 (else) ; the 1s of the player's side placed now (0x293b4 : the wingman at his
  formation place `65E0`, the others in a line behind at +-28Ah in turn, the last in the middle, 708h further back each two, 1F4h higher
  if the wingman's place is that deep), the player's axes, setpoint and speed. `AE` = 4 : 0x4a663 (the AI of types 1, 10-14), buoys,
  mines, missiles do nothing, the navigation cross goes.
- **The cinematic** 0x29340(13, 0, 120) : 0x483ce(13, 0) (the jump's view from outside) then 120 x (0x5b68 step, 0x7139 image : 0x7031,
  the line's time 0x9a6a, 0xd584...).
- **The leaps** : while `AE` = 4 : 400 units (`19000h` x the direction) towards the point, 0x726b (the sector), 0x43a8b (the areas) ; they
  stop (`AE` back) when the distance is under 3E8h (unsigned), asteroids, a ship of type 12+ not following nearer than FA0h (0xea1c), or
  0x407f4(1) (an enemy of type 12+, alive, side 1, order not 5, within 3E80h). Then one leap back. The speed : the smallest of `VMAX[0]`
  and each follower's class record + 2Ch ; the followers of the player's side get it (0x2938c) and their place (1, 2 : 0x293b4 ; 3 : its
  goal, if it is nearer than the player was from the point) ; one step 0x5b68 ; 0x483ce(0, 0) ; `79A0` = 0.
- **0x48451(view)** : views <= 3 whose cockpit is loaded (`B[0B24]` = view) : only `VIEW` = view if it was -1 ; a turret (`90C7` = 1) :
  0x45600 ; 0x39b67(view, or 4 outside) sets `0B24` and **ends a talk** (0x9a4c -> 0x2ac6a) ; the front cockpit (0) draws its screens again :
  0x9a31(0), 0x9a31(1) (`46C1` + 2 s = 0) then 0xd428 (the rest of its case 0 : lights, radar dots : drawing). A big ship's image changed (`6E32`) whose
  pointer is not in the expanded memory (0x1721a : segment & C000h != C000h, with `BD34`) : 0x5a47, the talk ends too (found by the
  message line's time `B17A` of a talk : 0 after the autopilot).
- **0xbb35, the navigation cross** : only with screen 1 on the navigation (`46A6` slot 1 = 5), `AE` != 4, `8FCB` = 0, view 0 or 5, the point
  in the system ; else removed (0xbb1f) ; made again (type 3, image 3, `4880` = 0, scale 100h, `4A24` = `BD66`, owner FFh).
- **0xd428** : 0x9a00(0) first ; a screen with no mode : 0xd2ae, its noise (0xc505, sound 17h) every time, on both screens.
- Checked : `test_autopilot.py [N [SEED]]` (the bench at the start of mission 1, 40 ticks ; kinds : go, near, enemy, field, early, wing,
  on the way, others, talking) : the whole of `test_weapons.differences` and the autopilot's words, at each step and image (`SHARED`
  copied from the original's : its drawing draws random numbers ; at the first leap too). `WHY=1`, `WATCH_AT=hex` (writers, with the
  caller's code found in the file), `AT_CODE=hex`, `ONLY=turns`.

## Special Operations 1 (started 2026-12-24 ; `tools-py/wc/somap.py`, the bench with `BENCH_EXE=SO1.EXE`)
- **SO1.EXE is WC2's engine revised, run on the campaign's files numbered 1** : the same opening and title ; "Start New Game"
  reads `STARTGLB.001`, `CAMPAIGN.S01`, `GAMEFLOW.S01`, `SERIES.S01`, `INCIDENT.S01` (then `MODULE.001`, `COMMUNIC.Snn`...) and
  plays them with the same gameflow, scene VM and engine : its introduction ("Special Operations 1", the Kha'ifra...), the
  personnel database ([T]ransfer : WC2's saved pilots ; "No valid characters found" without one), the ready room, the flight.
- **The bench** : `BENCH_EXE=SO1.EXE` (bench.py : DGROUP 0x1989, CURSOR CEAEh, the flight step 0x5B5A) ;
  `tools-py/wc/scripts/so1_mission1.txt` : to the first flight (~13 300 ticks, 2 330 steps). Its timing is fragile : with the
  Start click at 1700 or 1820 an Escape of the scenes' skipping lands in the personnel database (back to the title).
- **Its addresses** (`somap.py func|data ADR`, `pieces`, `diff`) : functions by match.py, an offset inside one by the aligned
  instructions ; DGROUP offsets from the code (the memory operands of the instructions aligned in every pair : 1 892 offsets,
  232 pieces ; between two of them : "by the piece, to check"). Checked by hand : 64AA -> 64B4, 6752 -> 675C, 677C -> 6786,
  93D6 -> 9288, C41A -> C316, CF3A -> CE0A, D134 -> D004. The data moves by pieces (texts and tables added or removed) :
  WC2's offsets in our 68030 code are not SO1's.
- **The code** (`somap.py diff`) : 1 404 functions, 82 whose code differs (numbers masked, before the last common return ; the
  rest : only addresses), most of them ported already : the keys of the flight 0x6658, an object's move 0x49691 (a new call
  for each object), the AI's root 0x4a663 (+148 instructions), the radio 0x2add0 / 0x2b363, the VID-COM 0x2a4a0.., the player's
  jump 0x308e0, the cockpit's pictures 0x39b67, the title 0x38e51 and the personnel database 0x36ada / 0x3678b / 0x3693a (the
  transfer : WC2's pilots instead of WC1's), the scenes (0x4d0bb : a fix, 0x5024d...), the mines 0x3ea5d. Bug fixes and new
  behaviour mixed : each to read against WC2's.
- **The plan** (one program on the Falcon, WC2's memory layout kept ; the campaign chosen at the start) : (1) each of the 82
  functions read in the game's order, a model of SO1's behaviour behind a campaign switch, checked against SO1.EXE in the bench
  (the tests' addresses through somap.py) ; (2) the 68030 the same, switched by the campaign ; (3) the installer : SO1.EXE's
  tables and texts, the campaign's files, the scenes' memory (SCENE.IN of SO1 in WC2's layout) ; (4) the mission start of
  SO1's missions (`mstart.py` with SO1.EXE). SO2 after it (88 % of WC2's sequences : more changes).
- **Step 1 done (2026-12-24)** : `CAMPAIGN=1` for `make_scene.py -1`, `scripts/scene.sh`, `test_scenevm.py`, `scene68_test.sh` and
  `scripts/campaign.sh` (CAMP with `-DCM_CAMPAIGN=1` : STARTGLB.001, SAVEGAME.SO1, SO1's SCENE.IN, its texts). SO1's introduction, the
  personnel database, the names and the room : SO1.EXE's pictures to the pixel (the menus test's pictures 2 to 9). Differences found :
  a new pilot is a colonel (rank 5 : 0x36f58, 0x3708c ; WC2 : captain, 0x370f8, 0x37230 ; `CM_RANK0`), SO1.EXE has six ranks' texts
  (`CM_RANKS`, `t_r5`) ; its texts' range moves (`make_cmtext.py` with `CAMPAIGN=1` : each text found by its bytes, `DATA\TEXTS1.DAT`,
  not made by the installer yet ; the transfer of a WC1 pilot's texts are not in SO1.EXE). To confirm : the list of saved games
  with a pilot (the bench does not reach it with a save on its disk).
- **SO1's transfer** (0x36cce in the personnel database 0x369d5 ; 68030 : `cm_transfer` with `CM_CAMPAIGN=1`) : no game asked, no path :
  `savegame.wc2` (8220) opened in the game's folder, 8 records read as Wing Commander II writes them (word 0, the names' 60h bytes,
  the comment's 24h and the variables skipped : the stride takes the gameflow's word 0, 769) ; a record is listed when its word 0 is not
  0 (the automatic save, record 8, never). The list is 0x35d2a (0x35b68's : title, columns, mouse, keys 0-7) ; each line "CAPT."
  (81D2 : the short names' third, whatever the pilot's rank) "callsign" last name, missions, kills (names + 41h, 43h). No file or no
  pilot : 0x369a5, the message in font 1 at (80, 60), no cursor, until an event. The pilot chosen : his record read again,
  first name, last name, callsign into 9522 / 4633, 950A / 464C, 94F2 / 4665, rank 5, his missions and kills ; no first name asked ;
  then STARTGLB.001, variable 1 = C880 (1 : also for a new pilot, 0x36f97 ; `cm_new_pilot`), the automatic save.
  Test : `scripts/so1_transfer_test.sh` (a made-up SAVEGAME.WC2 : `tools-py/wc/so1_transfer.py`, pilots in records 0, 3, 7, 8 ;
  SO1.EXE in the bench, CAMP through `tools-py/wc/scripts/so1_transfer.txt`) : the list, the line lit, the room, without a file
  the message : 0 different ; the pilot kept : the same 46h bytes as SO1's 4633 ; variable 1 the same.
- **The flight's tests on SO1.EXE** (started 2026-12-25) : `BENCH_EXE=SO1.EXE test_flight.py` (and every test built on its
  `Original`) runs the WC2 models unchanged against SO1.EXE : the offsets given stay WC2's (`X` : `somap.func`), the data segment
  is seen in WC2's layout (`somap.to_wc2`, `to_other` ; `back` : SO1's offset -> WC2's ; `POINTERS` : words holding a DGROUP
  offset, translated). The data map (`somap.shifts`, cached in build/somap/) : the code's points (seen twice at least, outliers
  between agreeing neighbours dropped), the initial data aligned byte by byte where the code does not contradict it, no overlap
  (the shift goes down : bytes removed, unmapped, left out of the comparison). With 40 random cases and 150 steps : the
  primitives, the mouse, the AI's actuator, the setpoints, the state, the rotations of the player : 0 gap ; left : throttle and
  afterburner key (RANDOM3 off by one and a sound not played : 2 calls in 7), motion and rotations (objects 9 and 7 : POS, SPEED,
  RIGHT... the map of the objects' tables, or SO1), speed max / acceleration (1 case in 40 : a class), the cursor's copy (CFDE)
  after the mouse. Each : a change of SO1 or the map, to tell apart before porting.
  **Then (same day) : 0 gap for test_flight, test_loop, test_weapons, test_ai, test_eject, test_lock, test_views, test_instruments
  (words and pixels) ; test_mission and test_jumps : below.** What the gaps were :
  - *The map* : code points aligned with a table's base of another index (0xc9b0 at -3D50h between -12Eh and -130h : the AI's
    decision table C9EE lost) : a point far (800h) from two close neighbours dropped ; difflib's blocks cut at the code points that
    contradict them instead of dropped whole ; their zero bytes kept where the code agrees. Twin functions (the same code but a
    number : 0x4231a left, 0x4237a right) matched to one : shared out in order (`somap.pairs`).
  - *Pointers* (`somap.POINTERS`, near ; `FAR`, far, translated when their segment is the data segment's) : the AI's skill lists
    8E66, the first 10 ships' callsigns 6EA0, the screens' fields (B200, B20F ; texts B20B, B21A), the gameflow's variables CF98,
    the area the player is in 44C9, the view's window B22, the navigation points' names (44F5, 44F7), the cockpit's number
    fields B346 ; offsets given as arguments : `test_flight.WORK` (a set a test adds to : `ai.GOAL` for test_ai).
  - *The bench* : `Original.put(d)` (data in WC2's layout written to SO1's), `Original.dsa(off)` ; the overlays searched in memory are
    the executable's three matching WC2's (the others for SEGMENTS only), a copy found checked on 64 bytes ; the stack masked in
    WC2's layout (`test_flight.wc2_range`) ; `test_mission` flies to the mission's own sector centres and finds its own area under
    SO1 ; the state "lock" is SO1's series 2 mission 1 (the same PCSHIP.V03) ; `TRACE_BLOCKS=1` : the last blocks of a call that does
    not return ; `STACK=adr`, `CALLER=adr,...` (test_weapons) ; `CALLERS_EXE` (callers.py) ; SO1's start states in `build/data/so1`.
    test_views : the model reads the clock as the call ended (a tick during it crossed a blink's phase).
  - *Real changes of SO1* (modelled behind `flight.CAMPAIGN == 1` ; the 68030 behind `w_campaign` = 1, weapons.i : `w_destroy`,
    `w_lose_control`'s result, `w_systems` and `w_systems_player`'s hit count, ai.i `a_follow` ; `CAMPAIGN=1 scripts/loop68_test.sh` : 0 gap,
    as without ; controls : the model's rules against the other's (`MODEL_CAMPAIGN=n` for the bench's tests, LOOPT left at 0) find
    gaps in destroy, systems and the case "order 4, no wingman" of test_ai, made for follow's path) : `destroy` 0x2e530 (W[7D16] a depth
    counter : the marks cleared at 0 ; 1 at once when marked or `STATE == 9`) ; `systems` 0x2d23b / `systems_player` 0x2d6c9 (the hit
    count goes down only if `lose_control` 0x2d0a9 returns non-zero : 0 for another ship reaching 0, -1 for the player) ; `follow`
    0x3cbc5 (no wingman, 468B = -1 : a ship in formation that is not the wingman calls `patience` 0x3cb83 at once, not after the
    countdown). The other code differences seen were the compiler's (runtime helpers inlined, jump tables, a record's base).
  - *A bug of the port found on the way* : the pilot's record `0x7605 + 60 * pilot` with pilot -1 must wrap on 16 bits (weapons,
    eject, jumps models ; src/weapons.i, eject.i, jumps.i : `and.l #$ffff`, the 68000-order word at 75C8 ; not yet assembled).
  - *Left* : test_jumps "player jump (original)" (0x308e0) under SO1 : the bench enters an overlay with a segment that makes a near
    call wrap (cs 4080 for file 0x435bc) : the bench's, not SO1's ; test_mission : two of mission 2-1's sector centres where the
    original enters no sector within 300 images.
- **SO1's flights in the campaign** (2026-12-25) : the bench plays series 1 to 5 (`Origin sS mM`, 20 missions ; series 0 and 6 on : no
  flight). **The mission start** : `BENCH_EXE=SO1.EXE mstart.py capture` (`build/campaign/data/so1/SSM`, data of the copy), `test_mstart.py` :
  0 gap for the 20. `mstart.game_state` with SO1.EXE : its data segment in WC2's layout (`exe_dgroup` : `somap.to_wc2`), C9AE = 1 and a new
  pilot's rank 5 (4687 : `mstart.base`) ; STARS.000 for both (SO1 has no STARS.001 : it reads STARS.000) ; MODULE.001, PLANETS.V01,
  ALTSHIPS.001 by C9AE. The map needed : the mission start's tables of 8 bytes (`somap.TABLES` : 0x399f0's where and far name translated)
  and a piece checked by hand (`somap.KNOWN` : the objects.vga tables at 8854h, shift -282 ; difflib took the strings before them for -254).
  **A new cockpit** : PCSHIP.V15 (the player's ship of missions 2-3, 3-0, 3-1, 4-0 to 4-2 : torpedoes) : `mstart68.COCKPITS` and the installer's
  `IN_COCKPITS` 16, `DATA\CPIT15.DAT`. **On the Falcon** : FLIGHT.DAT holds `BASE1` and `START1` (SO1.EXE's segment, MODULE.001) ; the
  mission table's ALTSHIPS.00n block k at 16n + k (`make_fly.ALT_STRIDE`, `ms_own_file` by `w_campaign`) ; CAMP (`-DCM_CAMPAIGN=1`) puts the
  campaign in the mission word's top 4 bits, FLIGHT (`camp_args`) sets `w_campaign` and takes BASE1, START1 ; `BENCH_EXE=SO1.EXE
  scripts/mstart68_test.sh 99` : 0 gap for the 20 (WC2 : 100, 48 at 0). **The installer** makes them : `in_base_so1` (SO1.EXE's segment through
  `it_so1map`'s 340 runs, the inverse built in memory for the pointers : `it_so1near`, `it_so1tab`, `it_so1far`, `make_insttab.so1_map`),
  `in_start` with MODULE.001, ALTSHIPS.001 ; `scripts/install_test.sh` : all identical. `CAMPAIGN=1 MISSIONS="010 011" scripts/campaign.sh -t
  tools-py/wc/scripts/campaign2.txt NAME` : SO1's new game, its missions flown by FLIGHT (`AUTO=3000`, a picture at VBL 7000 : mission 1-0's
  flight). Left : SO1's texts `DATA\TEXTS1.DAT` made by Python (not by the installer yet).
- **Special Operations 2** (2026-12-25, the same process as SO1's ; SO2 holds SO1's changes : models `flight.CAMPAIGN >= 1` for those,
  `== 2` for SO2's own ; 68030 `tst.w w_campaign` / `cmp.w #2,w_campaign`). Its data segment : DGROUP 1924h, file 0x19240 + 0x1A00 ;
  `somap.py -2` ; a 14-byte break at WC2 C9B0 (shift 372 before, 358 from there) ; the stack segment's shift +1280 (`somap.stack_shift`),
  and the gameflow's table W[CF98] = EA62h, 8 bytes lower than that shift puts it (`somap.STACK_POINTERS` : CF98 translated whatever its
  value ; `mstart.gameflow_of`, `gameflow_moved` : the table read where CF98 points). 0x8F3 (a text's buffer : the "wait for" of key J) is
  a pointer too (`somap.POINTERS` ; SO1 also, never met before). The introduction, menus and transfer : `CAMPAIGN=2` as SO1's
  (`scripts/so_menus_test.sh`, `tools-py/wc/so_menus.py` ; the transfer reads SAVEGAME.SO1's pilots, else SAVEGAME.WC2's, 0x36e89).
  - *Real changes of SO2 in the flight* (modelled, then in the 68030) : the kinds 40h (a missile) and 41h (its explosion) of the classes 31h
    and 32h (`weapons.create`, `arm` 0x2bf24 : a slot of kind 40h has the class 31h ; `fire` takes the type of the slot's class ; `explode`
    : a missile 40h becomes an explosion 41h ; `life_explosion` : 41h flashes in its first 6 steps and at the 7th the areas are gone,
    0x43118 and their number 0 ; `life_missile` : 40h's engine as 15's) ; the ace's second life clears the stage and count of every ship
    (0x40d22 written in place) ; `ai.capital` : the target -1 gives 440A = 1 (0x40736 in place) ; `ai.decide` : the stage and count cleared
    even when the manoeuvre stays ; the scenery's dust spread `(random(d & ~1) - d) / 2` (loop.i `so2_spread`) ; the views of SHIP.V48
    (file 30h : its own fourth part of the views' images, 3Eh bytes at SO2's 0x117E : `loop.so2_views`, FLIGHT.DAT's piece `SO2VIEWS`,
    `so2_views` in loop.i ship_view) and V49 (31h : no turn) ; key J (0x30a37) : the player's class of file 29h (PCSHIP.V41's ship)
    may always jump. A fix of the port found on the way, WC2 too : G and W (0xd694) draw random3 through the screen's damage (0x9b97(3))
    before anything, and the screen may fail (`vidcom.screen_fails` 0x9bce ; 68030 `vc_screen_fails`).
  - *The tests on SO2.EXE* : test_weapons, test_ai, test_eject, test_lock (state "lock" : SO2's `Origin s3 m1`, PCSHIP.V41),
    test_views, test_instruments : 0 gap. test_ai needed made-up states closer to SO2's missions (only 4 sectors : `real_sector` ; a carrier's
    fighters with an INTELSHP file ; the gameflow words on the stack trashed by deep calls : 441E = -1). test_mission on SO2 : 0 gap (2026-12-25 ; WC2, SO1 too), once :
    sector 1 of SO2's start state holds an event "a script at once" (kind 1, b = 4) : the original played its scene (0x52fc3, the
    model leaves it out) and the call never came back (a far heap walk, then the scene's drawing, waiting : not a loop of the
    heap's) : test_mission's original now has 0x52fc3 taken out, as test_jumps (`SCENES=1` : played) ; SO2's mission 1 has no area of
    asteroids or mines : the areas' journey takes mission 011's (`start_state.use("m011")` ; 16 of SO2's 20 missions have some) ;
    SO1's lock mission has two sectors at one place : the journey's points without a repeat. test_jumps on SO2 : 0 gap (2026-12-25), once three things were
    found : (1) the bench entered a function of an overlay in the buffer directly, so the manager did not know it was on the stack and
    a callee's overlay took its place (the return into other code : an iret to 0000:0000, int 0 in a loop until `o.count`, minutes a
    case : the "hang") : test_flight.call now always goes through the overlay's entry (`DIRECT=1` : the old way) ; (2) 0x39b67's
    stand-in wrote B24 at WC2's place (`test_weapons.cockpit_out`) ; (3) a real gap, WC2 too : 0x3279b's search starts again from
    ship 2 after a match (di = 1 then its di + 1), not ship 1 (`mission.clocks`, `ms_clocks`). WC2's own "key J" gaps : the stand-in
    sets no window (`test_jumps.WINDOW` masked). `TRACE_BLOCKS=1` (test_flight.call) stops at the first block in the vectors and prints
    the block that jumped there ; test_jumps `COUNT=` : the budget a call. 0x39b67 with its picture already there only draws the
    window again (0x5a69) : `loop.cockpit` returns, loop.i `cockpit` too.
  - *The missions* : `BENCH_EXE=SO2.EXE mstart.py capture` (20 missions, `build/campaign/data/so2`), `test_mstart.py` : 0 gap for the 20 ;
    `mstart.game_state` sets `flight.CAMPAIGN`. The player's ships : files 1, 2, 4 and 41 (**PCSHIP.V41** : `mstart68.COCKPITS` and the
    installer's `IN_COCKPITS` 42, `DATA\CPIT41.DAT`) ; MODULE.002, ALTSHIPS.002 (the mission table's blocks at 32 + k : the table now 20.7 KB,
    LOOPT's room 32 KB). FLIGHT.DAT holds `BASE2`, `START2`, `SO2VIEWS` (4.2 MB) ; FLIGHT takes them when `w_campaign` = 2 ;
    `BENCH_EXE=SO2.EXE scripts/mstart68_test.sh 99` : 0 gap for the 20. **The installer** : `in_base_so` for both (it_so1 / it_so2 :
    `make_insttab.so_map(n)`), `in_start` with MODULE.00n, SO2VIEWS read from SO2.EXE ; `scripts/install_test.sh` : all identical.
    `CAMPAIGN=2 MISSIONS="010 011" AUTO=3000 OPTS=-DNO_INTRO=1 scripts/campaign.sh -t tools-py/wc/scripts/campaign2.txt NAME 7000` : SO2's
    new game and mission 1-0 flown by FLIGHT (PCSHIP.V01, its window 320 x 70 at line 24 as the original's).
  - *For the players* (0.4) : SO1.PRG and SO2.PRG (CAMP with `-DCM_CAMPAIGN=1`, `2`) ; the installer makes their files too : `DATA\TEXTS1.DAT`,
    `TEXTS2.DAT` (SO1.EXE's, SO2.EXE's range of the menus' texts) and `DATA\SCENE1.IN(R)`, `SCENE2.IN(R)` (the gameflow's memory, WC2.EXE run
    on the campaign's files : make_scene.py -1 with CAMPAIGN=n, through scene_recipe.py's recipes ; in_scenes four at a time, `in_scg`) ;
    20 files in DATA. `INSTALL=1 CAMPAIGN=n MISSIONS=010 AUTO=3000 OPTS=-DNO_INTRO=1 scripts/campaign.sh -t ... campaign2.txt NAME 11000` :
    the first start installing everything, then the campaign's first mission flown.
- **CAMP's tests and the scenes' events** (fixed the same day) : `cm_test` dropped a scene's events left when the title polled
  between its click and the introduction's first scene (a menu's poll) : the Escapes were thrown away before the introduction ran ;
  now only once a scene has polled since the last event.

## Formats
- **Container** : WC1's (size, table of offsets) with other flags : `20` LZW (Origin's, WC1's decoder), `E0` raw data, `C1` raw
  graphics, `FF` empty. All the blocks read.
- **Images** : WC1's format ; **7 374 images decoded, 0 error**. Palette `WC2PAL` : 256 RGB of 8 bits, then 256 bytes (to find).
- **Ships** : 37 views, as WC1. Fighters (`SHIP.V00`...) : the 37 in block 0, then schematics, 2 data blocks, debris. Big ships : one
  block per view.
- **Cockpits** `PCSHIP.Vnn` : blocks 0-3 front, right, left, rear. Windows of the Ferret's front view : lines 0 to 135, 28 040 pixels.
- **Speech** `SPEECH.Snn` (3.5 MB) and the radio's `COMMUNIC.Snn` (4.6 MB) : 8-bit unsigned PCM without header, 10 753 Hz (the radio's,
  above) ; texts `COMMUNIC.Tnn`.
- **Music** : `MUSIC.A00` (AdLib), `MUSIC.R00` (Roland) : standard MIDI files (`MThd`), one per block.
- **Scenes and campaign** : `SERIES`, `GAMEFLOW`, `CAMPAIGN`, `INCIDENT` : IFF, `FORM CSCP` with `TEXT`, `SHAP`, `GLOB`... : a script
  language, new in WC2 (WC1 has nothing of it).
- `MODULE.00n` : 7 blocks (WC1 : 6) : 1 536, 64 640, 32 768, 61 440, 2 560, 640, 14 208 bytes : missions, sizes changed.

## Routines
| address (file) | WC1 | role |
|---|---|---|
| 0x05B68 | 0x5515 | step of the flight |
| 0x06658 | 0x6347 | keys of the flight |
| 0x07139 | 0x6CA0 | drawing of a frame |
| 0x0F857 | 0x28D7B | projection of the objects (to confirm) |
| 0x0FD0A | 0x29246 | view, angle, mirrors of a ship (to confirm) |
| 0x3DB1E / 0x3E523 | 0x4310F | AI : fighters / big ships (see above) |
| 0x103B4 / 0x10442 / 0x107BD | 0x89EC / 0x8A7A / 0x8E41 | fdiv / fmul / length |
| 0x49606 / 0x49691 | 0x2B155 / 0x2B1E0 | rotations / motion of an object |
| 0x0D778 / 0x0D8CD | 0x26AD0 / 0x26BDA | maximum speed / acceleration of an object |
| 0x2C439 / 0x2C51D | 0x2CDD0 / 0x2CEB6 | servo / actuator of the AI |
| 0x2C7F5 / 0x2C87A | 0x2D09B / 0x2D124 | set point + delta / towards a value |
| 0x2F945 / 0x40D6E | 0x2F80D / 0x4588F | afterburner / change of state |
| 0x05E67 / 0x06246 / 0x06169 | 0x5725 / 0x5AED / 0x5A2E | stick on the keyboard / events, mouse / rotations of the player |
| 0x300C7 / 0x30117 | 0x2FE2E / 0x2FE88 | throttle / afterburner key |
| 0x1014C / 0x16AAA | 0x86B6 / 0xAE06 | random generators (0B12 ; A904) |
- **The data split** (make_flight.py, 2026-12-23) : `FLIGHT.DAT` 2.6 MB (the 111 image sets of all the missions, 2.5 MB of pictures ; the faces
  0.3 MB), one `CPITnn.DAT` per cockpit (0.79-0.87 MB, PCSHIP.V00-V04), `Mssm.DAT` 86-97 KB. The speech is no longer in the data : only the pilots
  the mission names (6E8C+i, 7609+60k) are read from the player's COMMUNIC.Snn, 0.5-0.8 MB a mission (all 40 : 11.4 MB ; LZW only in S28, S29, which no
  flight names). `scripts/speech_test.sh` : 010 55 blocks, 072 32, all 266, the same bytes as Python. Under CAMP, FLIGHT leaves 3.6 MB of 14.
- **The mission's start on the 68030** (src/mstart.i, 2026-12-23) : the 48 starts give the model's state byte for byte
  (`scripts/mstart68_test.sh`). The original's own oddities kept : 8 navigation points write the list's end marker over the low
  byte of 44EB (point 0's map x : mission 042) ; mission 073 has no player's pilot (C1B4 = -1) : the start reads "pilot -1"'s
  record, the bytes in front of the pilots' table (MS_NOPILOT rearranges them as a pilot's for that time) ; 79AE (a long) and 088D
  (a word) are read or written across two fields of the flight's state. Found in passing : ms_load_class gave a missile's class
  SHIP.Vnn's tag (MISSILE.Vnn : 7), ms_ship never made a pilot's own ship (ALTSHIPS.000, 0x30ef8 / 0x30cb8 : now ms_own_file,
  ms_own_ship, w_made ; MISSION piece table 5).
- **FLIGHT without Mssm.DAT** (2026-12-23) : FLIGHT makes the mission's start (ms_start), its tables (ms_tables) and then reads its cockpit
  (CPITnn.DAT, nn the player's class's +16h). Order that matters : WC2.EXE's segment (BASE) copied into the state before
  flight_factors_ready (it builds the factors from the segment's tree ; an empty state : an endless walk in fac_tree).

## The pilot's hand (found 2026-12-24)
- Only with expanded memory : PILOTANM.VGA block 3 (17 pictures of the hand, 18th the arm) is loaded into `BDA4` at the start when
  `A92A` is set ; 0x3a3c1 then makes the windows `BE82` / `B436` (the box's size) and `BE92` (the screen at the box). Without EMS
  `BDA4` = 0 : nothing (the bench without `BENCH_EMS`, the Falcon before 2026-12-24).
- **0xca5a** : the picture from the stick : si = `4410` / 2, di = `440E` / 2 (towards 0) ; si > 0 : min(si + 8, 12) ; si < 0 : min(4 - si, 8) ;
  else di > 0 : min(di + 12, 16) ; di < 0 : min(-di, 4) ; else 0 -> `B344`.
- **0xcb3f** (from 0xd584, the front view, after the speeds 0x9b02 ; then 0x9723, the lights, 0xcf44, the screens 0xd428) : if `B344` <>
  `089C` : **0xcab9** : DEE6(`B436`) (the background), DED6 the picture `B344` at the hot spot `846`, `848`, DED6 the arm (picture 11h) at
  the hot spot + `089D`[`B344`] (x, y : a table of the data segment), into `BE82`, then shown ; `089C` = `B344`. `089C` = FFh :
  0xcb5e (the cockpit drawn again : `B436` = the screen's box then), 0xcf44, 0xc3e4.
- The box `83E`-`844` and the hot spot `846`, `848` : the cockpit file's block 13 at +0EAh (PCSHIP.V00 : 213, 157 - 296, 199 ; 247, 192 ;
  V01-V04, V15 : 120, 152 - 203, 199 ; 154, 187 ; V41 : 123, 153 - 195, 199 ; 159, 186). The background is the cockpit's picture, but
  where a screen (`B45C`, `B470`) crosses the box (PCSHIP.V03 : 5 lines) : 0xd2f7 (end of 0xd428) copies the screen there into it ;
  the screens are drawn after the hand.
- Model `hand.py` ; `hand.py check [N]` : WC2.EXE with EMS, random stick, missions 1 (V00) and 032 (V01) : the box on the screen and
  `BE82` after each 0xcb3f, 0 gap (330 images, pictures 0-3, 5, 6, 9-11, 13-15 : the keyboard's stick never reaches 4, 7, 8, 12, 16 there).

## The flight's other keys (0x6658, read 2026-12-24 ; the pause, the views from outside and the missile camera ported, the others not yet)
- No options screen in the flight (OPTIONS.V00 is the ready room's picture, 0x34ebc) : the PC's settings are keys, each with a message
  on the line (0x5227f) : Ctrl+S the sound effects (`070E`), Ctrl+M the music (`070C`), M the messages' speed (`7B74`, 1-5 : "MESSAGES SPEED
  IS NOW %d."), Ctrl + / - frames skipped (`00B4`, 0-4), Alt + / - the frame's duration (`00B6`, "%d/60th SEC FRAME DURATION."), Ctrl+V the
  version (a pause), V the radio's video images (`7B77` : "VIDEO IMAGES SUPRESSED" / "ENABLED").
- **P** (0x52350(1)) : "GAME PAUSED" in a box at the top of the view (0x37944 : 3Bh bytes of the near heap ; else on the message line),
  the game stopped until a key (0x7cfa), the box removed ; Ctrl+P : stopped until a key, no box.
- F5, F6 (0x48451), F7 (with a target), F9 (0x5afd : a wingman, 0x483ce(5, `43C7`)) : the views from outside ; F8 the missile camera
  (`46DA` : "MISSILE CAMERA ON" / "OFF") ; R the flight recorder (`BDA2`, never in the flight) ; D the damage screen (0xd632, 0xd694(0, 2)).
- Checked in the bench (BENCH_EMS=1, mission 1) : P shows the box, Space goes on ; F5, F6, F7, F9 the views from outside ; V its message.
- **The pause, ported** (2026-12-24 : `fl_pause` in fly.s, asked by `keys_step` in loop.i through `loop_pause` ; model `tools-py/wc/pause.py`,
  `pause.py check` : the box against the bench's screen, 0 pixel, the steps stopped, going on after Space) : the box drawn over the shown
  image, the image under it kept and put back ; a key down or a new mouse click ends it ; the clock taken again after it (no steps owed) ;
  P held : once (the original clears its keys' tables). Music and speech go on (interrupts), as the PC's. `scripts/pause_test.sh` : the
  Falcon's and the TT's box the original's colours (RGB565's rounding), the image still during it, moving after Space ; `CTRL=1` : no box.

## The views from outside : F5, F6, F7, F8, F9 (2026-12-24 ; `tools-py/wc/views.py`, `loop.change_view`, `loop.camera` ; 68030 `src/views.i`)
- 0x6658 : F5 -> 0x48451(5, 0), F6 -> 0x48451(15, 0), F7 -> 0x48451(8, 0) if a target (6FF4), each step while held (a turret left first,
  0x45600) ; F9, once : 0x5afd (43C7 = the next object of 0-9 after it whose type is 12 or more) then 0x483ce(5, 43C7) (view -1 first).
- 0x48451(view, seen) : nothing in the first 8 images (0x8ded) ; the same view : nothing, but 5 : 938B (the slow camera) = 1 - 938B (F5
  held : at each step) ; 43C7 = seen ; 6300 = max(10, radius of seen) (seen -1 : 10) ; 5 : 0x39b67(4), 0x48770 (1200 behind 43C7) ;
  8 : 0x39b67(4), the player's axes, still ; 15 : 0x2b6c0(1) ; then the camera 0x47a0e and the scenery 0x48a2c.
- The camera 0x47a0e : 5 : 0x47a32 (the death's chase, death.py) on 43C7 ; 8 (0x47f2e) : 300 right of the player, then 600 back from the
  target, looking at it (normalised, 0xe836) ; no target : 0x48451(0, 0) ; 15 : 0x2b6c0(0).
- 0x2b6c0(start) : start : 0x5a47 (the talk ends), 0x39b67(6 if 0x18514(0) >= 0x101D0 bytes free, else 4), the camera still. The ships of
  0-9 (type >= 12) : n > 1 : the centre = the sum of POS / n (C division of each), the farthest's distance from it (at least 0x4B000) ;
  beyond 0x1F4000 the player's instead ; n = 1 : the centre 400 right, top, front of the player (0xda64), 0x4B000. far = far / 8 x 9 +
  0x2BC00. Object 69 at the centre, right and top = 7C5C (255, 255, 255), looking at the player (0xd9a5) ; + right x far / 4, + top x
  150, + front x far ; the camera there, right and top 7C5C, looking at the centre (the player if the farthest is 10000 or more).
- The window (0x1018e) : 0x39b67(4) -> 0B25's (320 x 128 at line 24), 0x39b67(6) -> B24 = 5, 0B35's (320 x 200 at 0, 0) ; the port :
  P_VIEWS record 5 (the whole screen, no cockpit ; TL_ROWS 25), chosen for view 15 when B24 = 5 (`view_record`, fly.s).
- Checked : `test_views.py [N [SEED [FUNCTION]]]` (random states : 0x48451, 0x47a0e, 0x5afd ; then the original flown with F5, F6, F7, F9,
  F1, T : every 0x48451 and 0x47a0e : 0 gap ; masked : the display's own fields, window words of the cockpit views, the near heap) ;
  `ONLY=views scripts/loop68_test.sh` (0 gap ; the flight of loop68_test.sh presses F5, F6, F7, F9 too) ; `OUTSIDE=1 scripts/render_test.sh`
  (F5, F6, F7, F9 instead of F2-F4, those views compared on the whole screen) : 0 to 2 pixels in some images of view 5, the player's engine
  flame seen from outside (the same in RENDT8).
- **F8, the missile camera** (0x697d) : a turret left first ; once : DC = 0, 46DA = 46DA xor 1, the message line 0xc4bb : "MISSILE CAMERA
  ON" (DS:314, colour 8A86) or "OFF" (DS:326, 8A88), 20 steps ; 46DA = 0 at a flight's start (0x3ab2b). Return (0x6ac9) : after the missile
  fired (4689 ; a decoy, class 14h : 4689 = -1, nothing more), 46DA = 1 : 0x48451(7, 4689). 0x48451(7) : nothing without 4689 ; 0x487f2 :
  0x39b67(4), the camera 600 right of the missile (its right), its top the player's, looking at it, still ; CDF2 = 20h, CDF6 = 0.
  The camera 0x47ddc : the missile gone (4689 -1) : still, CDF6 + 1, its value before beyond 20 : 0x48451(0, 0) ; else v = missile -
  camera ; still guided (6FFE) : beyond (250 + 50) x 256 (class 13h : 800) : speed = v / ((CDF2 / 2) x 256), CDF2 = max(CDF2 - 1, 8)
  (0x757f) ; nearer : speed = v - normalised(v) x 250 (800) ; front = v (0xe836) ; then the camera + its speed (also when gone).
  Model `views.missile_start`, `views.missile_camera`, `weapons.missile_key` ; 68030 `v_missile_start`, `v_missile_camera`, `w_missile_key`
  (46DA, CDF2, CDF6 : the PC's order). Checked : `STATE=lock test_views.py` (a ship with missiles : the first mission's Ferret has none ;
  random view 7 cases, the missile gone, not guided, class 13h ; the original flown with F8 and Return), `FROM=lock ONLY=views
  scripts/loop68_test.sh`, `STATE=lock OUTSIDE=1 scripts/render_test.sh 900 3 4` (11 images of view 7 : 0 pixel).
- **The message line in the views from outside** : 0x7139 draws the text now (894) in every view at each image (0x717a ; box from 754,
  756 + B20 : line 14 of the whole screen in view 15, 38 in the band of views 5, 7, 8) ; a view's change ends it (0x39b67 -> the talk's
  end). Not in views 1 to 3 (render_test.sh : 0 pixel with their text given) nor 13. `rd_prepare` (radio_draw.i) ; `render_test.sh` gives
  those views the text 894 (the front view : 898, the text drawn while its band is kept, 918).
- **The target screen just changed** (0xd428) : screen 1 in another mode than the one drawn (0x9a00(1) : cleared) and now the targets'
  (3) : 0x2a020, drawn whole, not 0x2a318 : the lock's words untouched (46CD, the lock just ended, kept : 0x2a318 alone clears it when
  it draws the lock's outline). 0x2a020's state : a target not shown (70A8 = 1 and 70D0 >= 28h, or >= 14h with A8C[70D0] = 1 : kept) ;
  4696 : the wingman's target (468B) ; gone (type below 12, state 9) : TARGET = FFh, 4696 = 0 ; 46D3, its texts and the field they end
  in (0x8fe1(1, B446) : B34E) : the display. Seen as returning to view 0 in the fifth series' ship (`STATE=lock test_views.py`, 7 gaps on
  46CD) ; `instruments.target_first`, `in_screens` (instr.i) ; `test_loop68`'s instruments cases make that screen changed, 4696, 70A8 /
  70D0, the lock's words (0 gap).
- `ONLY=launch scripts/loop68_test.sh`'s 2 gaps of 30 (2026-12-24) : the test's state, not the code. The launched fighter takes its place in
  the formation of its pilot's top leader (0x323e3 : sector +1D of that leader, then its offset), and test_ai's `carrier` chose pilots by
  their own sector only : a leader in sector 22 (or 114...) reads a "sector" record inside the pilots' table (7AA9), outside state68's map :
  the 68030 and the model read different bytes there. No mission has such a pilot (checked on the 48 starts : every pilot of a ship, and
  his leaders, in sectors 0 to 9) : `test_ai.leaders_placed` ; 0 gap since (2 x launch in loop68, test_ai launch against the original).
- Two more states the game never has, met by the full loop68 (2026-12-24) : an INTEL slot (6E46) above 4 (0x3298c writes past its table
  of 5 words : `test_loop68.intel_slots`) ; the wingman on the enemies' side (his VID-COM options and the 3 taunts : 8, past the tables of 7
  options C3A6 / C2D7 : test_vidcom.state). Then the full loop68 (`VBL=250000`, 4980 cases and 200 steps) : 0 gap in all 167 groups.
- `test_vidcom.py 60 3`, key 03 : 1 gap in the PC's stack (FDF4-FDFF) : the test's mask, not a gap. SP is FF40 as the key's handler
  starts ; a message sent goes deeper than FE00, the mask's old start : now from SP - 400h (0 gap).
