#!/bin/bash
# Usage (WSL): bash stop_impl.sh <impl>  - stops every container of one implementation
for c in $(docker ps --format '{{.Names}}' | grep -- "-$1-"); do docker stop -t 5 "$c"; done
docker ps --format '{{.Names}} {{.Status}}'
