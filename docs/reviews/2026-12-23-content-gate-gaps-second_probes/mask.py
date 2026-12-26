from lab import *
sys.path.insert(0,str(BASE.parent/'src'))
from harnesslib.selftest import leaked
init()
case=sys.argv[1]
if case=='places':
    word="thornbay"
    names=['Xthornbay.txt','Xthornbaythornbay.txt']
elif case=='ascii':
    word='Thornbay'
    names=['xthornbay.txt']
elif case=='unicode':
    word='Élandor'
    names=['xélandor.txt']
else:raise ValueError(case)
personal(dict(term=word, word=True,case_sensitive=case!='places'),private)
for name in names: write(repo/name,private)
git('add','-A')
s=check(rc=1)
j=check('--json',rc=1)
print(s)
print(json.loads(j)['hits'])
print(leaked([word,private],s,j))
remove()
