from common import *
from concurrent.futures import ThreadPoolExecutor
import runpy
os.chdir(base.parent/'src')
proof=runpy.run_path('proofs/content-gate-gaps-mutations.py')
src=Path('harnesslib/content.py').read_text()
def test(m):
    name,expr,repl=m
    assert src.count(expr)==1
    red,ran=proof['run'](src.replace(expr,repl))
    print(f'{name}: {len(red)} red of {len(ran)} controls', sorted(red))
with ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(test,[('drop raw scan for named encodings','numbers = {n for _, n in scan(text, terms)}','numbers = set() if encodings else {n for _, n in scan(text, terms)}'),('stop at first level of inherited folders','        done.update(pending)','        if absent:\n            break\n        done.update(pending)')]))
