from pathlib import Path
import runpy, subprocess as sp
from unittest.mock import patch
m=runpy.run_path('proofs/content-public-terms-mutations.py')
s=Path('harnesslib/content.py').read_text()
for rc in (3,1):
    with patch.object(sp,'run',return_value=sp.CompletedProcess([],rc,b'',b'ERROR selftest: no controls\n' if rc==3 else b'FAIL selftest: 1 of 1 control(s) wrong\n')):
        try: print(rc,m['run'](s))
        except m['Unfinished']:print(rc,'refused')
old='        seen.add(key)'
assert s.count(old)==1
new=s.replace(old,'        if key != "committer": seen.add(key)')
assert all(new.count(anchor)==1 for anchor,_,_ in m['MUTATIONS'].values())
red,ran=m['run'](new)
print(red,len(ran))
