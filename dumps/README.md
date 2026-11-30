# X210AI dumps

Reads made from the board. The files to flash are in [`firmware/`](../firmware/README.md). The full hashes are in [`SHA256SUMS`](SHA256SUMS): from the `dumps/` directory, check them with `sha256sum -c SHA256SUMS`.

## EC

| File | Read on | Contents | Tool | SHA256 |
|---|---|---|---|---|
| `ec/EC-V0.4.0-20250723-read1.bin` | 2026-11-04 | Original `V0.4.0` firmware, build 2025-07-23 18:11:04 | `ifu.efi /S 128 /k /j` | `9b8334bd5d59` |
| `ec/EC-V0.4.0-20250723-read2.bin` | 2026-11-04 | Second read, identical | `ifu.efi /S 128 /k /j` | `9b8334bd5d59` |

Size 131072 bytes, two identical reads, correct signature and CRC. It is the base of every patch, the file to go back to the original, and the image to write to the spare chip ([`RECOVERY.md`](../RECOVERY.md)).

## BIOS

| File | Read on | Contents | SHA256 |
|---|---|---|---|
| `bios/BIOS-X210AI-20261104-read1.bin` | 2026-11-04 | BIOS SPI chip, 32 MiB | `dd6e311622b8` |
| `bios/BIOS-X210AI-20261104-read2.bin` | 2026-11-04 | Second read, identical | `dd6e311622b8` |

Size 33554432 bytes, with a flash descriptor at `0x10`, SHA256 `dd6e311622b8c61fe8c51de8fef8f3ff28b625dffc5097836f12f5cd5b884669`. **They are not in the repo:** they contain machine data, such as NVRAM, boot entries and the ME region, so the `bios/` directory stays local only and is ignored by Git. They are not yet a verified recovery image.

## Naming

- EC: `ec/EC-<build>-<build date>-readN.bin`; for a patched firmware, for example `ec/EC-V0.4.0-all-keys-20261105-read1.bin`, with the read date.
- BIOS: `bios/BIOS-X210AI-<read date>-readN.bin`.
- Read every dump twice. After adding it, update this table and, for the EC, `SHA256SUMS`. BIOS dumps are not committed.

The local BIOS dumps written before 2026-11-30 may still be named `...-lettura1.bin` / `...-lettura2.bin` (Italian for "read").

**Missing:** the `all-keys` dump after the flash. Its hash must start with `d96e1b3e6a4f` (`firmware/README.md`, Confirmation section).
