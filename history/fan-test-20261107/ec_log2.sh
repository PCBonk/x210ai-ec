#!/usr/bin/env bash
# Read-only: EC temperature and duty every 5 s, at idle, with 5 minutes of load and while cooling down.
# Does not enable write_support. Stops the load if coretemp stays above 100 °C for 10 s in a row.
set -u
[[ $EUID -eq 0 ]] || { echo "Needs root"; exit 1; }
OUT=$(dirname "$(readlink -f "$0")")
CSV=$OUT/ec-log2.csv
IO=/sys/kernel/debug/ec/ec0/io
HW=$(grep -lx coretemp /sys/class/hwmon/hwmon*/name | head -1 | xargs dirname)
PIDS=()
LOADED=0
stop_load() { ((${#PIDS[@]})) && kill "${PIDS[@]}" 2>/dev/null; PIDS=(); }
cleanup() {
  stop_load
  [[ $LOADED == 1 ]] && modprobe -r ec_sys
  [[ -f $CSV ]] && chown "${SUDO_UID:-0}:${SUDO_GID:-0}" "$CSV"
}
trap cleanup EXIT
trap 'exit 1' INT TERM
if ! lsmod | grep -q '^ec_sys'; then modprobe ec_sys || exit 1; LOADED=1; fi
[[ -r $IO ]] || { echo "Missing $IO"; exit 1; }
THROTTLE=/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count
freq() { cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq | awk '{s+=$1} END {printf "%d", s/NR/1000}'; }
echo "s,phase,coretemp,ec70,used42,target44,duty46,mhz,throttle" > "$CSV"
HOT=0
T=0
tick() {
  local c b t70
  c=$(($(cat "$HW/temp1_input") / 1000))
  if ((c > 100)); then HOT=$((HOT + 1)); else HOT=0; fi
  if ((T % 5 == 0)); then
    b=($(dd if=$IO bs=1 skip=66 count=5 status=none | od -An -tu1 -v))
    t70=$(dd if=$IO bs=1 skip=112 count=1 status=none | od -An -tu1 -v)
    echo "$T,$1,$c,$((t70)),${b[0]},${b[2]},${b[4]},$(freq),$(cat "$THROTTLE" 2>/dev/null || echo -)" | tee -a "$CSV"
  fi
  T=$((T + 1))
  sleep 1
}
for i in $(seq 60); do tick idle; done
for i in $(seq "$(nproc)"); do (while :; do :; done) & PIDS+=($!); done
for i in $(seq 300); do
  tick load
  if ((HOT >= 10)); then echo "Above 100 °C for 10 s: load stopped"; break; fi
done
stop_load
for i in $(seq 180); do tick cooldown; done
echo "Done: $CSV"
