"""Offline H2T adapters. Reuse the original benches and scoreboards."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from run import HERE, V2, STREAM, receipt, run_soc, sources

ISA = HERE.parent / 'isa'
FW = HERE.parent / 'fw_v1'
ACT = HERE.parent / 'p1/archtest'


def viv(work, tool, *args):
    with (work / (tool + '.txt')).open('w') as log:
        subprocess.run([Path(run_soc.VIV) / (tool + '.bat'), *args], cwd=work,
                       stdout=log, stderr=subprocess.STDOUT, check=True)


def build(work, bench, *extra):
    work = Path(work)
    work.mkdir(exist_ok=True)
    viv(work, 'xvlog', '--sv', *sources('h2t')[:-1], *extra, bench)
    viv(work, 'xelab', bench.stem, '-s', bench.stem, '--debug', 'off')


def wsl(root, script, *args):
    with (root / 'build.txt').open('a') as log:
        subprocess.run(['wsl', '-d', 'Ubuntu-D', '--', 'bash', run_soc.wslpath(script),
                        run_soc.wslpath(root), *args], stdout=log, stderr=subprocess.STDOUT, check=True)


def check_privilege(name, nm, image, traps):
    """Structural checks only. Keep NO_REFERENCE distinct from PASS."""
    end = int(re.search(r'^(\w+) . rvtest_code_end$',nm,re.M)[1],16)
    if not traps or traps[-1] != (11,end+4,0):  # suite cleanup ECALL
        return False
    cause = {'ebreak':3,'ecall':11}.get(name,4 if 'misalign-l' in name
                                        else 6 if 'misalign-s' in name else 0)
    expected = [cause] * (3 if name in ('misalign-lw-01','misalign-sw-01') else 1)
    if name == 'misalign-jal-01':
        # Two misaligned JAL targets, then a JALR. Falling through the
        # halfword padding encounters five illegal words on IALIGN=32.
        expected = [0,0,2,2,0,2,2,2]
    if [c for c,_,_ in traps[:-1]] != expected:
        return False
    for c,pc,tval in traps:
        insn = int.from_bytes(image[pc:pc+4],'little')
        if pc%4 or pc>=len(image):
            return False
        if c==0 and (tval%4!=2 or insn&127 not in (0x63,0x67,0x6f)):
            return False
        if c==2 and (insn&3==3 or tval!=insn):
            return False
        if c==3 and (insn!=0x100073 or tval!=pc):
            return False
        if c==11 and (insn!=0x73 or tval!=0):
            return False
        if c in (4,6) and (insn&127 != (3 if c==4 else 0x23) or not tval%(1<<((insn>>12)&3))):
            return False
    return True


def arch(root):
    wsl(root, HERE / 'arch.sh', *sys.argv[2:])
    bench = root / 'tb_act.sv'
    bench.write_text((ACT/'tb_act.sv').read_text().replace('endmodule', '''
    always @(posedge clk) if (!rst && dut.u_cpu.trap)
        $display("TRAP %h %h %h",dut.u_cpu.cause,dut.u_cpu.event_pc,dut.u_cpu.tval);
endmodule'''))
    build(root, bench)
    results = {}
    for d in sorted(root.glob('*/*/build.log')):
        d = d.parent
        name = d.relative_to(root).as_posix()
        if not (d / 'nm').exists():
            results[name] = 'BUILD_FAIL'
            (root / 'results.json').write_text(json.dumps(results, indent=2))
            continue
        sizes = []
        for mem in ('imem', 'dmem'):
            data = (d / (mem + '.bin')).read_bytes()
            words = [int.from_bytes(data[i:i+4], 'little') for i in range(0, len(data), 4)]
            (root / (mem + '.hex')).write_text(''.join(f'{x:08x}\n' for x in words))
            sizes.append(len(words))
        nm = (d / 'nm').read_text()
        lo, hi = [(int(re.search(r'(\w+) . ' + sym + '_signature$', nm, re.M)[1], 16) - 0x10000000)//4
                  for sym in ('begin', 'end')]
        (root / 'act_args.txt').write_text(f'imem.hex {sizes[0]} dmem.hex {sizes[1]} {lo} {hi}\n')
        viv(root, 'xsim', 'tb_act', '-runall', '-log', d / 'dut.log')
        log = (d / 'dut.log').read_text()
        sig = re.findall(r'^S (\w+)', log, re.M)
        ref = d / 'spike.sig'
        result = 'FAIL'
        traps = [tuple(int(x,16) for x in row) for row in re.findall(r'^TRAP (\w+) (\w+) (\w+)',log,re.M)]
        valid = not traps
        if name.startswith('privilege/'):
            valid = check_privilege(d.name,nm,(d/'imem.bin').read_bytes(),traps)
        if valid and 'TIMEOUT' not in log and 'HALT 9 ' in log and len(sig) == hi-lo > 0:
            if not ref.exists():
                result = 'NO_REFERENCE'
            elif sig == ref.read_text().split():
                result = 'PASS'
        if (name.startswith(('M/div', 'M/rem')) and 'HALT 1 ' in log and len(traps)==1
                and traps[0][0]==2 and traps[0][2]&0xfe00407f==0x02004033):
            result = 'UNSUPPORTED'
        results[name] = result
        print(name, result, flush=True)
        (root / 'results.json').write_text(json.dumps(results, indent=2))
    if not results or any(v!='PASS' for v in results.values()):
        raise SystemExit(1)


def isa(root):
    sys.path.insert(0, str(ISA))
    import isa_diff
    import directed
    isa_diff.HERE = directed.HERE = str(root)
    isa_diff.compile_rtl = directed.compile_rtl = lambda rtl, work: build(work, ISA/'tb_trace.sv')
    rtl = str(V2 / 'rtl/h2t')
    directed.main(rtl)
    isa_diff.main(rtl, 30, 2, True)
    for result in (root/'work_directed/directed_result.json',root/'work_h2t/isa_diff_result.json'):
        if json.loads(result.read_text())['verdict']!='PASS':
            raise SystemExit(1)


def fw(root):
    sys.path.insert(0, str(FW))
    import run_fw
    g1 = sys.argv[3:] in (['g1_flat'], ['g1_gap'])
    variant = 'flat' if 'g1_flat' in sys.argv else 'gap'
    model = V2 / f'models/cwru_pilot/fault9_v1/model_{variant}_s2.json'
    stream = STREAM.with_name('f9_tune_stream.npy')
    fwdir = V2 / 'runtime/fw'
    windows, hop = ('16','128') if g1 else ('3','256')
    subprocess.run([sys.executable, '-B', fwdir/'gen_fw.py', model, stream, windows, hop,
                    root/'model_fw.h', root/'x_stream.c', root/'model_b1.h'], check=True)
    modes = []
    for src in ('fv2_fw', 'fv2_fw_b1'):
        if g1 and src!='fv2_fw_b1':
            continue
        for mode in ('MODE_STREAM', 'MODE_DENSE'):
            wsl(root, fwdir/'build.sh', mode, 'rv32i_zmmul', src+'.c')
            modes.append(src+'_'+mode)
    run_fw.compile_sim = lambda work: build(work, FW/'tb_fw.sv', V2/'rtl/perf/fv2_perf.sv')
    if 'verilator' in sys.argv:
        if not g1 and sys.argv[3:]:
            if not set(sys.argv[3:]).issubset(modes):
                raise ValueError("unknown firmware mode")
            modes = sys.argv[3:]
        # Three full dense windows take over 100M clocks in the scalar build.
        os.environ.setdefault('FAULTV2_MAXCYC','130000000')
        from unittest.mock import patch
        files = sources('h2t')[:-1]+[V2/'rtl/perf/fv2_perf.sv', FW/'tb_fw.sv']
        # Ubuntu's Verilator cannot parse default input values. Connect
        # those exact constants explicitly in the simulation copies.
        for i, file in enumerate(files):
            if file.name in ('fv2_soc.sv','tb_fw.sv'):
                files[i] = root/file.name
                files[i].write_text(file.read_text().replace("sin_valid = 1'b0,", "sin_valid,")
                                    .replace("sin_data = 32'd0,", "sin_data,")
                                    .replace("uart_rx = 1'b1,", "uart_rx,")
                                    .replace("repeat (maxcyc) @(posedge clk);", "wait (cycle >= maxcyc);")
                                    .replace('.gpio_in(2', ".sin_valid(1'b0), .sin_data(32'd0), .uart_rx(1'b1), .gpio_in(2"))
        wsl(root, HERE/'firmware.sh', *map(run_soc.wslpath, files))
        real_run = subprocess.run

        def simulate(args, **kwargs):
            if str(args[0]).endswith('xsim.bat'):
                with open(args[-1], 'w') as out:
                    return real_run(['wsl','-d','Ubuntu-D','--','../tb_fw'], cwd=kwargs['cwd'],
                                    stdout=out, stderr=subprocess.STDOUT, check=True)
            return real_run(args, **kwargs)

        run_fw.compile_sim = lambda work: Path(work).mkdir()
        with patch.object(subprocess, 'run', simulate):
            run_fw.main(root, model, stream, modes)
        for mode in modes:
            path = root/f'result_{mode}.json'
            record = json.loads(path.read_text())
            record['evidence_class'] = 'SIM (H2T SoC RTL, Verilator)'
            path.write_text(json.dumps(record,indent=1))
    else:
        run_fw.main(root, model, stream, modes)
    for mode in modes:
        assert json.loads((root/f'result_{mode}.json').read_text())['verdict']=='PASS'


if __name__ == '__main__':
    mode = sys.argv[1]
    {'arch': arch, 'isa': isa, 'fw': fw}[mode](receipt(mode))
