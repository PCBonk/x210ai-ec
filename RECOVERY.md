# Disaster recovery: spare EC chip

If an EC flash goes wrong and neither `ifu` nor ISP can bring the board back, the last resort is to replace the EC with a spare chip that was already programmed and verified on the bench. This page says which chip to buy, what else is needed, and how to prepare the spare. Details and background: [part 6](docs/6-hardware-and-recovery.md#67-spare-ec-chip).

**Status on 2026-11-30:** the blank IT5571E-128 chip has been ordered and is awaited. Programmer and socket are not chosen yet. This test must be done **before writing any more changes to the EC**.

## Hardware on hand

| Item | Use for recovery | Status |
|---|---|---|
| **RP2040** board | ISP over EPP from the keyboard connector, with the `ite_pp_isp` firmware ([6.3](docs/6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)). Read-only first | Available, not yet wired or tried on the IT5571 |
| **RP2350** board | Spare microcontroller. The ISP project ships an RP2040 build (`ite_pp_isp_pico.uf2`): whether it builds and runs on the RP2350 has not been checked | Available |
| Blank **IT5571E-128** (LQFP-128) | Bench test and spare chip (below) | **Ordered, awaiting delivery** |
| XGecu T48 | BIOS chip only, not the EC ([6.5](docs/6-hardware-and-recovery.md#65-programmer-on-the-bios-chip)) | Planned for the BIOS, WSON-8 adapter still to get |

## The chip to buy

> **ITE `IT5571E-128`, LQFP-128 package (14×14 mm body, 0.4 mm pitch, 128 leaded pins).**
>
> - Manufacturer part number: **`IT5571E-128/CX`** (ITE Tech)
> - JLCPCB/LCSC part number: **C24833823**, listed as `LQFP128-14X14-0.4`
> - Quantity: **2**, one for the bench tests and one to keep as the spare

The JLCPCB page for C24833823 was checked on 2026-11-30: part number and package match, but it showed no stock or price. Check availability when ordering. AliExpress and eBay also sell it as "IT5571E-128".

**Do not buy these instead:**

| Part | Why not |
|---|---|
| `IT5571VG-128/CX` (LCSC C7429720) | VFBGA-128, 7×7 mm ball grid: it does not fit the board's LQFP footprint |
| `IT5570E-128` | Same LQFP-128 package, but a different chip |
| Chips "pre-programmed" for a laptop model | The EC firmware is specific to this board: the spare must carry **this board's own dump** |

### Why not a 256 KiB chip

The IT5570 datasheet lists both `-128` and `-256` variants (128 or 256 KiB of eFlash), and a 256 KiB part might look like a way to get room for a bigger EC firmware. It is not needed, and it would make recovery worse:

- **There is already plenty of free space.** Measured on `EC-V0.4.0-all-keys.bin` (2026-11-30), in erased `0xFF` runs:

  | Area | Free | Notes |
  |---|---|---|
  | Fixed area, `0x564E-0x7F7F` | about 10.3 KiB | Always mapped: new code here needs no bank switch. The `all-keys` code is at `0x5600`, the fan patches planned at `0x5660` take 72-251 bytes |
  | Bank 1, `0xF89A-0xFFFF` | about 1.8 KiB | |
  | Bank 2, `0x1550E-0x17FFF` | about 10.7 KiB | |
  | Bank 3, `0x18133-0x1FFFF` | about 31.7 KiB | Almost empty: only bank-switch stubs |
  | **Total** | **about 55 KiB** | The largest patch designed so far is about 250 bytes |

- **The firmware would not use the extra space.** The vendor image is built for 128 KiB (four 32 KiB banks). Using a fifth bank would need new bank-switch code, and the flash tools are set up for 128 KiB: `ifu.efi ... 128`, the RP2040 ISP tool's size detection and its 256 KiB-only `EC_DATA_AREA` entry ([6.3](docs/6-hardware-and-recovery.md#open-points-before-writing)). The CRC at `0x4A-0x4B` covers 128 KiB; what the boot ROM does with a larger flash is unknown.
- **A spare must be a copy of the original.** The point of the spare is to swap like for like and know it works. A different part adds an unknown on top of the rework. Whether an `IT5571E-256` in LQFP-128 is actually sold was not checked.

So: buy the same `IT5571E-128`. If a future patch ever needs more than about 55 KiB, which is unlikely for an EC, it can be reconsidered then.

**Before ordering:** read the full marking on the board's EC and note it ([6.1](docs/6-hardware-and-recovery.md#61-missing-measurements)). The board has an **IT5571 rev. 2**, identified from photos as the LQFP variant ([5.1](docs/5-hardware.md#51-ec)). On delivery, photograph the marking of the new chips and compare it with the board's.

## What else is needed

| Item | Requirement | Status |
|---|---|---|
| Blank chip | IT5571E-128, LQFP-128 | **Ordered, awaiting delivery** |
| Programmer | Must list **IT5571E** among its supported chips. Check the manufacturer's site or software **before buying** | Not chosen yet |
| Socket / adapter | **LQFP-128, 0.4 mm pitch**, compatible with that programmer | To buy with the programmer |
| Firmware to write | `dumps/ec/EC-V0.4.0-20250723-read1.bin`, the board's original `V0.4.0`, 131072 bytes, SHA256 `9b8334bd5d5986ce97dfc5d8503fa643a97d8abb6c6166ce181c0525ec722311` | In the repo |
| Firmware currently on the board | `firmware/patched/EC-V0.4.0-all-keys.bin`, SHA256 `d96e1b3e6a4f0fd1a3ea288b234afae3ad41dcb460b40419300df3ea40005894` | In the repo |
| Antistatic bag and label | For the spare chip, with its name and hash | — |

**The XGecu T48 cannot do this:** its chip list (`T48_List.txt` V13.16) contains no ITE ICs. It stays the tool for the BIOS chip ([6.5](docs/6-hardware-and-recovery.md#65-programmer-on-the-bios-chip)). What is needed is a programmer with an ITE algorithm, such as the "ITE Download Board 4" ([2.2](docs/2-software-flashing.md#22-reading-the-ec)). Which model to buy is still open.

## Procedure

Nothing here touches the board. Record every setting and every message: this becomes the tested procedure.

**1. Bench test, on the first chip**

1. Read the chip ID and the blank flash. Save the read and note the value of the blank bytes.
2. Write `dumps/ec/EC-V0.4.0-20250723-read1.bin`.
3. Read back and compare: the SHA256 must match `dumps/SHA256SUMS`. Repeat the read twice.
4. Erase, write `firmware/patched/EC-V0.4.0-all-keys.bin`, read back and compare with `firmware/SHA256SUMS`.
5. Check whether the programmer handles the protected areas (P0BA0R/P0BA1R, [`refs/datasheet/`](refs/datasheet/README.md), pages 158-159). The read must contain the 16B-signature at `0x40` ([1.3](docs/1-firmware-dump.md#13-signatures-and-checksum)).
6. Note times, settings and software messages.

**2. Spare chip**

1. Program the second chip with the original `V0.4.0`, verify it the same way.
2. Store it in an antistatic bag labelled with the file name and the SHA256.

**3. After the test**

1. Write the final procedure into [6.6](docs/6-hardware-and-recovery.md#66-brick-and-recovery): when to use `ifu`, when ISP, when a chip swap.
2. Only then resume the fan work and any new EC patch ([`TODO.md`](TODO.md)).

## Which recovery route to use

| Situation | Route |
|---|---|
| EC still runs, flash content wrong | `ifu` with the original dump ([`firmware/README.md`](firmware/README.md#going-back)) |
| EC no longer runs, chip alive | ISP from the keyboard connector ([6.3](docs/6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)) |
| Chip dead (5 V, ESD) or ISP fails | Replace the chip with the verified spare: LQFP rework with hot air or drag soldering, no reballing |

## What the test proves, and what it does not

It proves:

- that the board's dump, written to a blank chip, reads back identical, with the same hash;
- that a chip is ready to fit if the board's EC breaks and ISP fails.

It does **not** prove that the board boots with the replaced chip: that is only found out with the rework, which remains the last resort.
