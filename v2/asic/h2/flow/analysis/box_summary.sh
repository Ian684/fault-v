# Usage: bash box_summary.sh <impl> <run tag> "<x0 y0 x1 y1>"
bash "$(dirname "$0")/box_insts.sh" "$@" > /tmp/box.txt
grep count /tmp/box.txt
grep '^IN' /tmp/box.txt | awk '{print $3}' | sort | uniq -c | sort -rn | head -10
grep '^IN' /tmp/box.txt | awk '{n=$2; sub(/[0-9_]+$/,"",n); print n}' | sort | uniq -c | sort -rn | head -10
