"""Third review. Run in the review folder with the provided HOME and TMPDIR exports."""
import json, io, contextlib, os, shutil, subprocess as sp, sys, tempfile, tracemalloc
from pathlib import Path
base=Path(__file__).resolve().parent
source=base.parent/'src'
sys.path.insert(0,str(source))
tool=source/'bin/harness'
os.environ.update(GIT_AUTHOR_NAME='Test',GIT_AUTHOR_EMAIL='test@example.invalid',
  GIT_COMMITTER_NAME='Test',GIT_COMMITTER_EMAIL='test@example.invalid',
  GIT_AUTHOR_DATE='2020-01-01T00:00:00Z',GIT_COMMITTER_DATE='2020-01-01T00:00:00Z',
  GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file',
  GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','HARNESS_POLICY_DIR'):
    os.environ.pop(key,None)
secret='canary77'
ident='commit-identities'
def git(*args,data=None):
    o=sp.run(['git',*args],cwd=repo,input=data,check=True,stdout=sp.PIPE)
    return o.stdout.decode().strip()
def put(path,text=secret):
    f=repo/path
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(text)
def commit(msg='change'):
    git('add','-A')
    git('commit','-qm',msg,'--allow-empty')
    return git('rev-parse','HEAD')
def allow(*where,term=secret,word=False):
    item=dict(term=term,word=word)
    if where:item.update(public_in=[dict(repository=first,where=where)])
    settings.write_text(json.dumps(dict(terms=[item])))
def raw(kind,data):
    return git('hash-object','--literally','-w','-t',kind,'--stdin',data=data)
def run(*opts):
    p=sp.run([sys.executable,tool,'content','check',*opts,'--root',repo,'--json'],
        cwd=repo,text=True,capture_output=True)
    if p.stderr:
        assert 'Traceback' in p.stderr
        return 'traceback '+next(line for line in p.stderr.splitlines() if 'Error: ' in line)
    obj=json.loads(p.stdout)
    assert p.returncode=={'PASS':0,'FAIL':1,'ERROR':3}[obj['verdict']]
    return obj
def result(*opts):
    obj=run(*opts)
    if isinstance(obj,str):return obj
    if 'public_here' not in obj:return obj['verdict']
    return obj['verdict']+'('+str(len(obj['hits']))+' found, '+str(obj['public_here']['hits'])+' public)'
def h(*opts):return result('--history',*opts)
def conflict():
    put('pub',secret+' A');commit();put('private',secret+' B');commit()
    git('rm','-q','private');commit()
    git('switch','-qc','topic');put('pub',secret+' B');commit();git('switch','-q','main')
    put('pub',secret+' C');commit()
    assert sp.run(['git','merge','--no-edit','topic'],cwd=repo,capture_output=True).returncode==1
    put('pub','ok');allow('pub')
    assert git('rev-parse',':3:pub')==git('rev-parse','HEAD~2:private')
    print('three stages',h('--range','HEAD~1..HEAD'))
    git('update-index','--force-remove','pub')
    git('update-index','--index-info',data=('100644 '+git('rev-parse','topic:pub')+' 3\tpub\n').encode())
    print('stage 3 alone',h('--range','HEAD~1..HEAD'))
def aliases():
    allow('pub');put('private');commit();git('mv','private','pub');commit()
    print('renamed',result(),h())
    put('also-private');git('add','also-private')
    print('selected pub',result('pub'),result('pub','--history'))
def disk():
    put('private');commit();git('rm','-q','private');put('pub','clean');commit()
    allow('pub');put('pub')
    print('disk',h('--range','HEAD~1..HEAD'))
    git('add','pub');print('staged',h('--range','HEAD~1..HEAD'))
def folder():
    allow(secret+'/pub');put(secret+'/pub','ok');put(secret+'/private','other');git('add','.')
    print('staged siblings',result(secret+'/pub','--history'))
    commit()
    print('committed siblings',result(secret+'/pub','--history','--range','HEAD~1'))
    print('full history',result(secret+'/pub','--history'))
def rename():
    allow('pub');put('pub');commit();git('mv','pub','private');commit()
    git('rm','-q','private');commit()
    print(git('diff','--name-status','HEAD~2','HEAD~1'),git('show','HEAD~1:private'))
    print('range',h('--range','HEAD~2..HEAD'),'full',h())
def tagged():
    allow('pub');put('pub');git('add','pub');git('tag','release',':pub')
    print('committed paths:',git('ls-tree','--name-only','HEAD'))
    print('tag plus index',h())
    git('rm','-qf','pub');print('tag alone',h())
def shared():
    git('tag','base','HEAD')
    put('docs/'+secret,'ok');commit();allow('docs/'+secret)
    git('tag','tree','HEAD:docs')
    print('default',h(),'tags',h('--range=--tags'))
    print(run('--history','--range=--tags')['hits'][0]['where'])
def uppercase():
    put('docs/file','clean');commit();commit('middle')
    git('rm','-qr','docs');commit()
    s=git('cat-file','commit','HEAD~1')+'\n'
    allow(term='docs/file')
    tree=s.splitlines()[0][5:]
    for t in (tree,tree.upper()):
        obj=raw('commit',('tree '+t+'\n'+s.split('\n',1)[1]).encode())
        print('lower' if t==tree else 'upper',git('ls-tree','-r','--name-only',obj,'docs'),h('--range','HEAD~2..'+obj))
def trees():
    put('ok/file');commit();allow('ok/file')
    s=git('cat-file','commit','HEAD')+'\n'
    for n,obj in [('100644 private','HEAD:ok/file'),('100644 private/','HEAD:ok/file'),('040000 private','HEAD:ok'),('4440000 private','HEAD:ok')]:
        tree=raw('tree',n.encode()+b'\0'+bytes.fromhex(git('rev-parse',obj)))
        c=raw('commit',('tree '+tree+'\n'+s.split('\n',1)[1]).encode());git('branch','other',c)
        print(n.split()[0],git('ls-tree','-r','--name-only',c),h());git('branch','-D','other')
def ids():
    commit();allow(ident)
    s=git('cat-file','commit','HEAD')+'\n'
    for label,line in [('tab','A\t'+secret+' <x>'),('U+0085','A\u0085'+secret+' <x>'),('spaces','    <'+secret+'>')]:
        data='\n'.join('author '+line+' 1 +0000' if x.startswith('author ') else x for x in s.split('\n'))
        print(label,h('--range',raw('commit',data.encode())))
def enc():
    commit()
    s=git('cat-file','commit','HEAD').split('\n\n')[0].encode()
    for enc,msg,term in [('SHIFT_JIS',b'abc\\123','abc¥123'),('idna',b'hello','café77'),('ascii',b'caf\xe977','café77'),('UTF-8',b'caf\xe977','café77'),('iso-8859-1',b'caf\xe977','café77')]:
        obj=raw('commit',s+b'\nencoding '+enc.encode()+b'\n\n'+msg+b'\n')
        allow(term=term)
        if enc=='SHIFT_JIS':print('git',git('log','-1','--format=%B',obj),'python',msg.decode(enc))
        print(enc,h('--range',obj))
def redact():
    allow(term=secret,word=True);put('X'+secret+'.md');commit()
    print(run()['hits'][0]['where'])
    s=git('cat-file','commit','HEAD').split('\n\n')[0].encode()
    sha=raw('commit',s+b'\nencoding xcanary77\n\nok\n')
    print(run('--history','--range',sha)['result'])
def layer():
    from harnesslib import selftest
    settings.write_text('{"terms":[{"term":"spare","term":"other","public_in":[{"repository":"'+first+'","where":["'+secret+'"]}]}]}')
    terms=selftest.case_terms(str(settings),str(d/'missing'))
    print('CLI',result(),'private strings',terms,'injection problems',selftest.leaked(terms,secret,json.dumps({'x':secret})))
def link():
    from harnesslib import selftest
    fixture=d/'fixture';(fixture/'personal').mkdir(parents=True);(fixture/'project').mkdir()
    (fixture/'project'/'safe').write_text('clean')
    (fixture/'cmd.json').write_text(json.dumps(dict(argv=['check'],git=True)))
    (fixture/'expect.json').write_text(json.dumps(dict(verdict='PASS',reason_contains='0 hits')))
    allow('safe')
    before=settings.read_text().replace(first,'<first-commit>')
    settings.write_text(before)
    (fixture/'personal/content.json').write_text(before)
    (fixture/'personal/content.json.new').symlink_to(settings)
    print('case passed',selftest.run_case('content','positive',str(fixture),[])[0],'external file changed',settings.read_text()!=before)
def cost():
    from harnesslib import content as c
    allow('*')
    for n in [200,400,800]:
        put('pub',(secret+'\n')*n)
        git('add','pub');sha=git('rev-parse',':pub')
        git('update-index','--index-info',data=''.join('100644 '+sha+'\tf'+str(i)+'\n' for i in range(n)).encode())
        tracemalloc.start()
        with contextlib.redirect_stdout(io.StringIO()):
            assert c.main(['check',str(repo/'pub'),'--root',str(repo),'--history'])==0
        print(n,round(tracemalloc.get_traced_memory()[1]/2**20,1),'MiB')
        tracemalloc.stop()
def sparse():
    from harnesslib import selftest
    case='positive-public-sparse-checkout'
    fixture=d/case
    shutil.copytree(source/'fixtures/content'/case,fixture)
    print('original',selftest.run_case('content',case,str(fixture),[])[0])
    cmd=json.loads((fixture/'cmd.json').read_text());cmd['steps']=[]
    (fixture/'cmd.json').write_text(json.dumps(cmd))
    print('without sparse step',selftest.run_case('content',case,str(fixture),[])[0])
def limits():
    (repo/'file').write_bytes(secret.encode('utf-16-le'))
    commit();allow()
    print('UTF-16LE',h());put('file');git('stash','push','-qm','test')
    print('stash default',h(),'all refs',h('--range=--all'))
for name in sys.argv[1:]:
    with tempfile.TemporaryDirectory(dir=base/'tmp') as tmp:
        d=Path(tmp);repo=d/'repo';repo.mkdir()
        settings=d/'config/content.json';settings.parent.mkdir()
        os.environ['HARNESS_CONFIG_HOME']=str(settings.parent)
        git('init','-q','-b','main');put('safe','clean');first=commit('initial')
        print(name,flush=True);globals()[name]()
