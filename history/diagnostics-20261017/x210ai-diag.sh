#!/usr/bin/env bash
# x210ai-diag.sh — collects information about the X210Ai BIOS / EC / keyboard
# READ-ONLY: writes nothing to the SPI flash, the EC or UEFI variables.
# Usage: sudo bash x210ai-diag.sh
# At the end it produces an x210ai-diag-<date>.tar.gz archive to keep with the results.

set -u

if [[ $EUID -ne 0 ]]; then
  echo "Run with sudo:  sudo bash $0"
  exit 1
fi

OUT="x210ai-diag-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
LOG="$OUT/summary.txt"
say() { echo -e "$*" | tee -a "$LOG"; }

# --- 0. Tools ---------------------------------------------------------------
declare -A PKG=( [flashrom]=flashrom [rdmsr]=msr-tools [acpidump]=acpica
                 [dmidecode]=dmidecode [evtest]=evtest )
missing=()
for c in "${!PKG[@]}"; do command -v "$c" >/dev/null || missing+=("${PKG[$c]}"); done
if ((${#missing[@]})); then
  echo "Some packages are missing. Install them with:"
  echo "  sudo pacman -S --needed ${missing[*]}"
  read -rp "Continue anyway with what is available? [y/N] " a
  [[ ${a:-n} == [yY] ]] || exit 1
fi

say "== X210Ai diagnostics — $(date)"
say "Kernel: $(uname -r)"
say "Kernel lockdown: $(cat /sys/kernel/security/lockdown 2>/dev/null || echo n/d)"
say "(if lockdown is [integrity] or [confidentiality], flashrom and rdmsr will be blocked:"
say " temporarily disable Secure Boot and run again)"

# --- 1. DMI -----------------------------------------------------------------
if command -v dmidecode >/dev/null; then
  dmidecode -t bios -t system -t baseboard > "$OUT/dmi.txt" 2>&1
  say "\n== Firmware"
  say "BIOS:   $(dmidecode -s bios-vendor) $(dmidecode -s bios-version) ($(dmidecode -s bios-release-date))"
  say "Board:  $(dmidecode -s baseboard-manufacturer) $(dmidecode -s baseboard-product-name)"
fi

# --- 2. Boot Guard (MSR 0x13A) ----------------------------------------------
if command -v rdmsr >/dev/null; then
  modprobe msr 2>/dev/null
  say "\n== Boot Guard (tentative interpretation, to be checked on the image)"
  if v=$(rdmsr -p0 -c 0x13a 2>&1); then
    say "MSR 0x13A = $v"
    (( (v>>32) & 1 )) && say "  - the CPU supports Boot Guard"
    (( (v>>5)  & 1 )) && say "  - Measured Boot active"
    (( (v>>6)  & 1 )) && say "  - VERIFIED BOOT ACTIVE -> the BIOS region must NOT be modified"
    (( (v & 0x7f) == 0 )) && say "  - no policy bit set: Boot Guard probably not enforced"
  else
    say "MSR 0x13A not readable: $v"
  fi
fi

# --- 3. ACPI tables (to see how the EC talks to the system) ---------------
if command -v acpidump >/dev/null; then
  acpidump > "$OUT/acpi.dat" 2>/dev/null && say "\nACPI tables saved (acpi.dat)"
fi

# --- 4. SPI flash: identification and read-only backup -----------------
if command -v flashrom >/dev/null; then
  say "\n== SPI flash (flashrom, read-only)"
  flashrom -p internal --flash-name > "$OUT/flashrom-probe.txt" 2>&1
  grep -Ei 'found|FREG|region|chip|warning|error' "$OUT/flashrom-probe.txt" | tee -a "$LOG"

  if flashrom -p internal --ifd -i bios -r "$OUT/bios_region.bin" > "$OUT/flashrom-bios.txt" 2>&1; then
    say "BIOS region read -> bios_region.bin"
  else
    say "BIOS region read failed (see flashrom-bios.txt)"
  fi

  if flashrom -p internal -r "$OUT/full_dump.bin" > "$OUT/flashrom-full.txt" 2>&1; then
    say "Full flash read -> full_dump.bin"
  else
    say "Full read failed (normal if the ME region is read-locked)"
  fi

  if grep -qs 'iomem=relaxed' "$OUT"/flashrom-*.txt; then
    say "!! flashrom asks for the iomem=relaxed kernel parameter: add it once at boot and run again"
  fi
fi

# --- 5. EC ------------------------------------------------------------------
say "\n== Embedded Controller"
if modprobe ec_sys 2>/dev/null && [[ -r /sys/kernel/debug/ec/ec0/io ]]; then
  dd if=/sys/kernel/debug/ec/ec0/io of="$OUT/ec_ram.bin" bs=256 count=1 2>/dev/null \
    && say "EC RAM saved (ec_ram.bin) — read-only, write_support stays disabled"
else
  say "ec_sys not available: skipping the EC RAM"
fi
if command -v superiotool >/dev/null; then
  superiotool > "$OUT/superiotool.txt" 2>&1
  grep -i 'found' "$OUT/superiotool.txt" | tee -a "$LOG"
else
  say "superiotool not installed (optional, from the AUR): it would read the EC chip model"
fi

# --- 6. Keyboard: what really reaches the system ----------------------------
cat /proc/bus/input/devices > "$OUT/input-devices.txt"
KBD=/dev/input/by-path/platform-i8042-serio-0-event-kbd
if [[ -e $KBD ]] && command -v evtest >/dev/null; then
  say "\n== Key test"
  echo
  echo "Recording keys for 20 seconds. Press, slowly, one at a time:"
  echo "  1) Fn alone, 3 times"
  echo "  2) Left Ctrl, 3 times"
  echo "  3) Fn+F5, Fn+F6 (or another Fn combination you use)"
  echo "  4) if the ISO keyboard is fitted: the <> key next to left Shift,"
  echo "     the key just left of Enter, and any key that does not respond"
  read -rp "Enter to start... "
  before=$(dmesg | wc -l)
  timeout 20 evtest "$KBD" > "$OUT/evtest.txt" 2>&1 &
  if command -v libinput >/dev/null; then
    timeout 20 libinput debug-events --show-keycodes > "$OUT/libinput.txt" 2>&1 &
  fi
  wait
  dmesg | tail -n +"$((before + 1))" | grep -iE 'atkbd|unknown key' > "$OUT/dmesg-keys.txt"
  say "Keyboard events recorded: $(grep -c 'EV_KEY' "$OUT/evtest.txt")"
  [[ -s "$OUT/dmesg-keys.txt" ]] && tee -a "$LOG" < "$OUT/dmesg-keys.txt"
else
  say "i8042 keyboard not found or evtest missing: see input-devices.txt"
fi

# --- 7. Archive ---------------------------------------------------------------
OWNER="${SUDO_USER:-root}"
tar czf "$OUT.tar.gz" "$OUT"
chown -R "$OWNER": "$OUT" "$OUT.tar.gz"
say "\nDone. Archive created: $OUT.tar.gz"
say "and also the MTLH-NB06_B0.2.bin file from the vendor's BIOS package."
