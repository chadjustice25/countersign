from pathlib import Path
import json,ast
cases=list(Path('src/fixtures').glob('*/*/expect.json'))
print(len(cases),'cases,',sum(not json.loads(p.read_text()).get('reason_contains') for p in cases),'without reason_contains')
mod=ast.parse(Path('src/proofs/content-gate-gaps-mutations.py').read_text())
print(len(next(x.value.keys for x in mod.body if isinstance(x,ast.Assign) and x.targets[0].id=='MUTATIONS')),'mutations')
