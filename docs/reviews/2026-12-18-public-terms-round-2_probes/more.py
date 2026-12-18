from pathlib import Path
exec(Path(__file__).with_name('second.py').read_text().split('tests=[real')[0])
def narrowed():
    put('before/file','ok');commit()
    git('mv','before',secret);put(secret+'/allowed','ok2')
    # Keep the old subtree intact under a new path.
    (repo/secret/'private').mkdir()
    git('mv',secret+'/file',secret+'/private/file')
    commit()
    git('rm','-qr',secret);commit()
    allow(secret+'/allowed')
    print(git('ls-tree','-r','HEAD~1'));print(git('rev-list','--objects','HEAD~2..HEAD'))
    hist('--range','HEAD~2..HEAD');hist()
def sparse():
    put('pub');commit()
    git('sparse-checkout','init','--no-cone');git('sparse-checkout','set','--no-cone','/safe')
    print('sparse', (repo/'pub').exists());allow('pub');check();hist()
def older():
    put('private');commit();git('mv','private','pub');commit();allow('pub')
    hist('--range','HEAD~1..HEAD');hist()
def hiddenparent():
    commit();s=git('cat-file','commit','HEAD')+'\n'
    val='deadbeef'*5
    allow(ident,term=val)
    for key in ['parent','other']:
        sha=raw('commit',s.replace('\n\n','\n'+key+' '+val+'\n\n'))
        print(git('rev-list','--parents',sha));hist('--range',sha)
def fields():
    commit();s=git('cat-file','commit','HEAD')+'\n';allow(ident)
    for label in ['committer','author']:
        lines=s.split('\n')
        line=next(x for x in lines if x.startswith(label+' '))
        lines.remove(line)
        lines.insert(lines.index(''),'encoding UTF-8')
        lines.insert(lines.index(''),line.replace('Test',secret))
        sha=raw('commit','\n'.join(lines))
        print(label,repr(git('show','-s','--format=%an/%cn',sha)));hist('--range',sha)
def who():
    commit();s=git('cat-file','commit','HEAD')+'\n'
    allow(ident)
    tagname='v1';git('tag','-a',tagname,'-m','clean')
    tag=git('cat-file','tag',tagname)+'\n'
    for data,key,kind in [(s,'author','commit'),(s,'committer','commit'),(tag,'tagger','tag')]:
        p=raw(kind,data.replace(key+' Test <',key+' '+secret+'<'))
        print(key,sp.run(['git','fsck','--strict','--no-dangling',p],cwd=repo, capture_output=True,text=True).stderr.splitlines()[:3])
        hist('--range',p)
def duplicate():
    commit();allow(ident)
    s=git('cat-file','commit','HEAD')+'\n'
    sha=raw('commit',s.replace('\n\n','\ncommitter '+secret+' <x> 1 +0000\n\n'))
    hist('--range',sha)
def reg():
    put('pub');commit();allow('pub')
    clone=d/'clone';git('clone','-q','--depth=2',repo.as_uri(),str(clone))
    os.environ['GIT_SHALLOW_FILE']=str(d/'absent')
    print(git('rev-parse','--is-shallow-repository',cwd=clone))
    check(folder=clone);hist(folder=clone)
    del os.environ['GIT_SHALLOW_FILE']
def settingsleak():
    from harnesslib import selftest
    import unittest.mock as mock
    fixture=d/'fixture';(fixture/'personal').mkdir(parents=True);(fixture/'project').mkdir()
    (fixture/'project'/'safe').write_text('clean')
    (fixture/'cmd.json').write_text(json.dumps(dict(argv=['check'],git=True)))
    for term,leaked,location,both in [('public_in','public_in','safe',True),('élève','élève','safe',False),('sensitive','secretpath','secretpath',True),('sensitive','secretpath','safe',True)]:
        allow(location,term=term,root='<first-commit>')
        (fixture/'personal/content.json').write_text(settings.read_text())
        (fixture/'expect.json').write_text(json.dumps(dict(verdict='PASS',reason_contains='0 hits')))
        realrun=sp.run
        def inject(cmd,*a,**kw):
            proc=realrun(cmd,*a,**kw)
            if 'content' in cmd and 'check' in cmd:
                if '--json' in cmd: proc.stdout=json.dumps(dict(json.loads(proc.stdout),leaked=leaked)).encode()
                elif both: proc.stdout=leaked.encode()+b'\n'+proc.stdout
            return proc
        with mock.patch.object(sp,'run',inject):print(term,leaked,location,selftest.run_case('content','positive',str(fixture),[]))
    (fixture/'personal/content.json').write_text('{"terms":[{"term":"abc","term":"xyz","public_in":[{"repository":"<first-commit>","where":["safe"]}]}]}')
    print('duplicate keys',selftest.run_case('content','positive',str(fixture),[]))
def masks():
    put('acct/'+secret+'/file','clean');commit();git('rm','-qr','acct');commit()
    allow('other',term='acct/'+secret+'/');hist();hist(j=False)
def positivefail():
    put('safe','ok');commit()
    allow(ident)
    git('tag','-a','t','-m','clean',GIT_COMMITTER_NAME=secret)
    s=git('cat-file','tag','t')+'\n'
    obj=raw('tag',s.replace('tagger '+secret,'tagger '+secret).replace('clean','tagger '+secret+' <x> 1 +0000'))
    hist('--range',obj)
def exposed():
    put('docs/'+secret,'clean');commit()
    allow('docs/*')
    git('tag','t','HEAD:docs');hist()
    git('tag','b','HEAD:docs/'+secret);hist()
tests=[narrowed,sparse,older,hiddenparent,fields,who,duplicate,reg,settingsleak,masks,positivefail,exposed]
exec(src[src.index('for f in tests:'):])
