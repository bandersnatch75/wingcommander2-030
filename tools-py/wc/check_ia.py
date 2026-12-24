#!/usr/bin/env python3
# Checks the modelled functions of the AI (ia.py) against the original, on real steps of the combat
# of the TrainSim (bench.py) : at the entry of each function, DGROUP and the arguments ; at the return,
# DGROUP and the value returned ; the model replays the call on the copy : whole DGROUP (outside the stack)
# and value returned identical expected.
# Usage : check_ia.py [-t] [-c] [-k] [-m MANOEUVRE] [salthi|dralthi|krant|gratha] [STEP [SEED]] [FUNCTION...]
# (offsets in hex ; default : all). -m : at each entry into 0x477e8, manoeuvre forced (stage
# 0) if the ship has another one : to check those the TrainSim does not choose ; -t : the
# player aims at the opponent (mouse on its position on the screen) and fires (button held) ; -c : every
# 60 steps, the opponent is placed against the player (impact of ships) ; -v N : every N steps, the player at the
# chosen navigation point ; -a N : key A (auto
# pilot) at step N ; -e N : Ctrl E (ejection) at step N ; -l N : at step N, player placed in front of
# the carrier (radius + 400), facing it, B8 / C9C = 1 (landing) ; -g : functions of the overlays
# recognised at each instruction (slow ; overlays moved after their reading) ; -q : no random keys or mouse (the path of the script) ; -p : hooks placed before
# the click on the opponent (preparation of the mission, 0x305c7, then STEP steps) ; -s SCRIPT : other
# path up to the flight (scripts/campaign.txt : first mission of the campaign).
import random
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bench
import asteroids as AST
import ia
import mission
import trainsim
import radio
import test_flight
from overlays import overlays
from unicorn import UC_HOOK_CODE

EXE = test_flight.EXE
RATE = __import__("os").environ.get("RATE") == "1"
OVS = overlays(EXE)

# offset -> (model, number of arguments, value returned : 0 none, 16 ax, 32 dx:ax)
FUNCTIONS = {
    0x27DE1: (ia.F_27de1, 2, 16), 0x27E1D: (ia.F_27e1d, 2, 16), 0x27E41: (ia.F_27e41, 2, 0),
    0x27EAD: (ia.F_27ead, 2, 0), 0x44DF8: (ia.F_44df8, 2, 16), 0x44E25: (ia.F_44e25, 2, 0),
    0x44E3F: (ia.F_44e3f, 1, 0), 0x4588F: (ia.F_4588f, 2, 0), 0x2D1C9: (ia.F_2d1c9, 1, 0),
    0x44E62: (ia.F_44e62, 2, 0), 0x44F12: (ia.F_44f12, 2, 16), 0x450F5: (ia.F_450f5, 2, 16),
    0x45162: (ia.F_45162, 1, 16), 0x45353: (ia.F_45353, 1, 16), 0x2D09B: (ia.F_2d09b, 2, 0),
    0x2D124: (ia.F_2d124, 2, 0), 0x2D1ED: (ia.F_2d1ed, 1, 16),
    0x4596C: (ia.F_4596c, 1, 0), 0x458E1: (ia.F_458e1, 1, 0), 0x44EB2: (ia.F_44eb2, 1, 0),
    0x44EE4: (ia.F_44ee4, 1, 16), 0x45440: (ia.F_45440, 1, 16), 0x43ED8: (ia.F_43ed8, 2, 0),
    0x43BC7: (ia.F_43bc7, 4, 0), 0x43AF5: (ia.F_43af5, 3, 0), 0x2F80D: (ia.F_2f80d, 2, 0),
    0x43CB3: (ia.F_43cb3, 1, 0), 0x43DB7: (ia.F_43db7, 1, 16), 0x43E01: (ia.F_43e01, 1, 16), 0x427BB: (ia.F_427bb, 1, 0), 0x4264A: (ia.F_4264a, 1, 0), 0x4260F: (ia.F_4260f, 3, 16),
    0x425F3: (ia.F_425f3, 1, 16), 0x45821: (ia.F_45821, 2, 0), 0x4567E: (ia.F_4567e, 1, 0), 0x455EF: (ia.F_455ef, 1, 0), 0x421CD: (ia.F_421cd, 1, 0),
    0x4646E: (ia.F_4646e, 1, 16), 0x46435: (ia.F_46435, 5, 16), 0x45841: (ia.F_45841, 2, 0),
    0x457FA: (ia.F_457fa, 2, 0), 0x457A6: (ia.F_457a6, 2, 0), 0x45589: (ia.F_45589, 1, 16),
    0x451DD: (ia.F_451dd, 1, 16), 0x45F97: (ia.F_45f97, 1, 16), 0x2F637: (ia.F_2f637, 2, 16),
    0x45AFA: (ia.F_45afa, 2, 16), 0x45CB9: (ia.F_45cb9, 2, 16), 0x45A56: (ia.F_45a56, 2, 16),
    0x4546B: (ia.F_4546b, 2, 16), 0x45500: (ia.F_45500, 1, 16), 0x46388: (ia.F_46388, 1, 16),
    0x43E60: (ia.F_43e60, 1, 0), 0x42069: (ia.F_42069, 1, 16), 0x420B3: (ia.F_420b3, 1, 16),
    0x44541: (ia.F_44541, 1, 16), 0x44565: (ia.F_44565, 1, 16), 0x44740: (ia.F_44740, 2, 16),
    0x447F2: (ia.F_447f2, 2, 16), 0x44596: (ia.F_44596, 2, 16), 0x44859: (ia.F_44859, 2, 0),
    0x448ED: (ia.F_448ed, 2, 0), 0x444C9: (ia.F_444c9, 1, 0), 0x449D4: (ia.F_449d4, 1, 0),
    # aim
    0x8CD1: (ia.F_8cd1, 2, 32), 0x8BA1: (ia.F_8ba1, 1, 16), 0x8BCB: (ia.F_8bcb, 1, 16),
    0x27262: (ia.F_27262, 2, 0), 0x28026: (ia.F_28026, 6, 16), 0x28149: (ia.F_28149, 3, 0),
    0x28177: (ia.F_28177, 2, 0), 0x281AC: (ia.F_281ac, 2, 0), 0x28205: (ia.F_28205, 2, 0),
    0x28268: (ia.F_28268, 2, 0),
    # manoeuvres
    0x465F0: (ia.F_465f0, 1, 0), 0x465FB: (ia.F_465fb, 1, 0), 0x45865: (ia.F_45865, 2, 0),
    0x46709: (ia.F_46709, 1, 0), 0x4593E: (ia.F_4593e, 1, 0), 0x45A3B: (ia.F_45a3b, 1, 16),
    0x44B9C: (ia.F_44b9c, 2, 0), 0x476B7: (ia.F_476b7, 2, 0), 0x4754C: (ia.F_4754c, 3, 0),
    0x47602: (ia.F_47602, 2, 0), 0x47304: (ia.F_47304, 2, 0), 0x46F4D: (ia.F_46f4d, 2, 0),
    0x470DC: (ia.F_470dc, 2, 0), 0x4712D: (ia.F_4712d, 2, 0), 0x46CA9: (ia.F_46ca9, 2, 0),
    0x46FAB: (ia.F_46fab, 2, 0), 0x4779E: (ia.F_4779e, 2, 0), 0x46902: (ia.F_46902, 2, 0),
    0x46D0A: (ia.F_46d0a, 2, 0), 0x47372: (ia.F_47372, 2, 0), 0x47397: (ia.F_47397, 2, 0),
    0x474D6: (ia.F_474d6, 2, 0), 0x46E03: (ia.F_46e03, 2, 0), 0x473F4: (ia.F_473f4, 2, 0),
    0x47280: (ia.F_47280, 2, 0), 0x46FE6: (ia.F_46fe6, 2, 0), 0x4680A: (ia.F_4680a, 2, 0),
    0x468C3: (ia.F_468c3, 2, 0), 0x47238: (ia.F_47238, 2, 0), 0x46D45: (ia.F_46d45, 2, 0),
    0x46988: (ia.F_46988, 2, 0), 0x46A25: (ia.F_46a25, 2, 0), 0x46BFE: (ia.F_46bfe, 2, 0),
    0x4666F: (ia.F_4666f, 2, 0), 0x46DB4: (ia.F_46db4, 2, 0), 0x46E55: (ia.F_46e55, 2, 0),
    0x477C6: (ia.F_477c6, 2, 0), 0x46884: (ia.F_46884, 2, 0), 0x47021: (ia.F_47021, 2, 0),
    0x471A4: (ia.F_471a4, 2, 0), 0x47420: (ia.F_47420, 2, 0), 0x474AC: (ia.F_474ac, 2, 0),
    0x47617: (ia.F_47617, 2, 0), 0x46722: (ia.F_46722, 2, 0), 0x4762D: (ia.F_4762d, 2, 0),
    0x4661E: (ia.F_4661e, 2, 0), 0x46834: (ia.F_46834, 2, 0),
    0x2F67E: (ia.F_2f67e, 1, 16), 0x24FAD: (ia.F_24fad, 1, 16), 0x303CF: (ia.F_303cf, 1, 16), 0x2244C: (ia.F_2244c, 1, 0),
    # preparation of the mission (mission.py, -p)
    0x305C7: (mission.F_305c7, 2, 0), 0x3601A: (mission.F_3601a, 2, 0),
    0x3F51E: (mission.F_3f51e, 1, 0), 0x30627: (mission.F_30627, 0, 0),
    0x31C3E: (mission.F_31c3e, 0, 0), 0x46068: (mission.F_46068, 1, 16),
    0x3F6F7: (mission.F_3f6f7, 0, 0), 0x30E9F: (mission.F_30e9f, 1, 0),
    0x487BE: (AST.F_487be, 0, 0), 0x49196: (AST.F_49196, 0, 0), 0x490B7: (AST.F_490b7, 0, 0),
    0x48ED8: (AST.F_48ed8, 0, 16), 0x49123: (AST.F_49123, 1, 0),
    0x4879A: (lambda m, a: AST.F_4879a(m, ((a & 0xFF) ^ 0x80) - 0x80), 1, 0),
    0x48FCB: (AST.F_48fcb, 2, 0), 0x48F22: (AST.F_48f22, 1, 0), 0x48F3E: (AST.F_48f3e, 1, 0),
    0x48818: (AST.F_48818, 2, 0), 0x48EA0: (AST.F_48ea0, 1, 16), 0x48C7B: (AST.F_48c7b, 2, 16),
    0x48E80: (AST.F_48e80, 0, 16), 0x3E769: (ia.F_3e769, 1, 0), 0x210BE: (ia.F_210be, 0, 0), 0x3B300: (mission.F_3b300, 0, 0),
    0x30CEA: (mission.F_30cea, 0, 0), 0x30D29: (mission.F_30d29, 0, 0), 0x3F459: (mission.F_3f459, 0, 0), 0x31763: (ia.F_31763, 1, 0), 0x2B816: (AST.F_2b816, 2, 0),
    0x4868F: (lambda m, j, x, y, z: AST.F_4868f(m, j, [x, y, z]), 4, 0), 0x22B25: (mission.F_22b25, 1, 16),
    0x460DC: (mission.F_460dc, 2, 16), 0x304A9: (mission.F_304a9, 0, 0),
    0x2A1BD: (mission.F_2a1bd, 2, 0), 0x2A893: (mission.F_2a893, 0, 0),
    0x3B4EE: (mission.F_3b4ee, 0, 0), 0x6D7D: (mission.F_6d7d, 0, 16),
    # TrainSim stages: Victory, fireworks, Game Over (trainsim.py)
    0x3B5C1: (trainsim.victory, 0, 0), 0x3B755: (trainsim.game_over, 0, 0),
    0x3ADE0: (trainsim.F_3ade0, 0, 0), 0x3AE00: (trainsim.F_3ae00, 2, 16),
    # high scores, new campaign reset
    0x37869: (trainsim.F_37869, 0, 0), 0x40BA8: (trainsim.F_40ba8, 0, 0), 0x367A0: (trainsim.F_367a0, 0, 0),
    0x40B42: (trainsim.F_40b42, 1, 16), 0x40B68: (trainsim.F_40b68, 2, 16), 0x40A97: (trainsim.F_40a97, 0, 0),
    0x40A69: (trainsim.F_40a69, 3, 0),
    # radio (VID-COM: radio.py)
    0x25ED8: (radio.F_25ed8, 1, 0), 0x267F7: (radio.F_267f7, 3, 0), 0x25DC4: (radio.F_25dc4, 0, 0),
    0x25DFC: (radio.F_25dfc, 0, 0), 0x42245: (ia.F_42245, 0, 0), 0x457D0: (ia.F_457d0, 2, 0),
    0x4549B: (ia.F_4549b, 1, 16),
    0x2A1A4: (mission.F_2a1a4, 2, 0),
    # ejection (Ctrl E) : cinematic, scripted camera, pilot lost
    0x3B960: (mission.F_3b960, 0, 0), 0x249EA: (mission.F_249ea, 0, 0),
    0x4A6E5: (ia.F_4a6e5, 1, 0), 0x4A68D: (ia.F_4a68d, 0, 0), 0x3BE82: (mission.F_3be82, 0, 0),
    # landing : cinematic, sprites of the scenes
    0x3C22E: (mission.F_3c22e, 1, 0), 0x39424: (lambda m, x, y, dx, dy, img, e, a, d, i: mission.F_39424(m, i, x, y, dx, dy, img, e, a, d), 9, 0), 0x392A5: (mission.F_392a5, 1, 0),
    0x30D62: (mission.F_30d62, 0, 0),
    # debriefing : scene of the hangar, state of the fighter, context of the subtitles, fonts
    0x39C55: (mission.F_39c55, 1, 0), 0x394D3: (mission.F_394d3, 0, 0), 0x6F38: (mission.F_6f38, 0, 16),
    0x54AA: (mission.F_54aa, 0, 0), 0x74E5: (mission.F_74e5, 4, 0),
    # end of the mission : release, records, summary
    0x3F63C: (mission.F_3f63c, 0, 0), 0x3EF82: (mission.F_3ef82, 0, 0), 0x3F66B: (mission.F_3f66b, 0, 0),
    0x40143: (mission.F_40143, 0, 0),
    0x42A64: (ia.F_42a64, 1, 0), 0x4283B: (ia.F_4283b, 1, 0), 0x4296B: (ia.F_4296b, 1, 0), 0x42A39: (ia.F_42a39, 1, 0),
    0x30325: (ia.F_30325, 1, 0), 0x462C6: (ia.F_462c6, 2, 16), 0x46164: (ia.F_46164, 2, 0), 0x4624E: (ia.F_4624e, 2, 0),
    0x46277: (ia.F_46277, 2, 16), 0x26EC9: (ia.F_26ec9, 2, 16), 0x40120: (mission.F_40120, 3, 0), 0x40301: (mission.F_40301, 0, 0), 0x40473: (mission.F_40473, 0, 0), 0x26470: (radio.F_26470, 0, 0), 0x266F9: (radio.F_266f9, 0, 16), 0x40C66: (mission.F_40c66, 0, 0),
    0x4026E: (mission.F_4026e, 0, 16), 0x402AF: (mission.F_402af, 0, 16),
    0x2A9A6: (ia.F_2a9a6, 0, 0), 0x2F87D: (ia.F_2f87d, 1, 0), 0x44DE3: (ia.F_44de3, 1, 16),
    0x26BDA: (ia.F_26bda, 1, 32), 0x4522E: (ia.F_4522e, 2, 0), 0x27F90: (ia.F_27f90, 2, 16),
    0x44018: (ia.F_44018, 3, 0), 0x440ED: (ia.F_440ed, 3, 0), 0x459AE: (ia.F_459ae, 3, 0),
    0x45299: (ia.F_45299, 1, 16), 0x4573C: (ia.F_4573c, 2, 0), 0x453A9: (ia.F_453a9, 1, 16),
    0x477E8: (ia.F_477e8, 1, 0),
    # the sound's director of the flight
    0x8247: (ia.F_8247, 0, 0), 0x814D: (ia.F_814d, 0, 0), 0x80DB: (ia.F_80db, 0, 16),
    0x463C0: (ia.F_463c0, 1, 16), 0x4555B: (ia.F_4555b, 1, 16),
    # shot
    0x2E92D: (ia.F_2e92d, 2, 16), 0x2E960: (ia.F_2e960, 3, 16), 0x27613: (ia.F_27613, 3, 0),
    0x27C33: (ia.F_27c33, 1, 0), 0x27AE2: (ia.F_27ae2, 1, 0), 0x27BC4: (ia.F_27bc4, 2, 0),
    0x284C7: (ia.F_284c7, 3, 0), 0x28668: (ia.F_28668, 3, 0), 0x26AD0: (ia.F_26ad0, 1, 16),
    0x2CACC: (ia.F_2cacc, 3, 0), 0x2C8B0: (ia.F_2c8b0, 3, 16), 0x2C945: (ia.F_2c945, 2, 16),
    0x2C918: (ia.F_2c918, 2, 16), 0x2C9C0: (ia.F_2c9c0, 2, 0), 0x84B2: (ia.F_84b2, 3, 0),
    0x2F228: (ia.F_2f228, 2, 16), 0x2F782: (ia.F_2f782, 4, 16), 0x2B534: (ia.F_2b534, 1, 0),
    0x286E6: (ia.F_286e6, 1, 0),
    0x2EA1D: (ia.F_2ea1d, 2, 0), 0x45C3F: (ia.F_45c3f, 2, 0),
    # roots
    0x42C7C: (ia.F_42c7c, 1, 0), 0x41F68: (ia.F_41f68, 1, 0), 0x421AC: (ia.F_421ac, 2, 0),
    0x42DF7: (ia.F_42df7, 1, 0), 0x4310F: (ia.F_4310f, 1, 0),
    # big ships (orders 0, 7, 10 ; their guns), dormant ships (2026-11-01)
    0x4334E: (ia.F_4334e, 1, 0), 0x2F0FF: (ia.F_2f0ff, 1, 16), 0x45DCF: (ia.F_45dcf, 2, 16),
    0x431CB: (ia.F_431cb, 1, 0), 0x43259: (ia.F_43259, 1, 0), 0x432F1: (ia.F_432f1, 1, 0),
    0x281C7: (ia.F_281c7, 2, 0), 0x41EA8: (ia.F_41ea8, 1, 0), 0x41D40: (ia.F_41d40, 1, 0),
    0x30190: (ia.F_30190, 2, 16), 0x28318: (ia.F_28318, 2, 0), 0x42AD1: (ia.F_42ad1, 1, 0),
    0x301D6: (ia.F_301d6, 1, 0), 0x30279: (ia.F_30279, 1, 0), 0x434CF: (ia.F_434cf, 1, 0),
    # collisions and damage
    0x8EE0: (ia.F_8ee0, 2, 16), 0x28434: (ia.F_28434, 1, 16),
    # lifetime, explosions
    0x2ACF9: (ia.F_2acf9, 0, 0), 0x286B8: (ia.F_286b8, 0, 16),
    0x2E647: (ia.F_2e647, 1, 16), 0x2E67F: (ia.F_2e67f, 2, 0), 0x2E449: (ia.F_2e449, 1, 16), 0x2D666: (ia.F_2d666, 1, 16), 0x2D723: (ia.F_2d723, 1, 0),
    0x2E7C5: (ia.F_2e7c5, 2, 16), 0x2E03B: (ia.F_2e03b, 1, 0),
    # shot that hits
    0x2B89D: (ia.F_2b89d, 1, 0), 0x28802: (ia.F_28802, 3, 0), 0x2CFD7: (ia.F_2cfd7, 1, 0),
    0x46036: (ia.F_46036, 2, 16), 0x45FCD: (ia.F_45fcd, 1, 16), 0x2D349: (ia.F_2d349, 4, 0),
    0x5537: (ia.F_5537, 0, 0),
    # damage to the systems, cockpit
    0x2D78B: (ia.F_2d78b, 4, 0), 0x2DB23: (ia.F_2db23, 3, 0), 0x2238C: (ia.F_2238c, 3, 16),
    0x222C0: (ia.F_222c0, 1, 16), 0x22029: (ia.F_22029, 1, 16), 0x2DAA3: (ia.F_2daa3, 1, 0),
    0x26BA5: (ia.F_26ba5, 3, 0), 0x26B7D: (ia.F_26b7d, 2, 0), 0x26B0D: (ia.F_26b0d, 1, 0),
    0x2DF6D: (ia.F_2df6d, 2, 0), 0x2D2B8: (ia.F_2d2b8, 2, 0), 0x2C972: (ia.F_2c972, 2, 16),
    # destruction, victory, radio
    0x24410: (ia.F_24410, 2, 0), 0x30447: (ia.F_30447, 1, 0), 0x2E213: (ia.F_2e213, 3, 0),
    0x2E295: (ia.F_2e295, 2, 0), 0x7FFF: (ia.F_7fff, 2, 0), 0x2E30A: (ia.F_2e30a, 2, 0),
    0x2E36E: (ia.F_2e36e, 1, 16), 0x28AE9: (ia.F_28ae9, 3, 0),
    # new wave, creation of a ship, order 4, modes 1 and 8
    0x2CACC: (ia.F_2cacc, 3, 0), 0x312DD: (ia.F_312dd, 0, 0), 0x3166D: (ia.F_3166d, 2, 16),
    0x314AA: (ia.F_314aa, 3, 0), 0x31763: (ia.F_31763, 1, 0), 0x3160B: (ia.F_3160b, 1, 0),
    0x312A4: (ia.F_312a4, 3, 0), 0x3121B: (ia.F_3121b, 2, 16), 0x6B50: (ia.F_6b50, 0, 0),
    0x6B9B: (ia.F_6b9b, 0, 0), 0x2E008: (ia.F_2e008, 0, 0), 0x425D0: (ia.F_425d0, 1, 0),
    0x424F2: (ia.F_424f2, 1, 0), 0x44473: (ia.F_44473, 1, 0), 0x4432E: (ia.F_4432e, 3, 0),
    0x45F18: (ia.F_45f18, 1, 0), 0x45EAA: (ia.F_45eaa, 1, 0), 0x46337: (ia.F_46337, 3, 0),
    0x42D29: (ia.F_42d29, 2, 0), 0x42CAA: (ia.F_42caa, 3, 0), 0x45779: (ia.F_45779, 2, 0),
    0x313B8: (ia.F_313b8, 2, 0),
    # full step
    0x5515: (ia.F_5515, 0, 0), 0x2B06B: (ia.F_2b06b, 0, 0), 0x55BE: (ia.F_55be, 0, 0),
    0x2988D: (ia.F_2988d, 0, 0), 0x2C0D0: (ia.F_2c0d0, 1, 0), 0x2B67B: (ia.F_2b67b, 1, 0),
    0x2FD92: (ia.F_2fd92, 1, 0), 0x2FCBE: (ia.F_2fcbe, 1, 0), 0x2FC93: (ia.F_2fc93, 1, 0),
    # commands of the player, minimal rendering (projection), time of the TrainSim
    0x6347: (ia.F_6347, 0, 16), 0x5A2E: (ia.F_5a2e, 0, 0), 0x59EA: (ia.F_59ea, 0, 0),
    0x2F726: (ia.F_2f726, 1, 0), 0x2FE2E: (ia.F_2fe2e, 1, 0), 0x2FE88: (ia.F_2fe88, 0, 0),
    0x28D7B: (ia.F_28d7b, 0, 0), 0x6B06: (ia.F_6b06, 0, 16), 0x6CA0: (ia.F_6ca0, 0, 0),
    0x556C: (ia.F_556c, 0, 0), 0x6BFA: (ia.F_6bfa, 0, 0),
    # G and T again (0x24c6d) : the next gun, the next target
    0x24F77: (ia.F_24f77, 0, 0), 0x24022: (lambda m: __import__("instruments").F_24022(m), 0, 0),
}
# outside the model, writes recorded then replayed : text, lights, voices, weapon selection of the cockpit,
# music (0x7eeb)
DISPLAY = (0x2232D, 0x222FA, 0x247FE, 0x221A9, 0x7EEB, 0x5363, 0x5386,
             0x21AA4, 0x21BAC,    # (radio : a screen's message removed, the menu's prompt)
             0x23EE1, 0x61DB,     # (keys V, F8, M, Ctrl + / - : message in the view)
             0x62CF, 0x4843D,     # (Ctrl V : the version in a box, a key ; F12 : frozen until F9)
             0x106BD,             # (F6 : free memory -> full screen 4 or 6)
             # rendering and cockpit (drawing, dust 0x2a9a6, flames of the engines 0x2f8ea / 0x2fab7)
             0x24C6D, 0x23AA2, 0x2F8EA, 0x2FAB7, 0x8818, 0x8939, 0x23C9E, 0x221E2,
             0x23DCC, 0x53BB, 0x23DE7, 0x8897, 0x24BBA, 0xD820, 0x6BAE, 0x2746, 0xD83E, 0x109B2,
             # preparation of the mission : files, images, cockpit, navigation point
             0x72DB, 0x10612, 0x3EEDA, 0x3F587, 0x3E96F, 0x3F068, 0x307F9, 0x3EA73,
             0x70C4, 0x5415, 0x3E516, 0x83F6, 0x30AFB,
             # launch of a campaign mission (launch tube)
             0x3C000,
             # death of the player : memory of the near heap, font, buffers, sounds, palette
             0x4A10, 0x7550, 0xE101, 0x7F11, 0x7CC4, 0xEE9B, 0xCC00,
             # ejection : sounds of the map (0x3f764 / 0x3f7b4), file of the table of the views
             # (0x76e1, size 0x113e1, malloc 0x4adf, read 0x71f0), music (0xc942, 0x7f2e)
             0x3F764, 0x3F7B4, 0x76E1, 0x113E1, 0x4ADF, 0x71F0, 0xC942, 0x7F2E,
             0x3E665,             # (pilot lost : text)
             0xB4CE, 0x8494,      # (landing : sound modified, stopped)
             # debriefing : buffer of the scene, copy, freed ; inputs, wait, music
             0x542B, 0x54F8, 0x5490, 0xEA79, 0x7ADB, 0x7F4F,
             0xC9CF)              # (Ctrl M : the music on / off)
# the same, recorded at the call site (overlay 10F0 loaded at the call then freed) : site -> (function,
# next instruction)
SITES = {0x2CA96: (0x24F77, 0x2CA9B),
         0x2BAFB: (0x48610, 0x2BB00), 0x2BC14: (0x48610, 0x2BC19),   # (graphics driver)
         0x561E: (0x7A46, 0x5622),
         0x5599: (0x7A46, 0x559D), 0x55A9: (0x7A5E, 0x55AD), 0x6CED: (0x7A76, 0x6CF1),
         0x6D4F: (0x7A5E, 0x6D53), 0x6D6D: (0x7A5E, 0x6D71),
         0x3028B: (0x7A5E, 0x3028F)}                                  # (the flash of a jump : 0x30279)
# input module (outside the model : events, states, cursor) : returns and writes recorded
INPUT_FUNCS = {0xE990: ("peek", 1), 0xEAEA: ("poll", 0), 0xE955: ("state", None),
           0xEAD0: ("d8d", None), 0xCA76: ("cursor", None)}   # (index of the pointer argument)
PILOT_SOUND = 0xB343                      # outside the model : its handles are recorded and replayed
SOUND_COMMANDS = 0x1B25                   # (sounds of the commands of the player : 0x18:0x7a5)
# written by the interrupts during the call : music driver, counters at 60 Hz
OUT = ((0x7700, 0x7A04), (0x84B0, 0x84D0), (0xD400, 0xD580))   # (+ state of the sounds)
# registers of the caller read at the entry, added to the arguments (0x3166d returns di for an area)
REGISTRES = {0x3166D: ("di",)}
LONGS = {0x4868F: (1, 2, 3), 0x2D09B: (1,), 0x2D124: (1,), 0x8CD1: (0, 1), 0x8BA1: (0,), 0x8BCB: (0,),
         0x44018: (2,), 0x39424: (4,), 0x40B68: (1,), 0x40A69: (2,)}   # 32-bit arguments (indices of the long arguments)


# campaign (scripts/campaign.txt) : tick before the preparation of the mission (after the briefing)
PREP_CAMPAIGN = 8300

# screen "SELECT ENEMY" of the TrainSim
ENEMIES = {"salthi": (72, 45), "dralthi": (72, 88), "krant": (248, 45), "gratha": (248, 88)}


_LOADED = {}                            # overlay -> address (empty at each setting of the hooks)
_READ = {}                                # overlay -> address where it has just been read (bench)


def _mask(off, n=24):
    """Bytes to compare in the loaded code : not the segment of a far call (9A off seg),
    relocated at loading."""
    return [not any(EXE[off + k - j] == 0x9A for j in (3, 4) if k >= j) for k in range(n)]


def _distinct(off, lim=64):
    """Bytes to compare at the entry of off : 8, or up to the first byte (+1) that differs from another
    place of WC.EXE starting with the same 8 bytes (relocated segments of the far calls ignored)."""
    head, n, p = EXE[off:off + 8], 8, EXE.find(EXE[off:off + 8])
    mask = _mask(off, lim)
    while p != -1:
        if p != off:
            k = 8
            while k < lim and (not mask[k] or EXE[p + k] == EXE[off + k]):
                k += 1
            n = max(n, min(k + 1, lim))
        p = EXE.find(head, p + 1)
    return n


def address(b, off):
    if off < 0x20BC0:
        return b.base * 16 + off - 0x1200
    for o in OVS:
        if o["file_off"] <= off < o["file_off"] + o["size"]:
            if o["file_off"] not in _LOADED and o["file_off"] in _READ:
                _LOADED[o["file_off"]] = _READ[o["file_off"]]
            if o["file_off"] not in _LOADED:
                try:
                    _LOADED[o["file_off"]] = test_flight.loaded(b, o["file_off"])
                except AssertionError:
                    _LOADED[o["file_off"]] = None
            if _LOADED[o["file_off"]] is None:
                raise AssertionError("overlay missing")
            return _LOADED[o["file_off"]] + off - o["file_off"]
    raise ValueError(hex(off))


def place_landing(b, ds, gap=400, cleared=True):
    """Player in front of the carrier (ship_class 8 among 0-9) at its radius + gap, facing it, speed
    zero ; cleared : B8 / C9C = 1 : the landing follows (0x2acf9 : AE = 1) ; else the carrier as his
    target (C284) : the radio can ask for the landing (message 12)."""
    rw = lambda a: struct.unpack("<h", bytes(b.mu.mem_read(ds + a, 2)))[0]
    rv = lambda a: list(struct.unpack("<3i", bytes(b.mu.mem_read(ds + a, 12))))
    wv = lambda a, v: b.mu.mem_write(ds + a, struct.pack("<3i", *v))
    c = [rw(ia.CLASS + 2 * s) for s in range(10)].index(8)
    av, r = rv(ia.FRONT + 12 * c), rw(ia.RADIUS + 2 * c)
    wv(ia.POS, [p + x * (r + gap) for p, x in zip(rv(ia.pv(c)), av)])
    wv(ia.RIGHT, [-x for x in rv(ia.RIGHT + 12 * c)])
    wv(ia.TOP, rv(ia.TOP + 12 * c))
    wv(ia.FRONT, [-x for x in av])
    wv(ia.SPEED, [0, 0, 0])
    if not cleared:
        b.mu.mem_write(ds + ia.TARGET, bytes([c]))
        for k in [int(x) for x in __import__("os").environ.get("NEAR_VISIT", "").split(",") if x]:
            f = ds + 0xD25E + 0x19 * k              # NEAR_VISIT=k,... : points k visited (flag 1)
            b.mu.mem_write(f, bytes([b.mu.mem_read(f, 1)[0] | 1]))
        return
    b.mu.mem_write(ds + 0xB8, b"\x01\x00")
    b.mu.mem_write(ds + 0xC9C, b"\x01")


def main():
    a = sys.argv[1:]
    force, shot, impact, cmd, prep, fname = None, False, False, False, False, None
    auto, everywhere_g, quiet, eject, landing = None, False, False, None, None
    radio_keys = []                      # (-r "N:key,N:key" : keys pressed at step N of the record ;
                                         #  "N:a+b" : b 150 ticks after a, the map of N suspending the flight)
    near, visit = None, None
    while a[:1] in (["-m"], ["-t"], ["-c"], ["-k"], ["-p"], ["-s"], ["-a"], ["-g"], ["-q"], ["-e"], ["-l"],
                    ["-r"], ["-n"], ["-v"]):
        if a[0] == "-v":                 # every N steps, the player at the chosen navigation point (like
            visit = int(a[1])            #  aff68 NAV=N : 800 before it)
            a = a[2:]
        elif a[0] == "-r":
            radio_keys = sorted((int(x.split(":")[0]), x.split(":")[1]) for x in a[1].split(","))
            a = a[2:]
        elif a[0] == "-a":                 # autopilot : key A at step N of the recording
            auto = int(a[1])
            a = a[2:]
        elif a[0] == "-e":               # ejection : Ctrl E at step N of the recording
            eject = int(a[1])
            a = a[2:]
        elif a[0] == "-n":               # near the carrier at step N (radius + 3 000), it as target, no
            near = int(a[1])             #  clearance (the radio : message 12, landing requested)
            a = a[2:]
        elif a[0] == "-l":               # landing : player in front of the carrier at step N
            landing = int(a[1])
            a = a[2:]
        elif a[0] == "-g":               # functions of overlays recognised at each instruction
            everywhere_g = True
            a = a[1:]
        elif a[0] == "-q":               # no random keys (cinematics : a key shortens)
            quiet = True
            a = a[1:]
        elif a[0] == "-s":                 # other path (scripts/campaign.txt : flight of the campaign)
            fname = a[1]
            a = a[2:]
        elif a[0] == "-p":                 # preparation of the mission included
            prep = True
            a = a[1:]
        elif a[0] == "-t":               # the player aims at object 1 and fires
            shot = True
            a = a[1:]
        elif a[0] == "-k":               # the player uses all the commands
            cmd = True
            a = a[1:]
        elif a[0] == "-c":               # object 1 placed against the player every 60 steps
            impact = True
            a = a[1:]
        else:
            force = int(a[1])
            a = a[2:]
    enemy = "salthi"
    if a and a[0] in ENEMIES:
        enemy = a.pop(0)
    npas = int(a[0]) if a else 400
    seed = int(a[1]) if len(a) > 1 else 1
    choice = [int(x, 16) for x in a[2:]] or list(FUNCTIONS)
    if force is not None and 0x477E8 not in choice:
        choice.append(0x477E8)
    b = bench.Bench()
    script = (bench.ROOT / "tools-py/wc/scripts/simulator.txt").read_text()
    if fname and prep:                 # (campaign : up to the click on "Mission Hangar")
        lines = Path(fname).read_text().splitlines()
        b.play("\n".join(lines[:[k for k, x in enumerate(lines) if "click 300 50" in x][0]]))
    elif fname:
        b.play(Path(fname).read_text())
    elif prep:                           # (up to the screen of the choice of the opponent)
        lines = script.splitlines()
        b.play("\n".join(lines[:[k for k, x in enumerate(lines) if "click 72 45" in x][0]]))
    else:
        b.play(script.replace("click 72 45", "click %d %d" % ENEMIES[enemy]))
    ds = (b.base + bench.DGROUP) * 16
    stats = {off: [0, 0, None] for off in choice}
    waiting = {}
    hooks = {}
    sounds, wait_sound, sound_args = [], set(), {}
    overs = []                           # 7A01 at each entry of 0x814d (the interrupt's : replayed)
    inputs_log, wait_ent = [], {}        # input module : (kind, writes, value, event)
    keyboard = (b.base + 0x8EE) * 16      # table of the keys of the int 9 handler
    kb_record = [None]                     # (index of the keyboard record of the current 0x6347 : Shift
                                          #  read again at 0x5725, where the original reads it ; a release
                                          #  delivered by the bench in between : not seen at 0x6347's entry)

    def at_5725(mu, addr, size, _):
        k = kb_record[0]
        if k is not None and k < len(inputs_log):
            t = bytes(mu.mem_read(keyboard, 0x200))
            r = inputs_log[k]
            inputs_log[k] = (r[0], r[1], (r[2][0], r[2][1], t[0x14C] | t[0x158]), r[3])
    a5725 = b.base * 16 + 0x5725 - 0x1200
    b.mu.hook_add(UC_HOOK_CODE, at_5725, None, a5725, a5725)
    forced = [0]                         # number of forcings (-m) done
    disps, wait_disp, before_site = [], {}, {}

    def purge():
        """Records left open whose call has returned (stack back above their entry: the return was
        missed, e.g. an overlay moved) : dropped, they would hide every later frontier."""
        sp = b.r('sp')
        for d in (wait_disp, before_site):
            for k, v in list(d.items()):
                if 0 < ((sp - v[-1]) & 0xFFFF) < 0x8000:
                    del d[k]
        for k in list(before_site):           # (a site, a call to the graphics driver : within a step)
            if site_step.get(k, b.step) != b.step:
                del before_site[k]

    def disp_entry(off):
        expected = EXE[off:off + 8]
        if 0x9A in expected[:5]:
            expected = expected[:expected.index(0x9A) + 3]

        def f(mu, addr, size, _):
            if bytes(mu.mem_read(addr, len(expected))) != expected:
                return
            purge()
            if wait_disp or before_site:   # (called by another one : already in its recording)
                return

            sp = b.r('sp')
            ip, cs = struct.unpack("<HH", mu.mem_read(b.r('ss') * 16 + sp, 4))
            ret = cs * 16 + ip
            wait_disp[ret] = (off, bytes(mu.mem_read(ds, 0x10000)),
                              struct.unpack("<4H", mu.mem_read(b.r('ss') * 16 + sp + 4, 8)), sp)
            if ("aff", ret) not in hooks:
                hooks["aff", ret] = mu.hook_add(UC_HOOK_CODE, disp_return, None, ret, ret)
        return f

    def disp_return(mu, addr, size, _):       # (retf or retf n)
        if addr not in wait_disp or not 4 <= ((b.r('sp') - wait_disp[addr][-1]) & 0xFFFF) <= 16:
            return
        off, before, args, sp = wait_disp.pop(addr)
        after = bytes(mu.mem_read(ds, 0x10000))
        lim = 0x10000 if glob[0] else (sp - 0x1000) & 0xFFFF   # (stage : everything, stack included)
        disps.append((off, [(x, after[x]) for x in range(lim) if before[x] != after[x]], b.r('ax'),
                     b.r('dx'), args))

    def sound_entry(mu, addr, size, _):
        if wait_disp or before_site or wait_sound:   # (sound played by the display, or by another
            return                                     #  sound : in its recording)
        sp = b.r('sp')
        ip, cs = struct.unpack("<HH", mu.mem_read(b.r('ss') * 16 + sp, 4))
        ret = cs * 16 + ip
        wait_sound.add((ret, (sp + 4) & 0xFFFF))
        if addr == address(b, PILOT_SOUND):      # (its arguments : record, flags, volume, pan, id, priority)
            w = struct.unpack("<9H", mu.mem_read(b.r('ss') * 16 + sp, 18))
            sound_args[(ret, (sp + 4) & 0xFFFF)] = (w[2], w[4], w[5], w[6], w[7], w[8])
        if ("sound", ret) not in hooks:
            hooks["sound", ret] = mu.hook_add(UC_HOOK_CODE, sound_return, None, ret, ret)

    def sound_return(mu, addr, size, _):
        key = (addr, b.r('sp'))
        if key in wait_sound:
            wait_sound.discard(key)
            sounds.append(ia.Handle(ia.s32((b.r('dx') << 16) | b.r('ax')), sound_args.pop(key, None)))

    def ent_entry(off):
        kind, iptr = INPUT_FUNCS[off]

        def f(mu, addr, size, _):
            if wait_ent or wait_disp or before_site:   # (called by another boundary)
                return
            sp = b.r('sp')
            ip, cs, a0, a1 = struct.unpack("<HHHH", mu.mem_read(b.r('ss') * 16 + sp, 8))
            ret = cs * 16 + ip
            ptr = (a0, a1)[iptr] if iptr is not None else None
            wait_ent[ret] = (kind, bytes(mu.mem_read(ds, 0x10000)), sp, ptr)
            if ("ent", ret) not in hooks:
                hooks["ent", ret] = mu.hook_add(UC_HOOK_CODE, ent_return, None, ret, ret)
        return f

    def ent_return(mu, addr, size, _):
        if addr not in wait_ent or not 4 <= ((b.r('sp') - wait_ent[addr][2]) & 0xFFFF) <= 16:
            return
        kind, before, sp, ptr = wait_ent.pop(addr)
        after = bytes(mu.mem_read(ds, 0x10000))
        lim = (sp - 0x1000) & 0xFFFF
        ev = struct.unpack("<8h", after[ptr:ptr + 16]) if ptr is not None else None
        inputs_log.append((kind, [(x, after[x]) for x in range(lim) if before[x] != after[x]],
                        struct.unpack("<h", struct.pack("<H", b.r('ax')))[0], ev))
    for off in INPUT_FUNCS:
        a_ = address(b, off)
        b.mu.hook_add(UC_HOOK_CODE, ent_entry(off), None, a_, a_)

    def entry(off):
        model, nargs, render = FUNCTIONS[off]
        expected = EXE[off:off + 8]
        if 0x9A in expected[:5]:              # (far call : segment relocated in memory)
            expected = expected[:expected.index(0x9A) + 3]
        nsig = _distinct(off)                 # (another function starting alike, 0x42df7 / 0x42ee7 : an
        mask = _mask(off, nsig)               #  overlay moved under the hook ; compared up to the
        longer = EXE[off:off + nsig]          #  first byte that differs)

        def f(mu, addr, size, _):
            if bytes(mu.mem_read(addr, len(expected))) != expected:
                return
            if nsig > 8:
                got = mu.mem_read(addr, nsig)
                if any(got[k] != longer[k] for k in range(nsig) if mask[k]):
                    return
            sp = b.r('sp')
            words = struct.unpack("<HH" + "h" * (nargs + len(LONGS.get(off, ()))),
                                 mu.mem_read(b.r('ss') * 16 + sp, 4 + 2 * (nargs + len(LONGS.get(off, ())))))
            ip, cs, raw = words[0], words[1], list(words[2:])
            if off == 0x477E8 and force is not None:   # (before the copy of the DGROUP)
                i = raw[0]
                if struct.unpack("<h", mu.mem_read(ds + ia.MANOEUVRE + 2 * i, 2))[0] != force:
                    mu.mem_write(ds + ia.MANOEUVRE + 2 * i, struct.pack("<h", force))
                    mu.mem_write(ds + 0xBEA8 + i, b"\0")
                    mu.mem_write(ds + 0xC34E + 2 * i, b"\0\0")
                    forced[0] += 1
            args, k = [], 0
            for n in range(nargs):
                if n in LONGS.get(off, ()):
                    args.append(ia.s32((raw[k] & 0xFFFF) | (raw[k + 1] << 16)))
                    k += 2
                else:
                    args.append(raw[k])
                    k += 1
            for r_ in REGISTRES.get(off, ()):
                args.append(ia.m16(b.r(r_)))
            ret = cs * 16 + ip
            n0e = len(inputs_log)
            k0 = len(overs)
            if off == 0x814D:                # (7A01 : the piece over, written by the interrupt)
                overs.append(struct.unpack("<h", mu.mem_read(ds + 0x7A01, 2))[0])
            if off == 0x6347:                # (Ctrl, Alt, Shift : read in the table of the keys)
                t = bytes(mu.mem_read(keyboard, 0x200))
                kb_record[0] = len(inputs_log)
                inputs_log.append(("keyboard", [], (t[0x13F], t[0x15A], t[0x14C] | t[0x158]), None))
            waiting.setdefault((ret, (sp + 4) & 0xFFFF), []).append(
                (off, args, bytes(mu.mem_read(ds, 0x10000)), sp, len(sounds), forced[0], len(disps),
                 n0e, k0))
            if ret not in hooks:
                hooks[ret] = mu.hook_add(UC_HOOK_CODE, retour, None, ret, ret)
        return f

    def retour(mu, addr, size, _):
        key = (addr, b.r('sp'))
        if key not in waiting or not waiting[key]:
            return
        off, args, before, sp, n0, f0, a0, n0e, k0 = waiting[key].pop()
        if f0 != forced[0]:                  # forcing during the call (callers of 0x477e8)
            stats.setdefault(("forcing during the call", hex(off)), [0, 0, None])[0] += 1
            return
        after = bytes(mu.mem_read(ds, 0x10000))
        model, nargs, render = FUNCTIONS[off]
        m = ia.Mem(before, test_flight.TABLES)
        m.ds = b.base + bench.DGROUP          # (segment of the DGROUP : arguments of the displays)
        m.overs = iter(overs[k0:])
        m.sounds = iter(sounds[n0:])
        m.displays = iter(disps[a0:])
        m.inputs = iter(inputs_log[n0e:])
        try:
            r = model(m, *args)
        except ia.NotModelled as e:
            nm = stats.setdefault(("not modelled", str(e)), [0, 0, None])
            nm[0] += 1
            if nm[0] == 1 and "DEBUG" in __import__("os").environ:
                print("  (", hex(off), "recorded displays :", [hex(x[0]) for x in disps[a0:a0 + 30]], ")")
            return
        limit = (sp - 0x1000) & 0xFFFF
        diff = [x for x in range(limit) if m.d[x] != after[x] and not any(d <= x < f for d, f in OUT)]
        ok = not diff
        if render:
            got = b.r('ax') if render == 16 else (b.r('dx') << 16) | b.r('ax')
            ok = ok and ((r or 0) & (0xFFFF if render == 16 else 0xFFFFFFFF)) == got
        s = stats[off]
        s[0] += 1
        if not ok:
            s[1] += 1
            if s[2] is None:
                dump = __import__("os").environ.get("DUMP_GAP")   # DUMP_GAP=offset (hex) : DGROUP before and
                if dump and int(dump, 16) == off:                 #  after its first gap -> gap_OFF.bin
                    Path(f"gap_{off:x}.bin").write_bytes(bytes(before) + bytes(after)
                                                       + struct.pack("<8h", *(list(args) + [0] * 8)[:8])
                                                       + bytes(m.d[:0x10000]))   # (then the model's)
                s[2] = (b.step, args, [hex(x) for x in diff[:12]],
                        [(hex(x), before[x], after[x], m.d[x]) for x in diff[:6]],
                        (r, b.r('ax'), b.r('dx')) if render else None)
    func_addr = set()

    glob = [False]                       # (-p : functions of the overlays recognised at each instruction)

    def hook_functions():           # (overlays loaded during the game : 114B...)
        _LOADED.clear()
        for off in choice:
            if glob[0] and off >= 0x20BC0:
                continue
            try:
                addr = address(b, off)
            except AssertionError:
                continue
            if (off, addr) not in func_addr:
                func_addr.add((off, addr))
                b.mu.hook_add(UC_HOOK_CODE, entry(off), None, addr, addr)
    hook_functions()
    for off in (PILOT_SOUND, SOUND_COMMANDS):
        addr = address(b, off)
        b.mu.hook_add(UC_HOOK_CODE, sound_entry, None, addr, addr)
    disp_addr = set()

    def attach_display():           # (overlays loaded during the game : 10F0)
        _LOADED.clear()
        for off in DISPLAY:
            if glob[0] and off >= 0x20BC0:
                continue
            try:
                addr = address(b, off)
            except AssertionError:
                continue
            if (off, addr) not in disp_addr:
                disp_addr.add((off, addr))
                b.mu.hook_add(UC_HOOK_CODE, disp_entry(off), None, addr, addr)
    attach_display()

    site_step = {}

    def site_before(off, after):
        def f(mu, addr, size, _):
            before_site[after] = (off, bytes(mu.mem_read(ds, 0x10000)), b.r('sp'))
            site_step[after] = b.step
        return f

    def site_after(mu, addr, size, _):
        for key, (off, before, sp) in list(before_site.items()):
            try:
                a_ = address(b, key)
            except AssertionError:       # (overlay out of the cache : position read again)
                _LOADED.clear()
                try:
                    a_ = address(b, key)
                except AssertionError:
                    continue
            if a_ == addr:
                del before_site[key]
                after = bytes(mu.mem_read(ds, 0x10000))
                lim = 0x10000 if glob[0] else (sp - 0x1000) & 0xFFFF
                disps.append((off, [(x, after[x]) for x in range(lim) if before[x] != after[x]],
                             b.r('ax')))
    sites_addr = set()

    def hook_sites():               # (overlays absent from the screen of the choice : -p)
        _LOADED.clear()
        for site, (off, after) in SITES.items():
            try:
                a1, a2 = address(b, site), address(b, after)
            except AssertionError:
                continue
            if (site, a1) not in sites_addr:
                sites_addr.add((site, a1))
                b.mu.hook_add(UC_HOOK_CODE, site_before(off, after), None, a1, a1)
                b.mu.hook_add(UC_HOOK_CODE, site_after, None, a2, a2)
    hook_sites()

    def reading(b_, path, pos, lin, n):    # overlay read from WC.EXE : hooks at its place
        if path.name.upper() != "WC.EXE":
            return
        loaded = [o for o in OVS if pos <= o["file_off"] < pos + n]
        for o in loaded:
            _READ[o["file_off"]] = lin + o["file_off"] - pos
        if loaded:
            attach_display()
            hook_functions()
            hook_sites()
            for o in loaded:
                del _READ[o["file_off"]]
    b.after_read.append(reading)
    rnd = random.Random(seed)
    if prep:
        # The overlays load and move during the preparation : their functions are
        # recognised at each instruction (start of 6 bytes, then the check of each hook).
        glob[0] = True
        signes = {}
        for off, hook in [(o, entry) for o in choice] + [(o, disp_entry) for o in DISPLAY]:
            if off < 0x20BC0:
                continue
            mask = _mask(off)
            signes.setdefault(EXE[off:off + 6], []).append((off, EXE[off:off + 24], mask,
                                                            hook(off)))

        stack_min = [0x10000]             # (lowest sp during the stage : stack excluded)

        def everywhere(mu, addr, size, _):
            # returns (return address corrected if the overlay moved : stack only)
            sp = b.r('sp')
            if sp < stack_min[0]:
                stack_min[0] = sp
            for (ret, s), v in list(waiting.items()):
                if v and s == sp:
                    retour(mu, ret, size, _)
            for ret, (o_, av_, ar_, s0) in list(wait_disp.items()):
                if 4 <= ((sp - s0) & 0xFFFF) <= 16:
                    disp_return(mu, ret, size, _)
            if mu.mem_read(addr, 1)[0] != 0x55:
                return
            for off, sig, mask, f in signes.get(bytes(mu.mem_read(addr, 6)), ()):
                if (off, addr) in func_addr or (off, addr) in disp_addr:   # (already a fixed hook)
                    continue
                got = mu.mem_read(addr, 24)
                if all(got[k] == sig[k] for k in range(24) if mask[k]):
                    f(mu, addr, size, _)
        h_glob = [None]
        if not fname:
            h_glob[0] = b.mu.hook_add(UC_HOOK_CODE, everywhere)
        # Whole stage (mission.F_stage_trainsim) : DGROUP at the head of the stage (0x41adb,
        # overlay 11C4) and at the first turn of the loop (0x6ec4), boundaries replayed.
        stage = {}
        sig_e = EXE[0x41ADB:0x41ADB + 24]
        msq_e = _mask(0x41ADB)

        def head(mu, addr, size, _):
            if stage or mu.mem_read(addr, 1)[0] != sig_e[0]:
                return
            got = mu.mem_read(addr, 24)
            if all(got[k] == sig_e[k] for k in range(24) if msq_e[k]):
                stage["front"] = (bytes(mu.mem_read(ds, 0x10000)), len(sounds), len(disps),
                                  len(inputs_log), b.r('sp'), len(overs))
        # Campaign : mission (a, b) of 0x40514, from the entry of 0x305c7 (overlay 1150, recognised
        # by its signature ; arguments on the stack) to the first turn ; hooks everywhere from this call.
        # (Hooks placed shortly before the preparation, after the briefing : translation cache empty.)
        sig_p = EXE[0x305C7:0x305C7 + 24]
        msq_p = _mask(0x305C7)

        def head_campaign(mu, addr, size, _):
            if stage or mu.mem_read(addr, 1)[0] != sig_p[0]:
                return
            got = mu.mem_read(addr, 24)
            if not all(got[k] == sig_p[k] for k in range(24) if msq_p[k]):
                return
            wait_disp.clear()
            before_site.clear()
            wait_ent.clear()
            stage["mission"] = struct.unpack("<hh", mu.mem_read(b.r('ss') * 16 + b.r('sp') + 4, 4))
            stage["front"] = (bytes(mu.mem_read(ds, 0x10000)), len(sounds), len(disps),
                              len(inputs_log), b.r('sp'), len(overs))
            h_glob[0] = b.mu.hook_add(UC_HOOK_CODE, everywhere)
            b.mu.ctl_flush_tb()
        if fname:
            b.click(300, 50)
            while b.ticks < PREP_CAMPAIGN:
                b.tick()
            h_head = b.mu.hook_add(UC_HOOK_CODE, head_campaign)
            b.mu.ctl_flush_tb()
        else:
            h_head = b.mu.hook_add(UC_HOOK_CODE, head)
            b.click(*ENEMIES[enemy])
        turn = [False]                   # (up to the first turn of the loop : 0x6ec4)
        a_turn = b.base * 16 + 0x6EC4 - 0x1200
        def at_turn(mu, addr, size, _):
            if not turn[0]:
                turn[0] = True
                stage["after"] = bytes(mu.mem_read(ds, 0x10000))
        h_turn = b.mu.hook_add(UC_HOOK_CODE, at_turn, None, a_turn, a_turn)
        while not turn[0] and b.done is None:
            b.tick()
        b.mu.hook_del(h_turn)
        b.mu.hook_del(h_head)
        if "front" in stage:
            before, n0, a0, e0, sp0, k0 = stage["front"]
            after = stage["after"]
            if __import__("os").environ.get("STAGE"):    # (state of the head and boundaries : analysis)
                import pickle
                with open(__import__("os").environ["STAGE"], "wb") as f:
                    pickle.dump((before, after, sounds[n0:], disps[a0:], inputs_log[e0:])
                                + ((stage["mission"],) if fname else ()), f)
            m = ia.Mem(before, test_flight.TABLES)
            m.sounds, m.displays, m.inputs = iter(sounds[n0:]), iter(disps[a0:]), iter(inputs_log[e0:])
            m.overs = iter(overs[k0:])
            try:
                if fname:
                    name = "mission %d, %d (0x305c7, 0x6e29 -> first turn)" % stage["mission"]
                    mission.F_mission(m, *stage["mission"])
                else:
                    name = "TrainSim stage (0x41adb -> first turn)"
                    mission.F_stage_trainsim(m)
                lim = stack_min[0] - 0x20       # (stack really used excluded)
                diff = [x for x in range(lim) if m.d[x] != after[x]
                        and not any(d <= x < f for d, f in OUT)]
                print(f"  {name} (stack {stack_min[0]:#x}-{sp0:#x}) : {len(diff)} byte(s) with a gap"
                      + (f" {[(hex(x), before[x], after[x], m.d[x]) for x in diff[:8]]}" if diff else ""))
            except ia.NotModelled as e:
                print("  preparation : not modelled :", e)
        if h_glob[0] is not None:
            b.mu.hook_del(h_glob[0])
        wait_disp.clear()               # (calls in progress at the first turn : outside the recordings)
        before_site.clear()
        wait_ent.clear()
        if "DEBUG" in __import__("os").environ:
            print("  wait_disp :", [(hex(k), hex(v[0])) for k, v in wait_disp.items()],
                  "waiting :", [(hex(k[0]), [hex(x[0]) for x in v]) for k, v in waiting.items() if v])
        glob[0] = False
        attach_display()
        hook_functions()
        hook_sites()
    if everywhere_g:                        # (overlays loaded then moved : their entries recognised
        sigs = {}                        #  at each instruction, by their first bytes ; also
        for off, hook in [(o, entry) for o in choice] + [(o, disp_entry) for o in DISPLAY]:
            if off >= 0x20BC0:           #  the displays)
                sigs.setdefault(EXE[off:off + 6], []).append((off, EXE[off:off + 24], _mask(off),
                                                              hook(off)))

        def partout2(mu, addr, size, _):
            if mu.mem_read(addr, 1)[0] != 0x55:
                return
            for off, sig, mask, f in sigs.get(bytes(mu.mem_read(addr, 6)), ()):
                if (off, addr) in func_addr or (off, addr) in disp_addr:
                    continue
                got = mu.mem_read(addr, 24)
                if all(got[k] == sig[k] for k in range(24) if mask[k]):
                    f(mu, addr, size, _)
        b.mu.hook_add(UC_HOOK_CODE, partout2)
    p0, t0 = b.step, b.ticks
    keys = ["up", "down", "left", "right", "+", "-", "tab"]
    def wait_empty():                  # (true if a checked call is in progress)
        return any(v for v in waiting.values()) or wait_disp or before_site or wait_ent

    last_impact, last_visit, last_set = [None], [None], [None]
    rate = [b.step, b.ticks, 0]               # (RATE=1 : steps of the original per second, at 4 000 cycles)
    budget = int(__import__("os").environ.get("MAX_TICKS", 8 * npas))   # (MAX_TICKS : a long path before the flight)
    while b.step < p0 + npas and b.ticks < t0 + budget and b.done is None:
        if RATE and b.ticks - rate[1] >= 60:
            rate[2] += 1
            print(f"RATE second {rate[2]} : {b.step - rate[0]} steps", flush=True)
            rate[0], rate[1] = b.step, b.ticks
        if impact and b.step % 60 == 30 and last_impact[0] != b.step and not wait_empty():
            last_impact[0] = b.step
            d = b.dgroup()
            r = (struct.unpack_from("<h", d, ia.RADIUS)[0] + struct.unpack_from("<h", d, ia.RADIUS + 2)[0]) >> 2
            p = list(struct.unpack_from("<3i", d, ia.POS))
            p[0] += r << 8
            b.mu.mem_write(ds + ia.POS + 12, struct.pack("<3i", *p))
        if b.ticks % 50 == 0:
            attach_display()
            hook_functions()
            hook_sites()
        if shot:
            d = b.dgroup()                # (screen : relative to the centre of the view, 3BE4 / 3BE6)
            ex, ey, cx, cy = (struct.unpack_from("<h", d, a)[0]
                              for a in (ia.SCREEN_X + 2, 0xAD44 + 2, 0x3BE4, 0x3BE6))
            ex, ey = ex + cx, ey + cy
            if ex != -0x7FFF + cx and 0 <= ex < 320 and 0 <= ey < 200:
                b.mouse_state[0], b.mouse_state[1], b.mouse_state[2] = ex, ey, 1
            else:
                b.mouse_state[2] = 0
                if b.ticks % 20 == 0:
                    b.mouse_state[0], b.mouse_state[1] = rnd.randint(60, 260), rnd.randint(30, 170)
        elif cmd:                         # mouse, buttons (1 left, 2 right), keys, Shift
            if b.ticks % 9 == 0:
                b.mouse_state[0] = max(0, min(319, b.mouse_state[0] + rnd.randint(-40, 40)))
                b.mouse_state[1] = max(0, min(199, b.mouse_state[1] + rnd.randint(-30, 30)))
            if b.ticks % 23 == 0:
                b.mouse_state[2] = rnd.choice([0, 0, 0, 1, 2, 3])
            if b.ticks % 17 == 0:
                if rnd.random() < 0.2:
                    b.press("shift", rnd.randint(4, 20))
                b.press(rnd.choice(keys + ["space", "backspace", "enter", ".", ",", "insert",
                                                "delete", "pad5", "pad7", "pad3", "w", "t", "g"]),
                          rnd.randint(1, 20))
        elif b.ticks % 20 == 0 and not quiet:
            b.mouse_state[0], b.mouse_state[1] = rnd.randint(60, 260), rnd.randint(30, 170)
        if b.ticks % 41 == 0 and not cmd and not quiet:
            b.press(rnd.choice(keys), rnd.randint(4, 30))
        if auto is not None and b.step >= p0 + auto:
            b.press("a")
            auto = None
        for e_ in __import__("os").environ.get("SET", "").split(","):   # SET="N:addr=value,..." : a word of the
            if e_ and b.step == p0 + int(e_.split(":")[0]) and last_set[0] != b.step:   # DGROUP written
                a_, v_ = e_.split(":")[1].split("=")                     # at step N (hex)
                b.mu.mem_write(ds + int(a_, 16), struct.pack("<h", int(v_, 16) if not v_.startswith("-") else -int(v_[1:], 16)))
        last_set[0] = b.step
        while radio_keys and b.step >= p0 + radio_keys[0][0]:
            for j, name in enumerate(radio_keys.pop(0)[1].split("+")):   # ("n+enter" : the next
                if name.startswith("ctrl-"):                             #  150 ticks later ;
                    b.press("ctrl", 30, b.ticks + 150 * j)               #  "ctrl-s" : with Ctrl)
                    b.press(name[5:], 4, b.ticks + 150 * j + 3)
                else:
                    b.press(name, when=b.ticks + 150 * j)
        if near is not None and b.step >= p0 + near:
            place_landing(b, ds, int(__import__("os").environ.get("NEAR_GAP", "3000")), False)
            near = None
        if visit and (b.step - p0) % visit == visit // 2 and last_visit[0] != b.step:
            last_visit[0] = b.step
            g = bytes(b.mu.mem_read(ds, 0x10000))
            n = struct.unpack_from("<b", g, 0x660D)[0]
            if 0 <= n < struct.unpack_from("<b", g, 0xBD18)[0]:
                x, y, z = struct.unpack_from("<3i", g, 0xD263 + 0x19 * n)
                b.mu.mem_write(ds + ia.pv(0), struct.pack("<3i", x, y, z - 800))
        if landing is not None and b.step >= p0 + landing:
            place_landing(b, ds)
            landing = None
        if eject is not None and b.step >= p0 + eject:
            b.press("ctrl", 30)
            b.press("e", 4, b.ticks + 3)
            eject = None
        b.tick()
    print(f"{b.step - p0} steps" + (f" (end of the program : {b.done})" if b.done is not None else "") + f", {b.ticks - t0} ticks")
    if __import__("os").environ.get("SHOT"):     # SHOT=file.png : the screen at the end
        b.scrn()[0].save(__import__("os").environ["SHOT"])
    if wait_disp or before_site or wait_ent:
        print("  records left open :", [(hex(k), hex(v[0])) for k, v in wait_disp.items()],
              [hex(k) for k in before_site], [(hex(k), v[0]) for k, v in wait_ent.items()])
    for off, (n, wrong, ex) in stats.items():
        if isinstance(off, tuple):
            print(f"  {off[0]} : {off[1]} ({n} calls)")
            continue
        print(f"  {off:06x} {FUNCTIONS[off][0].__name__:10s} {n:6d} calls, {wrong} gap(s)"
              + (f"\n     ex. {ex}" if ex else ""))


if __name__ == "__main__":
    main()
