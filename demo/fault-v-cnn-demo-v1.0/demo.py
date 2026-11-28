"""Fault-V competition dashboard: live board evidence, never simulated PASS."""
import argparse, getpass, hashlib, json, os, posixpath, shlex, threading, time, uuid, webbrowser, secrets, re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
from protocol import decode_packet, compare
IMAGES=('fault_v_extension_c.bit','fault_v_extension_c.hwh')

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(result, identity, manifest, case_id):
    result.pop('benchmark',None) # never retain an untrusted or stale benchmark
    if result.get('case_id')!=case_id: raise ValueError('Board case mismatch')
    expected=manifest['cases'][case_id]['expected']
    if not 49.99<=float(result['clock_mhz'])<=50.01: raise ValueError('Clock mismatch')
    if result['image_sha256']!={k:identity[k] for k in IMAGES}: raise ValueError('Image mismatch')
    if len(result['runs'])!=9 or result.get('physical_benchmark_run') is not True: raise ValueError('Invalid run metadata')
    by_mode={'rv32i':[],'custom':[],'stream':[]}
    for i,r in enumerate(result['runs'],1):
        variant=(i-1)%3; mode=('rv32i','custom','stream')[variant]
        if (r['run'],r['variant'],r['uart_errors'],r['debug']&0x1fff,r['status'],r['halt_cause'])!=(i,variant,0,0x1205,1,9): raise ValueError('Run metadata mismatch')
        cycles=r['debug']>>13
        if not 0<cycles<0x7ffff or r['cycles']!=cycles: raise ValueError('Invalid hardware cycle counter')
        if cycles!=manifest['cases'][case_id]['cycles_expected'][mode]: raise ValueError('Hardware cycle count differs from verified reference: '+mode)
        r['actual']=decode_packet(bytes.fromhex(r['uart_hex']),case_id,variant)
        r['comparison']=compare(r['actual'],expected)
        by_mode[mode].append(cycles)
    result['passed']=all(r['comparison']['passed'] for r in result['runs']) and all(len(set(c))==1 for c in by_mode.values())
    if result['passed']:
        a,b,c=(by_mode[k][0] for k in ('rv32i','custom','stream'))
        result['benchmark']=dict(rv32i_cycles=a,custom_cycles=b,speedup=a/b,rv32i_us=a/float(result['clock_mhz']),custom_us=b/float(result['clock_mhz']),stream_cycles=c,stream_us=c/float(result['clock_mhz']),stream_speedup=a/c,stream_vs_custom=b/c)
    return result

def check_sources(stage):
    identity=json.loads((stage/'fpga_identity.json').read_text(encoding='utf-8'))
    binding=json.loads((stage/'build_identity.json').read_text(encoding='utf-8'))
    if binding['rtl_payload_passed'] is not True: raise ValueError('RTL payload test must pass first')
    if sha(stage/'cnn_manifest.json')!=binding['manifest_sha256'] or sha(stage/'fpga_identity.json')!=binding['identity_sha256']: raise ValueError('Build binding mismatch')
    for name,expected in {**identity['sources'],**{k:identity[k] for k in IMAGES}}.items():
        if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('Unsafe identity path')
        if sha(stage/name)!=expected: raise ValueError('Source/image SHA256 mismatch: '+name)
    manifest=json.loads((stage/'cnn_manifest.json').read_text(encoding='utf-8'))
    if sha(stage/'programs/stream_demo.mem')!=manifest['rom_sha256']: raise ValueError('ROM mismatch')
    return identity,manifest

class Demo:
    def __init__(self,root,host,user,password,sudo):
        self.root=root; self.stage=HERE/'cnn_build'; self.host=host; self.user=user; self.password=password; self.sudo=sudo
        self.lock=threading.Lock(); self.last_blind_case=None; self.remote=None; self.cache_key=None; self.state={'status':'idle','message':'尚未執行實板測試','result':None,'live_enabled':password is not None,'host':host,'selected':0,'blind':False,'progress':0,'evidence_file':None,'manifest':json.loads((self.stage/'cnn_manifest.json').read_text(encoding='utf-8')) if (self.stage/'cnn_manifest.json').is_file() else None}
    def snapshot(self):
        with self.lock: return dict(self.state)
    def set(self,**kw):
        with self.lock: self.state.update(kw)
    def select(self,case_id):
        with self.lock:
            if self.state['status']=='running' or case_id not in range(4): return False
            self.state.update(selected=case_id,blind=False,status='idle',message='等待執行所選訊號',result=None,progress=0,evidence_file=None)
            return True
    def blind(self):
        with self.lock:
            if self.state['status']=='running' or not self.state['manifest']: return False
            enabled=not self.state['blind']
            case_id=None if enabled else self.state['selected']
            if not enabled and case_id is None: case_id=0
            self.state.update(selected=case_id,blind=enabled,status='idle',message='盲測已開啟 · 每次執行重新抽題' if enabled else '等待執行所選訊號',result=None,progress=0,evidence_file=None)
            return True
    def start(self):
        with self.lock:
            if self.state['status']=='running': return False
            if self.password is None or not self.state['manifest']: return False
            if self.state['blind']:
                pool=[i for i in range(4) if i!=self.last_blind_case]
                case_id=pool[secrets.randbelow(len(pool))]
                self.last_blind_case=case_id
            else:
                case_id=self.state['selected']
                if case_id not in range(4): return False
            self.state.update(selected=case_id,status='running',message='核對 FPGA 映像與來源…',result=None,progress=0,evidence_file=None)
        threading.Thread(target=self.run,args=(case_id,),daemon=True).start(); return True
    def run(self,case_id):
        request_id=uuid.uuid4().hex
        started=time.monotonic()
        stdout=bytearray(); stderr=bytearray()
        evidence={'request_id':request_id,'timestamp':datetime.now(timezone.utc).isoformat(),'host':self.host,'mode':'live','status':'failed','case_id':case_id}
        try:
            import paramiko
            identity,manifest=check_sources(self.stage)
            self.set(message='連接已信任的 Z2 SSH 主機…')
            with paramiko.SSHClient() as client:
                client.load_host_keys(str(self.stage/'known_hosts')); client.set_missing_host_key_policy(paramiko.RejectPolicy())
                client.connect(self.host,username=self.user,password=self.password,timeout=8,banner_timeout=8,auth_timeout=8,look_for_keys=False,allow_agent=False)
                cache_key=(sha(self.stage/'fpga_identity.json'),sha(HERE/'receive_cnn.py'))
                with client.open_sftp() as sftp:
                    sftp.get_channel().settimeout(30)
                    reuse=self.remote is not None and self.cache_key==cache_key
                    if reuse:
                        try:
                            for name in (*IMAGES,'fpga_identity.json','receive_cnn.py'):
                                local=HERE/name if name=='receive_cnn.py' else self.stage/name
                                if sftp.stat(posixpath.join(self.remote,name)).st_size!=local.stat().st_size: reuse=False
                            for name,digest in [('fpga_identity.json',cache_key[0]),('receive_cnn.py',cache_key[1])]:
                                with sftp.open(posixpath.join(self.remote,name)) as f:
                                    if hashlib.sha256(f.read()).hexdigest()!=digest: reuse=False
                        except OSError: reuse=False
                    if not reuse:
                        remote=posixpath.join(sftp.normalize('.'),'fault_v_demo_'+uuid.uuid4().hex)
                        sftp.mkdir(remote,mode=0o700)
                        self.set(message='首次上傳已驗證映像…')
                        for name in (*IMAGES,'fpga_identity.json'):
                            sftp.put(str(self.stage/name),posixpath.join(remote,name))
                        sftp.put(str(HERE/'receive_cnn.py'),posixpath.join(remote,'receive_cnn.py'))
                        self.remote=remote; self.cache_key=cache_key
                    remote=self.remote
                evidence.update(remote_directory=remote,reused_upload=reuse)
                self.set(message='載入 PL · 執行三種運算模式…')
                command='cd /tmp && sudo -S -p "" python3 '+shlex.quote(posixpath.join(remote,'receive_cnn.py'))+' '+str(case_id)+' '+request_id+' '+cache_key[0]
                stdin,out,err=client.exec_command(command,timeout=90)
                stdin.write(self.sudo+'\n'); stdin.flush(); stdin.channel.shutdown_write()
                ch=out.channel; deadline=time.monotonic()+90
                while True:
                    if ch.recv_ready():
                        stdout.extend(ch.recv(65536))
                        progress=captured_rounds(stdout)
                        self.set(progress=progress,message='已接收 {}/9 輪 UART 封包 · 待完整驗收'.format(progress))
                    if ch.recv_stderr_ready(): stderr.extend(ch.recv_stderr(65536))
                    if len(stdout)+len(stderr)>1000000: raise RuntimeError('Excessive board output')
                    if ch.exit_status_ready() and not ch.recv_ready() and not ch.recv_stderr_ready(): break
                    if time.monotonic()>deadline: ch.close(); raise TimeoutError('Board command timeout')
                    time.sleep(.05)
                code=ch.recv_exit_status(); evidence.update(stdout=stdout.decode(errors='replace'),stderr=stderr.decode(errors='replace'),exit_code=code,remote_directory=remote)
                if code!=0 or 'CNN UART CAPTURE COMPLETE' not in evidence['stdout']: raise RuntimeError('Board acceptance failed; inspect evidence log')
                with client.open_sftp() as sftp:
                    sftp.get_channel().settimeout(15)
                    with sftp.open(posixpath.join(remote,'board_result_'+request_id+'.json')) as f: result=json.loads(f.read(65536))
                if result.get('request_id')!=request_id: raise ValueError('Stale board result')
                self.set(message='核對 513 個數值與硬體週期…')
                validate(result,identity,manifest,case_id)
            status='passed' if result['passed'] else 'failed'
            evidence.update(status=status,result=result,elapsed_s=round(time.monotonic()-started,3))
            path=self.save(evidence)
            if status!='passed': self.remote=None; self.cache_key=None
            self.set(status=status,evidence_file=path.name,message='九輪 FPGA 推論一致 · 實板週期已核對' if result['passed'] else 'FPGA 輸出與參考值不符',result=result)
        except Exception as exc:
            self.remote=None; self.cache_key=None
            evidence.update(stdout=stdout.decode(errors='replace'),stderr=stderr.decode(errors='replace'),error=str(exc),elapsed_s=round(time.monotonic()-started,3))
            path=None
            try: path=self.save(evidence)
            except OSError: pass
            self.set(status='failed',message=str(exc),result=None,evidence_file=path.name if path else None)
    def save(self,evidence):
        folder=HERE/'evidence'; folder.mkdir(exist_ok=True)
        path=folder/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]+'.json')
        tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(evidence,indent=2,ensure_ascii=False),encoding='utf-8'); tmp.replace(path)
        return path

def captured_rounds(stdout):
    # Only complete board-emitted lines count; partial/duplicate/out-of-order lines do not.
    count=0
    for m in re.finditer(rb'^CAPTURED CNN run=(\d+) bytes=153\r?\n',bytes(stdout),re.M):
        if int(m.group(1))!=count+1 or count>=9: break
        count+=1
    return count

def stress(demo,rounds):
    if not demo.password: raise ValueError('Live mode required')
    records=[]
    for repeat in range(rounds):
        for case in range(4):
            demo.select(case)
            demo.set(status='running',progress=0,result=None)
            t=time.monotonic(); demo.run(case); s=demo.snapshot()
            records.append(dict(repeat=repeat+1,case=case,status=s['status'],file=s['evidence_file'],seconds=round(time.monotonic()-t,3)))
            print('Stress',records[-1],flush=True)
    result=dict(rounds=rounds,attempts=len(records),passed=sum(r['status']=='passed' for r in records),records=records)
    path=demo.save(dict(mode='stress_summary',**result)); print('Stress summary:',path,flush=True)
    return result['passed']==result['attempts']

def handler(demo,token,port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):
            if '/api/status' not in self.path: super().log_message(fmt,*args)
        def send(self,body,kind='application/json',status=200):
            if isinstance(body,dict): body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def valid(self): return self.headers.get('Host')==f'127.0.0.1:{port}'
        def do_GET(self):
            if not self.valid(): return self.send({},status=403)
            path=urlsplit(self.path).path
            if path=='/': return self.send((HERE/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',token).encode(),'text/html; charset=utf-8')
            if path=='/api/status': return self.send(demo.snapshot())
            return self.send({},status=404)
        def do_POST(self):
            if not self.valid() or self.headers.get('X-Demo-Token')!=token or self.headers.get('Origin')!=f'http://127.0.0.1:{port}': return self.send({},status=403)
            if self.path in ['/api/select/'+str(i) for i in range(4)]: return self.send({'selected':demo.select(int(self.path[-1]))})
            if self.path=='/api/blind': return self.send({'selected':demo.blind()})
            if self.path!='/api/run': return self.send({},status=404)
            return self.send({'started':demo.start()})
    return Handler

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=HERE.parent.parent);p.add_argument('--host',default='192.168.2.99');p.add_argument('--user',default='xilinx');p.add_argument('--port',type=int,default=8770);p.add_argument('--stress-rounds',type=int,default=0);p.add_argument('--live',action='store_true');p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    password=sudo=None
    if not 0<=a.stress_rounds<=10000 or (a.stress_rounds and not a.live):p.error('--stress-rounds 1..10000 requires --live')
    if a.live:
        import paramiko
        check_sources(HERE/'cnn_build')
        password=getpass.getpass('Z2 SSH password: '); sudo=getpass.getpass('Z2 sudo password (Enter = SSH password): ') or password
    d=Demo(a.repo,a.host,a.user,password,sudo)
    if a.stress_rounds: raise SystemExit(0 if stress(d,a.stress_rounds) else 1)
    token=uuid.uuid4().hex
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(d,token,a.port));url=f'http://127.0.0.1:{a.port}/';print(url,flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
