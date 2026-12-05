#!/usr/bin/env python3
# Adaptive input current, graduated, applied in memory to all-keys and tested
# in the 8051 emulator. Usage: adaptive_check.py [image]   default: all-keys.
# Writes no file.
#
# Idea (docs 9.6, route C): keep InputCurrent at 0x1380 (4992 mA) until the
# adapter PROVES itself weak: an ACOK dropout is an absence of the adapter of
# only ~1-1.5 s, a real unplug lasts longer. Adapters that hold (Dell 65 W,
# Sungdeal 65 W, Ugreen 100 W) never trip ACOK and keep full power.
#
# Graduated: the FIRST dropout only arms a 90 s window. A second dropout while
# the window is still open steps the high byte of InputCurrent down by 2
# (512 mA): 0x1380 -> 0x1180 -> 0x0F80 -> 0x0D80 -> 0x0C80, and 0x0C80 (3200 mA)
# is the floor. Every dropout re-arms the window. The window must be wider
# than the ~60.1 s dropout period of the Ugreen, or it would never fire twice.
#
# State: CAPCELL 0x04FA = input current high byte (self-healing: only
# 0x0C-0x13 accepted, anything else becomes 0x13), TCELL 0x04F8 = seconds of
# adapter absence, WCELL 0x04F9 = seconds of the dropout window. All free
# cells: 0 in the 4 December fingerprints, never a MOV DPTR constant in the
# image, not written by the host (docs 8.8).
#
# Hooks (bytes changed in the all-keys image):
#   0xC413  90 04 AE             -> 02 LJMP ARM      (AC unplug handler)
#   0x0F7C  12 0F C4             -> 12 LCALL TICK    (the 1 Hz call site)
#   0xC409  90 04 AE             -> 02 LJMP PLUG     (AC plug handler)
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
TCELL, WCELL, CAPCELL = 0x04F8, 0x04F9, 0x04FA
ARM, TICK, PLUG, IIN = 0x5760, 0x5770, 0x5784, 0x57C0
IIN_DEFAULT, IIN_FLOOR = 0x13, 0x0C
T_SECONDS, W_SECONDS = 3, 90
failures = 0


def check(label, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print(f"{'ok ' if ok else 'BAD'} {label}: {got}" + ('' if ok else f', expected {expected}'))


def arm_stub():
    code, _ = assemble([
        DPTR(TCELL), [0x74, T_SECONDS], [0xF0],  # T = 3 s of absence
        DPTR(0x04AE),                            # the replaced instruction
        LJMP(UNPLUG_HANDLER + 3),
    ], ARM)
    return code


def tick_stub():
    code, _ = assemble([
        DPTR(TCELL), [0xE0],
        (0x60, 't0'),                            # JZ: T == 0, nothing to count
        [0x14], [0xF0],                          # DEC A, write back: T -= 1
        't0:',
        DPTR(WCELL), [0xE0],
        (0x60, 'w0'),                            # JZ: W == 0, nothing to count
        [0x14], [0xF0],                          # DEC A, write back: W -= 1
        'w0:',
        LCALL(FC4),                              # the original 1 Hz call
        [0x22],                                  # RET
    ], TICK)
    return code


def plug_stub():
    code, _ = assemble([
        DPTR(TCELL), [0xE0],
        (0x60, 'real'),                          # JZ: long absence = real unplug
        DPTR(WCELL), [0xE0],                     # A = W
        (0x60, 'armW'),                          # JZ: first dropout, no step
        DPTR(CAPCELL), [0xE0],                   # A = CAP
        [0x14],                                  # A = CAP - 1
        (0xB4, IIN_FLOOR, 'ne0C'),               # A != 0x0C: C = (A < 0x0C)
        (0x80, 'store'),                         # A == 0x0C: one step reaches the floor
        'ne0C:',
        (0x40, 'clamp'),                         # A < 0x0C: clamp
        [0x14],                                  # A = CAP - 2 (512 mA per step)
        'store:', DPTR(CAPCELL), [0xF0],
        (0x80, 'armW'),
        'clamp:', [0x74, IIN_FLOOR],
        DPTR(CAPCELL), [0xF0],
        'armW:',                                 # every dropout re-arms the window
        DPTR(WCELL), [0x74, W_SECONDS], [0xF0],
        'real:',
        DPTR(0x04AE),                            # the replaced instruction
        LJMP(PLUG_HANDLER + 3),
    ], PLUG)
    return code


def iin_stub():
    code, _ = assemble([
        DPTR(CAPCELL), [0xE0],
        (0xB4, IIN_FLOOR, 'lo_ne'),              # A != 0x0C: C = (A < 0x0C)
        (0x80, 'hi_chk'),                        # A == 0x0C: valid
        'lo_ne:',
        (0x40, 'heal'),                          # A < 0x0C: heal
        'hi_chk:',
        (0xB4, IIN_DEFAULT + 1, 'hi_ne'),        # A != 0x14: C = (A < 0x14)
        (0x80, 'heal'),                          # A == 0x14: invalid
        'hi_ne:',
        (0x40, 'write'),                         # A < 0x14: valid
        (0x50, 'heal'),                          # A > 0x14: heal
        'write:',
        DPTR(SH_IIN), [0xF0],                    # high byte
        [0xA3], [0x74, 0x80], [0xF0],            # low byte 0x80
        [0x22],                                  # RET
        'heal:',
        [0x74, IIN_DEFAULT],
        DPTR(CAPCELL), [0xF0],                   # self-heal to 0x13
        (0x80, 'write'),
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
    placed = []
    for base, code in ((ARM, arm_stub()), (TICK, tick_stub()),
                       (PLUG, plug_stub()), (IIN, iin_stub())):
        end = base + len(code)
        assert end <= 0x5800, f'stub at 0x{base:04X} overflows the free area'
        for b0, e0 in placed:
            assert base >= e0 or end <= b0, f'stub overlap at 0x{base:04X}'
        placed.append((base, end))
        img[base:end] = code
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


def dropout(cpu, ticks=1):
    """One adapter absence of `ticks` seconds, then the adapter is back."""
    call(cpu, UNPLUG_HANDLER)
    for _ in range(ticks):
        call(cpu, HZ_CALL)
    call(cpu, PLUG_HANDLER)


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

    # a single dropout only arms the window: no cap, full power kept
    cpu = fresh(img)
    call(cpu, CALC)
    dropout(cpu)
    check('first dropout: window armed', cpu.x[WCELL], W_SECONDS)
    check('first dropout: no step', cpu.x[CAPCELL], IIN_DEFAULT)
    call(cpu, CALC)
    check('first dropout: InputCurrent', shadow(cpu, SH_IIN), 0x1380)

    # a second dropout inside the window steps the limit down by 512 mA
    dropout(cpu)
    check('second dropout: stepped to 0x11', cpu.x[CAPCELL], 0x11)
    check('second dropout: window re-armed', cpu.x[WCELL], W_SECONDS)
    call(cpu, CALC)
    check('second dropout: InputCurrent', shadow(cpu, SH_IIN), 0x1180)
    check('second dropout: ChargeCurrent unchanged', shadow(cpu, SH_ICH), 0x0800)
    check('second dropout: ChargeVoltage unchanged', shadow(cpu, SH_VCH), 0x3264)

    # further dropouts walk the staircase down to the 0x0C80 floor
    for cap, iin in ((0x0F, 0x0F80), (0x0D, 0x0D80), (0x0C, 0x0C80), (0x0C, 0x0C80)):
        dropout(cpu)
        check('staircase: cap cell', cpu.x[CAPCELL], cap)
        call(cpu, CALC)
        check('staircase: InputCurrent', shadow(cpu, SH_IIN), iin)

    # a real unplug (5 s) in the middle of a window: no step, window keeps counting
    cpu = fresh(img)
    call(cpu, CALC)
    dropout(cpu)                                      # W = 90
    call(cpu, UNPLUG_HANDLER)
    for _ in range(5):                                # T expires: real unplug
        call(cpu, HZ_CALL)
    call(cpu, PLUG_HANDLER)
    check('real replug in window: no step', cpu.x[CAPCELL], IIN_DEFAULT)
    check('real replug in window: W kept', cpu.x[WCELL], W_SECONDS - 5)
    # the window expires: the next dropout is a "first" one again
    for _ in range(W_SECONDS):
        call(cpu, HZ_CALL)
    check('window expired', cpu.x[WCELL], 0)
    dropout(cpu)
    check('after expiry: no step', cpu.x[CAPCELL], IIN_DEFAULT)
    # second dropout inside the new window: step
    dropout(cpu)
    call(cpu, CALC)
    check('after expiry: InputCurrent', shadow(cpu, SH_IIN), 0x1180)

    # a real unplug on its own never changes anything
    cpu = fresh(img)
    call(cpu, CALC)
    call(cpu, UNPLUG_HANDLER)
    for _ in range(5):
        call(cpu, HZ_CALL)
    check('after 5 s: T is 0', cpu.x[TCELL], 0)
    call(cpu, PLUG_HANDLER)
    check('real replug: nothing armed', (cpu.x[CAPCELL], cpu.x[WCELL]), (IIN_DEFAULT, 0))
    call(cpu, CALC)
    check('real replug: InputCurrent', shadow(cpu, SH_IIN), 0x1380)

    # corrupted cells heal on the next pass, above and below the range
    for bad in (0x77, 0x0B):
        cpu = fresh(img)
        cpu.x[CAPCELL] = bad
        call(cpu, CALC)
        check(f'corrupt cell 0x{bad:02X} healed',
              (cpu.x[CAPCELL], shadow(cpu, SH_IIN)), (IIN_DEFAULT, 0x1380))

    # without the adapter the behaviour does not change
    cpu = fresh(img, adapter=False)
    call(cpu, CALC)
    check('no adapter: InputCurrent 0', shadow(cpu, SH_IIN), 0x0000)
    check('no adapter: charge inhibited', cpu.x[SH_IIN - 2] & 1, 1)

    print(f'{"ALL OK" if not failures else str(failures) + " FAILURES"}')
    return failures


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
