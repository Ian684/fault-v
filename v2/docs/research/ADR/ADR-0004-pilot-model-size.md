# ADR-0004: Pilot model size fits the 36 KiB partitioning
- Date: 2026-12-03 · Status: ACCEPTED for pilot · Reviewer: pending
- Problem: FC1 512x32 int8 = 16 KiB alone fills DMEM (16 KiB); the data bus cannot read IMEM (fault_v_soc.sv: data side maps DMEM 0x1000_0000 and scratch 0x1001_0000 only).
- Choice: hidden 32 -> 16 (FC1 8 KiB). Data footprint at hop 128: weights 10,112 B + activations 928 + tags 148 + metadata 32 + input 196 + bound tables 1,408 + stack 1,024 (estimate) = 13,848 B <= 20 KiB (DMEM+scratch). Code goes to the 16 KiB IMEM (size not yet measured).
- Risk: smaller head lowers the head share and C2's ceiling; the G1 model search must respect the same partition table.
