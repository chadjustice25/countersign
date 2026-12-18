from pathlib import Path
src=Path(__file__).with_name('probe.py').read_text()
exec(src[:src.index('tests=[bare')])
sys.path.insert(0,str(base.parent))
def raw(kind,s):
    return git('hash-object','--literally','-w','-t',kind,'--stdin',data=s)
def identbad():
    allow(ident)
    commit()
    original=git('cat-file','commit','HEAD')+'\n'
    for line in ['author '+secret+'<me@x> 1 +0000','author '+secret+' <> 1 +0000','author <'+secret+'> 1 +0000','author A <'+secret+' has spaces> 1 +0000','author A\x00'+secret+' <x> 1 +0000','author A <x> 1 +9999','author\tX <x> 1 +0000\nauthor '+secret+' <x> 1 +0000','author '+secret+' <x> 1 +0000\n continued']:
        if secret not in line: line=line.replace('A',secret)
        print(repr(line))
        s='\n'.join(line if x.startswith('author ') else x for x in original.split('\n'))
        sha=raw('commit',s)
        print(sp.run(['git','fsck','--no-dangling','--strict',sha],cwd=repo,capture_output=True,text=True).stderr.split(sha+':')[-1][:85])
        hist('--range',sha)
    git('tag','-a','v1','-m','clean')
    tag=git('cat-file','tag','v1')+'\n'
    for h in ['tagger','tagger\tFake <x> 1 +0000','tagger F <x> 1 +0000','bad']:
        s=tag.replace('tagger Test',h+'\ntagger '+secret)
        print(repr(h));hist('--range',raw('tag',s))
def tagshare():
    put('docs/file');commit();allow('docs/file')
    hist()
    git('tag','b','HEAD:docs/file');hist()
    git('tag','t','HEAD:docs');hist()
    git('tag','-a','nested','-m','clean','t');hist()
def ranged():
    put('pub');commit();allow('pub')
    git('switch','-qc','side');git('mv','pub','private');commit();git('switch','-q','main')
    hist('--range','HEAD');hist()
def moves():
    put('before/file','ok');commit()
    git('mv','before',secret);commit()
    git('rm','-qr',secret);commit()
    allow(secret+'/other')
    hist('--range','HEAD~2..HEAD');hist()
    allow('*.zzz',term=secret+'/file')
    hist('--range','HEAD~2..HEAD');hist()
def aliasindex():
    put('pub');commit();allow('pub')
    put('private');git('add','private');(repo/'private').unlink()
    hist();hist(str(repo/'pub'))
    git('restore','--staged','private');put('private','ok');git('add','private');put('private')
    hist()
def partial2():
    put('private');commit();git('rm','-q','private');put('pub',secret+'!');commit()
    git('config','uploadpack.allowFilter','true')
    clone=d/'partial'
    git('clone','-q','--filter=blob:none',repo.as_uri(),str(clone))
    print('missing',sum(s.startswith('?') for s in git('rev-list','--objects','--all','--missing=print',cwd=clone).splitlines()))
    allow('pub');check(folder=clone);hist('--range','HEAD~1..HEAD',folder=clone)
    git('sparse-checkout','init','--no-cone');git('sparse-checkout','set','--no-cone','/safe')
    print('sparse', (repo/'pub').exists());hist()
def graft():
    allow('pub',ident)
    git('switch','-q','--orphan','other');put('pub');other=commit('other',GIT_AUTHOR_NAME=secret)
    (repo/'.git/info/grafts').write_text(other+' '+first+'\n')
    hist();check()
    (repo/'.git/info/grafts').unlink()
    git('replace','--graft',other,first)
    hist();check()
    git('switch','-q','main');hist('--range=--all')
def sm():
    put('pub');commit();allow('pub')
    git('update-index','--add','--cacheinfo','160000,'+first+',module')
    hist();check();git('commit','-qm','link');git('rm','--cached','module');commit()
    hist()
def real():
    who=dict(GIT_AUTHOR_NAME='First Writer',GIT_COMMITTER_NAME='First Writer')
    put('README.md','https://example.invalid/'+secret+'/tool')
    put('pyproject.toml','owner="'+secret+'"');put('LICENSE','Copyright First Writer')
    commit(**who);git('switch','-qc','topic');put('f','nothing');commit(GIT_AUTHOR_NAME='Second Writer',GIT_COMMITTER_NAME='Second Writer')
    git('switch','-q','main');put('g','nothing');commit(**who)
    git('merge','-q','--no-edit','topic',**who)
    git('tag','-a','v1','-m','release',**who);git('tag','-a','v2','-m','nested','v1',**who)
    allow('README.md','pyproject.toml',more=[dict(term='First Writer',public_in=[dict(repository=first,where=[ident,'LICENSE'])])])
    hist();hist('--range=--all')
    commit('Co-authored-by: First Writer <a@b>',**who);hist()
def extra():
    allow(ident)
    commit()
    s=git('cat-file','commit','HEAD')+'\n'
    for tail in ['encoding UTF-8\ngpgsig -----BEGIN PGP SIGNATURE-----\n author '+secret+' <x> 1 +0000\n -----END PGP SIGNATURE-----','authorish '+secret+' <x> 1 +0000','encoding '+secret, 'committer '+secret+' <x> 1 +0000']:
        hist('--range',raw('commit',s.replace('\n\n','\n'+tail+'\n\n')))
    git('tag','-a','v1','-m','clean')
    s=git('cat-file','tag','v1')+'\n'
    hist('--range',raw('tag',s+'-----BEGIN PGP SIGNATURE-----\ntagger '+secret+' <x> 1 +0000\n-----END PGP SIGNATURE-----\n'))
def cfg2():
    from harnesslib.content import usable_place
    import fnmatch
    for p in ['[z-a]','[.]','[.][.]/x','[/]abc','[x/../y]',' README.md','README.md ','docs/\u0081file','foo[/-0]bar']:
        print(repr(p),usable_place(p),fnmatch.translate(p))
        allow(p);check(cmd=('config','check','content'))
    settings.write_text('{"terms":[{"term":"987654321","public_in":[{"repository":987654321e999,"where":["file"]}]}]}')
    for cmd in [('config','show','content'),('config','check','content'),('content','check')]:
        for j in [True,False]: check(cmd=cmd,j=j)
def slash():
    put(secret+'/file','clean');commit();git('rm','-qr',secret);commit()
    allow('other',term=secret+'/');hist()
def hidden():
    from harnesslib.selftest import case_terms
    for data in [dict(terms=[dict(term=secret,public_in=[dict(where=['other-secret'])])]),dict(terms=['public_in']),dict(terms=[dict(term=secret,public_in=[dict(repository=first,where=['CANARY77'])])]),dict(terms=[dict(term=secret,public_in=[dict(repository=first,where=['onepath'])])])]:
        settings.write_text(json.dumps(data));print(data, case_terms(str(settings),str(d/'missing')))
tests=[real,tagshare,ranged,moves,aliasindex,partial2,graft,sm,identbad,extra,cfg2,slash,hidden]
exec(src[src.index('for f in tests:'):])
