#!/usr/bin/env bash
# Start plateau_stop.sh detached inside WSL (setsid/nohup), so it survives the PowerShell->wsl wrapper dying.
# Output: <impl>/eco/plateau_r<round>.log. Usage: plateau_detach.sh <impl> <round>
I=$HOME/fv2_asic/ppa/h2/$1
pkill -f "plateau_stop.sh $1 $2" 2>/dev/null
setsid nohup bash /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis/plateau_stop.sh "$1" "$2" > "$I/eco/plateau_r$2.log" 2>&1 < /dev/null &
sleep 1; pgrep -af "plateau_stop.sh $1 $2"
