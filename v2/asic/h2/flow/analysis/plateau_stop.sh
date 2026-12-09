#!/usr/bin/env bash
# Stops a bounded ECO detailed route that has plateaued (user directive: a run stuck at the same violation count is
# stopped and handled by re-routing). Rule: after at least MIN_IT iterations, if the best count of the last WIN
# iterations is not at least PCT % below the best count before them, stop the container and write eco/rN.exit.
# Exits when the round ends by itself (rN.exit appears), reaches 0, or is stopped. Polls every 5 min.
# Usage (WSL): bash plateau_stop.sh <impl> <round> [WIN=3] [PCT=1] [MIN_IT=10]
I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/$1; r=$2; WIN=${3:-3}; PCT=${4:-1}; MIN_IT=${5:-10}
L=$I/eco/r$r.log; X=$I/eco/r$r.exit; C=fv2h2-eco-r$r
while true; do
  [ -e "$X" ] && { echo "$1 r$r ended by itself: $(cat $X)"; grep -a ECO_RESULT $L | tail -1; exit 0; }
  mapfile -t v < <(grep -a 'Number of violations' "$L" 2>/dev/null | grep -oE '= [0-9]+' | grep -oE '[0-9]+')
  n=${#v[@]}
  if [ "$n" -gt 0 ] && [ "${v[n-1]}" -eq 0 ]; then echo "$1 r$r reached 0 at iter $n"; exit 0; fi
  if [ "$n" -ge "$MIN_IT" ] && [ "$n" -gt "$WIN" ]; then
    before=$(printf '%s\n' "${v[@]:0:n-WIN}" | sort -n | head -1)
    recent=$(printf '%s\n' "${v[@]:n-WIN}" | sort -n | head -1)
    if [ $((recent * 100)) -gt $((before * (100 - PCT))) ]; then
      docker stop -t 5 "$C" >/dev/null 2>&1
      msg="plateau stop $(date -u +%FT%TZ): best of last $WIN iters $recent vs best before $before (< $PCT % better), iter $n"
      echo "$msg" > "$X"; echo "$1 r$r $msg"; exit 0
    fi
  fi
  sleep 300
done
