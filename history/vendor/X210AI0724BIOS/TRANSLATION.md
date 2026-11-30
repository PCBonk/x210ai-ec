# English translation of the vendor's Chinese files

The vendor's original files are kept unchanged next to this one. This page translates them. Translator's notes are in *italics*.

| Original file | Meaning of the name |
|---|---|
| `UEFI环境/` | "UEFI environment" |
| `UEFI环境/Readme.txt` | Readme, GBK-encoded Chinese text |
| `X210AI 搭建UEFI环境和刷EC BIOS教程 .docx` | "X210AI: setting up the UEFI environment and flashing the EC and BIOS — tutorial" |

## `UEFI环境/Readme.txt`

> Put the `efi` folder in the root directory of the USB stick, and it becomes a UEFI environment.
>
> Note: it must be in the root directory, as the folders `EFI > BOOT > BOOTIA32.efi BOOTX64.efi`
>
> ```
>    EFI ->
>      Boot->
>             BOOTIA32.efi
>             BOOTX64.efi
> ```
>
> It can be used to flash the EC and the BIOS. This folder works on both 64-bit and 32-bit.

## `X210AI 搭建UEFI环境和刷EC BIOS教程 .docx`

> **Tutorial: setting up the UEFI environment and flashing the EC or BIOS**
>
> **Setting up the UEFI environment:**
>
> Put the `efi` folder in the root directory of the USB stick, and it becomes a UEFI environment.
>
> Note: it must be in the root directory, as the folders `EFI > BOOT > BOOTIA32.efi BOOTX64.efi` (same tree as above). It can be used to flash the EC and the BIOS. This folder works on both 64-bit and 32-bit.
>
> When done, insert the USB stick and press F12 at boot: there will be an EFI boot entry.
>
> Tip: BIOS or EC archives usually contain a batch script with the flash command; open it to see the command for the BIOS or EC.
>
> **Flashing the EC**
>
> Boot from the USB stick into the UEFI environment and switch to the USB stick's directory. You can run `FS0:` or `FS1:` or `FS2:`, where 0, 1, 2 are file-system volumes: switch between them to find which one is your boot stick.
>
> Go to the directory that contains the EC update command and the EC file, and run the EC flash command.
>
> If the EC is 128 KB, where `XX.bin` is the EC file:
>
> ```
> ifu.efi xx.bin 128
> ```
>
> If the EC is 64 KB:
>
> ```
> Ifu.efi xx.bin
> ```
>
> **Flashing the BIOS**
>
> In the same way, switch to the USB stick's directory, go to the directory that contains the BIOS update command and the BIOS file, and run:
>
> ```
> fpt.efi -f  bios.bin
> ```
>
> **Example:** to flash the BIOS and EC of the R51, with the BIOS and EC files on the USB stick.
>
> EC:
>
> ```
> FS0:
> cd SKU-R51_B0.8_E0.14
> cd EC
> ifu.efi ec.bin 128
> ```
>
> Wait for the flash to finish.
>
> BIOS:
>
> ```
> fs0:
> cd SKU-R51_B0.8_E0.14
> cd bios
> fpt.efi -f bios.bin
> ```
>
> Wait for the flash to finish.

*The tutorial says nothing about backups, power or errors. For the X210AI, use the procedure in [`firmware/README.md`](../../../firmware/README.md#flash), which adds the dump, the hash checks and the port check before `ifu`. Do not use `fpt.efi -f` without a verified BIOS backup ([docs 2.5](../../../docs/2-software-flashing.md#25-writing-the-bios-with-fpt)).*
