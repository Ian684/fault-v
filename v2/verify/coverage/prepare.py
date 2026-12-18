"""Prepare the WSL run with the same generator imports as h2t/core.py."""
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h2t"))
import core, core2, core3, core4, core5, isa_diff
from cert_head import head_image
from run import receipt, sources, run_soc

inputs = [core5.ORACLE, *HERE.glob("*.py"), *HERE.glob("*.sh"), HERE/"monitor.svh",
          HERE.parents[1]/"reference/iss_rv32.py"]
root = receipt("h2t", inputs + [HERE.parent/"isa"/p for p in ("isa_diff.py","directed.py")],
               stage="p1_cov")
meta = json.loads((root/"meta.json").read_text())
meta.update(command="bash v2/verify/coverage/run_cov_h2t.sh", seed=2)
files = sources("h2t")[:-1] + [HERE.parent/"h2t/tb_core3.sv"]
for i, src in enumerate(files):
    if src.name == "fv2_soc.sv":
        data = src.read_text()
        for default in ("sin_valid = 1'b0", "uart_rx = 1'b1", "sin_data = 32'd0"):
            assert default in data
            data = data.replace(default, default.split()[0])
    elif src.name == "tb_core3.sv":
        data = src.read_text().replace("endmodule", (HERE/"monitor.svh").read_text()+"\nendmodule")
    else:
        continue
    files[i] = root/src.name
    files[i].write_text(data)
(root/"sources.txt").write_text("\n".join(map(run_soc.wslpath, files))+"\n", newline="\n")
cert = root/"cert"
cert.mkdir()
bench = cert/"tb_core3.sv"
bench.write_text(core4.cert_bench(files[-1].read_text()))
(cert/"sources.txt").write_text("\n".join(map(run_soc.wslpath, files[:-1]+[bench]))+"\n", newline="\n")
names = core4.write_images(cert)
code, data = head_image()
with (cert/"images.txt").open("a") as out:
    print("head", len(code), len(data), 300000, 0, 0, 0, 0, 0, 0, file=out)
    for word in code + data:
        print(f"{word:08x}", file=out)
rng = random.Random(2)
batches = {"directed": {}, "isa": {}}
for module, limit in [(core, 3000), (core2, 20000), (core3, None), (core5, None)]:
    for name, image in module.images.items():
        code, args = image if limit is None else (image, (limit,0,0,0,0,0,0))
        batches["directed"][module.__name__+"_"+name] = (code, args, 0)
for i in range(30):
    batches["isa"][f"isa_{i}"] = (isa_diff.gen(rng, 300, True), (20000,0,0,0,0,0,0), 64)
for batch, images in batches.items():
    (root/batch).mkdir()
    with (root/batch/"images.txt").open("w") as out:
        for name, (code, (limit,g,u,n,b0,b1,s), nd) in images.items():
            print(name,len(code),nd,limit,g,u,n,f"{b0:x}",f"{b1:x}",s,file=out)
            for word in code+[0]*nd:
                print(f"{word:08x}", file=out)
meta["images"] = {k:list(v) for k,v in batches.items()}
meta["images"]["cert"] = names + ["head"]
for p in root.rglob("*"):
    if p.is_file() and p.name != "meta.json":
        meta["sha256"][str(p)] = hashlib.sha256(p.read_bytes()).hexdigest()
(root/"meta.json").write_text(json.dumps(meta,indent=2))
print(run_soc.wslpath(root))
