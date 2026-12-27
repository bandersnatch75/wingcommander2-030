==============================================================================
       Wing Commander II 030 - Atari Falcon030 and TT030 port
                       version 0.5.2 (test version)
==============================================================================

Wing Commander II 030 is an unofficial, non-commercial port of Wing Commander
II: Vengeance of the Kilrathi (PC DOS, Origin Systems, 1991) to the Atari
Falcon030 and TT030. The programs contain no code of the original game, nor
its graphics, music, texts or missions: you bring your own copy (the GOG
version), and the Atari converts it once, at the first start.

This is a test version, developed and tested under the Hatari emulator.
Thank you for trying it and for reporting what you see (section 6).

New in 0.5.2: the big ships are drawn from every side: the Broadsword seen
from behind in the autopilot's view (only its engines' flames were seen),
the Concordia in sight at the return of Niven's missions. The flight reads
only the pictures its mission uses: on a Falcon of 14 MB without fast RAM,
the scenes inside a flight now play (they were skipped for lack of memory).
Players of 0.5.1: copy the new programs over the old ones; their first
start makes DATA\FLIGHT.DAT and the CPITnn.DAT files again (about a minute
on a standard Falcon), the other files of DATA are kept.

New in 0.5.1: the joypad in flight as in Wing Commander I 030: C =
afterburner, Option = navigation map, Pause = pause, keypad 0-9 = the
VID-COM's digits, * / # = slower / faster, read at every frame (section 4);
the keypad's + and - work in flight (they did nothing).
Players of 0.5: copy FLIGHT.PRG over the old one (or all the programs).

New in 0.5: the freezes and crashes in the cinematics and briefings after
the third or fourth mission are fixed (the scenes' programs ran out of
stack). On a standard Falcon (16 MHz, no fast RAM), the flight is lighter,
like in Wing Commander I 030: the game runs about 15% slower, a hit flashes
a red frame around the cockpit's windows instead of the whole window, and
the gauges are drawn only when they change. An accelerated Falcon, a CT60
or a TT play as before.
Players of 0.4: copy the new programs over the old ones (DATA is kept).

New in 0.4: Special Operations 1 and 2, the two add-on campaigns (SO1.PRG
and SO2.PRG), with their new ships, weapons and missions; two cheats in
flight, Ctrl I (invulnerable) and Ctrl K (the target destroyed) (section 4).
Players of 0.3: copy the new programs over the old ones; the first start of
any of them makes the new files in DATA (the others are kept).

New in 0.3: a new sound choice on the Falcon, DIGITAL INSTRUMENTS (BETA): the
music of the Roland MT-32 played by sampled instruments on the DSP.


------------------------------------------------------------------------------
1. WHAT YOU NEED
------------------------------------------------------------------------------

  - An Atari Falcon030 (16 MHz; an accelerator or a CT60 works too) with
    14 MB of memory, RGB monitor / TV (PAL 50 Hz) or VGA monitor, a hard
    disk with about 40 MB free (your copy and the converted files).
  - Or an Atari TT030 with a colour monitor, TT-RAM and a hard disk. Never
    tested on a real TT: please report (section 6). 256 colours; the AdLib's
    music is synthesised by the 68030 (the TT has no DSP).
  - Your own copy of Wing Commander II from GOG ("Wing Commander II: Deluxe
    Edition"): the files WC2.EXE, SO1.EXE, SO2.EXE and the folder GAMEDAT.
      Windows: the folder where GOG installed the game.
      Mac: inside the application, in Contents/Resources/game.
      The offline installer of GOG can also be unpacked with innoextract.
  - Optional: a Roland MT-32 (or CM-32L / CM-64) on the MIDI OUT port.
    Without one, the Falcon's DSP plays the PC's AdLib music.


------------------------------------------------------------------------------
2. INSTALLATION
------------------------------------------------------------------------------

  1. Copy the six programs (WC2.PRG, SO1.PRG, SO2.PRG, FLIGHT.PRG,
     FLIGHT8.PRG, FSCENE.PRG) and the folder DATA of the archive (it holds SAMPLES.DAT, the sampled
     instruments) into a folder of the hard disk.
  2. Copy WC2.EXE, SO1.EXE, SO2.EXE and the whole folder GAMEDAT of your GOG
     copy into that same folder:
         WC2.PRG
         SO1.PRG
         SO2.PRG
         FLIGHT.PRG
         FLIGHT8.PRG
         FSCENE.PRG
         DATA\SAMPLES.DAT
         WC2.EXE
         SO1.EXE
         SO2.EXE
         GAMEDAT\...
  3. Run WC2.PRG from the desktop (Wing Commander II); SO1.PRG and SO2.PRG
     start Special Operations 1 and 2, as SO1.EXE and SO2.EXE on the PC.

At the first start the program checks your copy (size and CRC32 of each file
it reads; a file missing or different is named on the screen), then converts
it into the folder DATA (20 files, about 13 MB written; about 2 minutes under
the Hatari emulator, it can take longer on a real machine). The next starts
read DATA directly. Keep WC2.EXE and GAMEDAT: the game still reads the
scenes, the speech and the pictures there, and saves your games in
SAVEGAME.WC2 (Special Operations: SAVEGAME.SO1, SAVEGAME.SO2). To convert again, delete the files of DATA except SAMPLES.DAT.


------------------------------------------------------------------------------
3. WHAT WORKS IN THIS VERSION
------------------------------------------------------------------------------

  - The opening (the orchestra, Origin FX), the title and its animation.
  - A new campaign, or a pilot transferred from Wing Commander I; the
    personnel database; the saved games (in the PC's SAVEGAME.WC2).
  - The cinematics and the briefings, spoken, with their subtitles.
  - The whole campaign: its missions, their navigation points, waves and
    scripts, the scenes inside the flights; the cockpits of the ships, their
    screens (weapons, damage, target, navigation, VID-COM), the radio with
    the pilots' faces and voices, the navigation map, the views from the
    cockpit and from outside, the camera on the missile, the pause, the
    autopilot, the jumps, the landing; the ejection, the death.
  - Capital ships, turrets, carriers launching fighters, asteroid and mine
    fields, guided missiles and torpedoes.
  - Music and sound effects: the PC's AdLib card (its OPL2 chip synthesised
    by the Falcon's DSP, or by the 68030 on the TT), or a Roland MT-32.
  - BETA, Falcon only: the MT-32's music played by 13 sampled voices on the
    DSP, the sound effects on its AdLib chip (4 of its channels). Not yet
    tried on a real Falcon: its DSP may be short of time (crackles or a
    slower music: please report).

  - Special Operations 1 and 2: their introductions, menus and missions,
    a pilot transferred from Wing Commander II (or, for the second, from
    the first Special Operations).

If a program crashes, it goes back to the desktop with "Exception", a
number and two addresses: please note that line.


------------------------------------------------------------------------------
4. CONTROLS
------------------------------------------------------------------------------

At the start, on the screen of the machine, choose the sound: 1 no sound,
2 the AdLib, 3 a Roland MT-32 on the MIDI port, 4 digital instruments (BETA,
on a Falcon: DATA\SAMPLES.DAT needed, else the AdLib) (without a key, 2 is
chosen after 10 s).

Those of the PC version (see its manual): keyboard and mouse. The main ones:

  Arrows, numeric keypad    steer
  Space                     fire the guns
  Return                    fire a missile
  + / -                     faster / slower
  Backspace                 stop
  Tab                       afterburner
  G, W                      next gun, next missile
  T, L                      next target, lock the target
  A                         autopilot
  J                         jump
  C                         VID-COM (the radio), then its menu's digits
  N                         navigation map (when the screen shows it)
  F1-F4                     views from the cockpit
  F5-F9                     views from outside (F8: the camera on the
                            missile)
  P                         pause (Ctrl P: without its box)
  Ctrl E                    eject
  Ctrl I                    cheat: invulnerable on / off (a message says which)
  Ctrl K                    cheat: the target destroyed (an enemy ship)
  Esc, Space                skip a scene
  F10                       the mission counted as carried out (for
                            testing)
  Esc (in flight)           back to the pilots' room, mission given up

Joypad on port A (Falcon), in flight: directions = arrows, A = guns,
B = missile, C = afterburner, Option = navigation map, Pause = pause (a
button goes on), keypad 0-9 = the VID-COM's digits, * / # = slower / faster.

Joystick (Atari, the port next to the mouse): directions = arrows, fire =
guns. The PC game had an analog stick; an Atari stick is on or off, so it
steers like the arrows held down.


------------------------------------------------------------------------------
5. FEATURES OF THE PORT
------------------------------------------------------------------------------

  - The logic of the original reimplemented on the 68030 and checked
    against it, at its own pace: 15 steps per second (about 13 on a
    standard Falcon, to keep the flight smooth).
  - 16-bit true colour on the Falcon, 256 colours on the TT.
  - RGB / TV and VGA monitors detected at startup; clean return to the
    desktop.
  - The Roland MT-32 driven like on the PC (MIDI OUT port); the PC's AdLib
    driver, and its OPL2 chip synthesised by the DSP.


------------------------------------------------------------------------------
6. REPORTING
------------------------------------------------------------------------------

Please give: the machine (Falcon, accelerator, memory, TOS), the monitor,
MT-32 or not, what you did, and what happened (the message on the screen
if the game went back to the desktop; a photo helps).


------------------------------------------------------------------------------
7. CREDITS AND LEGAL
------------------------------------------------------------------------------

Wing Commander II: Vengeance of the Kilrathi (PC DOS, 1991), Origin Systems.

Wing Commander is a trademark of Electronic Arts Inc. This project is not
affiliated with, endorsed or sponsored by Electronic Arts or Origin
Systems; the name is used only to identify the game. All graphics, music,
sounds, texts and game design are those of the original and belong to
their rights holders.

The port (the programs and their sources) is free software under the MIT
licence: see LICENSE.TXT. One exception: the synthesis of the AdLib's chip
(on the DSP, and on the 68030 for the TT) is under the GNU LGPL, version 2.1
or later: see LGPL.TXT.

The sampled instruments (DATA\SAMPLES.DAT, choice 4): a selection of the
Fluid R3 GM SoundFont, Copyright 2000-2002, 2008 Frank Wen, 2008 Toby Smithe,
MIT licence: see FLUIDR3.TXT.

Thanks to Nuke.YKT for Nuked OPL3 (https://github.com/nukeykt/Nuked-OPL3,
Copyright (C) 2013-2020 Nuke.YKT, GNU LGPL): the envelope of that synthesis
was written after reading it, and it was the reference to check it against.
The sources of the whole port, to change and rebuild it:
https://github.com/bandersnatch75/wingcommander2-030

The TT's chunky to planar conversion: the c2p1x1_8 routine of Mikael Kalms.

Return to the desktop (its screen mode given back exactly on exit): the order
and the waits of the Videl save / restore of Miro Kropacek's (mikrosk) ScummVM
Atari backend (backends/graphics/atari/atari-graphics-asm.S, 2023,
https://github.com/mikrosk/scummvm), itself after FreeMiNT; our own code.

Tools used (not included in the programs)
  - vasm and vlink (Volker Barthelmann, Frank Wille): 68030 assembler;
  - a56 (Quinn Jensen): DSP56001 assembler;
  - Hatari: Atari emulator; EmuTOS: free TOS;
  - Python, NumPy, Pillow, Capstone, Unicorn; DOSBox (the reference).
