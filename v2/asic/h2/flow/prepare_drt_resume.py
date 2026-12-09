"""Freeze the last complete detailed-routing checkpoint of an interrupted route as the resume input.
Usage: python3 prepare_drt_resume.py <interrupted run dir> <iteration> <antenna repairs already done>"""
from pathlib import Path
import hashlib, json, os, re, shutil, sys

here = Path(__file__).resolve().parent
run, it, done = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3])
step = run / '06-openroad-detailedrouting'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
src = step / f'drt_iter{it}.odb'
assert src.exists() and not (step / f'drt_iter{it + 1}.odb').exists(), 'resume only from the last saved iteration'
target = here / f'inputs/drt_resume_{it}.odb'
shutil.copyfile(src, target)
assert sha(target) == sha(src)
log = (step / 'openroad-detailedrouting.log').read_text(errors='replace')
violations = [int(v) for v in re.findall(r'Number of violations = (\d+)', log.split('Start 0th optimization iteration')[-1])]
state = json.loads((step / 'state_in.json').read_text())
state['odb'] = os.environ['WD'] + '/' + target.relative_to(here).as_posix()
state.pop('def', None)
(here / 'state_drt_resume.json').write_text(json.dumps(state, indent=2) + '\n')
report = {'source': src.relative_to(here).as_posix(), 'source_sha256': sha(src), 'derived': target.relative_to(here).as_posix(),
          'iteration': it, 'antenna_repairs_done_before_interrupt': done,
          'violations_by_iteration_in_interrupted_pass': violations,
          'scope': 'Exact native checkpoint bytes of an incomplete route (interrupted when the WSL VM stopped). '
                   'Detailed routing, antenna repair and every later check run again from here.'}
(here / 'reports/drt_resume_input.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'violations_by_iteration_in_interrupted_pass'}, indent=1),
      'last violations:', violations[-3:])
