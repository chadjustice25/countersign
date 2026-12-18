import os, runpy, shutil, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
m=runpy.run_path('proofs/content-public-terms-mutations.py')
s=Path('harnesslib/content.py').read_text()
assert all('positive' not in expect for _,_,expect in m['MUTATIONS'].values())
cwd=Path.cwd()
real=subprocess.run
def call(*a,**kw):
    proc=real(*a,**kw)
    print(proc.returncode,proc.stderr.decode().strip()[:200])
    return proc
with tempfile.TemporaryDirectory(dir=cwd/'scratch/tmp') as tmp:
    for name in ('bin','harnesslib','fixtures/content'):
        shutil.copytree(name,Path(tmp)/name,symlinks=True,ignore=shutil.ignore_patterns('positive') if name=='fixtures/content' else None)
    os.chdir(tmp)
    try:
        with patch.object(subprocess,'run',call):
            red,ran=m['run'](s)
            print(red,len(ran))
    finally:os.chdir(cwd)
