import sys,time,tracemalloc
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
from harnesslib import content as c
sha='1'*40
tree='2'*40
blob='3'*40
terms=[c.Term(1,dict(term='needle',public_in=[dict(repository=sha,where=['*'])]))]
def git(root,cmd,*args,**kw):
    if cmd=="rev-list":return 0,("\n".join([sha,tree,blob])).encode()
    return 0,{'--show-object-format':b'sha1','--is-shallow-repository':b'false'}.get(args[0],b'')
for n in (200,400,800):
    data=b''.join(b'100644 %d\0'%i+bytes.fromhex(blob) for i in range(n))
    data=[(sha,b'commit',('tree '+tree+'\n\n').encode()),(tree,b'tree',data),(blob,b'blob',b'needle\n'*n)]
    with patch.object(c,'git',git),patch.object(c,'checkout_root',lambda root:root),patch.object(c,'objects',lambda *a:iter(data)):
        tracemalloc.start()
        start=time.perf_counter()
        hits,commits=c.check_history('.',None,terms)
        size=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        print(n,len(set(id(h.place[1]) for h in hits)),round(size/1024**2,2),round(time.perf_counter()-start,3))
        del hits
