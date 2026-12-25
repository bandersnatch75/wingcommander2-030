# Tests on real hardware

The port is developed and checked under Hatari (Falcon 16 MHz, EmuTOS 1.4). This list gathers
what Hatari cannot guarantee, to be checked on real machines. It grows as the work goes on:
**each feature that depends on the hardware adds its tests here** (video, sound, cache,
timings, controls, accelerator, TOS 4.04).

Result: `OK`, `KO` (with a description, a photo or a video of the screen), `-` (not done).
Note for each session: machine, memory, TOS, monitor, accelerator card, disk.

(Model of the atari-port-kit: the generic tests of the base are already here; add those of the
game.)

## Test kit

Prepared by `scripts/kit-test.sh` in `kit-test/`, in the release's layout (copy the whole folder
to the disk):

| File | Contents |
|---|---|
| `WC2.PRG` | the game as distributed |
| (its `VARIANTS`) | e.g. the busiest place with the frame rate on the screen (section D) |
| `BANCMEM.PRG` | tool: memory and display measures (section M); results in `MESURES.TXT` |
| `RASTEST.PRG` | tool: Videl raster effects (section R) |
| `DATA\` | the data (without the player's files: high scores, saves) |
| `README.TXT`, `TESTS.TXT`, `VERSION.TXT` | readme, this list, md5 and version |

## A. Startup and system

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| A1 | Startup under TOS 4.04 (real TOS, not EmuTOS) | from the desktop | starts without bombs | - |
| A2 | Return to the desktop | Esc on each screen | desktop intact: resolution, colours, mouse, sound off | - |
| A3 | Memory detection | 14 MB, then 4 MB | version chosen as planned | - |
| A4 | Reading the .DAT files on a real disk | IDE / CF / SCSI; time the loadings | no error; durations noted (Hatari: almost instant) | - |
| A5 | Started from a subfolder | kit in `C:\WC2\` | the .DAT files are found | - |
| A6 | With accessories / AUTO (NVDI...) | usual setup | no conflict (IKBD and VBL hooked) | - |
| A0 | Started on a machine that is not a target (ST / STE; `src/machcheck.i`) | run the game on an ST or STE (or in an emulator) | its message, "Machine found", a key: the desktop again, no bombs | Hatari (`scripts/machine-test.sh`, TOS 1.04 / 1.62 / 2.06 / 3.06): OK; real ST: - |
| A7 | A key held when the program takes the keyboard (the TOS's click and repeat off from the start: `falcon.i`, conterm `$484`) | hold a key during the start of the program; then quit, and press a key on the desktop | no click, no noise in the program; the desktop's click and repeat back after the exit (a key held at the takeover: clicks until the next key) | Hatari + EmuTOS: OK; real TOS: - |
| A9 | A crash : a clean exit (`falcon.i` ex_trap ; `EXT.PRG` : `MAIN_SRC=fly.s scripts/variant.sh EXT -DEX_TEST=40 -DNO_SOUND=1`) | run `EXT.PRG` : an illegal instruction at step 40 | "Exception 4, PC +..." on the desktop, a key, the desktop intact (colours, mouse, no sound) ; Hatari 2026-12-24 : OK | - |

## B. Video, RGB / TV (PAL 50 Hz)

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| B1 | 320x200 screen, 256 colours | game | stable picture, black borders outside the window, no tearing | - |
| B2 | Colours | compare with the Hatari captures | same shades | - |
| B3 | Television | if possible | whole picture visible (overscan) | - |
| B4 | 50 Hz rate, desktop in NTSC | original TOS 4.04 (CT60 off), desktop in NTSC (60 Hz); run the game, read the rate in the monitor menu; time a sequence (music) | 50 Hz in the menu; same duration as in PAL and under Hatari (`set_pal_mode`: VsetMode after VsetScreen; otherwise `measure_vbl` sets `vbl_60`). On beast-falcon, without the fix: 60 Hz, game and music 20 % too fast | - |

## C. Video, VGA (60 Hz)

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| C1 | 320x240 screen (doubled lines) | game | centred picture, clean black bands (black above and below the picture, not the desktop colour: `clear_margins`) | - |
| C2 | Speed of the game and the music | time a sequence in VGA and in RGB | same durations (`clock50`) | - |
| C3 | Smoothness | scrolling | slight judder expected (50 ticks on 60 frames) | - |

## D. Performance

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| D1 | Reference frame rate | a variant showing the frame rate on the screen (FRAMEWORK.md section 9), at the busiest places, in an autotest scenario (the same frames as under Hatari); give Hatari's values here (`scripts/fps.sh`) | as under Hatari, or note the gap (Videl bus stealing; Hatari's own costs: FRAMEWORK.md section 12) | - |

- `FLY.PRG`, instruments : T, N, L, F1-F4 one after the other : no trace left on the radar, the screen or the speeds (two screens) ; still 15 images/s.
- `LOCK.PRG` (data of the copy) : fight in a two-screen cockpit : W until Javelin HS, T, L ; behind an enemy the symbol closes in, the box blinks, Return ;
  images/s at 16 MHz (Hatari : 15) ; no trace left by ships, shots, dust behind the cockpit's frame, on the radar, at a flash ; both screens clean after F1-F4 and after T, N, W, G.
- `FLY.PRG` (free flight, build it at home : data of the copy) : 15 images/s at 16 MHz in Hatari ; on the real machine : regular when turning
  with ships in view, no tearing, F1-F4 without a flash, Esc back to a clean desktop.

## E. Sound

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| E1 | Music and sound effects | each level | like the original; no crackles | - |
| E3 | Flight (`FIGHT.PRG`, `LOCK.PRG`) | fly to the enemies, shoot, burn (Tab), lock, be hit | music changes with the fight (tail, missile, kill, last enemy) ; guns left / right ; alarm with shields gone ; 15 images/s kept ; no crackle when the screen is busy (DSP : 70 % at worst under Hatari) | - |
| E4 | Radio (`FIGHT.PRG`) | fly to the first navigation point, wait for the wingman's call, then fight | the wingman's voice clear, at the right pitch, with the music ; his face in the centre screen, its mouth moving, then the static ; the message line (OUT OF RANGE, ITTS ENGAGED) at the top, erased cleanly ; no crackle while he talks | - |
| E5 | Roland MT-32 on the MIDI port (`FIGHTM.PRG`, `SCENE.PRG` of `scripts/scene.sh`) | the machine's screen, key 3 at the sound's choice below it, wait for the 118 messages (~10 s) ; then the fight / the introduction | "Origin Sound System!" on the MT-32's display ; strings and brass of the Roland pieces, the effects through the MT-32, the voices still from the Falcon ; keyboard and mouse never stuck (shared ACIA interrupt) ; Esc during the start : no sound ; key 1 : no sound, the scene and the radio go on | - |
| E6 | Voices over the music (AdLib) | the introduction | the music dips while a line is said, back within a quarter of a second ; no click at the dip | - |
| E7 | A scene inside the flight (`FSCENE.PRG` run by the flight ; `scripts/flyscene.sh` : FIGHT, script 100 at step 40) | the scene full screen, then the cockpit | no flash at either change (the child gives the flight's Videl back) ; the music and the keys work again after it ; the flight does not jump ahead | - |
| E2 | Sound after returning to the desktop | Esc | silence; DSP and matrix given back to the system | - |

## F. Controls

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| F1 | Joystick (port 1, IKBD) | directions, diagonals, fire | immediate response | - |
| F2 | Jaguar/STE joypad (port A) | buttons, directions | **not simulated under Hatari** | - |
| F3 | Keyboard | game keys, Esc | as in Hatari | - |
| F4 | No joystick direction left held (`ikbd_resync`, IKBD `$16`; since kit 2026-11-29) | from the desktop, move the joystick and use the keyboard through the loadings and the start; then each menu by the keyboard only, without touching the joystick's fire | no menu moving by itself; the arrows answer at once (a lost joystick event left a direction held: Dangerous Racing's testers, TOS 4.04) | - |
| F5 | The cheats (`CAMP.PRG` in a flight, or `FIGHT.PRG` ; `FIGHT8.PRG` on a TT) | Ctrl+I, take hits ; Ctrl+I again ; T on an enemy, Ctrl+K | "INVULNERABILITY ON" on the centre screen, no damage ; "INVULNERABILITY OFF", damage again ; the target explodes as if shot, the kill counted, "TARGET DESTROYED" ; Ctrl+K on a friend or with no target : nothing | - |

## G. Accelerator card (CT60 / CT63, 68060)

Points of the base (falcon.i, ikbd.i), already handled:
- `flush_caches`: `cpusha bc` + branch cache (CABC) on 68060, CACR on 68030; to be called after
  any code modification (patches of an original sound player...).
- `show_screen`: `cpusha dc` before each screen change (ST-RAM in copyback mode).
- `read_pad`: waits with bus reads (no `nop`, too short on a 68060).
- Instructions missing from the 68060 to avoid: 64-bit `mulu.l`/`divu.l`, `movep`, `cas2`,
  `chk2`...
- Hatari: correct execution as a 68060, speed NOT representative.

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| G1 | Startup, CT60 on | game | as A1 | - |
| G2 | Sound with the CT60 | E1 | music right | - |
| G3 | Picture with the CT60 | game | no garbage (caches) | - |
| G4 | Game speed | time it as in C2 | same duration (logic at 50 Hz) | - |
| G5 | Joypad with the CT60 | F2 | as without the card | - |

## M. Memory and display measures (`BANCMEM.PRG`)

Run, wait ~10 s, read, press a key; keep `MESURES.TXT`. Hatari reference (bare Falcon):
ST-RAM ~7300 KB/s, 288x200 window ST->ST 14.4 ms, chunky->planes ~110 ms.

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| M1 | Bare Falcon, RGB | `BANCMEM.PRG` | results + `MESURES.TXT` | - |
| M2 | Falcon + CT60 | the same | copies to ST-RAM, 8 / 16 bits | - |

## R. Videl raster effects (`RASTEST.PRG`)

Keys 1 to 6: test; C: compensation of the fine scrolling; Esc: exit. Photo or video.

| No. | Test | Expected if it works | Result |
|---|---|---|---|
| R1 | Palette per band (1) | 8 colour bands on the left | - |
| R2 | Palette per line (2) | continuous gradient on the left | - |
| R3 | 16 colours per line (3) | shifted grey bands | - |
| R4 | Address per band (4) | bands at different speeds | - |
| R5 | Address + fine scrolling (5, C) | to the pixel, straight lines with or without C? | - |
| R6 | Fine scrolling of the whole screen (6, C) | the same | - |

## S. Sampler on the DSP (`SAMPB16.PRG`, `SAMPB24.PRG`, `SAMPB16L.PRG`, `SAMPB24P.PRG` ; with the OPL2 : `OSAMB13.PRG`, `OSAMB16.PRG`)

The cost of a music played with digital instruments (study, not in the game) : the 68030 streams each voice's 8-bit
bytes to the DSP every 1/60 s (`src/sampb.s`), the DSP resamples, pans and mixes them (`src/sam.a56`). Every voice plays
all the time (a buzz : 16 or 24 triangle waves, the low ones left, the high ones right) for 5 s after 6 s of silence ;
then the result on the screen and in the program's own file (`SAMPB16.TXT`, `SAMPB24.TXT`, `SAMPB16L.TXT`, `SAMPB24P.TXT`, next to it), a key. The words of a voice go to the DSP without waiting for the
port (the DSP is faster) ; `SAMPB24P` waits before each word (the safe way, slower). Hatari (bare Falcon, 24 585 Hz) :
16 voices 68030 11.7 %, DSP 34.8 % ; 24 voices 17.6 %, 52.3 % ; `SAMPB24P` 21.5 %, 55.8 % (the DSP's share counts its
waits for the 68030's words).

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| S1 | Its cost on a bare Falcon, RGB | each of the four, from the desktop ; bring back the four `.TXT` | the buzz clean for 5 s (no crackle, no stall, no hang) ; the MEASURE lines : 68030 and DSP used | - |
| S2 | Words without waiting (`SAMPB24` against `SAMPB24P`) | listen to both | the same buzz ; a word lost would make noise or hang `SAMPB24` : then only the waiting way works | - |
| S3 | Back to the desktop | after each | silence, the desktop's sound working (DSP and matrix given back) | - |
| S4 | The same with a CT60 | `SAMPB24.PRG` | the same ; the 68030's share lower | - |

**With the OPL2 on the same DSP** (`OSAMB13.PRG`, `OSAMB16.PRG` : `src/osamb.s`, `src/osam.a56` ; docs/decisions.md 2026-12-24, the effects
capped at 4 OPL2 channels) : 1 s of silence, then 4 OPL2 notes held (a chord, 6 s), then the chord and 13 or 16 voices (the buzz, 5 s) ; the
result on the screen and in `OSAMB13.TXT` / `OSAMB16.TXT`. Hatari (bare Falcon) : the 4 channels 19.0 % of the DSP ; with 13 voices 47.2 %
(68030 8.8 %), 16 voices 53.8 % (10.8 %). The real DSP is about twice as slow : 13 voices should just fit, 16 not (then : crackles,
or the chord and buzz slowed down, and a DSP share near 100 %).

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| S5 | The OPL2 and 13 voices, bare Falcon, RGB | `OSAMB13.PRG` from the desktop ; bring back `OSAMB13.TXT` | the chord clean, then chord and buzz clean for 5 s ; the MEASURE lines | - |
| S6 | The OPL2 and 16 voices | `OSAMB16.PRG` ; bring back `OSAMB16.TXT` | clean, or crackling : say which (the DSP's share tells the margin) | - |
| S7 | Back to the desktop | after each | silence, the desktop's sound working | - |

**The music with samples in the game (BETA)** (`BETA\` of the kit : `WC2.PRG`, `FLIGHT.PRG`, `FLIGHT8.PRG`, `FSCENE.PRG`, `DATA\SAMPLES.DAT` ;
docs/decisions.md 2026-12-25) : copy them over a game installed from the release (keep its own programs aside first), start `WC2.PRG`,
press 4 at the sound's choice (`4  DIGITAL INSTRUMENTS (BETA)`). The music is the Roland's, played by 13 sampled voices on the DSP ; the
effects on the OPL2 (4 channels at most). Hatari : the 68030's part ~4 % in a fight ; the real DSP is about twice as slow (S5 first).

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| S8 | The opening and the title | press 4, then watch | the orchestra's music in sampled instruments, in stereo, at its tempo ; ORIGIN FX's fireworks (OPL2) over it ; no crackle, no stall | - |
| S9 | Menus and scenes | a new game, the introduction, the pilots' room | the music, the voices of the scenes over it | - |
| S10 | A flight | the first mission : fly, shoot, take hits, the wingman's call | the music on, the guns, explosions and engines (OPL2), the speech ; the picture as smooth as with choice 2 | - |
| S11 | Back to CAMP, the next scene | land or F10 | the music again, no silence, no hang | - |
| S12 | Without the bank | rename `DATA\SAMPLES.DAT`, press 4 | the AdLib (choice 2) instead, no crash | - |

## T. TT030

| No. | Test | How | Expected | Result |
|---|---|---|---|---|
| T1 | Startup, TOS 3.06 | game | starts | - |
| T2 | Picture | game | centred window, doubled lines | - |
| T3 | Colours | compare with the Falcon | 12-bit TT palette | - |
| T4 | Return to the desktop | Esc | original resolution | - |
| T5 | AdLib emulated by the 68030 (sound's choice 2) | the opening, the title's music, a fight | the music at its tempo and pitch, the effects (guns, explosions, missiles, engines) ; no crackle, no stall of the picture ; the speech over the music at half | - |
| T6 | Campaign on a TT with 4 MB ST-RAM + TT-RAM (`CAMP.PRG`, header flags 7) | start, new game, first mission | no "Program too large" ; CAMP and FLIGHT8 load in TT-RAM ; the sound's choice offers no sound / MT-32 (no DSP) | - |
| T7 | The 8-bit flight (`FLIGHT8.PRG` run by CAMP ; `FIGHT8.PRG` alone) | fly, fight, turn the views, take hits | the cockpit and ships in the right colours, the empty space dark blue, the hit lights red, flashes ; smooth | - |
| T8 | Its speed (`FIGHT8B.PRG`) | note the MEASURE lines | shown ~6 ms per image (Hatari : logic 2.6, projection 2.6, drawing 3.7, shown 5.9 ms) | - |
| T9 | Back to CAMP after the flight on a TT | land or F10 | the base's scene in its colours, the TT palette right | - |
| T10 | Voices on the TT (DMA sound) | sound's choice 2 (voices only) then 3 (MT-32 + voices) ; the introduction of a new game, the wingman's call in the first mission | the voices clear, at the right pitch, no clicks between ticks, none cut ; with 3 the MT-32's music with them | - |
| T11 | The flight's pause on a TT (`FIGHT8.PRG`) | P, wait, Space ; Ctrl+P, a key | "GAME PAUSED" in a blue box with a red frame, the image still, the music going on ; Space : the box gone, the flight going on where it was ; Ctrl+P : no box | - |
| T12 | The views from outside on a TT (`FIGHT8.PRG`, then `CAMP.PRG` in a later mission with missiles) | F5, F5 again, F6, F7 (with a target, T), F9 several times, F1 ; F8 then Return (a missile) | F5 : behind the player (the band of 128 lines), slower after F5 again ; F6 : the whole screen ; F7 : at the target ; F9 : behind each ship of the wing in turn ; F1 : the cockpit again, its screens and lights right ; F8 : "MISSILE CAMERA ON", Return : the missile followed until it ends, then the cockpit | - |
