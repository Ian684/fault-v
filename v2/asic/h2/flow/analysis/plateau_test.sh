#!/usr/bin/env bash
# Dry test of plateau_stop.sh on a copy of k5 eco r1's log (1487 plateau) - must decide "stop" without touching docker.
T=$(mktemp -d); mkdir -p $T/ppa/h2/x/eco; cp $HOME/fv2_asic/ppa/h2/p860x590k5/eco/r${SRC:-1}.log $T/ppa/h2/x/eco/r9.log
docker() { :; }; export -f docker
FV2_ASIC_ROOT=$T timeout 20 bash /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis/plateau_stop.sh x 9 3 1 ${MINIT:-10}; rm -rf $T
