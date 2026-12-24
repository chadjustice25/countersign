from common import *
r=Repo('Molé-wind')
r.write('clear')
r.commit()
obj=b'object '+r.git('rev-parse','HEAD')+b'\ntype commit\ntag bloom\ntagger Nori Fig <nori@fig.invalid> 1730000000 +0000\nencoding ISO-8859-1\n\nMol\xe9-wind\n'
h=r.git('hash-object','--literally','-t','tag','-w','--stdin',data=obj)
r.git('update-ref','refs/tags/bloom',h)
r.check('--history')
with tempfile.TemporaryDirectory() as d:
    import shutil
    cp=Path(d)
    for part in ('bin','harnesslib'):
        shutil.copytree(base.parent/'src'/part,cp/part)
    p=cp/'harnesslib/content.py'
    s=p.read_text()
    change='other_encodings(data, f"tag {short}", terms)'
    assert s.count(change)==1
    p.write_text(s.replace(change,'[]'))
    r.check('--history',script=cp/'bin/harness')
