#!/usr/bin/env python3
"""Test the disk hotkeys of build/DC.COM in openMSX, with real 720 KB disk images.
usage: OPENMSX=... ROMS=... DOSDIR=... tools/test_disk.py [-v] [name filter]
Same environment as test_openmsx.py. The images are made here, in a temporary directory."""
import os,re,shutil,struct,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
here=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,here);sys.dont_write_bytecode=True
import test_openmsx as t
if not os.environ.get('DOSDIR'):sys.exit('Set DOSDIR')
SIZE=131072;read=lambda p:open(p,'rb').read()
def image(files,fat_busy=(),boot=True):
    """FAT12, 2 sectors in a cluster, data from sector 14. fat_busy: clusters marked as used"""
    bs=bytearray(512);bs[0:3]=b'\xeb\xfe\x90';bs[3:11]=b'DCTEST  ';struct.pack_into('<HBHBHHBHHHH',bs,11,512,2,1,2,112,1440,0xF9,3,9,2,0)
    if boot:
        F=0xC060;c=bytes([0xD0,0x31,0x1F,0xF5,0x11,F&255,F>>8,0x0E,0x0F,0xCD,0x7D,0xF3,0x3C,0xCA,0x22,0x40,0x11,0,1,0x0E,0x1A,0xCD,0x7D,0xF3,0x21,1,0,0x22,F+14&255,F>>8,0x21,0,0x3F,0x11,F&255,F>>8,0x0E,0x27,0xCD,0x7D,0xF3,0xC3,0,1])
        bs[0x1E:0x1E+len(c)]=c;bs[0x60:0x6C]=b'\0MSXDOS  SYS'
    fat=[0]*720;fat[:2]=[0xFF9,0xFFF];root=b'';data=bytearray(713*1024);n=2
    for name,b in files:
        k=(len(b)+1023)//1024;a,e=name.split('.')
        for i in range(k):fat[n+i]=n+i+1 if i<k-1 else 0xFFF
        root+=a.ljust(8).encode()+e.ljust(3).encode()+bytes([32])+b'\0'*10+struct.pack('<HHHI',0,(2026-1980)<<9|12<<5|23,n,len(b));data[(n-2)*1024:(n-2)*1024+len(b)]=b;n+=k
    for i in fat_busy:fat[i]=0xFFF
    f=b''.join(struct.pack('<I',fat[i]|fat[i+1]<<12)[:3] for i in range(0,720,2)).ljust(1536,b'\0')
    return bytes(bs)+f+f+root.ljust(3584,b'\0')+bytes(data)
def fat(d):return [(d[512+c*3//2]|d[513+c*3//2]<<8)>>(4 if c&1 else 0)&0xFFF for c in range(715)]
def chain(img,c): # the clusters of a file
    f=fat(img);l=[]
    while 2<=c<715 and len(l)<715:l.append(c);c=f[c]
    return l
def find(img,name): # (first sector, content) of a file
    a,e=name.split('.')
    for i in range(7*512,14*512,32):
        if img[i:i+11]==a.ljust(8).encode()+e.ljust(3).encode():
            c,z=struct.unpack_from('<HI',img,i+26);s=14+(c-2)*2;b=b''
            for c in chain(img,c):b+=img[(14+(c-2)*2)*512:(16+(c-2)*2)*512]
            return s,b[:z]
TCL=r'''
proc sleep {n} { # the sleeping computer: its screen, then its mapper pages 4 to 7
  set o [open "@D@/$n.mem" wb]; puts -nonewline $o [debug read_block VRAM 0x10000 0x10000]; puts -nonewline $o [debug read_block "Main RAM" 0x10000 0x10000]; close $o
  set o [open "@D@/$n.run" wb]; puts -nonewline $o [debug read_block VRAM 0 0x10000]; close $o
  file copy -force "@D@/a.dsk" "@D@/$n.dsk"
}
proc keyb {r m} { # GRAPH, then a key
  keymatrixdown 6 4; after time 0.15 {keymatrixup 6 4}; after time 0.3 "keymatrixdown $r $m"; after time 0.45 "keymatrixup $r $m"
}
proc busy {n} {log "=busy$n [expr {[debug read {VDP regs} 1]&64?0:1}]"}
proc cstop {} {keymatrixdown 6 2; keymatrixdown 7 16; after time 4 {keymatrixup 7 16; keymatrixup 6 2}}
'''
COPYK,SWAPK,RETR,SAVE,LOAD='keyb 6 1','keyb 6 2','keyb 6 64','keyb 6 128','keyb 7 1'
def run(name,machine,disk,steps,opt=''):
    d=tempfile.mkdtemp(prefix='dcdisk')
    try:
        os.makedirs(d+'/share/machines');os.makedirs(d+'/share/systemroms')
        for f in os.listdir(t.roms):
            if f.lower().endswith('.rom'):shutil.copyfile(os.path.join(t.roms,f),d+'/share/systemroms/'+f)
        twin=t.BIOS
        if machine=='twin':
            import hashlib
            for f in os.listdir(d+'/share/systemroms'):
                b=bytearray(read(d+'/share/systemroms/'+f))
                if hashlib.sha1(b).hexdigest()==t.BIOS:
                    a=((b[4]|b[5]<<8)+0x7E*8+15)&~15;b[a]^=0x10;twin=hashlib.sha1(b).hexdigest();open(d+'/share/systemroms/twin.rom','wb').write(b);break
            assert twin!=t.BIOS
        open(d+'/share/machines/DCT.xml','w').write({'ax':t.arabic,'phil':lambda:t.xml('3-2','3-0',128,'3-3'),'slot2':lambda:t.xml('2','3-0',256,'3-1'),'twin':lambda:t.xml('3-2','3-0',128,'3-3',bios=(twin,t.SUB)),'sony':lambda:t.xml('3-2','3-0',128,'3-3',bios=t.SONY)}[machine]())
        open(d+'/a.dsk','wb').write(disk);open(d+'/b.dsk','wb').write(image([('OTHER.TXT',bytes(range(256))*2000)],boot=False));open(d+'/c.dsk','wb').write(disk);os.chmod(d+'/c.dsk',0o444)
        h=lambda b:' '.join(str(x) for x in b)
        s=(t.TCL.replace('@INT@','').replace('@RDS@','').replace('@BDO@','').replace('@COM@','')+TCL).replace('@LOG@',d+'/log').replace('@D@',d)+'diska "%s/a.dsk"\n'%d
        now=0
        for w,a in [(20 if machine=='ax' else 14,'type "\\r"')]+steps:now+=w+0.6;s+='after time %.1f {%s}\n'%(now,a.replace('@D@',d))
        open(d+'/t.tcl','w').write(s)
        try:err=subprocess.run([t.exe,'-machine','DCT','-script',d+'/t.tcl'],env={**os.environ,'OPENMSX_HOME':d},capture_output=True,text=True,timeout=170).stderr
        except subprocess.TimeoutExpired:err='timeout'
        log=open(d+'/log').read() if os.path.exists(d+'/log') else ''
        out={f:read(d+'/'+f) for f in os.listdir(d) if f[-4:] in('.dsk','.mem','.run')}
        scr={m[1]:m[2] for m in re.finditer(r'^=(\w+)\n(.*?)^=end',log,re.S|re.M)}
        if '-v' in sys.argv:print('#####',name,err[-500:]);print(re.sub(r'\n\s*(?=\n)','',log))
        return err,log,out,scr
    finally:shutil.rmtree(d)
def same(a,b): # page 4 holds part 2, its variables and stack change while it runs
    return len(a)==len(b)==SIZE and not [i for i in range(SIZE) if a[i]!=b[i] and not 0x13975+0x170<=i<0x13AF0]
def same2(a,b): # as same, but part 2 may be another one
    return len(a)==len(b)==SIZE and not [i for i in range(SIZE) if a[i]!=b[i] and not 0x13975<=i<0x13AF0]
sq=lambda s:re.sub(r'\s+','',s or '')
val=lambda s:(re.findall(r'<\s*(-?\d+)\s*>',s or '') or [None])[-1]
def files():return [(n,read(os.path.join(os.environ['DOSDIR'],n))) for n in('MSXDOS.SYS','COMMAND.COM')]+[('DC.COM',read(here+'/../build/DC.COM'))]
def full(a): # save, load, restart, load again
    name,machine,opt=a;bad=[]
    def want(c,x):
        if not c:bad.append(x)
    A='say {?"<";A;">"}';mode='SCREEN 2:LINE(0,0)-(255,191),%d:GOTO 10'
    steps=[(5,'say {DC GAME.DC%s}'%opt),(30,'scr start'),(0,'sleep new'),(0,'say BASIC'),(12,'say A=31'),(2,COPYK),(8,'say {?"HERE"}'),(3,SAVE),(3,'busy 1'),(22,'busy 2'),(0,'sleep saved'),
     (0,'say A=32'),(2,COPYK),(8,'say A=33'),(2,'sleep other'),(0,LOAD),(25,'sleep loaded'),(0,A),(3,'scr kept'),(0,RETR),(8,A),(3,'scr retr'),
     # a program that never waits for a key: press twice
     (0,'say NEW'),(2,'say {10 A=41:SCREEN 2:LINE(0,0)-(255,191),8,BF}'),(5,'say {20 IF INKEY$<>"Z" THEN 20}'),(4,'say {30 A=A+1:LINE(0,0)-(255,191),3,BF}'),(5,'say {40 GOTO 40}'),(3,'say RUN'),(8,COPYK),(1,COPYK),(8,SAVE),(1,SAVE),(25,'sleep game'),(0,'type Z'),(6,'sleep dead'),(0,'reset'),
     (20 if machine=='ax' else 14,'type "\\r"'),(5,'say {DC GAME.DC%s}'%opt),(9,'scr again'),(0,'say {REM NEW DAY}'),(3,LOAD),(25,'sleep day2'),(0,SWAPK),(9,'sleep back'),(0,SWAPK),(1,SWAPK),(9,'scr dos'),(0,'say DIR'),(6,'scr dir'),(0,'fin')]
    err,log,o,s=run(name,machine,image(files()),steps)
    want('=done' in log,'did not finish '+err[-300:])
    if bad:return name,bad
    X=lambda n:(find(o[n+'.dsk'],'GAME.DC') or (0,b''))[1]
    want('version6.0' in sq(s.get('start')),'start message');want(same(X('new'),o['new.mem']),'a new file holds the other computer')
    want(o['new.dsk'][14*512:14*512+len(files()[0][1])]==files()[0][1],'other files on the disk')
    want('=busy1 1' in log and '=busy2 0' in log,'screen off only while saving')
    want(same(X('saved'),o['saved.mem']) and not same(X('saved'),X('new')),'the file holds the other computer');want(X('other')==X('saved'),'nothing is written without a save')
    want(not same(o['other.mem'],o['saved.mem']),'test: the other computer was changed');want(same(o['loaded.mem'],X('saved')),'load');want(o['loaded.dsk']==o['saved.dsk'],'load does not write')
    want(val(s.get('kept'))=='33','load leaves this computer alone: %s'%val(s.get('kept')));want(val(s.get('retr'))=='31','retrieve after load: %s'%val(s.get('retr')))
    want(same(X('game'),o['game.mem']),'save from a program that does not wait for keys');want(o['dead.run'][:6144]!=o['game.run'][:6144] or o['dead.run'][8192:14336]!=o['game.run'][8192:14336],'test: the picture was changed')
    want('version6.0' in sq(s.get('again')) and o['day2.dsk']==o['game.dsk'],'an existing file is not written at the start');want(same(o['day2.mem'],X('game')),'load after a restart')
    want(o['back.run'][:16384]==o['game.run'][:16384],'the picture after a restart');want('NEWDAY' in sq(s.get('dos')),'back in DOS');want('GAMEDC' in sq(s.get('dir')),'DIR afterwards')
    return name,bad
def trouble(a): # disks that must not be touched
    name,machine=a;bad=[]
    def want(c,x):
        if not c:bad.append(x)
    f=files();steps=[(5,'say DC'),(9,'scr start'),(0,SAVE),(6,'sleep nofile'),(0,LOAD),(6,'sleep nofile2'),(0,'type "\\r\\r"'),(6,'say {DC GAME.DC}'),(30,'scr set'),(0,'sleep set'),
     (0,'diska "@D@/b.dsk"'),(1,SAVE),(9,LOAD),(9,'sleep wrong'),(0,'diska eject'),(1,SAVE),(12,LOAD),(12,'sleep none'),(0,'say {REM ALIVE}'),(3,'scr alive'),
     (0,'diska "@D@/a.dsk"'),(1,'say {DC DC.COM}'),(8,'scr foreign'),(0,'say {DC TWO.DC}'),(30,'scr two'),(0,'sleep two'),(0,'say {DC GAME.DC}'),(8,'scr one'),(0,COPYK),(8,SAVE),(30,'sleep one'),(0,'fin')]
    err,log,o,s=run(name,machine,image(f),steps)
    want('=done' in log,'did not finish '+err[-300:])
    if bad:return name,bad
    b=image([('OTHER.TXT',bytes(range(256))*2000)],boot=False);a=image(f)
    want(o['nofile.dsk']==a and o['nofile2.dsk']==a and same(o['nofile.mem'],o['nofile2.mem']),'hotkeys without a file do nothing')
    want('version6.0' in sq(s.get('set')) and find(o['set.dsk'],'GAME.DC'),'set a file when installed')
    want(o['b.dsk']==b,'the wrong disk was written');want(same(o['wrong.mem'],o['set.mem']),'the wrong disk changed the other computer');want(same(o['none.mem'],o['set.mem']),'no disk changed the other computer');want('ALIVE' in sq(s.get('alive')),'DOS goes on')
    want('notfromthisversion' in sq(s.get('foreign')) and find(o['two.dsk'],'DC.COM')[1]==f[2][1],'a foreign file is refused')
    want('Fileisset' in sq(s.get('two')) and find(o['two.dsk'],'TWO.DC') and find(o['two.dsk'],'GAME.DC')==find(o['set.dsk'],'GAME.DC'),'second file')
    want(o['one.dsk']!=o['two.dsk'] and find(o['one.dsk'],'TWO.DC')==find(o['two.dsk'],'TWO.DC'),'back to the first file');return name,bad
def later(a): # start without disk keys, add them later: computer 2 stays, and its hooks still work. Then a restart with R, without and with them
    name,machine,opt=a;bad=[]
    def want(c,x):
        if not c:bad.append(x)
    A='say {?"<";A;">"}';w=20 if machine=='ax' else 14
    steps=[(5,'say {DC%s}'%opt),(9,'scr start'),(0,SWAPK),(8,'say BASIC'),(12,'say A=22'),(2,SWAPK),(8,'sleep before'),(0,'say {DC GAME.DC}'),(30,'scr set'),(0,'sleep after'),
     (0,SWAPK),(8,A),(3,'scr two'),(0,'say A=23'),(2,SAVE),(25,'sleep dos'),(0,SWAPK),(8,'say DIR'),(6,'scr dir'),(0,SAVE),(25,'sleep two'),(0,'say {DC NEXT.DC}'),(30,'scr next'),(0,'sleep next'),
     (0,'reset'),(w,'type "\\r"'),(5,'say {DC R%s}'%opt),(9,'scr r'),(0,'sleep r'),(0,SWAPK),(8,A),(3,'scr r2'),(0,'say A=24'),(2,SWAPK),(8,'say {DC GAME.DC}'),(12,'scr r3'),(0,LOAD),(25,RETR),(8,A),(3,'scr r4'),(0,'fin')]
    err,log,o,s=run(name,machine,image(files()),steps)
    want('=done' in log,'did not finish '+err[-300:])
    if bad:return name,bad
    X=lambda n,f='GAME.DC':(find(o[n+'.dsk'],f) or (0,b''))[1]
    want('version6.0' in sq(s.get('start')) and '<F3>' not in sq(s.get('start')),'start without disk keys');want('<F3>' in sq(s.get('set')),'disk keys added')
    want(same2(o['before.mem'],o['after.mem']),'adding the disk keys changed computer 2');want(same(X('after'),o['after.mem']),'new file')
    want(val(s.get('two'))=='22','computer 2 goes on');want(same(X('dos'),o['dos.mem']) and not same(X('dos'),X('after')),'save from computer 2');want('GAMEDC' in sq(s.get('dir')),'computer 1 goes on')
    want(same(X('two'),o['two.mem']),'save from computer 1');want('Fileisset' in sq(s.get('next')) and same(X('next','NEXT.DC'),o['next.mem']) and X('next')==X('two'),'another file')
    want('version6.0' in sq(s.get('r')) and '<F3>' not in sq(s.get('r')) and same2(o['r.mem'],o['next.mem']),'R without disk keys keeps computer 2');want(val(s.get('r2'))=='23','computer 2 after R: %s'%val(s.get('r2')))
    want('<F3>' in sq(s.get('r3')),'disk keys after R');want(val(s.get('r4'))=='23','load after R: %s'%val(s.get('r4')));return name,bad
def refuse(a): # not enough space, or not in one piece
    name,machine,busy,text=a;bad=[];f=files();disk=image(f,busy)
    err,log,o,s=run(name,machine,disk,[(5,'say {DC GAME.DC}'),(20,'scr start'),(0,'sleep end'),(0,'say DIR'),(6,'scr dir'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    if sq(text) not in sq(s.get('start')):bad.append('message')
    if find(o['end.dsk'],'GAME.DC'):bad.append('the file was left on the disk')
    if o['end.dsk'][512:7*512]!=disk[512:7*512]:bad.append('the FAT was changed')
    if 'version6.0' in sq(s.get('start')):bad.append('installed anyway')
    return name,bad
def protect(a): # write-protected: waits, CTRL+STOP gives up, nothing is lost
    name,machine=a;bad=[]
    err,log,o,s=run(name,machine,image(files()),[(5,'say {DC GAME.DC}'),(30,'busy 0'),(0,'sleep a'),(0,'file copy -force "@D@/a.dsk" "@D@/p.dsk"; file attributes "@D@/p.dsk" -permissions 0444; diska "@D@/p.dsk"'),(1,SAVE),(12,'busy 1'),(0,'cstop'),(9,'busy 2'),(0,'sleep b'),(0,'say {REM ALIVE}'),(3,'scr alive'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    if '=busy1 1' not in log:bad.append('does not wait')
    if '=busy2 0' not in log:bad.append('CTRL+STOP does not end it')
    if not same(o['a.mem'],o['b.mem']):bad.append('the other computer changed')
    if 'ALIVE' not in sq(s.get('alive')):bad.append('DOS goes on')
    return name,bad
def removed(a): # the disk is taken out in the middle of a save and of a load, and put back: both must finish correctly
    name,machine=a;bad=[]
    err,log,o,s=run(name,machine,image(files()),[(5,'say {DC GAME.DC}'),(30,'say BASIC'),(12,'say A=5'),(2,COPYK),(9,SAVE),(3,'diska eject'),(5,'busy 1'),(0,'diska "@D@/a.dsk"'),(30,'busy 2'),(0,'sleep a'),(0,'say A=6'),(2,COPYK),(9,LOAD),(3,'diska eject'),(5,'busy 3'),(0,'diska "@D@/a.dsk"'),(30,'sleep b'),(0,RETR),(8,'say {?"<";A;">"}'),(3,'scr val'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    if '=busy1 1' not in log or '=busy2 0' not in log or '=busy3 1' not in log:bad.append('does not wait for the disk')
    if not same(find(o['a.dsk'],'GAME.DC')[1],o['a.mem']):bad.append('the file is damaged')
    if not same(o['b.mem'],find(o['b.dsk'],'GAME.DC')[1]) or val(s.get('val'))!='5':bad.append('load is damaged: %s'%val(s.get('val')))
    return name,bad
def version(a): # a file of another version, or made with the V option: refused, and not changed
    name,machine,mark=a;bad=[]
    x=bytearray(SIZE);x[0x13975:0x13977]=mark;disk=image(files()+[('V.DC',bytes(x))])
    err,log,o,s=run(name,machine,disk,[(5,'say {DC V.DC}'),(12,'scr start'),(0,'say DC'),(9,'say {DC V.DC}'),(9,'scr later'),(0,SAVE),(9,'sleep end'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    if 'notfromthisversion' not in sq(s.get('start')) or 'notfromthisversion' not in sq(s.get('later')).split('V.DC')[-1]:bad.append('message')
    if o['end.dsk']!=disk:bad.append('the disk was changed')
    return name,bad
def moved(a): # a file made on one machine is refused on another one, and still works on the first
    name,machine,others,opt=a if len(a)==4 else (*a,'');bad=[]
    err,log,o,s=run(name,machine,image(files()),[(5,'say {DC GAME.DC}'),(30,'scr start'),(0,'sleep end'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    disk=o['end.dsk'];f=find(disk,'GAME.DC')
    if not f or f[1][0x13975]&0xE1!=0x61:return name,['no file']
    for m in (machine,*others):
        err,log,o,s=run(name,m,disk,[(5,'say {DC GAME.DC%s}'%opt),(12,'scr start'),(0,'sleep end'),(0,'fin')]);x='fromanothermachine' in sq(s.get('start'))
        if '=done' not in log:bad.append(m+' did not finish '+err[-300:]);continue
        if x!=(m!=machine) or (m==machine)!=('version6.0' in sq(s.get('start'))):bad.append('%s: %s'%(m,sq(s.get('start'))[-120:]))
        if o['end.dsk']!=disk:bad.append(m+': the disk was changed')
    return name,bad
def gaps(a): # free space in several places: the file takes the fewest pieces possible, and nothing else changes
    name,machine,free,pieces=a;bad=[];free=set(free);used=sum((len(b)+1023)//1024 for n,b in files())
    disk=image(files(),[c for c in range(2+used,715) if c not in free])
    err,log,o,s=run(name,machine,disk,[(5,'say {DC GAME.DC}'),(40,'scr start'),(0,'sleep end'),(0,COPYK),(8,SAVE),(30,'sleep save'),(0,LOAD),(30,'sleep load'),(0,'say DIR'),(6,'scr dir'),(0,'fin')])
    if '=done' not in log:return name,['did not finish '+err[-300:]]
    f=find(o['end.dsk'],'GAME.DC')
    if not f:return name,['no file: '+sq(s.get('start'))[-80:]]
    if not same(f[1],o['end.mem']) or not same(find(o['save.dsk'],'GAME.DC')[1],o['save.mem']) or not same(o['load.mem'],find(o['save.dsk'],'GAME.DC')[1]):bad.append('contents')
    if 'version6.0' not in sq(s.get('start')):bad.append('start message')
    a,b=fat(disk),fat(o['load.dsk']);l=chain(o['load.dsk'],(f[0]-14)//2+2);mine=set(l);n=1+sum(y!=x+1 for x,y in zip(l,l[1:]))
    if not mine<=free:bad.append('used clusters were taken')
    if len(mine)!=128 or n!=pieces:bad.append('%d clusters in %d pieces'%(len(mine),n))
    if any(a[i]!=b[i] for i in range(715) if i not in mine):bad.append('clusters of other files or of the gaps changed')
    if o['load.dsk'][512:4*512]!=o['load.dsk'][4*512:7*512]:bad.append('the two FATs differ')
    if any(disk[(14+(i-2)*2)*512:(16+(i-2)*2)*512]!=o['load.dsk'][(14+(i-2)*2)*512:(16+(i-2)*2)*512] for i in range(2,715) if i not in free):bad.append('other files changed')
    if [e for e in range(7*512,14*512,32) if o['load.dsk'][e] not in(0,0xE5) and disk[e:e+32]!=o['load.dsk'][e:e+32] and o['load.dsk'][e:e+11]!=b'GAME    DC ']:bad.append('another file is left in the directory')
    return name,bad
def forced(a): # F: a file from another machine is loaded and saved, keeps its own ID, and other files can follow
    name,maker,machine,swap=a;bad=[]
    def want(c,x):
        if not c:bad.append(x)
    err,log,o,s=run(name,maker,image(files()),[(5,'say {ECHO1}'),(3,'say {DC GAME.DC}'),(30,'sleep end'),(0,'fin')])
    disk=o.get('end.dsk',b'');f=find(disk,'GAME.DC')
    if not f:return name,['no file '+err[-300:]]
    G=lambda n,x='GAME.DC':(find(o[n+'.dsk'],x) or (0,b''))[1]
    for first,cmd in (('','DC GAME.DC F'),('DC','DC F GAME.DC')):
        st=([(5,'say DC'),(12,'say {%s}'%cmd)] if first else [(5,'say {%s}'%cmd)])+[(12,'scr start'),(0,'sleep inst'),(0,LOAD),(30,'sleep load')]
        if swap:st+=[(0,SWAPK),(9,'say {DIR GAME.DC}'),(9,'scr other'),(0,'sleep swap'),(0,SWAPK),(9,'say VER'),(5,'scr own')]
        st+=[(0,COPYK),(9,SAVE),(30,'sleep save'),(0,LOAD),(30,'sleep again'),(0,'say {DC NEW.DC}'),(30,'scr new'),(0,'sleep new'),(0,'say {DC GAME.DC}'),(12,'scr refused'),(0,'fin')]
        err,log,o,s=run(name,machine,disk,st);w=cmd+(' after DC' if first else '')+': '
        if '=done' not in log:bad.append(w+'did not finish '+err[-300:]);continue
        want('anothermachine' not in sq(s.get('start')),w+'refused');want(o['inst.dsk']==disk,w+'the file was changed at the start')
        want(same(o['load.mem'],f[1]) and o['load.dsk']==disk,w+'load')
        if swap:want(o['swap.dsk']==disk,w+'the loaded computer wrote to the file')
        if swap:want('GAMEDC' in sq(s.get('other')),w+'the loaded computer does not run');want('VER' in sq(s.get('own')),w+'own computer after the swap')
        want(same(G('save'),o['save.mem']) and G('save')!=f[1],w+'save');want(G('save')[0x13975:0x13977]==f[1][0x13975:0x13977],w+'the ID of the file changed')
        want(same(o['again.mem'],G('save')),w+'load after save')
        want(same(G('new','NEW.DC'),o['new.mem']) and G('new','NEW.DC')[0x13976:0x13977]!=f[1][0x13976:0x13977],w+'new file');want('anothermachine' in sq(s.get('refused')).split('DCGAME.DC')[-1],w+'accepted without F')
    return name,bad
if __name__=='__main__':
    flt=[x for x in sys.argv[1:] if x!='-v'];ax=os.path.exists(os.path.join(t.roms,'ax350ii_arabic.rom'));used=sum((len(b)+1023)//1024 for n,b in files())
    R=lambda *x:[c for a,b in x for c in range(a,b)]
    FL=R((533,538),(541,544),(552,556),(563,567),(583,715)) # a real floppy
    J=[(gaps,('Gaps before the free piece','phil',FL,1)),(gaps,('Gaps, exactly 128 KB in the middle, more after it','phil',R((100,101),(110,230),(300,428),(500,600)),1)),(gaps,('Gaps, every second cluster','phil',list(range(60,560,2))+R((580,715)),1)),
     (gaps,('Pieces: 59, 59 and 10','phil',[c for c in range(60,714) if c%60],3)),(gaps,('Pieces: 80 and 48 after small gaps','phil',list(range(60,100,3))+R((200,280),(400,448)),2)),
     (gaps,('Pieces: 8, not ending with a block','phil',R(*[(100+i*40,100+i*40+n) for i,n in enumerate((1,15,17,3,33,31,27,1))]),8)),
     (full,('Save, load and restart, RAM 3-2, disk 3-3','phil','')),(full,('Save, load and restart, V option','phil',' V')),(full,('Save, load and restart, RAM 2, disk 3-1','slot2','')),
     (trouble,('Wrong disk, no disk, foreign file','phil')),(protect,('Write protection','phil')),(removed,('Disk removed while saving and loading','phil')),(version,('File of another version','phil',b'\x5D\x37')),(version,('File with the V option','phil',b'\xFD\x37')),(forced,('F: almost the same machine','phil','twin',True)),(forced,('F: other machine, same slots','phil','sony',False)),(moved,('F: other slots','phil',['slot2'],' F')),(moved,('File from another machine','phil',['sony','slot2','twin']+['ax']*ax)),(later,('Disk keys added later','phil','')),(later,('Disk keys added later, V option','phil',' V')),
     (refuse,('Fragmented disk','phil',range(24,715,16),'too many pieces')),(refuse,('Full disk','phil',range(100,714),'128 KB of free space'))]
    if ax:J+=[(gaps,('Gaps before the free piece, Yamaha AX350II','ax',FL,1)),(gaps,('Pieces: 8, Yamaha AX350II','ax',R(*[(100+i*40,100+i*40+n) for i,n in enumerate((5,16,7,30,33,2,34,1))]),8)),(later,('Disk keys added later, Yamaha AX350II','ax','')),(full,('Save, load and restart, Yamaha AX350II','ax','')),(trouble,('Wrong disk, no disk, foreign file, Yamaha AX350II','ax')),(protect,('Write protection, Yamaha AX350II','ax')),(removed,('Disk removed while saving and loading, Yamaha AX350II','ax')),(moved,('File from a Yamaha AX350II','ax',['phil','sony']))]
    J=[j for j in J if not flt or flt[0] in j[1][0]];n=0
    with ThreadPoolExecutor(4) as ex:
        for name,bad in ex.map(lambda j:j[0](j[1]),J):n+=bool(bad);print('FAIL' if bad else 'ok  ',name,'; '.join(bad),flush=True)
    sys.exit(bool(n))
