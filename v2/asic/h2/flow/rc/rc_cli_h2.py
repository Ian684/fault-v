"""LibreLane with OpenROAD.RepairDesignPostGRT running H2 repair (H1 rc_cli.py) (H0: routing/scripts/direct_rc_cli.py)."""
import runpy
from librelane.steps import Step
cls = Step.factory.get('OpenROAD.RepairDesignPostGRT')
assert cls.get_script_path.__name__ == 'get_script_path'
cls.get_script_path = lambda self: '/rc/rc_repair_h2.tcl'
runpy.run_module('librelane', run_name='__main__')
