# Part 3: Fan curve

**The fan curve lives in the EC, not in the BIOS.** The EC firmware reads the CPU temperature, compares it with an 8-point table and drives the PWM outputs directly. In the `V0.4.0` firmware the table is written as constants and copied to RAM when the EC starts.

**Where the data comes from:** the code of `dumps/ec/EC-V0.4.0-20250723-read1.bin`, the EC RAM of 2026-10-17 and tests of the real code in the emulator. These routines are identical in `all-keys`. **Nothing has been measured on the fan:** no RPM, noise or temperatures under load. How to change it: [part 4](4-fan-acpi.md).

## 3.1 The path through the firmware

| Step | Where | What it does |
|---|---|---|
| Temperature | `0xDEB3-0xDF2F` | Computes the CPU temperature as TjMax minus an offset in 1/64 °C, in the style of PECI GetTemp, and stores it at xdata `0x9550`. TjMax is 110 °C (`0x6E`) by default, or the value read at `0x9628`. The data comes from PECI GetTemp over eSPI OOB ([8.1](8-fan-firmware.md#81-the-full-chain)), about every 1.8 s. **If the read fails, `0x9550` keeps the previous value** |
| Copy to the ACPI space | `0xBC02` | Copies `0x9550` to `0x0470`, i.e. offset `0x70` of the EC space seen through `0x62/0x66`. Happens about once per second |
| Curve | `0xB9E9-0xBB3B` | For each of the two channels, picks the source (offsets `0x70-0x73`), finds the highest threshold not exceeded and stores the target duty |
| Ramp and output | `0xBB3C-0xBC01` | Moves the current duty towards the target in steps of 1, clamps it to CTR1 and writes it to DCR0 (`0x1802`) or DCR1 (`0x1803`) |
| On and off | `0xBC14`, `0xB98F`, `0xB9BB` | If `0xCE90` returns 0, clears target and temperature and sets the PWM0/PWM1 pins (GPA0/GPA1, `GPCRA0/1` at `0x1610/0x1611`) as low GPIOs. Otherwise puts them back to the PWM function |
| Initial values | `0xB841`, from `0xBC0E` | Writes mode, hysteresis and table to `0x0440-0x046D`. A single call, in the `0xDBE5` init run at EC start (`0x04A8`) |

**`0xCE90`** returns 1 only if XRAM `0x00B0` is 1, probably the S0 state, and `0xCE71` returns 0. `0xCE71` holds the fan stopped if `0x04FB` (EC offset `0xFB`) is 1 or if counter `0x00C2` is not zero. What those two fields are for has not been decoded.

**Timing.** The loop is called from `0x0F1B`, in a cascade of counters at `0x0EBC`: 5 ticks, then 10 (`0x44`), 20 (`0x45`) and 60 (`0x47`). If the tick is 1 ms, as the last stage of 60 suggests, the steps are 5 ms, 50 ms, 1 s and 1 min. The loop runs every 100 ticks, **about 100 ms**. The tick period was not read from the timer configuration, but the ramp measured on the board, about 10 counts per second, confirms it.

**PWM registers** (init table at `0x3308`):

| Register | Value | Meaning |
|---|---|---|
| `CTR1` `0x1841` | `0x98` = 152 | Period. Duty is `DCR/(CTR+1)` and with `DCR = CTR` the output stays high (IT5570 datasheet, section 7.12), so `0x98` means 100 % |
| `PCSSGL` `0x180C` | `0x05` | Channels 0 and 1 on group 1, with prescaler C4 and CTR1 |
| `CLK6MSEL` `0x1840`, `PCFSR` `0x180B` | `0x0E`, `0x00` | Group 1 clock = 6.14 MHz |
| `C4CPRS` `0x1827` | `0x01` | Divider 2 |

The PWM frequency is therefore 6.14 MHz / (2 × 153) ≈ **20 kHz**, derived from the registers and the IT5570 datasheet, not measured.

There is no direct access to the tachometer registers (`0x181E-0x1821`): the pins are configured as tachometer ([5.5](5-hardware.md#55-fan)), but the firmware does not read the RPM.

## 3.2 Layout in the EC space

The two channels are interleaved: channel 0 at even offsets, channel 1 at odd ones. Offsets relative to the start of the EC space (xdata `0x0400`):

| Offset | Field | Factory value |
|---|---|---|
| `0x40/0x41` | Mode, see [3.3](#33-verified-behaviour) | `0x10` |
| `0x42/0x43` | Temperature used | — |
| `0x44/0x45` | Target duty | — |
| `0x46/0x47` | Current duty | — |
| `0x4A/0x4B` | Hysteresis below the first threshold, no effect ([3.3](#33-verified-behaviour)) | 2 |
| `0x4C/0x4D` | Ramp dividers: low nibble rising, high nibble falling | 0 |
| `0x4E-0x6D` | 8 threshold/duty pairs | Table below |
| `0x70` | CPU temperature | Updated by the EC |
| `0x71` | Source 1: the firmware reads it and never writes it | 0 |
| `0x72/0x73` | Sources 2 and 3: the firmware only clears them (`0xC6BF`) | 0 |
| `0x7B` | If 0, bit 0 of the source is cleared: 1 becomes 0, 3 becomes 2 | 0 |

| CPU temperature | 40 °C | 45 °C | 50 °C | 55 °C | 60 °C | 70 °C | 75 °C | 80 °C |
|---|---|---|---|---|---|---|---|---|
| Duty (out of 152) | 20 | 40 | 60 | 80 | 100 | 120 | 140 | 152 |
| Duty in % | 13 | 26 | 39 | 52 | 65 | 78 | 92 | 100 |

Below 40 °C the target is 0, i.e. fan stopped. Both channels use the same source and the same table. How many fans are actually connected is unknown: the X200/X201 chassis has one.

**EC RAM of 2026-10-17** (`history/diagnostics-20261017/ec_ram.bin`): the table is identical to the factory values on both channels, but `0x70` is `0x64` (100 °C) and the current duty is `0x98` (100 %) on both. There are three hypotheses: the CPU really was at 100 °C during the diagnostics, the temperature arrived wrong, or it was a stale value left after a failed read. The test in [4.4](4-fan-acpi.md#44-read-only-test) settles it.

## 3.3 Verified behaviour

These tests run the real routines in the emulator: `python3 tools/emulator/fan_check.py`. They test the firmware logic, not what the fan does.

**Mode** (`0x40/0x41`):

| Bits | Effect |
|---|---|
| 0-3 | Temperature source: `0x70+n` |
| 4-6 = 1 | PWM with ramp towards the target. **This is the factory value** |
| 4-6 = 0 | The pin becomes a high GPIO: fan at full speed, whatever the duty |
| 4-6 = other | PWM, but the duty stays where it is |
| 7 | The curve is not computed: the target stays at what is written in `0x44/0x45` |

| Value | Result | Tested |
|---|---|---|
| `0x10` | Curve with ramp | Yes |
| `0x90` | **Manual:** target written by hand, ramp active | Yes, 30 out of 30 |
| `0x12` | Curve, with the temperature written by the host to `0x72` | Yes, 50 °C → 60 |
| `0x00`, `0x80` | Full speed, through GPIO | From the code: the emulator only shows the duty frozen |
| `0x20` | Duty frozen | Yes |

**Ramp.** One step per call: 152 calls from 0 to 100 %, about 15 s, and the same on the way down. Each direction has a 2-bit divider in bits 2-3 of its own nibble: `0x04`, `0x08` and `0x0C` slow the rise by 2, 3 and 4 times, `0x40`, `0x80` and `0xC0` the fall. Bits 0-1 are the counter and the EC rewrites them.

**Hysteresis has no effect.** The code at `0xBB13-0xBB35` wants to keep the fan on down to `threshold - hysteresis`, but in the branch that should keep the value it does not read the previous duty: `0x65` still holds the source number, i.e. 0. With the factory source the result is 0 either way. In the emulator the target at 39 °C is 0 even when starting from 45 °C, with hysteresis 2 and with hysteresis 10.

**Power-off.** `0xB98F` clears the target when `0xCE90` returns 0. In curve mode the target is recomputed on resume; in manual mode it stays 0 and the fan does not restart ([4.6](4-fan-acpi.md#46-risks)).

## 3.4 Assessment

An assessment derived from the logic. Each point has to be confirmed by the measurements in [3.5](#35-what-to-measure).

| Item | What happens | Consequence |
|---|---|---|
| **Steps** | No interpolation: the target jumps by 20 counts (13 %) at each threshold, and the ramp spreads it over about 2 s | Noticeable speed changes |
| **No hysteresis** | With the temperature straddling a threshold the target swings at every read, about every 1.8 s | Likely hunting, especially at 40 °C between stopped and 13 %. The ramp barely helps: in that time it covers almost a full step |
| **Light use** | Measured at idle: EC temperature 49-57 °C, target 40-60, duty around 39 % ([8.2](8-fan-firmware.md#82-reading-problems)) | The fan never stops, and swings between roughly 26 and 44 % |
| **Full speed at 80 °C** | 100 % is reached 30 °C below TjMax (110 °C). Measured: with a steady load at PL1 the temperature stays at 74-79 °C and the duty at 92 % | Cautious and noisy: under a long load the fan runs almost flat out |
| **Gap at 65 °C** | Between 60 and 70 °C the step is 10 °C, elsewhere 5 °C | Harmless: flat zone at 65 % |
| **Symmetric ramp** | Rise and fall are the same | The falling divider is already in the firmware, just unused. `0xC0` in `0x4C/0x4D` would be enough to reduce hunting |
| **No kick-start** | From standstill it rises one count at a time and stops at 13 % if the temperature stays low | If the fan does not start at 13 %, it stays still between 40 and 45 °C. Depends on the fan model |
| **Single source** | CPU only: VRM, SSD and case do not count | Known limit, no fix without new sources |
| **No tachometer** | A stalled fan is not detected | No alarm |
| **20 kHz duty** | Above the audible range | With a 3-wire fan, like the one in the photo, the PWM drives a driver that regulates the supply ([5.5](5-hardware.md#pwm-and-tachometer-with-3-wires)). If it switches it at 20 kHz, the tachometer signal may arrive chopped |

**Summary.** The curve is cautious: it protects the CPU and gets noisy earlier than needed. The real defects are the inactive hysteresis and a high duty even under light load. Both can be fixed without hardware: from the OS ([part 4](4-fan-acpi.md)) or in the firmware ([part 8](8-fan-firmware.md)).

**Starting point for a quieter curve.** Not a recommendation: the numbers must be adapted to the start-up threshold and to the measured temperatures.

| CPU temperature | 50 °C | 55 °C | 60 °C | 65 °C | 70 °C | 75 °C | 80 °C | 85 °C |
|---|---|---|---|---|---|---|---|---|
| Duty (out of 152) | 20 | 30 | 40 | 55 | 75 | 100 | 125 | 152 |

## 3.5 What to measure

| Measurement | How | What for |
|---|---|---|
| EC temperature against `coretemp`, at idle and under load | [4.4](4-fan-acpi.md#44-read-only-test), read-only | Know which point of the curve is in use and close the 100 °C case |
| Current duty at idle | Offsets `0x46/0x47`, read-only | Confirm the light-use estimate |
| Steady state with a fixed load | Offsets `0x42`, `0x46` and `coretemp`, every second for 10 minutes | See whether it hunts and where it settles |
| Minimum start and hold duty | Writing to the EC space, [4.5](4-fan-acpi.md#45-write-test) | First useful point of the curve |
| RPM against duty | Tachometer or oscilloscope, [6.1](6-hardware-and-recovery.md#61-missing-measurements) | Real curve |
| Noise against duty | Sound level meter or phone app, same position | Choose the points of the new curve |
