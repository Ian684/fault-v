PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
cd ~/fv2_asic/ppa/$PPA/p860x590
ls -la --time-style=+%H:%M eco/r3.log
grep -E "optimization iteration|Completing 100%|Number of violations|violations\." eco/r3.log | tail -12
ps -eo etime,cmd | grep '[o]penroad' | cut -c1-150
date +%H:%M
