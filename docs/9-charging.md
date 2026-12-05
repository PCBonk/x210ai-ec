# Part 9: Charging and 65 W adapters

Why charging stops and restarts with a 65 W adapter but not with a 100 W one. It happens on both USB-C and the barrel jack.

**Where the data comes from:** the `V0.4.0` code (the installed `all-keys` image is identical in this area), the DSDT of 17 October, the TI bq24780S datasheet (SLUSC27C, rev. C, March 2017), the upower history and measurements taken on 4 December 2026 with a WITRN K2 USB-C meter. **Nothing was written to the EC.**

**In short:** the EC tells the charger it may draw up to 4992 mA, about 100 W, whatever adapter is connected. About every 60 s the input current rises by about 1.3 A for an instant. A weak 65 W adapter cannot hold that peak. Its voltage falls below the "adapter present" threshold, and the charger disconnects it for about 1 s and switches to the battery. The EC sees AC disappear, stops charging, then restarts it. The fix is the **adaptive input limit** of [9.6](#96-possible-fixes): keep `0x1380` until two dropouts within 90 s prove the adapter weak, then step down 512 mA per confirmed dropout to a floor of `0x0C80`. Built and tested in the emulator, not flashed. The cause of the 60 s peak has not been found yet ([9.5](#95-open-questions)).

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

**Write period, measured on 4 December** ([9.8](#98-hunting-the-60-s-peak-4-december-evening)): the counter at `0x0346` (16-bit, big-endian) goes down by one every **2.000 ms** exactly, so the 7500-count round lasts **15.0 s**, not 60 s. Each round starts with the 5 writes (ChargeOption3, InputCurrent, ChargeVoltage, ChargeCurrent, ChargeOption0) about 8 ms apart, followed by 11 reads; after the adapter comes back the start-up table runs instead (11 reads, then the 5 writes). Between transactions the counter restarts from 5.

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

The K2 sat inline on USB-C, with its data port connected to the board. The battery was between 58 % and 76 %, with KiCad open (one core at 100 %) and no other load. Tool: `tools/host/k2_log.py` ([9.7](#97-measurement-tools)).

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
| Sungdeal 65 W (generic) | 5 December, four runs at 12-81 %: peaks to 4.40-4.44 A (about 86 W), Vmin 19.33-19.36 V; 19.6-19.8 V the rest of the time | Holds: **no dropout, no `ADP=0` line in 2410 s**. A nominally 65 W adapter that does not enforce its rating |

**Sungdeal 65 W, detail (5 December).** At 62-67 % the ~60 s peak is there with the same period (clusters 59.4-60.1 s apart), but with a different shape: not one 250 ms episode, but clusters of 6-18 spikes of 0.01-0.92 s spread over about 2-3 s, up to 4.44 A. The voltage never falls below 19.34 V, so the charger never disconnects it: the ACDET threshold is below 19.34 V. With the battery at 80-81 % the events had already stopped, as with the other adapters. A 30-minute run from 12 % (415 events, longest one 11.47 s, Vmin 19.33 V, still no dropout) shows the low-charge behaviour: the clean 60.9-61.0 s period appears only at 12-14 %, then the activity comes in irregular bursts, intense around 17-20 %, quiet around 21-22 %, again at 32 % and 35 %. The "crazy phase" of 9.8 — with the Ugreen it came with the ACOK bouncing every 1-1.5 s — happens here too, but **without a single ACOK drop**: the oscillation is intrinsic to the charge path and does not need the disconnect-reconnect cycle. For the adaptive patch of [9.6](#96-possible-fixes) this adapter behaves correctly: it never trips ACOK, so it would never be capped — and it does hold the peaks.

**PL2 test (4 December, evening).** Two `events` runs of 240 s with adapter B, battery 36-42 %, no artificial load (PL1 28 W, PL4 65 W untouched):

| PL2 | Dropouts in 240 s | Peaks seen | Vmin |
|---|---|---|---|
| 64 W (default) | 3: t ≈ 48, 107, 227 s | 3.87 A and 3.81 A before the one at 107 s | 19.15-19.23 V |
| 30 W | 4: t ≈ 27, 88, 128, 147 s | 3.41 A, 3.88 A, 1.89 A | 18.40-18.83 V |

At 147 s the dropout had no peak caught by the meter, and the one at 128 s followed a peak of only 1.89 A. Lowering PL2 reduces the base load but not the dropouts: **the ~60 s peak does not come from the CPU power limit**, so only the charger side (input current limit, ACOK deglitch) can fix it.

## 9.5 Open questions

- **Cause of the 60 s peak.** The charger write round (every 15 s, [9.1](#91-hardware-and-firmware-involved)), the CPU power limit ([9.4](#94-measurements-with-the-witrn-k2)) and PROCHOT are excluded; the EC is a spectator ([9.8](#98-hunting-the-60-s-peak-4-december-evening)). What remains is the charge path or the battery itself: the events only happen while charging, their period follows the state of charge, and the energy balance says the battery briefly charges at about twice the current although no charger register changes. To check: which rail moves during an episode (EC ADC, `0xD3DA`), the real charge current with a clamp or a sense resistor, and whether the Simplo gauge acts on its FETs.
- **Input sense resistor.** The 4992 mA figure assumes 10 mΩ. With 20 mΩ the limit would be half, but the measurements (over 4 A at the input) say it is not.
- **GPI4 = ACOK.** To check with the multimeter, along with the ACDET threshold from the divider resistors.
- **USB-C PD.** The PD code in bank 0 (`0x3400-0x4300`, Analogix controller) is not decoded. Whether the EC knows the contract power is unknown.

## 9.6 Possible fixes

| Fix | Bytes | Effect | Cost |
|---|---|---|---|
| InputCurrent at `0x0C00` (3072 mA) | `0xBD4A`: `74 13` → `74 0C`; `0xBD4E`: `74 80` → `74 00`; CRC | The charger never draws more than about 60 W: it reduces charging, and the battery helps through boost when needed. The peak no longer pulls the voltage down | The limit also applies to a 100 W adapter: under heavy load the battery drains instead of charging |
| **InputCurrent at `0x0C80` (3200 mA), chosen** | One byte: `0xBD4B` `13 → 0C` (the low byte stays `80`); CRC | The charger never draws more than about 62 W: it reduces charging, and the battery helps through boost when needed. The peak no longer pulls the voltage down | The limit also applies to a 100 W adapter: under heavy load the battery drains instead of charging |
| ACOK deglitch at 150 ms | ChargeOption3 `0x9A44` → `0x8A44`: `0xBD55` and `0xBEC3`, `74 9A` → `74 8A` | If a dropout still happens, it lasts about 150 ms instead of 1.3 s | None known. The datasheet uses 1.3 s to keep the ACFET off during overcurrent |
| Limit from the PD contract | To design | 65 W → about 3 A, 100 W → about 5 A | Needs the PD code decoded. No known way to identify a barrel adapter |
| **Adaptive, graduated: let the adapter prove itself, chosen and built** | 4 hooks (16 B) + stubs at `0x5760-0x57E4` (118 B): 134 bytes + CRC | InputCurrent stays at `0x1380` until **two** ACOK dropouts (absences ~1-1.5 s) happen within 90 s: then each further confirmed dropout steps it down 512 mA (`0x1380 → 0x1180 → 0x0F80 → 0x0D80 → 0x0C80`), and `0x0C80` is the floor, until the next reboot. An adapter that never trips ACOK — 100 W, Dell 65 W, Sungdeal 65 W — keeps full power; any adapter, barrel included, is protected | Two dropouts per session with a weak adapter before the limit moves, up to four before it reaches the floor; a user unplug+replug faster than 3 s is excluded by the T window, but two such replugs within 90 s would step the limit down (harmless, until reboot) |

**Adaptive limit, graduated (2026-12-05, `tools/emulator/adaptive_check.py`; first version 4 December).** The EC cannot know the adapter: the XRAM diff 65 W↔100 W shows no contract data (only battery state), and bank 0's `0x3400-0x4300` is a data table, not code. But the adapter can prove itself: a dropout is an adapter absence of ~1-1.5 s, a real unplug lasts longer. The graduation agreed on 5 December: the first dropout only arms a 90 s window (wider than the Ugreen's ~60.1 s dropout period, or it would never fire twice); a second dropout inside the window steps the limit down, and every dropout re-arms it. So:

- `0xC413` (AC unplug, first 3 bytes) → `LJMP 0x5760`: arm T = 3 s (`XRAM 0x04F8`).
- `0x0F7C` (`LCALL 0x0FC4`, the 1 Hz call) → `LCALL 0x5770`: count T and the window W (`XRAM 0x04F9`) down every second; then the original call runs.
- `0xC409` (AC plug, first 3 bytes) → `LJMP 0x5784`: if T is still nonzero the absence was a dropout: if W is nonzero (a second dropout inside the window) the cap cell steps down by 2 with a floor of `0x0C`; W is re-armed to 90 on every dropout.
- `0xBD4A` (the two InputCurrent immediates, 7 bytes) → `LCALL 0x57C0` + 4 NOP: the high byte comes from the cap cell (low byte stays `0x80`). The cell is self-healing: only `0x0C-0x13` is accepted, anything else (including 0 at boot) becomes `0x13`.
- Cells `0x04F8-0x04FA`: 0 in the fingerprints of 4 December, never a `MOV DPTR` constant in the image, not written by the host. Stubs at `0x5760-0x57E4`, after the fan patches' `0x5660-0x575B` (docs 8.5), asserted empty and non-overlapping.
- The round counter cannot be used as the detector: it stays frozen at 0 during **any** absence, real unplug included (measured, 9.9 s on battery).

Verified in the emulator: fresh boot writes `0x1380`; a real unplug (5 s) never changes anything, even in the middle of a window; the first dropout only arms W; the second steps to `0x1180`, further ones walk to `0x0F80`, `0x0D80` and the `0x0C80` floor, then stay; after the window expires a new dropout is a "first" one again; a corrupted cell heals above and below the range; without the adapter InputCurrent is still 0 and charging inhibited.

**Image built (2026-12-05):** `tools/host/patch_input_limit.py` turns `EC-V0.4.0-all-keys.bin` (sha256 checked) into `EC-V0.4.0-all-keys-adaptive.bin` (sha256 `0f68134e719ba1154aedab45f2b5a510cf554432f4bc69e4dd4e323b3c9d3615`): 134 code bytes plus the recomputed CRC `FCC1` (the original `0x791C` convention verified). The generated image is byte-identical to the emulator's `apply()` output except for the CRC, which the emulator does not update. The public byte delta is `firmware/edits/EC-V0.4.0-all-keys-adaptive.txt` (136 lines, CRC last; round-trip checked against the image), and `patch_input_limit.py --check` verifies a patched image without touching it. The flash waits for the recovery test.

### 9.6.1 The patch code, stub by stub

The patch is four 3-7 byte hooks plus four stubs in the free area `0x5760-0x57E4` (118 bytes). The assembly source is the item list in `tools/emulator/adaptive_check.py`, assembled by `tools/emulator/asm8051.py`; `tools/host/patch_input_limit.py` embeds the same bytes. The state is three XRAM cells, all zero in the 4 December fingerprints and never written by the firmware:

| Cell | Meaning |
|---|---|
| `0x04F8` | T: seconds of adapter absence still to count down (armed to 3 on unplug) |
| `0x04F9` | W: seconds of the dropout window still to count down (armed to 90 on every dropout) |
| `0x04FA` | CAP: the high byte of InputCurrent, self-healing (`0x0C`-`0x13` accepted, anything else becomes `0x13`) |

**ARM, at `0x5760`** — the hook at `0xC413` (AC unplug handler) jumps here instead of executing its first instruction:

```asm
MOV DPTR,#0x04F8
MOV A,#3
MOVX @DPTR,A      ; T = 3: a real unplug lasts longer than this
MOV DPTR,#0x04AE  ; the instruction the hook replaced
LJMP 0xC416       ; back into the unplug handler
```

**TICK, at `0x5770`** — the hook at `0x0F7C` calls here once per second instead of the 1 Hz job list:

```asm
MOV DPTR,#0x04F8  ; T -= 1, only if nonzero
MOVX A,@DPTR
JZ t0
DEC A
MOVX @DPTR,A
t0: MOV DPTR,#0x04F9  ; W -= 1, only if nonzero
MOVX A,@DPTR
JZ w0
DEC A
MOVX @DPTR,A
w0: LCALL 0x0FC4  ; the original 1 Hz job list, untouched
RET
```

**PLUG, at `0x5784`** — the hook at `0xC409` (AC plug handler) jumps here. This is the whole decision:

```asm
MOV DPTR,#0x04F8
MOVX A,@DPTR
JZ real           ; T == 0: the absence was longer than 3 s = real unplug
MOV DPTR,#0x04F9
MOVX A,@DPTR       ; A = W
JZ armW            ; W == 0: first dropout, arm the window only
; second dropout inside the window: step the limit down 512 mA, floor 0x0C
MOV DPTR,#0x04FA
MOVX A,@DPTR        ; A = CAP
DEC A              ; A = CAP - 1
CJNE A,#0x0C,ne0C  ; also sets C = (A < 0x0C)
SJMP store         ; CAP - 1 == 0x0C: one step reaches the floor
ne0C: JC clamp     ; CAP - 1 < 0x0C: below the floor
DEC A              ; A = CAP - 2
store: MOV DPTR,#0x04FA
MOVX @DPTR,A
SJMP armW
clamp: MOV A,#0x0C
MOV DPTR,#0x04FA
MOVX @DPTR,A
armW: MOV DPTR,#0x04F9  ; every dropout re-arms the window
MOV A,#90
MOVX @DPTR,A
real: MOV DPTR,#0x04AE  ; the instruction the hook replaced
LJMP 0xC40C       ; back into the plug handler
```

**IIN, at `0x57C0`** — the hook at `0xBD4A` calls here from the charger write routine. The original seven bytes were `MOV A,#0x13; MOVX @DPTR,A; INC DPTR; MOV A,#0x80; MOVX @DPTR,A`: the two immediates of InputCurrent. The stub takes the high byte from CAP and range-checks it:

```asm
MOV DPTR,#0x04FA
MOVX A,@DPTR        ; A = CAP
CJNE A,#0x0C,+3     ; A != 0x0C, C = (A < 0x0C)
SJMP hi             ; A == 0x0C: valid, low-bound passed
JC heal            ; A < 0x0C: corrupted
hi: CJNE A,#0x14,+3  ; A != 0x14, C = (A < 0x14)
SJMP heal           ; A == 0x14: invalid
JC write            ; A < 0x14: valid
JNC heal            ; A > 0x14: invalid (C is 0 here)
write: MOV DPTR,#0x05C2  ; the XRAM staging of the InputCurrent write
MOVX @DPTR,A        ; high byte from CAP
INC DPTR
MOV A,#0x80
MOVX @DPTR,A        ; low byte stays 0x80 (0x1380 and 0x0C80 differ in one byte)
RET
heal: MOV A,#0x13    ; anything else, including 0 at boot, becomes 0x13
MOV DPTR,#0x04FA
MOVX @DPTR,A
SJMP write
```

The staging at `0x05C2/0x05C3` is the same one the original routine writes before the SMBus transfer ([9.2](#92-values-written-to-the-charger)). To rebuild and verify:

```fish
python3 tools/host/patch_input_limit.py firmware/patched/EC-V0.4.0-all-keys.bin my-adaptive.bin
python3 tools/host/patch_input_limit.py --check my-adaptive.bin
cd tools/emulator; and python3 adaptive_check.py   # 33 checks on the same design
```

| Remove the peak | To design | Removes the cause | It has to be found first (9.5) |

**Verified in the emulator (2026-12-04, `tools/emulator/charge_check.py`):** with the board state of 9.8 (battery requesting `0x0FD2`/`0x3264`, charging at +1904 mA, 50 %), the routine `0xBD38` writes `0x1380` before the byte change and `0x0C80` after it, with ChargeOption3 (`0x9A44`), ChargeCurrent (`0x0800`) and ChargeVoltage (`0x3264`) identical; without the adapter it still writes InputCurrent 0 and ChargeOption0 `0xE109` (charge inhibited). Two details came out of the test: the "battery data valid" flag is **bit 1 of XRAM `0x0340`** (checked at `0xBD89`), and `0xCE90` returns 1 — the `0x0800` cap — when **`0x00B0` is 1 and `0x00C2/0x00C3` are 0** (the wording in 9.2 maps this to "system on"; the routine is the negation of the `0xCE71` check).

The bytes were checked in the `all-keys` image and are identical in the original dump. Linux cannot write the charger directly (it is on the EC's SMBus), so a flash is needed. **Before flashing**, finish the recovery test on a spare chip ([TODO](../TODO.md#disaster-recovery-test-on-a-spare-chip-in-order)).

**Test without a patch:** lowering PL2 reduces the base load and so the total peak (`echo 30000000 | sudo tee /sys/class/powercap/intel-rapl:0/constraint_1_power_limit_uw`, undone at reboot). **Run on 4 December: the dropouts do not go away** ([9.4](#94-measurements-with-the-witrn-k2)); PL2 is not a workaround. Default values: PL1 28 W, PL2 64 W, PL4 65 W.

**Plan agreed on 2026-12-04:**

1. ~~Use the Ugreen 100 W for now and check it with `k2_log.py events --duration 240`~~. **Done, 4 December: no `ADP=0` line in 240 s** ([9.4](#94-measurements-with-the-witrn-k2)). The 100 W adapter is the workaround. The ~60 s peaks appear with it too, as bursts up to 4.49 A with Vmin 19.28 V: the peak is adapter-independent, only the voltage sag changes.
2. ~~Test PL2 at 30 W with the Ugreen 65 W.~~ **Done, 4 December: the dropouts stay (9.4).** The peak is not from the CPU power limit, which is what the input current patch addresses.
3. ~~Prepare the image with InputCurrent `0x0C80` (3200 mA, about 62 W: under the Ugreen 65 W's 77 W) and test it in the emulator.~~ **Superseded by the adaptive limit** (the table above), which keeps `0x1380` on a strong adapter. Built and emulator-tested on 4 December.
4. Flash only after the recovery test, then repeat the K2 measurements with all three adapters.
5. ~~Later: a limit that follows the USB-C PD contract, so that a 100 W adapter is not capped.~~ **Replaced by the adaptive limit**: no PD decoding needed, and barrel adapters are protected too.

## 9.7 Measurement tools

`tools/host/k2_log.py` reads the WITRN K2 (USB `0716:5060`, HID) together with ADP1, BAT0 and the CPU temperature.

- **K2 format**, found by comparing values: 64-byte reports starting with `FF 55`, about 100 per second. Voltage: little-endian float32 at offset 46. Current: float32 at offset 50, with a sign that depends on direction. The other fields are not decoded.
- **Access:** `/dev/hidrawN` belongs to root. For one session, `sudo chmod 666 /dev/hidrawN` is enough; repeat it after replugging.
- **Usage:**

```fish
python3 tools/host/k2_log.py events --duration 240          # peaks and dropouts, with ADP1 and BAT0
python3 tools/host/k2_log.py log --duration 120 --step 0:30 --step 4:30   # log every 0.25 s, stepped load
```

The load is made of `yes` processes. It stops by itself above the temperature given with `--max-temp` (97 °C by default).

`tools/host/ec_poll.py` reads EC memory (XRAM) through I2EC and logs every change, optionally with `k2_log.py events` in parallel on the same clock. Reads only, root for `/dev/port`, chip ID checked.

- **D2 side on this board: ports `0x4E/0x4F`**, found on 4 December: at `0x2E/0x2F` the chip ID reads `0xFFFF`. The D2ADR index value (`0x2E`) is unchanged. `ec_fan.py i2ec` now probes both and works on the board.
- **Battery data in XRAM:** Voltage `0x0506`, Current signed `0x0508` (big-endian), ChargingCurrent request `0x0516`, ChargingVoltage request `0x0518`. The EC polls the battery every ~5.14 s (SBS 08, 09, 0A, 0D, 0F, 10, 16, 14), so these values are up to 5 s old.
- **Usage:**

```fish
sudo python3 tools/host/ec_poll.py --duration 200                       # docs 9 address set, with K2
sudo python3 tools/host/ec_poll.py --addr 0x0390 0x0391 --no-k2         # any EC addresses
```

## 9.8 Hunting the 60 s peak (4 December, evening)

Battery 57-89 %, Ugreen 65 W, K2 inline, no artificial load. I2EC polling of EC XRAM at 200-1500 Hz, the K2 waveform at 100 Hz, package RAPL at ~5 kHz. **Nothing was written to the EC** (`/dev/port` reads only, chip ID checked).

**The EC is a spectator.** With the round measured at 15.0 s ([9.1](#91-hardware-and-firmware-involved)):

- The dropout does **not** coincide with a round: it happens between rounds, with no fixed phase to them.
- No value ever changes: InputCurrent `0x1380`, ChargeCurrent `0x0800`, ChargeVoltage `0x3264` (read-back `0x3260`), ChargeOption0 `0xE108`, ChargeOption3 `0x9A44`, IDCHG read-back `0x1800`, ProchotStatus always `0x0000`. The flashes of `0x0FD2`/`0x0F00` in the ChargeCurrent shadow during a round's read phase are the intermediate states of the `0xBD38` recalculation, not writes.
- The round counter counts smoothly up to the instant of the ACOK drop; then the SMBus task freezes for ~0.85 s, and the start-up table follows after the 1.3 s deglitch.
- The battery's requests never change (`0x0FD2`, `0x3264`); at the drops its current still reads +1.89 A (charging), with the 5.14 s poll caveat.

**The CPU is quiet too:** package RAPL stays at ~18 W (max 26 W in 100 ms bins) across all events, there is no dGPU, and PSYS reads a constant 0.4 W (not wired on this board).

**Two shapes at the input, from the 100 Hz waveform:**

| Shape | Duration | Input current | Voltage |
|---|---|---|---|
| Episode | ~250 ms | 2.0 → 2.6-3.4 A, growing oscillation of a few Hz | 19.5 → 19.26-19.36 V, then ACOK trips |
| Spike | 10-30 ms | up to 3.9-4.0 A | down to 19.13 V |

**Energy balance of an episode** (~+20-40 W at the input for 250 ms): it matches the battery briefly charging at about twice the current — the 44-45 W Pbat readings in 9.4 — but no charger register moves, and the EC's battery reading stays at +1.89 A. Unresolved.

**The period is not fixed.** At 57-64 % the drops came every 60.12-60.13 s; at 85 % the gaps became 34.4 and 25.7 s, then the events clustered (10.2, 1.5, 8.0, 3.7 s apart) and at ~86 % they stopped. They only happen while charging. This points at the charge path or at the battery itself, not at the EC's writes and not at the CPU.

**Candidates left:** the bq24780S charge loop disturbed by something state-of-charge dependent; a periodic action of the Simplo gauge on its FETs (current and requests unchanged); an input instability between adapter and input stage, triggered periodically.

**Next:** with the battery below 96 % and charging again, watch the EC ADC results (`0x0380-0x0395`, sampled by `0xD3DA`; `0x0381` and `0x0390` change at a few Hz) together with the K2 waveform during an episode, to see which rail moves; then a clamp or sense-resistor measurement of the real charge current.

### 9.8.1 The EC's own input-current meter (measured the same evening)

With the battery back at 47-49 % and the Ugreen 65 W reconnected, the events returned: three clean drops every 60.04 s, then a new "crazy phase" from t=192 s of one run, with the ACOK bouncing every 1-1.5 s for half a minute (the adapter in a limit cycle), then quiet again.

- **`0x0380/0x0381` is a 16-bit ADC value: the input current of the adapter**, measured by the EC and updated every **exactly 30 ms** (~33 Hz; `0x0390` is the same value shifted right by 2, `0x0382-0x038F` and `0x0391-0x0395` stay 0). The scale is about 75-78 counts per ampere: the baseline ripple of ±25 counts matches the ±0.3-0.6 A the K2 sees, and the crazy-phase excursions reach 255-310 counts (3.4-4 A). The value goes to 0 when the charger disconnects the adapter and ramps 109→212 (about 1.4→2.75 A) in ~0.4 s after the reconnect (charge soft-start). **The EC measures the peak; the firmware never reads it** (9.2).
- **The clean 10-20 ms spikes are shorter than the 30 ms ADC period**: the value stays 200-230 up to the sample before the drop, then 0. The EC cannot see what kills the adapter; the crazy-phase episodes (250 ms) are the only ones it can resolve.
- The shadows and read-backs still never change, and the battery current (5.14 s poll) still reads +1.89 A charging at the drops; after a drop the gauge briefly reports −0.21 A.

**Where this leaves the hunt:** the energy balance still says the extra input power goes to the battery (about twice the charge current for the duration of an episode) with the ChargeCurrent register unchanged at 2048 mA, which the charger should not do in regulation. The remaining explanations are the bq24780S charge loop disturbed by something state-of-charge dependent, or the Simplo gauge acting on its own FETs (a periodic open-circuit-voltage measurement that briefly opens the charge FET would fit the period, the state-of-charge dependence and the inrush shape). **The next step is hardware:** a DC clamp or an oscilloscope on the battery pack (charge current and pack voltage during one episode), which settles where the energy goes in one measurement.
