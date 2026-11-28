import unittest,tempfile,hashlib,json,io,sys,shlex,types
from pathlib import Path
from unittest.mock import patch
from demo import Demo, validate, captured_rounds, check_sources, IMAGES, sha, stress
import prepare
import build_cnn
import test_demo

# Synthetic fixtures only; never deployed or written into delivered cnn_build.
def stage_at(path):
    p=Path(path);p.mkdir();(p/'programs').mkdir();(p/'programs/stream_demo.mem').write_bytes(b'fixture rom')
    for n in IMAGES: (p/n).write_bytes(('fixture '+n).encode())
    (p/'known_hosts').write_text('fixture only')
    _,_,m,_=test_demo.ProtocolTest().board()
    for c in m['cases']:c.update(input=[0]*20)
    m['rom_sha256']=sha(p/'programs/stream_demo.mem')
    (p/'cnn_manifest.json').write_text(json.dumps(m));i={k:sha(p/k) for k in IMAGES};i['sources']={'programs/stream_demo.mem':m['rom_sha256']}
    (p/'fpga_identity.json').write_text(json.dumps(i));(p/'build_identity.json').write_text(json.dumps(dict(manifest_sha256=sha(p/'cnn_manifest.json'),identity_sha256=sha(p/'fpga_identity.json'),rtl_payload_passed=True)))
    return p

class FakeSSH:
    def __init__(self, stage):self.files={};self.uploads=0;self.stage=stage;self.stale=False;self.corrupt=False;self.commands=0
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def load_host_keys(self,*a):pass
    def set_missing_host_key_policy(self,*a):pass
    def connect(self,*a,**k):pass
    def open_sftp(self):return self
    def get_channel(self):return self
    def settimeout(self,*a):pass
    def normalize(self,*a):return '/home/xilinx'
    def mkdir(self,*a,**k):pass
    def put(self,local,remote):self.uploads+=1;self.files[remote]=Path(local).read_bytes()
    def stat(self,path):
        if path not in self.files:raise FileNotFoundError(path)
        return types.SimpleNamespace(st_size=len(self.files[path]))
    def open(self,path):return io.BytesIO(self.files[path])
    def exec_command(self,command,**kwargs):
        self.commands+=1;args=shlex.split(command);case=int(args[-3]);rid=args[-2];remote=str(Path(args[-4]).parent)
        r,_,_,_=test_demo.ProtocolTest().board();i,m=check_sources(self.stage);r['image_sha256']={k:i[k] for k in IMAGES};r['case_id']=case;r['request_id']='old' if self.stale else rid
        for j,run in enumerate(r['runs']):run['uart_hex']=test_demo.ProtocolTest().fixture(case,j%3)[0].hex()
        if self.corrupt:r['runs'][0]['uart_hex']='00'
        self.files[remote+'/board_result_'+rid+'.json']=json.dumps(r).encode()
        self.data=(''.join('CAPTURED CNN run={} bytes=153\n'.format(j) for j in range(1,10))+'CNN UART CAPTURE COMPLETE\n').encode()
        return self,self,self
    @property
    def channel(self):return self
    def write(self,*a):pass
    def flush(self):pass
    def shutdown_write(self):pass
    def recv_ready(self):return bool(self.data)
    def recv(self,*a):d=self.data;self.data=b'';return d
    def recv_stderr_ready(self):return False
    def exit_status_ready(self):return not self.data
    def recv_exit_status(self):return 0

class FinalTests(unittest.TestCase):
    def test_progress_complete_lines_only(self):
        self.assertEqual(captured_rounds(b'CAPTURED CNN run=1 bytes=153\nCAPTURED CNN run=2 bytes=153'),1)
        self.assertEqual(captured_rounds(b'CAPTURED CNN run=1 bytes=153\r\nCAPTURED CNN run=2 bytes=153\r\n'),2)
        self.assertEqual(captured_rounds(b'CAPTURED CNN run=2 bytes=153\n'),0)
    def test_blind_reset_and_lock(self):
        d=Demo(Path('.'),'host','user',None,None);d.state.update(manifest={'cases':[{}]*4},status='passed',result={'passed':True})
        with patch('demo.secrets.randbelow') as rng:
            self.assertTrue(d.blind());rng.assert_not_called()
        self.assertIsNone(d.state['selected']);self.assertTrue(d.state['blind']);self.assertIsNone(d.state['result']);d.set(status='running');self.assertFalse(d.blind());self.assertFalse(d.select(1))
    def test_blind_draw_on_each_start_without_adjacent_repeat(self):
        d=Demo(Path('.'),'host','user','test','test');d.state.update(manifest={'cases':[{}]*4});d.blind()
        cases=[]
        with patch('demo.threading.Thread') as thread, patch('demo.secrets.randbelow',return_value=0) as rng:
            for _ in range(8):
                self.assertTrue(d.start());cases.append(d.state['selected'])
                self.assertEqual(thread.call_args.kwargs['args'],(cases[-1],))
                self.assertIsNone(d.state['result']);self.assertTrue(d.state['blind']);self.assertFalse(d.start());d.set(status='passed',result={'passed':True})
            self.assertEqual(rng.call_count,8)
        self.assertTrue(all(a!=b for a,b in zip(cases,cases[1:])))
    def test_blind_toggle_and_manual_selection(self):
        d=Demo(Path('.'),'host','user','test','test');d.state.update(manifest={'cases':[{}]*4});d.blind();self.assertTrue(d.blind());self.assertFalse(d.state['blind']);self.assertEqual(d.state['selected'],0)
        d.blind();self.assertTrue(d.select(3));self.assertFalse(d.state['blind'])
        with patch('demo.threading.Thread') as thread,patch('demo.secrets.randbelow') as rng:
            self.assertTrue(d.start());rng.assert_not_called();self.assertEqual(thread.call_args.kwargs['args'],(3,))
    def test_blind_failed_run_next_draw(self):
        d=Demo(Path('.'),'host','user','test','test');d.state.update(manifest={'cases':[{}]*4});d.blind()
        with patch('demo.threading.Thread'),patch('demo.secrets.randbelow',return_value=0):
            self.assertTrue(d.start());first=d.state['selected'];d.set(status='failed');self.assertTrue(d.start());self.assertNotEqual(first,d.state['selected'])
    def test_prepare_refuses_existing_stage(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'cnn_build';p.mkdir();sentinel=p/'keep.txt';sentinel.write_text('preserve')
            with patch.object(prepare,'WORK',p), patch.object(sys,'argv',['prepare.py','--repo',t]):
                with self.assertRaisesRegex(SystemExit,'cnn_build exists'):prepare.main()
            self.assertEqual(sentinel.read_text(),'preserve')
    def test_check_sources_reject_changed_image(self):
        with tempfile.TemporaryDirectory() as t:
            p=stage_at(Path(t)/'source');check_sources(p);(p/IMAGES[0]).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'SHA256 mismatch'):check_sources(p)
    def test_prepare_rejects_missing_repo_before_writing(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'cnn_build'
            with patch.object(prepare,'WORK',p),patch.object(sys,'argv',['prepare.py','--repo',t]):
                with self.assertRaisesRegex(SystemExit,'Original repository source missing'):prepare.main()
            self.assertFalse(p.exists())
    def test_build_rejects_skip_rtl(self):
        with patch.object(sys,'argv',['build_cnn.py','--skip-rtl']),patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as e:build_cnn.main()
            self.assertEqual(e.exception.code,2)
    def test_no_stale_benchmark(self):
        r,i,m,c=test_demo.ProtocolTest().board();r['benchmark']={'speedup':999};p=bytearray.fromhex(r['runs'][0]['uart_hex']);p[101]^=1;r['runs'][0]['uart_hex']=p.hex();self.assertFalse(validate(r,i,m,c)['passed']);self.assertNotIn('benchmark',r)
    def test_fake_ssh_reuse_and_stale_rejection(self):
        with tempfile.TemporaryDirectory() as t:
            p=stage_at(Path(t)/'source');f=FakeSSH(p);d=Demo(Path('.'),'host','user','test','test');d.stage=p;d.save=lambda e: Path('test.json')
            fake=types.SimpleNamespace(SSHClient=lambda:f,RejectPolicy=lambda:None)
            with patch.dict(sys.modules,{'paramiko':fake}):
                d.run(0);self.assertEqual(d.state['status'],'passed');self.assertEqual(f.uploads,4);self.assertEqual(d.state['progress'],9)
                d.run(1);self.assertEqual(d.state['status'],'passed');self.assertEqual(f.uploads,4)
                f.stale=True;d.run(2);self.assertEqual(d.state['status'],'failed');self.assertIsNone(d.state['result']);self.assertIsNone(d.remote)
                f.stale=False;d.run(3);self.assertEqual(d.state['status'],'passed');self.assertEqual(f.uploads,8)
    def test_fake_ssh_modified_cached_receiver(self):
        with tempfile.TemporaryDirectory() as t:
            p=stage_at(Path(t)/'source');f=FakeSSH(p);d=Demo(Path('.'),'host','user','test','test');d.stage=p;d.save=lambda e:Path('test.json')
            with patch.dict(sys.modules,{'paramiko':types.SimpleNamespace(SSHClient=lambda:f,RejectPolicy=lambda:None)}):
                d.run(0);k=d.remote+'/receive_cnn.py';f.files[k]=b'x'*len(f.files[k]);d.run(1);self.assertEqual(f.uploads,8);self.assertEqual(d.state['status'],'passed')
    def test_stress_all_cases(self):
        d=Demo(Path('.'),'host','user','test','test');d.save=lambda e:Path('test.json');calls=[]
        def run(c):calls.append(c);d.set(status='failed' if c==1 else 'passed',evidence_file='fixture.json')
        d.run=run
        self.assertFalse(stress(d,2));self.assertEqual(calls,[0,1,2,3]*2)
if __name__=='__main__':unittest.main()
