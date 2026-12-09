#!/usr/bin/env bash
# Container status, CPU/memory and the openroad processes inside each route container.
docker ps --format '{{.Names}} | {{.Status}}'
docker stats --no-stream --format '{{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}}'
for c in $(docker ps --format '{{.Names}}' | grep fv2h2); do echo "== $c"; docker top $c -o pid,etime,time,rss,args | grep -i openroad | cut -c1-140; done
free -g | head -2
