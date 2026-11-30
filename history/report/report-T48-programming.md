# IT5570 — how to program the EC and what an XGecu T48 can do

> **Historical report, 2026-10-18.** Kept as a record. Some conclusions were later corrected: the chip on the board is an **IT5571** (not IT5570), the firmware build used here (`MTLH-NB06_E03-250322.BIN`) is not the one on the board, and the T48 list checked later (V13.16) still has no ITE ICs. Current information: [`docs/`](../../docs/), and for the spare chip [`RECOVERY.md`](../../RECOVERY.md).

Analysis of 18/10/2026.

Main sources:
- the datasheet `IT5570_A_V0.3.1_U.pdf` (ITE, "For A Version", V0.3.1) found in this directory;
- the firmware `MTLH-NB06_E03-250322.BIN`;
- the official list of devices supported by the T48 and the open-source projects cited at the end.

Linked to `report-early-analysis.md` (Fn ↔ Ctrl swap): this one is about **how to write** the image to the chip.

> ⚠️ Reprogramming the EC from outside means working on the motherboard with the laptop open. A wrong connection (reversed cable, 5 V levels, power present) can damage the EC or other components. Read all of section 7 before connecting anything.

---

## Contents

1. [Short answer](#1-short-answer)
2. [What the datasheet says about firmware memory](#2-what-the-datasheet-says-about-firmware-memory)
3. [The four ways to write the firmware](#3-the-four-ways-to-write-the-firmware)
4. [The T48: what it supports and what it does not](#4-the-t48-what-it-supports-and-what-it-does-not)
5. [Checks to do on the board before choosing](#5-checks-to-do-on-the-board-before-choosing)
6. [Detailed procedures](#6-detailed-procedures)
7. [Safety and recovery](#7-safety-and-recovery)
8. [Technical reference data](#8-technical-reference-data)
9. [Sources](#9-sources)

---

## 1. Short answer

- **The T48 cannot program the IT5570 directly.** The firmware is not in an external memory chip: it is in the **integrated flash (e-flash) inside the EC** (IT5570E, 128 KiB, like the file size). This flash can only be reached with proprietary ITE protocols (DBGR) or from the PC itself.
- In the T48's official device list (XGPro V12.78, January 2025) the **`[ ITE [Testing] ]` section contains 0 chips**. The T48 supports some ENE ECs (KB9010/9012/9016/9018/9022), not ITE ones. The DBGR protocol also needs a special waveform and commands that the T48 does not allow to customise.
- **The T48 is only useful in two cases:**
  1. if the EC on the board uses an **external SPI flash** on the FSPI pins. Possible with this chip but unlikely on this laptop: to be checked (section 5);
  2. to make a **backup of the BIOS SPI chip** before any work. That chip **does not contain the EC firmware**, but it is good insurance.
- **Practical routes for the EC, in order of preference:**
  1. **`ifu.efi` from the UEFI Shell**, i.e. what is already in the directory. No hardware needed: the PC writes the e-flash through the host interface (eSPI/LPC) with the cooperation of the running EC firmware.
  2. **DBGR/EPP from the keyboard connector**, with an Arduino Mega 2560 and a flat cable (System76 method, used precisely on IT5570E). It is the **recovery** route if the EC no longer boots.
  3. **DBGR/SMB from the SMBus pins**, with a USB-I2C adapter able to generate the special waveform (FT232H/FT2232H, ChromiumOS `iteflash` method). Needs adapting to the IT5570: experimental.

## 2. What the datasheet says about firmware memory

### 2.1 Chip variants

From the general features (datasheet section 1):

| Variant | Flash |
|---|---|
| IT5570E/VG-128 | **128 KB of integrated flash** |
| IT5570E/VG-256 | 256 KB of integrated flash |
| (all) | 3.3 V/1.8 V FSPI interface for an optional external SPI flash |

- Integrated flash endurance: over 100,000 erase/write cycles, data retention over 10 years.
- Package: LQFP-128 or VFBGA-128.
- The image `MTLH-NB06_E03-250322.BIN` is **131072 bytes = 128 KiB**, compatible with an **IT5570E-128**. The exact part number must be read on the chip (section 5).

### 2.2 Code memory map (Figure 3-1)

| CPU space | Flash address | Size | Condition |
|---|---|---|---|
| Common `0000h–7FFFh` | `00_0000h–00_7FFFh` | 32k | always |
| Bank 0 `8000h–FFFFh` | `00_8000h–00_FFFFh` | 32k | ECBB=00 |
| Bank 1 `8000h–FFFFh` | `01_0000h–01_7FFFh` | 32k | ECBB=01 |
| Bank 2 `8000h–FFFFh` | `01_8000h–01_FFFFh` | 32k | ECBB=10 |

The `.BIN` file is therefore a 1:1 image of the flash from address 0: it is written whole, as it is, starting at `0x000000`.

### 2.3 16-byte signature and flash detection at power-on (section 6.4.3.11)

At power-on the EC looks for a 16-byte signature at an address between `40h` and `F0h` (in 16-byte steps) to locate the code base:

```
datasheet: A5 A5 A5 A5 A5 A5 A5 [flag] 85 12 5A 5A AA AA 55 55
image    : A5 A5 A5 A5 A5 A5 A4  95    85 12 F9 0C AA 00 55 55   (offset 0x40)
```

- The flag byte `95h` respects the required bits (1001 0101).
- The 14th byte gives the comparison range between e-flash and external SPI flash, in multiples of 1 KB. In the image it is **`00`**: no comparison with an external flash. Consistent with an EC running from the integrated flash.
- **Differences from the datasheet:** the 7th byte (`A4` instead of `A5`) and the 11th–12th (`F9 0C` instead of `5A 5A`). I tried various checksum hypotheses (16-bit sums, CRC16 over different ranges) with no match. The meaning remains unknown. **These bytes must not be touched**, and the Fn/Ctrl change does not touch them. *(Later found: bytes 11-12 are a CRC-16/CMS, see [docs 1.3](../../docs/1-firmware-dump.md#13-signatures-and-checksum).)*

### 2.4 Ways the chip provides to write the firmware

| Mode | Section | Who writes | Notes |
|---|---|---|---|
| HLPC / follow mode from the PC | 6.4.3.8–6.4.3.9 | the PC, via eSPI/LPC | needs the cooperation of the EC firmware, which must copy code to scratch SRAM and give the host write access. This is the mode used by `ifu.efi`. |
| **DBGR/EPP** (parallel port on the keyboard connector) | 7.23.3.1, 7.24 | external programmer | works **regardless of the firmware**. Entered with the strap KSI[5,4,2,1] = `0011b` at power-on. |
| **DBGR/SMB** (SMBus) | 7.23.3.2 | external programmer | dedicated SMBus slave. Hot-plug possible, but once entered DBGR mode cannot be left without a reset. Can be disabled by the firmware (OVRSMDBG bit of SLVISELR). |
| External SPI flash on FSPI | 5.x, Table 5-5 | any SPI programmer (the T48 too) | **only if** the board has the external flash. GPG2 (pin 100) has a pull-up if FSPI is used, a pull-down otherwise. |

The datasheet explicitly says ISP and debug are done "with software provided by ITE": **the DBGR protocol is not documented**. The practical information comes from open-source projects (sections 3.3 and 3.4).

## 3. The four ways to write the firmware

### 3.1 Route A — `ifu.efi` from the PC (recommended)

- Already in the directory: `fe.nsh` contains `ifu.efi MTLH-NB06_E03-250322.BIN 128`.
- Requirements: the EC must be working (the current firmware cooperates in the write), charger connected, battery charged.
- Advantages: no need to open the laptop or extra hardware.
- Limit: if the write fails and the EC no longer boots, it cannot be repeated from here and route B or C is needed.

### 3.2 Route B — DBGR/EPP from the keyboard connector (recovery)

- The chip exposes an IEEE 1284 parallel interface on the keyboard matrix pins (Figure 7-43, Table 5-19). The keyboard flat connector on the motherboard therefore becomes the programming port.
- Two ways to do it:
  1. **Original ITE**: PC with a parallel port, ITE cable and ITE software. Hard to find.
  2. **Arduino Mega 2560** emulating the parallel port (System76 `ec` project, used on their laptops with IT5570E). The tool reads the chip ID and, if the connection is correct, answers `ID: 5570 VER: …`.
- Advantages: works even with a "dead" EC, and the connector is already there.
- Difficulty: you have to work out **which keyboard connector pin corresponds to which KSI/KSO**, because it depends on the board (section 6.3), and adapt the mapping in the Arduino firmware.

### 3.3 Route C — DBGR/SMB from the SMBus pins (experimental)

- ChromiumOS's `iteflash` tool (designed for ITE IT83xx) does this:
  1. sends a **special non-I2C waveform** on SCL/SDA for about 50 ms, in 2.5 µs steps (FTDI in bit-bang);
  2. switches to I2C at 400 kHz and talks to the EC at addresses **`0x5A`** (commands), **`0x35`** (data) and **`0x79`** (blocks);
  3. reads the chip ID with commands `0x00`/`0x01`/`0x02`.
- For the IT5570 you would at least need to:
  - replace the chip ID check (`0x83xx` in the code → **`0x5570`**, value from the datasheet: CHIPID1 = `55h`, CHIPID2 = `70h`);
  - check the flash size calculation and the sector erase, which are IT83xx-specific.
- The datasheet does not say **on which SMBus channel** the debug slave answers. It is usually channel 0 (SMCLK0 pin 87, SMDAT0 pin 88), but it must be verified.
- Assessment: possible, but needs development and testing. Without a working recovery image I do not recommend it as a first choice.

### 3.4 Route D — T48 on an external SPI flash (only if present)

- Only applies if section 5.2 confirms there is an SPI flash connected to the EC's FSPI pins (FSCE# 101, FMOSI 102, FMISO 103, FSCK 105, VFSPI supply 106).
- In that case it is an ordinary 25xx chip (SOIC-8/WSON-8), programmable with the T48 and a SOIC-8 clip (section 6.4).

## 4. The T48: what it supports and what it does not

| What | Supported by the T48 | Notes |
|---|---|---|
| IT5570 / any ITE EC | **No** | XGPro V12.78 list: `[ ITE [Testing] ]` → `IC Support: 0 PCS` |
| ENE EC KB9010/9012/9016/9018/9022 (LQFP128) | Yes | not relevant to this laptop |
| 25xx SPI flash (BIOS, possible external EC flash) | Yes | with SOIC-8 clip, adapters, or ICSP mode |
| Custom protocols (special DBGR waveform, I2C with arbitrary addresses) | No | XGPro uses algorithms for predefined devices and does not allow writing new ones |
| Generating the parallel port emulation | No | — |

**Conclusion:** for the EC the T48 is only useful as a support tool (BIOS backup, possible external flash). Writing the e-flash needs `ifu.efi`, an Arduino Mega 2560 (route B) or an FTDI adapter (route C).

Update XGPro to the latest version anyway and search the device list for "IT55" or "ITE": if support were added in the future, the "[ITE [Testing]]" section would stop being empty.

## 5. Checks to do on the board before choosing

With the laptop off, the charger unplugged and the battery disconnected:

### 5.1 Identify the chip

- Find the EC: a square LQFP-128 marked **ITE** with part number **IT5570E-128** (or `IT5570VG-128`). It is usually near the keyboard connector.
- Photograph the full marking, lot included. "E" or "VG" = integrated flash, "-128" = 128 KB.
- If the marking does not match (e.g. -256), **stop**: a 128 KiB image on a 256 KB chip needs care with the layout.

### 5.2 Look for an SPI flash dedicated to the EC

- Follow the traces of EC pins **101–105** (the side with FSCE#/FMOSI/FMISO/FSCK, next to VFSPI 106).
- If they reach an 8-pin chip (25xxx), that is the EC's external flash: the T48 can be used (route D).
- If the pins are not connected, or only go to resistors or test points: **integrated flash only** (the most likely case, consistent with the 14th signature byte = `00`).
- Do not confuse this chip with the **BIOS SPI chip** (usually 16–32 MB, Winbond/Macronix/GigaDevice, connected to the Intel chipset and not to the EC).

### 5.3 Identify the keyboard connector (for route B)

- Note the number of pins (24, 26, 30…) and the pitch (0.5 mm or 1.0 mm).
- With the multimeter in continuity mode, work out **which connector pin goes to which KSI/KSO pin** of the EC (table in section 8.2). On LQFP-128 you measure directly on the chip's pins.
- Also note any ground, LED or backlight pins: **do not connect them** to the Arduino.

### 5.4 Identify SMBus0 (for route C)

- Check where pins 87 (SMCLK0) and 88 (SMDAT0) go: often to the battery/charger or a test point. Note the pull-ups present (to 3.3 V).

## 6. Detailed procedures

### 6.1 First of all: backup

1. **Original EC image**: already in this directory (`MTLH-NB06_E03-250322.BIN`). Keep several copies and compute a hash:
   ```bash
   sha256sum MTLH-NB06_E03-250322.BIN > MTLH-NB06_E03-250322.BIN.sha256
   ```
2. **BIOS backup with the T48** (recommended, even though the BIOS does not contain the EC):
   - laptop off, battery and charger disconnected, CMOS coin cell disconnected if possible;
   - SOIC-8 clip on the BIOS chip (pin 1 = dot or notch on the chip = red wire of the clip);
   - XGPro: **Detect/ID** to recognise the chip, then choose the exact model, then **Read** and save, then read again and compare the two files;
   - if in-circuit reading does not work (other components powered through the clip), the alternative is to desolder the chip.

### 6.2 Route A — writing with `ifu.efi`

1. Generate the modified image (see `report-early-analysis.md`) and check that it differs from the original only in the expected bytes (`cmp -l`).
2. On a FAT32 stick copy: `ifu.efi`, the modified image, the original image, and the scripts:
   ```
   fe_mod.nsh :  ifu.efi MTLH-NB06_FNSWAP.BIN 128
   fe_orig.nsh:  ifu.efi MTLH-NB06_E03-250322.BIN 128
   ```
3. Connect the charger, check that the battery is charged, close everything else.
4. Start the UEFI Shell (from the boot menu or from a stick with `shellx64.efi`), switch to the stick (`fs0:` or similar) and run `fe_mod.nsh`.
5. `ifu` checks the size (`128`), prints the checksum and writes. **Do not power off or touch anything** until it finishes. At the end the EC resets and the laptop may turn off: remove and reconnect power, then turn it on again.

### 6.3 Route B — DBGR/EPP with Arduino Mega 2560 (recovery)

**Material:**
- Arduino Mega 2560 **with ATmega16U2** as the USB chip (not the CH340G versions);
- an FPC → 2.54 mm pitch breakout board with a connector of the same pitch and pin count as the keyboard (0.5 or 1.0 mm);
- FFC flat cables of the same pitch, both "straight" and "reversed" (contacts on the same side or opposite sides), so that pin 1 always reaches pin 1;
- a USB cable between the laptop and the host PC for a common ground;
- the `system76/ec` repository (contains `tools/mega2560` and the flash tool).

**Signal mapping** (from the datasheet, Figure 7-43 and Table 5-19). The EC acts as a "parallel peripheral":

| Parallel signal | EC pin | Normal function |
|---|---|---|
| STB# | 58 | KSI0 |
| AFD# | 59 | KSI1 |
| INIT# | 60 | KSI2 |
| SLIN# | 61 | KSI3 |
| (strap) | 62, 63 | KSI4, KSI5 → in the ITE cable through 1 kΩ (the figure does not say to what; to get `0` it should be ground) |
| PD0–PD7 | 36–43 | KSO0–KSO7 |
| ACK# | 44 | KSO8 |
| BUSY | 45 | KSO9 |
| PE | 46 | KSO10 |
| ERR# | 51 | KSO11 |
| SLCT | 52 | KSO12 |

DBGR/EPP mode is entered if, when power arrives, KSI[5,4,2,1] = `0011b`, i.e. KSI5 = 0, KSI4 = 0, KSI2 = 1, KSI1 = 1. The programmer must therefore force these levels.

**Procedure:**
1. With the continuity test (section 5.3), fill in a "keyboard connector pin → KSI/KSO" table for your laptop.
2. In the Arduino firmware (`tools/mega2560/parallel.c` of the System76 project) adapt the mapping of the Mega pins to the connector pins. System76's mapping is for their laptops, **it is not guaranteed to match yours**.
3. Build and load the firmware onto the Mega:
   ```bash
   make -C tools/mega2560
   make -C tools/mega2560 flash
   ```
4. Laptop: **off, charger unplugged, battery disconnected**. Unplug the keyboard flat cable and connect the programmer cable in its place, pin 1 to pin 1.
5. Connect the USB ground cable and the Mega to the host PC.
6. First do an **ID read and a full read** of the flash, and compare it with the original image. Only then write.
7. The expected ID is `5570`. An answer like `FF7F` means wrong connections or configuration: **do not go on**.

**Known limits:**
- The System76 tool is meant to write *their* firmware on *their* boards. Writing an arbitrary `.BIN` on another board may require adapting the commands: check in the code how it takes the file to write.
- Logic levels: the Mega works at 5 V and the EC at 3.3 V. The System76 project uses it this way on their laptops, but the datasheet specifies 3.3 V interfaces for the KBS pins. To be safe consider **series resistors or level shifters**: a precautionary recommendation of mine, not verified on this board.

### 6.4 Route D — T48 on an external SPI flash (only if present)

1. Laptop off, batteries disconnected.
2. Identify the chip (part number) and the voltage (1.8 V or 3.3 V, which must equal VFSPI): **a 1.8 V chip needs the T48's 1.8 V adapter**.
3. SOIC-8 clip on the chip, then XGPro: Detect, then Read twice, compare, save.
4. The content read must contain the `A5 A5 A5 …` signature at an address between `0x40` and `0xF0`: if it does, it really is the EC firmware.
5. Write the modified image, read back and verify.

### 6.5 Route C — DBGR/SMB with FT232H/FT2232H (experimental)

1. FTDI FT232H or FT2232H adapter (bit-bang + MPSSE I2C), with 3.3 V levels.
2. Connections: SCL → SMCLK0 (pin 87), SDA → SMDAT0 (pin 88), GND. The pull-ups are those on the board. Remove or isolate other devices on the same bus, if possible.
3. Take ChromiumOS's `util/iteflash.c` and change at least:
   - `CHIP_ID` → `0x5570` and the related check;
   - the flash size calculation, setting it to 128 KiB;
   - check the page and sector sizes for erasing.
4. First test: **only the chip ID read and a full read**, to compare with the original `.BIN`. If it matches, the channel works.
5. Only then consider writing.

## 7. Safety and recovery

- **No power** while making external connections (routes B, C, D): charger unplugged, main battery disconnected. The chip is powered from VSTBY at 3.3 V, which the battery keeps up even with the laptop "off".
- **Pin 1**: check it three times on the flat cables. A reversal puts voltage on the wrong pins.
- **Common ground** between programmer, host PC and laptop.
- **Read before writing**: every external method must be validated with a full read compared against the known image.
- **Do not touch** the signature bytes at `0x40–0x4F`.
- **Recovery plan**: before flashing the modified version with `ifu.efi`, prepare and test at least the *read* with an external method (B or C). That way, if the EC does not boot, you already have a working recovery route.
- **ESD**: antistatic wrist strap, non-conductive work surface.

## 8. Technical reference data

### 8.1 Identification

| Register | Value |
|---|---|
| CHIPID1 / ECHIPID1 | `55h` |
| CHIPID2 / ECHIPID2 | `70h` |
| Integrated flash | 128 KB (–128) / 256 KB (–256) |
| Signature in the image | offset `0x40`: `A5 A5 A5 A5 A5 A5 A4 95 85 12 F9 0C AA 00 55 55` |

### 8.2 Useful pins (LQFP-128, Table 4-1)

| Function | Pin |
|---|---|
| KSO0–KSO7 (PD0–PD7) | 36–43 |
| KSO8–KSO10 (ACK#, BUSY, PE) | 44, 45, 46 |
| KSO11–KSO15 | 51–55 |
| KSO16 / KSO17 | 56 / 57 |
| KSI0–KSI7 | 58–65 |
| SMCLK0 / SMDAT0 | 87 / 88 |
| FSCE# / FMOSI / FMISO / FSCK | 101 / 102 / 103 / 105 |
| VFSPI | 106 |
| GPG2 (FSPI strap: pull-up = external flash used) | 100 |
| VSTBY | 26, 50, 92, 114, 121, 127 |
| VSS (ground) | 1, 27, 49, 91, 104 |
| VCC / VCORE | 11 / 12 |

### 8.3 Hardware straps (Table 5-21)

| Pin | Meaning |
|---|---|
| KSI[5,4,2,1] (63, 62, 60, 59) | `0011b` = DBGR/EPP entry |
| FSCK, GPG6, FMISO, FMOSI, FSCE#, GPG2 | test mode entry: **do not put a pull-up on GPG6** |
| GPG0 (125) | voltage comparator enable |
| ID[7:0] | version identification for the firmware |

### 8.4 DBGR/SMB constants (from `iteflash`, ChromiumOS; designed for IT83xx)

| Constant | Value |
|---|---|
| I2C command address | `0x5A` |
| I2C data address | `0x35` |
| I2C block address | `0x79` |
| I2C speed | 400 kHz |
| Special waveform | about 50 ms, 2.5 µs step, pattern `0x0000020301010302` on the SCL/SDA bits |
| ID read | commands `0x00`, `0x01` (ID), `0x02` (version) |
| Reset into DBGR | writes `2F←20`, `2E←06`, `30←40`, `27←80` |
| Exit from DBGR | `2F←1C`, `2E←08`, `30 |= 0x10` |

## 9. Sources

- `IT5570_A_V0.3.1_U.pdf` (in this directory): sections 1 (features), 3 (memory map), 4–5 (pins and straps), 6.4 (SMFI, HLPC programming, e-flash detection), 7.7.4.26 (SLVISELR), 7.23 (DBGR), 7.24 (parallel port).
- XGecu T48 device list, XGPro V12.78: <https://www.epromirok.hu/downloads/t48_list.pdf>
- ChromiumOS EC, ITE reflashing: <https://chromium.googlesource.com/chromiumos/platform/ec/+/6555d8eefedd62af8f0b0e890cb3e696690a76cc/docs/ite-ec-reflashing.md> and <https://chromium.googlesource.com/chromiumos/platform/ec/+/6555d8eefedd62af8f0b0e890cb3e696690a76cc/util/iteflash.md>
- `iteflash.c`: <https://chromium.googlesource.com/chromiumos/platform/ec/+/firmware-twinkie-9628.B/util/iteflash.c>
- System76 EC, external flashing: <https://github.com/system76/ec/blob/master/docs/flashing.md> and <https://github.com/system76/ec/blob/master/docs/mega2560.md>
