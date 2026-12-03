"""Alt-1 G0 cost model: L2 cycles per window for the pilot causal Conv1D model under feed / job / state-management options.

Evidence class: THEORETICAL, parameterized by MEASURED Fault-V 1.0 numbers:
  - A0 DOT4 steady interval 7.01 cycles/group (v2/verify/baseline_feed, xsim, DMEM delay 1), single-group job 14 cycles;
  - CPU-driven accelerator job overhead ~110 cycles, inferred from historical 1.0 regression logs
    (history/19_asic_synthesis_sta/logs/stream_mode0.csv: DOT_main_ACC_1 212 cyc vs DOT_main_CPU_1 141 cyc incl. 53-cycle
    software DOT) -> swept 60..160 as a sensitivity.
Every other parameter is an explicit assumption and is swept. Not cycles of any built Alt-1 hardware.
"""
import itertools
import json
import os
import sys

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def layer_dots(model, dense, hop):
    """List of (n_dots, groups_per_dot) per layer for one window (hop new samples)."""
    convs = model["convs"]
    W = model["arch"]["window"]
    S = 1
    for c in convs:
        S *= c["s"]
    T = W // S
    if dense:
        n3 = T
        n2 = (n3 - 1) * convs[2]["s"] + convs[2]["k"]
        n1 = (n2 - 1) * convs[1]["s"] + convs[1]["k"]
        outs = [n1, n2, n3]
    else:
        cum = 1
        outs = []
        for c in convs:
            cum *= c["s"]
            outs.append(hop // cum)
    res = []
    for n, c in zip(outs, convs):
        fan = c["cin"] * c["k"]
        res.append((n * c["cout"], -(-fan // 4)))
    H = len(model["fc1"]["bias"])
    K = len(model["fc2"]["bias"])
    fan1 = len(model["fc1"]["weight"][0])
    res.append((H, -(-fan1 // 4)))
    res.append((K, -(-H // 4)))
    return res, outs


def cycles(layers, p, per_output_jobs, cyc_per_group, hw_requant, state_mgmt_sw, n_layer_desc):
    c = 0.0
    for n, g in layers:
        if per_output_jobs:
            c += n * (p["job_overhead"] + g * cyc_per_group + p["single_job_extra"])
        else:
            c += n * g * cyc_per_group + n * p["engine_per_output"]
        c += n * (0 if hw_requant else p["cpu_requant_store"])
    if not per_output_jobs:
        c += n_layer_desc * p["layer_descriptor"]
    if state_mgmt_sw:
        c += p["sw_ring_mgmt_per_window"]
    return c


def main(model_path, hop=128):
    model = json.load(open(model_path))
    base = dict(job_overhead=110, single_job_extra=7, cpu_requant_store=25, engine_per_output=1,
                layer_descriptor=60, sw_ring_mgmt_per_window=150)
    sweeps = dict(job_overhead=[60, 110, 160], cpu_requant_store=[15, 25, 40], engine_per_output=[0, 1, 3],
                  layer_descriptor=[30, 60, 120], new_feed_cyc_per_group=[1.0, 1.5, 2.0],
                  sw_ring_mgmt_per_window=[50, 150, 300])
    dense, _ = layer_dots(model, True, hop)
    reuse, outs = layer_dots(model, False, hop)

    def scen(p, ncg):
        A0 = 7.01
        return {
            # Fault-V 1.0 hardware, CPU issues one DOT job per output, CPU requantizes and stores
            "B2_v1_dense": cycles(dense, p, True, A0, False, False, 0),
            "B7SW_v1_reuse": cycles(reuse, p, True, A0, False, True, 0),
            # new datapath (decoupled feed) but still per-output CPU jobs (H-A alone, no descriptor/state engine)
            "F_feed_only_reuse": cycles(reuse, p, True, ncg, False, True, 0),
            # new engine with per-layer descriptors and HW requant, NO reuse (dense)
            "B6HW_engine_dense": cycles(dense, p, False, ncg, True, False, len(dense)),
            # new engine + firmware-managed rings (descriptors re-pointed by CPU every window)
            "B7_engine_swstate_reuse": cycles(reuse, p, False, ncg, True, True, len(reuse)),
            # Alt-1: engine + hardware state engine (ring/epoch/tag, autonomous per-hop sequencing)
            "ALT1_engine_hwstate_reuse": cycles(reuse, p, False, ncg, True, False, 1),
        }

    results = []
    keys = list(sweeps)
    for vals in itertools.product(*[sweeps[k] for k in keys]):
        p = dict(base)
        p.update({k: v for k, v in zip(keys, vals) if k != "new_feed_cyc_per_group"})  # incl. sw_ring_mgmt sweep
        ncg = dict(zip(keys, vals))["new_feed_cyc_per_group"]
        s = scen(p, ncg)
        results.append(dict(params=dict(zip(keys, vals)), cycles=s))
    p = dict(base)
    nominal = scen(p, 1.0)
    ratios = lambda s: {  # noqa: E731
        "ALT1_vs_B2": s["B2_v1_dense"] / s["ALT1_engine_hwstate_reuse"],
        "ALT1_vs_B7SW_v1": s["B7SW_v1_reuse"] / s["ALT1_engine_hwstate_reuse"],
        "ALT1_vs_feed_only": s["F_feed_only_reuse"] / s["ALT1_engine_hwstate_reuse"],
        "ALT1_vs_B6HW_dense": s["B6HW_engine_dense"] / s["ALT1_engine_hwstate_reuse"],
        "ALT1_vs_engine_swstate": s["B7_engine_swstate_reuse"] / s["ALT1_engine_hwstate_reuse"],
        "B7SW_v1_vs_B2": s["B2_v1_dense"] / s["B7SW_v1_reuse"],
    }
    allr = [ratios(r["cycles"]) for r in results]
    summary = {k: dict(nominal=ratios(nominal)[k], min=min(r[k] for r in allr), max=max(r[k] for r in allr))
               for k in allr[0]}
    out = dict(evidence_class="THEORETICAL (measured A0 interval; historical job overhead; swept assumptions)",
               model=os.path.basename(model_path), hop=hop, new_outputs_per_layer=outs,
               dots_dense=dense, dots_reuse=reuse, base_params=base, sweeps=sweeps, nominal_cycles=nominal,
               ratio_summary=summary, n_sweep_points=len(results))
    print(json.dumps({k: out[k] for k in ["nominal_cycles", "ratio_summary", "dots_reuse", "n_sweep_points"]}, indent=1))
    if len(sys.argv) > 3:
        json.dump(out, open(sys.argv[3], "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 128)
