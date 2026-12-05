#!/bin/bash
# G8: run board builds strictly one after another (Vivado IP-integrator start-up is not safe to overlap).
# Each line of the queue file: <tag> <MHz> <core> [K:V ...]
here="$(cd "$(dirname "$0")" && pwd)"
while tasklist 2>/dev/null | grep -qi "^vivado.exe"; do sleep 20; done
while read -r line; do
  [ -z "$line" ] && continue
  "$here/run_build.sh" $line
done < "$1"
