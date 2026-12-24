from common import *
import runpy
os.chdir(base.parent/'src')
proof=runpy.run_path('proofs/content-gate-gaps-mutations.py')
src=Path('harnesslib/content.py').read_text()
expr='other_encodings(data, f"tag {short}", terms)'
assert src.count(expr)==1
red,ran=proof['run'](src.replace(expr,'[]'))
print(f'{len(red)} red of {len(ran)} controls without tag decoding')
