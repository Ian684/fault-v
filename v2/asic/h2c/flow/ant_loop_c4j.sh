#!/bin/bash
# ant_loop_c4j.sh <first running/finished diode round number>. Repeats diode rounds until DRC 0 and antenna 0.
# Stops for a manual fix when DRT ends above 0 or repeats the same non-zero count 8 times. Prints CLEAN|MANUAL r<N>.
set -u
E=$(cd "$(dirname "$0")" && pwd)
cd ~/fv2_asic/ppa/h2c/h2c_c4j
n=$1
for round in 1 2 3 4 5 6; do
  while [ ! -e eco/r$n.exit ]; do
    sleep 20
    last=$(grep DRT-0199 eco/r$n.log | tail -8 | awk '{print $NF}')
    if [ "$(echo "$last" | grep -c .)" = 8 ] && [ "$(echo "$last" | sort -u | wc -l)" = 1 ] && [ "$(echo "$last" | head -1)" != "0." ]; then
      docker stop -t 10 fv2h2c-r$n; echo "plateau $last" | tr '\n' ' '; echo "MANUAL r$n"; exit 2
    fi
    docker ps --format '{{.Names}}' | grep -qx fv2h2c-r$n || { sleep 5; [ -e eco/r$n.exit ] || { echo "MANUAL r$n container gone"; exit 3; }; }
  done
  drc=$(grep '^DRC ' eco/r$n.log | awk '{print $2}'); ant=$(grep '^ANT ' eco/r$n.log | awk '{print $2}')
  echo "r$n exit $(cat eco/r$n.exit) $(grep -E '^ANT_BEFORE|^INSERTED' eco/r$n.log | tr '\n' ' ') curve $(grep DRT-0199 eco/r$n.log | awk '{print $NF}' | tr '\n' ' ') DRC $drc ANT $ant"
  [ "$drc" = 0 ] || { echo "MANUAL r$n"; exit 2; }
  [ "$ant" = 0 ] && { echo "CLEAN r$n"; exit 0; }
  m=$((n + 1)); sleep 5
  bash "$E/detached_c4j.sh" r$m r$n final 64 diode || exit 4
  n=$m; sleep 30
done
echo "MANUAL r$n too many rounds"; exit 5
