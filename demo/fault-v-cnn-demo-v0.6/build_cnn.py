"""Build and verify isolated ROM; use native Vivado tools in Linux or Windows."""
import argparse,hashlib,json,os,shutil,subprocess,sys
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
        sim=W/'cnn_sim';sim.mkdir(exist_ok=True);shutil.copy2(W/'programs/applications_demo.mem',sim/'applications_demo.mem');shutil.copy2(W/'verify/expected_uart.mem',sim/'expected_uart.mem')
        shutil.copy2(W/'verify/expected_cycles.mem',sim/'expected_cycles.mem')
        rtl=[W/'rtl/fault_v_pkg.sv']+sorted(x for x in (W/'rtl').glob('*.sv') if x.name!='fault_v_pkg.sv')
        call([tool('xvlog'),'--sv',*rtl,W/'board/fault_v_reset.sv',W/'board/fault_v_payload.sv',W/'verify/tb_cnn.sv'],sim)
        call([tool('xelab'),'tb_cnn','-s','tb_cnn','--debug','typical','--mt','off'],sim)
        call([tool('xsim'),'tb_cnn','-runall','-log','tb_cnn.log'],sim)
        log=(sim/'tb_cnn.log').read_text(errors='replace');rtl_ok='CNN BENCHMARK PASSED: 1224 UART BYTES / 8 SELECTIONS' in log and 'Fatal:' not in log
        if not rtl_ok:raise SystemExit('CNN RTL payload not accepted')
    call([viv,'-mode','batch','-source','build.tcl','-log','logs/final_build.log','-journal','logs/final_build.jou'],W)
    call([sys.executable,'record_fpga_identity.py'],W)
    manifest=json.loads((W/'cnn_manifest.json').read_text());identity=json.loads((W/'fpga_identity.json').read_text())
    if manifest['rom_sha256']!=identity['sources']['programs/applications_demo.mem']:raise SystemExit('ROM mismatch')
    (W/'build_identity.json').write_text(json.dumps(dict(manifest_sha256=sha(W/'cnn_manifest.json'),identity_sha256=sha(W/'fpga_identity.json'),rtl_payload_passed=rtl_ok),indent=2))
    print('CNN image prepared; physical board verification still required.')
if __name__=='__main__':main()
