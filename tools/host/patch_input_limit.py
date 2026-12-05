#!/usr/bin/env python3
# Adaptive input current patch for the X210AI EC firmware (docs 9.6, route C).
# Turns EC-V0.4.0-all-keys.bin into EC-V0.4.0-all-keys-adaptive.bin: the input
# current limit stays at 4992 mA until the adapter proves itself weak — two
# ACOK dropouts within 90 s — and then walks down 512 mA per confirmed dropout
# to a floor of 3200 mA (0x1380 -> 0x1180 -> 0x0F80 -> 0x0D80 -> 0x0C80) until
# the next reboot. The first dropout only arms the 90 s window; an adapter
# that never trips ACOK (Dell 65 W, Sungdeal 65 W, Ugreen 100 W) keeps full
# power. A real unplug lasts longer than 3 s and changes nothing.
#
#   patch_input_limit.py <EC-V0.4.0-all-keys.bin> <output image>
#   patch_input_limit.py --check <image> [<image> ...]
#
# Designed and tested in the emulator: tools/emulator/adaptive_check.py.
# The stubs occupy 0x5760-0x57E4, after the fan patches' 0x5660-0x575B
# (docs 8.5); the state cells are XRAM 0x04F8 (absence seconds), 0x04F9
# (window seconds) and 0x04FA (input current high byte, self-healing).
import hashlib
import os
import sys

SHA256 = 'd96e1b3e6a4f0fd1a3ea288b234afae3ad41dcb460b40419300df3ea40005894'  # all-keys
SIZE = 0x20000
SIGNATURE = 0x40   # 16 bytes, excluded from the CRC
CRC_OFFSET = 0x4A   # big endian, inside the signature

# offset, original, new. The stub bytes come from tools/emulator/adaptive_check.py
EDITS = [
    # 1 Hz call site: LCALL 0x0FC4 -> LCALL TICK (0x5770)
    (0x0F7C, '12 0F C4', '12 57 70'),
    # ARM stub (0x5760): T = 3 s at XRAM 0x04F8, then the replaced instruction
    (0x5760, 'FF ' * 12, '90 04 F8 74 03 F0 90 04 AE 02 C4 16'),
    # TICK stub (0x5770): count T and W down, then the original 1 Hz call
    (0x5770, 'FF ' * 20, '90 04 F8 E0 60 02 14 F0 90 04 F9 E0 60 02 14 F0'
                         ' 12 0F C4 22'),
    # PLUG stub (0x5784): T nonzero = dropout; a second dropout within the
    # window steps the cap down 512 mA, floor 0x0C; every dropout arms W = 90
    (0x5784, 'FF ' * 49, '90 04 F8 E0 60 25 90 04 F9 E0 60 19 90 04 FA E0 14'
                         ' B4 0C 02 80 03 40 07 14 90 04 FA F0 80 06 74 0C'
                         ' 90 04 FA F0 90 04 F9 74 5A F0 90 04 AE 02 C4 0C'),
    # IIN stub (0x57C0): InputCurrent high byte from the cap cell (0x0C-0x13
    # accepted, anything else self-heals to 0x13), low byte stays 0x80
    (0x57C0, 'FF ' * 37, '90 04 FA E0 B4 0C 02 80 02 40 12 B4 14 02 80 0D 40'
                         ' 02 50 09 90 05 C2 F0 A3 74 80 F0 22 74 13 90 04 FA'
                         ' F0 80 EF'),
    # the two InputCurrent immediates in 0xBD38 -> LCALL IIN + 4 NOP
    (0xBD4A, '74 13 F0 A3 74 80 F0', '12 57 C0 00 00 00 00'),
    # AC plug handler (0xC409) and AC unplug handler (0xC413) -> LJMP stubs
    (0xC409, '90 04 AE', '02 57 84'),
    (0xC413, '90 04 AE', '02 57 60'),
]


def image_crc(data):
    # CRC-16/CMS over the image without the signature: matches all vendor builds
    crc = 0xFFFF
    for offset, byte in enumerate(data):
        if SIGNATURE <= offset < SIGNATURE + 16:
            continue
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x8005 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def check_common(data):
    errors = []
    if len(data) != SIZE:
        errors.append(f'size {len(data)}')
    if data[SIGNATURE:SIGNATURE + 10] != bytes.fromhex('a5a5a5a5a5a5a4958512'):
        errors.append('signature')
    if data[SIGNATURE + 12:SIGNATURE + 16] != bytes.fromhex('aa005555'):
        errors.append('signature tail')
    stored = (data[CRC_OFFSET] << 8) | data[CRC_OFFSET + 1]
    if image_crc(data) != stored:
        errors.append(f'CRC {stored:04X}, expected {image_crc(data):04X}')
    return errors


def apply(data):
    for offset, original, new in EDITS:
        o, n = bytes.fromhex(original), bytes.fromhex(new)
        if data[offset:offset + len(o)] != o:
            sys.exit(f'0x{offset:04X}: found {data[offset:offset + len(o)].hex()},'
                     f' expected {original}: wrong input image?')
        data[offset:offset + len(o)] = n
    crc = image_crc(data)
    data[CRC_OFFSET], data[CRC_OFFSET + 1] = crc >> 8, crc & 255
    return crc


def check_patched(data):
    errors = check_common(data)
    for offset, original, new in EDITS:
        n = bytes.fromhex(new)
        if data[offset:offset + len(n)] != n:
            errors.append(f'0x{offset:04X}')
    return errors


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == '--check':
        bad = 0
        for path in sys.argv[2:]:
            data = open(path, 'rb').read()
            errors = check_patched(data)
            print(f'{path}: ' + ('adaptive input limit ok' if not errors
                                 else 'MISSING/WRONG at ' + ', '.join(errors)))
            bad += bool(errors)
        return bad

    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    data = open(src, 'rb').read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        sys.exit(f'{src}: sha256 {digest}, expected the all-keys image ({SHA256})')
    data = bytearray(data)
    old_crc = bytes(data[CRC_OFFSET:CRC_OFFSET + 2])
    crc = apply(data)
    errors = check_common(data)
    if errors:
        sys.exit('generated image is not valid: ' + ', '.join(errors))
    with open(dst, 'wb') as f:
        f.write(data)
    print(f'{dst} written, CRC {crc:04X}, sha256 {hashlib.sha256(data).hexdigest()}')
    print('# byte edits (offset original new), CRC included:')
    for offset, original, new in EDITS:
        o, n = bytes.fromhex(original), bytes.fromhex(new)
        for i in range(len(o)):
            print(f'{offset + i:04X} {o[i]:02X} {n[i]:02X}')
    print(f'{CRC_OFFSET:04X} {old_crc[0]:02X} {data[CRC_OFFSET]:02X}')
    print(f'{CRC_OFFSET + 1:04X} {old_crc[1]:02X} {data[CRC_OFFSET + 1]:02X}')


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
