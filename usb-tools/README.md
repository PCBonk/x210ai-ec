# USB stick

Only what can be redistributed is here: the UEFI Shell (`EFI/BOOT/BOOTX64.efi`, `BOOTIA32.efi`, EDK2 build from 2013) and the `fe.nsh` script.

## Proprietary tools, not included

`ifu.efi` and `Fpt.efi` are proprietary tools from ITE and Intel: they are not in the repo. They can be found online, usually in the EC and BIOS update packages of mini-PC and board makers. After downloading them, check the hash: the commands in the guide have only been tested with these versions.

| File | What it is | Where it came from | SHA256 |
|---|---|---|---|
| `ifu.efi` | ITE Flash Utility 2.3.1a, DEBUG build. Reads and writes the EC e-flash | EC package `X210AI-EC-updated-on-03-22.zip`, directory `MTLH-NB06-ec-250322/` | `16c0827384c6b4509799d02d7560b413642e413582591b49fd6f428896b28176` |
| `Fpt.efi` | Intel Flash Programming Tool. Reads and writes the BIOS SPI chip | BIOS package `X210AI0724BIOS.rar` | `478b1bd41adbfe68d56391fdc6cd47534ac4c33ccaabd64f50a96f9ea285df69` |

Hashes of the vendor packages: `X210AI-EC-updated-on-03-22.zip` `b850c8941df6eecbea035aefe481eb1c50fe8d5da4ea9b333717fc7a7230bc4e`, `X210AI0724BIOS.rar` `a1090b7986e6e3cb2485333f73fd5f8d62822f64bedfe7cad5733e88ddd94663`.

Once downloaded, put them in this directory, at the root of the FAT32 stick next to `EFI/`. They stay excluded from git (`.gitignore`).

## Usage

- EC read: `ifu.efi /S 128 /k /j` ([2.2](../docs/2-software-flashing.md#22-reading-the-ec))
- EC write: `ifu.efi <file>.bin 128`, i.e. `fe.nsh` ([2.4](../docs/2-software-flashing.md#24-writing-the-ec-with-ifu-risks))
- BIOS read: `fpt.efi -d full.bin`
- Full flash procedure from CachyOS and the UEFI Shell: [`firmware/README.md`](../firmware/README.md#flash)
