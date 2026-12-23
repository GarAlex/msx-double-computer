# Minimal BDOS sandbox: files are confined to one work dir. usage: cpm.py workdir PROG.COM args...
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import z80
from z80 import M,r,w16,r16,pair,setp,push,pop
W=os.path.realpath(sys.argv[1]);prog=sys.argv[2];args=' '.join(sys.argv[3:]).upper()
H={};dma=0x80
def name(f):
    n=lambda o,l:bytes(c&127 for c in M[f+o:f+o+l]).decode('latin1').strip()
    b,e=n(1,8),n(9,3);s=b+('.'+e if e else '')
    if '/' in s or s.startswith('..'):raise SystemExit('bad name '+s)
    return os.path.join(W,s)
def bdos():
    global dma
    f=r[1];d=r[2]<<8|r[3];a=0
    if f==0:raise SystemExit(0)
    elif f in(2,6):
        if f==6 and r[3]==255:a=0
        else:sys.stdout.write(chr(r[3]))
    elif f==9:
        while M[d]!=36:sys.stdout.write(chr(M[d]));d+=1
    elif f==10:
        l=sys.stdin.readline().strip().upper().encode();M[d+1]=len(l);M[d+2:d+2+len(l)]=l
    elif f==1:a=ord((sys.stdin.read(1) or '\x1a'))
    elif f==12:a=0x22
    elif f in(15,17):
        p=name(d);a=0 if os.path.isfile(p) else 255
        if a==0 and f==15:
            sz_=os.path.getsize(p);M[d+12]=0;M[d+15]=min(128,(sz_+127)//128);M[d+16:d+20]=sz_.to_bytes(4,'little')
    elif f==19:
        p=name(d);a=0 if os.path.isfile(p) else 255
        if not a:os.remove(p)
    elif f==22:open(name(d),'wb').close();M[d+12]=0;M[d+15]=0
    elif f==23:os.rename(name(d),name(d+16))
    elif f==26:dma=d
    elif f in(20,21,33,34):
        rec=(M[d+33]|M[d+34]<<8) if f>30 else M[d+32]+128*M[d+12]
        p=name(d)
        if f in(20,33):
            with open(p,'rb') as h:h.seek(rec*128);b=h.read(128)
            if b:M[dma:dma+128]=b.ljust(128,b'\x1a')
            else:a=1
        else:
            with open(p,'r+b') as h:h.seek(rec*128);h.write(M[dma:dma+128])
        if f<30 and a==0:
            rec+=1;M[d+32]=rec%128;M[d+12]=rec//128
    elif f==35:
        n=(os.path.getsize(name(d))+127)//128;M[d+33]=n&255;M[d+34]=n>>8
    elif f in(0x26,0x27):
        rs=r16(d+14) or 128;rec=int.from_bytes(M[d+33:d+36],'little');n=pair(2,None);p=name(d)
        if f==0x27:
            with open(p,'rb') as h:h.seek(rec*rs);b=h.read(n*rs)
            M[dma:dma+len(b)]=b;k=(len(b)+rs-1)//rs;a=0 if k==n else 1
        else:
            with open(p,'r+b') as h:h.seek(rec*rs);h.write(M[dma:dma+n*rs])
            k=n
        M[d+33:d+36]=(rec+k).to_bytes(3,'little');setp(2,k,None);r[7]=a;return
    elif f in(11,13,14,16,24,25):a=0
    else:raise SystemExit('BDOS %d'%f)
    r[7]=a;r[5]=a;r[4]=0;r[0]=0
b=open(os.path.join(W,prog),'rb').read();M[0x100:0x100+len(b)]=b
M[0]=0xC3;w16(1,0xF203);M[5]=0xC3;w16(6,0xF006)
t=(' '+args) if args else '';M[0x80]=len(t);M[0x81:0x81+len(t)]=t.encode();M[0x81+len(t)]=13
M[0x5C:0x80]=bytes(36);M[0x5D:0x68]=b' '*11;M[0x6D:0x78]=b' '*11
for o,w in zip((0x5C,0x6C),args.split()):
    n,_,e=w.partition('.');M[o+1:o+12]=(n[:8].ljust(8)+e[:3].ljust(3)).encode()
push(0);n=0
while n<400_000_000:
    n+=1
    if z80.PC==0xF006:bdos();z80.PC=pop();continue
    if z80.PC==0 or z80.PC==0xF203:break
    if 0xF203<z80.PC<0xF240:
        k=(z80.PC-0xF200)//3
        if k==4:sys.stdout.write(chr(r[1]))
        r[7]=0;z80.PC=pop();continue
    z80.step()
