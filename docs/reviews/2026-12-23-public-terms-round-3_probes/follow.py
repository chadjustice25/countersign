from pathlib import Path
exec(Path(__file__).with_name('review.py').read_text().split('for name in sys.argv[1:]')[0])
def rootcase():
    put('docs/x');commit()
    allow('docs/x')
    tree=git('rev-parse','HEAD:docs')
    for t in (tree,tree.upper()):
        s='tree '+t+'\nparent '+git('rev-parse','HEAD')+'\nauthor Test <test@example.invalid> 1 +0000\ncommitter Test <test@example.invalid> 1 +0000\n\nclean\n'
        obj=raw('commit',s.encode())
        git('update-ref','refs/heads/side',obj)
        print('lower' if t==tree else 'upper',git('ls-tree','-r','--name-only',obj),h(),h('--range','HEAD'))
def statpath():
    put('docs/x');commit();allow('docs/x')
    obj=git('rev-parse','HEAD:docs/x')
    for name in ('private','private/'):
        tree=raw('tree',b'100644 '+name.encode()+b'\0'+bytes.fromhex(obj))
        side=git('commit-tree',tree,'-p','HEAD','-m','side')
        git('update-ref','refs/heads/side',side)
        print(git('ls-tree','-r','--name-only',side),h('--range','HEAD'))
def wordpath():
    from harnesslib import selftest
    allow(term='acct/'+secret+'/',word=True)
    put('acct/'+secret+'/file','acct/'+secret+'/');commit()
    data=run('--history')
    print([hit['where'] for hit in data['hits']])
    print(selftest.leaked(selftest.case_terms(str(settings),str(d/'missing')),'',json.dumps(data)))
def tagonly():
    allow('pub');put('pub');commit()
    git('switch','-qc','topic');git('mv','pub','private');commit()
    git('tag','t','HEAD^{tree}');git('switch','-q','main');git('branch','-D','topic')
    print('default',h(),'HEAD',h('--range','HEAD'))
def speccheck():
    for val in ('NaN','Infinity','-Infinity','987654321e999'):
        settings.write_text('{"terms":["'+val+'"],"notes":'+val+'}')
        print(run()['result'])
def shallow():
    allow('pub');put('pub');git('add','pub');(repo/'.git/shallow').write_text(first+'\n')
    os.environ['GIT_SHALLOW_FILE']=str(d/'missing')
    print(result(),h());del os.environ['GIT_SHALLOW_FILE']
def ascii_ids():
    commit();allow(ident)
    s=git('cat-file','commit','HEAD')+'\n'
    for label,line in [('space','A <'+secret+' b> 1 +0000'),('empty',secret+' <> 1 +0000'),('zone',secret+' <x> 1 +9999'),('continuation',secret+' <x> 1 +0000\n more')]:
        data='\n'.join('author '+line if x.startswith('author ') else x for x in s.split('\n'))
        print(label,h('--range',raw('commit',data.encode())))
def real():
    put('pub');commit();git('switch','-qc','side');git('mv','pub','renamed');commit()
    git('switch','-q','main');put('x','ok');commit();git('merge','-q','--no-edit','side')
    git('tag','-a','v1','-m','clean');git('tag','release','HEAD')
    git('update-ref','refs/remotes/upstream/main','HEAD')
    allow('pub','renamed')
    for rng in ([],['--range','HEAD~1..HEAD'],['--range=--tags'],['--range=--remotes']):
        print(rng,h(*rng))
exec('for name in sys.argv[1:]'+Path(__file__).with_name('review.py').read_text().split('for name in sys.argv[1:]')[1])
