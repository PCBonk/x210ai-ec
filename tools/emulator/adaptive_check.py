#!/usr/bin/env python3
# Adaptive input current, applied in memory to all-keys and tested in the 8051
# emulator. Usage: adaptive_check.py [image]   default: all-keys. Writes no file.
#
# Idea (docs 9.6, route C): keep InputCurrent at 0x1380 (4992 mA) until the
# adapter PROVES itself weak: an ACOK dropout is an absence of the adapter of
# only ~1-1.5 s, a real unplug lasts longer. If AC comes back within 3 s, the
# EC caps InputCurrent at 0x0C80 (3200 mA) until the next reboot; a 100 W
# adapter never trips ACOK and keeps full power.
#
# State: CAPCELL 0x04FA = input current high byte (0x13 or 0x0C, self-healing),
# TCELL 0x04F8 = seconds of adapter absence. Both are free cells: 0 in the
# 4 December fingerprints, never a MOV DPTR constant in the image, not written
# by the host (docs 8.8).
#
# Hooks (bytes changed in the all-keys image):
#   0xC413  90 04 AE          -> 02 LJMP ARM      (AC unplug handler)
#   0x0F7C  12 0F C4          -> 12 LCALL TICK    (the 1 Hz call site)
#   0xC409  90 04 AE          -> 02 LJMP PLUG     (AC plug handler)
#   0xBD4A  74 13 F0 A3 74 80 F0 -> 12 LCALL IIN + 4x 00
# Stubs at 0x5760, after the fan patches' area (0x5660-0x575B, docs 8.5).
# See docs/9-charging.md section 9.6 and 9.8/9.8.1.
import os
import sys

from asm8051 import DPTR, LCALL, LJMP, assemble
from cpu8051 import CPU
from charge_check import SH_IIN, SH_OP3, SH_ICH, SH_VCH, AC_FLAGS, battery, shadow

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
IMAGE = os.path.join(ROOT, 'firmware', 'patched', 'EC-V0.4.0-all-keys.bin')
RETURN = 0xDEAD
CALC = 0xBD38
PLUG_HANDLER, UNPLUG_HANDLER, HZ_CALL = 0xC409, 0xC413, 0x0F7C
IIN_SITE, BFC9, C001, FC4 = 0xBD4A, 0xBFC9, 0xC001, 0x0FC4
CAPCELL, TCELL = 0x04FA, 0x04F8
ARM, TICK, PLUG, IIN = 0x5760, 0x5770, 0x5790, 0x57C0
IIN_DEFAULT, IIN_CAPPED = 0x13, 0x0C
failures = 0


def check(label, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print(f"{'ok ' if ok else 'BAD'} {label}: {got}" + ('' if ok else f', expected {expected}'))


def arm_stub():
    code, _ = assemble([
        DPTR(TCELL), [0x74, 3], [0xF0],        # T = 3 s of absence
        DPTR(0x04AE),                            # the replaced instruction
        LJMP(UNPLUG_HANDLER + 3),
    ], ARM)
    return code


def tick_stub():
    code, _ = assemble([
        DPTR(TCELL), [0xE0],
        (0x60, 'skip'),                          # JZ: T == 0, nothing to count
        [0x14], [0xF0],                          # DEC A, write back: T -= 1
        'skip:',
        LCALL(FC4),                              # the original 1 Hz call
        [0x22],                                  # RET
    ], TICK)
    return code


def plug_stub():
    code, _ = assemble([
        DPTR(TCELL), [0xE0],
        (0x60, 'no_cap'),                        # JZ: long absence = real unplug
        DPTR(CAPCELL),
        [0x74, IIN_CAPPED], [0xF0],              # dropout: cap the input current
        'no_cap:',
        DPTR(0x04AE),                            # the replaced instruction
        LJMP(PLUG_HANDLER + 3),
    ], PLUG)
    return code


def iin_stub():
    code, _ = assemble([
        DPTR(CAPCELL), [0xE0],
        (0xB4, IIN_DEFAULT, 'check2'),           # CJNE A,#0x13
        (0x80, 'have'),
        'check2:',
        (0xB4, IIN_CAPPED, 'bad'),               # CJNE A,#0x0C
        'have:',
        DPTR(SH_IIN), [0xF0],                   # high byte
        [0xA3], [0x74, 0x80], [0xF0],            # low byte 0x80 (0x1380 and 0x0C80)
        [0x22],                                 # RET
        'bad:',
        [0x74, IIN_DEFAULT],                    # anything else: self-heal to 0x13
        DPTR(CAPCELL), [0xF0],
        (0x80, 'have'),
    ], IIN)
    return code


def apply(image):
    img = bytearray(image)
    assert img[UNPLUG_HANDLER:UNPLUG_HANDLER + 3] == bytes([0x90, 0x04, 0xAE])
    assert img[HZ_CALL:HZ_CALL + 3] == bytes([0x12, 0x0F, 0xC4])
    assert img[PLUG_HANDLER:PLUG_HANDLER + 3] == bytes([0x90, 0x04, 0xAE])
    assert img[IIN_SITE:IIN_SITE + 7] == bytes([0x74, 0x13, 0xF0, 0xA3, 0x74, 0x80, 0xF0])
    assert all(b == 0xFF for b in img[0x5760:0x5800]), 'free area not empty: image changed?'
    img[UNPLUG_HANDLER:UNPLUG_HANDLER + 3] = LJMP(ARM)
    img[HZ_CALL:HZ_CALL + 3] = LCALL(TICK)
    img[PLUG_HANDLER:PLUG_HANDLER + 3] = LJMP(PLUG)
    img[IIN_SITE:IIN_SITE + 7] = LCALL(IIN) + [0x00, 0x00, 0x00, 0x00]
    for base, code in ((ARM, arm_stub()), (TICK, tick_stub()),
                       (PLUG, plug_stub()), (IIN, iin_stub())):
        img[base:base + len(code)] = code
    return bytes(img)


def call(cpu, address):
    cpu.push(RETURN & 0xFF)
    cpu.push(RETURN >> 8)
    cpu.pc = address
    for _ in range(500_000):
        if cpu.pc == RETURN:
            return
        cpu.step()
    raise RuntimeError(f'no return, pc 0x{cpu.pc:04X}')


def fresh(img, adapter=True):
    cpu = CPU(img)
    cpu.x[AC_FLAGS] = 0x04 if adapter else 0x00
    cpu.x[0x00B0] = 1                            # the 0x0800 cap applies (docs 9.6)
    battery(cpu)
    return cpu


def main():
    original = open(sys.argv[1] if len(sys.argv) > 1 else IMAGE, 'rb').read()
    img = bytearray(apply(original))
    img[BFC9] = 0x22          # LJMP -> RET: the plug handler returns to us
    img[C001] = 0x22          # the unplug sub-handler too
    img[FC4] = 0x22           # the 1 Hz job list too
    img = bytes(img)

    cpu = fresh(img)
    call(cpu, CALC)                                   # first pass sanitizes the cell
    check('fresh: cap cell sanitized', cpu.x[CAPCELL], IIN_DEFAULT)
    check('fresh: InputCurrent', shadow(cpu, SH_IIN), 0x1380)
    check('fresh: ChargeOption3', shadow(cpu, SH_OP3), 0x9A44)
    check('fresh: ChargeCurrent', shadow(cpu, SH_ICH), 0x0800)
    check('fresh: ChargeVoltage', shadow(cpu, SH_VCH), 0x3264)

    # real unplug: 5 seconds of absence, then replug: no cap
    cpu = fresh(img)
    call(cpu, CALC)
    call(cpu, UNPLUG_HANDLER)
    check('unplug: T armed to 3', cpu.x[TCELL], 3)
    for _ in range(5):
        call(cpu, HZ_CALL)
    check('after 5 s: T is 0', cpu.x[TCELL], 0)
    call(cpu, PLUG_HANDLER)
    check('real replug: no cap written', cpu.x[CAPCELL], IIN_DEFAULT)
    call(cpu, CALC)
    check('real replug: InputCurrent', shadow(cpu, SH_IIN), 0x1380)

    # dropout: 1.5 s of absence (one 1 Hz tick), then the adapter is back: cap
    cpu = fresh(img)
    call(cpu, CALC)
    call(cpu, UNPLUG_HANDLER)
    call(cpu, HZ_CALL)                                # ~1 s passes
    check('dropout in progress: T still nonzero', cpu.x[TCELL], 2)
    call(cpu, PLUG_HANDLER)
    check('dropout: cap written', cpu.x[CAPCELL], IIN_CAPPED)
    call(cpu, CALC)
    check('dropout: InputCurrent', shadow(cpu, SH_IIN), 0x0C80)
    check('dropout: ChargeCurrent unchanged', shadow(cpu, SH_ICH), 0x0800)
    check('dropout: ChargeVoltage unchanged', shadow(cpu, SH_VCH), 0x3264)

    # a second dropout keeps the cap (idempotent)
    call(cpu, UNPLUG_HANDLER)
    call(cpu, HZ_CALL)
    call(cpu, PLUG_HANDLER)
    call(cpu, CALC)
    check('second dropout: cap kept', (cpu.x[CAPCELL], shadow(cpu, SH_IIN)), (IIN_CAPPED, 0x0C80))

    # a corrupted cell heals on the next pass
    cpu = fresh(img)
    cpu.x[CAPCELL] = 0x77
    call(cpu, CALC)
    check('corrupt cell healed', (cpu.x[CAPCELL], shadow(cpu, SH_IIN)), (IIN_DEFAULT, 0x1380))

    # without the adapter the behaviour does not change
    cpu = fresh(img, adapter=False)
    call(cpu, CALC)
    check('no adapter: InputCurrent 0', shadow(cpu, SH_IIN), 0x0000)
    check('no adapter: charge inhibited', cpu.x[SH_IIN - 2] & 1, 1)

    print(f'{"ALL OK" if not failures else str(failures) + " FAILURES"}')
    return failures


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
