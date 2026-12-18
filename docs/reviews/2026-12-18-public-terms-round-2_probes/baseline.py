from pathlib import Path
exec(Path(__file__).with_name('second.py').read_text().split('tests=[real')[0])
with tempfile.TemporaryDirectory(dir=base/'tmp') as tmp:
    d=Path(tmp);repo=d/'repo';repo.mkdir()
    settings=d/'config/content.json';settings.parent.mkdir()
    for name in ['bin','harnesslib']:
        shutil.copytree(base.parent/name,d/name,symlinks=True)
    sp.run(['git','apply','--reverse','--include=harnesslib/content.py',base.parent/'CHANGE.diff'],cwd=d,check=True)
    old=d/'bin/harness'
    git('init','-q','-b','main');put('safe','clean');first=commit('initial')
    def compare(term,*opts):
        settings.write_text(json.dumps(dict(terms=[term])))
        for program in (old,tool):
            hist(*opts,program=program)
    put('acct/'+secret+'/file','clean');commit();git('rm','-qr','acct');commit()
    compare('acct/'+secret+'/')
    text=git('cat-file','commit','HEAD')+'\n'
    val='deadbeef'*5
    obj=raw('commit',text.replace('\n\n','\nparent '+val+'\n\n'))
    compare(val,'--range',obj)
    t='café77'
    data=(text.split('\n\n')[0]+'\nencoding ISO-8859-1\n\n'+t+'\n').encode('latin1')
    obj=sp.run(['git','hash-object','-w','-t','commit','--literally','--stdin'],input=data,stdout=sp.PIPE,cwd=repo,check=True).stdout.strip().decode()
    compare(t,'--range',obj)
    settings.write_text('{"terms":[{"term":"987654321","public_in":[{"repository":987654321e999,"where":["file"]}]}]}')
    for program in (old,tool):
        check(program=program)
