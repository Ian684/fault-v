# Fault-V 2.0 session protocol (supplements the spec; never lowers its gates)

The binding contract is `Fault-V_2.0_Diamond_Claude_Development_Spec.md` v1.0 (2026-12-03), supplied by the user. It is not stored in this repo yet; ask the user before adding it. Do not edit the spec to make acceptance pass.

Read these at the start of every session, in order:
1. `v2/STATUS.md`
2. `v2/docs/acceptance/ACCEPTANCE.csv`
3. `v2/docs/research/ADR/`
4. `v2/evidence/INDEX.md`
5. The latest `Gxx_REPORT.md`

Rules:
- `main`, `final/`, `demo/`, `history/`, the releases and the local W24/W25/W26 workspaces are read-only.
- Do not push, merge or change a release without human approval.
- Python runs in `../venv`. CWRU data is in `../data/cwru` and the test split (load 3) is sealed in code. Do not unseal it before G1 freezes.
- WSL tools are reached through PowerShell (`wsl -d Ubuntu-D -- bash <script>`); Git Bash rewrites `/mnt/...` paths. The LibreLane image is loaded by ID `sha256:62371fe7…` and holds yosys, sby, openroad and klayout.
- Every run writes to `v2/evidence/runs/<name>_<utc>_<id>/` with `meta.json`, which records the commit, dirty state, hashes and command. Failed runs are kept.
- Evidence classes must not be mixed: SIM, THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED, ASIC_ESTIMATED.
