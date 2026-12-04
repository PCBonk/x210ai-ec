# X210AI EC firmware

Every version of the EC firmware, with flashing instructions and how to confirm the result. All files are 131072 bytes (128 KiB). The full hashes are in [`SHA256SUMS`](SHA256SUMS): from the `firmware/` directory, check them with `sha256sum -c SHA256SUMS`.

**`EC-V0.4.0-all-keys.bin` is on the board**. Keys and Fn combinations are confirmed, but the hash of the dump after the flash is not recorded yet.

Before any flash, have a tested way back: [`../RECOVERY.md`](../RECOVERY.md).

## Versions

| File | Contents | Name on the ESP | SHA256 | Status on the board |
|---|---|---|---|---|
| `patched/EC-V0.4.0-all-keys.bin` | ISO, JIS, Fn↔L-Ctrl swap, Back, Forward, ThinkVantage, Fn pull-up and Fn release fix | `X210ALL.BIN` | `d96e1b3e6a4f` | **Installed**, confirmed with `evtest` |
| `patched/EC-V0.4.0-iso-jis-fn-ctrl-swap.bin` | ISO, JIS, Fn↔L-Ctrl swap | `X210SWAP.BIN` | `a3f1ff4e1bdd` | Working |
| `patched/EC-V0.4.0-iso-jis.bin` | ISO and JIS only | `X210KEY.BIN` | `7ee70df08948` | Working |
| `patched/EC-V0.4.0-fn-ctrl-swap.bin` | Fn↔L-Ctrl swap only | `X210FN.BIN` | `e1f1386daef0` | Never flashed |
| [`../dumps/ec/EC-V0.4.0-20250723-read1.bin`](../dumps/README.md) | The board's original firmware, build `V0.4.0` | `V040.BIN` | `9b8334bd5d59` | Original, two identical reads |
| `vendor/EC0416.BIN` | Build `V0.3.2`, older than `V0.4.0` | `EC0416.BIN` | `acaf8fed4b79` | Working, ISO keys missing |
| `obsolete/EC0416_fn-ctrl-swap.BIN` | Wrong patch: changes Alt+SysRq, not Fn | - | `970431688f10` | **Do not flash** |
| `obsolete/EC0416_ctrl-caps-swap.BIN` | L-Ctrl↔Caps demo, old CRC | - | `21f63a733dd5` | **Do not flash** |

The four images in `patched/` can be regenerated from the original dump:

```fish
python3 tools/patch_keyboard.py dumps/ec/EC-V0.4.0-20250723-read1.bin firmware/patched
```

`edits/` holds the same changes as byte lists (offset, original, new), for editing by hand: see [`../GUIDE.md`](../GUIDE.md#4-path-c-edit-the-bytes-by-hand). `edits/EC-V0.4.0-all-keys-adaptive.txt` is different: it is the adaptive input limit of [docs 9.6](../docs/9-charging.md#96-possible-fixes), applied on top of `all-keys` by `tools/host/patch_input_limit.py` (which also verifies the result with `--check`). Not to be flashed before the recovery test.

`acpi/x210ai-fan.asl` is not EC firmware: it is a draft SSDT for the fan ([4.7](../docs/4-fan-acpi.md#47-ssdt-acpi-40-fan)).

## What each version changes

| Feature | `iso-jis` | `fn-ctrl-swap` | `iso-jis-fn-ctrl-swap` | `all-keys` |
|---|---|---|---|---|
| `<>`, `ù`, JIS keys | Yes | No | Yes | Yes |
| Fn↔L-Ctrl swap | No | Yes | Yes | Yes |
| Back, Forward, ThinkVantage | No | No | No | Yes |
| Internal Fn pull-up | No | No | No | Yes |
| Fn release fix | No | No | No | Yes |
| Bytes changed, CRC excluded | 7 | 3 | 10 | 98 |
| Code added | No | No | No | Yes, 78 bytes at `0x5600` |

Without the fix, in Fn combinations Fn must be released last: otherwise Fn+F2 leaves Win and L pressed.

## Flash

Flashing is always a risk, and the RP2040 recovery is not ready: if the EC does not come back, `ifu` is no longer any use ([2.4](../docs/2-software-flashing.md#24-writing-the-ec-with-ifu-risks), [6.6](../docs/6-hardware-and-recovery.md#66-brick-and-recovery), [`RECOVERY.md`](../RECOVERY.md)). The example uses `all-keys`: for another version use its file, name and hash from the table.

**1. From CachyOS**, from the repo directory, copy the file and check the fallback one. `ifu.efi` is not in the repo: download it separately, check its hash and put it in `usb-tools/` ([where to find it](../usb-tools/README.md)).

```fish
sudo mkdir -p /boot/efi/EFI/tools
sudo cp usb-tools/ifu.efi /boot/efi/EFI/tools/ifu.efi
sudo cp firmware/patched/EC-V0.4.0-all-keys.bin /boot/efi/EFI/tools/X210ALL.BIN
sudo cp dumps/ec/EC-V0.4.0-20250723-read1.bin /boot/efi/EFI/tools/V040.BIN
sudo stat -c '%s' /boot/efi/EFI/tools/X210ALL.BIN
sudo sha256sum /boot/efi/EFI/tools/X210ALL.BIN /boot/efi/EFI/tools/V040.BIN
sync
```

The size must be `131072` and the hashes must match the table. Otherwise stop.

**2. From the UEFI Shell**, with the DC charger and the battery, from a clean boot. The volume may vary: on the board it was `fs1:`.

```
fs1:
cd EFI\tools
mm 66 -w 1 -IO -n
```

| Last digit read | Action |
|---|---|
| `0`, `4`, `8`, `C` | Go ahead |
| Odd | Run `mm 62 -w 1 -IO -n` once and check again |
| Value `FF` | Stop |

Never add a value after the address: `mm` would write to the port. Then:

```
ifu.efi X210ALL.BIN 128
```

`ifu` options are case-sensitive. Photograph the screen and do not power off while there is progress. The final reboot is abrupt, and that is normal. `EC ACK Fail` or `Verify Fail` mean the flash failed: in that case do not power off.

## Confirmation

**1. Dump.** From the UEFI Shell, in the same directory:

```
ifu.efi /S 128 /k /j
reset -s
```

From CachyOS the hash must match the flashed file:

```fish
sudo sha256sum /boot/efi/EFI/tools/ITEFW.bin
```

**2. Keys.** The keyboard is `event3` on this machine. Key pressed `value 1`, released `value 0`, held `value 2`:

```fish
sudo evtest /dev/input/event3 | grep --line-buffered EV_KEY
```

| Key | Expected | Versions | Confirmed |
|---|---|---|---|
| `<>` | `code 86 (KEY_102ND)` | With ISO/JIS | ISO |
| `ù`, `]` on JIS | `code 43 (KEY_BACKSLASH)` | With ISO/JIS | ISO, JIS |
| Yen | `code 124 (KEY_YEN)` | With ISO/JIS | JIS |
| Ro | `code 89 (KEY_RO)` | With ISO/JIS | JIS |
| Muhenkan | `code 94 (KEY_MUHENKAN)` | With ISO/JIS | JIS |
| Henkan | `code 92 (KEY_HENKAN)` | With ISO/JIS | JIS |
| Katakana/Hiragana | `code 93 (KEY_KATAKANAHIRAGANA)` | With ISO/JIS | JIS |
| Hankaku/Zenkaku | `code 41 (KEY_GRAVE)` | All | JIS |
| Physical Fn | `code 29 (KEY_LEFTCTRL)` | With swap | ISO, JIS |
| Physical L-Ctrl | No line, acts as Fn | With swap | Yes |
| Back | `code 158 (KEY_BACK)` | `all-keys` | ISO, JIS |
| Forward | `code 159 (KEY_FORWARD)` | `all-keys` | ISO, JIS |
| ThinkVantage | `code 183 (KEY_F13)` | `all-keys` | ISO |

`KEY_GRAVE` on Hankaku is correct: the `jp` layout interprets it. F13 is assigned in KDE.

**3. Fn release**, `all-keys` only: press Fn, then F2, release Fn first and then F2. Nothing must stay pressed. Confirmed on the board.

**4. Fn combinations**, derived from the firmware. All confirmed working on the board:

| Combination | Expected |
|---|---|
| Fn + Up / Down / Left / Right | `KEY_STOPCD`, `KEY_PLAYPAUSE`, `KEY_PREVIOUSSONG`, `KEY_NEXTSONG` |
| Fn + F7 | `KEY_LEFTMETA` + `KEY_P` |
| Fn + Space | `KEY_LEFTMETA` + `KEY_S` |
| Fn + F4 | `KEY_SLEEP`: may suspend the machine |
| Fn + ScrLk | `KEY_NUMLOCK`: press it twice, with Num Lock on some letters become numbers |
| Fn + PrtSc | Alt+SysRq: do not add other keys |
| Fn + F3, F5, F8, F9, F12, PgUp, Home, End | No scancode from the firmware, function to be assessed |

## Going back

If the EC boots but something is wrong, repeat the port check and flash a working version:

```
ifu.efi X210SWAP.BIN 128
ifu.efi V040.BIN 128
```

The first command goes back to the version without added code, the second to the original. If the EC does not boot, recovery is needed ([6.6](../docs/6-hardware-and-recovery.md#66-brick-and-recovery), [`RECOVERY.md`](../RECOVERY.md)).

## Flash history

All done on 2026-11-05 with `ifu`, from the ESP.

| Order | File | Result |
|---|---|---|
| 1 | `EC0416.BIN` over `V0.4.0` | Succeeded. `ù` still missing: the matrix is the same |
| 2 | `EC-V0.4.0-iso-jis.bin` | Succeeded. ISO keyboard working, the recomputed CRC does not block boot |
| 3 | `EC-V0.4.0-iso-jis-fn-ctrl-swap.bin` | Succeeded. Swap working, so the Fn line and contact 36 are connected |
| 4 | `EC-V0.4.0-all-keys.bin` | Succeeded. The added code runs, keys confirmed on ISO and JIS, Fn release and Fn combinations confirmed |

The results were reported after testing on the board. None of these flashes has a dump with a recorded hash yet.
