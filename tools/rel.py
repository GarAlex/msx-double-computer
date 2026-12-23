# tiny MS-REL -> COM linker (single module, code segment at 100h or at the given address, in hex)
import sys
b=open(sys.argv[1],'rb').read();pos=0;base=int(sys.argv[3],16) if len(sys.argv)>3 else 0x100
def g(n):
    global pos
    v=0
    for _ in range(n):v=v<<1|(b[pos>>3]>>(7-pos%8)&1);pos+=1
    return v
out=bytearray(65536);pc=0;hi=0
def w16():
    l=g(8);return l|g(8)<<8
while 1:
    if g(1)==0:out[pc]=g(8);pc+=1
    else:
        t=g(2)
        if t:
            v=w16()+(base if t in(1,2) else 0);out[pc]=v&255;out[pc+1]=v>>8;pc+=2
        else:
            c=g(4)
            if 5<=c<=15 and c!=15:
                a=g(2);v=w16()
            if c<=7 or 0:
                n=g(3);nm=bytes(g(8) for _ in range(n))
            if c==11:pc=v
            if c in(14,15):break
    hi=max(hi,pc)
open(sys.argv[2],'wb').write(out[:hi])
