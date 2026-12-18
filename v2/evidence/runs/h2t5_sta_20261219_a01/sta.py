import hashlib, json, subprocess, sys, re
from pathlib import Path
from collections import defaultdict
here=Path(__file__).resolve().parent
repo=here.parents[3]
tag=sys.argv[1]
orig=tag=="H2T_K4_75"
board=(repo.parent/"fault-v" if orig else repo)/"v2/fpga/h2t_board"
out=board/"out"/tag
run=here if orig else here/tag
run.mkdir(exist_ok=True)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def git(*args):
    return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()
dcp=board/'proj'/tag/(tag+'.runs')/'impl_1/board_wrapper_routed.dcp'
paths=run/'paths.tsv'
if not paths.exists():
    subprocess.run(['D:/Xilinx/Vivado/2022.2/bin/vivado.bat','-mode','batch','-nojournal','-source',str(here/'paths.tcl'),'-tclargs',str(dcp)],cwd=run,check=True)
groups=defaultdict(list)
for line in paths.read_text().splitlines():
    slack,levels,src,dst=line.replace("board_i/fault_v/inst/u_impl/g_soc.u_soc/","").split()
    groups[re.split(r'\[|_rep',src.split('/')[-2])[0]].append([float(slack),int(levels),src,dst])
table=[[len(v),*min(v)] for v in groups.values()]
print((out/'build.tcl.dict').read_text())
print(*table[:24],sep='\n')
files=list(out.glob('*'))+[dcp,paths,here/'paths.tcl',Path(__file__)]
if not orig:
    files.extend(Path(x) for x in (out/'sources.list').read_text().splitlines())
meta=dict(commit=git("rev-parse","HEAD"),dirty=git("status","--porcelain").splitlines(),evidence="ROUTED",tag=tag,
          command=["bash","v2/fpga/h2t_board/run_build.sh",tag,"75","v1_zmmul_p","CAND_ID:4","CPU_REQ_REG:1","CPU_REQ_DEC:1"],
          analysis="vivado.bat -mode batch -nojournal -source paths.tcl -tclargs "+str(dcp),
          sha256={str(p):sha(p) for p in files},summary=(out/"build.tcl.dict").read_text().strip(),
          columns=["endpoints","WNS","levels","launch","capture"],groups=table)
(run/'meta.json').write_text(json.dumps(meta,indent=2)+'\n')
