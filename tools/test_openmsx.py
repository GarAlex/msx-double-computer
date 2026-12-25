#!/usr/bin/env python3
"""Run build/DC.COM and build/DCV.COM in openMSX with a real Philips NMS 8250 BIOS.
usage: OPENMSX=/path/to/openmsx ROMS=/dir/with/system/roms tools/test_openmsx.py [name filter]
If ROMS has ax350ii_basic-bios2, _msx2sub, _arabic and _disk.rom, a Yamaha AX350II is tested too.
BASIC cases: no disk ROM needed. All pages are set to RAM and small stand-ins for the
MSX-DOS entry points are put in place.
DOSDIR=directory with MSXDOS.SYS and COMMAND.COM: a real MSX-DOS session (RAM in 3-2).
DOSSYS=an MSXDOS.SYS file: real MSX-DOS on several layouts, with DC.COM started in place
of the shell. Both need a WD2793 disk ROM called DISK.ROM in ROMS. If ROMS has the Sony
HB-F900 main and sub ROM, the DOSSYS cases run with that BIOS too."""
import hashlib,os,re,shutil,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
here=os.path.dirname(os.path.abspath(__file__))
exe=os.environ.get('OPENMSX') or sys.exit('Set OPENMSX');roms=os.environ.get('ROMS') or sys.exit('Set ROMS')
read=lambda n:open(here+'/../build/'+n,'rb').read()
com=read('DC.COM')
BIOS='6103b39f1e38d1aa2d84b1c3219c44f1abb5436e';SUB='5c1f9c7fb655e43d38e5dd1fcc6b942b2ff68b02'
# name: (RAM slot, sub-ROM slot, RAM KB)
CASES={'3-2 as in the NMS 8250':('3-2','3-0',128),'3-3 as in the Sony HB-F700':('3-3','3-0',256),'3-1 as in the Sony HB-F900':('3-1','3-0',256),
 '3-0':('3-0','3-1',128),'2, not expanded':('2','3-0',128),'1-2, expanded cartridge slot':('1-2','3-0',512),'3-2, only 64 KB':('3-2','3-0',64),'2, no mapper':('2','3-0',0)}
DOS={'MSX-DOS session, RAM 3-2, disk 3-3':('3-2','3-0',128,'3-3','session')}
SHELL={'MSX-DOS, RAM 3-2, disk 3-3':('3-2','3-0',128,'3-3','shell'),'MSX-DOS, RAM 3-3, disk 3-1':('3-3','3-0',256,'3-1','shell'),
 'MSX-DOS, RAM 3-1, disk 3-2':('3-1','3-0',256,'3-2','shell'),'MSX-DOS, RAM 2 not expanded, disk 3-1':('2','3-0',128,'3-1','shell')}
SONY=('0081ea0d25bc5cd8d70b60ad8cfdc7307812c0fd','0fbd45ef3dd7bb82d4c31f1947884f411f1ca344')
MSX2P=('e2fbd56e42da637609d23ae9df9efd1b4241b18a','fe0254cbfc11405b79e7c86c7769bd6322b04995') # any MSX2+ main and sub ROM will do
MSX1=('409e82adac40f6bdd18eb6c84e8b2fbdc7fb5498',None) # an MSX1 main ROM
# DCV.COM: 64 KB of RAM; 0 = RAM without a mapper
VCASES={'DCV 3-2':('3-2','3-0',64),'DCV 3-3, no mapper':('3-3','3-0',0),'DCV 2, not expanded, no mapper':('2','3-0',0),'DCV 1-2':('1-2','3-0',64),'DCV with 128 KB of RAM':('3-2','3-0',128),
 'DCV with damaged part 2':('3-2','3-0',64,None,'damage'),'DCV SCREEN modes':('3-2','3-0',64,None,'modes'),'DCV V SCREEN modes':('3-2','3-0',64,None,'modes')}
VDOS={'DCV MSX-DOS session, RAM 3-2':('3-2','3-0',64,'3-3','session'),'DCV MSX-DOS session, RAM 3-0, no mapper':('3-0','3-1',0,'3-2','session'),
 'DCV MSX-DOS session, RAM 2':('2','3-0',0,'3-1','session')}
def xml(ram,sub,kb,fdc=None,kind=None,bios=(BIOS,SUB)):
    rom=lambda i,s,z:'<ROM id="%s"><mem base="0x0000" size="%s"/><rom><sha1>%s</sha1></rom></ROM>'%(i,z,s)
    t={('0',None):rom('BIOS',bios[0],'0x8000')}
    k=lambda s:tuple(s.split('-')) if '-' in s else (s,None)
    if bios[1]:t[k(sub)]=rom('Sub ROM',bios[1],'0x10000')
    t[k(ram)]='<MemoryMapper id="Main RAM"><mem base="0x0000" size="0x10000"/><size>%d</size></MemoryMapper>'%kb if kb else '<RAM id="Main RAM"><mem base="0x0000" size="0x10000"/></RAM>'
    if fdc:
        sha=hashlib.sha1(open(os.path.join(roms,'DISK.ROM'),'rb').read()).hexdigest()
        t[k(fdc)]='<WD2793 id="FDC"><connectionstyle>Philips</connectionstyle><mem base="0x0000" size="0x10000"/><rom_visibility base="0x4000" size="0x4000"/><rom><sha1>%s</sha1></rom><drives>1</drives></WD2793>'%sha
    o=''
    for p in '0123':
        body=''.join(v if s is None else '<secondary slot="%s">%s</secondary>'%(s,v) for (q,s),v in sorted(t.items(),key=str) if q==p)
        o+='<primary slot="%s">%s</primary>'%(p,body) if body else '<primary external="true" slot="%s"/>'%p
    return '''<?xml version="1.0"?><!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'><msxconfig><info><manufacturer>Test</manufacturer><code>DC</code><release_year>1986</release_year><description>t</description><type>MSX2</type><region>eu</region></info><MapperReadBackBits>largest</MapperReadBackBits><devices>'''+o+'''
<PPI id="ppi"><io base="0xA8" num="4"/><sound><volume>16000</volume></sound><keyboard_type>int</keyboard_type><has_keypad>true</has_keypad><key_ghosting_sgc_protected>true</key_ghosting_sgc_protected><code_kana_locks>false</code_kana_locks><graph_locks>false</graph_locks></PPI>
<VDP id="VDP"><io base="0x98" num="4" type="O"/><io base="0x98" num="2" type="I"/><version>V9938</version><vram>128</vram></VDP>
<PSG id="PSG"><type>YM2149</type><io base="0xA0" num="4" type="IO"/><sound><volume>21000</volume></sound></PSG>
<RTC id="Real time clock"><io base="0xB4" num="2" type="O"/><io base="0xB5" num="1" type="I"/><sramname>t.cmos</sramname></RTC></devices></msxconfig>'''.replace('V9938','V9958' if bios==MSX2P else 'V9938').replace('>int<','>jp_ansi<' if bios==MSX2P else '>int<')
def msx1(x): # 16 KB of video memory, no clock
    x=x.replace('<version>V9938</version><vram>128</vram>','<version>TMS9929A</version><vram>16</vram>').replace('msxconfig2','msxconfig2').replace('<type>MSX2</type>','<type>MSX</type>')
    return re.sub(r'<RTC.*?</RTC>','',x,flags=re.S).replace('num="4" type="O"/><io base="0x98" num="2" type="I"/><version>TMS','num="2" type="IO"/><version>TMS')
def arabic(): # Yamaha AX350II: slot 0 expanded with an Arabic ROM in 0-1, sub ROM and disk in 3-1, RAM in 3-2
    f=lambda n:hashlib.sha1(open(os.path.join(roms,n+'.rom'),'rb').read()).hexdigest()
    x=xml('3-2','3-1',128,None,None,(f('ax350ii_basic-bios2'),f('ax350ii_msx2sub')))
    x=x.replace('<primary slot="0">','<primary slot="0"><secondary slot="0">',1)
    x=x.replace('</primary>','</secondary><secondary slot="1"><ROM id="Arabic"><mem base="0x4000" size="0x8000"/><rom><sha1>%s</sha1></rom></ROM></secondary></primary>'%f('ax350ii_arabic'),1)
    i=x.index('</ROM>',x.index('Sub ROM'))+6;x=x[:i].replace('id="Sub ROM"><mem base="0x0000" size="0x10000"/>','id="Sub ROM"><mem base="0x0000" size="0x4000"/>')+x[i:];i=x.index('</ROM>',x.index('Sub ROM'))+6
    return x[:i]+'<WD2793 id="FDC"><connectionstyle>National</connectionstyle><mem base="0x4000" size="0x8000"/><rom_visibility base="0x4000" size="0x4000"/><rom><sha1>%s</sha1></rom><drives>1</drives></WD2793>'%f('ax350ii_disk')+x[i:]
def shell(com): # DC.COM, then echo typed keys instead of returning to DOS
    b=bytearray(com);i=b.index(b'\x0e\x09\xcd\x05\x00\xc3\x00\x00');n=0x100+len(b)
    b[i+5:i+8]=bytes([0xC3,n&255,n>>8]);b+=bytes([0xFB,0x0E,1,0xCD,5,0,0xC3,n&255,n>>8]);m=0x100+len(b)
    first=bytes(b[:3]);assert first[0]==0x21;b[:3]=bytes([0xC3,m&255,m>>8]) # LD HL,INFO
    return bytes(b)+bytes([0xED,0x7B,6,0])+first+bytes([0xC3,3,1]) # a shell sets its own stack
def jr(b,at,to):b[at]=(to-at-1)&255
INT=bytes.fromhex('F5DBA8F5E6FCD3A8CD3800F3F1D3A8F1FBC9')
RDS=bytes.fromhex('C547DBA8F5E6FCD3A878CD0C0047F1D3A878C1C9')
BDO=bytearray.fromhex('1A13FE24C84FDBA8F5E6FCD3A879D5FBCDA200D1F1D3A81800');jr(BDO,len(BDO)-1,0)
STEPS=[ # wait, action
 (12,'install'),(14,'scr start'),(0,'say A=1'),(2,'key 0x02'),(7,'scr swap1'),
 (0,'say {5 A=22:SOUND 0,77}'),(3,'say {10 SCREEN 5:LINE(0,0)-(255,211),8,BF}'),(5,'say {20 GOTO 20}'),(3,'say RUN'),(5,'vdp two'),(0,'key 0x02'),(4,'vdp busy'),(0,'key 0x02'),
 (7,'scr back1'),(0,'vdp one'),(0,'say {?"<";A;">"}'),(3,'scr one'),(0,'key 0x02'),(7,'vdp two2'),(0,'stop'),(3,'say {?"<";A;">"}'),(3,'scr two'),
 (0,'key 0x02'),(7,'say A=7'),(2,'key 0x01'),(7,'say A=8'),(2,'key 0x02'),(7,'say {?"<";A;">"}'),(3,'scr copied'),(0,'key 0x02'),(7,'say {?"<";A;">"}'),(3,'scr kept'),
 (0,'say A=10'),(2,'key 0x02'),(7,'say {?"<";A;">"}'),(3,'scr other'),(0,'key 0x02'),(7,'say {?"<";A;">"}'),(3,'scr last'),(0,'fin')]
# save A=31, change it, retrieve, change it again, retrieve again; then the same from a program that never waits for a key
RSTEPS=[(0,'say A=31'),(2,'key 0x20'),(7,'say A=32'),(2,'key 0x40'),(7,'say {?"<";A;">"}'),(3,'scr retr1'),(0,'say A=33'),(2,'key 0x40'),(7,'say {?"<";A;">"}'),(3,'scr retr2'),
 (0,'say NEW'),(2,'say {10 A=41:SCREEN 5:LINE(0,0)-(255,211),8,BF}'),(5,'say {20 IF INKEY$<>"Z" THEN 20}'),(4,'say {30 A=A+1:LINE(0,0)-(255,211),3,BF}'),(5,'say {40 GOTO 40}'),(3,'say RUN'),(5,'key 0x01'),(1,'key 0x01'),(7,'vdp game1'),(0,'type Z'),(5,'vdp game2'),(0,'key 0x40'),(1,'key 0x40'),(7,'vdp game3'),(0,'stop'),(3,'say {?"<";A;">"}'),(3,'scr game'),(0,'fin')]
# DCV: a program overwrote part 2 in video memory. The keys must do nothing, also twice, and BASIC must go on
XSTEPS=[(12,'install'),(14,'say A=1'),(2,'debug write VRAM 0x1FA00 [expr {[debug read VRAM 0x1FA00]^1}]'),(0,'other')]+[x for k in(1,2,0x40) for x in((1,'key 0x%02X'%k),(1,'key 0x%02X'%k),(5,'other'))]+[(0,'say {?"<";A;">"}'),(3,'scr one'),(0,'fin')]
MSTEPS=[(12,'install'),(14,'other'),(0,'say {10 ON ERROR GOTO 90}'),(3,'say {20 FOR I=0 TO 12:K=0}'),(4,'say {30 SCREEN I}'),(3,'say {40 POKE &HD000+I,K:NEXT:SCREEN 0:END}'),
 (5,'say {90 K=ERR:RESUME 40}'),(4,'say RUN'),(15,'modes'),(0,'other'),(0,'say NEW'),(3,'other'),(0,'say {SCREEN 3+5}'),(4,'scr refused'),(0,'say {CLS:SCREEN ,2:PRINT "<";5;">"}'),(5,'scr comma'),(0,'other'),
 (0,'key 0x02'),(7,'say {CLS:PRINT "<";6;">"}'),(4,'scr two'),(0,'fin')]
SSTEPS=[(20,'scr start'),(0,'type one'),(2,'key 0x02'),(8,'scr two'),(0,'type second'),(2,'scr two2'),(0,'key 0x02'),(8,'type back'),(2,'scr one'),(0,'key 0x02'),(8,'scr two3'),(0,'fin')]
DSTEPS=[(14,'type "\\r"'),(4,'say DC'),(8,'scr start'),(0,'say FIRST'),(3,'key 0x02'),(8,'scr two'),(0,'say SECOND'),(3,'say {DIR}'),(5,'scr dir2'),
 (0,'say {COPY DC.COM NEW.COM}'),(8,'key 0x02'),(8,'scr one'),(0,'say {DIR}'),(5,'scr dir1'),(0,'say DC'),(5,'scr again'),(0,'fin')]
ASTEPS=[(20,'type "\\r"'),(5,'say DC'),(8,'scr start'),(0,'key 0x02'),(8,'other'),(0,'say BASIC'),(12,'say {?"<";5;">"}'),(4,'scr arabic'),(0,'other'),(0,'key 0x02'),(8,'say BACK'),(3,'scr back'),(0,'fin')]
# Yamaha AX350II: BASIC on both computers uses slot 0-1. CALL SYSTEM on one selects 0-0, the other must get 0-1 back
BSTEPS=[(20,'type "\\r"'),(5,'say DC'),(8,'say BASIC'),(12,'say A=77'),(3,'slt'),(0,'key 0x02'),(8,'say BASIC'),(12,'say {CALL SYSTEM}'),(8,'slt'),(0,'key 0x02'),(8,'slt'),(0,'say {?"<";A;">"}'),(3,'scr basic'),(0,'key 0x02'),(8,'slt'),(0,'say DIR'),(5,'scr dos'),(0,'fin')]
TCL=r'''
set renderer none
set throttle off
set mute on
set fh [open "@LOG@" w]
proc log {t} {global fh; puts $fh $t; flush $fh}
proc wr {a l} {foreach b $l {debug write memory $a $b; incr a}}
proc install {} {
  global bp
  set bp [debug set_bp 0xFDC2 {} doinstall]
  type " "
}
proc doinstall {} {
  global bp; debug remove_bp $bp
  set a8 [debug read ioports 0xA8]; set pp [expr {$a8>>6}]
  set ex [expr {[debug read memory [expr {0xFCC1+$pp}]]&128}]
  set ff [expr {[debug read memory 0xFFFF]^255}]
  log "BASIC: A8=[format %02X $a8] FFFF=[format %02X $ff] expanded=$ex DOSVER=[debug read memory 0xF313] MODE=[debug read memory 0xFAFC]"
  if {$ex} {debug write memory 0xFFFF [expr {($ff>>6)*0x55}]}
  debug write ioports 0xA8 [expr {$pp*0x55}]
  wr 0xD000 {@INT@}; wr 0xD020 {@RDS@}; wr 0xD040 {@BDO@}
  set e [list 0xF3 0x3E $ff]
  if {$ex} {lappend e 0x32 0xFF 0xFF}
  wr 0xD070 [concat $e 0x3E $a8 0xD3 0xA8 0xED 0x7B 0xB1 0xF6 0xFB 0xC3 0x9B 0x40]
  wr 0 {0xC3 0x70 0xD0}; wr 5 {0xC3 0x40 0xD0}; wr 12 {0xC3 0x20 0xD0}; wr 56 {0xC3 0 0xD0}
  wr 0x80 {0 13}; wr 0xF313 0
  wr 0x100 {@COM@}
  reg PC 0x100
}
proc scr {n} {log "=$n"; log [get_screen]; log "=end"}
proc vdp {n} {log "=vdp$n [debug read {VDP regs} 0] [debug read {PSG regs} 0] [debug read VRAM 100] [debug read VRAM 20000] [debug read VRAM 65636] [debug read ioports 0xA8]"}
proc other {} {binary scan [debug read_block VRAM 0x8000 0x18000] H* h; log "=other [zlib crc32 $h]"} ;# the sleeping computer
proc modes {} {set l {}; for {set i 0} {$i<13} {incr i} {lappend l [debug read memory [expr {0xD000+$i}]]}; log "=modes $l"}
proc slt {} { # the secondary slot register of slot 0
  set a [debug read ioports 0xA8]; debug write ioports 0xA8 [expr {$a&63}]; log "=slot0 [format %02X [expr {[debug read memory 0xFFFF]^255}]]"; debug write ioports 0xA8 $a
}
proc say {t} {type "$t\r"}
proc key {m} { # GRAPH, then the given key of row 6
  keymatrixdown 6 4
  after time 0.15 {keymatrixup 6 4}
  after time 0.3 "keymatrixdown 6 $m"
  after time 0.45 "keymatrixup 6 $m"
}
proc num {n} { # GRAPH, then a digit
  keymatrixdown 6 4
  after time 0.15 {keymatrixup 6 4}
  after time 0.3 "keymatrixdown [expr {$n/8}] [expr {1<<($n%8)}]"
  after time 0.45 "keymatrixup [expr {$n/8}] [expr {1<<($n%8)}]"
}
proc pic {n} {set r [debug read_block {VDP regs} 0 [expr {[debug size {VDP regs}]>24?24:[debug size {VDP regs}]}]]; binary scan $r H* h; log "=pic $n [zlib crc32 [debug read_block {physical VRAM} 0 [debug size {physical VRAM}]]] $h"}
proc stop {} {
  keymatrixdown 6 2; after time 0.1 {keymatrixdown 7 16}
  after time 0.3 {keymatrixup 7 16; keymatrixup 6 2}
}
proc fin {} {log "=vars [debug read memory 0xFDCC] [debug read memory 0xFAFC]"; log "=done"; exit}
'''
# several computers: each gets its own A and its own picture, SCREEN 8 and 7 use all 128 KB of video memory
def nsteps(n,one=False):
    t=[(12,'install'),(6+3*n,'scr start'),(0,'say A=1')]
    pic={2:(8,'LINE(0,0)-(255,211),28,BF'),3:(7,'LINE(0,0)-(511,211),9,BF'),4:(5,'LINE(0,0)-(255,211),5,BF'),5:(8,'LINE(0,0)-(255,211),224,BF'),6:(6,'LINE(0,0)-(511,211),2,BF')}
    for k in range(2,n+1):t+=[(2,'num %d'%k),(8,'say {5 A=%d}'%(k*11)),(3,'say {10 SCREEN %d:SET PAGE 1,1:CLS:%s:SET PAGE 0,0:%s}'%(pic[k][0],pic[k][1],pic[k][1]) if not one else 'say {10 SCREEN 2:LINE(0,0)-(255,191),%d,BF}'%(k+1)),(10,'say {20 I$=INPUT$(1):SCREEN 0}'),(5,'say RUN'),(6,'pic %d.a'%k)]
    t+=[(0,'num 1'),(8,'say {?"<";A;">"}'),(3,'scr c1')]
    for k in range(n,1,-1):t+=[(0,'num %d'%k),(8,'pic %d.b'%k)]
    for k in range(2,n+1):t+=[(0,'num %d'%k),(8,'type Z'),(3,'say {?"<";A;">"}'),(3,'scr c%d'%k)]
    # copy to the last one, change, retrieve; back; a number that does not exist
    t+=[(0,'num 1'),(8,'say A=71'),(2,'key 0x20'),(7,'say A=72'),(2,'key 0x40'),(7,'say {?"<";A;">"}'),(3,'scr retr'),(0,'key 0x02'),(8,'say {?"<";A;">"}'),(3,'scr copy'),(0,'key 0x02'),(8,'say A=73'),(2,'num %d'%(n+1)),(8,'num 1'),(2,'say {}'),(4,'say {?"<";A;">"}'),(3,'scr same')]
    return t+[(0,'fin')]
def run(it):
    name,cfg=it;ram,sub,kb=cfg[:3];kind=cfg[4] if len(cfg)>4 else None;dos=None if kind in('modes','damage','many','no') else kind;v=name.startswith('DCV');com=read('DCV.COM' if v else 'DC.COM');ver='version7.0'
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d+'/share/machines');os.makedirs(d+'/share/systemroms')
        for f in os.listdir(roms):
            if f.lower().endswith('.rom'):shutil.copyfile(os.path.join(roms,f),d+'/share/systemroms/'+f)
        open(d+'/share/machines/DCT.xml','w').write(arabic() if kind in('arabic','slot0') else msx1(xml(*cfg[:6])) if len(cfg)>5 and cfg[5]==MSX1 else xml(*cfg[:6]))
        h=lambda b:' '.join(str(x) for x in b)
        t=TCL.replace('@LOG@',d+'/log').replace('@INT@',h(INT)).replace('@RDS@',h(RDS)).replace('@BDO@',h(BDO)).replace('@COM@',h(com))
        if kind=='many':t=t.replace('wr 0x80 {0 13}','wr 0x80 {2 32 %d 13}'%(48+cfg[6]))
        if name.startswith('MSX1'):t+='set ::mb [debug set_bp 1 {} {debug remove_bp $::mb; foreach {a b} {0xFC 3 0xFD 2 0xFE 1 0xFF 0} {debug write ioports $a $b}; log mapper}]\n' # an MSX1 BIOS does not, the cartridge has to
        if name.startswith('DCV V'):t=t.replace('wr 0x80 {0 13}','wr 0x80 {2 32 86 13}')
        if dos:
            os.mkdir(d+'/disk');t+='diska {%s/disk}\n'%d
            if dos in('session','arabic','slot0'):
                for f in('MSXDOS.SYS','COMMAND.COM'):shutil.copyfile(os.path.join(os.environ['DOSDIR'],f),d+'/disk/'+f)
            else:
                shutil.copyfile(os.environ['DOSSYS'],d+'/disk/MSXDOS.SYS')
                for f in('COMMAND.COM','LCMAIN.COM'):open(d+'/disk/'+f,'wb').write(shell(com)) # both names are in use
            open(d+'/disk/DC.COM','wb').write(com)
        now=0
        for w,a in {'session':DSTEPS,'shell':SSTEPS,'modes':MSTEPS,'arabic':ASTEPS,'slot0':BSTEPS,'no':[(12,'install'),(10,'scr start'),(0,'fin')],'many':nsteps(cfg[6],cfg[5]==MSX1) if kind=='many' else None}.get(kind,XSTEPS if kind=='damage' else STEPS[:-1]+RSTEPS):
            now+=w+0.6;t+='after time %.1f {%s}\n'%(now,a)
        open(d+'/t.tcl','w').write(t)
        try:p=subprocess.run([exe,'-machine','DCT','-script',d+'/t.tcl'],env={**os.environ,'OPENMSX_HOME':d},capture_output=True,text=True,timeout=240);err=p.stderr
        except subprocess.TimeoutExpired:err='timeout'
        log=open(d+'/log').read() if os.path.exists(d+'/log') else ''
    s={m[1]:m[2] for m in re.finditer(r'^=(\w+)\n(.*?)^=end',log,re.S|re.M)}
    regs={m[1]:m[2].split() for m in re.finditer(r'^=vdp(\w+) (.*)',log,re.M)}
    if '-v' in sys.argv:print('#####',name,err[-600:]);print(re.sub(r'\n\s*(?=\n)','',log))
    bad=[]
    def want(c,t):
        if not c:bad.append(t)
    val=lambda n:(re.findall(r'<\s*(-?\d+)\s*>',s.get(n,'')) or [None])[-1]
    want('=done' in log,'did not finish '+err[-300:])
    sq=lambda n:re.sub(r'\s+','',s.get(n,''))
    if kind=='modes':
        n=5 if name.startswith('DCV V') else 7;got=re.findall(r'^=modes (.*)',log,re.M);o=re.findall('^=other (.*)',log,re.M)
        want(got==[' '.join(['0']*n+['5']*(13-n))],'errors by mode: %s'%got);want(len(o)==4 and len(set(o))==1,'the other computer changed: %s'%o)
        want('Illegalfunctioncall' in sq('refused'),'expression refused');want(val('comma')=='5','SCREEN ,2');want(val('two')=='6','swap still works');return name,bad
    if kind=='no':want('MSX-1needs256KB' in sq('start'),'refused: '+sq('start')[-200:]);return name,bad
    if kind=='many':
        n=cfg[6];want(ver in sq('start') and 'Thisiscomputer1of%d'%n in sq('start'),'start message');want(val('c1')=='1','computer 1: %s'%val('c1'))
        p={k:v[:-14]+v[-12:] if cfg[5]!=MSX1 else v for k,v in re.findall(r'^=pic (\S+) (.*)',log,re.M)} # not register 17, the pointer
        for k in range(2,n+1):want(val('c%d'%k)==str(k*11),'computer %d: %s'%(k,val('c%d'%k)));want('%d.a'%k in p and p['%d.a'%k]==p.get('%d.b'%k),'picture %d: %s, %s'%(k,p.get('%d.a'%k),p.get('%d.b'%k)))
        want(len(set(v.split()[0] for v in p.values()))==n-1,'pictures differ')
        for q,x in(('retr','71'),('copy','71'),('same','73')):want(val(q)==x,'%s: %s, not %s'%(q,val(q),x))
        return name,bad
    if kind=='damage':
        o=re.findall('^=other (.*)',log,re.M);want(len(o)==4 and len(set(o))==1,'the other computer changed: %s'%o);want(val('one')=='1','BASIC goes on');return name,bad
    if dos=='slot0':
        g=re.findall('^=slot0 (.*)',log,re.M);want(len(g)==4 and g[0]!=g[1] and g[2]==g[0] and g[3]==g[1],'slot 0 register: %s'%g);want(val('basic')=='77' and 'function' not in s.get('basic',''),'BASIC goes on');want('COMMANDCOM' in sq('dos'),'DOS goes on');return name,bad
    if dos=='arabic':
        o=re.findall('^=other (.*)',log,re.M);want(ver in sq('start'),'start message');want(val('arabic')=='5','BASIC starts without the menu')
        want(len(o)==2 and o[0]==o[1],'the other computer changed');want('BACK' in sq('back') and '<GRAPH>' in sq('back'),'back to computer 1');return name,bad
    if dos=='shell':
        last=lambda n:sq(n).split('<F2>')[-1]
        want(ver in sq('start'),'start message');want(ver in sq('two') and last('two')=='','computer 2 starts')
        for n,x in (('two2','second'),('one','oneback'),('two3','second')):want(last(n)==x,'%s: %r, not %r'%(n,last(n)[-40:],x))
        return name,bad
    if dos:
        want(ver in sq('start'),'start message');want(ver in sq('two') and 'FIRST' not in sq('two'),'computer 2 starts')
        want('SECOND' in sq('dir2') and 'COMMANDCOM' in sq('dir2'),'DIR on computer 2')
        want('FIRST' in sq('one') and 'SECOND' not in sq('one'),'back to computer 1');want('NEWCOM' in sq('dir1'),'computer 1 sees the new file')
        want('alreadyinstalled' in sq('again'),'second start refused');return name,bad
    want(('invideomemory' in sq('start'))==(v or kb<128),'the method fits the machine')
    want(ver in sq('start'),'start message');want(ver in sq('swap1') and 'A=1' not in s.get('swap1',''),'computer 2 starts')
    for n,x in (('one','1'),('two','22'),('copied','7'),('kept','8'),('other','7'),('last','10')):want(val(n)==x,'%s: A is %s, not %s'%(n,val(n),x))
    for n,x in (('retr1','31'),('retr2','31'),('game','41')):want(val(n)==x,'%s: A is %s, not %s'%(n,val(n),x))
    g=[regs.get(k,['']*6) for k in('game1','game2','game3')];want(g[0][0]=='6' and g[0][2]!=g[1][2] and g[0]==g[2],'game picture retrieved: %s'%g)
    a,b,c=(regs.get(k,['']*6) for k in('two','one','two2'))
    want(regs.get('busy',[''])[0]=='6','a busy program is not swapped by the first press')
    want(a[0]=='6','screen 5 on computer 2');want(b[0]!='6','text screen on computer 1');want(c[:4]==a[:4],'screen 5, sound and picture restored: %s %s'%(a,c));want(b[1]!=a[1],'separate sound')
    return name,bad
if __name__=='__main__':
    f=[a for a in sys.argv[1:] if a!='-v']
    all_=dict(CASES)
    have={hashlib.sha1(open(os.path.join(roms,x),'rb').read()).hexdigest() for x in os.listdir(roms)};plus=set(MSX2P)<=have
    all_.update(VCASES)
    all_.update({'many: 2 with 256 KB':('3-2','3-0',256,None,'many',(BIOS,SUB),2),'many: 3 with 512 KB, not expanded':('2','3-0',512,None,'many',(BIOS,SUB),3),'many: 3 with 512 KB in 1-2':('1-2','3-0',512,None,'many',(BIOS,SUB),3),
     'many: 6 with 1 MB':('1-2','3-0',1024,None,'many',(BIOS,SUB),6)})
    if MSX1[0] in have:
        all_.update({'MSX1: %d with %d KB in %s'%(n,kb,q):(q,'3-1',kb,None,'many',MSX1,n) for n,kb,q in((3,256,'3-2'),(6,512,'1-3'),(8,1024,'1-2'),(6,512,'2'))})
        all_.update({'MSX1: refused with %d KB'%kb:('3-2','3-1',kb,None,'no',MSX1) for kb in(64,128)})
        if os.environ.get('DOSDIR'):all_['MSX1: MSX-DOS session with 512 KB']=('1-3','3-0',512,'3-1','session',MSX1)
    if plus:all_['many: 3 on MSX2+']=('1-3','3-1',512,None,'many',MSX2P,3)
    if plus:all_.update({'DCV MSX2+, 3-0':('3-0','3-1',64,None,None,MSX2P),'DCV MSX2+ SCREEN modes':('3-0','3-1',64,None,'modes',MSX2P),'SCREEN modes on MSX2+':('3-2','3-1',128,None,'modes',MSX2P),'DCV V MSX2+ SCREEN modes':('3-0','3-1',64,None,'modes',MSX2P)})
    if os.environ.get('DOSDIR'):
        all_.update(DOS);all_.update(VDOS)
        if os.path.exists(os.path.join(roms,'ax350ii_arabic.rom')):all_.update({k:('3-2','3-1',128,None,'arabic') for k in('Yamaha AX350II, Arabic BASIC','DCV Yamaha AX350II, Arabic BASIC')});all_.update({k:('3-2','3-1',128,None,'slot0') for k in('Yamaha AX350II, BASIC on both computers','DCV Yamaha AX350II, BASIC on both computers')})
        if plus:all_.update({'DCV MSX2+ MSX-DOS session, 3-0 like a Sanyo PHC-70FD':('3-0','3-1',64,'3-2','session',MSX2P)})
    if os.environ.get('DOSSYS'):
        all_.update(SHELL);h={hashlib.sha1(open(os.path.join(roms,x),'rb').read()).hexdigest() for x in os.listdir(roms)}
        if set(SONY)<=h:all_.update({'Sony BIOS, '+k:(*v,SONY) for k,v in SHELL.items()})
    jobs=[(k,v) for k,v in all_.items() if not f or f[0] in k];n=0
    with ThreadPoolExecutor(4) as ex:
        for name,bad in ex.map(run,jobs):
            n+=bool(bad);print('FAIL' if bad else 'ok  ',name,'; '.join(bad),flush=True)
    sys.exit(bool(n))
