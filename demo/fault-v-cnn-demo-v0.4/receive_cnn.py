"""Run on PYNQ (Python 3.6). Capture actual UART bytes, no golden injection."""
import hashlib,json,time
from pathlib import Path
from pynq import Overlay,MMIO
from pynq.ps import Clocks
root=Path(__file__).resolve().parent
identity=json.loads((root/'fpga_identity.json').read_text())
images=['fault_v_extension_b.bit','fault_v_extension_b.hwh']
for name in images:
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=identity[name]:raise RuntimeError('Image identity mismatch')
overlay=Overlay(str(root/images[0]))
clock=float(Clocks.fclk0_mhz)
if not 49.99<=clock<=50.01:raise RuntimeError('Unexpected clock')
uart=MMIO(0x42C00000,0x1000);control=MMIO(0x41200000,0x1000)
runs=[]
try:
    for n in range(1,4):
        control.write(0,0);time.sleep(.03);uart.write(12,3);control.write(0,1)
        data=bytearray(); errors=0; debug=0; deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            status=uart.read(8);errors|=status&0xe0
            if status&1:
                data.append(uart.read(0)&255)
                if len(data)>152:raise RuntimeError('Excess UART bytes')
            else:
                debug=control.read(8)
                if debug&4:break
                # Busy poll during the short hardware run to minimize UART FIFO overrun.
        status=uart.read(8);errors|=status&0xe0
        if status&1:raise RuntimeError('FIFO not drained')
        if errors or debug!=0x1205 or len(data)!=152:raise RuntimeError('UART/debug mismatch: bytes={} errors={} debug={:#x}'.format(len(data),errors,debug))
        runs.append(dict(run=n,uart_hex=data.hex(),uart_errors=errors,debug=debug,status=debug&3,halt_cause=(debug>>9)&15))
        print('CAPTURED CNN run={} bytes={}'.format(n,len(data)),flush=True)
    result=dict(clock_mhz=clock,runs=runs,image_sha256={k:identity[k] for k in images},physical_benchmark_run=False)
    (root/'board_result.json').write_text(json.dumps(result,indent=2))
    print('CNN UART CAPTURE COMPLETE',flush=True)
except Exception:
    control.write(0,0)
    raise
