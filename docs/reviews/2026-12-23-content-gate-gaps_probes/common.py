from pathlib import Path
import os, sys, subprocess as sp, json, tempfile, time
base=Path(__file__).resolve().parent
harness=base.parent/'src/bin/harness'
def run(*args,data=None,cwd=None,check=True):
    return sp.run(args, cwd=cwd, input=data, stdout=sp.PIPE, check=check).stdout
class Repo:
    def __init__(self,*terms):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'r'
        self.config=Path(self.tmp.name)/'c'
        self.config.mkdir()
        self.terms(*terms)
        run('git','init','-qb','trunk',self.root)
        self.git('config','user.name','Nori Fig')
        self.git('config','user.email','nori@fig.invalid')
        self.git('config','gc.auto','0')
    def terms(self,*terms):
        (self.config/'content.json').write_text(json.dumps(dict(terms=terms)))
    def git(self,*args,data=None):
        return run('git',*args,data=data,cwd=self.root).rstrip(b'\n')
    def write(self,p,text='clear\n'):
        f=self.root/p
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(text.encode() if isinstance(text,str) else text)
    def commit(self,m='start'):
        self.git('add','-A')
        self.git('commit','-qm',m)
    def check(self,*args,script=harness):
        env=dict(os.environ,HARNESS_CONFIG_HOME=str(self.config))
        t=time.perf_counter()
        p=sp.run([sys.executable,script,'content','check',*args],cwd=self.root,env=env,stdout=sp.PIPE,stderr=sp.STDOUT)
        self.elapsed=time.perf_counter()-t
        print(p.stdout.decode().strip(),flush=True)
        return p.returncode
