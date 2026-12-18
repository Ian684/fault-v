"""Exercise an actual full-mode CERT RUN after the core4 context images."""
import unittest

from core import li, store
from core3 import addi, lw, SEQ_CMD, SEQ_ST
from core4 import config, job, program, values, SEQ, DM


def head_image():
    # Pair scheme. Equal FC2 rows give zero differences and no strict winner.
    # Write every table explicitly, including zero entries, via address/data MMIO.
    code = li(1, SEQ_CMD + 8)
    for table, rows, cols, value in [(0,90,16,0), (1,90,1,0), (2,16,32,0), (3,16,1,1)]:
        code += li(2, table << 14) + li(3, rows) + li(4, value)
        code += [('L', table), *li(5, cols), ('L', table+4),
                 store(), store(4, rs=4), addi(2,2,1), addi(5,5,-1), ('bne',5,0,table+4),
                 addi(2,2,128-cols), addi(3,3,-1), ('bne',3,0,table)]
    # DMEM words 0..511 W1, 512..527 B1, 528..567 W2, 568..577 B2.
    data = [0]*512 + [1]*16 + [0x01010101]*40 + [0]*10
    code += config(SEQ, [640, 32, 4])
    code += config(SEQ+0x100, [0xb03, 0x10020, 32 << 16 | 16, 0, 32, 512, 1, 600])
    code += config(SEQ+0x120, [2, 0, 4 << 16 | 10, 528, 4, 568, 1, 600 << 16 | 604])
    code += job(0) + job(0x100020) + job(0x200000)
    code += lw(SEQ_ST) + lw(SEQ_ST+4) + lw(SEQ_ST+12)
    for word in range(600,614):
        code += lw(DM+4*word)
    return program(code)[0], data


class Head(unittest.TestCase):
    def test_full_head(self):
        # Idle in epoch 1, two jobs, 16 steps, valid logits. h=1, sum(h)=16.
        self.assertEqual(values("head"), [0x10001, 2, 0x100041] + [0x01010101]*4 + [16]*10)
