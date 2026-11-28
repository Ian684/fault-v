import unittest, copy, tempfile
from pathlib import Path
from demo import validate, Demo, IMAGES
class TestDemo(unittest.TestCase):
 def setUp(self):
  self.identity={k:'hash'+k for k in IMAGES}
  self.good={'clock_mhz':50,'image_sha256':self.identity,'physical_benchmark_run':False,'runs':[dict(run=i,uart_hex='43204f4b0d0a',uart_errors=0,debug=0x1205,status=1,halt_cause=9) for i in range(1,4)]}
 def test_pass(self): self.assertEqual(validate(self.good,self.identity),self.good)
 def test_reject_bad(self):
  for key,value in [('uart_hex','00'),('uart_errors',1),('debug',0),('status',0),('halt_cause',0),('run',4)]:
   bad=copy.deepcopy(self.good);bad['runs'][1][key]=value
   with self.assertRaises(ValueError): validate(bad,self.identity)
 def test_reject_clock(self):
  for clock in [25,float('nan')]:
   bad=copy.deepcopy(self.good);bad['clock_mhz']=clock
   with self.assertRaises(ValueError): validate(bad,self.identity)
 def test_reject_short(self):
  bad=copy.deepcopy(self.good);bad['runs'].pop()
  with self.assertRaises(ValueError): validate(bad,self.identity)
 def test_reject_hash(self):
  bad=copy.deepcopy(self.good);bad['image_sha256'][IMAGES[0]]='wrong'
  with self.assertRaises(ValueError): validate(bad,self.identity)
 def test_reject_benchmark(self):
  bad=copy.deepcopy(self.good);bad['physical_benchmark_run']=True
  with self.assertRaises(ValueError): validate(bad,self.identity)
 def test_offline(self):
  d=Demo(Path('.'),'host','user',None,None);self.assertFalse(d.start());self.assertIsNone(d.snapshot()['result'])
 def test_busy(self):
  d=Demo(Path('.'),'host','user','password','password');d.set(status='running');self.assertFalse(d.start())
if __name__=='__main__': unittest.main()
