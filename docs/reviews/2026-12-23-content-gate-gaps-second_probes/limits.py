from lab import *
seed()
git('branch',private)
print(check('--history','--range=HEAD',rc=1))
git('branch','-D',private)
raw=git('cat-file','commit','HEAD').encode()
head=raw.partition(b'\n\n')[0]
for enc in ['KOI8-R','KOI8-U','KOI8-T','KOI8-RU']:
    term='Pale-И'
    personal(term)
    try: payload=term.encode(enc)
    except LookupError: payload=term.encode('KOI8-R')
    data=head+b'\nencoding '+enc.encode()+b'\n\n'+payload+b'\n'
    obj=git('hash-object','-w','-t','commit','--stdin',data=data)
    print(enc,check('--history','--range='+obj,rc=3 if enc.endswith('RU') else 1))
other=box/'plum'
other.mkdir()
git('init','--object-format=sha256','-q',cwd=other)
write(other/'clean','blank')
git('add','-A',cwd=other)
git('commit','-qm','init',cwd=other)
print(check('--history',root=other,rc=3))
remove()
