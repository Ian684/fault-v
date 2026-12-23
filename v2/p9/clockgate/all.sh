#!/bin/bash
# all.sh <repo v2> <work> : synthesis, timing, equivalence proof of the 8-flop variant, and of cg0 against ref
set -eu; H=$1/p9/clockgate; bash "$H/synth.sh" "$1" "$2"; bash "$H/sta.sh" "$1" "$2"; bash "$H/prove.sh" "$1" "$2" cg8 & bash "$H/prove.sh" "$1" "$2" cg0 ref & wait %1; wait %2
