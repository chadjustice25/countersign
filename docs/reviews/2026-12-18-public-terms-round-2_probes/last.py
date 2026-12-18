from pathlib import Path
exec(Path(__file__).with_name('second.py').read_text().split('tests=[real')[0])
def symlink():
    from harnesslib import selftest
    fixture=d/'fixture';(fixture/'personal').mkdir(parents=True);(fixture/'project').mkdir()
    (fixture/'project'/'safe').write_text('clean')
    (fixture/'cmd.json').write_text(json.dumps(dict(argv=['check'],git=True)))
    (fixture/'expect.json').write_text(json.dumps(dict(verdict='PASS',reason_contains='0 hits')))
    allow('safe',root='<first-commit>')
    (fixture/'personal/content.json').symlink_to(settings)
    before=settings.read_text()
    print(selftest.run_case('content','positive',str(fixture),[]))
    print('external fixture target changed?',settings.read_text()!=before,'placeholder gone?', '<first-commit>' not in settings.read_text())
def submodule():
    other=d/'source';other.mkdir()
    git('init','-q','-b','main',cwd=other)
    (other/'pub').write_text(secret)
    git('add','pub',cwd=other);git('commit','-qm','module',cwd=other)
    child=git('rev-parse','HEAD',cwd=other)
    git('-c','protocol.file.allow=always','submodule','add','-q',str(other),'sub');commit()
    allow('pub')
    hist();hist(folder=repo/'sub')
    allow('pub',root=child);hist(folder=repo/'sub')
def malformedfirst():
    commit();allow(ident)
    git('tag','-a','v1','-m','clean')
    tag=git('cat-file','tag','v1')+'\n'
    for head in ['tagger','tagger\tOther <x> 1 +0000','tagger Other <x> 1 +0000']:
        obj=raw('tag',tag.replace('tagger Test',head+'\ntagger '+secret))
        git('update-ref','refs/tags/v2',obj)
        print(repr(head),repr(git('for-each-ref','--format=%(taggername)','refs/tags/v2')))
        hist()
def tagdirect():
    put('pub');commit();allow('pub')
    git('tag','-a','v1','-m','clean','HEAD:pub');git('tag','-a','v2','-m','clean','v1')
    print(git('rev-parse','v2^{}','HEAD:pub'))
    hist()
def compact():
    allow('pub',ident)
    put('pub');commit(GIT_AUTHOR_NAME=secret)
    git('switch','-qc','side');put('new','x');commit()
    git('switch','-q','main');git('merge','-q','--no-ff','--no-edit','side')
    git('commit-graph','write','--reachable')
    hist();hist('--range','HEAD~1..HEAD')
def extended():
    import fnmatch
    for w in ['foo[./]bar','docs[//]README.md','[!/]*/README.md','docs[/]README.md','[x/../y]','[.]/x','[z-a].md']:
        allow(w);print(w,fnmatch.fnmatchcase('docs/README.md',w),run(cmd=('config','check','content'),j=False)[0])
tests=[symlink,submodule,malformedfirst,tagdirect,compact,extended]
exec(src[src.index('for f in tests:'):])
