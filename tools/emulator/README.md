# 8051 emulator

Runs the EC firmware's **real machine code** in Python, instruction by instruction, without touching the board. It is used to test a routine, or a patch, before flashing it. No external dependencies.

| File | What it does |
|---|---|
| `cpu8051.py` | The CPU: registers, memories, banks and every instruction |
| `selftest.py` | 23 minimal programs that check the emulated CPU's instructions |
| `run_tests.py` | Keyboard tests on the images in `firmware/patched/` |
| `fan_check.py` | Fan tests on the firmware as it is |
| `fan_fix.py` | Proposed fan fixes, applied in memory only |
| `tach_read.py` | Tachometer-only patch, applied in memory only ([8.6](../../docs/8-fan-firmware.md#86-tachometer-patch)) |
| `asm8051.py` | Minimal assembler with labels, used by the patches |
| `fan_plant.py` | Model of the fan hardware: PWM, driver, fan, tachometer line and counter, temperature |
| `charge_check.py` | Charger value routine 0xBD38 before and after the InputCurrent patch of docs 9.6, in memory only |
| `adaptive_check.py` | Adaptive input current (docs 9.6): cap InputCurrent after an ACOK dropout, applied in memory only |
| `host_ctl.py` | Host control patch with timer and 85 °C threshold, also tested in the simulator ([8.8](../../docs/8-fan-firmware.md#88-host-control-patch)) |
| `fan_sim.py` | Real fan task every 100 ms inside `fan_plant.py`, with the scenarios of [8.7](../../docs/8-fan-firmware.md#87-fan-hardware-simulator) |

```fish
python3 tools/emulator/selftest.py
python3 tools/emulator/run_tests.py      # about one minute
python3 tools/emulator/fan_check.py
python3 tools/emulator/fan_fix.py
python3 tools/emulator/tach_read.py
python3 tools/emulator/fan_sim.py       # about 10 s
python3 tools/emulator/host_ctl.py
```

## How the CPU works

The `CPU` class takes the 128 KiB image and keeps the chip state in a few arrays:

| Field | What it represents |
|---|---|
| `rom` | The firmware image, read-only |
| `iram` | 256 bytes of internal RAM, stack included |
| `sfr` | Special function registers from `0x80` to `0xFF`: `A`, `B`, `PSW`, `SP`, `DPTR`, `P1` |
| `x` | 64 KiB of XRAM, i.e. external RAM **and peripheral registers** |
| `pc` | Next instruction to execute |
| `hooks` | Python functions to call when `pc` reaches a given address |
| `xw` | Optional function called on every XRAM write |

**The loop.** `step()` always does the same things:

1. If `pc` has a hook, run it.
2. Read a byte from `rom`: it is the instruction opcode.
3. Read any operands.
4. Update registers, memory and flags, as the chip would.

For example `74 28` is `MOV A,#0x28`: the emulator reads `0x74`, then `0x28`, and writes `0x28` to `sfr[0xE0]`, which is `A`. With `F0`, i.e. `MOVX @DPTR,A`, it writes `A` to `x[DPTR]`.

**Banks.** An 8051 only sees 64 KiB, but the image here is 128 KiB. `code()` does the same translation as the board:

| Address | Read from |
|---|---|
| `0x0000-0x7FFF` | Same position in the file: fixed area |
| `0x8000-0xFFFF`, bank 0 | File offsets `0x8000-0xFFFF` |
| `0x8000-0xFFFF`, bank 1 | Offsets `0x10000-0x17FFF` |
| `0x8000-0xFFFF`, bank 2 | Offsets `0x18000-0x1FFFF` |

Here the bank is the value of `P1`, so "bank 0" is what [1.2](../../docs/1-firmware-dump.md#12-architecture-and-memory-map) calls bank 1, where the fixed area is bank 0. The bank is in bits 0-2 of `P1` (`sfr[0x90]`). The firmware sets it, in the routines at `0x2800`, so cross-bank calls work without dedicated code.

## How a routine is tested

The emulator does not run the whole firmware. A test usually calls a single routine:

```python
def call(cpu, address, r7=None, r5=None):
    cpu.push(RETURN & 0xFF)          # fake return address, 0xDEAD
    cpu.push(RETURN >> 8)
    cpu.pc = address
    ...                              # arguments in R7 and R5
    for _ in range(200000):
        if cpu.pc == RETURN:         # the routine's RET brings us here
            return
        cpu.step()
    raise RuntimeError('no return')
```

Memory is prepared as if the rest of the firmware had already started, the routine is called and you look at what it wrote. This is how `fan_check.py` tests the curve:

```python
cpu = fresh(image)          # runs the real 0xB841, which loads the table
ec(cpu, TEMP, 55)           # EC offset 0x70 = 55 °C
call(cpu, 0xB9E9, r7=0)     # runs the real curve routine, channel 0
print(ec(cpu, TARGET))      # prints 80
```

The 200000-instruction limit stops tests that never return, for example a wait on a register nobody changes.

**Hooks.** They replace a part that cannot run. The PECI read, for example, would wait for an answer from the PCH. So `fan_fix.py` puts a hook on `0xDF98`: it writes a fake answer to `0x9625-0x9626`, sets the result in `R7` and makes the routine return straight away. The rest of the path, conversion included, is the real code.

**Watching writes.** With `cpu.xw` every XRAM write is recorded. `boot_writes()` starts from `pc = 0`, runs 3 million boot instructions and compares the writes of two images: any unexpected difference shows up immediately.

## Keyboard tests

`run_tests.py` compares each patched image with the original dump:

| Test | How it works |
|---|---|
| All cells | Simulates press and release of every key, also with Shift, Fn and Ctrl held, and compares the output scancodes |
| Fn↔Ctrl swap | Checks the two physical keys |
| Fn debounce | Goes through the real routine at `0xC4C8`, with repeated pin reads |
| Release order | Releases Fn before or after the key, which must give the same result |
| Random sequences | 100 sequences of 600 events, at the end no key may stay pressed |
| Writes at boot | Different from the original only where expected |
| Injected errors | Deliberately breaks `all-keys` in 15 ways: every error must be caught |

The last test checks the tests themselves: if an error got through, the tests would not be seeing it.

## Why it can be trusted

- `selftest.py` tests arithmetic, flags, jumps, stack and banks against independently computed results.
- The real code has run for millions of instructions with no unknown opcode.
- The keyboard results were later confirmed on the board with `evtest`.

## What it does not do

| Missing | Consequence |
|---|---|
| **Peripherals** | Registers are plain memory: a register reads the last value written. No PWM, tachometer, GPIO, eSPI or host. They have to be prepared by hand or with a hook |
| **Interrupts** | No interrupt routine starts by itself. The event flow has to be called by the test |
| **Timers and timing** | No clock: calls are counted, not seconds. The fan's 100 ms are deduced, not measured |
| **Boot ROM** | Starts from `pc = 0`, without the chip's ROM. It cannot say whether the CRC is checked |
| **Board** | No wiring, power or real fan |

So a passing test says that **the firmware logic does what we expect with those inputs**, not that the board will behave that way. A `fan_check.py` test proves that the duty reaches `0x1802`, not that the fan spins.

## Adding a test

1. Find the routine with `tools/i8051.py` and work out what it reads and writes.
2. Prepare the memory. If the routine waits on a peripheral, add a hook.
3. Call it with `call()`.
4. Check the result with `check()`, as in `fan_check.py`.
5. If it is a patch, break the patch on purpose and check that the test fails.
