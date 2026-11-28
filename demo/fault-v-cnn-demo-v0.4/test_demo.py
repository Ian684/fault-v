import struct,unittest
from protocol import decode_packet,compare
from demo import validate,IMAGES
class ProtocolTest(unittest.TestCase):
    def fixture(self):
        packet=b'FVC1'+struct.pack('<24i24b4i4bI',*range(-12,12),*range(24),-100,200,0,500,-7,12,0,25,3)+b'END!'
        expected=dict(conv_raw=list(range(-12,12)),features=list(range(24)),dense_raw=[-100,200,0,500],logits=[-7,12,0,25],prediction=3)
        return packet,expected
    def test_decode(self):
        p,e=self.fixture();self.assertEqual(decode_packet(p),e);self.assertEqual(compare(e,e),dict(matched=57,total=57,passed=True))
    def test_short(self):
        with self.assertRaises(ValueError):decode_packet(self.fixture()[0][:-1])
    def test_bad_header(self):
        with self.assertRaises(ValueError):decode_packet(b'BAD!'+self.fixture()[0][4:])
    def test_corruption(self):
        p,e=self.fixture();p=bytearray(p);p[100]^=1;self.assertEqual(compare(decode_packet(p),e)['matched'],56)
    def board(self):
        p,e=self.fixture();i={k:'hash'+k for k in IMAGES};r=dict(clock_mhz=50,runs=[dict(run=n,uart_errors=0,debug=0x1205,status=1,halt_cause=9,uart_hex=p.hex()) for n in (1,2,3)],image_sha256=i,physical_benchmark_run=False);return r,i,dict(expected=e)
    def test_board_valid(self):self.assertTrue(validate(*self.board())['passed'])
    def test_board_mismatch(self):
        r,i,m=self.board();r['runs'][1]['uart_hex']=r['runs'][1]['uart_hex'][:200]+'ff'+r['runs'][1]['uart_hex'][202:];self.assertFalse(validate(r,i,m)['passed'])
    def test_board_debug(self):
        r,i,m=self.board();r['runs'][0]['debug']=0;self.assertRaises(ValueError,validate,r,i,m)
    def test_board_clock(self):
        r,i,m=self.board();r['clock_mhz']=25;self.assertRaises(ValueError,validate,r,i,m)
if __name__=='__main__':unittest.main()
