#!/bin/bash
# Lists detailed_route options and ECO/incremental support strings in the pinned OpenROAD (read-only).
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm "$img" bash -c 'echo "help detailed_route; help global_route; help detailed_placement; help set_placement_padding" > /tmp/h.tcl; openroad -no_init -exit /tmp/h.tcl 2>&1 | tail -60; strings $(command -v openroad) | grep -iE "eco|incremental" | grep -iE "drt|droute|detailed" | head -20'
