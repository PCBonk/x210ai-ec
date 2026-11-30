# Archived work script (2026-11-05). It updated the Italian README.md and TODO.md of the time
# after the CRC was found and EC0416 was flashed. The strings were translated into English on
# 2026-11-30, so they no longer match any file: kept only as a record, do not run it.
import sys
p='README.md'; s=open(p,encoding='utf-8').read()
def R(a,b):
    global s
    if s.count(a)!=1: sys.exit('NOMATCH %d: %s'%(s.count(a),a[:70]))
    s=s.replace(a,b)
H={}
for l in open(sys.argv[1]):
    h,n=l.split(); H[n]=h
R("| EC firmware | `EC0416` analysed, patches checked statically (§2-§5). **The board runs `V0.4.0`**, newer: compared with `EC0416` (§9) |",
  "| EC firmware | **The board runs `EC0416` (`V0.3.2`)**, flashed over the original `V0.4.0`. Comparison in §9, `V0.4.0` patches with a correct CRC in §5 |")
R("| EC write | Risks documented (§9). Possible with the RP2040, but with open points (§7) |",
  "| EC write | **`ifu` flashed `EC0416` successfully**, modified images never tried (§9). Possible with the RP2040, but with open points (§7) |")
R("**Run on the X210AI:** only `ifu.efi` in read mode (§6). **No write has been tried.** `Fpt.efi` and `ifu`'s write path have only been disassembled.",
  "**Run on the X210AI:** `ifu.efi` in read mode (§6) and one flash of the original `EC0416` (§9). `Fpt.efi` has only been disassembled.")
R("5. Try the `V0.4.0` patches only after recovery has been verified (§5, §9).\n","5. Flash the `V0.4.0` patch with a correct CRC, preferably after recovery has been verified (§5, §9).\n")
for n,txt in (('EC-V0.4.0-iso-jis.bin','`V0.4.0` with ISO and JIS keys (7 bytes + CRC), never tried'),('EC-V0.4.0-fn-ctrl-swap.bin','`V0.4.0` with Fn↔LCtrl swap (3 bytes + CRC), never tried'),('EC-V0.4.0-iso-jis-fn-ctrl-swap.bin','Both (10 bytes + CRC), never tried')):
    import re
    s,c=re.subn(r'\| `dumps/%s` \| `[0-9a-f]{64}` \| [^\n]*\|'%re.escape(n),'| `dumps/%s` | `%s` | %s |'%(n,H[n],txt),s); assert c==1,n
R("| `dumps/EC0416_ctrl-caps-swap.BIN` | `21f63a733dd5ee8b338ffefcda093ffec8d38c38138bc97c1e82a65a20acd406` | Demo patch L-Ctrl↔CapsLock (2 bytes) |",
  "| `dumps/EC0416_ctrl-caps-swap.BIN` | `21f63a733dd5ee8b338ffefcda093ffec8d38c38138bc97c1e82a65a20acd406` | Demo patch L-Ctrl↔CapsLock (2 bytes). **CRC not updated, do not flash** |")
R("| **Wrong, do not use:** it changes Alt+SysRq, not Fn (§5) |","| **Wrong, do not use:** it changes Alt+SysRq, not Fn, and has the old CRC (§3, §5) |")
R("""- **No cryptographic signature found**: no SHA/RSA/MD5/CRC constants, non-zero sums, the block at `0x7F80` is plain text and never referenced, reset at `0x0070` does not verify the flash, and no code reads the `0x40-0x4F` area.
""","""- **No cryptographic signature found**: no SHA/RSA/MD5 constants, the block at `0x7F80` is plain text and never referenced, reset at `0x0070` does not verify the flash, and no code reads the `0x40-0x4F` area.
""")
R("""- **Open point, bytes `0x4A-0x4B`:** they are `26 E6` in `EC0416` and `F9 0C` in the old build, while the datasheet and System76 use a fixed `5A 5A`. They do not match 8/16-bit sums, XOR or CRC-16 with known polynomials over the ranges tried. The System76 firmware with `5A 5A` boots on IT5570, so a boot ROM check is unlikely, but **not ruled out** for other values. No patch has been tried on the hardware.
""","""- **CRC at `0x4A-0x4B`:** a big-endian **CRC-16/CMS** (polynomial `0x8005`, init `0xFFFF`, no reflection, no final XOR) over the whole 128 KiB except the 16 signature bytes `0x40-0x4F`. Found by trying all 65536 polynomials over 12 ranges: it is the only hit and it matches exactly on the three official builds (`F9 0C` for 22 March, `26 E6` for `EC0416`, `AF 5B` for `V0.4.0`). It must be **recomputed after every change**: `tools/patch_keyboard.py` does it, and `--check` verifies an image.
- **Who checks the CRC:** unknown. The firmware does not read it, so it is either the boot ROM or nobody. The datasheet and System76 use a fixed `5A 5A`, and System76 boots on IT5570: maybe that value skips the check, but this is not verified. A correct CRC is the safe choice anyway.
""")
R("""**Patches for the installed firmware.** `tools/patch_keyboard.py` starts from the `V0.4.0` dump, checks its hash and the expected bytes, and generates the three `dumps/EC-V0.4.0-*.bin` files (§1). **Checked only statically, never flashed.** If bytes `0x4A-0x4B` (§3) were a check, the modified image might not boot: recovery is needed first (§9).
""","""**`V0.4.0` patches.** `tools/patch_keyboard.py` starts from the `V0.4.0` dump, checks its hash and the expected bytes, recomputes the CRC (§3) and generates the three `dumps/EC-V0.4.0-*.bin` files (§1). Each file is checked for size, reset vector, signature and CRC. **Never flashed:** no modified image has been tried on the hardware yet.
""")
R("""| `0xC461`, `0xC468` | `8E → 8C` | The Fn key acts as LCtrl |
""","""| `0xC461`, `0xC468` | `8E → 8C` | The Fn key acts as LCtrl |
| `0x4A-0x4B` | `AF 5B → F1 49` | CRC of the combined file. It is `44 C4` for ISO/JIS and `1A D6` for the swap |
""")
R("""**Rules:** fixed size 128 KiB (`0xFF` padding), 16B-signature intact, tables not moved (absolute addresses), no known checksum to update (but see the open point in §3). A patch""",
  """**Rules:** fixed size 128 KiB (`0xFF` padding), 16B-signature intact, tables not moved (absolute addresses), CRC `0x4A-0x4B` recomputed (§3). A patch""")
R("""- **`dumps/EC0416_fn-ctrl-swap.BIN` is wrong, do not use it.**""","""- **The `EC0416_*.BIN` patches have the old CRC:** do not flash them.
- **`dumps/EC0416_fn-ctrl-swap.BIN` is wrong, do not use it.**""")
R("""**Conclusion.** The comparison shows no pin or interface incompatibility and the `ifu` path does not change, but it does not make the flash safe. All the weaknesses above still apply, the write has never been tried on this board and neither has recovery. The `/S` read only confirms the `0xDC` entry, the read and the `0xFC` exit.
""","""**Conclusion.** The comparison shows no pin or interface incompatibility and the `ifu` path does not change. All the weaknesses above still apply, and recovery is untested.

**Real flash, 2026-11-05.** `ifu.efi EC0416.BIN 128` from the UEFI Shell, over `V0.4.0`: reported successful, machine working. With `EC0416` `ù` still does not work, as expected: the matrix is the same (§4). The hash of the dump after the flash was not recorded and `evtest` was not run.
""")
R("""| **EC** (eFlash in the chip) | ISP from the keyboard connector (§7) + `dumps/EC-V0.4.0-20250723-read1.bin` |""","""| **EC** (eFlash in the chip) | `ifu` if the EC boots, otherwise ISP from the keyboard connector (§7), with `dumps/EC-V0.4.0-20250723-read1.bin` |""")
open(p,'w',encoding='utf-8').write(s)
p='TODO.md'; s=open(p,encoding='utf-8').read()
R("- [ ] Clarify bytes `0x4A-0x4B` (`AF 5B` in V0.4.0, `26 E6` in EC0416, `F9 0C` in the old build): checksum? Until it is known, the patches stay untested on hardware\n",
  "- [x] Bytes `0x4A-0x4B`: CRC-16/CMS over the whole image excluding the signature, confirmed on three builds (README §3)\n- [ ] Find out whether the boot ROM checks the CRC\n")
R("- [ ] Try the `V0.4.0` patches only after ISP recovery; do not flash `EC0416` or `EC0416_*.BIN` without deciding on the downgrade (README §9)\n",
  "- [x] `EC0416` flash with `ifu`: succeeded on the board; record the hash of the following dump\n- [ ] Flash `dumps/EC-V0.4.0-iso-jis-fn-ctrl-swap.bin`, preferably after ISP recovery; never `EC0416_*.BIN` (old CRC)\n")
open(p,'w',encoding='utf-8').write(s)
