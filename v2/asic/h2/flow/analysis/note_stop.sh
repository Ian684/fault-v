#!/usr/bin/env bash
# Write a STOPPED.txt note into an implementation directory. Usage: note_stop.sh <impl> "<reason>"
I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/$1
printf '%s\nstopped %s\n' "$2" "$(date -u +%FT%TZ)" > "$I/STOPPED.txt"; cat "$I/STOPPED.txt"; ls "$I"
