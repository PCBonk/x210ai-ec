# Part 8: Fans, EC firmware analysis

Where the firmware reads and sets the fan badly, and how it can be fixed. [Part 3](3-fan-curve.md) describes the curve, [part 4](4-fan-acpi.md) the ways to change it from the OS.

**Where the data comes from:** the `V0.4.0` code, the IT5570 datasheet and tests in the [emulator](../tools/emulator/README.md). No test has been done on the board, and **no image with these fixes has been generated**.

**In short:** the firmware keeps the CPU safe mostly by being cautious, not by control. It does not know whether the fan is spinning, it ignores temperature read errors and its hysteresis does not work. The main problems can be fixed in firmware with about 200 bytes of code, without touching the hardware. RPM needs a measurement on the board first.

## 8.1 The full chain

| Stage | Where | What happens | Period |
|---|---|---|---|
| Scheduling | `0xB614` → `0xE639` | Runs only with the OOB channel ready (`0x3113` bits 0 and 1), `0x9555` and `0x9564` at zero and `0xCE90` = 1 | 100 ms task |
| TjMax | `0xDE89` | If `0x9551` is 0 it asks the CPU once. On failure it uses 110 °C | Once |
| Request | `0xDF98`, template at `0x3409` | Sends over eSPI, OOB channel, the message `21 00 08 20 01 05 0F 30 01 02 01`: **PECI GetTemp** to CPU `0x30`, through the PCH | About 1.8 s |
| Response | `0xDF65`, `0xE006` | Waits up to 256 waits of about 15 µs, then copies to `0x9620` | About 4 ms at most per wait |
| Conversion | `0xDEC4-0xDF2E` | `0x9550 = TjMax - (-raw) / 64`, in whole degrees | After each response |
| Publishing | `0xBC02` | Copies `0x9550` to EC offset `0x70` | About 1 s |
| Curve and ramp | `0xB9E9` | See [3.1](3-fan-curve.md#31-the-path-through-the-firmware) | About 100 ms |
| Output | `0x1802`, `0x1803` | Duty on PWM0 and PWM1, about 20 kHz | About 100 ms |
| RPM | None | The pins are configured, the registers are never read | Never |

The periods come from the counter cascade ([3.1](3-fan-curve.md#31-the-path-through-the-firmware)), assuming a 1 ms tick. The `0x31B0-0x31C4` path is the datasheet's eSPI OOB registers (section 6.1.3.4). The PECI block at `0x3000` is used elsewhere, not on this path.

## 8.2 Reading problems

| ID | Problem | Evidence | Consequence | Severity |
|---|---|---|---|---|
| **L1** | **Read errors ignored.** If `0xDF98` fails, `0xDEC2` returns and `0x9550` stays as it is. `0x9508` counts the failures but nobody reads it | Only two accesses to `0x9508`, both increments. Emulator: 55 °C stays 55 °C | With the CPU heating up and OOB stalled, the fan stays at the old duty with no alarm | **High** |
| **L2** | **Tachometer never read.** `0x181E-0x1821` have no accesses, direct or through a table | Search of the image | A stalled fan is not detected, and no tool can show the RPM | **High** |
| **L3** | **PECI errors taken as temperature.** The response is not checked: codes `0x8000-0x8004` become 110 °C | Emulator, all five codes | The error drives the fan to full speed. It goes in the safe direction, but falsifies the reading | Medium |
| **L4** | **No sensor for Linux.** No `fan` in hwmon, `acpitz` stuck at 27.85 °C, no `_FST` | [4.1](4-fan-acpi.md#41-what-the-factory-acpi-provides) | The OS cannot monitor the fan | Medium |
| **L5** | **No thermal protection in the EC.** `0x9550` only serves the fan: there is no comparison against a shutdown threshold | Accesses to `0x9550`: only the two writes and the copy to `0x0470` | The firmware does not shut the machine down. The CPU's own protections remain | Medium |
| **L6** | **Slow, unfiltered sample.** One read about every 1.8 s, in whole degrees | [8.1](#81-the-full-chain) | A momentary spike counts as much as a steady temperature | Low |
| **L7** | **Stale `0x70` when off.** In S3 and S5 reading stops and the offset keeps its last value, while `0x42` and `0x44` are cleared | `0xB98F` does not touch `0x470` | Reading the EC space while off can mislead. On resume the curve starts from there for about 2 s | Low |
| **L8** | **Tachometer unreliable from outside.** The datasheet says reading `F1TLRR/F1TMRR` from D2EC/I2EC is not guaranteed | IT5570 datasheet, 7.12.4.15 | RPM from the host needs a patch, not I2EC | Low |

**The 100 °C case of 17 October.** It narrows down: a PECI error code would give 110 °C, so that value is a valid reading. The second test shows the EC at 100 °C with duty 152 in the first seconds of load: the same situation as the dump, so the most likely explanation is a real spike during the diagnostics.

### Measurements on the board

Scripts and logs are in `history/fan-test-20261107/`: `ec_log.sh` and `ec-log.csv` for the first test, `ec_log2.sh` and `ec-log2.csv` for the second, `spike.py` for the spikes.

First test on 2026-11-07, with `all-keys` and read-only `ec_sys`, one read per second for 153 s. The load lasted only 3 s, because the script's 95 °C limit tripped on a spike.

| Data | Values |
|---|---|
| `coretemp` | 46-95 °C |
| EC temperature `0x70` and `0x42` | **54 °C in every read** |
| Target `0x44` | 60 in every read |
| Duty `0x46` | 64 in the initial dump, 63 on the first row, then 60 |
| Table and mode | Factory values, mode `0x10` |

At 46-48 °C the curve should have given 40, so **in this test the EC temperature did not update**, while ramp and curve worked. The falling duty at the start shows that the value had changed shortly before.

Second test on 2026-11-07, still read-only: 6 bytes every 5 s, 1 minute idle, 5 minutes of load on 22 threads, 3 minutes of cool-down. **Here the EC temperature follows `coretemp`,** so the freeze is not constant. The most obvious difference between the two tests is the read rate, 52 bytes per second against 6 every 5 s, but the link is not proven yet.

| Phase | EC temperature | Target | Duty | Average frequency |
|---|---|---|---|---|
| Idle | 49-57 °C | 40-60 | 44-67, swinging | About 1200 MHz |
| First 20 s of load | Up to 100 °C | 152 | Rises to 152 | About 2640 MHz |
| Steady load | 74-79 °C | 140, once 120 | 140 (92 %) | About 1850 MHz |
| Cool-down | 47-65 °C | 40-100 | 40-115, swinging | About 1100 MHz |

- **Hunting confirmed:** at idle the target jumps between 40 and 60 and the duty never settles (I1, I2).
- **Ramp confirmed:** from 86 to 137 in 5 s, i.e. about 10 counts per second, consistent with the 100 ms loop.
- **Power limit:** after about 25 s the frequency drops from 2640 to 1850 MHz and the temperature from 100 to 74 °C. The CPU slows down because of the switch from PL2 (64 W) to PL1 (28 W), not thanks to the fan. Real wattage was not measured.
- **Throttling:** `package_throttle_count` rises by about 650 events in the seconds at 100 °C and keeps rising slowly even with the spikes at idle. The cause of the events was not read.
- **RPM:** not measured. The value 3705 in the output is that counter.

**`coretemp` spikes.** With 2 s of load from 46 °C the peak was 101 °C with 1 thread, 100 °C with 4 and 90 °C with 22, back to 47 °C within a second of the end, except with 1 thread (82 °C). `coretemp` updates once per second. It is a local spike of the core in turbo: the heatsink does not have time to receive it and the fan cannot react.

## 8.3 Settings problems

| ID | Problem | Evidence | Consequence | Severity |
|---|---|---|---|---|
| **I1** | **Hysteresis has no effect,** because of a register mistake at `0xBB13-0xBB35` | [3.3](3-fan-curve.md#33-verified-behaviour) | With the temperature on a threshold the fan keeps changing speed | **High** |
| **I2** | **Steps large compared with the ramp.** In 1.8 s the ramp covers about 18 counts, almost a whole step of 20 | Calculation from [8.1](#81-the-full-chain) | The ramp does not absorb the hunting: it can reach 12 % at every read | **High** |
| **I3** | **Manual mode with no expiry.** `0x90` has no timeout, and after suspend the target stays 0 | Emulator, [4.6](4-fan-acpi.md#46-risks) | Fan stopped with the machine on | **High** if manual mode is used |
| **I4** | **Hot curve from 40 °C.** Over 50 % at 55 °C, 100 % at 80 °C | [3.4](3-fan-curve.md#34-assessment) | Noise under light load | Medium |
| **I5** | **Falls as fast as it rises.** The divider is there, but set to 0 | Emulator | Makes I2 worse | Medium |
| **I6** | **No checks on the EC space.** All 256 bytes are writable and the table is not validated | [4.2](4-fan-acpi.md#42-the-ec-write-command) | A host mistake can stop the fan. `0xFB` at 1 turns it off through `0xCE71` | Medium |
| **I7** | **Settings not persistent.** The table is in RAM: on EC reset the factory values come back | `0xB841`, only at boot | Needs an OS service, or the patch | Medium |
| **I8** | **No kick-start.** From standstill the fan only gets 13 % | [3.4](3-fan-curve.md#34-assessment) | If that duty is not enough, it stays still between 40 and 45 °C. To be measured | To be measured |
| **I9** | **Source 1 blocked.** Without `0x7B` at 1, source 1 becomes 0 and 3 becomes 2 | Emulator | Only matters if sensors are added | Low |
| **I10** | **Non-zero source in the hysteresis band.** The target becomes the source number: 1, 2 or 3 | Code | Near-zero duty. Does not happen today, because the source is 0 | Low |

## 8.4 What can be fixed and how

| Problem | From the OS | EC patch | Hardware |
|---|---|---|---|
| I4 curve, I5 fall | **Yes,** in RAM | **Yes,** permanent | — |
| I2 hunting | Partly, with `0xC0` in `0x4C/0x4D` | **Yes** | — |
| I1 hysteresis | No: it can only be emulated by a service | **Yes** | — |
| I3 manual | With care on resume | **Yes** | — |
| I7 persistence | Needs a service | **Yes** | — |
| L1 errors, L3 PECI | No | **Yes** | — |
| L2 RPM | No | **Yes,** if the tachometer is connected | Measurement on EC 47 and 48 |
| L4 Linux sensors | With an SSDT: `_TMP` from `0x70`, `_FST` | Needed for RPM | — |
| L5 thermal protection | Can be monitored by a service | Possible, to be designed | — |
| I8 kick-start | Only with measurement and manual mode | Possible after measuring | — |

**Recommended order:**

1. Read the EC space and measure ([4.4](4-fan-acpi.md#44-read-only-test), [3.5](3-fan-curve.md#35-what-to-measure)).
2. Try curve and divider from the OS ([4.5](4-fan-acpi.md#45-write-test)).
3. Check the tachometer pins ([6.1](6-hardware-and-recovery.md#61-missing-measurements)).
4. Have a recovery route ready ([`RECOVERY.md`](../RECOVERY.md), [6.2](6-hardware-and-recovery.md#62-possible-modifications)).
5. Only then generate and flash a patch, starting from [8.5](#85-proposed-firmware-fixes).

## 8.5 Proposed firmware fixes

`tools/emulator/fan_fix.py` applies these changes **in memory only** to `all-keys` and tests them. It writes no file. It adds 251 bytes at `0x5660`, in the free area after the `all-keys` code.

| Where | Before | After | Fixes |
|---|---|---|---|
| `0xBB31` | `50 03` | `00 00` | I10: below the table the target is always 0 |
| `0xBB36` | Writes the target | Jumps to the new hysteresis routine | I1, I2 |
| `0xDEBE` | `LCALL 0xDF98` | `LCALL` to the error check | L1, L3 |
| `0xB60B` | `LCALL 0xBC14` | `LCALL` to the extended fan task | L2, I3 |
| `0xDC44` | `LCALL 0xBC0E` | `LCALL` to the extended init | I5 |

**Hysteresis.** Applies to every threshold, not only the first:

```
target = max(new, min(old, curve(temperature + hysteresis)))
```

On the way up nothing changes. On the way down the fan keeps its step until the temperature has fallen `0x4A` degrees below the threshold, 2 °C by default. If the temperature collapses, the target follows the curve. With hysteresis 0 the curve is the factory one.

| Sequence | Factory | With the fix |
|---|---|---|
| From 41 to 39 °C | 0 | 20 |
| From 41 to 37 °C | 0 | 0 |
| From 60 to 58 °C | 80 | 100 |
| From 60 to 57 °C | 80 | 80 |
| From 80 to 30 °C | 0 | 0 |
| From 30 to 39 °C | 0 | 0 |

**Temperature errors.** The routine wraps `0xDF98` and also treats a `0x8000-0x8004` response as an error. It counts consecutive failures in offset `0x7C`, readable from the OS. After 5 errors, the next one sets 90 °C and the fan goes to full speed. A good read clears the counter.

**Tachometer.** The task publishes the counts in offsets `0x74-0x77` with the same routine as the standalone patch ([8.6](#86-tachometer-patch)).

**Leaving manual mode.** When `0xCE90` returns 0, the task clears bit 7 of the mode: on resume the curve restarts by itself.

**Fall.** At EC start `0x4C/0x4D` are `0xC0`: falling 4 times slower than rising.

**Curve.** The proposal does not change it: the values depend on the measurements. They are the `MOV A,#xx` bytes in `0xB841-0xB98E`, twice for the two channels.

### Checks done

| Test | Result |
|---|---|
| Rising curve, hysteresis, channel 1, hysteresis 0 | All ok |
| Manual mode and host source | Unchanged |
| Good read, 5 errors, fail-safe, recovery, PECI error | All ok |
| Tachometer in `0x74-0x77`, leaving manual mode | Ok, with simulated values |
| Keyboard, 508 cases | Identical to `all-keys` |
| Writes at boot | 186216 compared, identical apart from the new fields |

### Limits

- The registers are plain memory: the emulator does not prove that `0x181E` really holds the RPM, nor that the tachometer reaches the pin.
- If the OOB channel is stalled, `0xE639` returns before the read: the error check is not called and problem L1 remains in that case.
- At boot the first reads may fail. With 6 consecutive errors the fan would go to full speed for a few seconds: to be evaluated on the board.
- Offsets `0x74-0x77` and `0x7C` are free according to the code search and are 0 in the 17 October RAM. An indirect read cannot be fully ruled out.
- A real patch needs an extended `tools/patch_keyboard.py`, a recomputed CRC and the rules of [2.1](2-software-flashing.md#21-keyboard-patch). The flash has the usual risks ([2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks)).

## 8.6 Tachometer patch

`tools/emulator/tach_read.py` tests the RPM read on its own, **in memory only** on `all-keys`, without the other fixes. It is the smallest patch that makes the RPM readable from the OS, and it also answers the question about the third wire ([5.5](5-hardware.md#pwm-and-tachometer-with-3-wires)). `fan_fix.py` uses the same routine.

**Why a patch and not I2EC.** The datasheet says reading `F1TLRR/F1TMRR` from D2EC/I2EC does not give guaranteed values (L8). Inside the EC this is the intended way to read them.

**Reference: system76/ec.** System76's open firmware runs on the same chip and reads the tachometer like this (`src/app/main/fan/common.c`, `src/ec/ite/pwm.c`):

| | system76/ec | This patch |
|---|---|---|
| Registers | `F1TLRR/F1TMRR` `0x181E-0x181F`, `F2TLRR/F2TMRR` `0x1820-0x1821` | The same |
| Pin selection | Writes `TSWCTLR` `0x1848` = 0: TACH0A and TACH1A | Does not write it: 0 is already the reset value (datasheet 7.12.4.32), and the firmware never touches `0x1848` |
| PWM enable | `ZTIER` = `0x02`, `PWMLCCR` = `0xFF` | Already so in the init table at `0x3308` |
| Read | `(F1TMRR << 8) \| F1TLRR`, once | Low and high byte, twice. Publishes only if the two reads match, up to 3 attempts, otherwise keeps the previous value |
| Conversion | RPM in the EC, 32-bit division, `P = 2`, 9.2 MHz clock | Raw count: the OS does the division and can choose `P` |
| Where | ACPI offsets `0xD0-0xD3` | Offsets `0x74-0x77`, free in this firmware |
| When | At every fan step | At every call of the fan task, `0xB60B` |

The datasheet asks to read the two bytes "as a pair", but does not say whether reading the first latches the second. The double read works in both cases. The raw count avoids adding a 32-bit division in 8051.

**Change.** 72 bytes at `0x5660` and a single call changed:

| Where | Before | After |
|---|---|---|
| `0xB60B` | `LCALL 0xBC14` | `LCALL` to the routine, which calls `0xBC14` and then reads the two tachometers |

After `0xB60B` the code jumps to `0xED56`, which does not use the registers left by `0xBC14`: the routine can use `A`, `R5-R7` and `DPTR`.

**From the OS.** `0x74-0x75` fan 1, `0x76-0x77` fan 2, low byte first. RPM follows from the datasheet (section 7.12.3.2):

```
rpm = 60 × fs / (count × P)        fs = FreqEC / 128 ≈ 71.9 kHz
```

`P` is the number of pulses per revolution, usually 2. Count 0 means stopped. `FreqEC` is 9.2 MHz typical (Table 10-2), with a 1.7 % tolerance between 0 and 70 °C. With `P = 2`: 539 = 4000 rpm, 1078 = 2000.

### Checks done

| Test | Result |
|---|---|
| Stable counts on both channels, low byte first | Ok |
| Fan stopped, count 0 | Ok |
| Count changing between the two bytes, from `0x00FF` to `0x0100` | Publishes `0x0100`. A plain copy would give `0x01FF`, i.e. half the RPM |
| Count changing between the two reads | Publishes the new value |
| Count changing at every read | Keeps the previous value, at most 12 reads |
| Fan task with 3 temperatures, fan on and off, automatic and manual mode, 30 calls | Memory identical to the original, apart from `0x74-0x77` |
| Keyboard, writes at boot | Identical to `all-keys` |
| Cost | 45 instructions per call, 2 more bytes of stack |

### Limits

- The emulator tests the logic, not the hardware: it does not know whether the tachometer reaches EC 47, nor how the counter behaves with no pulses.
- If the driver switches the supply at 20 kHz, the count may be dirty ([5.5](5-hardware.md#pwm-and-tachometer-with-3-wires)). Only a comparison with a measurement will tell.
- The same limits as 8.5 apply to offsets `0x74-0x77` and to the flash.

## 8.7 Fan hardware simulator

`tools/emulator/fan_sim.py` runs the **real fan task** (`0xB60B`, every 100 ms) with the tachometer patch, inside a model of the hardware around the EC (`tools/emulator/fan_plant.py`). The firmware is the real code. The hardware is a set of hypotheses with parameters: a passing test says how the model behaves, not the board.

| Part | Model | Where the values come from |
|---|---|---|
| PWM | Duty from `DCR0/CTR1`, period from the registers in the table at `0x3308`, GPIO pin high or low from `GPCRA0/GPDRA` | Firmware: about 20 kHz |
| Driver | `linear`: DC voltage proportional to duty. `switched`: supply switched at the PWM rate. `pwm4`: 4-wire fan, for comparison | Hypotheses ([5.5](5-hardware.md#pwm-and-tachometer-with-3-wires)) |
| Fan | 5000 rpm at 100 %, starts from 25 %, stops below 12 %, time constants 0.8 s rising and 2 s falling, 2 pulses per revolution | Hypotheses |
| Tachometer line | Low in the first half of each pulse, only if the fan is powered. Pull-up to 3.3 V | Open collector, as usual |
| ITE counter | At every falling edge writes the ticks at `fs = 9.2 MHz / 128` since the previous edge. With no edges for `0xFFFF` ticks (0.9 s) writes 0. Adjustable glitch filter, none by default | Datasheet 7.12.3.2 for the formula. Timeout and filter are hypotheses |
| Temperature | Two nodes, die and heatsink, capped at 100 °C. Load: idle, PL2 64 W for 25 s, PL1 28 W, idle | Roughly calibrated on the 2026-11-07 test (8.2) |
| Timing | One 8051 instruction = 12 clocks at 9.2 MHz. The host reads the two bytes through I2EC 20 µs apart | Hypotheses |

Model time also advances while EC code runs. So a count can change between reading one byte and the other, as on the board.

```fish
python3 tools/emulator/fan_sim.py              # all scenarios, about 10 s
python3 tools/emulator/fan_sim.py switched     # just one
```

### What the model predicts

| Scenario | What the OS reads from `0x74-0x75` | Consequence |
|---|---|---|
| `linear`: linear driver | Correct RPM within 3 % when the speed is stable. Duty identical to the unpatched firmware | The patch works |
| `pwm4`: 4-wire fan | Same | — |
| `switched`: switched supply, no filter | Below 100 %, absurd values, up to over a million rpm, because every PWM period inside a pulse counts as an edge. Correct only at 100 % | With this driver the tachometer is useless without a filter, in the chip or in firmware |
| `filter`: switched, 30 µs filter | Correct above 60 % duty, 0 below. When the duty drops, the last value lingers for about 0.9 s | The result depends on a filter the datasheet does not describe |
| `no-tach`: tachometer not connected | Always 0, with the fan spinning | — |
| `blocked`: fan stalled | Always 0, **identical** to a disconnected tachometer | Software cannot tell them apart: a measurement is needed |
| `no-start`: fan that does not start at 13 % | At 42 °C the curve asks for 20/153 = 13 %. Duty above 0, RPM 0, read 0 | The patch makes defect I8 visible |
| `sleep`: S3 after 15 s | Pins low, fan stopped, read 0 | — |

**Torn reads.** In 600 reads per scenario, neither the patch nor a plain copy ever published a value the register never held. The host I2EC read did so once, in the `switched` case. With pulses of a few milliseconds the risk is low. The double read is cheap and covers the fast cases.

### What an instrument on the connector would read

Fan stable in manual mode, 1 s window. Mean voltage and edge frequency, i.e. what a multimeter with an Hz function or a logic analyser shows:

| Hypothesis | Duty | +V wire | TACH wire | PWM wire |
|---|---|---|---|---|
| `linear` | 50 % | 2.48 V, 0 Hz | 1.65 V, 84 Hz | — |
| `linear` | 100 % | 5.00 V, 0 Hz | 1.65 V, 167 Hz | — |
| `switched` | 50 % | 2.48 V, **20 kHz** | 2.48 V, bursts at 20 kHz | — |
| `switched` | 100 % | 5.00 V, 0 Hz | 1.65 V, 167 Hz | — |
| `pwm4` | 50 % | 5.00 V, 0 Hz | 1.65 V, 84 Hz | 1.64 V, 20 kHz |
| `pwm4` | 100 % | 5.00 V, 0 Hz | 1.65 V, 167 Hz | 3.30 V, 0 Hz |

Tell them apart below 100 %. At 100 % the three hypotheses give the same reading on the tachometer.
- **Frequency on the +V wire:** 20 kHz means a switched supply.
- **Mean voltage on the +V wire:** if it changes with load but the frequency stays 0, the driver is linear.
- **TACH wire:** the frequency follows the RPM, at 2 pulses per revolution. Bursts at 20 kHz confirm switching.

### Limits

- The fan is linear and the sensor has no inertia. A real fan has a different RPM-duty curve and a start threshold to be measured (3.5).
- The ITE counter is modelled from the datasheet formula. Timeout, filter and behaviour with no pulses are hypotheses.
- The thermal model only serves to move the curve as in the real test, not to predict temperatures.
- The "not guaranteed" I2EC read is modelled only as a delay between the two bytes. Other chip effects are unknown.

## 8.8 Host control patch

`tools/emulator/host_ctl.py` tests, **in memory only** on `all-keys`, a patch that lets the OS request a duty without the defects of the factory manual mode ([4.6](4-fan-acpi.md#46-risks)). It includes the 8.6 tachometer. From ACPI it is used by the SSDT in [4.7](4-fan-acpi.md#47-ssdt-acpi-40-fan).

**Protocol.** The host writes with command `0x81`, first the request and then the timer:

| Offset | Content |
|---|---|
| `0xC9` | Requested duty, 0-152 (152 = 100 %) |
| `0xCA` | Timer: 0 off, 1-254 tenths of a second, 255 no expiry |

**Rules in the EC:**

| Case | Target |
|---|---|
| Timer at 0 | The curve, identical to the factory one |
| Timer active, temperature below 85 °C | The request, whether below or above the curve |
| Timer active, 85 °C or more | The higher of request and curve: above 80 °C the curve is 152 |
| Timer reaches 0 | The curve again: if the OS hangs, the EC takes the fan back |
| Suspend or power-off | Timer cleared: on resume the curve applies until the host writes again |

The firmware stays in its curve mode (`0x10`): the patch only changes the target that the curve writes, before the ramp. The factory manual mode `0x90` stays as it was.

**Change.** 132 bytes at `0x5660`, tachometer included, and two places changed:

| Where | Before | After |
|---|---|---|
| `0xB60B` | `LCALL 0xBC14` | Fan task, tachometer, then the timer: cleared if `0xCE90` says off, otherwise decremented at every 100 ms pass, except at 255 |
| `0xBB36` | `LCALL 0xBC6D`, write of `0x65` | Jumps to the routine that chooses between request and curve, writes the target and returns to `0xBB3C` |

`0xCE90` and `0xCE71` only read, so calling them a second time changes nothing.

**Choice of offsets.** Out of all 256 offsets, only 11 are 0 in the 17 October RAM and appear neither as a direct access, nor as a constant in the code, nor as a DSDT field. `0xC9-0xCA` is one of the two contiguous pairs. `0x79` looked free but is not: `0xC1C5` copies a 16-bit value from `0x0504` into `0x78-0x79`. The constant criteria also give false positives, which is why the tachometer stays in `0x74-0x77`, where nobody writes.

### Checks done

| Test | Result |
|---|---|
| No request, 8 temperatures from 30 to 95 °C | Target identical to the factory firmware |
| Request 30 at 70 °C, 140 at 30 °C | 30 and 140: the host can lower and raise |
| Request 30 at 84 and 85 °C | 30, then 152 |
| Second channel | Follows the request |
| 5-tenths timer | Counts down, then the target goes back to the curve (120 at 70 °C) |
| Timer 255, 300 passes | Does not expire |
| Suspend | Timer cleared, curve on resume |
| Timer written to 0 by the host | Curve comes back |
| Writes via `0xD90E`, the real path of command `0x81` | Reach `0xC9` and `0xCA` |
| Tachometer, keyboard, writes at boot | As in 8.6 |

**In the 8.7 simulator**, with the load of the 7 November test:

| Scenario | Result |
|---|---|
| The OS requests 26 % with no expiry | Below 85 °C the target is 40. For 21 s above 85 °C it goes to 152. Peak 97 °C, against 96 °C with the factory curve |
| The OS renews a 3 s timer requesting 20, then hangs at 20 s | After 3 s the target goes back to the curve, 100-120 |
| Request 60 with no expiry, suspend from 10 to 15 s | After resume, curve |
| Same suspend with the factory manual mode | Target 0 and fan stopped after resume, with the CPU at 70 °C: the defect the patch avoids |
| The OS requests 100 % at idle | Duty 100 %, tachometer at 5000 rpm |

### Limits

- With 255 an OS hang leaves the request active until suspend. Only the 85 °C threshold protects. For a service that renews the timer, a timed value is better.
- Linux's `acpi-fan` driver only calls `_FSL` when the state changes, so it does not renew a timer: that is why the SSDT uses 255.
- The 85 °C threshold is a constant in the code (`SAFE_C`). The temperature is the one used by the curve, updated about once per second. With a PECI error it reads 110 °C (L3), so the fan goes to full speed.
- Hooks at `0xB60B` and `0xBB36` are also in `fan_fix.py`: a final patch must merge the two, with hysteresis before the choice between request and curve.
- The flash limits of 8.5 and 8.6 apply.
