#!/usr/bin/env python3
# Charging measurements on the X210AI with a WITRN K2 USB-C meter. No external deps.
#
#   k2_log.py events [--duration S]                   input spikes and dropouts, with ADP1/BAT0
#   k2_log.py log [--duration S] [--step CORES:S ...]  0.25 s log, optional stepped CPU load
#   k2_log.py raw [--count N]                         hex dump of K2 reports
#
# K2 format, found by comparing values (docs 9.7): 64-byte HID reports starting FF 55,
# about 100 per second. Voltage is a little-endian float32 at offset 46, current at
# offset 50 (sign depends on direction). Other fields are not decoded.
# The hidraw node belongs to root: sudo chmod 666 /dev/hidrawN for one session.
import argparse
import glob
import os
import struct
import subprocess
import sys
import time

PS = '/sys/class/power_supply/'
K2_ID = '00000716:00005060'


def rd(path):
    with open(path) as f:
        return f.read().strip()


def find_k2():
    for h in glob.glob('/sys/class/hidraw/hidraw*'):
        if K2_ID in rd(h + '/device/uevent'):
            return '/dev/' + os.path.basename(h)
    sys.exit('WITRN K2 not found')


def pkg_temp_path():
    for t in glob.glob('/sys/class/thermal/thermal_zone*/type'):
        if rd(t) == 'x86_pkg_temp':
            return os.path.dirname(t) + '/temp'
    return None


def decode(rep):
    if rep[:2] != b'\xff\x55' or len(rep) < 54:
        return None
    v = struct.unpack_from('<f', rep, 46)[0]
    a = abs(struct.unpack_from('<f', rep, 50)[0])
    return v, a


def sysstate():
    p = int(rd(PS + 'BAT0/power_now')) / 1e6
    vb = int(rd(PS + 'BAT0/voltage_now')) / 1e6
    return rd(PS + 'ADP1/online'), rd(PS + 'BAT0/status'), p, vb, rd(PS + 'BAT0/capacity')


def cmd_raw(dev, args):
    fd = os.open(dev, os.O_RDONLY)
    for _ in range(args.count):
        rep = os.read(fd, 64)
        d = decode(rep)
        print(rep.hex(' '), '' if d is None else f'| V={d[0]:.3f} I={d[1]:.3f}')


def cmd_events(dev, args):
    # An event starts when current exceeds --i-high or voltage falls below --v-low.
    fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
    t0 = time.time()
    v = a = 0.0
    hi = False
    start = peak = 0.0
    vmin = 99.0
    last = None
    lastrep = nextsys = 0.0
    while (t := time.time() - t0) < args.duration:
        try:
            while True:
                d = decode(os.read(fd, 64))
                if d is None:
                    continue
                v, a = d
                if not hi and (a > args.i_high or v < args.v_low):
                    hi, start, peak, vmin = True, t, a, v
                elif hi:
                    peak, vmin = max(peak, a), min(vmin, v)
                    if a < args.i_high - 0.2 and v > args.v_low + 0.1:
                        hi = False
                        print(f'{t:7.2f} event dur={t - start:5.2f}s Ipeak={peak:.2f}A '
                              f'Vmin={vmin:.2f}V', flush=True)
        except BlockingIOError:
            pass
        if t >= nextsys:
            nextsys = t + 0.05
            adp, st, p, vb, cap = sysstate()
            if (adp, st) != last or t - lastrep > 20:
                print(f'{t:7.2f} ADP={adp} {st:12} Vin={v:5.2f} Iin={a:4.2f} Pbat={p:5.2f}W '
                      f'Vbat={vb:.3f} cap={cap}', flush=True)
                last, lastrep = (adp, st), t
        time.sleep(0.005)


def cmd_log(dev, args):
    steps = [tuple(int(x) for x in s.split(':')) for s in args.step] or [(0, args.duration)]
    total = sum(s for _, s in steps)
    tz = pkg_temp_path()
    fd = os.open(dev, os.O_RDONLY)
    pids = []
    idx = -1
    buf = []
    lastp = 0.0
    t0 = time.time()

    def setload(n):
        nonlocal pids
        for p in pids:
            p.kill()
        pids = [subprocess.Popen(['yes'], stdout=subprocess.DEVNULL) for _ in range(n)]

    try:
        while (t := time.time() - t0) < total:
            acc = 0
            for i, (n, s) in enumerate(steps):
                if t < acc + s:
                    break
                acc += s
            if i != idx:
                idx = i
                setload(steps[i][0])
                print(f'# step {i}: {steps[i][0]} load processes for {steps[i][1]} s', flush=True)
            d = decode(os.read(fd, 64))
            if d is None:
                continue
            buf.append(d)
            if t - lastp >= 0.25:
                lastp = t
                vs = [x for x, _ in buf]
                ps = [x * y for x, y in buf]
                imax = max(y for _, y in buf)
                buf = []
                temp = int(rd(tz)) // 1000 if tz else -1
                adp, st, p, vb, cap = sysstate()
                print(f'{t:7.2f} n={len(pids):2d} Vin={min(vs):5.2f}/{max(vs):5.2f} Imax={imax:4.2f} '
                      f'Pmax={max(ps):5.1f}W ADP={adp} {st:12} Pbat={p:5.2f}W cap={cap} T={temp}',
                      flush=True)
                if temp >= args.max_temp and pids:
                    print('# temperature limit: load off for this step', flush=True)
                    setload(0)
    finally:
        for p in pids:
            p.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dev', help='hidraw node, found from the USB ID if omitted')
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('events')
    e.add_argument('--duration', type=float, default=240)
    e.add_argument('--i-high', type=float, default=3.8)
    e.add_argument('--v-low', type=float, default=19.0)
    lg = sub.add_parser('log')
    lg.add_argument('--duration', type=float, default=120)
    lg.add_argument('--step', action='append', default=[], help='CORES:SECONDS, repeatable')
    lg.add_argument('--max-temp', type=int, default=97)
    r = sub.add_parser('raw')
    r.add_argument('--count', type=int, default=4)
    args = ap.parse_args()
    dev = args.dev or find_k2()
    {'events': cmd_events, 'log': cmd_log, 'raw': cmd_raw}[args.cmd](dev, args)


if __name__ == '__main__':
    main()
