from pathlib import Path
import os, subprocess as sp, json, sys, tempfile, shutil
BASE=Path(__file__).resolve().parent
os.environ.update(HOME=str(BASE/'home'),TMPDIR=str(BASE/'tmp'),PYTHONDONTWRITEBYTECODE='1',GIT_AUTHOR_NAME='Lark Finch',GIT_AUTHOR_EMAIL='lark@example.invalid',GIT_COMMITTER_NAME='Lark Finch',GIT_COMMITTER_EMAIL='lark@example.invalid',LC_ALL='C',GIT_CONFIG_NOSYSTEM='1')
os.environ.pop("HARNESS_POLICY_DIR",None)
tool=BASE.parent/'src/bin/harness'
box=Path(tempfile.mkdtemp(dir=BASE/'tmp'))
repo=box/'orchard'
repo.mkdir()
home=box/'personal'
os.environ['HARNESS_CONFIG_HOME']=str(home)
private='flint-orchid'
cfg='.harness/content.json'
skip='{"exclude":["draft.txt"]}'
empty='{"exclude":[]}'
def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data,str) else data)
def personal(*terms):
    write(home/'content.json', json.dumps(dict(terms=terms)))
personal(private)
def git(*args, cwd=repo, rc=0, data=None):
    p=sp.run(['git','-C',str(cwd),*args],input=data,capture_output=True)
    if p.returncode!=rc: raise RuntimeError(args,p.returncode,p.stderr)
    return p.stdout.decode().rstrip('\n')
def check(*args,root=repo,cmd=('content','check'),rc=None,exe=None,env=None,cwd=repo):
    p=sp.run([sys.executable,str(exe or tool),*cmd,*args,'--root',str(root)],cwd=cwd,env=env,stdout=sp.PIPE,stderr=sp.STDOUT)
    s=p.stdout.decode().strip()
    if rc!=None: assert p.returncode==rc, (args,s)
    return s
def init(*args):
    git('init','-q','-b','trunk',*args)
def commit(msg='base'):
    git('add','-A')
    git('commit','-qm',msg)
def seed(root=repo,config=empty):
    init()
    write(root/'plain.txt','clean\n')
    if config!=None:write(root/cfg,config+'\n')
    commit()
def draft(root=repo):
    write(root/'draft.txt',private+'\n')
    git('add','draft.txt',cwd=root)
def remove():
    shutil.rmtree(box)
