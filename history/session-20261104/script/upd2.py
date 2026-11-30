# Archived work script (2026-11-04). It updated the Italian README.md and TODO.md of the time
# after the V0.4.0 keyboard patches were written. The strings were translated into English on
# 2026-11-30, so they no longer match any file: kept only as a record, do not run it.
import sys
p='README.md'; s=open(p,encoding='utf-8').read()
def R(a,b):
    global s
    if s.count(a)!=1: sys.exit('NOMATCH %d: %s'%(s.count(a),a[:70]))
    s=s.replace(a,b)
R("5. Recreate the keyboard patches on `V0.4.0` (§5).\n","5. Try the `V0.4.0` patches only after recovery has been verified (§5, §9).\n")
R("""| `dumps/EC0416.BIN` | `acaf8fed""","""| `dumps/EC-V0.4.0-iso-jis.bin` | `133564d2a2fdda1bf0f90fa39e1ed4f3b79eeba7821ecafc0d2e7107d9affeaf` | `V0.4.0` with ISO and JIS keys (7 bytes), never tried |
| `dumps/EC-V0.4.0-fn-ctrl-swap.bin` | `a0b07b248ef3e4713a98bc0f69402bcbe850de430981f7c08a28b77ebb6fac22` | `V0.4.0` with Fn↔LCtrl swap (3 bytes), never tried |
| `dumps/EC-V0.4.0-iso-jis-fn-ctrl-swap.bin` | `3dfe2965ba0221c617ed04be8497b4834375cc84cdb844b09fe7fefaf27b2bba` | Both (10 bytes), never tried |
| `dumps/EC0416.BIN` | `acaf8fed""")
R("""| `dumps/EC0416_fn-ctrl-swap.BIN` | `970431688f10aa160973d3f276c453e5cc86427a28a01ee34ef43ea17dfabee8` | Fn→LCtrl patch (1 byte) |""",
  """| `dumps/EC0416_fn-ctrl-swap.BIN` | `970431688f10aa160973d3f276c453e5cc86427a28a01ee34ef43ea17dfabee8` | **Wrong, do not use:** it changes Alt+SysRq, not Fn (§5) |""")
R("""- **KBS matrix 18×8** (base `0x1D00h`: KSOL/KSOH1/KSOCTRL/KSOH2/KSI@`0x1D04`/KSOxLSDR `0x1D10-0x1D21`). Driver in bank1 `0x9300-0x9F00`: loops over 16 KSO rows, reads KSI, index `0x4D=(col<<4)|row|0x08`.
- **Scancode conversion**: routine `0x0C09` (F0→break marker 0xFF, bit E7→special cases `0x83→0x41`/`0x84→0x54`, break `\\|0x80`) and **set2→set1 table `0x0D03`** (128 B). Extended `0xE0`: table `0x305E`; multi-byte sequences (Pause `E1 14 77`): `0x25B2`; PS/2 commands: `0x2636`.
""","""- **KBS matrix 18×8** (base `0x1D00h`: KSOL/KSOH1/KSOCTRL/KSOH2/KSI@`0x1D04`/KSOxLSDR `0x1D10-0x1D21`). Driver in bank1 `0x9300-0x9F00`: loops over 16 KSO rows, reads KSI, index `0x4D=(col<<4)|row|0x08`.
- **Matrix table `0x2EB9`:** 128 bytes, index `(KSI<<4)|KSO` (`0x8CB2`). Identical in `EC0416` and `V0.4.0`. The table at `0x2F39` (24 bytes, 2 extra KSO) is empty. The entries are internal codes, not scancodes (see below).
- **Internal codes** (`0x8D77`): `<0x80` direct set 2; `0x80-0x9B` table at `0x3060` (`0x82` LWin, `0x84` Menu, `0x88` LShift, `0x89` RShift, `0x8A` LAlt, `0x8B` RAlt, `0x8C` LCtrl, `0x8D` RCtrl, `0x8E` Fn); `0x9C-0xDF` variants at `0x2FE3`; `≥0xE0` normal/Fn pairs at `0x3046`.
- **Fn:** not in the matrix. It is pin `0x1608` bit 7 (active low, `0xC447`), debounced by entry 4 of the table at `0x2795`. Press and release call `0x8D77` with `0x8E` (`0xC45E`, `0xC465`), which sets bit `0x40` of the keyboard state in iRAM `0xBC`. That pin is not read anywhere else.
- **Scancode conversion**: routine `0x0C09` (F0→break marker 0xFF, bit E7→special cases `0x83→0x41`/`0x84→0x54`, break `\\|0x80`) and **set2→set1 table `0x0D03`** (128 B). Here `0x83` and `0x84` are set-2 output bytes: F7 and Alt+SysRq. Multi-byte sequences (Pause `E1 14 77`): `0x25B2`; PS/2 commands: `0x2636`.
""")
R("""- **ISO/JIS:** the matrix has 144 positions and table `0x0D03` covers every set-2 code `0x00-0x7F`, including the extra ISO key `0x61→0x56`. The physical layout depends on the keyboard wiring.
- **Old build and `EC0416`:** set2→set1 tables (`0x0D2C` vs `0x0D03`), matrix, extended codes and sequences are identical, so ISO and JIS are supported in both. If in the old one ù/<> did not reach the OS, or Fn+PgUp did not work, the cause is in that build's scanning or Fn handling code, not in the tables.
""","""- **ISO/JIS:** table `0x0D03` covers every set-2 code needed, but **the matrix does not**: the cells for the ISO and JIS keys are `0x00`, and `0x8D77` drops that code. This is why `ù` and `<>` never reach the OS, in every build seen.
- **Comparison with ThinkPad:** the matrix matches, transposed, the X220 one in [thinkpad-ec](https://github.com/hamishcoleman/thinkpad-ec/blob/master/docs/table_matrix.txt): 88 occupied cells in common and 52 out of 52 typing keys with the expected code. There the codes are IBM key numbers, so the "unknown" ones are 14 Yen, 131 Muhenkan, 132 Henkan and 133 Kana. Differences: LWin is at `KSI2/KSO11` instead of `KSI3/KSO9`, and ThinkVantage, Mic and PgBk/PgFd are missing here. The comparison with a real X201 keyboard has not been done.
""")
R("""**Only applies to `EC0416`:** the `EC0416_*.BIN` files are based on `V0.3.2` and flashing them would roll back the installed firmware (§9). On `V0.4.0` bytes `0x0C35`, `0x0D17` and `0x0D5B` are at the same addresses, with the same values and context, so the patches can be recreated on the dump. Not done yet.
""","""**Patches for the installed firmware.** `tools/patch_keyboard.py` starts from the `V0.4.0` dump, checks its hash and the expected bytes, and generates the three `dumps/EC-V0.4.0-*.bin` files (§1). **Checked only statically, never flashed.** If bytes `0x4A-0x4B` (§3) were a check, the modified image might not boot: recovery is needed first (§9).

| Byte | From → to | Effect |
|---|---|---|
| `0x2F0A` (`KSI5/KSO1`) | `00 → 61` | ISO `<>` |
| `0x2F20` (`KSI6/KSO7`) | `00 → 5D` | ISO `#`, `ù` on the Italian layout |
| `0x2EE1` (`KSI2/KSO8`) | `00 → 6A` | JIS Yen |
| `0x2F2E` (`KSI7/KSO5`) | `00 → 51` | JIS Ro |
| `0x2F29` (`KSI7/KSO0`) | `00 → 67` | JIS Muhenkan |
| `0x2F0F` (`KSI5/KSO6`) | `00 → 64` | JIS Henkan |
| `0x2F2F` (`KSI7/KSO6`) | `00 → 13` | JIS Katakana/Hiragana |
| `0x2EC8` (`KSI0/KSO15`) | `8C → 8E` | The LCtrl key acts as Fn |
| `0xC461`, `0xC468` | `8E → 8C` | The Fn key acts as LCtrl |

The ISO/JIS cells were empty: if a keyboard does not have the key, nothing changes. The positions come from the X220 and must be confirmed on the real keyboard. RCtrl does not change.

**`EC0416` patches (based on `V0.3.2`):** flashing them would roll back the installed firmware (§9).
""")
R("""- **Fn→LCtrl:** Fn is **outside the matrix** (dedicated pin, like the T61 I/O18→GND, ref. github.com/thedalles77/USB_Laptop_Keyboard_Controller) and is not a scancode. There is no swap logic and no BIOS flag (BRAM `0x2200h` not used as a setting). The patch `dumps/EC0416_fn-ctrl-swap.BIN` changes 1 byte at `0x0C35` (case `0x84` in `0x0C09`: `0x54→0x1D`).
- **Limit:** it is not 100% confirmed that `0x84` is Fn. In the X201 keyboard schematic (§7) Fn is `HOTKEY` on contact 1: following it to the EC identifies the pin. The reverse direction (physical Ctrl acting as Fn) needs Ctrl's matrix position (bank1 driver, index `0x4D`).
- **Fn layer:** the patch only touches the scancode output, downstream of the Fn pin flag, so Fn+PgUp is not affected.

Check of `EC0416.BIN` against `EC0416_fn-ctrl-swap.BIN`:
""","""- **`dumps/EC0416_fn-ctrl-swap.BIN` is wrong, do not use it.** It changes case `0x84` in `0x0C09` (`0x54→0x1D`), which is the set-2 byte for Alt+SysRq. Fn is outside the matrix (§4), so the patch does not touch it: it turns Alt+SysRq into LCtrl. The check below only confirms that byte, not its meaning.
- **Fn and BIOS:** there is no swap logic and no BIOS flag (BRAM `0x2200h` not used as a setting).

Check of `EC0416.BIN` against `EC0416_fn-ctrl-swap.BIN`:
""")
R("""Emulation of `0x0C09`: `0x84` → `0x1D`/`0x9D` make/break, same output as L-Ctrl (`0x14`); the other keys tried (0x83, 0x14, 0x58, 0x76, 0x5A, 0x29, 0x61) are unchanged.
""","""Emulation of `0x0C09`: `0x84` → `0x1D`/`0x9D` make/break, same output as L-Ctrl (`0x14`); the other keys tried (0x83, 0x14, 0x58, 0x76, 0x5A, 0x29, 0x61) are unchanged.

Matrix reference: [thinkpad-ec, `docs/table_matrix.txt`](https://github.com/hamishcoleman/thinkpad-ec/blob/master/docs/table_matrix.txt).
""")
R("""| Keyboard | Table `0x0D03` and routine `0x0C09` identical and at the same addresses |""","""| Keyboard | Tables `0x0D03` and `0x2EB9` and routine `0x0C09` identical and at the same addresses |""")
R("""- Comparison with""" if False else """**Electrically dead chip**""","""**Dump with a bricked EC:** ISP entry does not depend on the firmware, so reading should work, but it is not tested. On its own it repairs nothing: it only shows what is left in the flash. The repair is `isp write`, still blocked by the open points of §7.

**Electrically dead chip**""")
open(p,'w',encoding='utf-8').write(s)
p='TODO.md'; s=open(p,encoding='utf-8').read()
R("""- [ ] Recreate the keyboard patches on `V0.4.0`; do not flash `EC0416` or `EC0416_*.BIN` without deciding on the downgrade (README §9)
""","""- [x] `V0.4.0` keyboard patches (ISO/JIS, Fn↔LCtrl): `tools/patch_keyboard.py`, static check only
- [ ] Try the `V0.4.0` patches only after ISP recovery; do not flash `EC0416` or `EC0416_*.BIN` without deciding on the downgrade (README §9)
""")
R("""- [ ] Identify the Fn pin (HOTKEY contact 1 → EC pin) and confirm that case `0x84` at `0x0C31` really is Fn
""","""- [ ] Confirm with the continuity tester that HOTKEY (contact 1) reaches the EC pin of `0x1608` bit 7. Case `0x84` at `0x0C31` is not Fn: it is Alt+SysRq
""")
open(p,'w',encoding='utf-8').write(s)
