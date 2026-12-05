import mmap, os, struct, numpy as np
BASE=0x43C00000
fd=os.open("/dev/mem", os.O_RDWR|os.O_SYNC)
m=mmap.mmap(fd,0x10000,mmap.MAP_SHARED,mmap.PROT_READ|mmap.PROT_WRITE,offset=BASE)
a=np.frombuffer(m,np.uint32)
rd=lambda o: struct.unpack_from("<I",m,o)[0]
print("id %08x" % a[0x3C//4])
a[0]=2; a[0]=0           # clear, then idle (SoC in reset? CTRL=0)
print("pushed after clear", a[0x4C//4], "level", a[0x14//4])
struct.pack_into("<I",m,0x10,0x11223344)
print("after 1 struct write: pushed", a[0x4C//4], "level", a[0x14//4])
a[0x10//4]=0x55667788
print("after 1 numpy write: pushed", a[0x4C//4], "level", a[0x14//4])
for i in range(3):
    print("struct read pushed", rd(0x4C))
a[0]=2; a[0]=0
