"""G4 (E21/E23) analytic dataflow model for the frozen models, per hop of new input (THEORETICAL; RTL sim checks it).

Candidates (descriptor engine on the dual-port M2 feed, 1 A word + 1 B word per cycle):
  D0  current engine: raw int32 out, one descriptor per output channel (M = new positions, scalar bias). Every output
      goes back to the CPU for bias-free requant + ReLU + int8 store (RQNT8 path), then the next layer reads int8.
  D1  fused output stage: one descriptor per position (M = Cout, a_stride = G weight-row pitch, b_stride = 0), bias read
      from a table on port A (1 cycle per output), bias + RQNT8 + ReLU + 4-way int8 pack in the engine; the CPU never
      touches intermediate outputs. fc2 logits stay raw int32.
  D2  D1 + P=4 output-channel lanes: one input word (port B) broadcast to 4 lanes whose weight words come from an
      engine-local weight buffer with a 4-word read port; 16 MAC/cycle. Weights are resident (loaded once per model).

Per-hop work: layer l produces hop / S_l new positions (S_l = product of strides up to l; fractional = amortised).
Head: flat fc1 recomputed per window, GAP fc1 on the frame sum (sum done by CPU in D0/D1/D2 alike), fc2 per window.
CPU cost per CPU-visible output (D0 only): load acc + RQNT8 + ReLU + byte store + loop, CPU_PER_OUT cycles (measured
1.0 CPI 7.3 x ~8 instructions, plus the RQNT8 unit latency); per descriptor: CPU_PER_DESC cycles (9 MMIO stores + start
+ done poll). These two constants are assumptions and are printed; the conclusions are checked for sensitivity.
"""
import json
import math
import sys

CPU_PER_OUT = 70
CPU_PER_DESC = 90
PIPE = 4          # engine fill/drain per descriptor (issue -> push)
RQ_LAT = 4        # D1/D2 requant pipeline stages (latency only, fully pipelined)

# (path, hop): speech uses the frozen primary hop 256 (ADR-0011; G4 first draft wrongly used 128, corrected in G5),
# fault9 pilot 128 (as the 1.0 firmware measurements), Paderborn 128 (inside its frozen sweep 32..256)
MODELS = {
    "speech_flat_s1 (primary)": ("models/speech_pilot/kws10_c/model_flat_s1.json", 256),
    "speech_gap_s2": ("models/speech_pilot/kws10_c_qat/model_gap_s2.json", 256),
    "fault9_v1_gap_s2": ("models/cwru_pilot/fault9_v1/model_gap_s2.json", 128),
    "pu3_flat_s1": ("models/paderborn/pu3_r1/model_flat_s1.json", 128),
}
HOP = 128


def layers(m):
    out, S = [], 1
    for c in m["convs"]:
        S *= c["s"]
        out.append(dict(name=f"conv{len(out)+1}", pos=HOP / S, cout=c["cout"], G=math.ceil(c["k"] * c["cin"] / 4), rq=True))
    a = m["arch"]
    fan = m["fc1"]["fan_in"] if "fan_in" in m["fc1"] else len(m["fc1"]["weight"][0])
    win_per_hop = 1.0   # one decision per hop
    out.append(dict(name="fc1", pos=win_per_hop, cout=len(m["fc1"]["weight"]), G=math.ceil(fan / 4), rq=True))
    out.append(dict(name="fc2", pos=win_per_hop, cout=len(m["fc2"]["weight"]), G=math.ceil(len(m["fc2"]["weight"][0]) / 4), rq=False))
    return out


def cost(L, cand):
    eng = cpu = writes = desc = macs = 0.0
    for l in L:
        n_out = l["pos"] * l["cout"]
        macs += n_out * l["G"] * 4
        if cand == "D0":
            d = l["cout"]                       # one descriptor per channel, M = positions (>=1 per hop amortised)
            eng += n_out * l["G"] + d * PIPE
            writes += n_out
            cpu += d * CPU_PER_DESC + (n_out * CPU_PER_OUT if l["rq"] else 0)
        else:
            d = l["pos"]                        # one descriptor per position, M = Cout
            lanes = 4 if cand == "D2" else 1
            per_out = l["G"] / lanes + (1 / lanes)   # + bias-table read, shared by the lane group
            eng += n_out * per_out + d * (PIPE + RQ_LAT)
            writes += n_out / 4 if l["rq"] else n_out
            cpu += d * CPU_PER_DESC
        desc += d
    return dict(macs=macs, engine_cycles=eng, cpu_cycles=cpu, writes=writes, descriptors=desc,
                mac_per_engine_cycle=macs / eng)


def main():
    res = {}
    global HOP
    for name, (p, HOP) in MODELS.items():
        m = json.load(open(p))
        L = layers(m)
        res[name] = {c: cost(L, c) for c in ("D0", "D1", "D2")}
        print(f"\n{name}: layers " + ", ".join(f"{l['name']}(pos/hop={l['pos']:.3g}, Cout={l['cout']}, G={l['G']})" for l in L))
        for c, r in res[name].items():
            print(f"  {c}: MAC={r['macs']:.0f} engine={r['engine_cycles']:.0f} cyc ({r['mac_per_engine_cycle']:.2f} MAC/cyc) "
                  f"cpu={r['cpu_cycles']:.0f} cyc writes={r['writes']:.0f} desc={r['descriptors']:.1f}")
    print(f"\nassumptions: CPU_PER_OUT={CPU_PER_OUT} CPU_PER_DESC={CPU_PER_DESC} PIPE={PIPE} RQ_LAT={RQ_LAT} hops per model in MODELS")
    json.dump(dict(assumptions=dict(CPU_PER_OUT=CPU_PER_OUT, CPU_PER_DESC=CPU_PER_DESC, PIPE=PIPE, RQ_LAT=RQ_LAT, hops={k: v[1] for k, v in MODELS.items()}),
                   results=res), open(sys.argv[1] if len(sys.argv) > 1 else "g4_dataflow_model.json", "w"), indent=1)


if __name__ == "__main__":
    main()
