# P7 checks | THEORETICAL

From the repository root, using Python 3. The generator overwrites project,
schematic, library, table and BOM. Skip regeneration when checking manual edits.

```powershell
../venv/Scripts/python.exe v2/board/generate.py
../venv/Scripts/python.exe v2/board/check_netlist.py
```

The checker reads the flat KiCad S-expressions and cached pin locations,
inverts symbol-local Y, follows each 5.08 mm stub to its local label and
compares labeled nets. It checks library/cache equality, reference/value/
footprint correspondence with BOM, CSV port and signal coverage, U1 pad
order and specific header contacts, seven supplies and returns, LDO,
selector, shunt and monitor chains, clock, reset, UART, flash and protection
connections. It assumes unrotated symbols, no buses, no implicit power
symbols, crossings or alternate paths. Rework the parser for other topology.
It cannot certify KiCad syntax, detect arbitrary geometric shorts, validate
component pinouts, jumper population, analog performance or prove adapter
bonds. The two WB rows have **external proxies only**. Validate internal
behavior with management configuration and powered harness tests.

## KiCad 8 pending

Run from the repository root with KiCad 8 on PATH. First open the project,
resolve the local fv2 library via sym-lib-table, check all footprint names
against installed libraries, inspect pin numbers and compare the exported
netlist with the adapter worksheet and approved device drawings.

```powershell
kicad-cli sch export netlist --format kicadxml -o fv2_bringup.xml v2/board/kicad/fv2_bringup.kicad_sch
kicad-cli sch erc --severity-all --exit-code-violations -o fv2_erc.rpt v2/board/kicad/fv2_bringup.kicad_sch
```

Review every error and warning, especially external supply drive, high-Z
pins and conflicting outputs in every jumper state. U1 and cable pins are
passive connector contacts. ERC cannot enforce supply order or mux ownership.
No PCB is supplied. After package reconciliation, adapter design, stackup,
constraints, placement, routing and zone fill, run the following on the
future board file and repeat on the adapter with its own path.

```powershell
kicad-cli pcb drc --severity-all --schematic-parity --exit-code-violations -o fv2_drc.rpt v2/board/kicad/fv2_bringup.kicad_pcb
```

KiCad import, ERC, DRC and manufacturing outputs remain pending. Require
independent review of returns, Kelvin routing, bypass placement, ESD paths,
signal integrity, assembly clearances, fabrication rules, drill and Gerber
plots before owner release. No ordering or shuttle authorization is implied.
