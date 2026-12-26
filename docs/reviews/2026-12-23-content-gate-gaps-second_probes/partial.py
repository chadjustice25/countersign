from lab import *
import shlex
seed()
draft()
write(repo/cfg,skip)
git('add',cfg)
hook=repo/'.git/hooks/pre-commit'
write(hook,'#!/bin/sh\nset -e\ngit show :.harness/content.json\ngit show :draft.txt\n'+shlex.join([sys.executable,str(tool),'content','check','--history'])+'\n')
hook.chmod(0o755)
p=sp.run(['git','commit','--only','-qm','partial','--','draft.txt'],cwd=repo,capture_output=True,text=True)
print('pre-commit:')
print((p.stdout+p.stderr).strip())
print('commit exit:',p.returncode)
print('HEAD config:',git('show','HEAD:'+cfg))
print('HEAD draft:',git('show','HEAD:draft.txt'))
remove()
