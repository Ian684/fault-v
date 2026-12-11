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

## Ecosystem impact report (owner's standing rule, 2026-12-11)
fault-v-ecosystem is pinned to hardware commit f7272017389aeddd950f2be43f3a36c1217891fd (contracts/fv2-pynq-k4_75.target.json)
and reads this repo only through git objects. Before each commit, check whether it touches:
`v2/rtl/`, `v2/runtime/fw2/`, `v2/fpga/fw_v1/`, `v2/verify/fw_v1/`, `v2/tools/fv2c.py`, `v2/spec/{abi_v1,numeric_contract,theorem_R,cert_theorem}.md`,
`v2/contracts/`, `v2/scripts/make_target_manifest.py`, `v2/fpga/g8_board/`, `v2/verify/board/`, `v2/models/`, `v2/reference/oracle.py`,
`v2/evidence/{g1,g3,g8}` (append only, never rewrite).
If it does, end the reply to the owner with a separate line starting "【影響 ecosystem】": commit, paths, and one sentence on what
changes for software (ISA, MMIO/ABI, firmware, compiler output, timing, bitstream). Report the same way, even with no such path:
G9 sign-off of H2 (commit, GDS/netlist hashes, report path); a fixed H2C pin map or bring-up interface (UART/GPIO/clock/reset/boot);
any plan to put a variant (H2D, H2C, CSR/traps, MBIST) into the FPGA build or a new board target; a new/changed target manifest or
a request to activate one. Not reportable: `v2/asic/` (except G9 sign-off), `v2/benchmarks/`, `v2/docs/`, SRAM characterisation,
STA, DFT/harness ASIC variants, package/PCB, while the paths above stay untouched. Never edit the ecosystem repo; the owner relays.
