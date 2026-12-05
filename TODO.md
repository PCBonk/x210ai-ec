# TODO — X210AI EC (IT5571)

Status on 2026-11-08: `EC-V0.4.0-all-keys.bin` is on the board, with ISO and JIS keys, Fn↔L-Ctrl swap, Back, Forward, ThinkVantage, Fn release and Fn combinations confirmed. Versions and procedures in [`firmware/README.md`](firmware/README.md), analysis in the parts of [`docs/`](README.md#parts-of-the-project). For the fan, patches, SSDT and OS-side tool are ready but never used on the board.

Since 2026-11-09 the next step is the **disaster recovery test** on a spare EC chip, programmed on the bench with a dedicated programmer ([`RECOVERY.md`](RECOVERY.md)). The point is to have a tested way back before writing any more changes to the EC. The fan checks (PWM, tachometer, voltages with the multimeter) come after.

**Hardware on hand (2026-11-30):** an RP2040 board and an RP2350 board, available for the ISP route from the keyboard connector (docs 6.3; the ISP firmware is built for the RP2040, the RP2350 is untested). The blank IT5571E-128 chip has been ordered and is awaited. Details: [`RECOVERY.md`](RECOVERY.md#hardware-on-hand).

## Disaster recovery test on a spare chip, in order

Goal: be able to program an IT5571 with the board's own firmware off the board, before writing any more changes to the EC. If a change makes the board unusable and ISP is not enough, the final route is to replace the chip with one already programmed and verified ([docs 6.6, 6.7](docs/6-hardware-and-recovery.md#67-spare-ec-chip)). Nothing here touches the board.

**1. Purchase**

- [x] Order blank **IT5571E-128** chips, **LQFP-128** package (14×14 mm, 0.4 mm pitch): manufacturer part `IT5571E-128/CX`, JLCPCB/LCSC **C24833823**, or AliExpress/eBay. **Not** the VFBGA `IT5571VG-128` (C7429720), which does not fit the footprint. Ideally two: one for the tests, one as the spare. **Ordered, awaiting delivery (2026-11-30)**
- [ ] On delivery, photograph the marking and compare it with the chip on the board (rev. 2). Note supplier, price and marking in `RECOVERY.md`
- [ ] Dedicated programmer with **IT5571E in its list of supported chips**, checked on the manufacturer's site or software **before** buying. The T48 does not support ITE EC chips (docs 6.7). Note model, software version and chosen entry
- [ ] **LQFP-128 0.4 mm pitch** socket or adapter compatible with that programmer

**2. Bench tests, on the test chip**

- [ ] Read the chip ID and the blank flash. Save the read and note the value of the blank bytes
- [ ] Write `dumps/ec/EC-V0.4.0-20250723-read1.bin` (original `V0.4.0` firmware, 128 KiB)
- [ ] Read back and compare: SHA256 equal to the one in `dumps/SHA256SUMS`. Repeat the read twice
- [ ] Erase, rewrite `firmware/patched/EC-V0.4.0-all-keys.bin`, read back and compare with `firmware/SHA256SUMS`
- [ ] Check whether the programmer handles the protected areas (P0BA0R/P0BA1R, [`refs/datasheet/`](refs/datasheet/README.md), pages 158-159). The read must contain the 16B-signature at `0x40` (docs 1)
- [ ] Note times, settings and software messages: they become the procedure in `RECOVERY.md`

**3. Spare chip**

- [ ] Program the second chip with the original `V0.4.0`, verify it and keep it in an antistatic bag labelled with name and hash
- [ ] Write the full procedure in docs 6.6: when to use `ifu`, when ISP from the keyboard connector, when to replace the chip

**4. After the test**

- [ ] Resume the fan checks (section below), then the EC fan patch. Step 5 of the section below requires this test to be finished

## Charging on 65 W adapters, in order

Analysis and measurements in [docs 9](docs/9-charging.md). With a weak 65 W adapter (Ugreen), the charger drops the adapter for about 1 s every 60 s, during an input current peak. A 100 W adapter is fine.

- [x] Check the Ugreen 100 W with `k2_log.py events --duration 240` — **done (2026-12-04): no `ADP=0` line**, no dropout in 240 s; the ~4 A peaks are there but Vmin stays at 19.28 V (docs 9.4). Use it as the main adapter
- [x] Test without a patch: PL2 at 30 W (`constraint_1_power_limit_uw`), then `k2_log.py events --duration 240` with the Ugreen. **Done (2026-12-04): the dropouts stay** — 3 in 240 s at PL2 64 W, 4 at PL2 30 W (docs 9.4). The peak is not from the CPU power limit; the EC input current patch remains the fix
- [ ] Find the cause of the 60 s peak (docs 9.5, 9.8, 9.8.1). **Exonerated:** the charger write round (15.0 s, the dropout happens between rounds, no register changes), the CPU (package RAPL flat), PROCHOT, PL2. **Found (2026-12-04):** the EC measures the adapter input current on an ADC channel the firmware never reads (`0x0380/0x0381`, 16-bit, 30 ms, ~75 counts/A, docs 9.8.1) — it sees the 250 ms episodes but not the 10-20 ms spikes. Events only while charging, period follows the state of charge; a "crazy phase" with the ACOK bouncing every 1-1.5 s was caught at 48-49 %. **Next, hardware:** DC clamp or oscilloscope on the battery pack (charge current and pack voltage during one episode) to settle whether the battery briefly charges at 2x or discharges; candidates are the bq24780S charge loop or the Simplo gauge acting on its FETs (periodic OCV measurement)
- [ ] With the multimeter: GPI4 (EC, port I bit 4) wired to the bq24780S ACOK; divider resistors on ACDET for the threshold; charger chip marking
- [x] Check in the emulator that `0xBD38` writes the new values — **done (2026-12-04): `tools/emulator/charge_check.py`, all ok** (InputCurrent `0x1380` → `0x0C80`, everything else unchanged; also found: battery-valid flag = bit 1 of `0x0340`, `0xCE90` truth table, docs 9.6)
- [x] Generate the image `EC-V0.4.0-all-keys` with the **adaptive input limit, graduated** — **done (2026-12-05): `EC-V0.4.0-all-keys-adaptive.bin`**, built by `tools/host/patch_input_limit.py` from the all-keys image, CRC recomputed, byte-identical to the emulator's `apply()`; public byte list in `firmware/edits/EC-V0.4.0-all-keys-adaptive.txt` (136 lines). Design and tests: docs 9.6, `tools/emulator/adaptive_check.py` all ok (33 checks). Graduation agreed on 5 December: the first dropout only arms a 90 s window, a second dropout inside the window steps InputCurrent down 512 mA (`0x1380 → 0x1180 → 0x0F80 → 0x0D80 → 0x0C80` floor), adapters that hold keep full power. The one-byte fixed `0x0C80` variant (`0xBD4B`) stays as fallback, already tested (`charge_check.py`)
- [ ] Flash **only after** the disaster recovery test. After flashing, repeat the K2 measurements with the Dell 65 W, Ugreen 65 W, Sungdeal 65 W and Ugreen 100 W. With the graduated adaptive patch expect: with the Ugreen 65 W the first dropout only arms the window, then about four more dropouts over 3-4 minutes while the limit walks down to `0x0C80`, then no more; nothing at all with the adapters that hold (Dell, Sungdeal, 100 W)
- [x] ~~Later: input limit from the USB-C PD contract (decode the PD code in bank 0).~~ **Replaced by the adaptive limit** (docs 9.6): no PD decoding needed, and barrel adapters are protected too

## Hardware session: fan, in order

**Postponed until after the disaster recovery test.** The checks are to determine PWM, tachometer and voltages on the fan connector with the multimeter (step 2), before any patch.

Each step uses the results of the previous one. Tool: `tools/host/ec_fan.py` (docs 4.8). Hypotheses to compare: docs 5.5 and 8.7.

**1. Reads from the OS, no changes**

- [ ] `sudo modprobe ec_sys`, then `ec_fan.py status`: mode `0x10`, factory curve, `0xC9-0xCA` at 0 (offsets chosen for patch 8.8, they must stay 0)
- [ ] `ec_fan.py log --out idle.csv` for 5 minutes at idle, then `load.csv` with 22 threads: EC temperature against `coretemp`, duty. Also needed for the case of the fixed 54 °C (part 3)
- [ ] `ec_fan.py i2ec` at idle and under load. It checks the chip ID before continuing. A count that follows the duty proves that the tachometer reaches EC 47 and already gives the RPM. Fixed or `FF`: no conclusion (L8), move to step 2. Also look at `GPCRD6` (must be `0x00`) and the data-valid bits in `TSWCTLR`/`ZINTSCR`

**2. Fan and connector, without disconnecting anything**

- [ ] Count the connected fans, photograph connector and wires: 3 or 4 wires, colours. The [tpart.net](https://www.tpart.net/product/x210ai-custom-fan/) photo shows 3 wires, but it is the fan for sale
- [ ] Board off, no charger or battery: continuity from the back of the connector to ground, EC 47 (TACH0A, maybe with a series resistor), EC 24 (PWM0). With 3 wires no pin should reach EC 24. Note the component between EC 24 and the +V wire (MOSFET or regulator)
- [ ] With the fan running, below 100 % duty: multimeter in V and in Hz, or logic analyser, on +V and TACH, at idle and under load. Compare with the table in docs 8.7:
  - 20 kHz on +V: switched supply
  - 0 Hz on +V with a voltage that changes with load: linear driver
  - TACH at 2 pulses per revolution: frequency that follows the RPM. Bursts at 20 kHz: switched
- [ ] Also measure EC 24, 25, 47, 48: PWM at 20 kHz confirmed, tachometer present
- [ ] Update `tools/emulator/fan_plant.py` (driver, pulses per revolution, maximum RPM) and rerun `fan_sim.py`. With a switched driver the tachometer has to be redesigned (filter, or read only at 100 %)

**3. Real fan curve** (docs 3.5, 4.5)

- [ ] With `ec_sys write_support=1`, try one table point (docs 4.5): confirms that command `0x81` reaches the curve
- [ ] Manual mode `0x90`, duty from 0 to 152 in steps: RPM (from `i2ec` or from TACH in Hz), noise, minimum start duty from standstill and stop duty. **Go back to `0x10` before any suspend**
- [ ] Check that the values written to the table survive reboot and suspend
- [ ] Choose the new curve. Put the measured RPM into `_FPS` of `firmware/acpi/x210ai-fan.asl` and the minimum start duty into `fan_plant.py`

**4. SSDT without EC patch** (docs 4.7)

- [ ] `iasl firmware/acpi/x210ai-fan.asl`, load it with mkinitcpio's `acpi_override` hook, reboot
- [ ] `dmesg`: table accepted. `XTZ0` must give the real temperature, `XFAN` must appear as a sixth fan
- [ ] Write `cur_state` of its `cooling_device`: with `ec_fan.py status`, `0xC9` must change and `0xCA` read 255. The fan must not change, because without the patch those bytes have no effect
- [ ] Check whether kernel 7.3 exposes the `_FST` RPM in hwmon

**5. EC patch and flash** (docs 8.5, 8.6, 8.8)

- [ ] Decide the contents: tachometer (8.6), host control (8.8), curve fixes (8.5), and the `SAFE_C` threshold
- [ ] Merge `host_ctl.py` and `fan_fix.py`, which both hook `0xB60B` and `0xBB36`: hysteresis, then the choice between request and curve. Redo all the tests and the simulator scenarios
- [ ] Extend `tools/patch_keyboard.py` to write the image: CRC, signature, rules of docs 2.1
- [ ] Before the flash, a tested recovery route: spare chip programmed on the bench (section above), ISP via RP2040 read-only, or a programmer (parts 5 and 6)
- [ ] After the flash: `status` with the RPM in `0x74`, `request 30 --timer 5` and expiry, `request --forever` and suspend (on resume the curve must come back), `auto`, SSDT with the patch

## To do

### Repo

- [ ] Prune the parts of `history/` that are no longer useful (`history/README.md`)

### Part 1: dump and firmware

- [ ] Record the hash of the `all-keys` dump: it must start with `d96e1b3e6a4f`, then save it in `dumps/ec/`
- [ ] Decode what changes between `EC0416` and `V0.4.0` (SMBus driver, bank 1 and 2 logic)
- [ ] Find out whether the boot ROM checks the CRC
- [ ] Analyse `dumps/bios/BIOS-X210AI-20261104-read1.bin` (32 MiB, two identical reads) before treating it as a recovery image

### Part 2: software changes

- [ ] Find `MTLH-NB06_B0.2.bin` and use `history/diagnostics-20261017/acpi.dat` to close the analysis of the brick in `ifu`: leftover byte on port 0x62 → `EC ACK Fail` → erase of block 0 → `Verify Fail`

### Part 3: fan curve

Measurements and choice of the curve: hardware session, step 3.

- [ ] Find out why in the first test the EC temperature stayed at 54 °C: 2 minutes of fast reads (52 bytes per second) against 2 minutes of slow reads, at idle (docs 8.2, `history/fan-test-20261107/`)
- [ ] Decode `0x04FB` and `0x00C2`, which hold the fan stopped through `0xCE71`

### Part 4: ACPI control

- [ ] Decide the final route: EC patch with SSDT (session above) or coreboot, which can include the same methods in `ec.asl` (docs 4.3)

### Part 8: fan firmware analysis

I2EC read, patch and flash: hardware session, steps 1 and 5.

- [ ] Evaluate the fail-safe at boot: the first PECI reads may fail
- [ ] Also cover the case of a stalled OOB channel, currently excluded from the error check
- [ ] Decide whether to add a thermal threshold in the EC (L5 in docs 8.2)

### Parts 5 and 6: hardware

Full list of measurements in docs 6.1. The fan is in the hardware session, step 2.

- [ ] Continuity test of the 15 KSO/KSI signals from the keyboard connector to the EC pins (docs 6.3; KSO1 photo = contact 16, schematic = 18). Completes the EPP map for the RP2040
- [ ] ISP via RP2040 READ-ONLY: `isp hello / lines / enter --mode powerup / id / read -o x210ai-ec.bin -s 128 --no-exit`. Never `write` before the dump is verified
- [ ] Measure `EC_SPI1` contacts 1, 3, 7, 8, 9, 10 (ground, EC 119 = GPG6, EC 100 = GPG2, SMBus 87/88, 115/116, 117/118). FSPI already mapped on contacts 2, 4, 5, 6
- [ ] Measure whether the board has an external pull-up on the HOTKEY line
- [ ] Look at the BIOS chip: marking and package size. Model and voltage already read: W25Q256JW, 1.8 V
- [ ] Get the WSON-8 adapter for the T48 and set up the second PC with Xgpro

### Part 7: coreboot

Reference: [x210ai-coreboot](https://github.com/PCBonk/x210ai-coreboot), `docs/STATO.md`.

- [ ] Follow [CL 94886](https://review.coreboot.org/c/coreboot/+/94886): on 2026-11-06 it is `NEW`, with no Code-Review

## Done

- [x] BIOS dump: 33554432 bytes, sha256 `dd6e3116…4669`, two identical reads, valid flash descriptor at `0x10`
- [x] Analysis of `usb-tools/ifu.efi` (ITE Flash Utility 2.3.1a, sha256 `16c08273…8176`): `ifu.efi /S 128` alone gives 0 bytes because the `0xFE` reset comes before `fclose`
- [x] EC dump with `ifu.efi /S 128 /k /j`: original `V0.4.0` firmware of 2025-07-23
- [x] CRC `0x4A-0x4B`: CRC-16/CMS over the image excluding the signature, confirmed on three builds (docs 1.3)
- [x] `V0.4.0` patch with `tools/patch_keyboard.py` and verification with `tools/emulator/`
- [x] Four successful flashes with `ifu`: `EC0416`, `iso-jis`, `iso-jis-fn-ctrl-swap`, `all-keys`
- [x] ISO and JIS keys, Back, Forward and ThinkVantage confirmed with `evtest`
- [x] Fn release before the key and Fn combinations confirmed on the board
- [x] HOTKEY reaches GPH7 and contact 36 is grounded: deduced from the working swap, not measured
- [x] Understand why `history/diagnostics-20261017/full_dump.bin` differs from `dumps/bios/`: descriptor and DevExp2 identical, only ME areas (data partitions) and BIOS (start of region) change, also between 04/11 and 06/11. Consistent with runtime data
- [x] BIOS dumps removed from the repo and its history, GPS removed from the photos: the dumps stay local only
- [x] Fan curve found in the EC firmware (`0xB841`, `0xB9E9`): 8 points from 40 to 80 °C
- [x] EC write command: no filter on offsets (`0xD90E`), curve writable from the OS. From the code and the emulator, not yet tried on the board
- [x] Fan modes, manual mode `0x90`, ramp dividers `0x4C/0x4D` and `0xCE90` decoded, hysteresis with no effect (`tools/emulator/fan_check.py`)
- [x] Read-only tests with `ec_sys` at idle and under load: the EC temperature follows `coretemp`, duty 92 % with steady load, hunting confirmed (docs 8.2)
- [x] Temperature chain: PECI GetTemp over eSPI OOB, errors ignored (`0x9508`), PECI codes read as 110 °C
- [x] Fan fix tested in the emulator (`tools/emulator/fan_fix.py`), no image generated
- [x] ACPI fan objects: `FAN0-4`, `TZ00` and `TFN1` do not reach the EC, `acpitz` is stuck at 27.85 °C
- [x] Coreboot port compared with the dumps: identical flash layout, Boot Guard active, consistent EC RAM map
- [x] Read `setpci -s 00:16.0 0x40.l` on the board: `90000255`, manufacturing mode confirmed
- [x] Add the `_Q06`/`_Q07` events (brightness, `DHCF`) to `ec.asl`: patch in x210ai-coreboot, to be tried on the board
- [x] MFIT on our own dump to disable Boot Guard: image built, not yet written. Never someone else's image
- [x] Tachometer patch (docs 8.6, `tools/emulator/tach_read.py`): same registers as system76/ec, double read, raw count in `0x74-0x77`. Tested in the emulator
- [x] Fan hardware simulator (docs 8.7, `fan_plant.py`, `fan_sim.py`): real task every 100 ms with driver, fan, tachometer and temperature modelled. Table of what to read on the connector for each hypothesis
- [x] Host control patch (docs 8.8, `tools/emulator/host_ctl.py`): request and timer in `0xC9-0xCA`, curve above 85 °C, back to the curve on suspend or expiry. Tested in the emulator and the simulator
- [x] Draft SSDT with ACPI 4.0 fan and a real thermal zone (docs 4.7, `firmware/acpi/x210ai-fan.asl`): compiles without warnings, never loaded
- [x] OS-side tool `tools/host/ec_fan.py` (docs 4.8): `status` tested on the 17 October dump, the rest never run
- [x] Repo translated into English and tidied up; spare chip to buy made explicit in `RECOVERY.md` (2026-11-30)
- [x] Guide for third parties, `GUIDE.md`, with three paths (ready-made images, script, by hand) and the byte lists in `firmware/edits/`, each checked to reproduce the images in `firmware/patched/` (2026-11-30)

## Safety rules (docs 2.1, 2.2, 2.4, 4.6, 5.2)

- Never write before a verified read. First write via ISP: a single sector rewritten with its own content (`-R`)
- Patches: 16B-signature at `0x40` intact except for the CRC at `0x4A-0x4B`, to be recomputed; tables not moved; do not touch the `0xDC` handler or the flash loop
- `ifu`: check port `0x66`, always pass the `128` parameter, photograph the screen, never USB-C power alone
- EC space: write only the offsets in docs 4.5, plus `0xC9-0xCA` after patch 8.8. Never suspend in manual mode `0x90`: on resume the fan stays stopped
- I2EC: only with `ec_fan.py i2ec`, which stops if the Super I/O ID is not `0x5570` or `0x5571`. EC memory reads only
- `EC_SPI1`: do not power the board from the connector, do not force the test mode straps (FSCK, GPG6, FMISO, FMOSI, FSCE#, GPG2) at power-on, levels at most 3.3 V
- Keyboard connector: swap it only with the machine off, without charger and battery
- EC replacement: only with a spare chip already programmed and verified on the bench ([`RECOVERY.md`](RECOVERY.md))
