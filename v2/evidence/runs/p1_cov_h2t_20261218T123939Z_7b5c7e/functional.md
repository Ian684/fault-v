121 images, 12767 events
group | hit/total | unhit
---|---|---
class | 17/18 | fence
operand | 42/60 | csr/max csr/min csr/one custom/max custom/min custom/minus1 custom/one custom/other jalr/max jalr/min jalr/minus1 jalr/one jalr/zero load/max load/min load/minus1 load/one load/zero
csr_read | 38/195 | 305 324 325 326 327 328 329 32a 32b 32c 32d 32e 32f 330 331 332 333 334 335 336 337 338 339 33a 33b 33c 33d 33e 3a2 3b2 3b3 3b4 3b5 3b6 3b7 3b8 3b9 3ba 3bb 3bc 3bd 3be 3bf b04 b05 b06 b07 b08 b09 b0a b0b b0c b0d b0e b0f b10 b11 b12 b13 b14 b15 b16 b17 b18 b19 b1a b1b b1c b1d b1e b1f b80 b82 b83 b84 b85 b86 b87 b88 b89 b8a b8b b8c b8d b8e b8f b90 b91 b92 b93 b94 b95 b96 b97 b98 b99 b9a b9b b9c b9d b9e c04 c05 c06 c07 c08 c09 c0a c0b c0c c0d c0e c0f c10 c11 c12 c13 c14 c15 c16 c17 c18 c19 c1a c1b c1c c1d c1e c1f c83 c84 c85 c86 c87 c88 c89 c8a c8b c8c c8d c8e c8f c90 c91 c92 c93 c94 c95 c96 c97 c98 c99 c9a c9b c9c c9d c9e
csr_write | 20/126 | 30a 310 31a 320 323 324 325 326 327 328 329 32a 32b 32c 32d 32e 32f 330 331 332 333 334 335 336 337 338 339 33a 33b 33c 33d 33e 33f 343 344 3a2 3b3 3b4 3b5 3b6 3b7 3b8 3b9 3ba 3bb 3bc 3bd 3be b03 b04 b05 b06 b07 b08 b09 b0a b0b b0c b0d b0e b0f b10 b11 b12 b13 b14 b15 b16 b17 b18 b19 b1a b1b b1c b1d b1e b1f b83 b84 b85 b86 b87 b88 b89 b8a b8b b8c b8d b8e b8f b90 b91 b92 b93 b94 b95 b96 b97 b98 b99 b9a b9b b9c b9d b9e b9f
trap | 10/10 | -
irq | 3/3 | -
claim | 7/8 | 8
nest | 1/1 | -
priv | 2/2 | -
custom | 12/12 | -
pmp | 17/24 | NA4/R/deny NA4/X/allow NA4/X/deny NAPOT/R/deny TOR/R/deny TOR/X/deny no-match/X/deny
hazard | 5/5 | -
command | 3/4 | INPUT
error | 1/5 | ALIGN ENGINE OVERWRITE STALE
engine_error | 0/3 | LENGTH OVERLAP RANGE
cpu_state | 21/22 | FENCE_COMMIT
seq_state | 6/13 | ABORTW CDRAIN CHK CINIT INCHK POS1 POS2
feed | 5/6 | abort
