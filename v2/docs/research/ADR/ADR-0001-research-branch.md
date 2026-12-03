# ADR-0001: Research branch, baseline tag and working copy
- Date: 2026-12-03 · Status: ACCEPTED (reversible) · Approval needed: no (local only) · Reviewer: pending human
- Problem: Fault-V 1.0 (main, final/, demo, H0/H1, releases) must stay read-only while 2.0 research proceeds (spec §1.1).
- Candidates: (a) worktree of the existing local clone `w26/github_stage/fault-v`; (b) fresh HTTPS clone.
- Evidence: local clone at da85858 is 14 commits behind origin/main and its SSH fetch fails with "Host key verification failed"; spec §10 forbids auto-accepting host keys.
- Choice: (b) fresh read-only HTTPS clone at `E:/Codex/Fault_V2_Diamond/fault-v`, HEAD 78ac5dafed39086dcfbdd36641ed08dff7d4b1d8 (= origin/main 2026-12-03, clean, no submodules). Local tag `baseline/fault-v1-diamond-20261203` -> 78ac5da (NOT pushed). Branch `research/fault-v2-diamond`; all new work under `v2/`.
- Risks: none to originals; the old local clone and the GitHub repo are untouched. Push/tag publication needs human approval.
- Reversibility: delete the clone directory.
