# X210AI — ITE IT5571 EC

Reverse engineering of the EC (embedded controller) firmware of the **51NB X210AI** board: keyboard patches, fan, reading, writing and recovery of EC and BIOS, coreboot port.

The chip is an **ITE IT5571 rev. 2**: **8051** core, 128 KiB embedded eFlash, leaded **LQFP-128** package (14×14 mm, 0.4 mm pitch).

- **To modify your own X210AI EC, start from [`GUIDE.md`](GUIDE.md):** three paths, with ready-made images, with the script, or by editing the bytes by hand.
- **To flash, see [`firmware/README.md`](firmware/README.md):** every version, the instructions and how to confirm the result.
- **For disaster recovery, start from [`RECOVERY.md`](RECOVERY.md):** the spare chip to buy is the **`IT5571E-128/CX`** in **LQFP-128** (JLCPCB/LCSC **C24833823**), not the VFBGA `IT5571VG-128`.

## Parts of the project

| Part | Contents | Status |
|---|---|---|
| 1. [Dump and firmware analysis](docs/1-firmware-dump.md) | Files and hashes, architecture, CRC, keyboard, comparison between builds | EC decoded for keyboard and fan. BIOS dumps compared with the coreboot port, not analysed in depth |
| 2. [Software changes](docs/2-software-flashing.md) | Patches, reading and writing with `ifu` and `Fpt`, risks | **`EC-V0.4.0-all-keys.bin` is on the board**, keys and combinations confirmed. Four successful flashes, dump hash not recorded. The cause of the reported bricks was found in `ifu`'s code, not reproduced |
| 3. [Fan curve](docs/3-fan-curve.md) | EC curve, modes, ramp, assessment | Decoded and tested in the emulator. **No measurement on the fan.** Hysteresis inactive and high duty even under light load |
| 4. [Fan control from ACPI](docs/4-fan-acpi.md) | What the ACPI does, writing the EC space, possible routes | The factory ACPI controls nothing. **The curve is writable from the OS**, according to the code: never tried on the board |
| 5. [Hardware study](docs/5-hardware.md) | EC, `EC_SPI1`, keyboard connector, BIOS chip, fan | From photos, datasheets and firmware. `EC_SPI1`: 4 of 10 contacts are FSPI |
| 6. [Hardware changes and recovery](docs/6-hardware-and-recovery.md) | Missing measurements, ISP with RP2040, programmers, recovery, spare chip | Nothing tried on the board. Recovery is described, never performed. **Next step:** spare chip programmed on the bench ([`RECOVERY.md`](RECOVERY.md)) |
| 7. [Coreboot](docs/7-coreboot.md) | Third-party port, checks against the board, order of operations | Not accepted upstream. Manufacturing mode confirmed, Boot Guard active. Image built, never written: everything is in [x210ai-coreboot](https://github.com/PCBonk/x210ai-coreboot) |
| 8. [Fans: firmware analysis](docs/8-fan-firmware.md) | Read chain, reading and settings problems, proposed fixes | Temperature errors ignored, RPM never read, hysteresis inactive. Fixes tested only in the emulator, no image generated |
| 9. [Charging and 65 W adapters](docs/9-charging.md) | bq24780S charger, values the EC writes, measurements with a WITRN K2, fixes | **Reproduced:** input limit fixed at 4992 mA and a peak every 60 s. With a weak 65 W adapter the charger drops the adapter for about 1 s. **Adaptive input limit, graduated, built and emulator-tested** ([9.6](docs/9-charging.md#96-possible-fixes)), not flashed. Root cause of the peak still open ([9.8](docs/9-charging.md#98-hunting-the-60-s-peak-4-december-evening)) |

**Done on the X210AI:** `ifu.efi` read and four flashes, the last one with `all-keys`. `Fpt.efi` has only been disassembled.

## Next steps

1. **Disaster recovery test:** the blank **IT5571E-128** (LQFP-128) has been ordered and is awaited; an RP2040 and an RP2350 board are on hand for ISP. Program the chip with a dedicated programmer, off the board, with the board's own dump. It must be done before writing any more changes to the EC ([`RECOVERY.md`](RECOVERY.md), [TODO](TODO.md#disaster-recovery-test-on-a-spare-chip-in-order)).
2. Charging on 65 W adapters ([part 9](docs/9-charging.md)): the adaptive input limit is built and emulator-tested ([9.6](docs/9-charging.md#96-possible-fixes)), to flash after the recovery test; the root cause of the 60 s peak is still to be found, next step is a hardware measurement on the battery pack ([9.8](docs/9-charging.md#98-hunting-the-60-s-peak-4-december-evening)). Meanwhile use the Ugreen 100 W adapter.
3. Record the hash of the `all-keys` dump ([confirmation](firmware/README.md#confirmation)).
4. Read the EC space with `ec_sys`, at idle and under load: it writes nothing and closes the 100 °C case ([4.4](docs/4-fan-acpi.md#44-read-only-test)).
5. Try writing one point of the curve ([4.5](docs/4-fan-acpi.md#45-write-test)).
6. Measurements on the board, most useful first ([6.1](docs/6-hardware-and-recovery.md#61-missing-measurements)): first the 15 signals to the keyboard connector, then the RP2040 wiring with `isp id` and `isp read`. No writes before that ([6.3](docs/6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)).
7. Fan checks, after the recovery test: PWM, tachometer and voltages on the connector with the multimeter ([TODO](TODO.md#hardware-session-fan-in-order), [5.5](docs/5-hardware.md#55-fan)).
8. For coreboot: follow the guide in [x210ai-coreboot](https://github.com/PCBonk/x210ai-coreboot) ([part 7](docs/7-coreboot.md)).

Full list in [`TODO.md`](TODO.md).

## Repository layout

| Path | Contents |
|---|---|
| [`GUIDE.md`](GUIDE.md) | Guide for third parties: modifying your own EC with ready-made images, the script or by hand |
| [`RECOVERY.md`](RECOVERY.md) | Disaster recovery: which spare EC chip to buy and how to prepare it |
| [`TODO.md`](TODO.md) | Open tasks, done list and safety rules |
| [`docs/`](docs/) | The nine parts |
| [`firmware/`](firmware/README.md) | Vendor version, patched images, versions not to use, hashes, draft SSDT |
| [`dumps/`](dumps/README.md) | EC and BIOS reads from the board, with hashes |
| `tools/` | `patch_keyboard.py` and `patch_input_limit.py`, the `i8051.py` disassembler, the [emulator](tools/emulator/README.md), the OS-side `host/ec_fan.py`, `host/ec_poll.py` and `host/k2_log.py` |
| [`usb-tools/`](usb-tools/README.md) | UEFI Shell and `fe.nsh`. `ifu.efi` and `Fpt.efi` are proprietary and not included: the README says where to find them |
| `refs/` | Images, photos and datasheet notes ([`DATASHEETS.md`](refs/DATASHEETS.md)) |
| [`history/`](history/README.md) | Archive of all the data used in the project: raw diagnostics, vendor package, early reports, work scripts. Not needed to flash |

## Tools and conventions

- `python3 tools/patch_keyboard.py <V0.4.0 dump> <directory>`: generates the images. With `--check <file>` it checks size, reset, signature and CRC, not whether the code is correct.
- `python3 tools/emulator/run_tests.py`: runs the real firmware code on all the patched images. `tools/emulator/selftest.py` tests the emulator's instructions. No external dependencies.
- `python3 tools/emulator/fan_check.py`: runs the real fan code and checks modes, ramp, hysteresis and writes from the EC space.
- `python3 tools/emulator/fan_fix.py`: tests the fan fixes in memory, without writing files.
- `python3 tools/emulator/tach_read.py`: tests the tachometer read alone, in memory, without writing files.
- `python3 tools/emulator/host_ctl.py`: tests the patch for fan control from the OS, in memory.
- `tools/host/ec_fan.py`: fan status from the OS, logging for measurements, I2EC read of the tachometer ([4.8](docs/4-fan-acpi.md#48-os-side-tool)).
- `tools/host/k2_log.py`: charging measurements with the WITRN K2 USB-C meter, together with ADP1 and BAT0: peaks, dropouts, stepped load ([9.7](docs/9-charging.md#97-measurement-tools)).
- `tools/host/ec_poll.py`: read-only I2EC polling of the EC's XRAM, with the K2 on the same clock ([9.7](docs/9-charging.md#97-measurement-tools)).
- `python3 tools/host/patch_input_limit.py <all-keys image> <output>`: adds the adaptive input limit ([9.6](docs/9-charging.md#96-possible-fixes)); `--check` verifies a patched image. Byte list in `firmware/edits/`. Designed and tested with `tools/emulator/adaptive_check.py` (the fixed `0x0C80` variant with `charge_check.py`).
- `firmware/acpi/x210ai-fan.asl`: draft SSDT with an ACPI 4.0 fan and the real temperature ([4.7](docs/4-fan-acpi.md#47-ssdt-acpi-40-fan)).
- `python3 tools/emulator/fan_sim.py`: runs the fan task with a model of the hardware (driver, fan, tachometer, temperature) and compares the hypotheses. How the emulator works: [`tools/emulator/README.md`](tools/emulator/README.md).
- `python3 tools/i8051.py <bin> 0 <start_hex> <end_hex>`: minimal 8051 disassembler, no dependencies. `tools/output/strings.txt` and `tools/output/key-regions.asm` are generated artefacts.
- Commits are grouped by session. `inputs/` stays local and is not in the repo. Hashes and datasheet sections are in `refs/DATASHEETS.md`.

## License

The scripts, tools and documentation in this repo are distributed under the [GPL-2.0](LICENSE) license.

These remain the property of their respective authors, under their own terms:

- the vendor EC firmware (`firmware/vendor/`, `history/vendor/`) and the dumps read from the board (`dumps/ec/`); the patched images in `firmware/patched/` are derived from them;
- the ITE datasheet pages in `refs/datasheet/` and `refs/img/it5571-pinout-lqfp128.png`, reproduced only as a reference;
- the files in `history/references/`, with links to their source projects in [`history/README.md`](history/README.md);
- the UEFI Shell in `usb-tools/EFI/` (EDK2, BSD license).
