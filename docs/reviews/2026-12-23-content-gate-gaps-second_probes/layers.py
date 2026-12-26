from lab import *
seed()
draft()
print('staged draft:',git('show',':draft.txt'))
for case,staged in [('link',skip),('duplicate','{"exclude":[],"exclude":["draft.txt"]}'),('terms',json.dumps(dict(exclude=['*.txt',cfg],terms=[private])))]:
    f=repo/cfg
    if case=='link':
        f.unlink()
        f.symlink_to(staged)
    else:
        write(f,staged)
    git('add',cfg)
    if f.is_symlink(): f.unlink()
    if case!='terms':
        write(f,skip)
    else:
        write(f,'{"exclude":["*.txt",".harness/content.json"]}')
        write(repo/'guide.md','clean')
        git('add','guide.md')
    print(case,git('ls-files','-s',cfg).split()[0],git('show',':'+cfg))
    print(check('--history',rc=0))
    assert 'PASS' in check(rc=0)
    git('restore',cfg)
    print('restored:',check(rc=1 if case=='terms' else 3).splitlines()[-1].split()[-1])
    if f.is_symlink(): f.unlink()
remove()
