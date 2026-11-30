# Part 5: Hardware study

What we know about the board: chips, connectors and traces. Almost everything comes from photos, datasheets and firmware: electrical measurements are missing, and the list is in [6.1](6-hardware-and-recovery.md#61-missing-measurements).

## 5.1 EC

The chip is an **ITE IT5571 rev. 2**: **8051** core, 128 KiB embedded eFlash, leaded **LQFP-128** package (14×14 mm, 0.4 mm pitch). So it is the **`IT5571E-128`** variant, not the VFBGA one. The package was identified from photos: the full marking still has to be read on the chip. Which part to buy as a spare: [`RECOVERY.md`](../RECOVERY.md).

### EC pinout

![LQFP-128 pinout, top view](../refs/img/it5571-pinout-lqfp128.png)

Datasheet `IT5571E-128.pdf`, page 9, headed IT5570E. In the first photos (`EC_SPI1` at the top) the chip is oriented as in the figure, with the bevelled pin-1 corner at the top left.

## 5.2 EC_SPI1 debug port

![EC_SPI1 pinout derived from the photos](../refs/img/ec-spi1-pinout.png)

**Partial pinout, derived from the photos of 2026-11-04.** Four contacts are the EC's FSPI interface, the other six are still to be measured. No electrical measurement has been made.

| Contact | Signal | Where it comes from | Status |
|---|---|---|---|
| 1 | Power? | Wide trace, the part near the contact is hidden by the triangle | To measure |
| 2 | **FSCE#** | EC 101 | Trace followed |
| 3 | GND? | Via right below the contact | To measure |
| 4 | **FMOSI** | EC 102 | Trace followed |
| 5 | **FMISO** | EC 103 | Trace followed |
| 6 | **FSCK** | EC 105, with a via on the trace | Trace followed |
| 7 | ? | No visible trace | To measure |
| 8 | ? | Via right below the contact | To measure |
| 9 | ? | Right gold pad, then towards EC 108 or 109 | To measure |
| 10 | ? | Left gold pad, then a via near EC 125 | To measure |

Contact 1 is on the triangle side, 10 on the side of the `10` silkscreen. The pinout applies to the board connector: an FFC cable may reverse the order.

**Why the numbering is reliable:**

- The photos show 32 pins per side, so an LQFP-128, and a pin 97 next to the top-right corner.
- The silkscreen ticks around the chip fall every 5 pins: measured on 105, 110, 115 at the top and 90, 95 on the right. Only this rotation of the chip makes them fall on multiples of 5.
- The four traces land on positions 101, 102, 103 and 105, with a gap at 104, which is VSS.
- The datasheet places FSCE#, FMOSI, FMISO, VSS and FSCK on the same side, in this order.

**Limits of the photos:**

- Contacts 9 and 10 go into the pads under the silkscreen: the mapping in the table is the most likely one, not a visible one.
- The trace of contact 9 disappears under the chip silkscreen: EC 108 is `AC_IN#`, EC 109 is `LID_SW#`. Neither is a debug signal.
- The wide trace of contact 1 reaches a component near pins 97-100. A resistor on GPG2 (EC 100) would make sense, because the datasheet wants it pulled up if FSPI is in use (Table 5-20). Not verified.
- The bottom side of the board has not been photographed: the vias of contacts 3, 6, 8 and 10 continue there or on inner layers.

**Consequences:**

- In normal operation FSPI is the bus to an external flash, with the EC as master: FSCK and FSCE# are its outputs (Table 5-5).
- No external access to the eFlash through FSPI is documented, but it is **not ruled out**.
- **Test mode, open question:** FSCK, FMISO, FMOSI and FSCE# are also test-mode straps (Table 5-21), together with GPG6 (EC 119) and GPG2 (EC 100). The datasheet only mentions entering it, with no protocol or function. If the unknown contacts also carried GPG6 and GPG2, the connector would have all the straps, and a factory function would become a serious hypothesis.
- An SPI programmer connected blindly has no known protocol to follow, and risks driving lines against the EC.
- The firmware does not write `FLHCTRL5R` `0x1080`. Its only access to `FLHCTRL6R` `0x1081` is at `0xDC22`, not analysed.
- Sniffing FSPI drives nothing, but if the EC reads from the eFlash these lines may stay idle.
- To measure on contacts 7, 8, 9 and 10: EC 119, EC 100 and the SMBus pins. The visible traces of 9 and 10 do not lead to SMBus.

**From the manufacturer's drawing:**

- In the [diagram](../refs/img/board-debug-ports.png) connectors **10, 12 and 20** are "Debug port will be removed in the bulk". By position EC_SPI1 is **12**, but it is fitted on the board photographed.
- On the [assembled board](../refs/img/ec-spi1-assembled.png) it can be reached through the opening in the chassis. The silkscreen at the bottom right reads `ESPI_DEBUG1`.

### What it could carry

The datasheet provides ISP only through DBGR, over **EPP (KBS pins)** or **SMBus** (section 7.23): neither is SPI. FSPI is confirmed by the traces, the other rows only apply to the contacts still unknown. Pins from LQFP-128, Table 4-1.

| Hypothesis | EC pins | Hints from `EC0416` | If confirmed |
|---|---|---|---|
| **FSPI** (external flash) | FSCK 105, FSCE# 101, FMOSI 102, FMISO 103, VFSPI 106 | None: dedicated pins, outside the GPIO table | **Confirmed for contacts 2, 4, 5 and 6.** VFSPI not verified. No external access to the eFlash described |
| **DBGR/SMB** | SMCLK0/SMDAT0 87/88, SMCLK1/SMDAT1 115/116, SMCLK2/SMDAT2 117/118 | Not disabled | The useful case: ISP and debug ([6.4](6-hardware-and-recovery.md#64-reading-with-dbgrsmb)) |
| **UART** | TXD 17, RXD 16 | Not verified | Console only, if the firmware uses it |
| **SSPI** (master towards peripherals) | SSCK 32, SMOSI 56, SMISO 57, SSCE0# 100, SSCE1# 125, SBUSY 122 | Unlikely: no access to `0x2600-0x2604`, SSCK/SMOSI/SMISO GPIO outputs, SSCE# inputs | No ISP |

**The firmware does not lock out debug** (static analysis):

- `KSICTRLR` `0x1D05` gets `0x04` from the table at `0x2564-0x2599`: `OVRPPK=0`, DBGR/EPP enabled. The code that loads the table has not been found.
- `SLVISELR` `0x1C34` never appears: `OVRSMDBG=0`, DBGR/SMB enabled.
- Pin configuration: GPIO table `0x2643-0x2777` (103 entries), loaded by the loop at `0xB290`.

**Tools:** FT232H for DBGR/SMB and SPI sniffing, if the signals can be reached. The RP2040 is the choice for EPP on the keyboard connector, which does not go through this port ([6.3](6-hardware-and-recovery.md#63-rp2040-guide-isp-from-the-keyboard-connector)).

## 5.3 Keyboard connector

![EC and keyboard connector](../refs/img/ec-keyboard-connector.png)

The connector is **11** in the [manufacturer's diagram](../refs/img/board-debug-ports.png): a board-to-board connector for a **ThinkPad X201** keyboard, 40 contacts in 2 rows of 20, 0.5 mm pitch. Silkscreen read from the photo: `BTB_R…`. It is not an FPC, so an FFC breakout does not fit.

The reference is the [X201 adapter schematic](https://github.com/bulat-chu/Thinkpad-X6x-X20x-keyboard-USB-Adapter), which uses the JAE `AA01B-S040VA1` connector. In its symbol 41-44 are ground: there are 40 signals. **It describes the keyboard, not the X210AI.**

- **Numbering:** even contacts on the row towards the EC, with `2` on the left and `40` on the right (EC to the right of the connector). The dot marks contact 1 on the other row.
- **Map hypothesis:** keyboard `DRVn` = EC `KSOn`, `SENSEn` = `KSIn`.
- **Check from photos:** the KSO0-KSO4 traces lead to contacts 22, 16, 14, 10, 2. The schematic gives 22, 18, 14, 10, 2. Four out of five match, KSO1 is off by one contact. For the KSIs there is no confirmation at all.

| EC signal | EC pin | Contact | Pico GPIO |
|---|---|---|---|
| KSO0 | 36 | 22 | GP0 |
| KSO1 | 37 | 18 (photo: 16) | GP1 |
| KSO2 | 38 | 14 | GP2 |
| KSO3 | 39 | 10 | GP3 |
| KSO4 | 40 | 2 | GP4 |
| KSO5 | 41 | 4 | GP5 |
| KSO6 | 42 | 8 | GP6 |
| KSO7 | 43 | 12 | GP7 |
| KSI0 | 58 | 5 | GP8 |
| KSI1 | 59 | 13 | GP9 |
| KSI2 | 60 | 9 | GP10 |
| KSI3 | 61 | 7 | GP11 |
| KSI4 | 62 | 11 | GP12 |
| KSI5 | 63 | 3 | GP13 |
| KSO9 | 45 | 20 | GP14 |

**Every row must be confirmed with the continuity tester before soldering.**

**Do not connect:** in the schematic 38 is +5 V and 35 is +3.3 V, 36 is the Fn key ground (`HOTKEY` on contact 1), 31 and 34 are ground. 37, 39 and 40 are the 5 V TrackPoint. On the X210AI they must be measured: the adapter supplies these rails itself.

**Fn wiring.** The key is a switch outside the matrix between contact 1 (`HOTKEY`) and contact 36. The schematic note says that on the X200/X201 contact 36 acts as ground for `HOTKEY`, and the adapter ties it to ground with a jumper: so the ground comes from the board, not from the keyboard. Two connections are needed on the X210AI:

| Link | Source | Status |
|---|---|---|
| Contact 1 → EC pin 3 (GPH7) | Firmware and datasheet for the pin, X201 schematic for the contact | **Confirmed by operation:** with the swap the physical Fn acts as Ctrl. The exact contact is not measured |
| Contact 36 → ground | X201 schematic | **Confirmed by operation**, otherwise the key would never close. Not measured |
| External pull-up | The firmware leaves the internal pull-up off and the key works | Very likely, not seen |

In the photos the silkscreen tick marks pin 1, then 5, 10, 15. The first two components of the row near the corner (one dark, one ochre) are separated from the others by two silkscreen bars and could be an RC filter with pull-up: only a hypothesis.

**Access to the contacts:** the adapter has a receptacle like the board's, so it does not mate here. You need the 40-position JAE AA01 plug, whose part number has not been found, or the flat cable of a broken X201 keyboard.

## 5.4 BIOS chip

**WSON-8** package according to the coreboot port (`board_info.txt` and photo in `Documentation/mainboard/51nb/x210ai.png`, [part 7](7-coreboot.md)), not SOIC-8 as written earlier. **The chip is a Winbond W25Q256JW** (`ef6019`, 32 MiB, **1.8 V**), read by the kernel and `flashrom` on the board on 2026-11-06. The marking still has to be checked by eye, together with the package size. How to program it: [6.5](6-hardware-and-recovery.md#65-programmer-on-the-bios-chip).

## 5.5 Fan

For the fan there is only data from the firmware and the datasheet: nobody has looked at it on the board yet.

| Signal | EC pin | Configuration in the firmware |
|---|---|---|
| PWM0 | 24, GPA0 | `GPCRA0` `0x1610`: output at boot, then PWM ([3.1](3-fan-curve.md#31-the-path-through-the-firmware)) |
| PWM1 | 25, GPA1 | `GPCRA1` `0x1611`: like PWM0 |
| TACH0A | 47, GPD6 | `GPCRD6` `0x162E` = `0x00`: alternate function, i.e. tachometer |
| TACH1A | 48, GPD7 | `GPCRD7` `0x162F` = `0x00`: like TACH0A |

The tachometers are configured but the firmware does not read registers `0x181E-0x1821`, and those registers are not in the EC space. Reading the RPM from the host needs a patch that copies the value into the EC space ([8.6](8-fan-firmware.md#86-tachometer-patch)): the datasheet warns that reading through I2EC is not guaranteed.

### PWM and tachometer with 3 wires

The photo of the fan sold as a spare part ([tpart.net](https://www.tpart.net/product/x210ai-custom-fan/)) shows **3 wires** (red, blue, a third pink or red). It is the fan for sale, not the one fitted, and the seller warns that it may differ.

A 3-wire fan has supply, ground and tachometer. It has no PWM input, which only exists on 4-wire fans. PWM and tachometer still coexist, because the PWM does not reach the fan:

```
EC PWM0 (pin 24) ──► driver on the board (MOSFET or regulator) ──► +V wire   ─┐
                                                       ground ──► GND wire   ├─ fan
EC TACH0A (pin 47) ◄── pull-up ◄──────────────────────────────── TACH wire  ┘
```

- **PWM:** the EC generates about 20 kHz on GPA0 ([3.1](3-fan-curve.md#31-the-path-through-the-firmware)). A driver on the board regulates the fan supply. It may switch it at 20 kHz or filter it into a DC voltage: we do not know which.
- **Tachometer:** it is the third wire, open collector with pull-up, and it goes back to EC 47. Usually 2 pulses per revolution.
- **Effect on the tachometer:** if the driver switches the supply, the fan's sensor is unpowered in the off phases and the pulses may arrive chopped. With a filtered supply the problem does not exist.
- **Two channels in the firmware:** PWM1 and TACH1A are configured like PWM0 and TACH0A. They may be the default pin configuration or pads for a second fan: they do not prove there are two fans.

How to check without disconnecting anything: TODO, hardware session.

**We do not know:** how many fans are connected, the connector, whether the fitted fan really has 3 wires, how the driver regulates the supply, whether the tachometer really reaches the pin.
