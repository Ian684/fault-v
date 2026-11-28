"""Fault-V competition dashboard: live board evidence, never simulated PASS."""
import argparse, getpass, hashlib, json, os, posixpath, shlex, threading, time, uuid, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
STAGE='history/17_extension_c_streaming'
IMAGES=('fault_v_extension_c.bit','fault_v_extension_c.hwh')
EXPECTED='43204f4b0d0a'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(result, identity):
    if abs(float(result['clock_mhz'])-50)>0.01 or not (49.99<=float(result['clock_mhz'])<=50.01): raise ValueError('Clock mismatch')
    if result['image_sha256']!={k:identity[k] for k in IMAGES}: raise ValueError('Image mismatch')
    runs=result['runs']
    if len(runs)!=3: raise ValueError('Expected three runs')
    for i,r in enumerate(runs,1):
        if (r['run'],r['uart_hex'],r['uart_errors'],r['debug'],r['status'],r['halt_cause'])!=(i,EXPECTED,0,0x1205,1,9): raise ValueError('Run %d mismatch'%i)
    if result.get('physical_benchmark_run') is not False: raise ValueError('Unexpected benchmark claim')
    return result

def check_sources(stage):
    identity=json.loads((stage/'fpga_identity.json').read_text(encoding='utf-8'))
    for name,expected in {**identity['sources'],**{k:identity[k] for k in IMAGES}}.items():
        if sha(stage/name)!=expected: raise ValueError('Source/image SHA256 mismatch: '+name)
    return identity

class Demo:
    def __init__(self,root,host,user,password,sudo):
        self.root=root; self.stage=root/STAGE; self.host=host; self.user=user; self.password=password; self.sudo=sudo
        self.lock=threading.Lock(); self.state={'status':'idle','message':'尚未執行實板測試','result':None,'live_enabled':password is not None,'host':host}
    def snapshot(self):
        with self.lock: return dict(self.state)
    def set(self,**kw):
        with self.lock: self.state.update(kw)
    def start(self):
        with self.lock:
            if self.state['status']=='running': return False
            if self.password is None: return False
            self.state.update(status='running',message='核對 FPGA 映像與來源…',result=None)
        threading.Thread(target=self.run,daemon=True).start(); return True
    def run(self):
        evidence={'timestamp':datetime.now(timezone.utc).isoformat(),'host':self.host,'mode':'live','status':'failed'}
        try:
            import paramiko
            identity=check_sources(self.stage)
            self.set(message='連接已信任的 Z2 SSH 主機…')
            with paramiko.SSHClient() as client:
                client.load_host_keys(str(self.stage/'known_hosts')); client.set_missing_host_key_policy(paramiko.RejectPolicy())
                client.connect(self.host,username=self.user,password=self.password,timeout=8,banner_timeout=8,auth_timeout=8,look_for_keys=False,allow_agent=False)
                with client.open_sftp() as sftp:
                    sftp.get_channel().settimeout(30)
                    remote=posixpath.join(sftp.normalize('.'),'fault_v_demo_'+uuid.uuid4().hex)
                    sftp.mkdir(remote,mode=0o700)
                    self.set(message='上傳已驗證映像與原始板上接收程式…')
                    for name in (*IMAGES,'fpga_identity.json','receive_on_board.py'):
                        sftp.put(str(self.stage/name),posixpath.join(remote,name))
                self.set(message='載入 PL 並執行三輪自檢…')
                command='cd /tmp && sudo -S -p "" python3 '+shlex.quote(posixpath.join(remote,'receive_on_board.py'))
                stdin,out,err=client.exec_command(command,timeout=60)
                stdin.write(self.sudo+'\n'); stdin.flush(); stdin.channel.shutdown_write()
                ch=out.channel; stdout=bytearray(); stderr=bytearray(); deadline=time.monotonic()+60
                while True:
                    if ch.recv_ready(): stdout.extend(ch.recv(65536))
                    if ch.recv_stderr_ready(): stderr.extend(ch.recv_stderr(65536))
                    if len(stdout)+len(stderr)>1000000: raise RuntimeError('Excessive board output')
                    if ch.exit_status_ready() and not ch.recv_ready() and not ch.recv_stderr_ready(): break
                    if time.monotonic()>deadline: ch.close(); raise TimeoutError('Board command timeout')
                    time.sleep(.05)
                code=ch.recv_exit_status(); evidence.update(stdout=stdout.decode(errors='replace'),stderr=stderr.decode(errors='replace'),exit_code=code,remote_directory=remote)
                if code!=0 or 'ALL 3 EXTENSION C FPGA RUNS PASSED; 18 RECEIVED BYTES' not in evidence['stdout']: raise RuntimeError('Board acceptance failed; inspect evidence log')
                with client.open_sftp() as sftp:
                    sftp.get_channel().settimeout(15)
                    with sftp.open(posixpath.join(remote,'board_result.json')) as f: result=json.loads(f.read(65536))
                validate(result,identity)
            evidence.update(status='passed',result=result)
            self.save(evidence)
            self.set(status='passed',message='實板三輪驗證通過',result=result)
        except Exception as exc:
            evidence['error']=str(exc)
            try: self.save(evidence)
            except OSError: pass
            self.set(status='failed',message=str(exc),result=None)
    def save(self,evidence):
        folder=HERE/'evidence'; folder.mkdir(exist_ok=True)
        (folder/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]+'.json')).write_text(json.dumps(evidence,indent=2,ensure_ascii=False),encoding='utf-8')

def handler(demo,token,port):
    class Handler(BaseHTTPRequestHandler):
        def send(self,body,kind='application/json',status=200):
            if isinstance(body,dict): body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def valid(self): return self.headers.get('Host')==f'127.0.0.1:{port}'
        def do_GET(self):
            if not self.valid(): return self.send({},status=403)
            path=urlsplit(self.path).path
            if path=='/': return self.send((HERE/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',token).encode(),'text/html; charset=utf-8')
            if path=='/api/status': return self.send(demo.snapshot())
            if path=='/stream.png':
                p=demo.stage/'figures/Streaming_Performance.png'
                if p.is_file(): return self.send(p.read_bytes(),'image/png')
            if path=='/precision.png':
                p=demo.root/'history/16_extension_b_int8_apps/figures/DSP_Precision.png'
                if p.is_file(): return self.send(p.read_bytes(),'image/png')
            return self.send({},status=404)
        def do_POST(self):
            if not self.valid() or self.headers.get('X-Demo-Token')!=token or self.headers.get('Origin')!=f'http://127.0.0.1:{port}': return self.send({},status=403)
            if self.path!='/api/run': return self.send({},status=404)
            return self.send({'started':demo.start()})
    return Handler

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=HERE.parent.parent);p.add_argument('--host',default='192.168.2.99');p.add_argument('--user',default='xilinx');p.add_argument('--port',type=int,default=8765);p.add_argument('--live',action='store_true');p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    password=sudo=None
    if a.live:
        import paramiko
        check_sources(a.repo/STAGE)
        password=getpass.getpass('Z2 SSH password: '); sudo=getpass.getpass('Z2 sudo password (Enter = SSH password): ') or password
    d=Demo(a.repo,a.host,a.user,password,sudo);token=uuid.uuid4().hex
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(d,token,a.port));url=f'http://127.0.0.1:{a.port}/';print(url,flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
