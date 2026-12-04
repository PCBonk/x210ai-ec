# Part 9: Charging and 65 W adapters

Why charging stops and restarts with a 65 W adapter but not with a 100 W one. It happens on both USB-C and the barrel jack.

**Where the data comes from:** the `V0.4.0` code (the installed `all-keys` image is identical in this area), the DSDT of 17 October, the TI bq24780S datasheet (SLUSC27C, rev. C, March 2017), the upower history and measurements taken on 4 December 2026 with a WITRN K2 USB-C meter. **Nothing was written to the EC.**

**In short:** the EC tells the charger it may draw up to 4992 mA, about 100 W, whatever adapter is connected. About every 60 s the input current rises by about 1.3 A for an instant. A weak 65 W adapter cannot hold that peak. Its voltage falls below the "adapter present" threshold, and the charger disconnects it for about 1 s and switches to the battery. The EC sees AC disappear, stops charging, then restarts it. The fix is an input limit that suits the adapter, as a two-byte EC patch ([9.6](#96-possible-fixes)). The cause of the 60 s peak has not been found yet ([9.5](#95-open-questions)).

## 9.1 Hardware and firmware involved

| Item | Where | What it does |
|---|---|---|
| Charger | SMBus, 8-bit address `0x12` | Registers `0x12`, `0x14`, `0x15`, `0x37-0x3D`, `0x3F`, `0xFE`, `0xFF`: they match the **TI bq24780S**. The chip marking has not been checked |
| Battery | SMBus, 8-bit address `0x16` | Simplo smart battery, read with the standard SBS commands |
| SMBus driver | `0xD189` (start), `0xD1E7` (service) | Asynchronous transactions on channel A (`0x1C00-0x1C06`). Start: command from `0x0304`, protocol from `0x0303` (`0x4C` read word, `0x4D` write word), data pointer in `0x0306` |
| Charger table | `0x31B4`, 16 entries of 4 bytes | Protocol, command, XRAM pointer. 5 writes, then 11 reads |
| Start-up table | `0x3174`, 16 entries | 11 reads, then 5 writes. Used after the adapter is plugged in |
| Shadow registers | XRAM `0x05C0-0x05F4` | **Big-endian:** the byte at `ptr+0` goes to D1 (`0x1C05`), the one at `ptr+1` to D0 (`0x1C04`) |
| Value calculation | `0xBD38`, called by `0xBED0` before every transaction | See 9.2 |
| AC input for the EC | GPI4, `0x1609` bit 4 | Entry 2 of the `0x2795` table: flag `0x00C8` bit 2, **counter and debounce set to zero**. Handlers: `0xC409` (plugged, then `0xBFC9`) and `0xC413` (unplugged, then `0xC001`) |

The shadow addresses:

| bq24780S register | Command | Shadow written | Shadow read |
|---|---|---|---|
| ChargeOption0 | `0x12` | `0x05C0` | `0x05D0` |
| ChargeCurrent | `0x14` | `0x05C4` | `0x05D4` |
| ChargeVoltage | `0x15` | `0x05C6` | `0x05D6` |
| ChargeOption3 | `0x37` | `0x05E4` | `0x05E6` |
| ChargeOption2 | `0x38` | - | `0x05E2` |
| DischargeCurrent | `0x39` | - | `0x05F4` |
| ProchotStatus | `0x3A` | - | `0x05F0` |
| ChargeOption1 | `0x3B` | - | `0x05DE` |
| ProchotOption0/1 | `0x3C`, `0x3D` | - | `0x05EA`, `0x05EE` |
| InputCurrent | `0x3F` | `0x05C2` | `0x05D2` |
| ManufacturerID, DeviceID | `0xFE`, `0xFF` | - | `0x05C8`, `0x05CA` |

**Write period.** After each transaction the counter at `0x0346` restarts from 5. After the full round of 16 transactions it restarts from `0x1D4C` (7500) (`0xBF33`). The counter goes down by one each time `0xD1E7` runs with no transaction in progress. `0xD1E7` runs on alternate phases of the task called from `0x0F83` (`0xB57C`). With the 1 ms tick assumed in [3.1](3-fan-curve.md#31-the-path-through-the-firmware), a round would take about 15 s. If `0xD1E7` ran every 8 ms, it would take 60 s, like the peak measured in 9.4. Not verified.

## 9.2 Values written to the charger

Routine `0xBD38`, with the adapter present (`0x00C8` bit 2 = 1):

| Register | Value | Meaning (datasheet) |
|---|---|---|
| InputCurrent | **`0x1380` = 4992 mA**, fixed (`0xBD47`) | With a 10 mΩ sense resistor (the datasheet's reference value), about 97-100 W at 19.5-20 V. **It does not depend on the adapter or on the PD contract.** The only other value written is 0, without an adapter |
| ChargeOption0 | `0xE108`, or `0xE109` when `0x1608` bit 0 (GPH0) is high | `0xE108` is the power-on default: low power mode, 175 s watchdog, 800 kHz, charging enabled. With GPH0 high the EC writes `0xE109`, which inhibits charging (bit 0), zeroes current and voltage and sets `0x04A3` bit 0. What GPH0 means is not known |
| ChargeOption3 | `0x9A44` | Bit 15 discharge current regulation on; bit 12 ACOK rising deglitch **1.3 s**; bit 10 ACOC (input overcurrent) **off**; bit 6 LSFET protection; bit 2 **hybrid power boost on** |
| ChargeVoltage | The battery's `ChargingVoltage` (`0x0518`) | `0x3150` (12624 mV) when the battery information is not valid |
| ChargeCurrent | The battery's `ChargingCurrent` (`0x0516`), with a cap | Cap `0x0800` (2048 mA) when `0xCE90` = 1, that is with the system on, otherwise `0x0C00` (3072 mA). 384 mA when the request is under 128 mA. 900 mA when the battery temperature (`0x0504`) is under `0x0B41` (15 °C). 0 with the alarms in `BatteryStatus` (`0x055C` & `0xD0`: over charged, terminate charge, over temperature) or with fully charged (`0x055D` & `0x20`) |

**After a full charge.** `0x0563` = `0xB1` and `0x04A3` bit 1. Charging only restarts when `RelativeStateOfCharge` (`0x050E`) falls under 96 % (`0xC2DB`). The full-charge condition also triggers when `RemainingCapacity` equals `FullChargeCapacity` and the current is under 30 mA (`0xBE30`).

**Without an adapter** (`0xBEB1`): InputCurrent 0, ChargeOption0 `0xE109`, ChargeCurrent and ChargeVoltage 0, `0x04A3` bit 3.

**Hybrid boost.** The datasheet (7.4.2) says that with boost enabled the charger lets the battery discharge when the input exceeds 107 % of InputCurrent. Here that threshold is about 5.3 A. A 65 W adapter (3.25 A) never gets there, so boost does not protect it.

**ADC.** `0xD3DA` samples ADC channels 0, 1 and 2 into `0x0390-0x0392`, but no code uses them. The EC does not measure the adapter's power.

## 9.3 What Linux sees

- `ADP1._PSR` returns `PWRS`, which is updated only in `_Q0A` from the `ACIN` field (EC offset `0x80` bit 0).
- `BAT0._BST` reads `B1ST` (offset `0x81`), computed by `0xC0CE`. **"Discharging" (bit 0) is set only when the AC flag at `0x0480` bit 0 is zero.** With the adapter present it reports "charging" (bit 1) even while the battery is helping the adapter, except after a full charge.
- The current (`B1CR`, offset `0x8C`) is the absolute value of the battery's `Current`, so the sign is lost.
- `0x0480` copies `0x0571`, which the AC handlers of 9.1 set and clear (`0xC1BE`, every second and on each event).

The upower history for the night of 4 December (01:38-02:44, charging at about 22 W) shows, about every 60 s, a "discharging" state at 0 W for about 11 s, then "charging" again. By 9.3 this means the EC's AC flag was zero.

## 9.4 Measurements with the WITRN K2

The K2 sat inline on USB-C, with its data port connected to the board. The battery was between 58 % and 76 %, with KiCad open (one core at 100 %) and no other load. Tool: `tools/host/k2_log.py` ([9.7](#97-measurement-tool)).

**Adapter A, 65 W.**

| Phase | Input | Battery | Duration |
|---|---|---|---|
| Normal | 19.85 V, 2.5-3.4 A (50-67 W) | Charging at about 22.6 W (1.8-1.9 A) | - |
| Peak | 19.80 V, **4.3-4.45 A (86-88 W)** | In one case the battery rose to about 44 W | 0.02 s to 12 s, about every 60.1 s |

No dropout: the voltage stayed above 19.8 V.

**Adapter B, Ugreen 65 W, measured maximum about 77 W.**

| t (s) | Event |
|---|---|
| 121.96 and 123.57 | 20-40 ms peaks: 3.96-4.04 A, minimum voltage **18.11-19.20 V** |
| 219.58 | 20 ms peak: 4.02 A, minimum 18.43 V |
| Next run: 17.4 / 77.7 / 137.9 / 198.2 | Input at **0.01 A with 20.10 V**, ADP1 = 0, BAT0 "Discharging". After about 1 s the input is back at about 2.7 A and the status at "Charging" |

At 20.1 V and 0.01 A the adapter is on but supplies no current: the charger has disconnected it.

**Interpretation, consistent with the datasheet (7.3.1.2, 7.3.2):**

1. About every 60 s the board asks for about 1.3 A more.
2. Adapter B cannot hold 20 V and falls below the ACDET threshold. The threshold depends on the divider on the board, which we do not know: between 18.1 V (tripped) and 19.8 V (not tripped).
3. The charger pulls ACOK low (3 µs falling deglitch), opens ACFET and RBFET and connects the battery.
4. After 1.3 s (ChargeOption3 bit 12) it reconnects the adapter.
5. The EC sees GPI4 low, with no debounce: it stops charging, reports "discharging", then restarts with `0xBFC9`.

With a 100 W adapter the voltage holds and nothing happens. That GPI4 is wired to the ACOK pin has not been checked on the board, but the timing matches.

**Temperature.** At idle with KiCad the CPU sits between 80 °C and 103 °C. With `yes` on all 22 threads it reaches 98 °C in about 10 s, so the loaded test was stopped.

**Adapters compared.** It is the voltage drop on a fast current step that matters, not the continuous power rating. The charger only looks at the voltage.

| Adapter | Measured behaviour | Result |
|---|---|---|
| Dell 65 W (adapter A) | 19.85 V at idle, 19.80 V at 86 W | Never below the threshold, no dropout |
| Ugreen 65 W (adapter B) | 77 W continuous in earlier tests, but already 19.4 V under normal load and 18.1-18.8 V on the ~4 A peaks | Below the threshold: drops |
| Ugreen 100 W | 4 December, 240 s: many ~4 A peaks (up to 4.49 A), Vmin 19.28 V; idle 19.83 V | Holds: **no dropout**, no `ADP=0` line. Workaround confirmed |

**PL2 test (4 December, evening).** Two `events` runs of 240 s with adapter B, battery 36-42 %, no artificial load (PL1 28 W, PL4 65 W untouched):

| PL2 | Dropouts in 240 s | Peaks seen | Vmin |
|---|---|---|---|
| 64 W (default) | 3: t ≈ 48, 107, 227 s | 3.87 A and 3.81 A before the one at 107 s | 19.15-19.23 V |
| 30 W | 4: t ≈ 27, 88, 128, 147 s | 3.41 A, 3.88 A, 1.89 A | 18.40-18.83 V |

At 147 s the dropout had no peak caught by the meter, and the one at 128 s followed a peak of only 1.89 A. Lowering PL2 reduces the base load but not the dropouts: **the ~60 s peak does not come from the CPU power limit**, so only the charger side (input current limit, ACOK deglitch) can fix it.

## 9.5 Open questions

- **Cause of the 60 s peak.** Candidates: the full round of charger writes, if `0xD1E7` runs every 8 ms (9.1); battery behaviour; the converter restarting on each write. Not the CPU power limit: at PL2 30 W the peaks and the dropouts stay ([9.4](#94-measurements-with-the-witrn-k2)). To check: the real tick period, for example with a counter read through `ec_sys`, and which write coincides with the peak. In one case the battery power reported by the EC rose from 22 to 44 W during the peak, above both caps of 9.2.
- **Input sense resistor.** The 4992 mA figure assumes 10 mΩ. With 20 mΩ the limit would be half, but the measurements (over 4 A at the input) say it is not.
- **GPI4 = ACOK.** To check with the multimeter, along with the ACDET threshold from the divider resistors.
- **USB-C PD.** The PD code in bank 0 (`0x3400-0x4300`, Analogix controller) is not decoded. Whether the EC knows the contract power is unknown.

## 9.6 Possible fixes

| Fix | Bytes | Effect | Cost |
|---|---|---|---|
| InputCurrent at `0x0C00` (3072 mA) | `0xBD4A`: `74 13` → `74 0C`; `0xBD4E`: `74 80` → `74 00`; CRC | The charger never draws more than about 60 W: it reduces charging, and the battery helps through boost when needed. The peak no longer pulls the voltage down | The limit also applies to a 100 W adapter: under heavy load the battery drains instead of charging |
| **InputCurrent at `0x0C80` (3200 mA), chosen** | As above, `74 0C` and `74 80` | About 62 W, well under the 77 W the Ugreen 65 W holds continuously | Same as above; little margin for an adapter that only delivers its rated 3.25 A |
| ACOK deglitch at 150 ms | ChargeOption3 `0x9A44` → `0x8A44`: `0xBD55` and `0xBEC3`, `74 9A` → `74 8A` | If a dropout still happens, it lasts about 150 ms instead of 1.3 s | None known. The datasheet uses 1.3 s to keep the ACFET off during overcurrent |
| Limit from the PD contract | To design | 65 W → about 3 A, 100 W → about 5 A | Needs the PD code decoded. No known way to identify a barrel adapter |
| Remove the peak | To design | Removes the cause | It has to be found first (9.5) |

The bytes were checked in the `all-keys` image and are identical in the original dump. Linux cannot write the charger directly (it is on the EC's SMBus), so a flash is needed. **Before flashing**, finish the recovery test on a spare chip ([TODO](../TODO.md#disaster-recovery-test-on-a-spare-chip-in-order)).

**Test without a patch:** lowering PL2 reduces the base load and so the total peak (`echo 30000000 | sudo tee /sys/class/powercap/intel-rapl:0/constraint_1_power_limit_uw`, undone at reboot). **Run on 4 December: the dropouts do not go away** ([9.4](#94-measurements-with-the-witrn-k2)); PL2 is not a workaround. Default values: PL1 28 W, PL2 64 W, PL4 65 W.

**Plan agreed on 2026-12-04:**

1. ~~Use the Ugreen 100 W for now and check it with `k2_log.py events --duration 240`~~. **Done, 4 December: no `ADP=0` line in 240 s** ([9.4](#94-measurements-with-the-witrn-k2)). The 100 W adapter is the workaround. The ~60 s peaks appear with it too, as bursts up to 4.49 A with Vmin 19.28 V: the peak is adapter-independent, only the voltage sag changes.
2. ~~Test PL2 at 30 W with the Ugreen 65 W.~~ **Done, 4 December: the dropouts stay (9.4).** The peak is not from the CPU power limit, which is what the input current patch addresses.
3. Prepare the image with InputCurrent `0x0C80` (3200 mA, about 62 W: under the Ugreen 65 W's 77 W) and test it in the emulator. `0x0C80` rather than `0x0C00`, because the Ugreen holds 77 W continuously.
4. Flash only after the recovery test, then repeat the K2 measurements with all three adapters.
5. Later: a limit that follows the USB-C PD contract, so that a 100 W adapter is not capped.

## 9.7 Measurement tool

`tools/host/k2_log.py` reads the WITRN K2 (USB `0716:5060`, HID) together with ADP1, BAT0 and the CPU temperature.

- **K2 format**, found by comparing values: 64-byte reports starting with `FF 55`, about 100 per second. Voltage: little-endian float32 at offset 46. Current: float32 at offset 50, with a sign that depends on direction. The other fields are not decoded.
- **Access:** `/dev/hidrawN` belongs to root. For one session, `sudo chmod 666 /dev/hidrawN` is enough; repeat it after replugging.
- **Usage:**

```fish
python3 tools/host/k2_log.py events --duration 240          # peaks and dropouts, with ADP1 and BAT0
python3 tools/host/k2_log.py log --duration 120 --step 0:30 --step 4:30   # log every 0.25 s, stepped load
```

The load is made of `yes` processes. It stops by itself above the temperature given with `--max-temp` (97 °C by default).
