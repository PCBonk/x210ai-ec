# Datasheet references and analysis source files

## Reference files (hashes for traceability)

| File | SHA256 | Notes |
|---|---|---|
| `firmware/vendor/EC0416.BIN` | `acaf8fed4b797f39d983849b916baaf61352832b337950fa9fb3225994cb6dca` | 128 KiB EC dump (in the repo) |
| `inputs/datasheets/IT5571E-128.pdf` (29 pages) | `a4e4afae8a157b7424401cf65c9dbecddce937b8b88a3dc1474124439bfc5753` | Short IT5571E-128 datasheet (features: 8051, eSPI MAFS, LPC, KBC 8042, PS/2 ×2, KBS 18×8, ISP via KBS/parallel port, 128K eFlash) |
| `inputs/datasheets/IT5570_A_V0.3.1_U.pdf` | `01666ebe44ece4a436b5ffaad40c9570c17f0b3480862caf224953585c59102f` | IT5570 A-version V0.3.1 datasheet (archive.org) — close relative of the IT5571 (chip ID 0x5571 ≈ IT8571) |
| `inputs/bios/X210AI0724BIOS.rar` | `a1090b7986e6e3cb2485333f73fd5f8d62822f64bedfe7cad5733e88ddd94663` | Tools package, extracted to `inputs/bios/extracted/`: `Fpt.efi`, `fparts.txt`, `fb.nsh`, `uefi-shell/`, docx tutorial (`ifu.efi xx.bin 128` for the EC). No BIOS image |

## Datasheet sections used (IT5570 V0.3.1)

The pages cited are in [`datasheet/`](datasheet/README.md) as images. The full PDF is not in the repo.

- §3.2 memory map: SMFI `0x1000h`, INTC `0x1100h`, EC2I `0x1200h`, **Bank `0x1300h`**, Common `0x1400h`, double-map `0x8000h`
- §6.4.3.11.1 **16B-signature** (power-on EC code base locator) — pattern `A5…95 85 12 … 55 55` at offsets `0x40–0xF0`
- §6.4.4 Table 6-29 EC view SMFI: FLHCTRL1R `0x1031`, FLHCTRL2R `0x1032`, ECINDAR `0x103B-0x103F`, **P0BA0R/P0BA1R `0x104F/0x1050`** (protect range)
- §6.6 KBC: legacy `0x60/0x64`, IRQ1/IRQ12, A20G; Table 6-34 EC view: KBHICR `+00h`, KBIRQR `+02h`, KBHISR `+04h`, KBHIKDOR `+06h`, KBHIMDOR `+08h`, KBHIDIR `+0Ah`
- §7.4 Keyboard Matrix Scan: base **`0x1D00h`** (KSOL/KSOH1/KSOCTRL/KSOH2/KSIR/KSICTRLR/KSIG*/KSOxLSDR), 18×8 matrix
- §7.5 GPIO base `0x1600h`; PMC base `0x1500h`
- §7.24.3.1 **ISP via parallel port on the KBS connector** (DB25: KSO0-7=PD0-7, KSO8=ACK#, KSO9=BUSY, KSO10=PE, KSO12=SLCT, KSI0=STB#)
- Table 5-19 Parallel Port pins: PD[7:0] 36-43, ACK# 44, BUSY 45, PE 46, ERR# 51, SLCT 52, STB# 58, AFD# 59, INIT# 60, SLIN# 61; KSI4/KSI5 62/63
- eSPI MAFS/SAFS: flash shared host↔EC, code-fetch switch via FLHCTRL5R
- §7.23 **DBGR**: ISP and debug via DBGR/EPP or DBGR/SMB; §7.23.3.2 DBGR/SMB can be entered hot, exit only with a reset
- §7.4.4.6 **KSICTRLR** `0x1D05`: bit 4 OVRPPK disables DBGR/EPP; §7.7.4.26 **SLVISELR** `0x1C34`: bit 4 OVRSMDBG disables DBGR/SMB
- Table 5-21 straps: `KSI[5,4,2,1]=0011b` = DBGR/EPP entry; `FSCK, GPG6, FMISO, FMOSI, FSCE#, GPG2` = test mode entry
- Table 5-20 GPG2 (pull-up if FSPI is in use); §6.4.4.51-52 FLHCTRL5R/6R (fetch source)
- Table 5-5 FSPI, Table 5-6 SSPI, Table 4-1 LQFP-128 pins, §7.21.5 SSPI base `0x2600h`, §7.5.3.28 GPCRn (`GPMD`: 00 alternate, 01 output, 10 input)
- LQFP 128 Outline Dimensions: body 14×14 mm, pitch 0.40 mm, footprint 16×16 mm

## TI bq24780S (charger)

Datasheet SLUSC27C, rev. C, March 2017 ([ti.com](https://www.ti.com/product/BQ24780S)). Not in the repo. Sections used in [part 9](../docs/9-charging.md):

- 7.3.1.2 ACDET and ACOK: ACOK high with ACDET above 2.4 V; 6.6 Timing Requirements: ACOK falling deglitch 3 µs
- 7.3.2 system power selection: ACOK low opens ACFET and RBFET
- 7.3.3 charge enable conditions; 7.3.8 charger timeout (watchdog 5, 88, 175 s)
- 7.3.9.1 ACOC; 7.4.2 hybrid power boost (above 107 % of InputCurrent)
- Table 5 ChargeOption0 (`0x12`), Table 6 ChargeOption1 (`0x3B`), Table 8 ChargeOption3 (`0x37`), Table 14 InputCurrent (`0x3F`, 128 mA per bit with 10 mΩ)

## Board images (`refs/img/`)

- `ec-keyboard-connector.png`: EC and the 40-contact BTB keyboard connector (reduced photo, 2000×1506)
- `it5571-pinout-lqfp128.png`: page 9 of `IT5571E-128.pdf`, LQFP-128 pinout, top view (the document is headed IT5570E)
- `ec-spi1-pinout.png`: annotated partial pinout, derived from `refs/photos/PXL_20261104_101131198.MP.jpg`
- `refs/photos/PXL_20261104_101131198.MP.jpg`, `refs/photos/PXL_20261104_101145837.jpg`: original photos of the EC_SPI1 connector and the EC, used for pitch and traces
- `refs/photos/PXL_20261104_104321709.MP_preview.jpeg`: caliper measurement of the terminal row, 5.08 mm (display upside down)
- `ec-spi1-connector.png`: EC_SPI1 connector above the ITE LQFP chip
- `board-debug-ports.png`: manufacturer's port diagram (debug ports 10, 12, 20)
- `ec-spi1-assembled.png`: connector on the board assembled in the chassis
- `ec-spi1-contacts.png`: close-up of the terminals used to estimate number of contacts and pitch

## External references

- ThinkPad X201 keyboard: https://github.com/bulat-chu/Thinkpad-X6x-X20x-keyboard-USB-Adapter (`Scheme-PCB/Green/Thinkpad_X201_kbd_USB-C-Scheme.pdf`, connector J6 `AA01B-S040VA1`)
- Spare EC chip: JLCPCB/LCSC C24833823, `IT5571E-128/CX`, `LQFP128-14X14-0.4` ([`../RECOVERY.md`](../RECOVERY.md))
