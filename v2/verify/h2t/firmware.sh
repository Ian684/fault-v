#!/bin/bash
set -eu
out=$1
shift
verilator --version
verilator --binary --timing --top-module tb_fw -Wno-fatal --Mdir "$(mktemp -d)" -j 6 -o "$out/tb_fw" "$@"
