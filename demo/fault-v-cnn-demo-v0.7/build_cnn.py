"""Build and verify isolated ROM; use native Vivado tools in Linux or Windows."""
import argparse,hashlib,json,os,shutil,subprocess,sys,re
from pathlib import Path
HERE=Path(__file__).resolve().parent; W=HERE/'cnn_build'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def call(args,cwd): subprocess.run([str(a) for a in args],cwd=cwd,check=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--vivado',default='vivado');p.add_argument('--skip-rtl',action='store_true',help='Build only; not a competition acceptance');a=p.parse_args()
    if not (W/'cnn_manifest.json').is_file():raise SystemExit('Run prepare.py first')
    if (W/'build_identity.json').exists(): (W/'build_identity.json').unlink()
    viv=shutil.which(a.vivado) or str(Path(a.vivado).resolve());binpath=Path(viv).parent
    def tool(n): return binpath/(n+'.bat' if os.name=='nt' else n)
    rtl_ok=False
    if not a.skip_rtl:
        sim=W/'cnn_sim';sim.mkdir(exist_ok=True);shutil.copy2(W/'programs/stream_demo.mem',sim/'stream_demo.mem');shutil.copy2(W/'verify/expected_uart.mem',sim/'expected_uart.mem')
        shutil.copy2(W/'verify/expected_cycles.mem',sim/'expected_cycles.mem')
        files=sorted((W/'rtl').glob('*.sv'));pkgs=[x for x in files if re.search(r'\bpackage\s+\w+\s*;',x.read_text(encoding='utf-8'))];rtl=[W/'rtl/fault_v_pkg.sv']+[x for x in pkgs if x.name!='fault_v_pkg.sv']+[x for x in files if x not in pkgs]
        call([tool('xvlog'),'--sv',*rtl,W/'board/fault_v_reset.sv',W/'board/fault_v_payload.sv',W/'verify/tb_cnn.sv'],sim)
        call([tool('xelab'),'tb_cnn','-s','tb_cnn','--debug','typical','--mt','off'],sim)
        call([tool('xsim'),'tb_cnn','-runall','-log','tb_cnn.log'],sim)
        log=(sim/'tb_cnn.log').read_text(encoding='utf-8',errors='replace');rtl_ok='CNN BENCHMARK PASSED: 1836 UART BYTES / 12 SELECTIONS' in log and 'Fatal:' not in log
        if not rtl_ok:raise SystemExit('CNN RTL payload not accepted')
        rows=re.findall(r'CNN SELECTOR (\d+) PASS cycles=(\d+) dma=(\d+) acc=(\d+)',log)
        if [int(r[0]) for r in rows]!=list(range(12)):raise SystemExit('RTL cycle evidence incomplete')
        manifest=json.loads((W/'cnn_manifest.json').read_text(encoding='utf-8'))
        for index,cycles,dma,acc in map(lambda row:map(int,row),rows):
            mode=('rv32i','custom','stream')[index//4];case=manifest['cases'][index%4]
            if not 0<cycles<0x7ffff or (dma,acc)!=((1,4) if index>=8 else (0,0)):raise SystemExit('RTL activity invalid')
            if index<8 and cycles!=case['cycles_expected'][mode]:raise SystemExit('RTL formula mismatch')
            case['cycles_expected'][mode]=cycles
        (W/'cnn_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    call([sys.executable,'record_fpga_identity.py','--snapshot'],W)
    call([viv,'-mode','batch','-source','build.tcl','-log','logs/final_build.log','-journal','logs/final_build.jou'],W)
    call([sys.executable,'record_fpga_identity.py'],W)
    manifest=json.loads((W/'cnn_manifest.json').read_text(encoding='utf-8'));identity=json.loads((W/'fpga_identity.json').read_text(encoding='utf-8'))
    if manifest['rom_sha256']!=identity['sources']['programs/stream_demo.mem']:raise SystemExit('ROM mismatch')
    (W/'build_identity.json').write_text(json.dumps(dict(manifest_sha256=sha(W/'cnn_manifest.json'),identity_sha256=sha(W/'fpga_identity.json'),rtl_payload_passed=rtl_ok),indent=2))
    print('CNN image prepared; physical board verification still required.')
if __name__=='__main__':main()
