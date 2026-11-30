# Guide: modifying your own X210AI EC

This guide is for anyone with a **51NB X210AI** board who wants to apply the keyboard changes of this project to their own EC (embedded controller). There are three ways to do it, from the simplest to the most hands-on:

| Path | What you do | Needs | Good for |
|---|---|---|---|
| **A. Ready-made images** | Flash one of the images in [`firmware/patched/`](firmware/README.md) | Nothing beyond the flash tools | Your dump is identical to ours |
| **B. Script** | Generate the images from **your own** dump with `tools/patch_keyboard.py` | Python 3, no extra packages | Same as A, but built and checked on your machine; easy to pick a different set of changes |
| **C. By hand** | Change the bytes yourself in a hex editor, then fix the CRC | A hex editor (or `xxd` + `dd`), Python 3 only to compute the CRC | Understanding exactly what changes, or a custom change |

All three paths give **byte-for-byte the same file** for the same set of changes. This was checked: each path reproduces the images in `firmware/patched/` exactly.

> ⚠️ **Flashing the EC can brick the board.** If the flash fails, the machine may not power on or charge, and `ifu` cannot fix it any more. Read [Before you start](#1-before-you-start) and have a way back ([`RECOVERY.md`](RECOVERY.md)) before writing anything. Everything here is offered as is, with no warranty (GPL-2.0).

## What the changes do

| Change | Image | Effect |
|---|---|---|
| ISO and JIS keys | `iso-jis` | `<>` and `#`/`ù` on ISO keyboards, Yen, Ro, Muhenkan, Henkan, Katakana/Hiragana on JIS. The stock firmware drops them |
| Fn ↔ left Ctrl swap | `fn-ctrl-swap` | The physical Fn key acts as left Ctrl and vice versa, as on a desktop layout |
| Both | `iso-jis-fn-ctrl-swap` | — |
| Everything | `all-keys` | The above, plus Back, Forward, ThinkVantage (as F13), Fn internal pull-up and a fix for keys stuck when Fn is released first |

Details of every byte: [docs 2.1](docs/2-software-flashing.md#21-keyboard-patch). What each version changes: [`firmware/README.md`](firmware/README.md#what-each-version-changes).

## 1. Before you start

These steps are the same for all three paths.

**1.1 Check the hardware.** The guide applies only to the X210AI with an **ITE IT5571** EC and the vendor firmware build **`V0.4.0`** of 2025-07-23. The tools and the procedure are in [`usb-tools/README.md`](usb-tools/README.md): you need the UEFI Shell from this repo and `ifu.efi`, which is proprietary and must be downloaded separately (check its hash in that README).

**1.2 Plan the way back.** Read [`RECOVERY.md`](RECOVERY.md). At the very least keep your original dump (next step) on the USB stick next to the new image, so `ifu` can write it back if the new image boots but misbehaves. If the EC does not boot at all, `ifu` no longer works: only ISP or a chip swap help ([docs 6.6](docs/6-hardware-and-recovery.md#66-brick-and-recovery)).

**1.3 Dump your EC, twice.** From the UEFI Shell, with the DC charger connected:

```
ifu.efi /S 128 /k /j
reset -s
```

`/k /j` are mandatory: without them the file comes out empty ([docs 2.2](docs/2-software-flashing.md#reading-with-ifu)). The dump is saved as `ITEFW.bin` in the current directory. Rename it, boot again and repeat, so you have two reads. Then, from Linux:

```fish
sha256sum read1.bin read2.bin
stat -c '%s' read1.bin read2.bin
```

Both must be `131072` bytes and have the same hash. If not, stop and read again.

**1.4 Compare your hash with ours.**

| Your SHA256 | Meaning | Paths you can use |
|---|---|---|
| `9b8334bd5d5986ce97dfc5d8503fa643a97d8abb6c6166ce181c0525ec722311` | Stock `V0.4.0`, identical to our board | **A, B or C** |
| `d96e1b3e6a4f…` or another hash in [`firmware/SHA256SUMS`](firmware/SHA256SUMS) | You already flashed one of our images | Flash another image from `patched/`, or go back to stock first |
| Anything else | A different build | **Stop.** See [section 6](#6-if-your-dump-is-different) |

Keep your dump: it is your way back. You do not need to share it.

## 2. Path A: ready-made images

Use this when your hash is exactly `9b8334bd…` (stock `V0.4.0`).

1. Pick the image from the table in [What the changes do](#what-the-changes-do). If unsure, start with `EC-V0.4.0-iso-jis.bin`: it only fills empty cells of the key table and adds no code.
2. Check the file:

   ```fish
   cd firmware
   sha256sum -c SHA256SUMS
   ```

3. Flash it: [section 5](#5-flash-and-confirm).

## 3. Path B: generate the images with the script

Use this when your hash is `9b8334bd…` and you want to build the images yourself, or change which patches go in.

1. Get the repo and put your dump in it (any path works):

   ```fish
   git clone https://github.com/marcocancarini/x210ai-ec
   cd x210ai-ec
   mkdir -p ~/ec-out
   python3 tools/patch_keyboard.py ~/read1.bin ~/ec-out
   ```

2. The script stops with `input is not the V0.4.0 dump` if your file is not the stock build, and with `0x…. is 0x.., expected 0x..` if a byte it expects is different. In both cases **do not force it**: see [section 6](#6-if-your-dump-is-different).
3. It prints the SHA256 of each image it writes. They must match [`firmware/SHA256SUMS`](firmware/SHA256SUMS):

   ```fish
   cd ~/ec-out && sha256sum *.bin
   ```

4. Optional: check the images on the emulator, which runs the real firmware code ([`tools/emulator/README.md`](tools/emulator/README.md)). It tests the images in `firmware/patched/`, which are identical to yours if the hashes match:

   ```fish
   python3 tools/emulator/run_tests.py    # about one minute, must end with PASS
   ```

5. Flash: [section 5](#5-flash-and-confirm).

**Choosing a different set of changes.** The patches are lists at the top of `tools/patch_keyboard.py`: `ISO_JIS`, `FN_CTRL`, `EXTRA_KEYS`, `FN_PULLUP`, `FN_RELEASE_PATCH`. The `BUILDS` dictionary decides which lists go into which file. To make, say, an image with ISO/JIS and the Fn pull-up only, add a line:

```python
    'EC-V0.4.0-iso-jis-pullup.bin': ISO_JIS + FN_PULLUP,
```

The script checks every original byte, recomputes the CRC and checks the result. A new combination has not been tested on the board: run it through `--check` and, if you can, add it to the emulator tests before flashing. `FN_RELEASE_PATCH` adds code at `0x5600`: it has only been tested on the board as part of `all-keys`.

## 4. Path C: edit the bytes by hand

Use this to see exactly what changes, or to make a change of your own. Your hash should be `9b8334bd…`; for another build read [section 6](#6-if-your-dump-is-different) first.

### 4.1 The edit lists

[`firmware/edits/`](firmware/edits/) has one text file per image, with one line per byte:

```
# offset original new
2F0A 00 61
```

| File | Lines | Image it produces |
|---|---|---|
| `EC-V0.4.0-iso-jis.txt` | 9 | `EC-V0.4.0-iso-jis.bin` |
| `EC-V0.4.0-fn-ctrl-swap.txt` | 5 | `EC-V0.4.0-fn-ctrl-swap.bin` |
| `EC-V0.4.0-iso-jis-fn-ctrl-swap.txt` | 12 | `EC-V0.4.0-iso-jis-fn-ctrl-swap.bin` |
| `EC-V0.4.0-all-keys.txt` | 100 | `EC-V0.4.0-all-keys.bin` (78 of them are the added code at `0x5600-0x564D`) |

The last two lines of every file are the CRC at `0x4A-0x4B`, already computed. For `iso-jis`, the whole change is:

| Offset | Original | New | Effect |
|---|---|---|---|
| `0x2F0A` | `00` | `61` | ISO `<>` |
| `0x2F20` | `00` | `5D` | ISO `#` (`ù` on the Italian layout) |
| `0x2EE1` | `00` | `6A` | JIS Yen |
| `0x2F2E` | `00` | `51` | JIS Ro |
| `0x2F29` | `00` | `67` | JIS Muhenkan |
| `0x2F0F` | `00` | `64` | JIS Henkan |
| `0x2F2F` | `00` | `13` | JIS Katakana/Hiragana |
| `0x4A` | `AF` | `44` | CRC, high byte |
| `0x4B` | `5B` | `C4` | CRC, low byte |

### 4.2 Applying the edits

Always work on a **copy** of your dump.

**With a hex editor** (ImHex, Okteta, GHex, HxD…): for each line, go to the offset, check that the byte there is the "original" value, and only then type the "new" value. Overwrite, never insert: the file must stay 131072 bytes. If a byte does not match the list, stop.

**With `xxd` and `dd`**, the same thing as a loop. It stops at the first byte that does not match:

```bash
cp read1.bin my-ec.bin
grep -v '^#' firmware/edits/EC-V0.4.0-iso-jis.txt | while read off old new; do
  cur=$(xxd -s $((0x$off)) -l 1 -p my-ec.bin)
  [ "$cur" = "${old,,}" ] || { echo "STOP: 0x$off is $cur, expected $old"; break; }
  printf "\\x$new" | dd of=my-ec.bin bs=1 seek=$((0x$off)) conv=notrunc status=none
done
```

This is bash syntax; in fish run it with `bash -c '…'` or from a bash shell.

### 4.3 Checking the result

```fish
python3 tools/patch_keyboard.py --check my-ec.bin    # must print: ok  my-ec.bin
sha256sum my-ec.bin                                  # must match the image in firmware/SHA256SUMS
cmp -l read1.bin my-ec.bin                           # lists every changed byte (decimal offset, octal values)
```

`--check` checks size, reset vector, signature and CRC. It does not prove the change is correct: the hash match does, for the four standard images.

### 4.4 A change of your own

To remap a key, change its cell in the key table at `0x2EB9`: offset = `0x2EB9 + (KSI × 16) + KSO`, value = a PS/2 set-2 scancode below `0x80`, or an internal code ([docs 1.4](docs/1-firmware-dump.md#14-keyboard-iso-and-jis), table of cells in [docs 2.1](docs/2-software-flashing.md#21-keyboard-patch)). Then:

1. Edit the bytes as in 4.2.
2. Run `python3 tools/patch_keyboard.py --check my-ec.bin`. It prints `FAIL CRC AF5B, expected XXXX`: `XXXX` is the CRC your image needs.
3. Write the high byte of `XXXX` at `0x4A` and the low byte at `0x4B`. For example, for `44C4`:

   ```bash
   printf '\x44\xC4' | dd of=my-ec.bin bs=1 seek=$((0x4A)) conv=notrunc status=none
   ```

4. Run `--check` again: it must print `ok`.

**Rules for any change** ([docs 2.1](docs/2-software-flashing.md#21-keyboard-patch)):

- The file stays exactly 131072 bytes; free space is `0xFF`.
- Do not touch `0x40-0x49` and `0x4C-0x4F`: they are the 16B-signature the chip looks for at power-on. Only the CRC at `0x4A-0x4B` changes.
- Do not move tables: the code uses absolute addresses.
- Do not touch the `0xDC` handler or the flash loop (`0x8000-0x884B`): `ifu` needs them to write the next image.
- New code goes in erased space, and only if you know 8051. Free areas are listed in [`RECOVERY.md`](RECOVERY.md#why-not-a-256-kib-chip).
- A custom change has never been tested by anyone. Test it on the emulator if you can, and flash the stock dump back if anything is off.

## 5. Flash and confirm

The procedure is the same for every path and is described step by step in [`firmware/README.md`](firmware/README.md#flash):

1. Copy `ifu.efi`, the new image and **your original dump** to the EFI partition or a FAT32 stick, with short names (for example `X210KEY.BIN` and `V040.BIN`), and check their size and hash there.
2. Boot the UEFI Shell with the DC charger and the battery, and check the EC port with `mm 66 -w 1 -IO -n`: continue only if the last digit is `0`, `4`, `8` or `C`.
3. `ifu.efi X210KEY.BIN 128`. Do not power off while there is progress. `EC ACK Fail` or `Verify Fail` mean the flash failed: do not power off, and see [docs 2.4](docs/2-software-flashing.md#24-writing-the-ec-with-ifu-risks).
4. Confirm: dump again with `ifu.efi /S 128 /k /j` and compare the hash with the image you flashed, then test the keys with `evtest` ([`firmware/README.md`](firmware/README.md#confirmation)).

To go back to stock: `ifu.efi V040.BIN 128`, with your own dump ([`firmware/README.md`](firmware/README.md#going-back)).

## 6. If your dump is different

If your hash is not `9b8334bd…`, your board runs a different firmware build. In that case:

- **Do not flash the images in `firmware/patched/`.** They contain the whole firmware of our build, not just the changes: flashing one replaces your build with ours, and nobody knows whether ours suits your board.
- **The script refuses** your file, on purpose.
- **By hand**, the offsets in `firmware/edits/` are valid only if every "original" byte matches in your file, and even then the CRC and the rest of the build differ. If even one byte does not match, the tables have moved: the offsets must be found again by analysing your build, as described in [docs 1.4](docs/1-firmware-dump.md#14-keyboard-iso-and-jis) and, for the old `V0.3.2` build, in [`history/report/report-early-analysis.md`](history/report/report-early-analysis.md#9-applying-the-procedure-to-a-future-release).

Keep your dump in any case: with it you can always go back.

## Where to find more

| Topic | Where |
|---|---|
| Every version, flash procedure, confirmation, going back | [`firmware/README.md`](firmware/README.md) |
| Disaster recovery and the spare chip | [`RECOVERY.md`](RECOVERY.md) |
| How the firmware handles the keyboard | [docs 1.4](docs/1-firmware-dump.md#14-keyboard-iso-and-jis) |
| Byte-by-byte description of the patches, `ifu` risks | [docs 2](docs/2-software-flashing.md) |
| Emulator and tests | [`tools/emulator/README.md`](tools/emulator/README.md) |
