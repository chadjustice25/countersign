from lab import *
import runpy
os.chdir(BASE.parent/'src')
proof=runpy.run_path('proofs/content-gate-gaps-mutations.py')
s=Path('harnesslib/content.py').read_text()
old='"hits": [h.obj() for h in hits]'
new='"hits": list({(h.where, h.line, h.term, h.id):h.obj() for h in hits}.values())'
assert s.count(old)==1
red,ran=proof['run'](s.replace(old,new))
print('deduplicate only JSON by display:',len(red),'red of',len(ran),sorted(red))
remove()
