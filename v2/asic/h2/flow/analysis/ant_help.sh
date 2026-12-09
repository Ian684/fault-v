#!/usr/bin/env bash
# Print OpenROAD's usage for the antenna and incremental-route commands (inside the running k5 container).
c=$(docker ps --format '{{.Names}}' | grep fv2h2 | head -1)
printf 'help repair_antennas\nhelp check_antennas\nhelp detailed_route\n' > /tmp/h.tcl
docker cp /tmp/h.tcl $c:/tmp/h.tcl
docker exec $c sh -c 'openroad -no_init -exit /tmp/h.tcl 2>&1 | tail -40'
