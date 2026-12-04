# Part 4: Fan control from ACPI

**In short:** the factory ACPI does not control the fan: its objects are leftovers from an Intel reference design and never reach the EC. But the EC write command accepts any offset, including the curve ones, so the OS can change the curve or drive the fan by hand.

**Status:** deduced from the code and tested in the emulator ([3.3](3-fan-curve.md#33-verified-behaviour)). **No write has been done on the board.** Firmware defects and fixes are in [part 8](8-fan-firmware.md).

## 4.1 What the factory ACPI provides

Tables from `history/diagnostics-20261017/acpi.dat`, live state read on the board on 2026-11-07, kernel 7.3.1.

| Object | Where | What it really does | On the board |
|---|---|---|---|
| `\_TZ.FAN0-FAN4` (`PNP0C0B`) | SSDT `Ther_Rvp` | `_ON` and `_OFF` store a flag and call `UPFS`, which only acts if `H_EC.DUMY` exists. **`DUMY` exists in no table**: nothing reaches the EC | Linux sees 5 fans (`cooling_device0-4`), all with state 0 |
| `\_TZ.TZ00._TMP` | SSDT `Ther_Rvp` | Calls `MXTP`, which without `DUMY` returns the constant `0x0BC2`, i.e. **27.85 °C** | `acpitz` shows 27.8 °C with the CPU at 58 °C |
| `_AC0-_AC4`, `_CRT` | SSDT `Ther_Rvp` | Thresholds at 40, 45, 50, 55, 110 °C, critical at 115 °C | Never reached: the temperature is fixed |
| `\_SB.IETM.TFN1` (DPTF) | SSDT `DptfTabl` | `_STA` depends on `FND1`. `_FSL` calls `FNSL`, `_FST` calls `GFNS`: **neither exists** | `INTC1063:00`, `status=0`: the device is off |
| `\_SB.IETM.TMP1-8` | SSDT `DptfTabl` | DPTF sensors | The zones read 50, i.e. 0.05 °C |
| `ECF2` | DSDT | `EmbeddedControl` region of `0xFF` bytes. The fields stop at `BTP1` (`0x93`) and do not name `0x40-0x73`. `FANM` exists only as a variable name | The region covers the fan offsets, but nobody uses them |
| BIOS code (DXE/SMM) | Not analysed | It may write something to the EC space at boot; this cannot be ruled out | The values in RAM are identical to the firmware constants |
| Coreboot | `ec.asl` | Does not name these offsets, so the curve stays the EC's own | Not tested |

The name `Ther_Rvp` points to a table from the Intel reference platform, left in the BIOS.

**Consequence to keep in mind:** `acpitz` does not see the temperature, so `_CRT` will never shut the machine down. Overheating protection is left to the CPU, which throttles on its own, and to the `coretemp` and `x86_pkg_temp` sensors.

## 4.2 The EC write command

The ACPI command `0x81` on `0x66` takes this path:

| Step | Where | What it does |
|---|---|---|
| Command | Table `0x0A0F` → `0x08FE` | Recognises `0x81` and moves to the "address" state |
| Address and data | `0x094C` | The first byte goes to iRAM `0x38`, the second arrives as data |
| Write | `0x2B66` → `0xD90E` | Writes the data to `0x0400 + offset`, **without any check** |

`0xD90E` has no filters or lists: all 256 bytes are writable. After the write it only looks at two offsets:

- `0x10`, the DSDT `APTS` field: if the high nibble of the data is 0, it clears bit 4 of `0x1608` and bit 6 of `0x0411`.
- `0x11`: jumps to `0xB2CF`, not analysed.

The `0x80` read (`0xD8FB`) is just as unrestricted. In the emulator, writes to `0x40`, `0x4E`, `0x6D` and `0xFB` all land in RAM.

**Lifetime.** The only routine that writes the table is `0xB841`, and it only runs at EC start ([3.1](3-fan-curve.md#31-the-path-through-the-firmware)). So written values should survive reboot, suspend and power-off as long as the EC stays powered, and go back to factory only after removing charger and battery, or after a flash. Deduced from the code, not tested.

**Builds.** All of this applies to `V0.4.0` and to the patched images, in which these routines are identical. On `EC0416` the addresses change and it has not been checked.

## 4.3 Possible routes

| Route | How | Lifetime | Status |
|---|---|---|---|
| **Write from the OS** | `ec_sys write_support=1`, from a script or service | Until the next EC reset | Possible: the module is there and lockdown is off. With Secure Boot and lockdown the kernel may block it |
| **Extra SSDT** | Table loaded from initrd (`CONFIG_ACPI_TABLE_UPGRADE=y`) or `configfs` (`=m`), with a `Field` on `ECF2` and an ACPI 4.0 fan: `_FIF`, `_FPS`, `_FSL`, `_FST` | Every boot | Draft in [4.7](#47-ssdt-acpi-40-fan), never loaded. It would give Linux a real fan, with the `acpi-fan` driver. RPM and safe control need the EC patch in [8.8](8-fan-firmware.md#88-host-control-patch) |
| **Coreboot** | The same methods in `ec.asl`, plus a real `_TMP` | Every boot | To do after coreboot's first boot ([part 7](7-coreboot.md)) |
| **EC firmware patch** | Change the constants in `0xB841-0xB98E` (`MOV A,#xx` instructions), fix the hysteresis, recompute the CRC ([1.3](1-firmware-dump.md#13-signatures-and-checksum)) | Permanent, effective immediately and with any OS | Same path as the keyboard patches, with the same risks ([2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks)) |
| **Original BIOS** | Add the writes | — | No: Boot Guard is active ([7.1](7-coreboot.md#71-checks-against-our-board)) |

`TFN1` is not a convenient alternative: adding `FNSL` and `GFNS` with an SSDT is not enough, because `_STA` depends on `FND1`, which currently turns the device off.

**Recommended path:** test and measure by writing from the OS, then move the chosen curve into the EC firmware. That way the curve stays in the EC, with no OS service, and keeps working if the OS hangs. For manual fan control you need the SSDT or a service, with the risks in [4.6](#46-risks).

## 4.4 Read-only test

Writes nothing: without `write_support` the file is read-only, and the 17 October diagnostics already did the same.

```fish
sudo modprobe ec_sys
sudo xxd -s 0x40 -l 0x34 /sys/kernel/debug/ec/ec0/io
grep . /sys/class/hwmon/hwmon*/name /sys/class/hwmon/hwmon*/temp1_input
sudo modprobe -r ec_sys
```

| Offset | What to look at |
|---|---|
| `0x40-0x41` | Mode: must be `10` |
| `0x42` | Temperature used by the curve. Compare it with `coretemp` |
| `0x44`, `0x46` | Target and current duty |
| `0x4E-0x6D` | Factory table, if the BIOS has not touched it |
| `0x70` | Temperature read by the EC |

Repeat at idle and under a sustained load. This alone is enough to close the 100 °C case ([3.2](3-fan-curve.md#32-layout-in-the-ec-space)) and to see where the curve operates.

## 4.5 Write test

Only after the read-only test, sitting at the machine and watching `coretemp`. The kernel parameter warns: `Dangerous, reboot and removal of battery may be needed`.

1. Note the current values of the offsets you want to change.
2. Load the module with writes enabled:

   ```fish
   sudo modprobe -r ec_sys
   sudo modprobe ec_sys write_support=1
   ```

3. Change a single table point, slightly. For example the 55 °C duty on both channels, offsets `0x5C` and `0x5D`, from 80 to 70:

   ```fish
   printf '\x46\x46' | sudo dd of=/sys/kernel/debug/ec/ec0/io bs=1 seek=92 conv=notrunc
   ```

4. Read back and check that the target at `0x44` follows, if the temperature is in that band.
5. Put the original value back and read again.
6. Only then, if needed, try the ramp divider or manual mode.

**If you need the minimum start duty** ([3.5](3-fan-curve.md#35-what-to-measure)), manual mode `0x90` is the most direct way: write the target first, then the mode. To leave it, write `0x10` to `0x40` and `0x41`.

**Limits of the test:** only offsets `0x4C-0x6D`, plus `0x40-0x41` and `0x44-0x45` for manual mode. No `0x10`, `0x11` or `0xFB`. In `dd`, `seek` is decimal.

## 4.6 Risks

| Risk | Detail | How to avoid it |
|---|---|---|
| **Manual mode and OS hang** | In mode `0x90` nobody recomputes the target: if the OS hangs, the duty stays where it is | Prefer changing the table: the curve stays in the EC |
| **Manual mode and suspend** | On power-off or suspend `0xB98F` clears the target, and on resume in manual mode it stays 0: **fan stopped**. Tested in the emulator | Go back to `0x10` before suspending, or rewrite the target on resume |
| **Mode bits 4-6 at 0** | The fan goes to full speed. Harmless but noisy | Always write a mode with bit 4 set |
| **Wrong table** | The search starts from the top and stops at the first threshold exceeded: the firmware does not check the order | Increasing thresholds and a final duty of 152 |
| **Wrong offset** | All 256 bytes are writable. `0xFB` can stop the fan, other fields touch the battery | Limits in [4.5](#45-write-test) |
| **Temperature from the host** | With source `0x72`, if the OS stops writing, the temperature stays where it was | Do not use it without a specific reason |
| **No feedback** | Without a tachometer, the EC does not know whether the fan is spinning ([3.4](3-fan-curve.md#34-assessment)) | Check by ear and with `coretemp` |

## 4.7 SSDT: ACPI 4.0 fan

`firmware/acpi/x210ai-fan.asl` is a **draft never loaded** on the board. It compiles with `iasl` 20251212 with no errors or warnings, checked against the DSDT of 17 October.

| Object | What it does |
|---|---|
| `\_SB.PC00.LPCB.H_EC.XFRG` | Second `EmbeddedControl` region on offsets `0x40-0xCF`, with only the fields needed: duty `0x46`, temperature `0x70`, tachometer `0x74`, request `0xC9`, timer `0xCA` |
| `\_SB.XFAN` | ACPI 4.0 fan (`PNP0C0B`, `_UID` 0x10): `_FIF` in 1 % steps, `_FPS` with RPM estimated from the model, `_FSL` writes the request with timer 255, `_FST` returns duty and RPM |
| `XAUT` | Non-standard method: hands the fan back to the curve |
| `\_TZ.XTZ0` | Thermal zone with the real temperature from `0x70`, read every 5 s. **No thresholds**: without fix L3 a PECI error reads as 110 °C, and a `_CRT` would shut the machine down |

**Without the EC patch** `_FSL` writes two unused bytes and changes nothing, `_FST` reports 0 RPM, and `XTZ0` already works. So the table can be tried before the flash: `_FSL` must make the values appear in `0xC9-0xCA` (4.8, `status`).

**Loading.** The board's kernel has `CONFIG_ACPI_TABLE_UPGRADE=y`, and mkinitcpio has the `acpi_override` hook:

```fish
iasl firmware/acpi/x210ai-fan.asl
sudo install -Dm644 firmware/acpi/x210ai-fan.aml /etc/initcpio/acpi_override/x210ai-fan.aml
# add acpi_override to HOOKS in /etc/mkinitcpio.conf, then
sudo mkinitcpio -P
```

To go back: remove the file and the hook, regenerate the initramfs. After the reboot:

```fish
sudo dmesg | grep -i -E 'ACPI.*(override|upgrade|X210AI)'
grep . /sys/bus/acpi/devices/PNP0C0B:*/path
ls /sys/class/thermal/ ; grep . /sys/class/thermal/thermal_zone*/type
```

Linux should see a sixth fan, with `cur_state` from 0 to 100 in its `cooling_device`. RPM shows up in the device attributes and, on recent kernels, in hwmon too: to be checked on kernel 7.3.

**Good to know:**
- `\_TZ.FAN0-FAN4` remain: an SSDT cannot remove them.
- `_FPS` contains made-up RPM values: replace them with measured ones (3.5).
- The `acpi-fan` driver cannot hand the fan back to the curve. That takes `XAUT` (with `acpi_call`), `ec_fan.py auto` or a suspend.

## 4.8 OS-side tool

`tools/host/ec_fan.py` reads and, if asked, writes from the OS. Needs root.

| Command | What it does | Writes |
|---|---|---|
| `status` | Mode, temperatures, target, duty, curve, tachometer, host request. With `--ec-file` decodes a saved dump | No |
| `log --out file.csv` | The same values plus `coretemp`, one row per second: this is the measurement of 4.4 and 3.5 | No |
| `i2ec` | Reads the tachometer registers `0x181E-0x1821`, `TSWCTLR`, `ZINTSCR` and `GPCRD6` through I2EC. **First it checks that the chip ID is `0x5570` or `0x5571`** (probing `0x4E/0x4F` first, then `0x2E/0x2F`: on this board the D2 side answers at `0x4E`, see [docs 9.8](9-charging.md#98-hunting-the-60-s-peak-4-december-evening)), and stops otherwise | Only the Super I/O index registers |
| `request 40 --timer 10`, `--forever` | Writes request and timer. Only has an effect with patch 8.8 | `0xC9`, `0xCA` |
| `auto` | Clears the timer | `0xCA` |

`status` and `log` need `modprobe ec_sys`, writes need `ec_sys write_support=1`. `status` has been tested on the 17 October dump. `i2ec` was run for the first time on 4 December 2026 (see [docs 9.8](9-charging.md#98-hunting-the-60-s-peak-4-december-evening)): the ID reads `0x5571` at `0x4E` and the tachometer registers return small counts without the patch, as expected. `request` and `auto` have never been run.

**`i2ec` is the tachometer test without a patch.**
- A count that follows the duty proves that the tachometer reaches EC 47.
- A fixed value or `FF` proves nothing: the datasheet says reading through I2EC is not guaranteed.
- The protocol is the datasheet's (6.3.2.9, Figure 7-41), with the same ID check that System76's `ectool` does.
