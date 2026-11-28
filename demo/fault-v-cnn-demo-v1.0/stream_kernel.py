"""Hybrid streaming CNN: C hardware accelerates the four Dense dot products.
All buffers are aligned and disjoint; include setup, polling, DMA and bias/RQNT in measurement.
"""
BASE=0x10000000
SCRATCH=0x10010000
DMA=0x20000300
ACC=0x20000400

def cfg(p,base,a,b,dst,n):
    p.li(28,base)
    for off,val in [(8,a),(12,b),(16,dst),(20,n),(0,1)]:
        p.li(29,val);p.emit('sw',29,28,off)

def wait(p,base,n,label):
    p.li(28,base);p.label(label)
    p.emit('lw',29,28,4);p.emit('andi',30,29,1);p.emit('bne',30,0,label)
    p.li(30,2);p.emit('beq',29,30,label+'_status');p.emit('jal',0,'stream_fail');p.label(label+'_status')
    p.emit('lw',29,28,24);p.li(30,n);p.emit('beq',29,30,label+'_progress');p.emit('jal',0,'stream_fail');p.label(label+'_progress')

def append_stream(p,conv):
    """Append directly to master program; conv uses unique local labels."""
    from application_asm import Asm
    body=Asm();body.li(21,BASE);conv(body,True);p.append(body,'stream_conv_')
    cfg(p,DMA,BASE+0x1000,0,SCRATCH,6);wait(p,DMA,6,'stream_dma')
    for i in range(4):
        cfg(p,ACC,SCRATCH,BASE+0x180+24*i,BASE+0x600,6);wait(p,ACC,6,'stream_acc_'+str(i))
        p.li(18,BASE+0x600);p.emit('lw',22,18,0)
        p.li(18,BASE+0x200+4*i);p.emit('lw',10,18,0);p.emit('add',22,22,10)
        p.li(18,BASE+0x900+4*i);p.emit('sw',22,18,0)
        p.li(18,BASE+0x210+4*i);p.emit('lw',25,18,0);p.emit('RQNT8',24,22,25)
        p.li(18,BASE+0x1100+i);p.emit('sb',24,18,0)
    # Same tie rule as B: first index wins ties.
    p.li(18,BASE+0x1100);p.emit('lb',22,18,0);p.li(24,0);p.li(20,1);p.li(23,4)
    p.label('stream_argmax');p.emit('add',19,18,20);p.emit('lb',10,19,0);p.emit('bge',22,10,'stream_argmax_skip')
    p.emit('addi',22,10,0);p.emit('addi',24,20,0);p.label('stream_argmax_skip')
    p.emit('addi',20,20,1);p.emit('bne',20,23,'stream_argmax');p.li(19,BASE+0x1110);p.emit('sw',24,19,0)

def engine_model(code):
    """Functional MMIO extension to the B interpreter. Atomic jobs, NOT a timing model."""
    def patch(a,b):
        nonlocal code
        assert code.count(a)==1,a
        code=code.replace(a,b)
    patch('regs=[0]*32;ram=bytearray(initial);pc=0;serial=[];status=0', 'regs=[0]*32;ram=bytearray(initial);pc=0;serial=[];status=0\n engines={0x20000300:{},0x20000400:{}};jobs=[0,0]')
    patch('halt_pc=pc,steps=step)', 'halt_pc=pc,steps=step,jobs=jobs)')
    patch('0x10000000<=address and address+size<=0x10004000:', '(0x10000000<=address and address+size<=0x10004000) or (0x10010000<=address and address+size<=0x10011000):')
    marker='elif address==0x20000204 and size==4 and not isstore:'
    patch(marker,'''elif (address&~31) in engines and size==4:
    base=address&~31;off=address-base;cfg=engines[base]
    if isstore:
     if off in (8,12,16,20):cfg[off]=b
     elif off==0 and b==1:
      aa,bb,dst,n=(cfg[k] for k in (8,12,16,20))
      def valid(addr,size):return addr%4==0 and ((0x10000000<=addr and addr+size<=0x10004000) or (0x10010000<=addr and addr+size<=0x10011000))
      assert 1<=n<=1024 and valid(aa,4*n)
      aoff,boff,doff=aa-0x10000000,bb-0x10000000,dst-0x10000000
      if base==0x20000300:
       assert valid(dst,4*n) and (dst+4*n<=aa or aa+4*n<=dst)
       ram[doff:doff+4*n]=ram[aoff:aoff+4*n];jobs[0]+=1
      else:
       assert valid(bb,4*n) and valid(dst,4)
       assert all(dst+4<=src or src+4*n<=dst for src in (aa,bb))
       dot=sum(sx(x,8)*sx(y,8) for x,y in zip(ram[aoff:aoff+4*n],ram[boff:boff+4*n]))
       ram[doff:doff+4]=(dot&MASK).to_bytes(4,'little');jobs[1]+=1
      cfg[4]=2;cfg[24]=n
     else:raise AssertionError(('engine store',address,b))
    else:value=cfg.get(off,0);write=True
   '''+marker)
    return code
