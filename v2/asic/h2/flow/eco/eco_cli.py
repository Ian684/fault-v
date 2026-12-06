"""LibreLane with OpenROAD.DetailedRouting running eco/drt_eco.tcl (same mechanism as drt_resume_cli.py)."""
import runpy, os
from librelane.steps import Step
cls = Step.factory.get('OpenROAD.DetailedRouting')
assert cls.get_script_path.__name__ == 'get_script_path'
cls.get_script_path = lambda self: os.environ['WD'] + '/eco/drt_eco.tcl'
runpy.run_module('librelane', run_name='__main__')
