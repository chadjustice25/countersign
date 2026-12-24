from lab import *
app=repo/'app'
policy=repo/'tools/harnesslib/policy/content.json'
exe=repo/'tools/bin/harness'
for part in ('bin','harnesslib'):
    shutil.copytree(tool.parents[1]/part,repo/'tools'/part,symlinks=True)
write(policy,empty)
seed(app,None)
draft(app)
assert 'FAIL' in check('--history',root=app,rc=1,exe=exe)
write(policy,skip)
print(git('status','--short'))
print(check(root=app,rc=0,exe=exe))
print(check('--history',root=app,rc=0,exe=exe))
git('commit','-qm','publish')
for path in ['tools/harnesslib/policy/content.json','app/draft.txt']:
    print('HEAD:'+path,git('show','HEAD:'+path))
remove()
