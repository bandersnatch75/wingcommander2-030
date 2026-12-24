==============================================================================
              Wing Commander II - Atari Falcon030 port
                               version 0.1
==============================================================================

A port of Wing Commander II (PC DOS, Origin Systems, 1991) to the Atari
Falcon030 and TT030. In development: not playable yet. It contains nothing of
the original game: you need your own copy (GOG release). Developed and tested under the Hatari
emulator.


------------------------------------------------------------------------------
1. THE GAME
------------------------------------------------------------------------------


------------------------------------------------------------------------------
2. REQUIREMENTS
------------------------------------------------------------------------------

  - Atari Falcon030 (16 MHz), RGB monitor / TV (PAL 50 Hz) or VGA monitor;
  - memory: ;
  - also runs on: Atari TT030, Falcon with an accelerator card (CT60).

Installation: copy WC2.PRG and the .DAT files into the same folder, then
run WC2.PRG from the desktop.


------------------------------------------------------------------------------
3. CONTROLS
------------------------------------------------------------------------------

  Esc                 quit


------------------------------------------------------------------------------
4. FEATURES OF THE PORT
------------------------------------------------------------------------------

  - Flight at the original's pace: 15 steps per second.
  - RGB / TV and VGA monitors, TT030 and fast RAM detected at startup.
  - Clean return to the desktop.


------------------------------------------------------------------------------
5. CREDITS
------------------------------------------------------------------------------

Wing Commander II (PC DOS, 1991)
  Publisher ............. Origin Systems
  (developer, programming, graphics, music, cover art)

All graphics, music, sounds, texts and game design are those of the
original and belong to their authors and rights holders. This port is a
non-commercial project; it holds nothing of the original.

Third-party code the port directly relies on
  - (original code run or transcribed, players, decompressors...)

Tools used (not included in the program)
  - vasm and vlink (Volker Barthelmann, Frank Wille): 68030 assembler;
  - a56 (Quinn Jensen): DSP56001 assembler;
  - Hatari: Atari emulator; EmuTOS: free TOS;
  - Python, NumPy, Pillow, Capstone.
