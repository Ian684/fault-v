# H2T62_speech_test board runs (target fv2-pynq-h2t-k4_62), 2026-12-19

Evidence class: BOARD_MEASURED (receipts written by fv2_host.py on the PYNQ-Z2), verified on the PC by
`v2/verify/board/verify_receipts.py` (independent oracle).

## Run 20261219T102947Z (owner, `v2/verify/h2t/board_run_h2t.ps1`)
- Run by the owner over SSH with interactive passwords; the script's step 4 (PC verification) was left running
  and then re-run by Claude: `summary_20261219T102947Z.json` verdict **PASS**, 12,000/12,000 windows,
  class_mismatch 0, logit_mismatch 0, 6/6 segments, cycles_per_hop_median 74,883 (verify took 16.7 min).
- receipts sha256 `912b9b1839b2b8b538720ed745e9b44b49179b7f3b6ab811ab69b09e76a71422` (2,715,099 B), identical to
  the copy still on the board (`sha256sum` on the board, 2026-12-19).
- begin record: fclk0_mhz 62.5, overlay 0.605 s, repeat 1; bundle hashes as in manifest.json (bit `b261e2cc…`).
- 6/6 segments: host_crc == hw_crc, hw_count 24,000 each, error null, about 2.5 s each; end ok true, 15.1 s.
- host_*.log is empty (fv2_host.py prints nothing on success; the G8 host logs are empty too).

## Second run on the board (Claude via the board's Jupyter terminal, owner logged in)
- Same files, uploaded through Jupyter, board hashes checked equal to the bundle before running; run as root.
- Board file `receipts_20260930T102758Z.jsonl`, sha256 `5dc4685af7de1da8a3422083e8d39f95af03db0c50944e0b979118f55c59a35c`
  (2,715,097 B), HOST_EXIT 0. Not copied to this PC (the browser download needs a save dialog); kept on the board
  in /home/xilinx/fv2_h2t/H2T62_speech_test/. Not part of the evidence until copied and verified.

## Board clock
The board's clock reads 2026-09-30 (no time sync), so the "time" fields inside receipts and the second run's file
stamp are board time, not real time. The first run's file stamp comes from the PC.
