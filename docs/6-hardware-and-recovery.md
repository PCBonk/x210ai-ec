# Part 6: Hardware changes, missing measurements and recovery

What can be done on the board and what still has to be measured. None of these routes has been tested on this board. The short, actionable version of the recovery plan, including **which chip to buy**, is in [`RECOVERY.md`](../RECOVERY.md).

## 6.1 Missing measurements

All the measurements still to do, most useful first. Board powered off unless stated.

| Area | Measurement | How | What for |
|---|---|---|---|
| Keyboard connector | 15 KSO/KSI signals to the EC pins, starting from KSO1 (contact 16 or 18) | Continuity tester, [6.3](#63-rp2040-guide-isp-from-the-keyboard-connector) | Map for recovery through the RP2040 |
| Keyboard connector | Voltage on an idle KSI, about 3.3 V | Multimeter, powered | Safety of the Pico |
| Keyboard connector | Supplies on contacts 35 and 38, TrackPoint on 37, 39, 40 | Multimeter, powered | What not to connect |
| Keyboard connector | `HOTKEY` contact, contact 36 to ground, external pull-up on the line | Continuity and ohms | Today they are deduced from operation |
| `EC_SPI1` | Contacts 1, 3, 7, 8, 9, 10: ground, EC 119, EC 100, SMBus | Continuity tester, [6.8](#68-guide-identifying-the-pinout) | Find out whether the port carries test mode or DBGR/SMB |
| `EC_SPI1` | Level of VFSPI (pin 106) and of contact 1 | Multimeter, in standby | Safe levels for sniffing |
| `EC_SPI1` | Connector latch type, contacts on top or bottom | By eye | Choice of cable |
| EC chip | Full marking | By eye | Confirm the LQFP variant before buying the spare ([`RECOVERY.md`](../RECOVERY.md)) |
| BIOS chip | Marking and size of the WSON-8 package | By eye, calipers | Choice of adapter for the T48 |
| Fan | Number of fans, connector, wires | By eye | [3.4](3-fan-curve.md#34-assessment), [5.5](5-hardware.md#55-fan) |
| Fan | PWM on EC 24 and 25, tachometer on EC 47 and 48 | Logic analyser or oscilloscope, in S0 | Confirm the 20 kHz and the presence of the tachometer |
| Fan | RPM and noise against duty, minimum start duty | [3.5](3-fan-curve.md#35-what-to-measure) | Choose the new curve |
| Board | Photo of the bottom side | Disassembly | Vias of contacts 3, 6, 8 and 10 of `EC_SPI1` |

## 6.2 Possible modifications

**Before anything else:** a tested recovery route. Today a bricked EC means rework.

| Modification | What it takes | What it gives | Status |
|---|---|---|---|
| **Programmer for the IT5571 + spare chip** | Programmer with IT5571E in its supported list, LQFP-128 0.4 mm socket, spare **IT5571E-128** chips | Chip programmed and verified off the board | **Next step**: chip ordered and awaited, programmer and socket to choose ([6.7](#67-spare-ec-chip), [`RECOVERY.md`](../RECOVERY.md)) |
| **ISP access from the keyboard connector** | Cable from a broken X201 keyboard or JAE AA01 plug, Pico (RP2040 on hand, RP2350 also available), 15 × 1 kΩ resistors | EC read and recovery without `ifu` | To build ([6.3](#63-rp2040-guide-isp-from-the-keyboard-connector)) |
| **WSON-8 adapter for the T48** | Adapter of the right size, Windows PC with Xgpro | BIOS recovery, prerequisite for coreboot | To get ([6.5](#65-programmer-on-the-bios-chip)) |
| **Wire to DBGR/SMB** | To be assessed after mapping `EC_SPI1`, FT232H | Second ISP and debug route | Depends on the measurements ([6.4](#64-reading-with-dbgrsmb)) |
| **FSPI sniffing** | Logic analyser, 10-pin 0.5 mm FFC cable | Find out whether the port is active at boot | Listen only ([6.8](#68-guide-identifying-the-pinout)) |
| **Fan tachometer** | To be assessed after measuring. If the fan has the wire and it does not reach EC 47, a link | Readable RPM, with an EC patch | Hypothesis ([5.5](5-hardware.md#55-fan)) |
| **Replacing the EC chip** | LQFP rework, chip already programmed and verified | Board repaired if the chip is dead or ISP fails | Last resort ([6.7](#67-spare-ec-chip)) |

The Fn pull-up needs no modification: `all-keys` already enables it.

## 6.3 RP2040 guide: ISP from the keyboard connector

**Not tested on the IT5571.** The project is tested on the IT5261 (ThinkPad T14s), where it read and updated the firmware. The signals match the IT5570 datasheet (section 7.24.3.1, Table 5-19, Table 5-21), but the T14s connector numbering does not apply here: the connections must be worked out on the board.

| Operation | Verdict | Reason |
|---|---|---|
| **Read** | **Likely** | The datasheet provides ISP over EPP, the firmware does not disable DBGR/EPP ([5.2](5-hardware.md#52-ec_spi1-debug-port)) and the tool handles `0x5xxx` IDs. `-s 128` forces the size |
| **Write** | **Possible, not yet safe** | The tool can write, but the open points below remain |

Entry happens at power-on with the strap `KSI[5,4,2,1]=0011b`, with VSTBY present and the EC soldered on the board. It does not depend on the firmware: in principle it works with a bricked EC too.

### Connections

A **1 kΩ resistor in series on every line** (470 Ω-1 kΩ), 15 in total.

| Pico GPIO | Pico pin | EC signal | EC pin (LQFP-128) | Function |
|---|---|---|---|---|
| GP0-GP3 | 1, 2, 4, 5 | KSO0-KSO3 | 36-39 | PD0-PD3 |
| GP4-GP7 | 6, 7, 9, 10 | KSO4-KSO7 | 40-43 | PD4-PD7 |
| GP8 | 11 | KSI0 | 58 | STB# |
| GP9 | 12 | KSI1 | 59 | AFD# |
| GP10 | 14 | KSI2 | 60 | INIT# |
| GP11 | 15 | KSI3 | 61 | SLIN# |
| GP12 | 16 | KSI4 | 62 | Strap, held low |
| GP13 | 17 | KSI5 | 63 | Strap, held low |
| GP14 | 19 | KSO9 | 45 | BUSY |
| GND | 3, 8, 13, 18 | Board ground | Not from the connector | Screw or USB shield |

The GPIO map is in `firmware/hwconfig.h` of the RP2040 project: PD0-PD7 must stay on 8 consecutive GPIOs.

**Never connect the Pico's `3V3` or `VBUS` to the board:** only ground is shared.

Connector and contact map: [5.3](5-hardware.md#53-keyboard-connector).

### Finding the contacts

1. Board off, no battery and no keyboard.
2. Multimeter in continuity mode: one probe on the EC pin, the other on the keyboard connector contacts.
3. Note the contact for each of the 15 signals. The orientation may turn out mirrored.
4. With the board powered, measure an idle KSI: about 3.3 V. **If you see 5 V, stop.**

Do not solder on the EC pins (0.4 mm pitch). The vias are the candidates to evaluate: thin enamelled wire, anchored to the board, if they are exposed. Otherwise you need the mating connector with a custom breakout, or the connector terminals. With the keyboard unplugged nothing else drives these lines.

### Read-only

1. Holding BOOTSEL, copy `firmware/prebuilt/ite_pp_isp_pico.uf2` from the RP2040 project to the Pico.
2. On the Linux PC run `host/setup_venv.sh` and install the udev rules.
3. Remove the battery and leave the charger unplugged. Do not press the power button.
4. Run the commands, with `isp` short for `host/.venv/bin/python host/ite_pp_isp.py`:

```
isp hello
isp lines                 # first without charger, then with
isp enter --mode powerup  # plug in the charger when asked
isp id
isp read -o x210ai-ec.bin -s 128 --no-exit
isp safe
```

Check the dump ([2.2](2-software-flashing.md#22-reading-the-ec)). Between attempts, power off and drain the EC: the tool allows only one CPU halt per power cycle.

### Open points before writing

Checked in the tool's code (`host/itepp/`).

- **Flash size:** the most serious point. The tool derives it from EC `0x1080`, which on the IT5570 datasheet is `FLHCTRL5R`, not a documented size register. When reading, `-s 128` forces it, but **`write` has no such option**: if the detected value is not 128 KiB, the tool has to be modified.
- **Flash ID:** `write` only accepts `ff ff fe`. It is not verified that the IT5571 returns it: `ifu` on the board printed `SPIDeviceID= FF FF FF FF`, to be compared with `isp id`. `ifu` has a branch for vendor `0xFF` with a 1 KiB erase (`0xD7`), consistent with this hypothesis. When reading you can add `--ignore-flash-id`.
- **Programming:** the tool uses AAI word, `ifu` uses AAI byte (`0xAF`, `0x3644`). The former works on IT5261, but is not tested here.
- **Protect path:** before erasing, the tool clears EC `0x20A0-0x20BF`. Those registers are not in the IT5570 datasheet list and the firmware does not reference them directly. Consider `--keep-protect-path`.
- **Data area:** `EC_DATA_AREA` only has an entry for 256 KiB, so at 128 KiB `write` treats the whole flash as code. In `EC0416.BIN` and in the old build the last 16 KiB are empty, but the real dump must be checked.
- **Chip ID and signature:** no block expected. `0x5571` falls in the IT5xxxx branch and `52 61 02` is only a printed reference. The `0xA5` sequence required in the first 4 KiB is present at `0x40`.

**Do not use `write`** until read, size, ID and data area are verified on this chip. The first write test must be a single sector rewritten with its own content, using `-R`.

## 6.4 Reading with DBGR/SMB

`iteflash` is written for IT83xx on FT4232 (Servo v2): `check_chipid()` only accepts `0x83xx` and uses interface B, so for IT5571 and FT232H it has to be modified. Protocol: 50 ms waveform on clock and data, then I2C at 400 kHz to addresses `0x5A/0x35/0x79`. FT232H: 3.3 V only, external pull-ups, DO and DI tied together for SDA. DBGR/SMB can be entered hot, but can only be left with a reset (datasheet, section 7.23.3.2): plan a power cycle.

## 6.5 Programmer on the BIOS chip

The BIOS is on an external SPI chip, so a programmer does work here. A SOIC clip will not do: you need a pogo-pin WSON adapter or to desolder it ([5.4](5-hardware.md#54-bios-chip)). **No 3.3 V or 5 V programmers on this chip.**

| Programmer | Notes |
|---|---|
| **XGecu T48** | **The one to use.** Xgpro, entry `W25Q256JW @WSON8`, listed since V13.16. `voltages=0x0206` in the `minipro` database = 1.8 V. Needs the WSON-8 adapter of the right size |
| **CH341A with 3.3 V mod** | **Not suitable** for this chip without a 1.8 V adapter |
| **CH341A without mod** | 5 V lines: **dangerous**. Do not use |
| **RP2040** | `pico-serprog` + `flashrom`. 3.3 V only: **not suitable** for this chip without a 1.8 V adapter |

Procedure: dump twice and compare hashes, check the chip (RDID), unlock WP if protected, write and verify, dump again. Never interrupt.

## 6.6 Brick and recovery

The vendor package **contains no recovery instructions**. These are project notes, never tested on this board. Which route to use, in order:

| What broke | Route | Status |
|---|---|---|
| **EC** (eFlash in the chip), EC still running | `ifu` with `dumps/ec/EC-V0.4.0-20250723-read1.bin` ([`firmware/README.md`](../firmware/README.md#going-back)) | Tested: four successful flashes |
| **EC**, firmware no longer running | ISP from the keyboard connector ([6.3](#63-rp2040-guide-isp-from-the-keyboard-connector)), with the same dump | Method from the datasheet, connections still to work out |
| **EC, dead chip or failed ISP** | Replace it with a spare **IT5571E-128** programmed on the bench ([6.7](#67-spare-ec-chip), [`RECOVERY.md`](../RECOVERY.md)) | Bench test planned, rework never done |
| **BIOS** (external SPI chip) | Programmer on the chip ([6.5](#65-programmer-on-the-bios-chip)) | Needs a verified dump: the ones in `dumps/bios/` have not been analysed yet |
| **EC through `EC_SPI1`** | FSPI port ([5.2](5-hardware.md#52-ec_spi1-debug-port)) | Not a recovery plan until test mode is understood |

**Corrupted EC:** the boot ROM is intact, but it does not find the 16B-signature. Symptoms: no power-on, keyboard or charging, fan at full speed. `ifu` is no use, because it needs the firmware running. The chip is alive, so ISP should work even with an unreadable flash, as long as VSTBY is present. Always verify after writing.

**Dump with a bricked EC:** ISP entry does not depend on the firmware, so reading should work, but it is not tested. On its own it repairs nothing: it only shows what is left in the flash. The repair is `isp write`, still blocked by the open points of [6.3](#63-rp2040-guide-isp-from-the-keyboard-connector).

**Electrically dead chip** (5 V, ESD): replace the chip or the board. LQFP rework is done with hot air or drag soldering, no reballing ([6.7](#67-spare-ec-chip)).

## 6.7 Spare EC chip

**The part to buy is `IT5571E-128`, in the LQFP-128 package (14×14 mm body, 0.4 mm pitch).** On JLCPCB/LCSC it is `IT5571E-128/CX`, part number **C24833823** (package `LQFP128-14X14-0.4`, checked on the JLCPCB page on 2026-11-30; no stock or price shown there). It is also sold on AliExpress/eBay as IT5571E-128.

| Part | Package | Fits the X210AI? |
|---|---|---|
| **`IT5571E-128/CX`** (LCSC C24833823) | LQFP-128, 14×14 mm, 0.4 mm pitch | **Yes: this one** |
| `IT5571VG-128/CX` (LCSC C7429720) | VFBGA-128, 7×7 mm | **No**: it does not fit the board's footprint |
| `IT5570E-128` | LQFP-128 | **No**: same package, but a different chip |
| Chips "pre-programmed for a model" (icchipforlaptop.com and similar) | Varies | **No**: the firmware is board-specific, use your own dump |

- Before ordering, read the marking on the board's chip ([6.1](#61-missing-measurements)). The board has an IT5571 **rev. 2**: on delivery, compare the marking of the new parts with it.
- A new chip has an empty eFlash: it has to be programmed through ISP or with a programmer that supports ITE ECs, **not with the T48**. Always use your own dump.
- If only the flash failed, there is nothing to buy: rewriting through ISP is enough.

### Bench disaster recovery test

Decided on 2026-11-09, before writing any more changes to the EC: buy IT5571E-128 chips and program them with a dedicated programmer, off the board. The step-by-step procedure is in [`RECOVERY.md`](../RECOVERY.md#procedure) and tracked in [`TODO.md`](../TODO.md#disaster-recovery-test-on-a-spare-chip-in-order).

| Item | Status |
|---|---|
| IT5571E-128 chip, LQFP-128 (two pieces ideally) | **Ordered, awaiting delivery** (2026-11-30) |
| RP2040 and RP2350 boards, for ISP from the keyboard connector ([6.3](#63-rp2040-guide-isp-from-the-keyboard-connector)) | Available. The ISP firmware targets the RP2040; RP2350 untested |
| Programmer with IT5571E in its supported list | To choose: check the list before buying |
| LQFP-128 0.4 mm pitch socket | To buy, compatible with the programmer |
| Read, write and verify `V0.4.0` and `all-keys` | To do |
| Spare chip programmed with `V0.4.0` | To do |

What the test proves:

- that your own dump, written to a blank chip, reads back identical, with the same hash;
- that you have a chip ready to fit if the board's EC breaks and ISP fails.

What it does **not** prove: that the board boots with the replaced chip. That is only found out with the rework, which remains the last resort. ISP from the keyboard connector always comes first ([6.3](#63-rp2040-guide-isp-from-the-keyboard-connector)).

## 6.8 Guide: identifying the pinout

### Risks

- `FSCK, GPG6, FMISO, FMOSI, FSCE#, GPG2` are also **test mode** straps (Table 5-21): do not force them during power-on.
- Never power the board from the connector.
- No 5 V CH341A: levels at most 3.3 V, and 1.8 V if VFSPI is. The T48 does not help.

Goal: know what each contact carries before connecting anything to it. Phases 1-3 are done **without power**; phase 4 drives no line.

**You need:** multimeter with continuity and diode test, needle probes, calipers, magnifier or macro lens, logic analyser suited to the measured voltage, FPC-to-DIP adapter with cable.

### Phase 1: pitch and number of contacts

**Confirmed: 10 contacts, 0.5 mm pitch.** A 10-pin 0.5 mm FFC adapter will do.

| Measurement | Result | How |
|---|---|---|
| Contacts | 10 | Macro photo, same count on two shots |
| Scale | 59.7 px/mm | Photo at 3072×4080: 32 EC pins at 0.40 mm |
| Pitch | 0.497 mm | Average distance between terminals in the same photo |
| Width of the terminal row | 5.08 mm | Digital calipers, photo with the display upside down |

The calipers are consistent: 9 pitches of 0.5 mm plus one terminal width give about 4.8 mm, and the jaws are not perfectly in contact. An FFC is about (contacts + 1) × pitch wide, so 5.5 mm.

Pin 1 is on the triangle side. Still to note: the latch type (flip or slide) and whether contacts are on top or bottom: they decide cable orientation and type.

### Phase 2: access to the contacts

- Battery and charger disconnected. If the EC pins cannot be reached, take the board out.
- Use an adapter and cable of the confirmed pitch. Do not push probes into the connector.
- The cable may reverse the order: check contact 1 with the continuity tester and **note the mapping**.

### Phase 3: continuity map

1. **Ground:** each contact against a gold screw hole.
2. **Candidates:** each contact against the pins in the table.
3. **Scan:** for the rest, go around the four sides of the EC until it beeps, then narrow it down to the pin.
4. **Elsewhere:** try the WSON-8 BIOS chip ([5.4](5-hardware.md#54-bios-chip)) and the pads near the connector.

| Group | Signal | EC pin | Notes |
|---|---|---|---|
| Ground | VSS | 1, 27, 49, 91, 104 | |
| Power | VSTBY / VCC / VFSPI | 121, 114, 92 / 11 / 106 | If present, **do not power it externally** |
| Reset | WRST# | 14 | |
| FSPI | FSCK / FSCE# / FMOSI / FMISO | 105 / 101 / 102 / 103 | Test mode straps |
| SMBus 0 | SMCLK0 / SMDAT0 | 87 / 88 | |
| SMBus 1 | SMCLK1 / SMDAT1 | 115 / 116 | Active in the firmware |
| SMBus 2 | SMCLK2 / SMDAT2 | 117 / 118 | |
| UART | TXD / RXD | 17 / 16 | |
| SSPI | SSCK / SMOSI / SMISO / SSCE0# / SSCE1# / SBUSY | 32 / 56 / 57 / 100 / 125 / 122 | SSCE0# is also GPG2, test mode strap |

The leaded package helps: every signal can be reached with the probe on the pin, with a steady hand (0.4 mm pitch).

**Reading the measurements:**

- Below about 1 Ω: direct connection.
- Tens of ohms: probably a series resistor; counts as connected even if the tester does not beep.
- A few kΩ towards a supply: probably a pull-up, typical of SMBus.
- Nothing: contact not connected or component not fitted. Look for empty pads along the trace.

**Sheet to fill in** (add rows if needed):

| Contact | Adapter pin | Ω to ground | Diode test | EC pin / other | Standby voltage | Signal |
|---|---|---|---|---|---|---|
| 1 | | | | | | Power? |
| 2 | | | | 101 (from photo) | | FSCE# |
| 3 | | | | | | GND? |
| 4 | | | | 102 (from photo) | | FMOSI |
| 5 | | | | 103 (from photo) | | FMISO |
| 6 | | | | 105 (from photo) | | FSCK |
| 7 | | | | | | |
| 8 | | | | | | |
| 9 | | | | 108 or 109? | | |
| 10 | | | | | | |

The two gold pads under the connector can be probed directly, without an adapter: they are the easiest way to map contacts 9 and 10.

### Phase 4: confirmation in standby

Only with the sheet already filled in.

1. Connect the charger, machine off, black probe fixed on ground.
2. **Measure the voltage** of each contact, without touching the neighbours: 1.8 V or 3.3 V. Contact 1 and EC pin 106 show the VFSPI level.
3. Set that threshold on the logic analyser and record a power-on, listening only.
4. Decode with sigrok/PulseView:

| What you see | Likely signal |
|---|---|
| Clock in bursts, with one line going low during traffic | SPI |
| Two lines idle high, with start/stop and addresses | SMBus |
| One line idle high, with bits of constant length | UART |
| Nothing moving | No activity at power-on: it does not prove the port is useless |

### Phase 5: what to do with the result

- **FSPI (contacts 2, 4, 5, 6):** no blind SPI programmer, listen only.
- **GPG6 and GPG2 on the unknown contacts:** all the test mode straps are on the connector. Find the protocol before driving any line.
- **SMBus connected to the EC:** consider DBGR/SMB ([6.4](#64-reading-with-dbgrsmb)), read-only first.
- **UART:** useful as a console, not for flashing.
- **Not connected to the EC, or connector missing:** the KBS route remains ([6.3](#63-rp2040-guide-isp-from-the-keyboard-connector)).

The first write only comes after the dump is verified ([2.2](2-software-flashing.md#22-reading-the-ec)). Then copy the pinout into [5.2](5-hardware.md#52-ec_spi1-debug-port).
