# Part 1: Dump and firmware analysis

What is in the EC firmware and in the dumps: files, architecture, signatures, keyboard and differences between builds. The BIOS has been read but not analysed yet ([1.1](#11-files-and-hashes)). The fan has its own part ([part 3](3-fan-curve.md)).

## 1.1 Files and hashes

| File | SHA256 | Notes |
|---|---|---|
| `dumps/ec/EC-V0.4.0-20250723-read1.bin`, `-read2.bin` | `9b8334bd5d5986ce97dfc5d8503fa643a97d8abb6c6166ce181c0525ec722311` | **The board's original firmware**, read on 2026-11-04. 131072 B, build `V0.4.0` 2025-07-23 18:11:04. Two identical reads. Base for every patch and the file to go back to |
| `firmware/patched/EC-V0.4.0-all-keys.bin` | `d96e1b3e6a4f0fd1a3ea288b234afae3ad41dcb460b40419300df3ea40005894` | ISO, JIS, Fn↔LCtrl swap, Back, Forward, ThinkVantage, Fn pull-up and Fn release fix (98 bytes + CRC). **Installed on the board**, ISO and JIS keys and Fn release confirmed |
| `firmware/patched/EC-V0.4.0-iso-jis.bin` | `7ee70df0894832da7ed47dab8e2fda7674ea505c643ffb4b75d113f491471a74` | `V0.4.0` with ISO and JIS keys (7 bytes + CRC). ISO confirmed, JIS confirmed on `all-keys` with the same cells. Fallback file |
| `firmware/patched/EC-V0.4.0-fn-ctrl-swap.bin` | `e1f1386daef06d7b51c5d65d8c1fc4764be7b33173d82a192db95b68f15be07f` | `V0.4.0` with Fn↔LCtrl swap (3 bytes + CRC), never tried |
| `firmware/patched/EC-V0.4.0-iso-jis-fn-ctrl-swap.bin` | `a3f1ff4e1bdd374692f2854a7a8be4a48375938c5959f3e4643539e88675d57f` | ISO/JIS and swap (10 bytes + CRC). ISO and swap confirmed, JIS confirmed on `all-keys` with the same cells. Fallback file |
| `firmware/vendor/EC0416.BIN` | `acaf8fed4b797f39d983849b916baaf61352832b337950fa9fb3225994cb6dca` | Installed on 2026-11-05 and then replaced; older than the original `V0.4.0`. 131072 B, build `V0.3.2` 2025-04-15 18:20:35, md5 `7392fa5138c906ac17c7049fa69514e7` |
| `firmware/obsolete/EC0416_ctrl-caps-swap.BIN` | `21f63a733dd5ee8b338ffefcda093ffec8d38c38138bc97c1e82a65a20acd406` | Demo patch L-Ctrl↔CapsLock (2 bytes). **CRC not updated, do not flash** |
| `firmware/obsolete/EC0416_fn-ctrl-swap.BIN` | `970431688f10aa160973d3f276c453e5cc86427a28a01ee34ef43ea17dfabee8` | **Wrong, do not use:** it changes Alt+SysRq, not Fn, and has the old CRC ([1.3](#13-signatures-and-checksum), [2.1](2-software-flashing.md#21-keyboard-patch)) |
| `inputs/ec/MTLH-NB06-ec-250322/MTLH-NB06_E03-250322.BIN` | `151edd7a59cad1eb4a3d7b0827ee0937f73f0645a3cbf8d532f5e6bc0de5bbde` | Old EC, build 2025-03-22, md5 `4bbc1e54aad8cac51a3e0a5e5274ed28` |
| `inputs/ec/X210AI-EC-updated-on-03-22.zip` | `b850c8941df6eecbea035aefe481eb1c50fe8d5da4ea9b333717fc7a7230bc4e` | Original archive of `MTLH-NB06-ec-250322/`. Not in the repo: it contains `ifu.efi` |
| `inputs/bios/X210AI0724BIOS.rar` | `a1090b7986e6e3cb2485333f73fd5f8d62822f64bedfe7cad5733e88ddd94663` | Tools only, extracted to `inputs/bios/extracted/`. **No BIOS image**. Not in the repo: it contains `Fpt.efi` |
| `inputs/datasheets/IT5571E-128.pdf` | `a4e4afae8a157b7424401cf65c9dbecddce937b8b88a3dc1474124439bfc5753` | Short datasheet, 29 pages |
| `inputs/datasheets/IT5570_A_V0.3.1_U.pdf` | `01666ebe44ece4a436b5ffaad40c9570c17f0b3480862caf224953585c59102f` | IT5570 V0.3.1, a close relative of the IT5571 |

Datasheet sections used: `refs/DATASHEETS.md`.

The `inputs/` paths are kept as a reference for the hashes: almost all of those files are now in `history/`.

**BIOS image.** `fb.nsh` calls `MTLH-NB06_B0.2.bin`, which is not in the package. `dumps/bios/` holds two reads: 32 MiB, identical (SHA256 `dd6e311622b8c61fe8c51de8fef8f3ff28b625dffc5097836f12f5cd5b884669`), with a flash descriptor at `0x10` and `_FVH` volumes. They are kept locally only, not in the repo, because they contain machine-specific data, and they have not been analysed in depth.

| Package file | Role | Notes |
|---|---|---|
| `inputs/bios/extracted/uefi-shell/EFI/BOOT/BOOTX64.efi`, `BOOTIA32.efi` | UEFI Shell, 2013 build | Writes nothing: it is the environment the tools run from, copied to the root of the USB stick |
| `inputs/ec/MTLH-NB06-ec-250322/ifu.efi` | ITE Flash Utility 2.3.1a, DEBUG build | Reads and writes the EC. Only in the EC package. Proprietary, not in the repo ([where to find it](../usb-tools/README.md)) |
| `inputs/bios/extracted/Fpt.efi` + `fb.nsh` | Intel Flash Programming Tool | Reads and writes the BIOS SPI chip. Proprietary, not in the repo ([where to find it](../usb-tools/README.md)) |
| `inputs/bios/extracted/fparts.txt` | List of 204 SPI flash chips | The entries are not validated, as the file itself says |
| `.docx` tutorial in the BIOS package | Generic guide with examples from another model (R51) | Says nothing about backups, power, errors or recovery |

## 1.2 Architecture and memory map

- **8051** CPU; reset vector `0x0000` → `LJMP 0x0070` (init: SP=0xC0, FPCFG `0x1001=0x3F`, copies tables to XRAM, main at `0x0400`). Standard vectors `0x03/0x0B/0x13/0x1B/0x23/0x2B`; ITE extended interrupts: stubs `LJMP 0x28xx` → dispatcher `0x2800`; trampolines `0x2B6B-0x2BE0` (`MOV DPTR,#handler; AJMP 0x2800`).
- **4 banks × 32 KiB**, switchable window `0x8000-0xFFFF` (Bank base xdata `0x1300h`; FLHCTRL2R `0x1032` written at `0x251E`). Bank0 `0x0000-0x54D4` (fixed) + text signature at `0x7F80`; bank1 `0x8000-0xF8A4`; bank2 `0x10000-0x15515`; bank3 `0x18000-0x18132` (bank-switch stubs); the rest is `0xFF`.
- Register bases (datasheet, section 3.2): SMFI `0x1000h` (FLHCTRL1R `0x1031`, ECINDAR `0x103B-0x103F`, protect P0BA `0x104F+`), INTC `0x1100h`, EC2I `0x1200h`, **Bank `0x1300h`**, Common `0x1400h`, PMC `0x1500h`, GPIO `0x1600h`, PS/2 `0x1700h`, WUC `0x1B00h`, KBS `0x1D00h`, BRAM `0x2200h`.
- Host KBC = xdata `0x004B/0x004C` (ports `0x64/0x60`); PD/UCSI in bank0 `0x3400-0x4300` (USB-C PD, external Analogix controller).

## 1.3 Signatures and checksum

- **No cryptographic signature found**: no SHA/RSA/MD5 constants, the block at `0x7F80` is plain text and never referenced, reset at `0x0070` does not verify the flash, and no code reads the `0x40-0x4F` area.
- **16B-signature at `0x40`** (`A5…A4 95 85 12 26 E6 AA 00 55 55`): power-on marker used to locate the code base (datasheet, section 6.4.3.11.1, "implicit" format → base `0x000000`). **Patches must keep it** (valid offsets `0x40-0xF0`).
- **CRC at `0x4A-0x4B`:** a big-endian **CRC-16/CMS** (polynomial `0x8005`, init `0xFFFF`, no reflection, no final XOR) over the whole 128 KiB except the 16 signature bytes `0x40-0x4F`. Found by trying all 65536 polynomials over 12 ranges: it is the only hit and it matches exactly on the three official builds (`F9 0C` for 22 March, `26 E6` for `EC0416`, `AF 5B` for `V0.4.0`). It must be **recomputed after every change**: `tools/patch_keyboard.py` does it, and `--check` verifies an image.
- **Who checks the CRC:** unknown. The firmware does not read it, so it is either the boot ROM or nobody. The datasheet and System76 use a fixed `5A 5A`, and System76 boots on IT5570: maybe that value skips the check, but this is not verified. A correct CRC is the safe choice anyway.
- Write protection: the firmware does not write the P0BA-P3ZR registers.

## 1.4 Keyboard, ISO and JIS

- **KBS matrix 18×8** (base `0x1D00h`: KSOL/KSOH1/KSOCTRL/KSOH2/KSI@`0x1D04`/KSOxLSDR `0x1D10-0x1D21`). Driver in bank1 `0x9300-0x9F00`: loops over 16 KSO rows, reads KSI, index `0x4D=(col<<4)|row|0x08`.
- **Matrix table `0x2EB9`:** 128 bytes, index `(KSI<<4)|KSO` (`0x8CB2`). Identical in `EC0416` and `V0.4.0`. The table at `0x2F39` (24 bytes, 2 extra KSO) is empty. The entries are internal codes, not scancodes (see below).
- **Internal codes** (`0x8D77`): `<0x80` direct set 2; `0x80-0x9B` table at `0x3060` (`0x82` LWin, `0x84` Menu, `0x88` LShift, `0x89` RShift, `0x8A` LAlt, `0x8B` RAlt, `0x8C` LCtrl, `0x8D` RCtrl, `0x8E` Fn); `0x9C-0xDF` variants at `0x2FE3`; `≥0xE0` normal/Fn pairs at `0x3046`.
- **Fn:** not in the matrix. It is pin `0x1608` bit 7 (active low, `0xC447`), debounced by entry 4 of the table at `0x2795`. Press and release call `0x8D77` with `0x8E` (`0xC45E`, `0xC465`), which sets bit `0x40` of the keyboard state in iRAM `0xBC`. That pin is not read anywhere else. It is GPH7 (pin 3): `GPCRH7` `0x164F` is `0x80`, i.e. input **without internal pull-up**. The line only goes to ground, so without a resistor on the board it floats. The debounce needs 6 equal reads.
- **Scancode conversion**: routine `0x0C09` (F0→break marker 0xFF, bit E7→special cases `0x83→0x41`/`0x84→0x54`, break `\|0x80`) and **set2→set1 table `0x0D03`** (128 B). Here `0x83` and `0x84` are set-2 output bytes: F7 and Alt+SysRq. Multi-byte sequences (Pause `E1 14 77`): `0x25B2`; PS/2 commands: `0x2636`.
- KBC 8042 (IRQ1/IRQ12, A20G): init `0x0A76`, event dispatcher `0x0D9C` (flag bits `0x30-0x3D`).
- Flow: KBS scan → matrix table → set-2 scancode → set-1 conversion → KBC buffer → port `0x60` + IRQ1.
- **ISO/JIS:** table `0x0D03` covers every set-2 code needed, but **the matrix does not**: the cells for the ISO and JIS keys are `0x00`, and `0x8D77` drops that code. This is why `ù` and `<>` (on an Italian ISO layout) never reach the OS, in every build seen.
- **Comparison with ThinkPad:** the matrix matches, transposed, the X220 one in [thinkpad-ec](https://github.com/hamishcoleman/thinkpad-ec/blob/master/docs/table_matrix.txt): 88 occupied cells in common and 52 out of 52 typing keys with the expected code. There the codes are IBM key numbers, so the "unknown" ones are 14 Yen, 131 Muhenkan, 132 Henkan and 133 Kana. Differences: LWin is at `KSI2/KSO11` instead of `KSI3/KSO9`, and the original firmware has no ThinkVantage, Mic or PgBk/PgFd. The `all-keys` patch adds all of these except Mic ([2.1](2-software-flashing.md#21-keyboard-patch)).
- **Comparison with X20x JIS:** the [bulat-chu](https://github.com/bulat-chu/Thinkpad-X6x-X20x-keyboard-USB-Adapter) adapter documents the real matrix of a Japanese X6x/X20x keyboard. Converted with its `pinout.txt` and `matrix_pins`, it gives 49 out of 49 keys equal to the firmware and confirms Yen, Ro, Muhenkan, Henkan, Kana and the `KSI6/KSO7` cell, which is `]` there and `#` on ISO. LWin at `KSI2/KSO11` also matches its `table-main.txt`, which however has L_Shift and R_Shift swapped compared with its `keymap.c`. The ISO `<>` cell (`KSI5/KSO1`) does not exist on a JIS keyboard: it comes only from the X220, but it is free.
- **Fn release:** routine `0x8CFA` receives the event, stores it at `0x080E` and does not use it: it picks the Fn variant by looking at Fn at release time. Releasing Fn before the key, or pressing it after, sends the release of a different key: Fn+F2 emits `E0 1F 4B` (Win+L) and then `F0 06`, leaving Win and L pressed. This affects 18 keys and is in the original firmware. The XRAM map `0x00E0-0x00EF` read by `0x8CFA` is only ever cleared.
- **Keys detected and dropped:** the scan reads any KSO/KSI crossing, but a `0x00` code stops at `0x8E41` (`JZ` to `0x8E51`) and never reaches the KBC. This also applied to ThinkVantage (`KSI5/KSO10`) and Back/Forward (`KSI6/KSO11`, `KSI7/KSO11`). Deduced from the code and confirmed with `evtest`: the same keys reach Linux once the cells are filled in ([2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks)).

## 1.5 Comparing V0.4.0 and EC0416

Addresses in this section and in the `ifu` analysis ([2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks)) refer to `EC0416` unless stated otherwise. The flash is performed by the **running** firmware: `EC0416` was flashed by `V0.4.0`, the second one by `EC0416`, the later ones by the patched images. The flash loop is identical in both builds (table below). `EC0416` is three months older: flashing it is a **downgrade**, not an update.

| Item | Result of the static comparison |
|---|---|
| Flash loop | Bank 1 identical from `0x8000` to `0x884B` |
| `0xDC` entry | Same chain and same bytes, except relocated addresses (`0xDC94` → `0xDC5E`) |
| PMC2 variant and `0xFC`/`0xFE` exit | Same apart from relocation (`0xD9D3` → `0xD99D`, `0xDAB3` → `0xDA7D`) |
| Protections and watchdog | Same registers in `0x1000-0x10FF` and `0x1E00-0x1FFF`: no new protection found |
| Pins | 103-entry GPIO table identical, shifted by `+0x1D` (`0x2660-0x2794` in `V0.4.0`) |
| Host commands | Same cases in the PMC2 switch (`0xF61E`, now `0xF5F0`) |
| EC space | Same 141 addresses in `0x0400-0x05FF` |
| Vectors and boot | Reset identical. Only three address bytes in `0x70-0x3FF` and `0x4A-0x4B` differ (`AF 5B`, see [1.3](#13-signatures-and-checksum)) |
| Keyboard | Tables `0x0D03` and `0x2EB9` and routine `0x0C09` identical and at the same addresses |

**What really changes.** An instruction-by-instruction comparison with masked addresses gives 1542 differing blocks: 1181 are just relocations, 361 are structural, partly due to linear disassembly of tables. Many XRAM variables have moved, for example by `-0x28` from `0x0823`.

- SMBus/I2C driver `0x1E00-0x2300` rewritten: `EC0416` uses registers `0x1CB0-0x1CBA` directly, `V0.4.0` goes through a per-channel table (21-byte entries).
- Logic changed in several places in banks 1 and 2, for example counters `0x001D/0x001E` removed, a condition on `0x00B0` replaced by `0xCE90`, constants `0x32→0x26` (`0xDD83`) and `0x03→0x04` (`0xED71`).
- **The meaning of these changes has not been decoded:** it is not known what `V0.4.0` fixes, nor whether the downgrade affects charging, USB-C PD, the fan or power-on.

**Conclusion.** The comparison shows no pin or interface incompatibility and the `ifu` path does not change. All the weaknesses of [2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks) still apply, and recovery is untested.

Watch the names: both builds call themselves `V0.3.2`, although they differ by 46,608 bytes. Only the older one contains `MTLH-NB06`. Use the date or the sha256 to tell them apart.
