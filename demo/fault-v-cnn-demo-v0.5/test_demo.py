import struct,unittest,json,tempfile
from pathlib import Path
from protocol import decode_packet,compare
from demo import validate,IMAGES,Demo
class ProtocolTest(unittest.TestCase):
    def fixture(self,c=3):
        packet=b'FVC2'+bytes([c])+struct.pack('<24i24b4i4bI',*range(-12,12),*range(24),-100,200,0,500,-7,12,0,25,3)+b'END!'
        expected=dict(conv_raw=list(range(-12,12)),features=list(range(24)),dense_raw=[-100,200,0,500],logits=[-7,12,0,25],prediction=3)
        return packet,expected
    def test_decode(self):
        for c in range(4):
            p,e=self.fixture(c);self.assertEqual(decode_packet(p,c),e);self.assertEqual(compare(e,e),dict(matched=57,total=57,passed=True))
    def test_short(self):
        with self.assertRaises(ValueError):decode_packet(self.fixture()[0][:-1],3)
    def test_bad_header(self):
        with self.assertRaises(ValueError):decode_packet(b'BAD!'+self.fixture()[0][4:],3)
    def test_wrong_case(self):
        with self.assertRaises(ValueError):decode_packet(self.fixture()[0],2)
    def test_corruption(self):
        p,e=self.fixture();p=bytearray(p);p[101]^=1;self.assertEqual(compare(decode_packet(p,3),e)['matched'],56)
    def board(self):
        p,e=self.fixture();i={k:'hash'+k for k in IMAGES};r=dict(clock_mhz=50,case_id=3,runs=[dict(run=n,uart_errors=0,debug=0x1205,status=1,halt_cause=9,uart_hex=p.hex()) for n in (1,2,3)],image_sha256=i,physical_benchmark_run=False);return r,i,dict(cases=[dict(expected=e)]*4),3
    def test_board_valid(self):self.assertTrue(validate(*self.board())['passed'])
    def test_board_mismatch(self):
        r,i,m,c=self.board();p=bytearray.fromhex(r['runs'][1]['uart_hex']);p[101]^=1;r['runs'][1]['uart_hex']=p.hex();self.assertFalse(validate(r,i,m,c)['passed'])
    def test_board_debug(self):
        r,i,m,c=self.board();r['runs'][0]['debug']=0;self.assertRaises(ValueError,validate,r,i,m,c)
    def test_board_clock(self):
        r,i,m,c=self.board();r['clock_mhz']=25;self.assertRaises(ValueError,validate,r,i,m,c)
    def test_board_case(self):
        r,i,m,c=self.board();r['case_id']=2;self.assertRaises(ValueError,validate,r,i,m,c)
    def test_selection_clears_result(self):
        d=Demo(Path('.'),'localhost','test',None,None);d.state.update(status='passed',result={'passed':True});self.assertTrue(d.select(2));self.assertEqual(d.state['selected'],2);self.assertIsNone(d.state['result']);d.state['status']='running';self.assertFalse(d.select(1));self.assertEqual(d.state['selected'],2)
    def test_model_examples(self):
        m=json.loads(Path(__file__).with_name('model.json').read_text(encoding='utf-8'))
        def rq(x,s):return max(-128,min(127,((abs(x)+(1<<(s-1)))>>s)*(1 if x>=0 else -1)))
        for e in m['examples']:
            f=[max(0,rq(sum(a*b for a,b in zip(e['input'][n*2:n*2+6],w))+bias,4)) for n in range(8) for w,bias in zip(m['conv_weights'],m['conv_bias'])]
            l=[rq(sum(a*b for a,b in zip(f,w))+bias,6) for w,bias in zip(m['fc_weights'],m['fc_bias'])];self.assertEqual(max(range(4),key=lambda i:l[i]),e['id'])
if __name__=='__main__':unittest.main()
