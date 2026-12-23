#!/usr/bin/env python3
"""Build an MSX .COM from a UTF-8 (or original KOI8-R) M80 source.
usage: M80=/path/to/M80.COM tools/build.py [source.MAC] [output.COM]
M80.COM is not included in this repository."""
import os,shutil,subprocess,sys,tempfile
here=os.path.dirname(os.path.abspath(__file__))
src=sys.argv[1] if len(sys.argv)>1 else os.path.join(here,'..','DC.MAC')
out=sys.argv[2] if len(sys.argv)>2 else os.path.join(here,'..','build','DC.COM')
m80=os.environ.get('M80')
if not m80:sys.exit('Set M80=/path/to/M80.COM')
raw=open(src,'rb').read().rstrip(b'\x1a')
try:text=raw.decode('utf-8')
except UnicodeDecodeError:text=raw.decode('koi8-r')
data=text.replace('\r\n','\n').replace('\n','\r\n').encode('koi8-r')+b'\x1a'
with tempfile.TemporaryDirectory() as d:
    shutil.copyfile(m80,os.path.join(d,'M80.COM'))
    open(os.path.join(d,'SRC.MAC'),'wb').write(data)
    p=subprocess.run([sys.executable,'-I',os.path.join(here,'cpm.py'),d,'M80.COM','SRC,SRC=SRC'],stdin=subprocess.DEVNULL,capture_output=True,text=True)
    if p.returncode or 'No Fatal error' not in p.stdout:sys.exit('M80 failed:\n'+p.stdout+p.stderr)
    os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
    subprocess.run([sys.executable,'-I',os.path.join(here,'rel.py'),os.path.join(d,'SRC.REL'),out],check=True)
print(out,os.path.getsize(out),'bytes')
