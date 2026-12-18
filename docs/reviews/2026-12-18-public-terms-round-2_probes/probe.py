"""Run from review/ with python3 -B scratch/probe.py [case ...]. Only uses synthetic data."""
import os, shutil, subprocess as sp, json, sys, tempfile
from pathlib import Path
base = Path(__file__).resolve().parent
tool = base.parent/'bin/harness'
(base/'tmp').mkdir(exist_ok=True)
os.environ.update(TMPDIR=str(base/'tmp'),GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',
    GIT_AUTHOR_NAME='Test',GIT_AUTHOR_EMAIL='test@example.invalid',
    GIT_COMMITTER_NAME='Test',GIT_COMMITTER_EMAIL='test@example.invalid',
    GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','HARNESS_POLICY_DIR'):
    os.environ.pop(key,None)
secret='canary77'
ident='commit-identities'
def git(*args,cwd=None,data=None,**env):
    return sp.run(['git',*args],cwd=cwd or repo, input=data,text=True,check=True,
                  stdout=sp.PIPE,env={**os.environ,**env}).stdout.strip()
def put(path,text=secret):
    f=repo/path
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(text)
def commit(msg='change',**env):
    git('add','-A')
    git('commit','-qm',msg,'--allow-empty',**env)
    return git('rev-parse','HEAD')
def allow(*where,root=None,term=secret,more=()):
    settings.write_text(json.dumps({'terms':[{'term':term,'public_in':[{'repository':root or first,'where':where}]},*more]}))
def run(*opts,folder=None,program=tool,cmd=('content','check'),j=True):
    p=sp.run([sys.executable,'-B',program,*cmd,*opts,'--root',folder or repo,*(['--json'] if j else [])],
        text=True,stdout=sp.PIPE,stderr=sp.STDOUT,env={**os.environ,'HARNESS_CONFIG_HOME':str(settings.parent)})
    return p.returncode,p.stdout.strip()
def check(*opts,**kwargs):
    n,out=run(*opts,**kwargs)
    print(n,out,flush=True)
def hist(*opts,**kwargs): check('--history',*opts,**kwargs)
def alias():
    put('A'); put('Z'); commit(); git('rm','-q','Z'); commit()
    allow('A'); hist()
def rename():
    put('private');commit();git('mv','private','README');commit()
    allow('README'); hist()
def newline():
    put('README\nprivate');commit();git('rm','-q','README\nprivate');commit()
    allow('README');hist()
def shallow():
    put('README'); edge=commit()
    clone=d/'shallow'
    git('clone','-q','--depth=1',repo.as_uri(),str(clone))
    print(git('rev-parse','--is-shallow-repository',cwd=clone))
    allow('README',root=edge); check(folder=clone);hist(folder=clone)
    # A depth-one clone whose shallow edge really is the configured root.
    git('branch','original',first)
    clone=d/'one'
    git('clone','-q','--depth=1','-b','original',repo.as_uri(),str(clone))
    print(git('rev-parse','--is-shallow-repository',cwd=clone))
    (clone/'README').write_text(secret);git('add','README',cwd=clone)
    allow('README');check(folder=clone)
def roots():
    git('switch','-q','--orphan','other')
    put('README');commit('other',GIT_AUTHOR_NAME=secret)
    allow('README',ident);hist()
    git('switch','-q','main')
    hist();hist('--range','other')
    git('switch','-q','other')
    git('merge','-q','--allow-unrelated-histories','--no-edit','main')
    print('roots',len(git('rev-list','--max-parents=0','HEAD').splitlines()))
    check();hist()
def subdir():
    put('private/README');commit();allow('README');check();check(folder=repo/'private');hist(folder=repo/'private')
def mask():
    put('aaa','aaa');put('aaaa','aaa');commit()
    allow('aaaa',term='aaa');check()
def dirs():
    put(secret+'/file','clean');commit();allow(secret+'/*');check();hist()
    git('rm','-qr',secret);commit();allow(secret);hist()
def header():
    allow(ident)
    data=git('cat-file','commit','HEAD')+'\n'
    for label in ['x-private','author','committer']:
        obj=data.replace('\n\n',f'\n{label} {secret}\n\n',1)
        oid=git('hash-object','--literally','-t','commit','-w','--stdin',data=obj)
        hist('--range',oid)
    obj=data.replace('\ncommitter ',f' {secret}\ncommitter ')
    oid=git('hash-object','--literally','-t','commit','-w','--stdin',data=obj)
    hist('--range',oid)
    git('tag','-a','v1','-m','clean')
    tag=git('cat-file','tag','v1').replace('\n\n',f'\ntagger {secret}\n\n')+'\n'
    oid=git('hash-object','--literally','-t','tag','-w','--stdin',data=tag)
    hist('--range',oid)
def tags():
    allow(ident,'*')
    git('tag','-a','v1','-m','tagger '+secret,GIT_COMMITTER_NAME=secret)
    git('branch',secret);commit('author '+secret,GIT_AUTHOR_NAME=secret)
    hist()
def detached():
    put('README');commit(); allow('README')
    git('switch','-q','--detach');hist()
    git('worktree','add','-q','--detach',str(d/'wt'),'HEAD'); hist(folder=d/'wt')
def paths():
    put('docs/deep/file');put(ident);commit()
    allow('docs/*',ident);hist()
    for pat in ('./docs/*','Docs/*','docs/','docs/deep/file/'):
        allow(pat,ident);check()
def staged():
    put('A',secret+'xyz');put('Z',secret+'xyz');git('add','-A')
    put('A','clean');put('Z','clean');allow('A',more=['77xyz']);check()
def partial():
    put('early');commit();git('rm','-q','early');commit()
    git('config','uploadpack.allowFilter','true')
    clone=d/'partial'
    git('clone','-q','--filter=blob:none',repo.as_uri(),str(clone))
    print('missing',sum(s.startswith('?') for s in git('rev-list','--objects','--all','--missing=print',cwd=clone).splitlines()))
    allow('early');hist(folder=clone)
def direct():
    oid=git('hash-object','-w','--stdin',data=secret);git('tag','v1',oid)
    print(repr(git('rev-list','--objects','--tags','HEAD')))
    allow('*');hist()
def ambiguity():
    put('HEAD','safe');put('README');commit();allow('README');check();hist()
def cfg():
    for public in ([dict(repository=first,where=['sensitive-path'])],[dict(repository='wrong-id-private',where=['sensitive-path'])], {'oops-private':True}):
        settings.write_text(json.dumps({'terms':[dict(term=secret,public_in=public)],'notes':'hidden-notes'}))
        for cmd in [('config','show','content'),('config','check','content'),('content','check')]:
            for j in (True,False):
                code,out=run(cmd=cmd,j=j)
                assert not any(s in out for s in (secret,'sensitive-path',first,'wrong-id-private','oops-private','hidden-notes',str(settings.parent))),out
                print(cmd,j,code,'redacted')
    allow('README')
    old=d/'old'
    for name in ['bin','harnesslib']:
        shutil.copytree(base.parent/name,old/name,symlinks=True)
    sp.run(['git','apply','--reverse','--include=harnesslib/content.py',base.parent/'CHANGE.diff'],cwd=old,check=True)
    for cmd in [('config','check','content'),('content','check')]:
        check(cmd=cmd,j=False,program=old/'bin/harness')
def cases():
    sys.path.insert(0,str(base.parent))
    from harnesslib.selftest import case_terms
    allow(secret)
    print('leak check includes private term?',secret in case_terms(str(settings),str(d/'absent')))
    from harnesslib.content import term_problem
    entry=dict(repository='a'*40,where=['A'])
    for v in (None,False,1,'x',{},[],[True],[entry,entry],[dict(entry,where=['A','A'])],
              *([dict(entry,repository=r)] for r in [False,1,'a'*7,'A'*40,'a'*39+'\n','0'*40]),
              *([dict(entry,where=w)] for w in [False,[],[True],[1],[''],[' '],['/A'],['./A'],['../A'],['A/'],['\x00'],['\ud800']])):
        print(ascii(v), 'rejected' if term_problem(dict(term=secret,public_in=v)) else 'accepted')
def bare():
    clone=d/'bare'
    git('clone','-q','--bare',str(repo),str(clone))
    (clone/'README').write_text(secret)
    allow('README');check(folder=clone)
def leak():
    sys.path.insert(0,str(base.parent))
    from harnesslib import selftest
    import unittest.mock as mock
    fixture=d/'fixture'
    (fixture/'personal').mkdir(parents=True)
    (fixture/'project').mkdir()
    (fixture/'project'/'safe').write_text('clean')
    (fixture/'cmd.json').write_text(json.dumps(dict(argv=['check'],git=True)))
    (fixture/'expect.json').write_text(json.dumps(dict(verdict='PASS',reason_contains='0 hits')))
    for path in ('safe',secret):
        allow(path, root='<first-commit>')
        (fixture/'personal/content.json').write_text(settings.read_text())
        real=sp.run
        def inject(cmd,*a,**kw):
            proc=real(cmd,*a,**kw)
            if 'content' in cmd and 'check' in cmd:
                if '--json' in cmd:
                    proc.stdout=json.dumps(dict(json.loads(proc.stdout),leaked=secret)).encode()
                else:
                    proc.stdout=secret.encode()+b'\n'+proc.stdout
            return proc
        with mock.patch.object(sp,'run',inject):
            print('same value in where?',path==secret,selftest.run_case('content','positive',str(fixture),[]))
    (fixture/'personal/content.json').write_text('{"terms":["<first-commit>"]}')
    (fixture/'project'/'safe').write_text('<first-commit>')
    print('literal term in file',selftest.run_case('content','positive',str(fixture),[]))
def proof():
    import runpy,unittest.mock as mock
    red=runpy.run_path(str(base.parent/'proofs/content-public-terms-mutations.py'))['red']
    with mock.patch.object(sp,'run',return_value=sp.CompletedProcess([],3,b'ERROR selftest: no control was run\n')):
        print('exit 3, no controls',red(''))
def perf():
    import time
    sys.path.insert(0,str(base.parent))
    from harnesslib.content import Hit
    for n in (10000,20000,40000):
        hits=[Hit('private-term','A',1,i,('file','A')) for i in range(n)]
        let_through=hits.copy()
        start=time.perf_counter()
        hits=[h for h in hits if h not in let_through]
        print(n,round(time.perf_counter()-start,3),flush=True)
def mutant():
    for name in ['bin','harnesslib','fixtures']:
        shutil.copytree(base.parent/name,d/name,symlinks=True)
    p=d/'harnesslib/content.py'
    s=p.read_text()
    assert s.count('w != IDENTITIES and ')==1
    p.write_text(s.replace('w != IDENTITIES and ',''))
    proc=sp.run([sys.executable,'-B',d/'bin/harness','selftest','content'],text=True,stdout=sp.PIPE)
    print(proc.returncode,proc.stdout.splitlines()[-1])
tests=[bare,leak,proof,perf,alias,rename,newline,shallow,roots,subdir,mask,dirs,header,tags,detached,paths,staged,partial,direct,ambiguity,cfg,cases]
if 'mutant' in sys.argv[1:]:
    tests.append(mutant)
for f in tests:
    if len(sys.argv)>1 and f.__name__ not in sys.argv[1:]:continue
    print('##',f.__name__,flush=True)
    with tempfile.TemporaryDirectory(dir=base/'tmp') as tmp:
        d=Path(tmp);repo=d/'repo';repo.mkdir()
        settings=d/'config/content.json';settings.parent.mkdir()
        git('init','-q','-b','main');put('safe','clean');first=commit('initial')
        f()
