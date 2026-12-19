# H2T board runs 2 to 4 (target fv2-pynq-h2t-k4_62), 2026-12-19, BOARD_MEASURED

All three were run by Claude in the board's Jupyter root terminal (the owner logged in to Jupyter), from
/home/xilinx/fv2_h2t/ (the directory the owner's board_run_h2t.ps1 run created; uploaded files checked by sha256 on
the board against the PC copies before each run). The board clock reads 2026-09-30 (no time sync): every time and
stamp below is board time.

## C08 (bundle H2T62_c08: the same imem/dmem/scratch as the H2T-6 c08 SIM, 12 hops of speech_tune_stream.npy)
- `H2T62_c08/receipts_c08_20260930T111741Z.jsonl` sha256 3364adf5... (equal on the board and here; copied as text
  through the Jupyter file API and re-hashed).
- hw_crc = host_crc = **380d3327**, 144 words: equal to the H2T-6 SIM (run_board_sim.py c08, H2 and H2T both
  380d3327). fclk0 62.5 MHz. PC verify_receipts.py: PASS, 12/12 windows, 0 class / 0 logit mismatches.
- hw_cycles 951,687 vs SIM 261,089: not comparable, the board host feeds the input FIFO at Python speed.

## IRQ self-test (v2/verify/h2t/board_irq_host.py, imem from run_board_sim.py irq `h2t6_irq_20261219T105607Z_147e19`)
- `irq/irq_receipt_20260930T111749Z.json` sha256 07029a0a... (equal on the board and here).
- words [600d0007], hw_crc = host_crc = 448ff8b0, halted, halt_cause 9 (EBREAK), status 00090101, fclk0 62.5 MHz,
  PL ID f2b00100, params 90083128: equal to the SIM reference (600d0007, CRC 448ff8b0, HALT cause 9).
  hw_cycles 11,123 vs SIM 1,236: the firmware waits for the host's input word.

## 30-minute stress (H2T62_speech_test, --repeat=1000 --max-seconds=1800)
- Board file receipts_stress_20260930T104617Z.jsonl, 317,670,785 B, sha256
  4324518d820057aee1a9e359c579582eed7df7225a2efbc5b64e46339f81e389; host EXIT 0; end ok true, time_capped true,
  1801.5 s.
- Board-side counts (grep on the board): 699 seg_end records, 0 with an error; the six segment CRCs each repeat
  116 or 117 times and nothing else appears (14ffdabd, 3872fef0, 3a129a99, 6b5a4bbf, 87eaf08c, a50dadb7; run 1's
  segment 5 CRC is 14ffdabd).
- Copied to this PC through the Jupyter file API as gzip (62,455,253 B, sha256 35ebd73e..., equal on the board);
  the unzipped file re-hashes to 4324518d... Kept outside the repo as for G8: see
  `H2T62_speech_test/receipts_stress_20260930T104617Z.EXTERNAL.txt`.
- PC verify_receipts.py (bundle H2T62_speech_test): **PASS**, 1,398,000 windows (12,000 distinct, 1,386,000 replays),
  699/699 segments, 0 class / 0 logit mismatches, cycles_per_hop_median 75,757 (run 1: 74,883).
  `H2T62_speech_test/summary_stress_20260930T104617Z.json`.
