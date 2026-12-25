#!/usr/bin/env python3
"""Build Double Computer, or one MSX .COM, from UTF-8 (or original KOI8-R) M80 sources.
usage: M80=/path/to/M80.COM tools/build.py		build/DC.COM and build/DCV.COM
       M80=/path/to/M80.COM tools/build.py SOURCE.MAC OUTPUT.COM
M80.COM is not included in this repository."""
import glob,os,shutil,subprocess,sys,tempfile
here=os.path.dirname(os.path.abspath(__file__));top=os.path.join(here,'..')
PART=0x3000 # where the loader puts a part, as in DCDEF.MAC
def assemble(src,base=0x100):
    """returns the program and the listing; INCLUDE finds files next to the source"""
    m80=os.environ.get('M80') or sys.exit('Set M80=/path/to/M80.COM')
    with tempfile.TemporaryDirectory() as d:
        shutil.copyfile(m80,os.path.join(d,'M80.COM'))
        for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(src)),'*.MAC'))+[src]:
            raw=open(f,'rb').read().rstrip(b'\x1a')
            try:text=raw.decode('utf-8')
            except UnicodeDecodeError:text=raw.decode('koi8-r')
            data=text.replace('\r\n','\n').replace('\n','\r\n').encode('koi8-r')+b'\x1a'
            open(os.path.join(d,os.path.basename(f).upper()),'wb').write(data)
        open(os.path.join(d,'SRC.MAC'),'wb').write(data) # the last one is src
        p=subprocess.run([sys.executable,os.path.join(here,'cpm.py'),d,'M80.COM','SRC,SRC=SRC'],stdin=subprocess.DEVNULL,capture_output=True,text=True)
        if p.returncode or 'No Fatal error' not in p.stdout:sys.exit('M80 failed on '+src+':\n'+p.stdout+p.stderr)
        subprocess.run([sys.executable,os.path.join(here,'rel.py'),os.path.join(d,'SRC.REL'),os.path.join(d,'o'),'%X'%base],check=True)
        return open(os.path.join(d,'o'),'rb').read(),open(os.path.join(d,'SRC.PRN'),encoding='latin1').read()
def double_computer():
    """the loader with the parts behind it. returns the programs and the listings"""
    loader,prn=assemble(os.path.join(top,'DC.MAC'));part={};lst={'DC':prn}
    for n in('RAMN','RAMS','RAMP','RAMD','VID'):
        part[n],lst[n]=assemble(os.path.join(top,n+'.MAC'),PART)
        if int.from_bytes(part[n][:2],'little')!=len(part[n]):sys.exit(n+': wrong length in the header')
    if part['RAMP'][14:30]!=part['RAMD'][14:30]:sys.exit('RAMP and RAMD must have the same addresses')
    begin=bytes([0xE5,0x21,0,0,0x47,0x7E,0x70,0xE1,0xFE,50]) # BEGIN in DC.MAC
    for n,p in part.items():
        if not any(p[i:i+2]==begin[:2] and p[i+4:i+10]==begin[4:] for i in range(len(p))):sys.exit(n+': BEGIN in DC.MAC does not fit')
    com={'DC.COM':loader+part['RAMN']+part['RAMS']+part['RAMP']+part['RAMD']+part['VID']+b'\0\0','DCV.COM':loader+part['VID']+b'\0\0'}
    if 0x100+len(com['DC.COM'])>0x2F00:sys.exit('DC.COM is too long, see INFO and PART')
    return com,lst,part
def write(out,b):
    os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True);open(out,'wb').write(b);print(os.path.relpath(out),len(b),'bytes')
if __name__=='__main__':
    if len(sys.argv)>2:write(sys.argv[2],assemble(sys.argv[1])[0])
    else:
        com,lst,part=double_computer();print('parts:',', '.join('%s %d'%(k,len(v)) for k,v in part.items()))
        for n,b in com.items():write(os.path.join(top,'build',n),b)
