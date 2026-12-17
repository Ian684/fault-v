"""Offline H2T adapters. Reuse the original benches and scoreboards."""
import json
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


def arch(root):
    wsl(root, HERE / 'arch.sh', *sys.argv[2:])
    build(root, ACT / 'tb_act.sv')
    results = {}
    for d in sorted(root.glob('*/*/build.log')):
        d = d.parent
        name = d.relative_to(root).as_posix()
        if not (d / 'nm').exists():
            results[name] = 'BUILD_FAIL'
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
        if 'TIMEOUT' not in log and 'HALT 9 ' in log and len(sig) == hi-lo > 0:
            if not ref.exists():
                result = 'NO_REFERENCE'
            elif sig == ref.read_text().split():
                result = 'PASS'
        if name.startswith(('M/div', 'M/rem')) and 'HALT 1 ' in log:
            result = 'UNSUPPORTED'
        results[name] = result
        print(name, result, flush=True)
        (root / 'results.json').write_text(json.dumps(results, indent=2))
    if 'FAIL' in results.values():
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


def fw(root):
    sys.path.insert(0, str(FW))
    import run_fw
    model = V2 / 'models/cwru_pilot/fault9_v1/model_gap_s2.json'
    stream = STREAM.with_name('f9_tune_stream.npy')
    fwdir = V2 / 'runtime/fw'
    subprocess.run([sys.executable, '-B', fwdir/'gen_fw.py', model, stream, '3', '256',
                    root/'model_fw.h', root/'x_stream.c', root/'model_b1.h'], check=True)
    modes = []
    for src in ('fv2_fw', 'fv2_fw_b1'):
        for mode in ('MODE_STREAM', 'MODE_DENSE'):
            wsl(root, fwdir/'build.sh', mode, 'rv32i_zmmul', src+'.c')
            modes.append(src+'_'+mode)
    run_fw.compile_sim = lambda work: build(work, FW/'tb_fw.sv', V2/'rtl/perf/fv2_perf.sv')
    if 'verilator' in sys.argv:
        from unittest.mock import patch
        files = sources('h2t')[:-1]+[V2/'rtl/perf/fv2_perf.sv', FW/'tb_fw.sv']
        # Ubuntu's Verilator cannot parse default input values. Connect
        # those exact constants explicitly in the simulation copies.
        for i, file in enumerate(files):
            if file.name in ('fv2_soc.sv','tb_fw.sv'):
                files[i] = root/file.name
                files[i].write_text(file.read_text().replace("sin_valid = 1'b0,", "sin_valid,")
                                    .replace("sin_data = 32'd0,", "sin_data,")
                                    .replace("repeat (maxcyc) @(posedge clk);", "wait (cycle >= maxcyc);")
                                    .replace('.gpio_in(2', ".sin_valid(1'b0), .sin_data(32'd0), .gpio_in(2"))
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
    else:
        run_fw.main(root, model, stream, modes)
    for mode in modes:
        assert json.loads((root/f'result_{mode}.json').read_text())['verdict']=='PASS'


if __name__ == '__main__':
    mode = sys.argv[1]
    {'arch': arch, 'isa': isa, 'fw': fw}[mode](receipt(mode))

