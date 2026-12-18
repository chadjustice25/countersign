from pathlib import Path
exec(Path(__file__).with_name('second.py').read_text().split('tests=[real')[0])
def envshallow():
    clone=d/'one'
    git('clone','-q','--depth=1',repo.as_uri(),str(clone))
    (clone/'pub').write_text(secret);git('add','pub',cwd=clone)
    allow('pub')
    for val in [None,str(d/'missing')]:
        if val:os.environ['GIT_SHALLOW_FILE']=val
        print(git('rev-parse','--is-shallow-repository',cwd=clone))
        check(folder=clone);hist(folder=clone)
    del os.environ['GIT_SHALLOW_FILE']
def make(kind,data):
    return sp.run(['git','hash-object','-w','-t',kind,'--literally','--stdin'],input=data,stdout=sp.PIPE,cwd=repo,check=True).stdout.strip().decode()
def treezero():
    put('ok/file');commit();allow('ok/file')
    sub=git('rev-parse','HEAD:ok')
    template=git('cat-file','commit','HEAD')+'\n'
    for mode in ['40000','040000']:
        t=make('tree',mode.encode()+b' private\0'+bytes.fromhex(sub))
        c=raw('commit','tree '+t+'\n'+template.split('\n',1)[1])
        git('branch','other'+mode,c)
        print(git('ls-tree','-r',c));hist();git('branch','-D','other'+mode)
def encoded():
    commit();s=git('cat-file','commit','HEAD')+'\n'
    term='café77';allow(ident,term=term)
    for enc in ['ISO-8859-1','UTF-8']:
        obj=make('commit',(s.split('\n\n')[0]+'\nencoding '+enc+'\n\n'+term+'\n').encode(enc))
        print(enc,git('log','-1','--format=%B',obj));hist('--range',obj)
def invalidwhere():
    import unittest.mock as mock
    from harnesslib import selftest
    fixture=d/'fixture';(fixture/'personal').mkdir(parents=True);(fixture/'project').mkdir()
    (fixture/'project'/'safe').write_text('clean')
    (fixture/'cmd.json').write_text(json.dumps(dict(argv=['check'],git=True)))
    (fixture/'expect.json').write_text(json.dumps(dict(verdict='ERROR',reason_contains='bad-term')))
    (fixture/'personal/content.json').write_text(json.dumps(dict(terms=[dict(term='firstsecret',public_in=[dict(where=[secret])])])))
    realrun=sp.run
    def inject(cmd,*a,**kw):
        proc=realrun(cmd,*a,**kw)
        if 'content' in cmd and 'check' in cmd:
            if '--json' in cmd: proc.stdout=json.dumps(dict(json.loads(proc.stdout),leaked=secret)).encode()
            else: proc.stdout=secret.encode()+b'\n'+proc.stdout
        return proc
    with mock.patch.object(sp,'run',inject):print(selftest.run_case('content','error-invalid',str(fixture),[]))
def realpaths():
    put(' README.md');commit();allow(' README.md');check()
    allow('[ ]README.md');hist()
    put('README.md\nother');commit();allow('[ ]README.md','README.md\nother');check()
    allow('[ ]README.md','README.md?other');hist()
def tagunknown():
    put('docs/file');commit();allow('docs/file')
    git('switch','-qc','side');git('mv','docs/file','outside');commit()
    git('tag','loose','HEAD^{tree}')
    git('switch','-q','main');git('branch','-D','side')
    hist()
def stash():
    put('docs/file');commit();allow('docs/file')
    git('mv','docs/file','private');git('stash','push','-qm','keep')
    hist();hist('--range=--all')
def reroot():
    put('pub');commit();allow('pub')
    git('switch','-q','--orphan','other');put('pub');other=commit('other')
    git('branch','-f','HEAD',first) if False else git('update-ref','refs/tags/HEAD',first)
    print(git('rev-parse','--verify','HEAD^{commit}'),other)
    check();hist()
def refonly():
    put('pub');commit();allow('pub')
    git('switch','-q','--orphan','orphan');put('pub');other=commit('other')
    git('switch','-q','main');git('update-ref','refs/remotes/origin/else',other);git('branch','-D','orphan')
    hist();hist('--range=--remotes');hist('--range=--branches')
def pathline():
    put('hello\n'+secret,'clean');commit();allow('x')
    hist()
def zero():
    allow('pub',root='0'*40);check(cmd=('config','check','content'))
def shallowmeta():
    git('config','core.repositoryformatversion','1')
    git('config','extensions.partialClone','origin')
    put('README');commit();allow('README');hist()
def baddetach():
    put('pub');commit();allow('pub')
    git('switch','-q','--orphan','other');put('pub');commit('other')
    git('switch','-q','--detach');git('branch','-D','other')
    hist('--range','main')
tests=[envshallow,treezero,encoded,invalidwhere,realpaths,tagunknown,stash,reroot,refonly,pathline,zero,baddetach]
exec(src[src.index('for f in tests:'):])
