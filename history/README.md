# History

Archive of all the data used in the project, collected on 2026-11-05 before pruning what is no longer useful. **Not needed to flash:** for that there is [`firmware/`](../firmware/README.md). The files here are copies: the originals stayed where they were.

| Directory | Contents | Origin |
|---|---|---|
| `vendor/` | Extracted EC package and BIOS package, `.docx` tutorial. Zip, `.rar`, `ifu.efi` and `Fpt.efi` stay local: they are proprietary tools ([`usb-tools/`](../usb-tools/README.md)). File names in Chinese are the vendor's originals, kept unchanged; English translation in [`vendor/X210AI0724BIOS/TRANSLATION.md`](vendor/X210AI0724BIOS/TRANSLATION.md) | `~/Desktop/EC mod marco/`, `~/Downloads/` |
| `datasheet/` | `IT5570_A_V0.3.1_U.pdf`, local only: the pages used are in [`refs/datasheet/`](../refs/datasheet/README.md) | personal archive |
| `report/` | `report-early-analysis.md` (Fn handling in the old `V0.3.2` build) and `report-T48-programming.md` (how to program the EC), the first analyses. Partly superseded by `docs/` | personal archive |
| `diagnostics-20261017/` | `x210ai-diag.sh` script and results of 17 October: ACPI, DMI, EC RAM, BIOS dump with `flashrom`, `evtest`, devices | `~/Desktop/EC mod marco/` |
| `session-20261104/script/` | 40 analysis and test scripts, recovered from the session notes | Notes of 2026-11-04 |
| `session-20261104/evtest/` | `evtest` output with ISO and JIS keyboards on the `all-keys` firmware | Saved during the session |
| `fan-test-20261107/` | Tests on the board on 7 November: scripts, CSV logs and copies of the EC space. See [8.2](../docs/8-fan-firmware.md#82-reading-problems) | Session of 2026-11-07 |
| `references/x201-adapter/` | Schematic, pinout, matrix tables, keymap and hwdb of the X6x/X20x adapter | [bulat-chu](https://github.com/bulat-chu/Thinkpad-X6x-X20x-keyboard-USB-Adapter) |
| `references/thinkpad-ec/` | `table_matrix.txt` of the X220 | [thinkpad-ec](https://github.com/hamishcoleman/thinkpad-ec) |
| `references/linux/` | `atkbd.c`, `input-event-codes.h` | [Linux](https://github.com/torvalds/linux) |
| `references/t61/` | Teensy 4.0 sketch for the T61 and `keylist.txt` | [USB_Laptop_Keyboard_Controller](https://github.com/thedalles77/USB_Laptop_Keyboard_Controller) |

## Notes on the data

- **Translation (2026-11-30):** everything written in Italian was translated into English: the reports, this README, the diagnostics script and its two summaries, the fan-test scripts and CSV headers/phase names, and the comments and output strings of the session scripts. Numbers and measured values are unchanged, and `SHA256SUMS` was regenerated. `upd*.py` and `mrg.py` in `session-20261104/script/` edited the Italian docs of the time: their strings are now English, so they no longer match any file. The vendor's Chinese files are unchanged, with a translation in `vendor/X210AI0724BIOS/TRANSLATION.md`.
- **Boot Guard:** `diagnostics-20261017/summary.txt` reports `MSR 0x13A = 0x30000006f`, with verified boot active: the BIOS region must not be modified. The script says the interpretation is tentative, to be checked on the image. The coreboot port confirms Boot Guard active from the factory and explains how to disable it ([part 7](../docs/7-coreboot.md)).
- **BIOS dump of 17 October:** `full_dump.bin` is 32 MiB and differs from `dumps/bios/` by 192721 bytes, in five areas between `0x3A9004` and `0x125FC7F`: runtime data in ME and BIOS (see `TODO.md`, Done). `bios_region.bin` is not a full copy: it differs much more and contains about 20 MB of zeros.
- **Machine data:** in `dmi.txt` serials and UUID are the vendor's generic values. `full_dump.bin` and `bios_region.bin` contain NVRAM, boot entries and the ME region: they stay local only and are not in the repo.
- **Scripts:** they are work-in-progress tests, some use temporary paths and the old folder layout. The valid ones are in `tools/`.

## What is not here

| Data | Reason |
|---|---|
| `x210ai-diag-20261017-160631.tar.gz` | Same files as the directory: only `summary.txt` differs, saved as `summary-archive.txt` |
| Copies of `EC0416.BIN` on the Desktop | Identical to `firmware/vendor/EC0416.BIN` |
| `ifu.efi`, `fe.nsh` and `MTLH-NB06_E03-250322.BIN` in the personal archive | Identical to those in `vendor/MTLH-NB06-ec-250322/` |
| `IT5571E-128.pdf` | Not found on this PC, only its hash remains in `refs/DATASHEETS.md` |
| RP2040 project `ite_pp_isp` | Never downloaded here: only cited in [6.3](../docs/6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector) |
| UEFI Shell screenshots | Photos of the screen, not recovered |
| Full session notes | Personal notes: kept local only |
