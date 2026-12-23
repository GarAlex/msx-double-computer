# Minimal Z80 + BDOS sandbox: files are confined to one work dir. usage: cpm.py workdir PROG.COM args...
import sys,os
W=os.path.realpath(sys.argv[1]);prog=sys.argv[2];args=' '.join(sys.argv[3:]).upper()
M=bytearray(65536);r=[0]*8 # B C D E H L _ A
F=0;SP=0xF000;PC=0x100;ix=[0,0];alt=[0]*9;I=0
def w8(a,v):M[a&65535]=v&255
def r16(a):return M[a&65535]|M[(a+1)&65535]<<8
def w16(a,v):w8(a,v);w8(a+1,v>>8)
P=[0 if bin(i).count('1')&1 else 4 for i in range(256)]
def sz(v):return (v&0x80)|(0 if v else 0x40)
def fetch():
    global PC
    v=M[PC];PC=(PC+1)&65535;return v
def f16():
    a=fetch();return a|fetch()<<8
def push(v):
    global SP
    SP=(SP-2)&65535;w16(SP,v)
def pop():
    global SP
    v=r16(SP);SP=(SP+2)&65535;return v
def alu(op,v):
    global F
    a=r[7]
    if op<2:
        c=F&1 if op==1 else 0;t=a+v+c;q=t&255
        F=sz(q)|((a^v^q)&16)|((~(a^v)&(a^q)&0x80)>>5)|(t>>8);r[7]=q
    elif op in(2,3,7):
        c=F&1 if op==3 else 0;t=a-v-c;q=t&255
        F=sz(q)|((a^v^q)&16)|(((a^v)&(a^q)&0x80)>>5)|2|(1 if t<0 else 0)
        if op!=7:r[7]=q
    else:
        q=a&v if op==4 else a^v if op==5 else a|v
        F=sz(q)|P[q]|(16 if op==4 else 0);r[7]=q
def cond(y):
    return [not F&64,F&64,not F&1,F&1,not F&4,F&4,not F&128,F&128][y]
def pair(i,x):
    if i==3:return SP
    if i==2 and x is not None:return ix[x]
    return r[2*i]<<8|r[2*i+1]
def setp(i,v,x):
    global SP
    v&=65535
    if i==3:SP=v
    elif i==2 and x is not None:ix[x]=v
    else:r[2*i]=v>>8;r[2*i+1]=v&255
def rot(y,v):
    global F
    c=F&1
    if y==0:n=v>>7;q=(v<<1|n)&255
    elif y==1:n=v&1;q=v>>1|n<<7
    elif y==2:n=v>>7;q=(v<<1|c)&255
    elif y==3:n=v&1;q=v>>1|c<<7
    elif y==4:n=v>>7;q=v<<1&255
    elif y==5:n=v&1;q=v>>1|v&128
    elif y==6:n=v>>7;q=(v<<1|1)&255
    else:n=v&1;q=v>>1
    F=sz(q)|P[q]|n;return q
def step():
    global F,PC,SP
    op=fetch();x=None
    while op in(0xDD,0xFD):x=0 if op==0xDD else 1;op=fetch()
    if op==0xED:return ed()
    if op==0xCB:
        if x is not None:
            d=fetch();a=(ix[x]+(d^128)-128)&65535;op=fetch();v=M[a];z=6
        else:
            op=fetch();z=op&7;a=r[4]<<8|r[5];v=M[a] if z==6 else r[z]
        y=op>>3&7;g=op>>6
        if g==1:F=F&1|16|(0 if v>>y&1 else 0x44)|(v&128 if y==7 else 0);return
        v=rot(y,v) if g==0 else v&~(1<<y) if g==2 else v|1<<y
        if z==6:w8(a,v)
        else:r[z]=v
        return
    g=op>>6;y=op>>3&7;z=op&7;p=y>>1;q=y&1
    def addr():
        if x is None:return r[4]<<8|r[5]
        d=fetch();return (ix[x]+(d^128)-128)&65535
    def get(i):
        if x is not None and i in(4,5):return ix[x]>>8 if i==4 else ix[x]&255
        return r[i]
    def put(i,v):
        if x is not None and i in(4,5):ix[x]=(v<<8|ix[x]&255) if i==4 else (ix[x]&0xFF00|v)
        else:r[i]=v
    if g==1:
        if op==0x76:raise SystemExit('HALT %04X'%PC)
        if y==6:w8(addr(),r[z])
        elif z==6:r[y]=M[addr()]
        else:put(y,get(z))
        return
    if g==2:return alu(y,M[addr()] if z==6 else get(z))
    if g==0:
        if z==0:
            if y==0:return
            if y==1:
                t=r[7]<<8|F;r[7],F=alt[7],alt[8];alt[7],alt[8]=t>>8,t&255;return
            d=(fetch()^128)-128
            if y==2:
                r[0]=(r[0]-1)&255
                if r[0]:PC=(PC+d)&65535
            elif y==3 or cond(y-4):PC=(PC+d)&65535
        elif z==1:
            if q==0:setp(p,f16(),x)
            else:
                a=pair(2,x);b=pair(p,x);t=a+b
                F=F&0xC4|((a^b^t)>>8&16)|(t>>16);setp(2,t,x)
        elif z==2:
            if p<2:
                a=pair(p,None)
                if q:r[7]=M[a]
                else:w8(a,r[7])
            else:
                a=f16()
                if y==4:w16(a,pair(2,x))
                elif y==5:setp(2,r16(a),x)
                elif y==6:w8(a,r[7])
                else:r[7]=M[a]
        elif z==3:setp(p,pair(p,x)+(1-2*q),x)
        elif z in(4,5):
            a=None
            if y==6:a=addr();v=M[a]
            else:v=get(y)
            if z==4:n=(v+1)&255;F=F&1|sz(n)|(0 if n&15 else 16)|(4 if n==128 else 0)
            else:n=(v-1)&255;F=F&1|2|sz(n)|(16 if n&15==15 else 0)|(4 if n==127 else 0)
            if a is None:put(y,n)
            else:w8(a,n)
        elif z==6:
            if y==6:a=addr();w8(a,fetch())
            else:put(y,fetch())
        else:
            a=r[7]
            if y<4:
                k=F&0xC4;r[7]=rot(y,a);F=k|F&1
            elif y==4:
                c=F&1;d=0
                if F&16 or a&15>9:d=6
                if c or a>0x99:d|=0x60;c=1
                n=(a-d if F&2 else a+d)&255;F=F&2|sz(n)|P[n]|((a^n)&16)|c;r[7]=n
            elif y==5:r[7]=a^255;F|=18
            elif y==6:F=F&0xC4|1
            else:F=F&0xC4|((F&1)<<4)|(F&1^1)
        return
    if z==0:
        if cond(y):PC=pop()
    elif z==1:
        if q==0:
            v=pop()
            if p==3:r[7]=v>>8;F=v&255
            else:setp(p,v,x)
        elif p==0:PC=pop()
        elif p==1:
            r[:6],alt[:6]=alt[:6],r[:6]
        elif p==2:PC=pair(2,x)
        else:SP=pair(2,x)
    elif z==2:
        a=f16()
        if cond(y):PC=a
    elif z==3:
        if y==0:PC=f16()
        elif y==2:fetch()
        elif y==3:fetch();r[7]=255
        elif y==4:v=r16(SP);w16(SP,pair(2,x));setp(2,v,x)
        elif y==5:r[2:4],r[4:6]=r[4:6],r[2:4]
    elif z==4:
        a=f16()
        if cond(y):push(PC);PC=a
    elif z==5:
        if q==0:push(r[7]<<8|F if p==3 else pair(p,x))
        else:a=f16();push(PC);PC=a
    elif z==6:alu(y,fetch())
    else:push(PC);PC=y*8
def ed():
    global F,PC,I
    op=fetch();g=op>>6;y=op>>3&7;z=op&7;p=y>>1;q=y&1
    if g==1:
        if z==2:
            a=pair(2,None);b=pair(p,None);c=F&1
            t=a+b+c if q else a-b-c;v=t&65535
            F=(v>>8&128)|(0 if v else 64)|((a^b^v)>>8&16)|(1 if t>65535 or t<0 else 0)
            F|=(((~(a^b)if q else a^b)&(a^v)&0x8000)>>13)|(0 if q else 2);setp(2,v,None)
        elif z==3:
            a=f16()
            if q:setp(p,r16(a),None)
            else:w16(a,pair(p,None))
        elif z==4:a=r[7];r[7]=0;alu(2,a)
        elif z==5:PC=pop()
        elif op in(0x67,0x6F):
            h=pair(2,None);m=M[h];a=r[7]
            if op==0x67:w8(h,(a&15)<<4|m>>4);a=a&0xF0|m&15
            else:w8(h,(m<<4|a&15)&255);a=a&0xF0|m>>4
            r[7]=a;F=F&1|sz(a)|P[a]
        elif op==0x5F:r[7]=PC*7&127
        elif op==0x57:r[7]=I
        return
    if g==2 and z<2 and y>=4:
        s=-1 if y&1 else 1
        while 1:
            h=pair(2,None);b=(pair(0,None)-1)&65535;setp(0,b,None);v=M[h]
            if z==0:
                d=pair(1,None);w8(d,v);setp(1,d+s,None);F=F&0xC1|(4 if b else 0);setp(2,h+s,None)
                if y<6 or not b:return
            else:
                t=(r[7]-v)&255;F=F&1|2|sz(t)|((r[7]^v^t)&16)|(4 if b else 0);setp(2,h+s,None)
                if y<6 or not b or t==0:return
    raise SystemExit('ED %02X at %04X'%(op,PC))
H={};dma=0x80
def name(f):
    n=lambda o,l:bytes(c&127 for c in M[f+o:f+o+l]).decode('latin1').strip()
    b,e=n(1,8),n(9,3);s=b+('.'+e if e else '')
    if '/' in s or s.startswith('..'):raise SystemExit('bad name '+s)
    return os.path.join(W,s)
def bdos():
    global dma,PC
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
    if PC==0xF006:bdos();PC=pop();continue
    if PC==0 or PC==0xF203:break
    if 0xF203<PC<0xF240:
        k=(PC-0xF200)//3
        if k==4:sys.stdout.write(chr(r[1]))
        r[7]=0;PC=pop();continue
    step()
