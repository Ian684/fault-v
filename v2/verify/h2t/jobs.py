"""Measure per-command busy cycles on the six G10 models with G7's scoreboard."""
import json
import re
import sys

from run import V2, STREAM, PARAMS, receipt, run_soc, sources

registry = V2 / 'benchmarks/g10/registry.json'
models = json.loads(registry.read_text())['models']
if sys.argv[1:]:
    models = {name: models[name] for name in sys.argv[1:]}
streams = {'kws10': (STREAM, 256), 'pu3': (STREAM.with_name('pu_tune_stream_flat.npy'), 32),
           'f9': (STREAM.with_name('f9_tune_stream.npy'), 128)}
root = receipt('jobs', [registry, *(V2/p for p in models.values()), *(p for p, _ in streams.values())])
bench = root/'tb_soc.sv'
files = sources('h2t')
bench.write_text(files[-1].read_text().replace('endmodule', """
    int duration = 0;
    always @(posedge clk) begin
        if (seq_busy) duration++;
        else if (duration!=0) begin
            $display("JOB %0d", duration);
            duration=0;
        end
    end
endmodule"""))
run_soc.rtl_files = lambda *args: list(map(str, files[:-1]+[bench]))
run_soc.HERE = str(root)
summary = {}
for name, path in models.items():
    stream, hop = streams[name.split('_')[0]]
    sys.argv = ['run_soc.py', name, str(V2/path), str(hop), str(stream), '12', PARAMS]
    run_soc.main()
    work = root/('work_'+name)
    result = json.loads((work/'result.json').read_text())
    counts = list(map(int,re.findall(r'^JOB (\d+)', (work/'soc.log').read_text(), re.M)))
    assert result['verdict']=='PASS' and sum(counts)==result['end']['seq_busy']
    summary[name] = dict(hop=hop, jobs=len(counts), max_cycles=max(counts), total=sum(counts))
    (root/'jobs.json').write_text(json.dumps(summary,indent=2))
