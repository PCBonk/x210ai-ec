# IT5570 EC firmware — Fn key handling and Fn ↔ left Ctrl swap

> **Historical report, 2026-10-17/18.** Kept as a record. It analyses the old vendor build `MTLH-NB06_E03-250322.BIN` (`V0.3.2`), not the `V0.4.0` firmware on the board, and several conclusions were later revised: the chip is an IT5571; Fn is **not** in the matrix but on a GPIO pin (GPH7); the image **does** have a CRC at `0x4A-0x4B`. Current analysis: [`docs/1-firmware-dump.md`](../../docs/1-firmware-dump.md) and [`docs/2-software-flashing.md`](../../docs/2-software-flashing.md). Addresses below refer to that old build.

Analysis of 17–18/10/2026. Firmware analysed: `MTLH-NB06_E03-250322.BIN`.

This document explains how the Embedded Controller (EC) firmware handles the keyboard and the Fn key, and describes the full procedure to swap Fn and left Ctrl. The procedure is written so it can be repeated on a future release of the same firmware: the scripts locate the tables through **code signatures**, not fixed addresses.

> ⚠️ **Warning.** Rewriting the EC firmware is risky. If the image is wrong or the flash is interrupted, the laptop may never power on again (no power-on, no charging), and recovering it needs an external SPI/ITE programmer. Always keep the original image and a way to write it back.

---

## Contents

1. [Summary](#1-summary)
2. [Files in the directory](#2-files-in-the-directory)
3. [Firmware architecture](#3-firmware-architecture)
4. [Path of a key, from the matrix to the PC](#4-path-of-a-key-from-the-matrix-to-the-pc)
5. [Table formats](#5-table-formats)
6. [Fn key handling](#6-fn-key-handling)
7. [Matrix of this release (V0.3.2)](#7-matrix-of-this-release-v032)
8. [Modification procedure: Fn ↔ left Ctrl swap](#8-modification-procedure-fn--left-ctrl-swap)
9. [Applying the procedure to a future release](#9-applying-the-procedure-to-a-future-release)
10. [Risks, checks and recovery](#10-risks-checks-and-recovery)
11. [Appendix A — script `find_tables.py`](#appendix-a--find_tablespy)
12. [Appendix B — script `swap_fn_ctrl.py`](#appendix-b--swap_fn_ctrlpy)
13. [Appendix C — script `read_last_key.py`](#appendix-c--read_last_keypy)
14. [Appendix D — 8051 disassembler `d51.py`](#appendix-d--d51py)
15. [Appendix E — quick reference (V0.3.2 addresses)](#appendix-e--quick-reference-v032-addresses)

---

## 1. Summary

- The firmware is an **ITE IT5570** EC (8051 CPU) with the standard ITE kernel (`ITE EC-V14.6`), project `MTLH-NB06`, version `V0.3.2`.
- The Fn key is an **internal modifier**: it sends no scancode to the PC. It sets bit 6 of the keyboard state byte (internal RAM `0x29`), and the Fn tables use that bit to choose the alternative code of some keys.
- In the matrix Fn must appear with internal code **`0x8E`**, while left Ctrl has code **`0x8C`**.
- **In V0.3.2 no matrix cell contains `0x8E`.** The Fn bit can never become 1, so the Fn layer handled by the EC is inactive. The physical Fn key either lands on an empty cell or is not connected to the matrix.
- The swap is done by **changing 2 bytes** of the matrix table:
  - in the left Ctrl cell, `0x8C` becomes `0x8E` (the key becomes Fn);
  - in the physical Fn cell, `0x00` (or `0x8E` in a release where Fn is mapped) becomes `0x8C` (the key becomes Ctrl).
- The image has no checksum to update.
- Missing data: **the position (KSI row, KSO column) of the physical Fn**. It is found by reading the last pressed cell from the EC (section 8.2).

## 2. Files in the directory

| File | What it is |
|---|---|
| `MTLH-NB06_E03-250322.BIN` | EC firmware image, 128 KiB (131072 bytes). Useful data up to `0x18132`, the rest is `0xFF`. |
| `ifu.efi` | ITE flasher for UEFI (EDK2 application, x86-64). Computes and prints a checksum of the file ("EC file %s checksum : %04X") and checks that the size passed matches. |
| `fe.nsh` | UEFI Shell script: `ifu.efi MTLH-NB06_E03-250322.BIN 128`. The last parameter is the size in KiB. |
| `IT5570_A_V0.3.1_U.pdf` | ITE IT5570 datasheet: registers, GPIO, pinout. |

## 3. Firmware architecture

### 3.1 CPU and memory

- **8051 CPU** with code banking:
  - `0x0000–0x7FFF`: common area, always visible;
  - `0x8000–0xFFFF`: banked window. Bank 0 = file offset `0x8000–0xFFFF`, bank 1 = offset `0x10000–0x17FFF`, and so on. The bank is selected with bits P1.0–P1.2.
- Calls between banks go through **trampolines** in the common area, of the form `mov dptr,#dest ; ajmp 0x2800`, where `0x2800`, `0x2814`, … are the bank selectors (`0x2800` = bank 0). All the keyboard routines and tables are in the common area or in bank 0, so **file offset = 8051 address**.
- **XDATA** (external memory, read with `movx`):
  - `0x0000–0x0FFF`: firmware working RAM;
  - `0x0400–0x04FF`: **the EC's ACPI RAM space**, i.e. the host's ACPI commands 0x80/0x81 read and write here (routines at `0xDB8C`/`0xDB9F`);
  - `0x1000–0x2FFF`: hardware registers (`0x1500` PM/ACPI channel, `0x1600` GPIO, …).
- **Internal RAM (IRAM)**: `0x20–0x2F` bit-addressable, `0x80–0xFF` indirect only (`@r0`/`@r1`).
- Keil C51 compiler: indirect calls via `0x5A32`/`0x5AA2` and 3-byte generic pointers (`FF hh ll` = code memory).

### 3.2 Registers and variables used by the keyboard

| Location | Meaning |
|---|---|
| IRAM `0x29` | **Modifier state byte** (`Scanner_State`). Bits: 0 NumLock, 1 left Shift, 2 right Shift, 3 Alt, 4 Ctrl, 5 Overlay, **6 Fn**. As a bit address: `29h.6` = bit `0x4E`. |
| IRAM `0xBC` | Working copy of `0x29`, taken at the start of processing each key and written back to `0x29` at the end. |
| XDATA `0x0027–0x0028` | Pointer (high, low) to the main matrix in code memory. |
| XDATA `0x0029–0x002A` | Pointer to the extended matrix (columns KSO16+). |
| XDATA `0x0826` | Event cell: high nibble = KSO, bits 0–2 = KSI. |
| XDATA `0x0827` | Event type (press / repeat / release). |
| XDATA `0x0828–0x0829` | Code being processed and event type. |
| XDATA `0x00E0–0x00EF` | Per-key bitmap that inverts Fn (section 6.3), cleared at boot. |
| XDATA `0x00FA` / `0x00FB` | **Last scanned cell**: KSI / KSO. Written for every event, empty cells included. For the extended matrix: KSO + 16. |
| XDATA `0x00FC` | Scan capture mode marker (`0x33`), active if XDATA `0x00FF` bit 6 = 1. |
| XDATA `0x1601` | GPIO port A data register (GPDRA). Bit 6 is pin GPA6/PWM6. |

## 4. Path of a key, from the matrix to the PC

```
KSO/KSI hardware scan
        │  (event in XDATA 0x826/0x827)
        ▼
0x8C85  scan_to_code
        index = (KSI << 4) | KSO
        code = MOVC [matrix + index]                  ← 8×16 table
        lcall 0xB658 → XDATA 0xFA = KSI, 0xFB = KSO   ← "last cell"
        ▼
0x8D77  process_code(code, event)
        OEM hooks 0xB64C / 0xB655 (empty)
        IRAM 0xBC ← IRAM 0x29                         ← copies the modifier state
        ├─ code ≥ 0xE0 → Fn pair table (0x31A3): [normal, Fn]
        │                choice = Fn_active XOR key_bit (0x8CFA)
        ├─ 0x9C ≤ code < 0xE0 → table 0x3140 (flag + pointer)
        │                flag 0x20: [normal, Fn]
        │                flag 0x30: [normal, NumLock, Fn, Fn+NumLock]
        └─ otherwise code unchanged
        ▼
0x8E41  emit(code)
        ├─ code < 0x80 → direct Set 2 scancode (handler 0)
        └─ code ≥ 0x80 → SS2 table (0x31BD)[code & 0x7F] = (data, handler)
                         handler → table 0x26FA → function
        ▼
IRAM 0x29 ← IRAM 0xBC                                 ← stores the modifier state
```

The extended matrix (KSO16 and up) follows a parallel path: `0x9C81`, index = KSI×3 + (KSO−16), same `process_code`.

## 5. Table formats

### 5.1 Main matrix (`0x3010` in V0.3.2)

- 128 bytes = 8 rows (KSI 0–7) × 16 columns (KSO 0–15), index = `KSI*16 + KSO`.
- Values:

| Value | Meaning |
|---|---|
| `0x00` | Empty cell, ignored. |
| `0x01–0x7F` | PS/2 Set 2 scancode sent directly (e.g. `0x1C` = A). |
| `0x80–0x9B` | Special code resolved by the SS2 table (modifiers, E0 keys, etc.). |
| `0x9C–0xDF` | Key with variants, through table `0x3140`. |
| `0xE0–0xFF` | Key with a normal/Fn pair, through table `0x31A3`, with per-key memory of the Fn state. |

### 5.2 Extended matrix (`0x3090` in V0.3.2)

24 bytes = 8 KSI × 3 extra columns. In V0.3.2 it is **all zero**.

### 5.3 SS2 table (`0x31BD`): codes `0x80–0xFF`

Each entry is 2 bytes, `[data, handler]`, and entry n corresponds to code `0x80 + n`. The handlers are generic pointers in table `0x26FA`, 3 bytes each:

| Handler | Address | Function |
|---|---|---|
| 0 | `0x8F82` | Sends scancode `data`. |
| 1 | `0x9010` | Sends `E0` + `data`. |
| 2 | `0x9127` | (special keys with sequences, not used here) |
| 3 | `0x9196` | (not used here) |
| 4 | `0x91DA` | Pause / Break / PrtSc, with sequences from tables `0x272B`/`0x2734`. |
| 5 | `0x923C` | **Modifier**: `data` = bit mask in the state byte. On press ORs, on release AND NOTs, and sends the Shift/Alt/Ctrl prefixes. |
| 6 | `0x92B5` | Modifier with E0 prefix (right Alt, right Ctrl). |
| 7 | `0x8FD6` | **Hotkey**: `data` = index in the hotkey table `0x30A8`. |

Important entries:

| Code | Entry | Meaning |
|---|---|---|
| `0x88` | `02 / h5` | Left Shift |
| `0x89` | `04 / h5` | Right Shift |
| `0x8A` | `08 / h5` | Left Alt |
| `0x8B` | `08 / h6` | Right Alt |
| **`0x8C`** | **`10 / h5`** | **Left Ctrl** |
| `0x8D` | `10 / h6` | Right Ctrl |
| **`0x8E`** | **`40 / h5`** | **Fn** |
| `0x8F` | `20 / h5` | Overlay |
| `0x82`/`0x83`/`0x84` | `E0 1F` / `E0 27` / `E0 2F` | Left Win / Right Win / Menu |
| `0x94–0x9B` | E0 + … | Home End PgUp PgDn Up Down Left Right |
| `0x9C–0x9F` | E0 + … | Next track, Previous track, Stop, Play |
| `0xA0–0xA2` | E0 + … | Mute, Vol−, Vol+ |
| `0xD0–0xDF` | `n / h7` | HOTKEY 0–15 |

### 5.4 Table `0x3140`: codes `0x9C–0xDF`

Each entry is 3 bytes, `[flag, pointer high, pointer low]`, and entry n corresponds to code `0x9C + n`. The flag says which modifiers the variant depends on:

| Flag bit | State bit | Effect on the index |
|---|---|---|
| 1 | Shift (left or right) | adds a bit |
| 2 | Alt | adds a bit |
| 3 | Ctrl | adds a bit |
| 4 | NumLock | adds a bit |
| 5 | **Fn** (with per-key memory) | adds a bit |

- Flag `0x20` → the pointer points to a pair `[normal, Fn]`.
- Flag `0x30` → the pointer points to 4 bytes `[normal, NumLock, Fn, Fn+NumLock]`. This is the embedded numeric keypad.

The result can itself be a code ≥ `0x80`, which is resolved with the SS2 table.

### 5.5 Fn pair table `0x31A3`: codes `0xE0–0xFF`

Each entry is 2 bytes, `[normal, Fn]`, and entry n corresponds to code `0xE0 + n`. The choice uses function `0x8CFA` (section 6.3).

### 5.6 Hotkey table `0x30A8`

16 generic pointers to trampolines (`0x2D0A`, `0x2D0F`, …), each of which jumps to a function in bank 0 (`0xB5B7`, `0xB5BD`, …). The function receives the event type in `r7`. After each hotkey the firmware compares the two nibbles of IRAM `0x4A` and, if different, calls `0x0B55` (send from buffer).

## 6. Fn key handling

### 6.1 Press and release

1. The matrix returns `0x8E`.
2. `emit` → SS2[`0x0E`] = `40 / handler 5`.
3. Handler 5 (`0x923C`):
   - on **press** does `IRAM[0xBC] |= 0x40` and, if bit 6 is in the mask, jumps to `0xB6D6` ("Fn pressed" hook, empty in V0.3.2);
   - on **release** calls `0xB6D7` ("Fn released" hook, empty) and does `IRAM[0xBC] &= ~0x40`;
   - sends no scancode, because Shift/Alt/Ctrl have prefixes but bit `0x40` does not.
4. At the end of `process_code` the state is written back to IRAM `0x29`.

**Check done:** I searched the whole image for every access to `0x29` and to bit `0x4E` (`setb`/`clr`/`jb`/`jnb 4Eh`, `mov 29h,…`, `orl`/`anl 29h`). Apart from handler 5 there are only the clears at boot (`0x14DD`, `0x25DA`). So **the Fn bit can only be set by a `0x8E` code coming from the matrix.** `process_code` is only called from `0x8CEB` (main matrix) and `0x9CBB` (extended matrix).

### 6.2 Fn layer of V0.3.2

| Key (cell) | Normal | With Fn |
|---|---|---|
| F2, F3, F5, F7, F9, F12 | F key | HOTKEY 1, 2, 4, 6, 8, 11: **empty functions**, the key is not sent |
| **F8** | F8 | **HOTKEY 7 (`0xB5E1`): toggles GPA6** (XDATA `0x1601` bit 6, pin PWM6). Probably the keyboard backlight, not confirmed. |
| Home, End, PgUp, Space | key | HOTKEY 12, 13, 14, 15: empty functions |
| F4 | F4 | Sleep (`E0 3F`) |
| Up / Down / Left / Right arrow | arrow | Stop / Play-Pause / Previous track / Next track |
| PrtSc | `E0 7C` | SysRq (`84`) |
| ScrollLock | ScrLk | NumLock |
| Pause | Pause | Break |
| Ins, Del, Mute, Vol−, Vol+ | key | same (they go through the Fn table only for consistency) |
| F1, F6, F10, F11, PgDn | key | no variant |

The embedded numeric keypad (7 8 9 0 / U I O P / J K L ; / M , . /) exists in table `0x3140` (codes `0x9C–0xAB`), but **is not used**: in the matrix those keys have their plain scancodes.

### 6.3 Per-key memory of the Fn state (`0x8CFA`)

For codes ≥ `0x9C` the function `0x8CFA` computes `i = code − 0x9C` and reads bit `i % 8` of the XDATA byte `0x00E0 + i/8`. It returns:

```
Fn_variant = (bit 6 of IRAM[0xBC]) XOR bitmap[i]
```

The bitmap is cleared at boot (`0x8CEF`) and I found no code in the firmware that writes it. So it works as an "invert Fn on this key" mask (a kind of per-key Fn-Lock). But the bitmap is not in the ACPI space `0x400–0x4FF`, so the host cannot set it with the standard commands.

## 7. Matrix of this release (V0.3.2)

Output of `find_tables.py` (Appendix A):

```
Header: ITE EC-V14.6 | project: MTLH-NB06$V0.3.2$
Matrix pointer init @0xB6BE -> matrix 0x3010, extended 0x3090
Code table 0x80+ @0x31BD (referenced from 0x8E6C)
Fn pair table codes 0xE0+ @0x31A3
Code table 0x9C+ @0x3140
Handler table @0x26FA, hotkey table @0x30A8
Modifier state: IRAM 0x29 (working copy 0xBC); Fn = bit6
Last cell: KSI -> XDATA 0xFA, KSO -> XDATA 0xFB

Matrix (row = KSI, column = KSO; "X|Fn:Y" = key with Fn variant)
KSI0: 0:` | 1:F1 | 2:F2|Fn:HOTKEY1 | 3:5 | 4:6 | 5:= | 6:F8|Fn:HOTKEY7 | 7:- | 8:F9|Fn:HOTKEY8 | 9:Ins|Fn:Ins | 10:Del|Fn:Del | 11:PgUp|Fn:HOTKEY14 | 12:Home|Fn:HOTKEY12 | 15:Ctrl
KSI1: 0:1 | 1:2 | 2:3 | 3:4 | 4:7 | 5:8 | 6:9 | 7:0 | 8:F10 | 9:F12|Fn:HOTKEY11 | 10:F11 | 11:PgDn | 12:End|Fn:HOTKEY13 | 13:PrtSc|Fn:SysRq
KSI2: 0:Q | 1:W | 2:E | 3:R | 4:U | 5:I | 6:O | 7:P | 10:Vol-|Fn:Vol- | 11:LWin | 13:ScrLk|Fn:NumLk
KSI3: 0:Tab | 1:Caps | 2:F3|Fn:HOTKEY2 | 3:T | 4:Y | 5:] | 6:F7|Fn:HOTKEY6 | 7:[ | 8:Bksp | 10:Vol+|Fn:Vol+ | 14:LShift
KSI4: 0:A | 1:S | 2:D | 3:F | 4:J | 5:K | 6:L | 7:; | 8:\ | 10:Mute|Fn:Mute | 11:Menu
KSI5: 0:Esc | 2:F4|Fn:Sleep | 3:G | 4:H | 5:F6 | 7:' | 8:F5|Fn:HOTKEY4 | 12:Up|Fn:Stop | 13:Alt
KSI6: 0:Z | 1:X | 2:C | 3:V | 4:M | 5:, | 6:. | 8:Enter | 12:Pause|Fn:Break | 14:RShift | 15:RCtrl
KSI7: 3:B | 4:N | 7:/ | 8:Space|Fn:HOTKEY15 | 9:Right|Fn:Next | 10:Down|Fn:Play | 12:Left|Fn:Prev | 13:RAlt
Extended matrix (KSO16-18): all empty

Left Ctrl (0x8C): ['KSI0 KSO15 @0x301F']
Fn (0x8E): NOT PRESENT in the matrix
Code 0x8E in table 0x80+: Fn | 0x8C: Ctrl
Empty cells: 0/13 0/14 1/14 1/15 2/8 2/9 2/12 2/14 2/15 3/9 3/11 3/12 3/13 3/15 4/9 4/12 4/13 4/14 4/15 5/1 5/6 5/9 5/10 5/11 5/14 5/15 6/7 6/9 6/10 6/11 6/13 7/0 7/1 7/2 7/5 7/6 7/11 7/14 7/15

Hotkeys (Fn+key), targets:
  HOTKEY0  trampoline 0x2D0A -> function 0xB5B7
  HOTKEY1  trampoline 0x2D0F -> function 0xB5BD
  HOTKEY2  trampoline 0x2D14 -> function 0xB5C3
  HOTKEY3  trampoline 0x2D19 -> function 0xB5C9
  HOTKEY4  trampoline 0x2D1E -> function 0xB5CF
  HOTKEY5  trampoline 0x2D23 -> function 0xB5D5
  HOTKEY6  trampoline 0x2D28 -> function 0xB5DB
  HOTKEY7  trampoline 0x2D2D -> function 0xB5E1
  HOTKEY8  trampoline 0x2D32 -> function 0xB5F8
  HOTKEY9  trampoline 0x2D37 -> function 0xB5FE
  HOTKEY10 trampoline 0x2D3C -> function 0xB604
  HOTKEY11 trampoline 0x2D41 -> function 0xB60A
  HOTKEY12 trampoline 0x2D46 -> function 0xB610
  HOTKEY13 trampoline 0x2D4B -> function 0xB616
  HOTKEY14 trampoline 0x2D50 -> function 0xB61C
  HOTKEY15 trampoline 0x2D55 -> function 0xB622
```

Reading: `KSIr: c:Name`, where `c` is the KSO column. `X|Fn:Y` = key with Fn variant.

- **Left Ctrl: KSI 0, KSO 15, file offset `0x301F`.**
- **Fn (`0x8E`): absent.** The physical Fn key is in one of the empty cells listed, or is not connected to the matrix.

## 8. Modification procedure: Fn ↔ left Ctrl swap

### 8.1 What changes

| Physical key | Before | After |
|---|---|---|
| Left Ctrl | Ctrl (`0x8C`) | Fn (`0x8E`): enables the Fn layer of section 6.2 |
| Fn | nothing (empty cell) | full left Ctrl (`0x8C`) |

Consequences to know:

- With the new Fn held, F2/F3/F5/F7/F9/F12/Home/End/PgUp/Space **send nothing**, because they go to empty hotkeys. Fn+F8 toggles GPA6.
- Right Ctrl (`0x8D`) does not change.
- Ctrl+… shortcuts are done with the key in the Fn position.

### 8.2 Step 1 — find the cell of the physical Fn key

The firmware writes the row and column of **every** event to XDATA `0x00FA`/`0x00FB`, empty cells included. These two locations are not in the ACPI space, so they have to be read through the ITE Super I/O **I2EC** debug interface (ports `0x2E`/`0x2F`, sometimes `0x4E`/`0x4F`).

On Linux, on the laptop to be modified:

```bash
# 1. press and release ONLY the Fn key
# 2. right after:
sudo python3 read_last_key.py
# expected result, e.g.: "last cell: KSI=7 KSO=14"
```

Checks:

1. Press a known key (e.g. `A` = KSI 4, KSO 0) and check that the script reads it correctly. This confirms that I2EC works.
2. Press Fn and note KSI/KSO.
3. Check that the cell is among the **empty cells** of section 7.

Special cases:

- Answer `FF FF` → I2EC is disabled or the ports are different. Try changing `0x2E`/`0x2F` to `0x4E`/`0x4F` in the script.
- The values do not change when you press Fn → Fn is not connected to the matrix (e.g. it is on a GPIO). The swap as described is **not possible**, and you would have to find the GPIO and add code. *(This turned out to be the case: Fn is on GPH7, see [docs 1.4](../../docs/1-firmware-dump.md#14-keyboard-iso-and-jis).)*
- KSO ≥ 16 → Fn is in the extended matrix. Change the byte `extended_matrix + KSI*3 + (KSO-16)` (the swap script only handles the main matrix).
- Alternative without I2EC: the EC's debug serial port prints `[SCN]KSO:%d, KSI:%d` for every key (`[SCN]Et KSO…` for extended ones).
- Alternative without I2EC or serial: a test build where every empty cell has a different, harmless scancode (e.g. F13–F24, Set 2 `0x08 0x10 0x18 0x20 0x28 0x30 0x38 0x40 0x48 0x50 0x57 0x5F`), read with `evtest`/`showkey -s`. Requires two flashes.

### 8.3 Step 2 — generate the modified image

```bash
python3 swap_fn_ctrl.py MTLH-NB06_E03-250322.BIN MTLH-NB06_FNSWAP.BIN <KSI> <KSO>
```

The script:

1. checks the `ITE EC-V` header;
2. finds the matrix through the signature of the init routine (not a fixed address);
3. checks that `0x8C` appears exactly once and that the given cell is empty;
4. writes `0x8E` to the Ctrl cell and `0x8C` to the Fn cell;
5. prints the 2 changed bytes and the 16-bit sum of the file.

If a future release already maps Fn (`0x8E` present), just run it **without** KSI/KSO: it swaps the two existing bytes.

Checking the result:

```bash
cmp -l MTLH-NB06_E03-250322.BIN MTLH-NB06_FNSWAP.BIN
# there must be exactly 2 lines (1-based decimal offset, octal values):
#   12320 214 216      ← 0x301F: 0x8C → 0x8E
#   <off>   0 214      ← Fn cell: 0x00 → 0x8C
python3 find_tables.py MTLH-NB06_FNSWAP.BIN | grep -E "Left Ctrl|Fn \(0x8E\)"
```

### 8.4 Step 3 — flash

1. Copy to a FAT32 stick: `ifu.efi`, the modified image, the **original** image and one `.nsh` script for each:
   - `fe_swap.nsh`: `ifu.efi MTLH-NB06_FNSWAP.BIN 128`
   - `fe_orig.nsh`: `ifu.efi MTLH-NB06_E03-250322.BIN 128` (the original `fe.nsh`)
2. Connect the charger and make sure the battery is charged. Start the UEFI Shell and run `fe_swap.nsh`.
3. The checksum printed by `ifu` must change from the original. I did not verify which algorithm `ifu` uses, so the sum printed by `swap_fn_ctrl.py` is only an indicative reference.
4. Do not interrupt the flash. At the end the EC restarts, the laptop usually powers off completely, and you may need to remove and reconnect power.

### 8.5 Step 4 — test

1. `evtest` / `showkey -s`: the key in the Fn position must generate `KEY_LEFTCTRL` (scancode `1d`).
2. The physical Ctrl key alone must generate nothing.
3. Physical Ctrl + Up → media Stop; physical Ctrl + F4 → Sleep (careful: it really suspends).
4. Check that right Ctrl, Shift and Alt work as before.

## 9. Applying the procedure to a future release

### 9.1 Automatic procedure

```bash
python3 find_tables.py NEW.BIN
```

The script looks for 9 code signatures, each of which must appear **only once**:

| # | What it finds | Signature (bytes, `..` = variable address) | 8051 instructions |
|---|---|---|---|
| 1 | Matrix pointers | `90 00 27 74 HH F0 A3 74 LL F0 90 00 29 74 HH F0 A3 74 LL F0 22` | `mov dptr,#0027h; mov a,#HH; movx…` (init) |
| 2 | Matrix read | `90 00 27 E0 FC A3 E0 2F F5 82 E4 3C F5 83 E4 93` | confirms index `(KSI<<4)\|KSO` |
| 3 | SS2 table | `90 .. 93 FE EF A3 93` | `mov dptr,#SS2; movc; …; inc dptr; movc` |
| 4 | E0 Fn pairs | `90 08 2A E0 90 .. 80` | `mov dptr,#082Ah; movx; mov dptr,#E0T; sjmp` |
| 5 | 9C table | `75 F0 03 90 .. 12` | `mov b,#3; mov dptr,#T9C; lcall` |
| 6 | Handler table | `EC 75 F0 03 A4 24 LL F5 82 E4 34 HH F5 83 12` | `mul ab; add a,#LL; …; addc a,#HH` |
| 7 | Hotkey table | `CE EF CE CF ED CF 75 F0 03 EE 90 .. 12` | handler 7 entry |
| 8 | Keyboard state | `78 .. A6 ..` | `mov r0,#BCh; mov @r0,29h` |
| 9 | Last cell | `90 08 28 E0 90 00 FA F0 90 08 29 E0 90 00 FB F0` | write to XDATA `0xFA`/`0xFB` |

Then check in the output:

1. **Header / project**: must be an IT5570 / `MTLH-NB06`.
2. **`Code 0x8E … : Fn | 0x8C: Ctrl`**: if these codes still have that meaning in SS2, the values to write stay `0x8E`/`0x8C`. Otherwise look in the SS2 table for the entry with handler 5 and mask `0x40` (Fn) and the one with handler 5 and mask `0x10` (left Ctrl), and use their codes.
3. **`Fn (0x8E)`**: if it is now present, the new release maps Fn and the position can be read directly from there.
4. **Matrix**: it must contain sensible keys (letters, F1–F12). If it is nonsense, signature 1 hit a false positive.

If Fn is present: `swap_fn_ctrl.py NEW.BIN OUT.BIN`. Otherwise: step 8.2 and then `swap_fn_ctrl.py NEW.BIN OUT.BIN KSI KSO`.

### 9.2 If a signature is not found (manual analysis)

The compiler may change register allocation or instruction order. This is how to find each element by hand:

1. **Matrix (data heuristic)**: look for a 128-byte window with many Set 2 letter scancodes (`1C 32 21 23 24 2B 34 33 43 3B 42 4B 3A 31 44 4D 15 2D 1B 2C 3C 2A 1D 22 35 1A`). The matrix has practically all 26 letters. Note: the Set2→Set1 translation table (`FF 43 41 3F 3D 3B 3C 58 64 44 42 40 3E 0F 29 59…`, at `0x0D2C` in V0.3.2) also gives many hits, but it has a recognisable shape and must not be confused with it. Right after the matrix (128 bytes) the extended matrix starts (24 bytes).
   ```python
   L=set(b'\x1c\x32\x21\x23\x24\x2b\x34\x33\x43\x3b\x42\x4b\x3a\x31\x44\x4d\x15\x2d\x1b\x2c\x3c\x2a\x1d\x22\x35\x1a')
   for i in range(len(d)-128):
       if len(L & set(d[i:i+128])) >= 24: print(hex(i))
   ```
2. **SS2 table**: the other tables usually come right after the matrix. It is recognised by the initial sequence `83 00 5A 01 1F 01 27 01 2F 01 37 01 3F 01 5E 01` (F7, KPEnter, LWin, RWin, Menu, Power, Sleep, Wake) followed by `02 05 04 05 08 05 08 06 10 05 10 06 40 05 20 05` (the modifiers: the pair `40 05` is Fn, at index 0x0E → code `0x8E`).
3. **E0 Fn pair table**: look for pairs `[normal scancode, Fn code]`. In V0.3.2 it starts with `C3 C1 7E 77 91 92 0C 86`.
4. **9C table**: 3-byte entries starting with `30 30 DE 30 30 E2 …` (flag `0x30` and pointers increasing by 4) and then `20 31 1E 20 31 20 …` (flag `0x20`, step 2).
5. **State byte**: look for `78 BC` (`mov r0,#BCh`) in the keyboard routines. The copy `A6 xx` gives the IRAM address of the state.
6. **Disassemble**: `python3 d51.py NEW.BIN <start> <end>` (Appendix D). The disassembler is linear: in the middle of data it can lose alignment, so always start from the beginning of a function (after a `ret` `22` or from an `lcall` target). To find who uses an address, search for `90 HH LL` (`mov dptr,#HHLL`). For cross-bank calls look for the trampolines `90 HH LL 01 00` (`mov dptr; ajmp 2800`).

### 9.3 Things to recheck on a new release

- That the **physical Fn** is still on the same cell (normally yes, because it depends on the keyboard wiring, not on the firmware). If the vendor added `0x8E` to the matrix, that is the confirmation.
- That **left Ctrl** is still `0x8C` and appears only once.
- That the **Fn hooks** (`0xB6D6`/`0xB6D7` in V0.3.2) and the hotkey functions still behave the same: if they now do something (brightness, Wi-Fi, …), the Fn layer will be more useful.
- That `ifu.efi` still accepts the file: same size (128 KiB) and parameter `128` in the `.nsh` script.

## 10. Risks, checks and recovery

- **Minimal change**: only 2 data bytes in a constant table change, not the code. If the values are valid codes, the risk of the change itself is low. The real risk is the **flash process**.
- **Ghost cells**: do not fill all the empty cells with Ctrl "to be safe". A keyboard without diodes, with certain three-key combinations, triggers non-existent cells (ghosting), and that would produce unintended Ctrl presses.
- **Recovery**: always keep `fe_orig.nsh` and the original image on the stick. If the EC no longer boots, you need an ITE-compatible external programmer (e.g. through the ITE/SMBus debug interface) or a rewrite of the flash chip. *(Current plan: [`RECOVERY.md`](../../RECOVERY.md).)*
- **`read_last_key.py`** accesses the I/O ports directly as root. It only reads (it only writes the Super I/O index registers), but it is still direct hardware access: only use it on the right laptop.
- **Unverified assumptions**: the function of GPA6 (maybe the backlight), the `ifu` checksum algorithm, and whether I2EC is enabled on this laptop.

---

## Appendix A — `find_tables.py`

Locates the tables and decodes the matrix. Changes nothing.

```python
#!/usr/bin/env python3
"""Locates the keyboard tables in an ITE EC firmware (8051 kernel).

Usage: python3 find_tables.py FIRMWARE.BIN
Changes nothing: prints addresses, decoded matrix, position of
Fn / left Ctrl, empty cells and Fn layer.
"""
import re
import sys

d = open(sys.argv[1], 'rb').read()


def find(name, pattern, group=1):
    """Searches for a signature (regex on bytes); it must appear exactly once."""
    hits = list(re.finditer(pattern, d, re.S))
    if len(hits) != 1:
        sys.exit('SIGNATURE "%s": %d hits (expected 1) -> manual analysis' % (name, len(hits)))
    return hits[0]


def w(m, g):
    b = m.group(g)
    return b[0] << 8 | b[1]


print('Header:', d[0x50:0x5C].decode(errors='replace'),
      '| project:', (re.search(rb'[A-Z0-9-]{4,}\$V[0-9.]+\$', d) or [b'?'])[0].decode())

# 1. Pointers to the main matrix (XDATA 0x27/28) and to the extended one (0x29/2A)
m = find('matrix init',
         rb'\x90\x00\x27\x74(.)\xf0\xa3\x74(.)\xf0\x90\x00\x29\x74(.)\xf0\xa3\x74(.)\xf0\x22')
MATRIX = m.group(1)[0] << 8 | m.group(2)[0]
EXT = m.group(3)[0] << 8 | m.group(4)[0]
print('Matrix pointer init @0x%04X -> matrix 0x%04X, extended 0x%04X' % (m.start(), MATRIX, EXT))

# 2. Matrix read: index = (KSI<<4)|KSO
find('matrix lookup', rb'\x90\x00\x27\xe0\xfc\xa3\xe0\x2f\xf5\x82\xe4\x3c\xf5\x83\xe4\x93')

# 3. Special code table 0x80-0xFF (2 bytes: data, handler number)
m = find('ss2 table 0x80+', rb'\x90(..)\x93\xfe\xef\xa3\x93')
SS2 = w(m, 1)
print('Code table 0x80+ @0x%04X (referenced from 0x%04X)' % (SS2, m.start()))

# 4. Fn pair table for codes 0xE0+ (normal, with Fn)
m = find('E0 Fn table', rb'\x90\x08\x2a\xe0\x90(..)\x80')
E0T = w(m, 1)
print('Fn pair table codes 0xE0+ @0x%04X' % E0T)

# 5. Code table 0x9C-0xDF (3 bytes: flag, pointer)
m = find('9C table', rb'\x75\xf0\x03\x90(..)\x12')
T9C = w(m, 1)
print('Code table 0x9C+ @0x%04X' % T9C)

# 6. Handler table (Keil generic pointers, 3 bytes) and hotkey table
m = find('handler table', rb'\xec\x75\xf0\x03\xa4\x24(.)\xf5\x82\xe4\x34(.)\xf5\x83\x12')
HND = m.group(2)[0] << 8 | m.group(1)[0]
m = find('hotkey table', rb'\xce\xef\xce\xcf\xed\xcf\x75\xf0\x03\xee\x90(..)\x12')
HOT = w(m, 1)
print('Handler table @0x%04X, hotkey table @0x%04X' % (HND, HOT))

# 7. Keyboard state byte (copy IRAM 0x29 -> 0xBC)
m = find('keyboard state', rb'\x78(.)\xa6(.)')
print('Modifier state: IRAM 0x%02X (working copy 0x%02X); Fn = bit6'
      % (m.group(2)[0], m.group(1)[0]))

# 8. Recording of the last pressed cell (XDATA 0xFA/0xFB)
m = find('last cell', rb'\x90\x08\x28\xe0\x90\x00(.)\xf0\x90\x08\x29\xe0\x90\x00(.)\xf0')
print('Last cell: KSI -> XDATA 0x%02X, KSO -> XDATA 0x%02X' % (m.group(1)[0], m.group(2)[0]))

# --- Decoding ---------------------------------------------------------------
S2 = {0x76: 'Esc', 0x05: 'F1', 0x06: 'F2', 0x04: 'F3', 0x0C: 'F4', 0x03: 'F5', 0x0B: 'F6',
      0x0A: 'F8', 0x01: 'F9', 0x09: 'F10', 0x78: 'F11', 0x07: 'F12', 0x0E: '`', 0x16: '1',
      0x1E: '2', 0x26: '3', 0x25: '4', 0x2E: '5', 0x36: '6', 0x3D: '7', 0x3E: '8', 0x46: '9',
      0x45: '0', 0x4E: '-', 0x55: '=', 0x66: 'Bksp', 0x0D: 'Tab', 0x15: 'Q', 0x1D: 'W',
      0x24: 'E', 0x2D: 'R', 0x2C: 'T', 0x35: 'Y', 0x3C: 'U', 0x43: 'I', 0x44: 'O', 0x4D: 'P',
      0x54: '[', 0x5B: ']', 0x5D: '\\', 0x58: 'Caps', 0x1C: 'A', 0x1B: 'S', 0x23: 'D',
      0x2B: 'F', 0x34: 'G', 0x33: 'H', 0x3B: 'J', 0x42: 'K', 0x4B: 'L', 0x4C: ';', 0x52: "'",
      0x5A: 'Enter', 0x1A: 'Z', 0x22: 'X', 0x21: 'C', 0x2A: 'V', 0x32: 'B', 0x31: 'N',
      0x3A: 'M', 0x41: ',', 0x49: '.', 0x4A: '/', 0x29: 'Space', 0x61: '<>', 0x77: 'NumLk',
      0x7E: 'ScrLk', 0x84: 'SysRq', 0x7C: 'KP*', 0x7B: 'KP-', 0x79: 'KP+', 0x83: 'F7'}
E0N = {0x1F: 'LWin', 0x27: 'RWin', 0x2F: 'Menu', 0x37: 'Power', 0x3F: 'Sleep', 0x5E: 'Wake',
       0x5A: 'KPEnter', 0x6C: 'Home', 0x69: 'End', 0x7D: 'PgUp', 0x7A: 'PgDn', 0x75: 'Up',
       0x72: 'Down', 0x6B: 'Left', 0x74: 'Right', 0x4D: 'Next', 0x15: 'Prev', 0x3B: 'Stop',
       0x34: 'Play', 0x23: 'Mute', 0x32: 'Vol-', 0x21: 'Vol+', 0x70: 'Ins', 0x71: 'Del',
       0x7C: 'PrtSc', 0x4A: 'KP/', 0x48: 'Mail', 0x10: 'WWW', 0x3A: 'Home*', 0x2B: 'Calc'}
MODS = {0x02: 'LShift', 0x04: 'RShift', 0x08: 'Alt', 0x10: 'Ctrl', 0x20: 'Overlay', 0x40: 'Fn'}


def ss2(c):
    """Name of a 0x80-0xFF code according to the SS2 table."""
    v, h = d[SS2 + 2 * (c - 0x80)], d[SS2 + 2 * (c - 0x80) + 1]
    if h == 0:
        return S2.get(v, '%02X' % v) if v else '-'
    if h == 1:
        return E0N.get(v, 'E0_%02X' % v)
    if h == 4:
        return ['Pause', 'Break', 'PrtSc'][v] if v < 3 else 'h4_%d' % v
    if h in (5, 6):
        return ('R' if h == 6 else '') + MODS.get(v, 'mod%02X' % v)
    if h == 7:
        return 'HOTKEY%d' % v
    return 'h%d_%02X' % (h, v)


def res(c):
    """Name of a result code (after the Fn tables): <0x80 Set 2, otherwise SS2."""
    return S2.get(c, '%02X' % c) if c < 0x80 else ss2(c)


def name(c):
    if c == 0:
        return ''
    if c < 0x80:
        return S2.get(c, '%02X' % c)
    if c >= 0xE0:
        i = c - 0xE0
        return '%s|Fn:%s' % (res(d[E0T + 2 * i]), res(d[E0T + 2 * i + 1]))
    if c >= 0x9C:
        e = T9C + 3 * (c - 0x9C)
        flag, p = d[e], d[e + 1] << 8 | d[e + 2]
        if flag == 0x20:
            return '%s|Fn:%s' % (res(d[p]), res(d[p + 1]))
        return '%s|Num/Fn:%s' % (res(d[p]), res(d[p + 1]))
    return ss2(c)


print('\nMatrix (row = KSI, column = KSO; "X|Fn:Y" = key with Fn variant)')
fn_cells, ctrl_cells, empty = [], [], []
for ksi in range(8):
    row = []
    for kso in range(16):
        off = MATRIX + ksi * 16 + kso
        c = d[off]
        row.append(name(c))
        if c == 0x8E:
            fn_cells.append((ksi, kso, off))
        if c == 0x8C:
            ctrl_cells.append((ksi, kso, off))
        if c == 0:
            empty.append((ksi, kso))
    print('KSI%d: ' % ksi + ' | '.join('%d:%s' % (k, n) for k, n in enumerate(row) if n))
ext = d[EXT:EXT + 24]
print('Extended matrix (KSO16-18): ' + (' '.join('%02X' % b for b in ext) if any(ext) else 'all empty'))

print('\nLeft Ctrl (0x8C):', ['KSI%d KSO%d @0x%04X' % c for c in ctrl_cells] or 'NOT FOUND')
print('Fn (0x8E):', ['KSI%d KSO%d @0x%04X' % c for c in fn_cells] or 'NOT PRESENT in the matrix')
print('Code 0x8E in table 0x80+:', ss2(0x8E), '| 0x8C:', ss2(0x8C))
print('Empty cells:', ' '.join('%d/%d' % c for c in empty))

print('\nHotkeys (Fn+key), targets:')
for i in range(16):
    e = HOT + 3 * i
    tramp = d[e + 1] << 8 | d[e + 2]
    tgt = d[tramp + 1] << 8 | d[tramp + 2] if d[tramp] == 0x90 else None
    print('  HOTKEY%-2d trampoline 0x%04X -> function 0x%s' % (i, tramp, '%04X' % tgt if tgt else '?'))
```

## Appendix B — `swap_fn_ctrl.py`

Generates the image with Fn and Ctrl swapped. Does not flash.

```python
#!/usr/bin/env python3
"""Generates a copy of the ITE EC firmware with Fn and left Ctrl swapped.

Usage:
  swap_fn_ctrl.py INPUT.BIN OUTPUT.BIN               # if Fn (0x8E) is already in the matrix
  swap_fn_ctrl.py INPUT.BIN OUTPUT.BIN KSI KSO       # if Fn is missing: cell of the physical Fn

Finds the matrix through the signature of the init routine, not a fixed
address, so it also works if a new release moves the tables.
Flashes nothing.
"""
import re
import sys

FN, LCTRL = 0x8E, 0x8C   # ITE internal codes: Fn = modifier 0x40, LCtrl = 0x10

src, dst = sys.argv[1], sys.argv[2]
d = bytearray(open(src, 'rb').read())
assert d[0x50:0x58] == b'ITE EC-V', 'does not look like an ITE EC firmware'

hits = list(re.finditer(
    rb'\x90\x00\x27\x74(.)\xf0\xa3\x74(.)\xf0\x90\x00\x29\x74(.)\xf0\xa3\x74(.)\xf0\x22', d, re.S))
assert len(hits) == 1, 'matrix init signature found %d times: manual analysis needed' % len(hits)
MATRIX = hits[0].group(1)[0] << 8 | hits[0].group(2)[0]
print('matrix @0x%04X' % MATRIX)

cells = d[MATRIX:MATRIX + 128]
ctrl = [i for i, c in enumerate(cells) if c == LCTRL]
fn = [i for i, c in enumerate(cells) if c == FN]
assert len(ctrl) == 1, 'left Ctrl found %d times' % len(ctrl)
ctrl_off = MATRIX + ctrl[0]

if len(sys.argv) == 5:
    ksi, kso = int(sys.argv[3]), int(sys.argv[4])
    assert 0 <= ksi < 8 and 0 <= kso < 16
    assert not fn, 'Fn is already in the matrix: run without KSI/KSO'
    fn_off = MATRIX + ksi * 16 + kso
    assert d[fn_off] == 0x00, 'the given cell is not empty: 0x%02X' % d[fn_off]
else:
    assert len(fn) == 1, 'Fn not present in the matrix: give KSI and KSO of the physical Fn key'
    fn_off = MATRIX + fn[0]

old_ctrl, old_fn = d[ctrl_off], d[fn_off]
d[ctrl_off], d[fn_off] = FN, LCTRL
open(dst, 'wb').write(d)
for off, old, new in ((ctrl_off, old_ctrl, FN), (fn_off, old_fn, LCTRL)):
    i = off - MATRIX
    print('0x%05X (KSI%d KSO%d): %02X -> %02X' % (off, i // 16, i % 16, old, new))
print('16-bit sum of the file (reference only, ifu algorithm not verified): %04X' % (sum(d) & 0xFFFF))
```

## Appendix C — `read_last_key.py`

Reads through I2EC the last scanned cell (XDATA `0xFA`/`0xFB`). Run it as root on the laptop.

```python
#!/usr/bin/env python3
"""Reads (read-only) the last KSI/KSO cell scanned by the IT5570 EC.

On every key event the firmware writes KSI to XDATA 0x00FA and KSO to 0x00FB,
empty cells included. Read through the Super I/O I2EC interface
(ports 0x2E/0x2F). Needs root. Usage: press and release Fn, then run.
"""
import os

fd = os.open('/dev/port', os.O_RDWR)

def outb(port, val):
    os.lseek(fd, port, 0); os.write(fd, bytes([val]))

def inb(port):
    os.lseek(fd, port, 0); return os.read(fd, 1)[0]

def sio(reg, val=None):
    outb(0x2E, 0x2E); outb(0x2F, reg); outb(0x2E, 0x2F)
    if val is None:
        return inb(0x2F)
    outb(0x2F, val)

def xdata(addr):
    sio(0x11, addr >> 8)
    sio(0x10, addr & 0xFF)
    return sio(0x12)

ksi, kso = xdata(0x00FA), xdata(0x00FB)
print('last cell: KSI=%d KSO=%d' % (ksi, kso))
if ksi == 0xFF and kso == 0xFF:
    print('read 0xFF: probably I2EC disabled or a different port (0x4E/0x4F)')
```

## Appendix D — `d51.py`

Minimal, linear 8051 disassembler, written for this analysis. Usage: `python3 d51.py FILE.BIN <start_hex> <end_hex>`.

```python
import sys
# minimal 8051 disassembler
T={}
def r(o,n,f): T[o]=(n,f)
r(0x00,1,'nop');r(0x02,3,'ljmp {a16}');r(0x03,1,'rr a');r(0x04,1,'inc a');r(0x05,2,'inc {d1}');r(0x06,1,'inc @r0');r(0x07,1,'inc @r1')
for i in range(8): r(0x08+i,1,'inc r%d'%i)
r(0x10,3,'jbc {b1},{rel3}');r(0x12,3,'lcall {a16}');r(0x13,1,'rrc a');r(0x14,1,'dec a');r(0x15,2,'dec {d1}');r(0x16,1,'dec @r0');r(0x17,1,'dec @r1')
for i in range(8): r(0x18+i,1,'dec r%d'%i)
r(0x20,3,'jb {b1},{rel3}');r(0x22,1,'ret');r(0x23,1,'rl a');r(0x24,2,'add a,#{i1}');r(0x25,2,'add a,{d1}');r(0x26,1,'add a,@r0');r(0x27,1,'add a,@r1')
for i in range(8): r(0x28+i,1,'add a,r%d'%i)
r(0x30,3,'jnb {b1},{rel3}');r(0x32,1,'reti');r(0x33,1,'rlc a');r(0x34,2,'addc a,#{i1}');r(0x35,2,'addc a,{d1}');r(0x36,1,'addc a,@r0');r(0x37,1,'addc a,@r1')
for i in range(8): r(0x38+i,1,'addc a,r%d'%i)
r(0x40,2,'jc {rel2}');r(0x42,2,'orl {d1},a');r(0x43,3,'orl {d1},#{i2}');r(0x44,2,'orl a,#{i1}');r(0x45,2,'orl a,{d1}');r(0x46,1,'orl a,@r0');r(0x47,1,'orl a,@r1')
for i in range(8): r(0x48+i,1,'orl a,r%d'%i)
r(0x50,2,'jnc {rel2}');r(0x52,2,'anl {d1},a');r(0x53,3,'anl {d1},#{i2}');r(0x54,2,'anl a,#{i1}');r(0x55,2,'anl a,{d1}');r(0x56,1,'anl a,@r0');r(0x57,1,'anl a,@r1')
for i in range(8): r(0x58+i,1,'anl a,r%d'%i)
r(0x60,2,'jz {rel2}');r(0x62,2,'xrl {d1},a');r(0x63,3,'xrl {d1},#{i2}');r(0x64,2,'xrl a,#{i1}');r(0x65,2,'xrl a,{d1}');r(0x66,1,'xrl a,@r0');r(0x67,1,'xrl a,@r1')
for i in range(8): r(0x68+i,1,'xrl a,r%d'%i)
r(0x70,2,'jnz {rel2}');r(0x72,2,'orl c,{b1}');r(0x73,1,'jmp @a+dptr');r(0x74,2,'mov a,#{i1}');r(0x75,3,'mov {d1},#{i2}');r(0x76,2,'mov @r0,#{i1}');r(0x77,2,'mov @r1,#{i1}')
for i in range(8): r(0x78+i,2,'mov r%d,#{i1}'%i)
r(0x80,2,'sjmp {rel2}');r(0x82,2,'anl c,{b1}');r(0x83,1,'movc a,@a+pc');r(0x84,1,'div ab');r(0x85,3,'mov {d2},{d1}');r(0x86,2,'mov {d1},@r0');r(0x87,2,'mov {d1},@r1')
for i in range(8): r(0x88+i,2,'mov {d1},r%d'%i)
r(0x90,3,'mov dptr,#{i16}');r(0x92,2,'mov {b1},c');r(0x93,1,'movc a,@a+dptr');r(0x94,2,'subb a,#{i1}');r(0x95,2,'subb a,{d1}');r(0x96,1,'subb a,@r0');r(0x97,1,'subb a,@r1')
for i in range(8): r(0x98+i,1,'subb a,r%d'%i)
r(0xa0,2,'orl c,/{b1}');r(0xa2,2,'mov c,{b1}');r(0xa3,1,'inc dptr');r(0xa4,1,'mul ab');r(0xa5,1,'db a5');r(0xa6,2,'mov @r0,{d1}');r(0xa7,2,'mov @r1,{d1}')
for i in range(8): r(0xa8+i,2,'mov r%d,{d1}'%i)
r(0xb0,2,'anl c,/{b1}');r(0xb2,2,'cpl {b1}');r(0xb3,1,'cpl c');r(0xb4,3,'cjne a,#{i1},{rel3}');r(0xb5,3,'cjne a,{d1},{rel3}');r(0xb6,3,'cjne @r0,#{i1},{rel3}');r(0xb7,3,'cjne @r1,#{i1},{rel3}')
for i in range(8): r(0xb8+i,3,'cjne r%d,#{i1},{rel3}'%i)
r(0xc0,2,'push {d1}');r(0xc2,2,'clr {b1}');r(0xc3,1,'clr c');r(0xc4,1,'swap a');r(0xc5,2,'xch a,{d1}');r(0xc6,1,'xch a,@r0');r(0xc7,1,'xch a,@r1')
for i in range(8): r(0xc8+i,1,'xch a,r%d'%i)
r(0xd0,2,'pop {d1}');r(0xd2,2,'setb {b1}');r(0xd3,1,'setb c');r(0xd4,1,'da a');r(0xd5,3,'djnz {d1},{rel3}');r(0xd6,1,'xchd a,@r0');r(0xd7,1,'xchd a,@r1')
for i in range(8): r(0xd8+i,2,'djnz r%d,{rel2}'%i)
r(0xe0,1,'movx a,@dptr');r(0xe2,1,'movx a,@r0');r(0xe3,1,'movx a,@r1');r(0xe4,1,'clr a');r(0xe5,2,'mov a,{d1}');r(0xe6,1,'mov a,@r0');r(0xe7,1,'mov a,@r1')
for i in range(8): r(0xe8+i,1,'mov a,r%d'%i)
r(0xf0,1,'movx @dptr,a');r(0xf2,1,'movx @r0,a');r(0xf3,1,'movx @r1,a');r(0xf4,1,'cpl a');r(0xf5,2,'mov {d1},a');r(0xf6,1,'mov @r0,a');r(0xf7,1,'mov @r1,a')
for i in range(8): r(0xf8+i,1,'mov r%d,a'%i)
for k in range(8):
    r(0x01+k*0x20,2,'ajmp {a11}'); r(0x11+k*0x20,2,'acall {a11}')
SFR={0x81:'sp',0x82:'dpl',0x83:'dph',0xe0:'acc',0xf0:'b',0xd0:'psw',0xa8:'ie',0x90:'p1',0x80:'p0',0xa0:'p2',0xb0:'p3'}
def dis(d,base,start,end,banklo=0):
    pc=start
    out=[]
    while pc<end:
        o=d[pc-base]; n,f=T.get(o,(1,'db %02x'%o))
        b=d[pc-base:pc-base+n]
        def dd(x): return SFR.get(x,'%02xh'%x)
        def bb(x):
            if x<0x80: return '%02xh.%d'%(0x20+x//8,x%8)
            return '%s.%d'%(dd(x&0xf8),x&7)
        s=f
        if '{a16}' in s: s=s.replace('{a16}','%04x'%(b[1]<<8|b[2]))
        if '{i16}' in s: s=s.replace('{i16}','%04xh'%(b[1]<<8|b[2]))
        if '{a11}' in s: s=s.replace('{a11}','%04x'%(((pc+2)&0xf800)|((o>>5)<<8)|b[1]))
        if '{rel2}' in s: s=s.replace('{rel2}','%04x'%((pc+2+((b[1]^0x80)-0x80))&0xffff))
        if '{rel3}' in s: s=s.replace('{rel3}','%04x'%((pc+3+((b[2]^0x80)-0x80))&0xffff))
        if o==0x85: s='mov %s,%s'%(dd(b[2]),dd(b[1]))
        else:
            s=s.replace('{d1}',dd(b[1]) if n>1 else '').replace('{b1}',bb(b[1]) if n>1 else '')
            s=s.replace('{i1}','%02xh'%b[1] if n>1 else '').replace('{i2}','%02xh'%b[2] if n>2 else '')
        out.append('%04x: %-9s %s'%(pc,b.hex(),s))
        pc+=n
    return out
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read()
    s=int(sys.argv[2],16); e=int(sys.argv[3],16); base=int(sys.argv[4],16) if len(sys.argv)>4 else 0
    print('\n'.join(dis(d,-base,s,e)))
```

## Appendix E — quick reference (V0.3.2 addresses)

| Address | What |
|---|---|
| `0x0050` | String `ITE EC-V14.6` |
| `0x0D2C` | Set2 → Set1 translation table (8042) |
| `0x26FA` | SS2 handler table (8 × 3 bytes) |
| `0x2800` | Bank 0 selector (trampolines) |
| `0x2D0A` | Hotkey trampolines |
| `0x3010` | **Main 8×16 matrix** |
| `0x301F` | **Left Ctrl cell (KSI0/KSO15) = `0x8C`** |
| `0x3090` | Extended 8×3 matrix (empty) |
| `0x30A8` | Hotkey table (16 × 3 bytes) |
| `0x30DE` | Embedded keypad (4 bytes per entry) |
| `0x311E` | Fn pairs for codes `0xAC–0xBC` |
| `0x3140` | Code table `0x9C+` (3 bytes per entry) |
| `0x31A3` | Fn pairs for codes `0xE0+` |
| `0x31BD` | SS2 table, codes `0x80+` (2 bytes per entry) |
| `0x8C85` | scan_to_code (main matrix) |
| `0x8CEF` | Clearing of the XDATA bitmap `0xE0–0xEF` |
| `0x8CFA` | Choice of the Fn variant (XOR with bitmap) |
| `0x8D77` | process_code |
| `0x8E41` | emit (SS2 resolution) |
| `0x8E8F` | Variant index computation (Shift/Alt/Ctrl/NumLock/Fn) |
| `0x923C` | Handler 5: modifiers (Fn included) |
| `0x97CE` | Keyboard init (calls `0xB6BE`) |
| `0x9C81` | scan_to_code (extended matrix) |
| `0xB5E1` | HOTKEY 7 (Fn+F8): toggles GPA6 |
| `0xB658` | Write of the last cell to XDATA `0xFA`/`0xFB` |
| `0xB6BE` | Matrix pointer init |
| `0xB6D6` / `0xB6D7` | Fn pressed / released hooks (empty) |
| `0xDB8C` / `0xDB9F` | ACPI RAM read / write (XDATA `0x400+`) |
