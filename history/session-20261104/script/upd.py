# Archived work script (2026-11-04). It updated the Italian README.md and TODO.md of the time
# after the first EC dump with ifu. The strings were translated into English on 2026-11-30, so
# they no longer match any file: kept only as a record, do not run it.
import sys
p='README.md'; s=open(p,encoding='utf-8').read()
def R(a,b):
    global s
    if s.count(a)!=1: sys.exit('NOMATCH %d: %s'%(s.count(a),a[:70]))
    s=s.replace(a,b)
R("| EC firmware | Analysed, patches checked statically (§2-§5) |",
  "| EC firmware | `EC0416` analysed, patches checked statically (§2-§5). **The board runs `V0.4.0`**, newer: compared with `EC0416` (§9) |")
R("| EC read | Several routes found, none tried on this board (§6, §7) |",
  "| EC read | **Succeeded with `ifu.efi /S 128 /k /j`**: two identical reads (§6). The other routes are untested (§6, §7) |")
R("| BIOS image | **Missing**: the BIOS has not been analysed (§1, §8, §10) |",
  "| BIOS image | Two identical 32 MiB reads kept locally, not analysed and outside the repo (§1, §8, §10) |")
R("**No tool has been run on an X210AI.** `ifu.efi`, `Fpt.efi` and the dumps have only been disassembled.",
  "**Run on the X210AI:** only `ifu.efi` in read mode (§6). **No write has been tried.** `Fpt.efi` and `ifu`'s write path have only been disassembled.")
R("""1. Software dump with `ifu.efi /S 128`, while the EC works (§6).
2. Continuity test of the 15 pins to the keyboard connector, starting from KSO1 on contacts 16 and 18 (§7).
3. Continuity test of contacts 1, 3, 7, 8, 9 and 10 of `EC_SPI1`: ground, EC 119, EC 100 and SMBus pins (§13).
4. Access to the keyboard connector: cable from a broken X201 keyboard or 40-position JAE AA01 plug, part number not yet found (§7).
5. RP2040 wiring, then `isp id` and `isp read` with a healthy EC. No writes before that (§7).
""","""1. Continuity test of the 15 pins to the keyboard connector, starting from KSO1 on contacts 16 and 18 (§7).
2. Continuity test of contacts 1, 3, 7, 8, 9 and 10 of `EC_SPI1`: ground, EC 119, EC 100 and SMBus pins (§13).
3. Access to the keyboard connector: cable from a broken X201 keyboard or 40-position JAE AA01 plug, part number not yet found (§7).
4. RP2040 wiring, then `isp id` and `isp read` with a healthy EC: compare the result with the `V0.4.0` dump. No writes before that (§7).
5. Recreate the keyboard patches on `V0.4.0` (§5).
""")
R("""| `dumps/EC0416.BIN` | `acaf8fed4b797f39d983849b916baaf61352832b337950fa9fb3225994cb6dca` | New EC, 131072 B, build `V0.3.2` 2025-04-15 18:20:35, md5 `7392fa5138c906ac17c7049fa69514e7` |
""","""| `dumps/EC-V0.4.0-20250723-read1.bin`, `-read2.bin` | `9b8334bd5d5986ce97dfc5d8503fa643a97d8abb6c6166ce181c0525ec722311` | **Firmware installed on the board**, read on 2026-11-04. 131072 B, build `V0.4.0` 2025-07-23 18:11:04. Two identical reads |
| `dumps/EC0416.BIN` | `acaf8fed4b797f39d983849b916baaf61352832b337950fa9fb3225994cb6dca` | April EC, **older than the installed build**. 131072 B, build `V0.3.2` 2025-04-15 18:20:35, md5 `7392fa5138c906ac17c7049fa69514e7` |
""")
R("""**BIOS image missing.** `fb.nsh` calls `MTLH-NB06_B0.2.bin`, which is not included: no project file contains firmware volumes, an ME region or BIOS markers.
""","""**BIOS image.** `fb.nsh` calls `MTLH-NB06_B0.2.bin`, which is not in the package. Locally there are `Bios dumps/full.bin` and `full2.bin`: 32 MiB, identical (SHA256 `dd6e311622b8c61fe8c51de8fef8f3ff28b625dffc5097836f12f5cd5b884669`), with a flash descriptor at `0x10` and `_FVH` volumes. They are not in the repo and have not been analysed.
""")
R("""**Rules:** fixed size 128 KiB""","""**Only applies to `EC0416`:** the `EC0416_*.BIN` files are based on `V0.3.2` and flashing them would roll back the installed firmware (§9). On `V0.4.0` bytes `0x0C35`, `0x0D17` and `0x0D5B` are at the same addresses, with the same values and context, so the patches can be recreated on the dump. Not done yet.

**Rules:** fixed size 128 KiB""")
R("""No route has been tried on the IT5571. Always start with read-only.
""","""The software route was tested on the board on 2026-11-04. The others were not. Always start with read-only.
""")
R("""| **Software** | `ifu.efi /S 128` | Yes | **Simplest**: no hardware. See below |""",
  """| **Software** | `ifu.efi /S 128 /k /j` | Yes | **Tested**: two identical reads. See below |""")
R("""```
ifu.efi /S 128
```

It saves 128 KiB to `ITEFW.bin` in the current directory. Routine `0x422C` only uses fast read `0x0B`, with no erases or writes, so it **cannot cause the brick described in §9**.

- It uses the same `0xDC` entry: the EC stops while reading and at the end is restarted with `0xFE`. Expect an abrupt power-off.
""","""```
ifu.efi /S 128 /k /j
```

Case matters. It saves 128 KiB to `ITEFW.bin` in the current directory. Routine `0x422C` only uses fast read `0x0B`, with no erases or writes, so it **cannot cause the brick described in §9**.

**`/k /j` are mandatory.** With `/S 128` alone you get a 0-byte file, on different volumes too (tested on a USB stick and on the EFI partition). `ifu` creates the file (`0x519B`), reads (`0x526F`), sends `0xFE` (`0x5294`) and only at the end closes the file (`0x5AFE` → `0x9F4C`): if the reset turns the machine off, the data never reaches the disk.

- `/j` sends `0xFC` instead of `0xFE`: the EC jumps to `0x0400` without a reset (`0x80C4`).
- `/k` skips the final `0xAE` (`0x52A9`), which is useless because `/S` does not send `0xAD`, and its wait with no timeout.
- The machine's behaviour at the end of the dump was not recorded. The EC restarts without a real reset: power off straight away with `reset -s`.
- It uses the same `0xDC` entry: the EC stops while reading.
""")
R("""- It does not work on a bricked EC.

""","""- It does not work on a bricked EC.
- The EFI partition is readable only by root: from Linux copy the dump with `sudo install -o $USER -g $USER -m 644`.

""")
R("""today there is no image to use for recovery.
""","""the two reads in `Bios dumps/` (§1) must be checked before treating them as a recovery image.
""")
R("""Watch the names: both builds call themselves `V0.3.2`, although they differ by 46,608 bytes. Only the older one contains `MTLH-NB06`. Use the date or the sha256 to tell them apart.
""","""Watch the names: both builds call themselves `V0.3.2`, although they differ by 46,608 bytes. Only the older one contains `MTLH-NB06`. Use the date or the sha256 to tell them apart.

### Comparing V0.4.0 and EC0416

Addresses in this section and the previous paragraphs refer to `EC0416` unless stated otherwise. The flash is performed by the **running** firmware, so for `ifu` it is `V0.4.0` that matters. `EC0416` only comes into play after the reset. `EC0416` is three months older: flashing it is a **downgrade**, not an update.

| Item | Result of the static comparison |
|---|---|
| Flash loop | Bank 1 identical from `0x8000` to `0x884B` |
| `0xDC` entry | Same chain and same bytes, except relocated addresses (`0xDC94` → `0xDC5E`) |
| PMC2 variant and `0xFC`/`0xFE` exit | Same apart from relocation (`0xD9D3` → `0xD99D`, `0xDAB3` → `0xDA7D`) |
| Protections and watchdog | Same registers in `0x1000-0x10FF` and `0x1E00-0x1FFF`: no new protection found |
| Pins | 103-entry GPIO table identical, shifted by `+0x1D` (`0x2660-0x2794` in `V0.4.0`) |
| Host commands | Same cases in the dispatch table (`0xF61E`, now `0xF5F0`) |
| EC space | Same 141 addresses in `0x0400-0x05FF` |
| Vectors and boot | Reset identical. Only three address bytes in `0x70-0x3FF` and `0x4A-0x4B` differ (`AF 5B`, see §3) |
| Keyboard | Table `0x0D03` and routine `0x0C09` at the same addresses |

**What really changes.** An instruction-by-instruction comparison with masked addresses gives 1542 differing blocks: 1181 are just relocations, 361 are structural, partly due to linear disassembly of tables. Almost all XRAM from `0x0823` has moved by `-0x28`.

- SMBus/I2C driver `0x1E00-0x2300` rewritten: `EC0416` uses registers `0x1CB0-0x1CBA` directly, `V0.4.0` goes through a per-channel table (21-byte entries).
- Logic changed in several places in banks 1 and 2, for example counters `0x001D/0x001E` removed, a condition on `0x00B0` replaced by `0xCE90`, constants `0x32→0x26` (`0xDD83`) and `0x03→0x04` (`0xED71`).
- **The meaning of these changes has not been decoded:** it is not known what `V0.4.0` fixes, nor whether the downgrade affects charging, USB-C PD, the fan or power-on.

**Conclusion.** The comparison shows no pin or interface incompatibility and the `ifu` path does not change, but it does not make the flash safe. All the weaknesses above still apply, the write has never been tried on this board and neither has ISP recovery. The `/S` read only confirms the `0xDC` entry, the read and the `0xFC` exit.
""")
R("""2. Save the current firmware with `ifu.efi /S 128` (§6) and check the dump.
""","""2. Save the current firmware with `ifu.efi /S 128 /k /j` (§6) and check the dump. Then power off: the flash must be done from a clean boot.
""")
R("""- BIOS image (§8).
- ACPI tables""","""- Analysis of the images in `Bios dumps/` (§1, §8).
- ACPI tables""")
R("""| **EC** (eFlash in the chip) | ISP from the keyboard connector (§7) + `EC0416.BIN` | Method from the datasheet, connections to work out |
| **BIOS** (external SPI chip) | Programmer on the chip (§8) | Needs a dump made **beforehand**: today we have none |""",
"""| **EC** (eFlash in the chip) | ISP from the keyboard connector (§7) + `dumps/EC-V0.4.0-20250723-read1.bin` | Method from the datasheet, connections to work out |
| **BIOS** (external SPI chip) | Programmer on the chip (§8) | Needs a verified dump: the ones in `Bios dumps/` have not been analysed yet |""")
open(p,'w',encoding='utf-8').write(s)
p='TODO.md'; s=open(p,encoding='utf-8').read()
R("""Status: static analysis complete (see README.md). No tool run on real hardware.
""","""Status: static analysis complete (see README.md). Only `ifu` read run on hardware; no write tried.
""")
R("""- [ ] Software EC dump: `ifu.efi /S 128` (hidden option, read-only) → compare with `dumps/EC0416.BIN` (size 131072, signature @0x40, 2 identical reads)
- [ ] BIOS dump before any flash: `fpt.efi -d full.bin` or `flashrom -p internal -r full.bin` (today no recovery image exists)
""","""- [x] Software EC dump: `ifu.efi /S 128 /k /j` (read-only, `/S 128` alone gives 0 bytes). Result: installed firmware `V0.4.0` 2025-07-23, newer than `EC0416` (`dumps/EC-V0.4.0-20250723-read*.bin`)
- [ ] Check and analyse `Bios dumps/full.bin` (32 MiB, 2 identical reads) before treating it as a recovery image
- [ ] Note how the machine behaves at the end of the dump with `/j`: back to the prompt, keyboard, `reset -s`
- [ ] Recreate the keyboard patches on `V0.4.0`; do not flash `EC0416` or `EC0416_*.BIN` without deciding on the downgrade (README §9)
- [ ] Decode what changes between `EC0416` and `V0.4.0` (SMBus driver, bank 1 and 2 logic)
""")
open(p,'w',encoding='utf-8').write(s)
