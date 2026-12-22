"""The rules of cf_precheck's gpio_defines check, on the text iverilog's preprocessor gives (the original parses it with pyverilog).

gpio_defines.py <cf_precheck dir> <user_defines.v> <report>   GPIO 5-37 each need a 13'h value with hex digits only.
"""
from pathlib import Path
import re
import subprocess
import sys

assets, user, report = Path(sys.argv[1])/"checks/verilog_assets", sys.argv[2], Path(sys.argv[3])
text = subprocess.check_output(["iverilog", "-E", "-o", "/dev/stdout", assets/"gpio_modes_base.v", user, assets/"gpio_modes_observe.v"], text=True)
value = dict(re.findall(r"USER_CONFIG_GPIO_(\d+)_INIT\s*=\s*(\S+?)\s*;", text))
bad = [i for i in range(5, 38) if not re.fullmatch(r"13'[hH][0-9a-fA-F]+", value.get(str(i), ""))]
report.write_text("".join(f"USER_CONFIG_GPIO_{i}_INIT {value.get(str(i))}\n" for i in range(5, 38)))
print("gpio_defines", "FAIL "+str(bad) if bad else "PASS")
sys.exit(bool(bad))
