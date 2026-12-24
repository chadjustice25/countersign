from lab import *
seed()
draft()
place=box/'ivory-brook'
for p in ('harnesslib','bin'): shutil.copytree(tool.parents[1]/p,place/p,symlinks=True)
personal(private,place.name)
write(repo/cfg,'{"_info":'+'['*5000+']'*5000+'}')
git('add',cfg)
write(repo/cfg,skip)
for exe in (place/'bin/harness',):
    p=sp.run([sys.executable,str(exe),'content','check','--json'],cwd=repo,capture_output=True,text=True)
    print('exit',p.returncode,'stdout',p.stdout.strip() or 'empty')
    if p.stderr:
        print(next((x[x.index(place.name):] for x in p.stderr.splitlines() if place.name+'/harnesslib/content.py' in x and "staged_exclude" in x),'no path'))
        print(p.stderr.splitlines()[-1])
remove()
