# The 1.0 CNN on the 2.0 SoC

Spec section 11 asks for the cycles of the original CNN on the old and the new design, with the same work and the same values.
The 2.0 benchmarks (G10) use other models, so this was still missing. Evidence class: **SIM** (RTL). Not a G10 result and not
part of any registered verdict.

| Demo case | 1.0 RV32I | 1.0 custom instructions | 1.0 stream accelerator (best) | 2.0 | Fewer cycles than the best 1.0 mode |
|---|---:|---:|---:|---:|---:|
| 0 | 58,791 | 11,541 | 11,304 | 852 | 92.5 % (13.3×) |
| 1 | 58,995 | 11,577 | 11,340 | 858 | 92.4 % (13.2×) |
| 2 | 58,893 | 11,559 | 11,322 | 858 | 92.4 % (13.2×) |
| 3 | 58,971 | 11,577 | 11,340 | 858 | 92.4 % (13.2×) |

- All 1,004 windows (the 4 demo cases and the 1,000 held-out windows of the 1.0 training script) give the same logits and class
  as the 1.0 arithmetic. Accuracy is 948/1000, as in 1.0.
- Over the 1,004 windows an inference takes 852 to 864 cycles, median 858.
- The spec's targets for this row are 30 % and, as a challenge, 50 % fewer cycles. Both are met.

## What is counted

- **1.0:** the unchanged demo program, RTL and bench (`demo/fault-v-cnn-demo-v1.0`). Its counter runs from the first fetch of the
  inference code to the first fetch after it. Input and output are in data memory. The cycles equal the ones recorded in 1.0.
- **2.0:** the unchanged compiler, firmware and SoC, with the settings of the benchmark's B10. The count runs from the stamp after
  the five input words are in data memory to the class word (L2, as in G10).
- The 1.0 modes set up their engines inside every inference. The 2.0 engine is set up once after reset: reset, set-up and the
  first input take 2,676 cycles. Even if all of that were counted for every inference, 2.0 would need 3,528 cycles, 68.8 % fewer.
- With reading the input from the sensor FIFO and writing the results, a new window can start every 1,289 cycles.

## How the model was moved

The 2.0 compiler does not accept the 1.0 shape (6 taps, stride 2, 3 filters, one dense layer). `port_cnn10.py` writes the same
integers in a shape it accepts: 8 taps with stride 4 and 8 filters, which compute an even and an odd position together, and a
two-layer head that splits each logit into a positive and a negative part. This costs more multiplications (672 instead of 240
per window), and the cycles above include them. The split could differ from 1.0 only for a logit of −128; none of the 1,004 windows has one.

Run: `python -B v2/benchmarks/cnn10/run_cnn10.py`. Evidence: `evidence/runs/cnn10_20261222T182744Z_9752c4/`.
