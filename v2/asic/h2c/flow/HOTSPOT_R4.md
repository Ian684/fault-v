# H2C c4j routing ECO

**Incomplete P5-1 and P5-2.** Best checkpoint `~/fv2_asic/ppa/h2c/h2c_c4j/runs/h2c_r20/final.odb` is routed with **221 native DRC** and **228 standalone markers**. Refer to the r20 table below for hashes. Do not use for P5-3. No zero report, antenna check or diode round was reached.

Relative to the recovered r1/42, native DRC fell from 249 to 221. The independent whole-chip check went from 262 to 228 with 34 removals and no new markers. The remaining full count is 203 shorts, 21 spacing and 4 NS Metal. Hotspot shares are 193/221 native and 193/228 standalone. No changes to cells or logical connections. The 8868 diodes in r1 were inherited. No new diodes, buffers, resizes, removals, RTL edits, rule changes or waivers.

Retained path is r1/42 → r5 → r12 → r13 → r15 → r19 → r20. Inventory equality and design_is_routed do not establish electrical equivalence or sign-off. All run directories remain in WSL.

All WSL paths relative to ~/fv2_asic/ppa/h2c/h2c_c4j. No RTL, cell, connectivity or rule changes in r4–r16.

## Diagnosis

Run hot.sh run survey and hot.sh run guides with absolute script paths in Ubuntu-D, then density.py and profile_c4j.py from the implementation directory. The first survey probe is in eco/survey.log, completed extraction in eco/survey2.log and eco/local{41,26,29}. Coordinates in µm. Report suffixes in runs/h2_eco_r*/01-openroad-detailedrouting are authoritative. The r3 minimum 817 is suffix 24, followed by 1902, 1134, 1091, 1067 and 988. Suffix 26 has 1134.

In x1050–1150 y2200–2450 the r1/41 clipped standard-cell footprint including taps and diodes occupies 28.6% of non-SRAM area (1064 intersecting cells, 322 diodes, 1831 signal terminals). Both r3/26 and /29 give 28.7%, 1057 cells, 322 diodes and 1835 terminals. The secondary box x1780–1818 y1805–1840 is 8.2% with 26 cells and no diodes. The archived layer counts are r1/41 met1–4 153/93/5/8 and r3/29 533/352/79/24. The figure 885 equals the r3/29 met1 plus met2 total. Utilizations are area fractions before row exclusions. The main box contains 219/259 r1/41 markers, 1027/1134 r3/26 and 906/988 r3/29 by lower-left coordinate (curve.py). In the 20 µm bin starting at (1100,2380) alone there are 122, 448 and 444 marker lower corners respectively.

DMEM SRAM banks 2 and 5 start at x1110, with facing edges y2246.54 and 2400. Fixed row ends stop at x1089.74 near bank 5. The hottest bin has no movable cells. No explicit block-level placement or routing obstructions observed in the survey window. Bank 5 csb0, web0 and clk0 touch the main box around y2440–2450. The bank_data[199] sinks include _120362_/A2 and _148439_/A2 with ANTENNA_6154–6159 nearby. bank_data[182] and m_req_wdata[90] appear 14 times each in r1 sources. The box intersects 92 met1 PG shapes (row rails) and four met5 PG shapes, no met2 straps.

Original GRT log gives chip-wide met1 31.60%, met2 38.24%, zero overflow. The saved grid has anomalous met2 usage 255 against capacity 15, identical across snapshots. Use r1 guide crossings as a local proxy, counting segments including possible same-net overlap. At x1110.9 the three rows starting y2380.5, 2387.4, 2394.3 carry 21/20/20 met1 segments against nominal 20–21 tracks. At x1800.9 y1821.6 there are 24. Across y2394.3 met2 reaches 19 at x1055.7 and x1069.5 against 15 tracks. The evidence points to through-route crowding at macro turns. Padding alone scarcely changes density and cannot clear the empty halo.

## Attempts

Baseline inputs/eco_r1_drt_iter41_frozen.odb has 259 markers and includes r1's 8868 native diodes. r2 net clearing plateaued around 379. r3 placement regressed as above. Preserve these runs.

### r4

eco/r4.log failed before DRT (missing Tcl Rect constructor). eco/r4b.log failed before DRT (dbGuide::create crashed with NULL via layer). eco/r4c.log uses a guide rectangle copy and explicit same-layer argument. Shift 43 long met1 marker-net guides to interior rows with met2 connections at both ends. Clear those wires only. Run command from the implementation directory after creating runs/h2c_r4 once is `bash <absolute-flow-dir>/hot.sh run r4`. Native DRT cap 8, plateau watch. No netlist changes.

### Recovered baseline

After r4 started, a read-only probe (eco/check42.log) confirmed runs/h2_eco_r1/01-openroad-detailedrouting/drt_iter42.odb loads, has 159691 instances and 96438 routed nets and returns design_is_routed 1. SHA256 7b8121cd281373270dfa9ef7c1f0d77657c8e4fb18b70d6add780efc27ed49fc. Adjacent fault_v_h2c_top.drc-42.rpt has 249 markers, 219 in the main box, SHA256 1667dbacd1e5e48d6e7dbe89a5ec70c9f1dbac806dc1756c7363c5f09dc5abdf. The Tcl introspection probe eco/check42b.log stopped on a native command with no Tcl body.

r4 DRC from iteration 0 onward is 8203 → 5435 → 5086 → 3893 → 3501. Stopped during iteration 5 because the main box barely moved (2429 → 2216 → 2205 → 2199) and total exceeded even r2 at the same iteration (2623).

### r5

Use trace42.tcl to export the recovered DEF and probe_def.tcl (eco/def.log) to measure via enclosures. detour.py runs/h2c_r5 searches a two-layer grid for detours between unchanged vertices. The obstacle model is approximate. eco/r5.prep selected 18 candidate nets including trivial replacements. Incremental DEF import left 18 unwired nets (eco/r5.import), rejected. Wire encoder import via patch_c4j.tcl (eco/r5.importb) passed design_is_routed and identical before/after instance, location, orientation, terminal and wire-presence inventories. No logic changes. First shell loop for standalone checks had an empty argument (eco/.full.log), retried explicitly.

Full drt::check_drc (eco/check42full.log and eco/check5full.log) gives 262 → 247. Baseline includes 8 li1 NS Metal and 39 spacing versus 34 spacing in the archived DRT report. No exclusions. compare_c4j.py found 15 removals, zero additions. r5 has 206 shorts, 33 spacing and 8 NS Metal. runs/h2c_r5/edit.odb SHA256 5665c1e7748bcc88b00b51f7aa7fa40c4023b0af4a24152df1f0d73794da1236 and runs/h2c_r5/check.drc f86d06eb1fb8cf23156b0718013f6c395710814d882f6bd5d56f44c47a08599b. Candidate only, no antenna check yet.

### r6–r12

All use fresh copies of r5. Each has eco/rN.import and runs/h2c_rN/{edit.odb,check.drc,before,after}. chains.sh imports a wire patch, compares inventories and runs full DRC.

* r6 chains.py extended the search across vias and up to met4 (eco/r6.prep). First import failed because the image lacks cmp (eco/r6.import.fail). Retried with Tcl comparison. 247 → 247, one removal and one addition. Rejected.
* r7 li_c4j.py with 100 nm vertical extensions on 13 li1 contacts gave 247 → 258 (13 removed, 24 new). Rejected due to nearby pin spacing. Original implementation used vertical extensions for all 13.
* r8 tries 25 nm with horizontal gap fill on the three left-edge contacts. Result 248, 11 added and 10 removed. Reject.
* r9 (li_c4j.py argument -25) moved contacts vertically, 255 (21 added, 13 removed), including PG spacing. Reject.
* r10 (argument 0) used 10 nm offsets, 25 nm extensions and lateral alignment, 242 (8 added, 13 removed). runs/h2c_r10/edit.odb aa08dc185a8861a388ffd462e5aa87aca1db96aeb44525cb7d69f05aebd08a3f and check.drc 77d9181896e6c0970185e2b32fb64a4785804af2b291411ebadf53d0facb536e.
* r11 (argument 1) adjusts the lateral offsets for edge contacts. All contact trials still use r5 as input. Result 251 (17 added, 13 removed), rejected.
* r12 clean_c4j.py selected six clean net edits from r10 on top of r5. eco/r12.prep lists the nets. Full DRC 247 → 241 with zero additions. runs/h2c_r12/edit.odb SHA256 2185404e33e9ef2f560d5571421b281a0bf0719557b89156aad80266750789ec and runs/h2c_r12/check.drc SHA256 5615878e1a05d036e0176e4123fc9ee1a8d1afdbdaa7926f2cb1d60f040cdfd3. No new diodes, buffers, resizes or cell removals.

### r13

continue_c4j.sh r13 r12 uses all wires intact to avoid damaging extended trunks. eco/r13.log, runs/h2c_r13. Cap 4. Native iteration 0 reports 234, matching the r12 standalone total minus seven li1 markers (r12 has 134 met1, 87 met2, 5 met3 and 8 met4). Native iterations 1–3 gave 234 → 234 → 231. Iteration 4 held at 231, stopped at cap. Full check via verify_c4j.sh r13 r12 final and eco/r13.verify gave 241 → 238, 3 removed and zero additions. design_is_routed passed. Inventory comparison to r12 passed. The remaining 204 shorts, 30 spacing and 4 NS Metal span li1/met1/met2/met3/met4 (7/133/87/5/6). No rule change or waiver. No antenna result until DRC is clean.

| Best available r13 artifact under runs/h2c_r13 | SHA256 |
|---|---|
| final.odb | 64949357a76557f51807a71262e3d1128b618d7e9328bfe8a7a1cd15248ad8f4 |
| continue.drc (231 native) | 9220b018899e347f481ac44add09036539a1019c433acbb805b53149d2e379fa |
| check.drc (238 standalone) | ada726f18f9d4cb0d296985282e667e06f62f2746790c3dccf9e43657bd4251f |

### r14–r16

groups_c4j.py on r13 found 33 non-li1 marker groups by shared net. The largest had 43 nets and 107 violations. Next two had 10 nets/36 and 7 nets/19. bank_data[182] and m_req_wdata[90] each appear in 14.

* r14 fine_c4j.py runs/h2c_r14 runs/h2c_r13 split long segments and searched at 230 × 170 nm pitch. chains.sh r14 r13 final gave 238 → 241 (13 removed, 16 added, including spacing and instance conflicts). Rejected. Logs eco/r14.prep and eco/r14.import.
* r15 accept_c4j.py runs/h2c_r15 runs/h2c_r13 runs/h2c_r14 isolated _072200_ and _050778_. chains.sh r15 r13 final gave 238 → 236 (2 removed, none added), inventory unchanged. eco/r15.prep and eco/r15.import. runs/h2c_r15/edit.odb SHA256 91d3509030d0a979521314d65e74ec14755dd726029477998d51f46ab88ae6ce and check.drc 3ffbe0753fabf119b0fcbfc9cfeda6f95287906cb68428d7f84a6c346cfbe140.
* r16 continue_c4j.sh r16 r15 intact-wire DRT to check the native count after segment repairs. eco/r16.log. Iteration 0 reports 229. SRAM master probe macro_c4j.tcl (eco/macro15.log) confirms one 283176.458 µm² obstruction each on met1 and met2, 61 on met3 and 143 on met4. No met5 master obstruction. The two met5 PG strap pairs in the main box span y2215.1–2218.1 / 2221.1–2224.1 and y2365.1–2368.1 / 2371.1–2374.1. R16 stopped at its cap after 229 → 229 → 229 → 229 → 229 (iterations 0–4), a plateau. Retain r15 as the input for further edits.

### r17–r19

* r17 upper_c4j.py runs/h2c_r17 runs/h2c_r15 and r18 with --wide were geometry searches only. No accepted path using met5 with the measured PG and signal shapes, even with 21 µm extra margin per side, finer pitch and higher endpoint preference. No DRT launched. Logs eco/r17.prep and eco/r18.prep. These searches are heuristic and do not demonstrate infeasibility.
* r19 notches_c4j.py runs/h2c_r15 runs/h2c_r19 adds small metal rectangles at seven same-net gaps. eco/r19.prep records anchors and gap bounds. Recheck with chains.sh r19 r15, eco/r19.import. Full check 236 → 228, eight removals and no additions. All seven patches retained. runs/h2c_r19/edit.odb SHA256 d030a1cf53f7a2c3a392d3a9eb0e47223aa5fd718078648090d21e29851e3890 and check.drc SHA256 18cd883a78649badc0dfea59f3f7b4aba82027b390e8bd5f102530b1743059ae.

### r20 verification

continue_c4j.sh r20 r19 1 gave 221 → 221. Stopped at the verification cap. verify_c4j.sh r20 r19 final found the same 228 standalone markers as r19, including seven li1 markers. The inventory runs/h2c_r20/audit matches runs/h2c_r5/before from r1/42 byte for byte. Logs eco/r20.log and eco/r20.verify. No antenna check yet.

| r20 artifact under runs/h2c_r20 | SHA256 |
|---|---|
| final.odb | a3d885e98b4cd43891ec05ece6594c88f42b16a864c7c66d5b0493eeb06aaea0 |
| continue.drc (221 native) | 654549447a7e095dc201c1b12ad50b722d1feb343c2dbe998a0d781f06819c3a |
| check.drc (228 standalone) | 18cd883a78649badc0dfea59f3f7b4aba82027b390e8bd5f102530b1743059ae |

### r21 regional planning

Separate GRT copies only. eco/r21.log skipped all wired nets. r21b cleared wires and guides in memory, applied 30% met1/met2 adjustment to boxes (1083 2379 1125 2412), (1083 2241 1125 2260), (1785 1812 1815 1837). Rejected due to implausible met1 resource increase of 38.18% (eco/r21b.log). r21c region_c4j.tcl sets macro extension and layer adjustment to zero and restricts boxes to the channels. eco/r21c.log has 96438 routed nets, 0 overflow and reductions of 417 met1 and 97 met2 resources. cuts_c4j.py compares eco/guide41 with runs/h2c_r21c/region.guide. Across the three highest y rows cited above met1 went from 21/20/20 to 13/10/17 and the met2 peak across y2394.3 from 19 to 15. These are planning counts only.

### r22

r22.tcl reads r20 and applies the r21c plan to bank_data[182] (20 guides) and m_req_wdata[90] (31 guides) only. Both nets had 14 marker occurrences in the earlier grouping. Log eco/r22.log. Native cap 4. Iterations 0–2 gave 623 → 516 → 561. Iteration 3 recovered to 346 but the main box held at 276. Hotspot counts at 1–3 were 249, 276 and 276. Iteration 4 ended at 329 with 276 in the box. Stopped at cap and rejected because it removed 27 but introduced 135 native markers relative to r20. No routing container remains active.

## Remaining work

The r20 non-li1 marker graph has 29 components. The largest connects 41 nets with 103 violations, including bank_data[182], m_req_wdata[90] and _050820_. The next two contain 36 and 19. Changing only two entire routes moved the conflicts onto other occupied tracks. The empty placement halo, full local track rows and unsuccessful individual detours suggest the next experiment should reroute a group of crossing segments together.

Start at r20. Extract the 41-net component with boundary vertices fixed just outside the congested turn. Include existing via cuts, pin shapes and neighboring wires as obstacles. Negotiate tracks jointly across the component, then transplant only verified segments into a copy and repeat the inventory, standalone DRC and native checks. The current single-chain search cannot allocate shared tracks jointly. Once DRC reaches zero, run check_antennas and the H2 diode loop with DRC rechecks.

## Round 2, 2026-12-21

Rehashed r20 final.odb before starting. No active router. Paths remain relative to the same WSL implementation. No netlist changes.

* r23 joint_c4j.sh r23 r20 0 final failed in mask construction on met5. r23b keeps met5 wires fixed, includes the met4 landing metal and uses the existing via enclosures as cut keepouts. Pin boxes are conservative met1 keepouts. This is an approximate search, with full DRC required before acceptance. On each pass rip up one fixed-end chain per active net, allocate paths in marker-count order, restore failed chains and repeat. eco/r23b.prep shows 41 -> 20 -> 7 -> 2 -> 0 viable replacements.
* r24 and r25 use component indices 1 and 2. eco/r24.prep and eco/r25.prep give 10 -> 3 -> 0 and 7 -> 2 -> 0. No surviving transplant on any of the three groups. No ODB edits or DRC runs for these empty patches.
* r26 widened the two DMEM region adjustments and raised all three to 45%. Stopped during GRT after met2 resources increased from 1501741 to 1763548 (eco/r26.log).
* r27 reruns global and detailed routing from r20 placement with r21c channel derating. All 96438 nets globally routed with zero overflow. met1/met2 resources 1714603/1501644. See eco/r27.log and runs/h2c_r27. No changes to placement, logic or rules.

## Round 3, 2026-12-21 UTC

The first r27 died with WSL during iteration 1 (eco/r27_killed.log, runs/h2c_r27_killed/KILLED.txt). Claude restarted identical r27.tcl. Keep the Windows keepalive running. The rerun reports (eco/r27.log, runs/h2c_r27/route.drc-N.rpt) give these totals starting at suffix 1.

    1-10   20083 19907 14317 11865 9480 8429 7770 7099 5572 3032
    11-20  1775 1221 869 689 581 500 1112 292 201 137
    21-30  126 114 113 110 109 93 93 33 32 32
    31-40  32 25 25 25 23 23 23 23 22 22
    41-50  22 22 17 17 17 16 16 15 15 15

DMEM box peaked at 3690 on 3, dropped to 94 on 14, 5 on 19, 2 on 20-27 and zero from 28. Continue watching after the new best at 48. At 50 all 15 markers (13 shorts and two spacing) lie in the secondary box. The r27 met1 guide counts at x1800.9 in rows 262-265 are 9, 3, 20 and 15. The two rows just above the derated region remain busy.

* r27a links source.odb to runs/h2c_r27/drt_iter50.odb (SHA256 8d0fcdbc29a101ac11d32a54b018793e22dd0a08c77c98b5c8a5a24e00636ff8). Native report SHA256 e1bb5e7a991dee6fff4607181d3f16aab7f7d4304b5a86cf8f7c58b4b6cd1c56. verify_c4j.sh r27a r19 source passed routing and inventory checks. Standalone 24 includes five li1 NS Metal and four li1 spacing. See eco/r27a.verify and eco/r27a.summary.
* r28 fine_c4j.py on r27a then chains.sh r28 r27a source. Standalone 24 to 22 with no additions. Removed shorts on _031055_ and _071437_. See eco/r28.prep, eco/r28.import and eco/r28.summary.
* r29 li_c4j.py on r27a with argument 0. Standalone 24 to 21 but six additions including a cross-net spacing violation. Reject. See eco/r29.import and eco/r29.summary.
* r30 contact30.py on r28 with mode 2 shifted upper contacts down 10 nm. Standalone 22 to 20 with seven additions. Reject aggregate. eco/r30.import and eco/r30.summary.
* r31 upper_c4j.py --wide on r28 found no replacement via met5. eco/r31.prep. No import.
* r32 accept_c4j.py with r28 base and r29/r30 trials retained five clean contact shifts. eco/r32.prep, eco/r32.import and eco/r32.summary. The contacts are disjoint from the r28 metal edits. Standalone 22 to 17 with no additions. runs/h2c_r32/edit.odb c32685c1e745ebd3d245bccd7ce3af66efd41daf44b0063039bf18ecf0bb5813 and check.drc 65da13cfb3e31b52ae11709b60094687c10e6b89151e21fe5c837ef6de1c09eb.
* r33 combined notches_c4j.py and contact30.py mode 3 (append patch.def and names from r33li), both from r32. Standalone 17 to 23 with six removals and 12 additions. Reject LI +5 nm vertical shifts. eco/r33.import and eco/r33.summary.
* Stopped assigned r27 at 23:02 UTC during 51 (eco/r27.exit 137). Reports 48-50 are byte-identical and after another 24 minutes in 51 there was no new report, over 42 minutes since the best. Stopped one report before the projected four equal results because local repairs already improved on this checkpoint. No result claimed for 51. The keepalive was untouched.
* r34 GRT planning deferred until after local checks. Initial launch blocked by automatic review during r27. No run produced at that time.
* r35 accept_c4j.py from r32 with r33 selected only the _061906_ met2 notch fill. Appended r35li contact30.py mode 4 horizontal fixes based on r32. See eco/r35.prep, eco/r35.import and eco/r35.summary.
  r35 result 17 to 18. The notch cleared two markers, but moving the contact on u_soc.u_seq.u_eng.i[7] introduced four, including minimum area. Reject.
* r34 ran after r27 and r35 exited. r34.tcl starts from r20 placement like r27, retains both DMEM adjustments and uses 45% on met1/met2 in an L around the secondary corner. eco/r34.log reports 96438 global nets and zero overflow. met1/met2 resources 1714495/1501576. cuts_c4j.py on runs/h2c_r34/region.guide gives 10/9/8/8 at x1800.9 rows 262-265 versus 9/3/20/15 on r27. DMEM rows 345-347 at x1110.9 are 14/10/17 versus 13/10/17.
* r36 from r32 with notches_c4j.py plus r36li contact30.py mode 5. eco/r36.import and eco/r36.summary.
  r36 17 to 15, removed six but four replacement li1 NS Metal markers. Retain as candidate only, prefer the notch alone on the r32 branch.
* r37 detached_c4j.sh r37 r34 grt 64 uses the r34 global route. eco/r37.log and runs/h2c_r37/continue.drc-N.rpt. One detached Docker job with an explicit cap and manual plateau monitoring.

### r37 native zero

DRT-0199 counts 0 through 28 are 135055 86625 83199 20346 10687 8156 6552 5616 4983 3668 1461 906 640 499 422 408 244 269 85 37 27 15 14 13 7 8 3 3 0. Earlier per-iteration report counts differ from native totals (e.g. 20042 and 19617 at 1 and 2). Both boxes stayed clear from 20. Natural exit 0. No new cells. verify_c4j.sh r37 r19 final passed inventory and design_is_routed. Independent check still found 12 li1 markers. Antenna 1959 nets and 2798 pins. See eco/r37.log, eco/r37.verify, eco/r37.summary.

| runs/h2c_r37 | SHA256 |
|---|---|
| final.odb | 811740f058897a54282e28b2ca44b8e10ba9f6a3ca1e8510be2e6f71ee134c93 |
| continue.drc | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| antenna.rpt | 1c1e09e9f4d79156e871350335f461a6c7fe1682c5698c3b411faf775c3cbb6c |

### r38

detached_c4j.sh r38 r37 final 64 diode. eco/r38.log. Native diode_only at ratio margin 0 then global_connect. Inserted 7735 sky130_fd_sc_hd__diode_2 instances ANTENNA_8869 through ANTENNA_16603. Each location and terminal net listed in runs/h2c_r38/diodes.tsv SHA256 14754c2307e4d21d93abe8ab1e2915b8dad64847a2e996f44edff7919f61eac9. No original instances missing or resized. No new buffers.

## Round 4, 2026-12-22, Claude (Codex usage limit until 12-27)

* r38 stopped by hand at one identical short from iteration 39 to 52 (bank_data[206] / net749, met1, 1793.2 2399.8). STOPPED.txt.
* r39 clear_c4j.tcl on r38 iteration 51, both nets cleared whole. 376 110 99 85 68, worse. Stopped. Antenna base of r38: 206 nets.
* r40 r38 iteration 52 exported and checked: 14 standalone markers, the short plus 13 li1 (most are 2 nm slivers; Magic/KLayout
  in P5-3 decides on them).
* r41 fine_c4j.py found no detour.
* r42 swap_c4j.py, hand edit. The two nets must cross once; the crossing moves from the corner to x 1777.67, where [206] already
  hops on met2, and the tracks swap from there on. Standalone 14 to 13, 0 added, inventory unchanged.
  edit.odb SHA256 e60530c8cd36dd490005b737e66b1ffd35adf58e13f8ad0a92e1066681496102.
* r43 diode round 2 from r42: 206 antenna nets, 498 diodes. Running, driven by ant_loop_c4j.sh.
* r43 stopped. repair_antennas unrouted the 206 nets as a whole; 15,587 markers at iteration 0, stuck at 860 at 8.
* hook_c4j.sh / hook_c4j.py / hook_prep.tcl (own stub router): the diodes go into the clean r42 database, every existing wire stays, and
  each diode gets a short met1..met4 stub to its own net. Only a target wire is split at the junction.
  r50 to r52: 24 to 34 antenna nets left, 47, 28 and 7 added markers (same-net gaps, doubled vias); the checks were tightened each time.
  r53: 414 of 498 diodes connected, 0 added markers, antenna nets 206 to 36.
  r54 to r57: own diode sites, 36 to 6, 5, 4, 4. Two stubs joined through a layer above the violating one, two gate pins are on met1.
  r60 (from r53): stubs limited to the violating layer and below, a met2 hop in _075779_ and net892. 36 diodes, 0 added markers, **antenna 0**.
* Audit r42 to r60: 167,426 to 167,876 instances, 450 new diode_2, none missing, moved or resized; 0 connection differences besides
  the diode pins.
* ECO round 4 (run_eco_h2.sh, empty clear list, 64) on inputs/h2c_r60_frozen.odb: native DRC 0 at iteration 0, antenna 0.

| runs/h2c_r60 | SHA256 |
|---|---|
| edit.odb = inputs/h2c_r60_frozen.odb | f3ce86fcbfffc324e67d0a6e836f41855a1c8a538bb93d955db2189e75ce8359 |
| check.drc (13 li1 markers, open until Magic/KLayout) | 1dad077beeccb5d26ad4b0c63e7501d6b3224cd0ae852718e48f909d1859b356 |

Netlist changes against r1/42: 7,735 (r38) + 450 diodes. No buffer, resize, removal, waiver or rule change.

## Round 5, 2026-12-22, Claude: timing repair on the clean layout (r70 to r106)

so1 (r60) had DRC and antenna 0 but 24,420 slew, 2,200 cap and 311 hold violations (worst hold -1.37 ns, setup +7.05 ns, TT), because
repair_design had never run on the routed wires. The
native router cannot reopen the hand-repaired layout, so every change is local: `eco_plan.py` reads the nine-corner reports and writes
operations, `eco_c4j.py` places the cells in filler sites and routes the few new wires itself, `eco_import.tcl` writes them into the ODB and
runs check_drc and check_antennas. No existing wire moves except at the cut or contact an operation needs. Each run is `runs/h2c_rNN`
(ops.json, eco.log.json, edits.tsv, check.drc, antenna.rpt, sta/).

| runs | operations (failed) | result |
|---|---|---|
| r70 to r72 | 2,368 buffers and stronger cells (166 to 181) | first working engine; 44 then 32 then 0 new markers; slew 23,775 (early count of r60) to 1,442 |
| r73 | 186 (117) | rejected: 249 nets open that `design_is_routed` did not see. Since then an own audit: every net must be one piece |
| r80 to r88 | 2,350 again with the audit, then 433 | slew 309, 26 cap, hold TNS -3.4, then clean at TT |
| r90 to r94 | 3,204 for the slow corner, then 58 | SS slew 29,472 to 0 beside the SRAM pins, SS setup +0.31 to +1.64; nine corners met with the resistances used then (nominal, see below) |
| r95 to r97 | antenna stubs, 14 dead cells removed | signed off as so2: **FAIL**, 65 slews at TT / RC max |
| r98 to r103 | 709 (63 retried later) with the real corner resistances | slew and cap 0, antenna 11, 2, 4, 2, 1, 0 |
| r104 to r106 | 145 hold cells and buffers | hold margin for a 5 % OCV derate; **r106 is the so3 input** |

* Cause of the so2 failure: the early extraction used the nominal wire and via resistance in all three RC corners (RC max is about 1.9 times
  that, RC min 0.6). `signoff/early/rcx.tcl` now loads the corner's tech LEF; its SPEFs equal the sign-off SPEFs net by net.
* r98 to r106: 0 new DRC markers in every run, the 13 li1 markers of r42 unchanged (KLayout DRC in so2 and so3: 0). r106: 99,190 nets, 0 split.
* Equivalence of r106 with the synthesis netlist: `p1_eqy_route_20261222T122311Z_e7b5f99` (12,565 of 12,565 cones proved), control
  `p1_eqy_route_bad_20261222T122313Z_5e07810` detected.

| file | SHA256 |
|---|---|
| runs/h2c_r97/edit.odb (so2) | 6dc8faf63f4299dec16dd6703bb14f98adae1d52cbb7629fedf34989b6a8fbe0 |
| runs/h2c_r106/edit.odb = inputs/h2c_c4j_so3_frozen.odb | e0461e711867ce48ced29839b7e8a79cdaf89f355370f5a38b84acdd8f47aac0 |
| runs/h2c_r106/edit.nl.v | e85ede82ad29a788e09be30cd29be593c9c42c89765567feaba2316d39517807 |
| runs/h2c_r106/check.drc | 1dad077beeccb5d26ad4b0c63e7501d6b3224cd0ae852718e48f909d1859b356 |
