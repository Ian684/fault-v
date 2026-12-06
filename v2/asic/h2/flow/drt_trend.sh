#!/bin/bash
# Prints the detailed-route violation count per optimization iteration (read-only).
grep -aE 'Number of violations' "$HOME/fv2_asic/ppa/h2/${1:-p860x590}/logs/route.log" | grep -oE '[0-9]+\.' | tr -d '.' | tr '\n' ' '; echo
