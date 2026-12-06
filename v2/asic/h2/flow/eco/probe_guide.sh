img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm -v /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco:/e "$img" openroad -python -exit /e/probe_guide.py 2>&1 | tail -30
