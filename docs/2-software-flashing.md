# Part 2: Software changes

Everything done from the running machine, without touching the board: patches, reading and writing the EC and the BIOS. **To flash, start from [`firmware/README.md`](../firmware/README.md).** This part holds the analysis and the risks. Fan changes are in [part 4](4-fan-acpi.md).

## 2.1 Keyboard patch

**`V0.4.0` patch.** `tools/patch_keyboard.py` starts from the `V0.4.0` dump, checks its hash and the expected bytes, recomputes the CRC ([1.3](1-firmware-dump.md#13-signatures-and-checksum)) and generates the four `firmware/patched/EC-V0.4.0-*.bin` files ([1.1](1-firmware-dump.md#11-files-and-hashes)). Each file is checked for size, reset vector, signature and CRC: these checks say nothing about whether the code is correct. `iso-jis`, `iso-jis-fn-ctrl-swap` and `all-keys` have been flashed and work. Only `fn-ctrl-swap` has not been tried on the hardware.

| Byte | From → to | Effect |
|---|---|---|
| `0x2F0A` (`KSI5/KSO1`) | `00 → 61` | ISO `<>` |
| `0x2F20` (`KSI6/KSO7`) | `00 → 5D` | ISO `#`, `ù` on the Italian layout |
| `0x2EE1` (`KSI2/KSO8`) | `00 → 6A` | JIS Yen |
| `0x2F2E` (`KSI7/KSO5`) | `00 → 51` | JIS Ro |
| `0x2F29` (`KSI7/KSO0`) | `00 → 67` | JIS Muhenkan |
| `0x2F0F` (`KSI5/KSO6`) | `00 → 64` | JIS Henkan |
| `0x2F2F` (`KSI7/KSO6`) | `00 → 13` | JIS Katakana/Hiragana |
| `0x2EC8` (`KSI0/KSO15`) | `8C → 8E` | The LCtrl key acts as Fn |
| `0xC461`, `0xC468` | `8E → 8C` | The Fn key acts as LCtrl |
| `0x2F24` (`KSI6/KSO11`) | `00 → 87` | Back, `all-keys` only |
| `0x2F34` (`KSI7/KSO11`) | `00 → 8F` | Forward, `all-keys` only |
| `0x306E` | `5E → 38` | Code `0x87`: from `E0 5E` to `E0 38`, Linux `KEY_BACK` |
| `0x307E-0x307F` | `20 05 → 30 01` | Code `0x8F`: from unused modifier to `E0 30`, Linux `KEY_FORWARD` |
| `0x2F13` (`KSI5/KSO10`) | `00 → 08` | ThinkVantage as set-2 F13, Linux `KEY_F13` |
| `0x2764` | `80 → 84` | `GPCRH7`: 75 kΩ internal pull-up on the Fn pin, `all-keys` only |
| `0x8CFA-0x8CFC` | `90 08 0E → 02 56 00` | Jump to the new Fn routine, `all-keys` only |
| `0x5600-0x564D` | `FF → code` | Stores Fn at press time in the `0x00E0` map and reuses it at release, `all-keys` only |
| `0x4A-0x4B` | `AF 5B → 79 1C` | CRC of `all-keys`. In the other files it is `F1 49` (ISO/JIS + swap), `44 C4` (ISO/JIS), `1A D6` (swap) |

Internal codes `0x87` and `0x8F` are not used by the matrix, overlays or code. The Linux mapping was checked against `drivers/input/keyboard/atkbd.c`, JIS keys included: Yen 124, Ro 89, Muhenkan 94, Henkan 92, Katakana/Hiragana 93. With `evtest` on the board, Back, Forward, F13 and all the JIS keys arrive.

**Verification with the 8051 emulator.** It runs the real firmware code with simulated peripherals. Results on `all-keys`:

| Test | Result |
|---|---|
| 127 cells, press and release, alone and with Shift, Fn or Ctrl held | 508 cases, only the intended keys change |
| The 10 new keys, byte by byte | 40 out of 40 cases |
| Fn released before the key or pressed after it | Original: 18 wrong keys out of 127; patch: 0 |
| Random sequences of 600 events | Stuck keys: patch 0 out of 100, original 300 out of 300 in the initial test |
| Differential boot, 3 million instructions | Only differing write: `0x164F=84` |
| Deliberately injected errors | All caught, 15 out of 15 |

The random sequences ignore Pause, which already contains its own release, and the fake shifts `E0 12` and `E0 59`, which Linux ignores. Emulation starts after debounce for matrix keys, simulates the registers and cannot test the boot ROM or the wiring. To rerun everything: `python3 tools/emulator/run_tests.py`, about one minute. The other three images pass the same suite and keep the release bug, as expected.

The pull-up follows the T61 of [USB_Laptop_Keyboard_Controller](https://github.com/thedalles77/USB_Laptop_Keyboard_Controller/tree/master/Example_Keyboards/Lenovo_ThinkPad_T61/Teensy%204p0) (`go_pu(HOTKEY)`) and the X20x adapter (its comment says "active HIGH", but the code reads active low with a pull-up). If the board already has a resistor, the datasheet suggests leaving it off: two pull-ups in parallel only increase the current.

The ISO/JIS cells were empty: if a keyboard does not have the key, nothing changes. The JIS positions were confirmed on the board with a Japanese keyboard, `<>` with an ISO one ([2.4](#24-writing-the-ec-with-ifu-risks)). RCtrl does not change.

**`EC0416` patches (based on `V0.3.2`):** kept only as history, do not flash them (see below).

**Rules:** fixed size 128 KiB (`0xFF` padding), 16B-signature intact except for the CRC at `0x4A-0x4B`, which sits inside it and must be recomputed ([1.3](1-firmware-dump.md#13-signatures-and-checksum)), tables not moved (absolute addresses). A patch must not touch the `0xDC` handler or the flash loop, which `ifu` depends on. Read [2.4](#24-writing-the-ec-with-ifu-risks) before flashing.

- **Keys seen by the host:** table `0x0D03`. Demo `firmware/obsolete/EC0416_ctrl-caps-swap.BIN`: swaps L-Ctrl `0x14`↔Caps `0x58`, bytes `0x0D17`↔`0x0D5B`.
- **The `EC0416_*.BIN` patches have the old CRC:** do not flash them.
- **`firmware/obsolete/EC0416_fn-ctrl-swap.BIN` is wrong, do not use it.** It changes case `0x84` in `0x0C09` (`0x54→0x1D`), which is the set-2 byte for Alt+SysRq. Fn is outside the matrix ([1.4](1-firmware-dump.md#14-keyboard-iso-and-jis)), so the patch does not touch it: it turns Alt+SysRq into LCtrl. The check below only confirms that byte, not its meaning.
- **Fn and BIOS:** there is no swap logic and no BIOS flag (BRAM `0x2200h` is not used as a setting).

Check of `EC0416.BIN` against `EC0416_fn-ctrl-swap.BIN`:

| Check | Result |
|---|---|
| Size | 131072 B in both |
| Changed bytes | **Only 1**: `0x0C35`: `0x54 → 0x1D` |
| Patch hash | md5 `26ea0534446468c3e863e9f372d2de0a`, sha256 `97043168…fabee8` |
| 16B-signature, vectors `0x0000-0x003F`, table `0x0D03`, signature `0x7F80`, banks 1-3 | Identical |
| Instruction stream | Only the operand of `MOV R7,#imm` at `0x0C34` changes, length unchanged |

```
0C30: EF        MOV A, R7
0C31: B4 84 04  CJNE A, #0x84, 0x0C38
0C34: 7F 1D     MOV R7, #0x1D     ; patched (original: 7F 54)
0C36: 7E 01     MOV R6, #0x01
```

Emulation of `0x0C09`: `0x84` → `0x1D`/`0x9D` make/break, same output as L-Ctrl (`0x14`); the other keys tried (0x83, 0x14, 0x58, 0x76, 0x5A, 0x29, 0x61) are unchanged.

Matrix reference: [thinkpad-ec, `docs/table_matrix.txt`](https://github.com/hamishcoleman/thinkpad-ec/blob/master/docs/table_matrix.txt).

## 2.2 Reading the EC

The eFlash is inside the chip, so a SOIC clip or an SPI programmer cannot reach it: the FSPI pins are only for an external flash (datasheet Table 5-5). `flashrom -p internal` and `Fpt` read the BIOS, not the EC.

The software route was tested on the board on 2026-11-04. The others were not. Always start with read-only.

| Route | Tool | Needs a working EC? | Status |
|---|---|---|---|
| **Software** | `ifu.efi /S 128 /k /j` | Yes | **Tested**: two identical reads. See below |
| **EPP from the keyboard connector** | RP2040 + [ITE-EC-Pico-USB-Parallel-ISP](https://github.com/bernTP/ITE-EC-Pico-USB-Parallel-ISP) | No | **Recommended route for in-place recovery.** Tested only on IT5261 ([6.3](6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)) |
| **EPP from the keyboard connector** | Arduino Mega 2560 + [system76/ec](https://github.com/system76/ec/blob/master/docs/flashing.md) | No | Documented for IT5570. Pin map to be adapted |
| **EPP with a real parallel port** | DB25 cable (datasheet, section 7.24.3.1) + ITE tool | No | Cable documented, ITE tool not available |
| **DBGR/SMB** | FT232H + [`iteflash`](https://chromium.googlesource.com/chromiumos/platform/ec/+/6555d8eefedd62af8f0b0e890cb3e696690a76cc/docs/ite-ec-reflashing.md) | No | Needs access to the SMBus lines. Tool to be modified, see [6.4](6-hardware-and-recovery.md#64-reading-with-dbgrsmb) |
| **Off the board** | Desoldering + LQFP-128 socket + programmer with an ITE algorithm ("ITE Download Board 4") | No | Last resort. The T48 is no use: `T48_List.txt` V13.16 has 0 ITE ICs. A spare chip programmed this way is the plan in [`RECOVERY.md`](../RECOVERY.md) |

I2EC debug on ports `2Eh/2Fh` reaches EC memory from the host side: it is not a documented way to dump the eFlash.

The power procedure depends on the tool: the Pico project keeps the charger connected with no battery, the System76 guide wants the machine without power. Follow the tool's procedure and compare it with the datasheet's VSTBY requirement.

### Reading with ifu

`ifu.efi` has an option that is **not documented** in its help, found in the code (`0x4DCA`, `0x5174`):

```
ifu.efi /S 128 /k /j
```

Case matters. It saves 128 KiB to `ITEFW.bin` in the current directory. Routine `0x422C` only uses fast read `0x0B`, with no erases or writes, so it **cannot cause the brick described in [2.4](#24-writing-the-ec-with-ifu-risks)**.

**`/k /j` are mandatory.** With `/S 128` alone you get a 0-byte file, on different volumes too (tested on a USB stick and on the EFI partition). `ifu` creates the file (`0x519B`), reads (`0x526F`), sends `0xFE` (`0x5294`) and only at the end closes the file (`0x5AFE` → `0x9F4C`): if the reset turns the machine off, the data never reaches the disk.

- `/j` sends `0xFC` instead of `0xFE`: the EC jumps to `0x0400` without a reset (`0x80C4`).
- `/k` skips the final `0xAE` (`0x52A9`), which is useless because `/S` does not send `0xAD`, and its wait with no timeout.
- With `/S 128` alone an abrupt power-off was observed. With `/k /j` the behaviour at the end of the dump was not recorded: the EC restarts without a real reset, so power off straight away with `reset -s`.
- It uses the same `0xDC` entry: the EC stops while reading.
- If the tool hangs there is no timeout: you have to remove power, battery included.
- With a leftover byte on port `0x62` ([2.4](#24-writing-the-ec-with-ifu-risks)) the dump comes out shifted by one position. Check size and signature.
- It does not work on a bricked EC.
- The EFI partition is readable only by root: from Linux copy the dump with `sudo install -o $USER -g $USER -m 644`.

### Checking a dump

Check every dump this way, whatever the tool:

1. Size 131072 bytes.
2. 16B-signature at `0x40` ([1.3](1-firmware-dump.md#13-signatures-and-checksum)).
3. Two identical reads.
4. Compare with the last flashed file ([1.1](1-firmware-dump.md#11-files-and-hashes)): today `EC-V0.4.0-all-keys.bin`.

## 2.3 Reading the BIOS

The BIOS is on an external SPI chip, so a programmer does work here. Dump it **before any flash**: the two reads in `dumps/bios/` ([1.1](1-firmware-dump.md#11-files-and-hashes)) must be checked before treating them as a recovery image.

**From the running machine:**

- UEFI Shell: `fpt.efi -d full.bin`
- Linux: `flashrom -p internal -r full.bin`

From the chip, with the machine off: [6.5](6-hardware-and-recovery.md#65-programmer-on-the-bios-chip).

## 2.4 Writing the EC with ifu: risks

Command: `ifu.efi <file>.bin 128`, from the UEFI Shell.

There are reports of occasional bricks, not reproduced here. The analysis does not prove the cause of any specific case, but it points to a likely mechanism and shows that `ifu` has no margin for error.

### How it works

`ifu` needs the cooperation of the **running firmware**.

1. It sends `0xAD` to the KBC and `0xDC` on port `0x66`.
2. The firmware disables interrupts, moves the flash loop into Scratch ROM (`0xDC94`) and jumps there (`0x800C`; PMC2 variant `0xD9D3`, case `0xDC` in table `0xF61E`). It answers `0x33` on port `0x62`. PMC1 path: `0x0A0F` → `0x0A40` → `0x0928` → `0x8A62`, **unconditionally**.
3. The host drives follow mode. For each block: erase, verify the erase, program, verify.
4. At the end it sends `0xFE`, reset through the watchdog. With `/j` it sends `0xFC`, jump to `0x0400`.

While the loop runs, the EC does nothing else: charging, fan and keyboard stay frozen in their current state (deduced from the code).

### Most likely brick mechanism

A hypothesis from the code, not reproduced: **a byte left in the port `0x62` buffer**. Once that byte is there, the chain is deterministic, which would explain why the problem is occasional.

1. `ifu` flushes the KBC buffer (`0x2758`), but not the PMC1 one, before `0xDC` (`0x4475-0x449A`).
2. After sending it waits for `IBF=0`, which clears as soon as the firmware reads the command. The `0x33` only arrives after entering Scratch ROM (`0x8018`), so `ifu` reads the old byte first.
3. It prints `EC ACK Fail.` and carries on (`0x44A9`). The `0x33` stays in the buffer: from then on every read returns the previous byte.
4. The flash ID comes out wrong, but no check stops the tool. Vendor `0xFF` selects the 1 KiB erase (`0xD7`, `0x3173`); with another vendor the tool uses the 4 KiB `0x20` and page writes (`0x3B00`).
5. The first block is erased anyway (`0x46E0`).
6. Verify at `0x34D4` stops at the first byte that is not `0xFF` (`0x35AD`): it reads the delayed one and fails.
7. `ifu` sends `0xFE` (`0x479C-0x47D3`): the EC restarts with its boot sector erased. **Brick.**

**Signature to look for:** `EC ACK Fail.`, then ` -- Verify Fail. counterN=0` straight after the first erase. The tool ends within a few seconds.

Where the byte comes from cannot be determined without the BIOS: it needs an earlier access to the EC port whose answer was never read.

### Other possible causes

- **BIOS accesses during the flash:** the `0x2700-0x5200` path has no `cli` or `RaiseTPL`, so BIOS timers can interleave. After commands `0x02/0x03` the next byte on `0x66` becomes SPI data: a stray command would end up in the flash.
- **Power:** the EC is stopped while it handles charging and USB-C PD. USB-C power alone is the most suspicious case.
- **EC hang followed by a forced power-off.**
- **An isolated erase or program error,** which the tool turns into a reboot on a damaged flash.

### Weaknesses verified in the code

| Item | Behaviour | Consequence |
|---|---|---|
| ACK `0x44A9` | If it is not `0x33`, prints `EC ACK Fail` and **carries on** | It does not know whether the EC entered the loop |
| Waits on `0x62/0x66` | **No timeout**, including the WIP wait at `0x27DC` | The only way out of a hang is to power off |
| Error at `0x46F4`, `0x4758` | **No retry**: sends `0xFE` | The EC restarts from a damaged flash instead of staying in Scratch ROM |
| Result at `0x5150` | `main` ignores the result | The only sign is the ` -- Verify Fail.` line on screen |
| Input file | Only the size is checked | A wrong 128 KiB file gets written |
| Order | Starts from the block holding the boot code | An early error immediately removes what is needed to restart |
| Firmware loop | `0xDC` with no authentication and no timeout | Every access to `0x62/0x66` is a flash command; a stray `0xDC` freezes the EC until reset |

### Verified, no problem

- The file is read into memory **before** starting: the USB stick is not the main risk.
- `128` missing or wrong: the tool stops before writing (`File Size Paramter Lost`, `Paramter NOT Match`).
- Ports not decoded: the tool stops if `0x62/0x66` read `0xFF`.
- **EC watchdog:** the CPU and external watchdogs are only enabled for the deliberate reset (`0xD832`, `0x8100`), so they do not fire mid-flash.
- **eFlash selection:** `XRAM[0x9F]=0x4F` is set at boot (`0x24B0` → `0x8C74`). `ifu` sends `0xDD/0xDE` only for IDs `0x8631`, `0x8632`, `0x8638`.
- Old build and `EC0416`: same 103-entry GPIO table, same loop at `0x8000-0x8100`, same command switch. Not a regression.

**Real flashes.** Four successful flashes with `ifu`, from the ESP: list, checks and procedure in [`firmware/README.md`](../firmware/README.md). The last one, `all-keys`, shows that an image with a recomputed CRC and code added at `0x5600` boots on the board. It does not prove that the CRC is checked ([1.3](1-firmware-dump.md#13-signatures-and-checksum)). The comparison in [1.5](1-firmware-dump.md#15-comparing-v040-and-ec0416) holds for the `ifu` path, which is identical in the builds used.

### How to reduce the risk

1. **Recovery first:** have a tested way back ([`RECOVERY.md`](../RECOVERY.md)): a spare chip programmed on the bench, and the ISP route tried read-only ([6.3](6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)). Without one, a brick means rework.
2. Save the current firmware with `ifu.efi /S 128 /k /j` ([2.2](#22-reading-the-ec)) and check the dump. Then power off: the flash must be done from a clean boot.
3. Check the sha256 of the file on the USB stick ([1.1](1-firmware-dump.md#11-files-and-hashes)) and always pass the `128` parameter.
4. From the UEFI Shell, right before flashing, read the status with `mm 66 -w 1 -IO -n` (run on the board: `0x00`). Bit 0 is the leftover byte, bit 1 is a command not yet read: go ahead only if the last digit is `0`, `4`, `8` or `C`. If it is odd, read `0x62` once with `mm 62 -w 1 -IO -n` and check again. Never add a value after the address: `mm` would write to the port.
5. Use the DC charger on its own connector and a charged battery. Avoid USB-C power alone.
6. Boot the UEFI Shell directly from USB or the ESP and do nothing else on the machine.
7. Photograph the screen. `EC ACK Fail` or `Verify Fail` mean the flash failed, even if the tool exits normally.
8. Do not power off while there is progress. The final reboot is abrupt, and that is normal.

### What is missing to close the analysis

- Analysis of the images in `dumps/bios/` ([1.1](1-firmware-dump.md#11-files-and-hashes), [2.3](#23-reading-the-bios)).
- ACPI tables, with `acpidump` on the X210AI.
- Details of a real brick: power, on-screen messages, state before the flash.

## 2.5 Writing the BIOS with Fpt

**Not possible with the files provided:** `MTLH-NB06_B0.2.bin` is missing. Command in `fb.nsh`: `fpt.efi -f MTLH-NB06_B0.2.bin`.

- **Platform:** `Fpt.efi` contains `Meteor Lake Platform` and `Lunar Lake Platform`. The exact version cannot be derived from the file, nor its compatibility with the board's ME.
- **Verify:** on by default (`-f <file> [NOVERIFY]`, phases `Programming Flash` and `Verifying Flash`). `fb.nsh` does not disable it.
- **Scope:** `fb.nsh` uses `-f` without `-bios`, so it writes **from address zero** every region present in the image. With `-bios` it would be limited to the BIOS region. Machine-specific data may be lost.
- **Backup:** neither `fb.nsh` nor the tutorial plans one. Make it first ([2.3](#23-reading-the-bios)).
- **Prompt:** at `Do you want to truncate the data and continue?` **answer no**: image and flash do not match.
- **Flash:** compare the chip marking with `fparts.txt`.
- **Secure Boot:** the UEFI Shell is not signed, so it probably has to be disabled.

Without the image it is impossible to check the descriptor, regions, ME, protections or how the BIOS uses the EC.
