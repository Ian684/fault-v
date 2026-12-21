# equiv_rtl stopped by hand (2026-12-21 13:10 CST, owner decision)

- equiv_make: 7,466 $equiv cells (flops paired by name, SRAM macros exposed).
- equiv_simple -seq 5: 158 proven, 7,308 unproven.
- equiv_induct -seq 5: the joint induction failed at every step from 1 to 5. In the per-cell workset pass, 3,378 cells were tried by
  2026-12-20 17:49: 1,274 proven, 2,104 failed. After that the log did not move for 19 h, while WSL swapped (yosys RSS 7 GB, swap 3.7 GB).
- Stopped because the pass cannot reach PASS: at the observed failure rate about 4,000 or more cells would stay unproven.
  Unproven cells are mostly flop outputs (6,338 IQ). The largest groups sit in the multipliers (u_cpu.mul_p1/p2,
  u_seq.u_eng.prod1/p2/mag2/rmag3), the u_custom datapath, and the counters and queues downstream of them.
- Kept: status_make.txt, status_simple.txt, yosys_full_at_stop.log.gz (the log as it was at the stop). No status_final.txt exists.
- Verdict: RTL -> s1 equivalence NOT PROVEN by this method. Next: change the method (see the handoff).
