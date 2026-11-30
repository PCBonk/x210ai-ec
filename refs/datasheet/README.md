# IT5570 datasheet excerpts

Only the pages used in the analysis are here, not the whole document. They come from `IT5570_A_V0.3.1_U.pdf` (ITE, *IT5570 (For A Version)* V0.3.1, 575 pages). The hash of the full PDF is in [`../DATASHEETS.md`](../DATASHEETS.md). Each file is named after the PDF page number. The number printed in the footer is 32 lower.

| Page | Contents | Used for |
|---|---|---|
| [38](it5570/p038.png) | §3.2 EC Mapped Memory Space | Register map: SMFI `1000h`, INTC `1100h`, EC2I `1200h`, Bank `1300h`, double-map `8000h` |
| [43](it5570/p043.png) | Table 4-1, LQFP-128 pins in numerical order | Pins of the chip on the board |
| [46](it5570/p046.png) | Table 5-5 FSPI, Table 5-6 SSPI | EC_SPI1 connector |
| [49](it5570/p049.png) | Table 5-19 parallel port, Table 5-20 GPIO | ISP from the keyboard connector, GPG2 |
| [50](it5570/p050.png) | Table 5-21 hardware straps | DBGR/EPP and test mode entry |
| [65](it5570/p065.png) | eSPI, Master Attached Flash Sharing | Flash shared host↔EC |
| [150](it5570/p150.png) | §6.4.3.11.1 16B-signature | Signature at the start of the firmware |
| [151](it5570/p151.png) | §6.4.3.11.2 detection sequence | Signature at the start of the firmware |
| [152](it5570/p152.png) | §6.4.4 Table 6-29, EC-side SMFI registers | FLHCTRL1R/2R, ECINDAR, P0BA0R/P0BA1R |
| [155](it5570/p155.png) | §6.4.4.5-6 FLHCTRL1R, FLHCTRL2R | Writing the flash |
| [158](it5570/p158.png) | §6.4.4.17-18 P0BA0R, P0BA1R | Protected flash areas |
| [159](it5570/p159.png) | P0ZR, size of the protected area | Protected flash areas |
| [172](it5570/p172.png) | §6.4.4.51-52 FLHCTRL5R/6R | Code fetch source |
| [189](it5570/p189.png) | §6.6 KBC | Ports `60h/64h`, IRQ1/IRQ12 |
| [192](it5570/p192.png) | Table 6-34, EC-side KBC registers | KBHICR, KBHISR, KBHIKDOR |
| [263](it5570/p263.png) | §7.4 Keyboard Matrix Scan | 18×8 matrix |
| [264](it5570/p264.png) | KBS registers, base `1D00h` | KSOL, KSIR, KSICTRLR |
| [266](it5570/p266.png) | §7.4.4.6 KSICTRLR | OVRPPK bit, disables DBGR/EPP |
| [278](it5570/p278.png) | §7.5 GPIO | Base `1600h` |
| [295](it5570/p295.png) | §7.5.3.28 GPCRn | GPIO pin mode |
| [357](it5570/p357.png) | §7.7.4.26 SLVISELR | OVRSMDBG bit, disables DBGR/SMB |
| [512](it5570/p512.png) | §7.21.5 SSPI registers | Base `2600h` |
| [530](it5570/p530.png) | §7.23 DBGR, §7.23.3.2 DBGR/SMB | ISP and debug |
| [532](it5570/p532.png) | §7.24.3.1 KBS and parallel port | DB25 connection for ISP |
| [569](it5570/p569.png) | LQFP-128 dimensions | Body 14×14 mm, pitch 0.40 mm |
