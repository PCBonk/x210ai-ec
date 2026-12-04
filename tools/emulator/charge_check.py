#!/usr/bin/env python3
# The charger value routine 0xBD38 of the EC firmware, run in the 8051 emulator
# with the real board state, before and after the InputCurrent patch of docs 9.6.
# Usage: charge_check.py [image]    default: firmware/patched/EC-V0.4.0-all-keys.bin
#
# The patch changes ONE byte: 0xBD4B 0x13 -> 0x0C, so that the InputCurrent
# shadow is 0x0C80 (3200 mA) instead of 0x1380 (4992 mA). The CRC of the
# 16B-signature is not emulated here: this is a logic check, not an image.
# See docs/9-charging.md, sections 9.2 and 9.6.
import os
import sys

from cpu8051 import CPU

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
IMAGE = os.path.join(ROOT, 'firmware', 'patched', 'EC-V0.4.0-all-keys.bin')
RETURN = 0xDEAD
CALC = 0xBD38
NO_ADAPTER = 0xBEB1
SH_IIN, SH_OP3, SH_ICH, SH_VCH = 0x05C2, 0x05E4, 0x05C4, 0x05C6
AC_FLAGS = 0x00C8
SYSTEM_ON = 0x00B0                           # power state, checked by 0xCE71
failures = 0


def check(label, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print(f"{'ok ' if ok else 'BAD'} {label}: 0x{got:04X}" + ('' if ok else f', expected 0x{expected:04X}'))


def battery(cpu, request_ich=0x0FD2, request_vch=0x3264, rsoc=50):
    # what the EC's battery block looks like while charging (docs 9.8)
    cpu.x[0x0516], cpu.x[0x0517] = request_ich >> 8, request_ich & 255
    cpu.x[0x0518], cpu.x[0x0519] = request_vch >> 8, request_vch & 255
    cpu.x[0x050E], cpu.x[0x050F] = rsoc, 0
    cpu.x[0x0504], cpu.x[0x0505] = 25, 0            # 25 C
    cpu.x[0x0508], cpu.x[0x0509] = 0x07, 0x60       # +1904 mA, charging
    cpu.x[0x0506], cpu.x[0x0507] = 0x30, 0xC4       # 12.49 V
    cpu.x[0x0512], cpu.x[0x0513] = 0x20, 0x00       # remaining < full: not full
    cpu.x[0x0514], cpu.x[0x0515] = 0x28, 0x20
    cpu.x[0x055C], cpu.x[0x055D] = 0, 0             # no alarms, not full-charged
    cpu.x[0x0578] = 1                               # battery present
    cpu.x[0x0563] = 0                               # not in the after-full-charge state
    cpu.x[0x0340] = 0x02                            # bit 1: battery data valid (0xBD89)


def run(image, adapter=True):
    cpu = CPU(image)
    cpu.x[AC_FLAGS] = 0x04 if adapter else 0x00     # bit 2: adapter present
    cpu.x[SYSTEM_ON] = 1                           # 0x00B0: with 0x00C2/3 = 0, 0xCE90 returns 1
    cpu.x[0x00C2], cpu.x[0x00C3] = 0, 0            # zero: the 0x0800 cap applies (0xBDCD)
    battery(cpu)
    cpu.push(RETURN & 0xFF)
    cpu.push(RETURN >> 8)
    cpu.pc = CALC
    for _ in range(500_000):
        if cpu.pc == RETURN:
            break
        cpu.step()
    else:
        print('  (routine did not return; shadows checked anyway)')
    return cpu


def shadow(cpu, address):
    return cpu.x[address] << 8 | cpu.x[address + 1]


def main():
    original = bytearray(open(sys.argv[1] if len(sys.argv) > 1 else IMAGE, 'rb').read())
    patched = bytearray(original)
    assert patched[0xBD4B] == 0x13 and patched[0xBD4F] == 0x80, 'unexpected bytes: not the InputCurrent site'
    patched[0xBD4B] = 0x0C

    cpu = run(bytes(original))
    check('original InputCurrent', shadow(cpu, SH_IIN), 0x1380)
    check('original ChargeOption3', shadow(cpu, SH_OP3), 0x9A44)
    check('original ChargeCurrent (capped)', shadow(cpu, SH_ICH), 0x0800)
    check('original ChargeVoltage', shadow(cpu, SH_VCH), 0x3264)

    cpu = run(bytes(patched))
    check('patched InputCurrent', shadow(cpu, SH_IIN), 0x0C80)
    check('patched ChargeOption3 unchanged', shadow(cpu, SH_OP3), 0x9A44)
    check('patched ChargeCurrent unchanged', shadow(cpu, SH_ICH), 0x0800)
    check('patched ChargeVoltage unchanged', shadow(cpu, SH_VCH), 0x3264)

    cpu = run(bytes(patched), adapter=False)
    check('patched, no adapter: InputCurrent', shadow(cpu, SH_IIN), 0x0000)
    check('patched, no adapter: ChargeOption0 inhibits charge', cpu.x[0x05C0], 0xE1)
    check('patched, no adapter: ChargeOption0 bit 0', cpu.x[0x05C1] & 1, 1)

    print(f'{"ALL OK" if not failures else str(failures) + " FAILURES"}')
    return failures


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
