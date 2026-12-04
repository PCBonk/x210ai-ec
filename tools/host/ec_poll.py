#!/usr/bin/env python3
# Read EC memory (XRAM) via I2EC at high rate and log every change.
# Optionally run k2_log.py events in parallel on the same clock.
# Reads only; needs root for /dev/port. The D2 side is at 0x4E/0x4F on this
# board (0x2E/0x2F answers 0xFFFF); the chip ID is checked first.
#
#   ec_poll.py [--duration S] [--addr 0x0346 0x0347 ...] [--no-k2] [--out FILE]
#
# Default addresses (docs 9): round counter, SMBus staging, charger write
# shadows and read-backs, AC flag. Rows: t followed by the values in hex.
import argparse
import glob
import os
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
K2_ID = '00000716:00005060'

DEFAULT_ADDRS = [
    0x0346, 0x0347,              # round counter, big-endian (0xBF33)
    0x0303, 0x0304,              # SMBus staging: protocol, command
    0x05C0, 0x05C1,              # ChargeOption0 write shadow
    0x05C2, 0x05C3,              # InputCurrent write shadow
    0x05C4, 0x05C5,              # ChargeCurrent write shadow
    0x05C6, 0x05C7,              # ChargeVoltage write shadow
    0x05E4, 0x05E5,              # ChargeOption3 write shadow
    0x05D2, 0x05D3,              # InputCurrent read-back
    0x05D4, 0x05D5,              # ChargeCurrent read-back
    0x05D6, 0x05D7,              # ChargeVoltage read-back
    0x05F0, 0x05F1,              # ProchotStatus read-back
    0x05F4, 0x05F5,              # DischargeCurrent read-back
    0x0506, 0x0507,              # battery Voltage
    0x0508, 0x0509,              # battery Current, signed
    0x0516, 0x0517,              # battery ChargingCurrent request
    0x0571,                       # AC flag
]


class SuperIo:
    def __init__(self, base=0x4E):
        self.port = os.open('/dev/port', os.O_RDWR)
        self.sio = base

    def outb(self, port, value):
        os.pwrite(self.port, bytes([value]), port)

    def inb(self, port):
        return os.pread(self.port, 1, port)[0]

    def read(self, index):
        self.outb(self.sio, index)
        return self.inb(self.sio + 1)

    def d2_write(self, register, value):
        self.outb(self.sio, 0x2E)      # D2ADR index
        self.outb(self.sio + 1, register)
        self.outb(self.sio, 0x2F)      # D2DAT index
        self.outb(self.sio + 1, value)

    def d2_read(self, register):
        self.outb(self.sio, 0x2E)
        self.outb(self.sio + 1, register)
        self.outb(self.sio, 0x2F)
        return self.inb(self.sio + 1)

    def ec_read(self, address):
        self.d2_write(0x11, address >> 8)
        self.d2_write(0x10, address & 255)
        return self.d2_read(0x12)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--duration', type=float, default=60)
    ap.add_argument('--addr', nargs='*', type=lambda s: int(s, 16), default=None,
                    help='EC addresses to poll, hex; default: docs 9 set')
    ap.add_argument('--no-k2', action='store_true', help='do not run k2_log.py events')
    ap.add_argument('--out', default='/tmp/ec-poll.csv')
    args = ap.parse_args()
    addrs = args.addr if args.addr else DEFAULT_ADDRS

    sio, chip = None, None
    for base in (0x4E, 0x2E):
        s = SuperIo(base)
        c = s.read(0x20) << 8 | s.read(0x21)
        print(f'Super I/O chip ID at 0x{base:02X}: 0x{c:04X}')
        if c in (0x5570, 0x5571):
            sio, chip = s, c
            break
    if sio is None:
        sys.exit('no IT5570/IT5571 at 0x4E or 0x2E: stopping without further access')
    print('polling: ' + ' '.join(f'0x{a:04X}' for a in addrs))

    k2 = None
    if not args.no_k2:
        k2out = open('/tmp/ec-poll-k2.txt', 'w')
        k2 = subprocess.Popen([sys.executable, 'tools/host/k2_log.py', 'events',
                               '--duration', str(args.duration)],
                              cwd=REPO, stdout=k2out, stderr=subprocess.STDOUT, text=True)
        print(f'k2_log.py started, pid {k2.pid}')
    t0 = time.time()

    out = open(args.out, 'w')
    out.write('t,' + ','.join(f'0x{a:04X}' for a in addrs) + '\n')
    last, n = None, 0
    while (elapsed := time.time() - t0) < args.duration:
        vals = [sio.ec_read(a) for a in addrs]
        n += 1
        if vals != last:
            out.write(f'{elapsed:.4f},' + ','.join(f'{v:02X}' for v in vals) + '\n')
            last = vals
    out.close()
    print(f'{n} iterations, {n / args.duration:.0f} Hz')
    if k2:
        k2.wait()
        k2out.close()
        print('k2_log.py done, output in /tmp/ec-poll-k2.txt')


if __name__ == '__main__':
    main()
