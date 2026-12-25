#!/usr/bin/env python3
"""Run Double Computer on simulated MSX memory layouts.
usage: M80=/path/to/M80.COM tools/test_slots.py
Slots, mapper, VRAM, VDP registers and PSG are modelled; there is no real BIOS
or disk ROM, so this does not replace a test on openMSX or a real machine."""
import os,random,re,sys
from concurrent.futures import ProcessPoolExecutor
here=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,here);sys.dont_write_bytecode=True
import build
# name: RAM slot, expanded slots, RAM KB, options
OK={'Yamaha-like 3-2':((3,2),{3},128,{}),'RAM 3-0, slot 0 expanded':((3,0),{0,3},128,{}),
 'RAM 3-3':((3,3),{3},256,{}),'RAM 0-2':((0,2),{0},128,{}),'RAM 3, not expanded':((3,0),set(),128,{}),
 'RAM in cartridge slot 1':((1,0),{0,3},512,{}),'RAM 2-1, 16 KB VRAM option':((2,1),{2,3},128,{'tail':' V'})}
# too little RAM for the RAM method: the loader takes the video memory method, but not with R
VID={'64 KB mapper':((3,2),{3},64,{}),'RAM without mapper':((3,0),{3},64,{'nomap':1}),'RAM 2 without mapper':((2,0),set(),64,{'nomap':1})}
BAD={'64 KB mapper, R':((3,2),{3},64,{'tail':' R'},'mapped RAM'),
 'MSX1':((3,2),{3},128,{'rom':0},'MSX-1 needs 256 KB'),'64 KB VRAM':((3,2),{3},128,{'mode':2},'video memory'),
 'MSX-DOS 2':((3,2),{3},256,{'dos':0x22},'MSX-DOS 1'),'R with no second computer':((3,2),{3},128,{'tail':' R'},'No second')}

class Machine:
    hook=0
    def __init__(s,slot,exp,kb,o):
        s.p,s.s=slot;s.exp=exp;s.n=kb//16;s.o=o;R=random.Random(7);s.R=R
        s.seg=[bytearray(R.randbytes(16384)) for _ in range(s.n)]
        s.map=[3,2,1,0];s.a8=s.p*0x55;s.sub=[0]*4
        if s.p in exp:s.sub[s.p]=s.s*0x55
        s.vram=bytearray(R.randbytes(131072));s.vr=[0]*64;s.latch=None;s.va=0;s.psg=bytearray(R.randbytes(16));s.pi=0;s.ppi=0x50;s.badw=0;s.live=0
    def page(s,a):
        g=a>>14;p=s.a8>>2*g&3;q=s.sub[p]>>2*g&3 if p in s.exp else 0
        if (p,q)!=(s.p,s.s if s.p in s.exp else 0):return None
        return s.seg[(3-g if s.o.get('nomap') else s.map[g])%s.n]
    def __getitem__(s,a):
        p3=s.a8>>6
        if a==65535 and p3 in s.exp:return s.sub[p3]^255
        g=s.page(a);return 0xC7 if g is None else g[a&16383]
    def __setitem__(s,a,v):
        p3=s.a8>>6
        if a==65535 and p3 in s.exp:s.sub[p3]=v;return
        g=s.page(a)
        if g is None:s.badw+=1
        else:g[a&16383]=v
    def inp(s,p):
        if p==0xA8:return s.a8
        if p==0xAA:return s.ppi
        if p==0xA2:return s.psg[s.pi]
        if p==0x98:v=s.vram[s.vad()];s.va=(s.va+1)&16383;return v
        if p in range(0xFC,0x100):raise SystemExit('mapper port read')
        return 255
    def vad(s):return (s.vr[14]&7)<<14|s.va
    def outp(s,p,v):
        import z80
        if z80.IFF and s.hook:s.live+=1
        if p==0xA8:s.a8=v
        elif p>=0xFC:s.map[p-0xFC]=v
        elif p==0xAA:s.ppi=v
        elif p==0xA0:s.pi=v&15
        elif p==0xA1:s.psg[s.pi]=v
        elif p==0x98:s.vram[s.vad()]=v;s.va=(s.va+1)&16383
        elif p==0x99:
            if s.latch is None:s.latch=v
            else:
                if v&128:s.vr[v&63]=s.latch
                else:s.va=(v&63)<<8|s.latch
                s.latch=None

def run(a):
    name,cfg,com,sy=a
    import z80
    slot,exp,kb,o=cfg[:4];m=Machine(slot,exp,kb,o);z80.M=m;z80.inp=m.inp;z80.outp=m.outp
    def poke(a,*b):
        for i,v in enumerate(b):m[a+i]=v
    for i in range(4):poke(0xFCC1+i,128 if i in exp else 0)
    poke(0xF313,o.get('dos',0));poke(0xFAFC,o.get('mode',4)|0x89);poke(0xFDCC,*[0xC9]*5);poke(0xFD9A,*[0xC9]*5);poke(0xFDC2,*[0xC9]*5);poke(0xFFC0,*[0xC9]*5);poke(0xFB03,*[0]*29);poke(0xFFD9,*[0]*14);poke(0xF3F8,0xF0,0xFB,0xF0,0xFB)
    for i in range(8):poke(0xF3DF+i,0x60+i)
    for i in range(16):poke(0xFFE7+i,0x80+i if i!=6 else 5)
    poke(0,0xC3,3,0xF2);poke(5,0xC3,6,0xF0);t=o.get('tail','').encode();poke(0x80,len(t),*t,13);poke(0x100,*com)
    out=[]
    def go(stop,limit=9_000_000):
        while limit:
            limit-=1;pc=z80.PC
            if pc in stop:return pc
            if pc==0xC and m.a8&3==m.p:
                a=z80.pair(2,None);assert z80.r[7]==(128 if 0 in exp else 0) or 0x4000<=a<0x7F00
                z80.r[7]=o.get('rom',1) if a==0x2D else a*167>>4&255;z80.PC=z80.pop();continue
            if pc==0xF006:
                assert z80.r[1]==9;d=z80.pair(1,None)
                while m[d]!=36:out.append(chr(m[d]));d+=1
                z80.PC=z80.pop();continue
            z80.step()
        raise SystemExit(name+': no end, PC %04X'%pc)
    z80.SP=0xEFF0;z80.PC=0x100
    before=[bytes(x) for x in m.seg];go({0})
    text=''.join(out)
    if len(cfg)>4:
        if cfg[4] not in text:return name,'wrong message: '+text
        ds=sum(x!=y for i,(p,q) in enumerate(zip(before,m.seg)) for j,(x,y) in enumerate(zip(p,q)) if i!=3 or j<0x100) # not the loader's own memory
        if ds>40:return name,'memory changed: %d bytes'%ds
        if m[0xFDCC]!=0xC9:return name,'hook installed'
        return name,None
    def second(): # started again when another program has put its routine before ours: DC must find itself
        m.a8=m.p*0x55
        if m.p in exp:m.sub[m.p]=m.s*0x55
        poke(0xFDCC,0xC3,0,0xD0);poke(0x80,0,13);poke(0x100,*com);poke(0,0xC3,3,0xF2);poke(5,0xC3,6,0xF0)
        code=bytes(m[0xF975+i] for i in range(384));out.clear();z80.SP=0xEFF0;z80.PC=0x100;go({0})
        return 'already installed' in ''.join(out) and bytes(m[0xFDCC+i] for i in range(3))==b'\xc3\0\xd0' and code==bytes(m[0xF975+i] for i in range(384))
    if sy is None:
        R=m.vram;ram=b''.join(bytes(m.seg[(3-i)%m.n]) for i in range(4))
        d=[i for i in range(65536) if R[65536+i]!=ram[i] and not(0xF975<=i<0xFBA6 or 0x2F00<=i<0x3000 or 0xEF00<=i<0xF000 or i==65535)]
        if 'version 7.0' not in text or 'in video memory' not in text or m[0xFDCC]!=0xC3:return name,'not installed: '+text
        if d or R[:32768]!=R[32768:65536]:return name,'copy: %d bytes from %04X'%(len(d),d[0] if d else 0)
        return name,None if second() else 'second start: '+''.join(out)
    err=[]
    def want(c,t):
        if not c:err.append(t)
    small='V' in o.get('tail','')
    vsz=16384 if small else 65536
    want('version 7.0' in text,'message');want(m.vram[:vsz]==m.vram[65536:65536+vsz],'VRAM copy')
    want(m[0xFAFC]==(0x89 if small else 0x8B),'MODE');want(m.map==[3,2,1,0],'mapper pages')
    want(m.a8==m.p*0x55,'slots');want(not m.badw,'write to ROM')
    # Pages 0 and 1 hold ROM, as in the BIOS interrupt handler. Page 2 stays RAM.
    def irq():
        rom=next(p for p in range(4) if p!=m.p);m.a8=m.p*0x50|rom*5
        if m.p in exp:m.sub[m.p]=(m.s*0x50)|(m.s+1&3)*5
    regs=lambda:(bytes(z80.r[:6]),z80.r[7],z80.SP,m.a8,list(m.sub))
    def hook(addr,key,stop=0xEEEE,ei=1,other=None): # the BIOS calls H.KEYC with interrupts on, H.KEYI with them off
        z80.push(stop);z80.r[7]=key;z80.PC=addr;z80.IFF=ei;m.hook=1
        e=go({stop,0});m.hook=0
        want(z80.IFF==(ei if other is None else other) or e!=stop,'interrupt state after hook');return e
    def state():return [bytes(x) for x in m.seg[:4]],bytes(m.vram[:vsz]),bytes(m.psg),m.ppi
    skip=set(range(0x3975,0x3AF5))|set(range(0x3B41,0x3BA6))|{0x33F8,0x33F9,0x33FA,0x33FB}|set(range(0x2F00,0x3000)) # program, buffer, keyboard pointers, test stack
    def same(a,b,t):
        for i in range(4):
            d=[j for j in range(16384) if a[0][i][j]!=b[0][i][j] and not(i==0 and j in skip)]
            want(not d,'%s: RAM page %d, %d bytes from %04X'%(t,i,len(d),d[0] if d else 0))
        want(a[1]==b[1],t+': VRAM');want(a[2][:14]==b[2][:14],t+': PSG');want(a[2][15]==b[2][15],t+': CODE light');want(a[3]==b[3],t+': CAPS light')
    P1,P2=slice(0x3975,sy['TOP']&16383),slice(0x3975,0x3975+sy['TOP2']-sy['PART2'])
    parts=bytes(m.seg[0][P1]),bytes(m.seg[4][P2])
    def intact(t):want((bytes(m.seg[0][P1]),bytes(m.seg[4][P2]))==parts,t+': program changed')
    u,w=0x3975+sy['TOP2']-sy['PART2'],0x3AF0 # variables and stack of part 2
    def other():q=[bytes(q) for q in m.seg[4:8]];q[0]=q[0][:u]+bytes(w-u)+q[0][w:];return q,bytes(m.vram[65536:65536+vsz]) # the sleeping computer
    want(parts[0]!=parts[1][:len(parts[0])],'two different parts')
    def dirty(k):
        for i in range(4):
            for j in range(0,0x2E00,97):
                m.seg[i][j+0x100]=(j*k+i)&255
        m.vram[:vsz]=random.Random(k).randbytes(vsz);m.psg[:]=random.Random(k+9).randbytes(16);m.ppi=0x10 if k==3 else 0x50
    K=0xFDCC
    def req(key): # ask, then let CHGET wait for three interrupts
        hook(K,50);hook(K,key);return ready()
    def ready():
        hook(0xFDC2,0)
        for i in range(3):e=hook(0xFD9A,0,ei=0,other=m.sus if i==2 else None) # each computer gets its own state back
        m.sus=0;return e
    def now(key):hook(K,50);hook(K,key);hook(K,50);e=hook(K,key,other=m.sus if key==49 else None);m.sus=1;return e # the second press does not wait
    # copy, change this computer, swap, change that one, swap back
    irq();z80.SP=0xEFE0;z80.r[:6]=[1,2,3,4,5,6]
    s0=state();g0=regs();want(now(48)==0xEEEE,'copy return')
    want(regs()==(g0[0][:0]+bytes([48])+g0[0][1:],48,*g0[2:]),'registers after copy');same(s0,state(),'copy keeps this computer')
    dirty(3);s1=state();g1=regs();go1=now(49);want(go1==0xEEEE,'swap 1');want(regs()[2:]==g1[2:],'slots after swap')
    same(s0,state(),'swap shows the copy');want([m.vr[i] for i in range(8)]==[0x60+i for i in range(8)] and m.vr[23]==0x8F,'VDP registers')
    dirty(5);s2=state();req(49);same(s1,state(),'swap back')
    req(49);same(s2,state(),'swap again');now(49)
    x=state();hook(K,50);hook(K,49);poke(0xF3F8,0xF1);[hook(0xFD9A,0,ei=0) for i in range(5)];same(x,state(),'busy program is left alone');poke(0xF3F8,0xF0);ready();req(49);same(x,state(),'waiting request is done later')
    # other keys do nothing
    x=state();hook(K,49);hook(K,50);hook(K,20);hook(K,49);same(x,state(),'other keys')
    # F1 copies too, waiting or at once, and is hidden from the program. F5 is not ours. Nothing is copied without a request
    dirty(4);x=state();hook(K,50);want(hook(K,53)==0xEEEE and z80.r[7]==49,'F1 is hidden from the program');same(x,state(),'F1 waits');m.sus=0;ready();same(x,state(),'F1 keeps this computer')
    dirty(6);y=state();now(49);same(x,state(),'F1 copies');now(49);same(y,state(),'swap back after F1');now(53);now(49);same(y,state(),'F1 twice copies at once')
    hook(K,50);want(hook(K,57)==0xEEEE and z80.r[7]==57,'F5 goes to the program');dirty(7);x=state();k=other()
    hook(0xFDC2,0);[hook(0xFD9A,0,ei=0) for i in range(1900)];same(x,state(),'no copy without a request');want(other()==k,'no copy without a request: other computer');intact('swap and copy')
    # retrieve: this computer becomes the other one, which stays as it is, also the second time
    dirty(3);good=state();now(48);same(good,state(),'save');kept=other()
    for i,k in enumerate((5,7)):
        dirty(k)
        if i:now(54)
        else:hook(K,50);want(hook(K,54)==0xEEEE and z80.r[7]==49,'F2 is hidden from the program');m.sus=1;ready()
        same(good,state(),'retrieve %d'%(i+1));want(other()==kept,'retrieve %d changed the saved computer'%(i+1))
        want([m.vr[j] for j in range(8)]==[0x60+j for j in range(8)],'VDP registers after retrieve');want(z80.SP==0xEFE0,'stack after retrieve')
    dirty(5);y=state();now(49);same(good,state(),'swap after retrieve');now(49);same(y,state(),'swap back after retrieve');intact('retrieve')
    want(second(),'second start behind another hook')
    if not small:
        # R after a reset: page 3 of this computer is new, the other computer is still there. Then damage part 2: R must refuse
        for bad in (0,1):
            if bad:m.seg[4][0x3980]^=255
            m.a8=m.p*0x55
            if m.p in exp:m.sub[m.p]=m.s*0x55
            for h in (0xFDCC,0xFD9A,0xFDC2,0xFFC0):poke(h,*[0xC9]*5)
            poke(0x3975+0xC000,*[0]*384);poke(0xFAFC,0x8D);poke(0,0xC3,3,0xF2);poke(5,0xC3,6,0xF0);poke(0x80,2,32,82,13);poke(0x100,*com)
            k=other();out.clear();z80.SP=0xEFF0;z80.PC=0x100;go({0});t=''.join(out)
            if bad:want('No second' in t and m[0xFDCC]==0xC9 and other()==k,'R with a damaged second computer');continue
            want('version 7.0' in t and other()==k,'R keeps the second computer');irq();z80.SP=0xEFE0;now(54);same(good,state(),'retrieve after R')
    want(not m.badw,'write to ROM');want(m.map==[3,2,1,0],'mapper pages');want(all(bytes(x)==y for x,y in zip(m.seg[8:],before[8:])),'extra RAM touched')
    want(not m.live,'interrupts on during a swap')
    if small:want(m.vram[16384:65536]!=m.vram[65536+16384:],'V option')
    return name,'; '.join(err) or None

def symbols(prn):
    sy={k:int(re.search(r'^\s+([0-9A-F]{4})\s+(?:[0-9A-F]+\s+)?(?:C\s+)?%s:'%k,prn,re.M)[1],16) for k in('PART2',)}
    for k in('TOP','TOP2'):sy[k]=int(re.search(r'^\s+([0-9A-F]{4})\s+(?:C\s+)?%s\s+EQU\s'%k,prn,re.M)[1],16)
    return sy
def main():
    com,lst,part=build.double_computer();sy={n:symbols(lst[n]) for n in('RAMP','RAMD')}
    for n,y in sy.items():print('%s: part 1: %d of 379 bytes, part 2: %d of 372'%(n,y['TOP']-0xF975,y['TOP2']-y['PART2']))
    # there is no disk here, so the part with disk keys is made to look like the one without: only swap, copy and retrieve
    d=bytearray(part['RAMD']);d[2]&=~2;loader=com['DC.COM'][:-2-sum(map(len,part.values()))]
    old=loader+part['RAMP']+part['RAMD']+part['VID']+b'\0\0' # with 256 KB DC.COM takes RAMN, which tools/test_openmsx.py tests
    jobs=[(k,v,old,sy['RAMP']) for k,v in OK.items()]+[(k,v,com['DC.COM'],None) for k,v in BAD.items()]+[(k+', video memory',v,com['DC.COM'],None) for k,v in VID.items()]
    jobs+=[(k+', with disk keys',v,loader+bytes(d)+b'\0\0',sy['RAMD']) for k,v in OK.items()];bad=0
    with ProcessPoolExecutor(min(6,os.cpu_count() or 2)) as ex:
        for n,e in ex.map(run,jobs):
            bad+=bool(e);print('FAIL' if e else 'ok  ',n,'- '+e if e else '',flush=True)
    sys.exit(bool(bad))
if __name__=='__main__':main()
