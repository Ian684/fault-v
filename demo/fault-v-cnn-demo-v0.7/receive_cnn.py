"""Run on PYNQ (Python 3.6). Capture actual UART bytes, no golden injection."""
import hashlib,json,time,sys
from pathlib import Path
from pynq import Overlay,MMIO
from pynq.ps import Clocks
root=Path(__file__).resolve().parent
identity=json.loads((root/'fpga_identity.json').read_text())
images=['fault_v_extension_c.bit','fault_v_extension_c.hwh']
for name in images:
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=identity[name]:raise RuntimeError('Image identity mismatch')
overlay=Overlay(str(root/images[0]))
clock=float(Clocks.fclk0_mhz)
if not 49.99<=clock<=50.01:raise RuntimeError('Unexpected clock')
uart=MMIO(0x42C00000,0x1000);control=MMIO(0x41200000,0x1000)
case_id=int(sys.argv[1])
if case_id not in range(4):raise ValueError("Invalid case")
def capture(uart,control,expected=153):
    data=bytearray(); errors=0; debug=0
    deadline=time.monotonic()+8; quiet_since=None
    while time.monotonic()<deadline:
        status=uart.read(8); errors|=status&0xe0
        if status&1:
            data.append(uart.read(0)&255)
            quiet_since=None
            if len(data)>expected:
                raise RuntimeError('Excess UART bytes: {}'.format(len(data)))
        else:
            debug=control.read(8)
            if debug&4:
                # The receive FIFO can become ready after the CPU halt is observed.
                if quiet_since is None: quiet_since=time.monotonic()
                elif time.monotonic()-quiet_since>=0.010:
                    status=uart.read(8); errors|=status&0xe0
                    if status&1:
                        quiet_since=None
                        continue
                    if len(data)!=expected:
                        raise RuntimeError('Short UART packet: bytes={} expected={} errors={} debug={:#x}'.format(len(data),expected,errors,debug))
                    return data,errors,debug
            else:
                quiet_since=None
    raise RuntimeError('UART timeout: bytes={} expected={} errors={} debug={:#x}'.format(len(data),expected,errors,debug))

runs=[]
try:
    for n in range(1,10):
        variant=(n-1)%3; selector=case_id+4*variant
        control.write(0,selector*2);time.sleep(.03);uart.write(12,3);control.write(0,selector*2+1)
        data,errors,debug=capture(uart,control)
        cycles=debug>>13
        if errors or (debug&0x1fff)!=0x1205 or not 0<cycles<0x7ffff or len(data)!=153:raise RuntimeError('UART/debug mismatch: bytes={} errors={} debug={:#x}'.format(len(data),errors,debug))
        runs.append(dict(run=n,variant=variant,cycles=cycles,uart_hex=data.hex(),uart_errors=errors,debug=debug,status=debug&3,halt_cause=(debug>>9)&15))
        print('CAPTURED CNN run={} bytes={}'.format(n,len(data)),flush=True)
    result=dict(clock_mhz=clock,runs=runs,case_id=case_id,image_sha256={k:identity[k] for k in images},physical_benchmark_run=True)
    (root/'board_result.json').write_text(json.dumps(result,indent=2))
    print('CNN UART CAPTURE COMPLETE',flush=True)
except Exception:
    control.write(0,0)
    raise
