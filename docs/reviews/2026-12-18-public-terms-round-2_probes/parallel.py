from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import runpy
m=runpy.run_path('proofs/content-public-terms-mutations.py')
s=Path('harnesslib/content.py').read_text()
run=m['run']
with ThreadPoolExecutor(max_workers=5) as pool:
    jobs={s:pool.submit(run,s)}
    for old,new,_ in m['MUTATIONS'].values():
        assert s.count(old)==1
        source=s.replace(old,new)
        jobs[source]=pool.submit(run,source)
    m['main'].__globals__['run']=lambda source: jobs[source].result()
    raise SystemExit(m['main']())
