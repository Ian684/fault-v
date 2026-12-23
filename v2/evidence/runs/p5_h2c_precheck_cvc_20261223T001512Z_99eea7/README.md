# OEB check and electrical rule check of wrapper ws3

ChipFoundry's precheck needs the program cvc_rv (CVC 1.1.7) for two of its checks. It was missing when ws3 was signed off. It is built now (`v2/asic/h2c/wrapper/precheck/build_cvc.sh`)
and both checks ran on the same GDS, `6231972817146b851570c2bcf6140969eccf4f6981f054e59de79acd358a14fa`. Nothing in ws3 changed; its own receipt stays as it is.

## Official run (`precheck/`)

`precheck.sh ppa/h2c/h2c_wrap ws3 lvs`, ChipFoundry's code unchanged:

| Check | Result |
|---|---|
| `oeb` | **PASS**, no warning and no error on any of the 38 pads, with the approved pad modes (`outputs/reports/cvc.oeb.report`) |
| `lvs` | **PASS** again, circuits match uniquely; the extracted netlist has the same content as in the sign-off run |
| electrical rule check inside `lvs` | 3,584 floating inputs, no other finding. By ChipFoundry's rule this does not decide the group. Explained below |

The other checks say NOT_RUN in this `precheck.json` because only this group ran here. Their results are in `p5_h2c_signoff_ws3_20261222T222343Z_3082211/precheck/`.

## What the 3,584 findings are, and controls (`cases/`)

`precheck/cvc_cases.py` runs ChipFoundry's scripts on the same extracted netlist. The 18 SRAM macros are black boxes there, so nothing drives their outputs.
All findings listed, the floating nets are exactly the 896 SRAM outputs that the design uses and 896 nets inside the buffers behind them. None is anywhere else.

| Case | Changed | Result |
|---|---|---|
| `erc_official` | nothing | 3,584 floating inputs, all explained by the black boxes |
| `erc_declared` | macro outputs declared as driven | **0 findings** |
| `erc_no_driver` | Xsky130_fd_sc_hd__buf_4_3358 removed, so sky130_fd_sc_hd__buf_4_3358/X has no driver | found: 2 floating inputs on that net |
| `erc_swapped_supply` | supply and ground of Xsky130_fd_sc_hd__inv_2_90 swapped | found: 2 gate and source errors |
| `oeb_official` | nothing | no warning, no error |
| `oeb_stuck_high` | input of Xsky130_fd_sc_hd__buf_4_2518 tied to vccd1, so the enable of output pad 9 never goes low | found: output disabled |
| `oeb_no_output` | Xsky130_fd_sc_hd__buf_12_206 removed, so output pad 12 has no driver | found: missing output connection |
| `oeb_wrong_mode` | input pad 10 declared as an output | found: input is not driven |

## Limits

- The inside of the SRAM macros is not checked. Declaring their outputs as driven is an assumption, not a result.
- These are checks of connections and voltage levels in the netlist from the layout. They are not a simulation and say nothing about silicon.
- cvc_rv was compiled by hand with the flags and the source list of its own makefile, not with ChipFoundry's Docker image. Two builds gave the same file.
