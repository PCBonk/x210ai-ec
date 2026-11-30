# Part 7: Coreboot

There is a coreboot port for the X210AI: [WheeledCord/coreboot-x210ai](https://github.com/WheeledCord/coreboot-x210ai), branch `x210ai`, by Fionn Cassidy. It is a coreboot fork with the board in `src/mainboard/51nb/x210ai/`. **Nothing has been written to or booted on our board yet.** Patches, configuration, tools and guide are in the [x210ai-coreboot](https://github.com/marcocancarini/x210ai-coreboot) repo, which is the up-to-date reference: this part keeps the comparison with the board.

| Item | Status on 2026-11-06 |
|---|---|
| Fork | 25 commits on top of coreboot, last push 2026-09-01. No open issues |
| Upstream | [CL 94886](https://review.coreboot.org/c/coreboot/+/94886) `mb/51nb/x210ai: Add new mainboard`: status `NEW`, patch set 4, Verified+1, no Code-Review, last comment 2026-09-08. coreboot `main` only has `51nb/x210` |
| Platform | Meteor Lake U/H (`SOC_INTEL_METEORLAKE_U_H`, `FSP_TYPE_IOT`), payload of your choice |
| Tested by the author | Core Ultra 7 165H with a 3000×2000 panel: Linux, NVMe, SATA, WiFi, Bluetooth, Ethernet, ALC1220 audio, eDP, HDMI/DP, USB, S3 |
| Not tested | TPM, Thunderbolt/USB4, WWAN, 185H variant. The port says PTT is not enabled, but on our board it is active: `tpm_crb_acpi`, CRB at `0xFED40040`, `PttSupported=Yes` in the ME config |

## 7.1 Checks against our board

| Item | Coreboot port | Our board | Result |
|---|---|---|---|
| Flash layout | `board.fmd`: 32 MiB, descriptor 16K, ME 8260K, DevExp2 10156K, BIOS 14 MiB at 18 MiB | Descriptor of the two dumps in `dumps/bios/` and of `history/diagnostics-20261017/full_dump.bin`: DESC `0x0-0x3FFF`, ME `0x4000-0x814FFF`, DevExp2 `0x815000-0x11FFFFF`, BIOS `0x1200000-0x1FFFFFF` | **Identical** |
| BIOS chip | WSON-8, SPI, soldered | W25Q256JW, 1.8 V, read by the kernel. Package not checked by eye | Corrects [5.4](5-hardware.md#54-bios-chip), which said SOIC-8 |
| Boot Guard | Active from the factory: coreboot does not start until it is disabled | `MSR 0x13A = 0x30000006f`: verified boot and measured boot active (`history/diagnostics-20261017/summary.txt`) | **Agrees.** It must be disabled first |
| Manufacturing mode | `setpci -s 00:16.0 0x40.l` must give `90000255` | `90000255`, read as root on 2026-11-06 | **Agrees.** Coreboot is possible |
| EC | IT5571E on eSPI, ports `0x62/0x66`, SCI on GPE `0x6E` | Same chip ([5.1](5-hardware.md#51-ec)) | Agrees |
| EC RAM | `ec.asl`: lid `0x7F` bit 0, AC `0x80` bit 0, battery `0x81-0x93` | `history/diagnostics-20261017/ec_ram.bin`: `0x7F=01` (lid open), `0x81=09` (battery present, bit 3), design capacity 8658, design voltage 11100 mV, 238 cycles, 2554/5254 = 49 %, and `0x92=0x31` = 49 | **Values consistent** with the port's map |
| EC events | `_Q0A` AC, `_Q0B` battery, `_Q0C` lid, `_Q54` power button | The original DSDT (`acpi.dat`) also has `_Q06`, `_Q07`, `_Q3B-_Q3F`, `_Q53`, `_Q69`, `_Q70`. Only `_Q06` and `_Q07` do anything: they call `DHCF(3)` and `DHCF(2)`, the brightness method (`HBRT`, `BRTN`, `BRTL`). The other 8 are empty methods | **Brightness keys are missing**, the rest is not needed |
| Internal flashing | `flashrom -p internal --ifd -i bios -N -w build/coreboot.rom` | In the diagnostics flashrom used `/dev/mtd0` ("Opaque flash chip"): the kernel driver holds the controller and regions and protections are not visible | The kernel SPI driver must be unbound first |

## 7.2 Does flashing coreboot touch the EC?

**No, the EC firmware is not touched.** They are two different memories:

| | EC firmware | BIOS / coreboot |
|---|---|---|
| Where it lives | 128 KiB eFlash **inside** the IT5571 ([1.2](1-firmware-dump.md#12-architecture-and-memory-map)) | External 32 MiB WSON-8 SPI chip ([5.4](5-hardware.md#54-bios-chip)) |
| Who writes it | `ifu.efi` through the running EC firmware ([2.4](2-software-flashing.md#24-writing-the-ec-with-ifu-risks)), or ISP from the keyboard connector ([6.3](6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)) | `flashrom -p internal`, `Fpt.efi`, programmer on the chip |
| In the flash descriptor | **No EC region**: region 8 is empty in both dumps in `dumps/bios/` | DESC, ME, DevExp2, BIOS |

So `flashrom ... -i bios` cannot reach the eFlash, and neither can writing the whole chip to disable Boot Guard. `EC-V0.4.0-all-keys.bin` stays as it is. The port contains no code that sends commands to the EC: it only uses the eSPI bus, the ACPI in `ec.asl`, which reads EC RAM over `0x62/0x66`, and the PS/2 controller.

What does change is **how the system uses the EC**, without modifying it:

- **Keyboard:** reaches the OS from the EC's KBC on `0x60/0x64` ([1.4](1-firmware-dump.md#14-keyboard-iso-and-jis)), and the port declares the PS/2 controller (`ps2_controller.asl`). The Fn combinations that the EC turns into scancodes ([1.4](1-firmware-dump.md#14-keyboard-iso-and-jis)) do not depend on the BIOS.
- **Brightness:** goes through the `_Q06` and `_Q07` events, which the port lacks. With coreboot the brightness keys should not work until they are added to `ec.asl` (deduced from the DSDT, not tested).
- **Fan:** unchanged, because the curve is in the EC firmware ([part 3](3-fan-curve.md)).
- **eSPI:** if the BIOS misconfigures the bus, keyboard, battery and lid stop reaching the OS. The EC firmware stays intact anyway, and putting the original BIOS back restores everything.

## 7.3 Order of operations

1. **Backup:** two fresh reads from 2026-11-06, identical to each other, are kept outside the repo. A current one is needed before writing.
2. **Manufacturing mode:** confirmed, `90000255`.
3. **Disable Boot Guard** with Intel MFIT, on your own dump: `mfit.exe --decompose dump.bin --saveconfig config.xml`, then `BtGuardProfileConfig` from `Debug Profile` to `Boot Guard Disabled`, then `mfit.exe --loadconfig config.xml --build dump_bgdisabled.bin`. The author uses MFIT 18.0.10.2285. We built the image with MFIT 18.1.18.2749, not yet tried on the board. MFIT is Intel software and is not in the repo.
4. **Write the image with Boot Guard disabled** and check that the original BIOS still boots. This write also touches the regions outside the BIOS, not just coreboot's 14 MiB.
5. **Write coreboot** to the BIOS region only: descriptor, ME and DevExp2 stay as shipped.

## 7.4 Risks and weak points

- **Prebuilt image:** the fork used to ship an image with Boot Guard disabled, removed on 2026-08-29 (`ae8c1be92e`) after review: it did not work for two users, one with a 185H and one with a 165H, while their own modified dump did. The fork's main `README.md` still mentions `x210ai-bootguard-disabled.bin`: a leftover, that file is gone. Only use your own dump.
- **Thunderbolt** (review by Maya Matuszczyk): `tbt_pcie_rp0` should be `tbt_pcie_rp1`, the link to `pmc_mux` is missing, and the retimer power GPIO is unknown. With the fixes Thunderbolt only works sometimes.
- **USB-C:** according to the author it only works sometimes, with both coreboot and the original BIOS. It may depend on the board or on the EC. PD is handled by the EC ([1.2](1-firmware-dump.md#12-architecture-and-memory-map)): this matters for this project too.
- **PCIe:** a reviewer reports that on their board one root port of `devicetree.cb` is not found and gets disabled.
- **S3:** only works with `INTEL_TME` disabled, because the RAM key does not survive suspend.
- **Recovery:** if the machine no longer boots, you need the T48 on the WSON-8 chip ([6.5](6-hardware-and-recovery.md#65-programmer-on-the-bios-chip)) with the factory dump, from another Windows PC. There is no other way. Flashing from inside is possible, but only with this recovery already in place.
