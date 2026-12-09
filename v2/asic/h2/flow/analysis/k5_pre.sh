#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k5
ls -la $I/runs/h2_route/06-openroad-detailedrouting/drt_iter32.odb; ls $I/eco 2>&1
python3 -c "import json;c=json.load(open('$I/config_route.json'));print({k:v for k,v in c.items() if 'THREAD' in k or 'ANTENNA' in k})"
nproc
