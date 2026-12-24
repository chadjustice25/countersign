from common import *
sys.path.insert(0,str(base.parent/'src'))
from harnesslib.selftest import leaked
r=Repo(dict(term='Vella',word=True,case_sensitive=True),'twig-mill')
r.write('xvella.txt','twig-mill\n')
r.commit()
data=[]
for flags in ([],['--json']):
    p=sp.run([sys.executable,harness,'content','check',*flags],cwd=r.root,env=dict(os.environ,HARNESS_CONFIG_HOME=str(r.config)),stdout=sp.PIPE,stderr=sp.STDOUT)
    data.append(p.stdout.decode())
print(data[0].splitlines()[0])
print(json.loads(data[1])['hits'])
print(leaked(['Vella','twig-mill'],*data))
