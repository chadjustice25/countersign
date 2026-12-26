from pathlib import Path
import os,re,tempfile,subprocess as sp,json,sys
base=Path.cwd();h=base/'src/bin/harness'
guide=(base/'src/docs/GUIDE.md').read_text()
contract=(base/'src/docs/CONTRACTS.md').read_text()
d=Path(tempfile.mkdtemp(dir=base/'scratch'));os.chdir(d)
os.environ.update(HARNESS_CONFIG_HOME=str(d/'local'),GIT_AUTHOR_NAME='Plum',GIT_AUTHOR_EMAIL='plum@example.invalid',GIT_COMMITTER_NAME='Plum',GIT_COMMITTER_EMAIL='plum@example.invalid')
def git(*args):return sp.check_output(['git',*args],text=True).strip()
def run(*args,obj=None):
 p=sp.run([sys.executable,h,*args],input=json.dumps(obj) if obj else None,text=True,capture_output=True)
 return str(p.returncode)+' '+((p.stdout+p.stderr).strip().splitlines() or ['silent'])[-1]
git('init','-q','-b','main')
for folder in ['.harness','local','docs/tasks','checks','lane','findings']:Path(folder).mkdir(parents=True)
def write(f,dat):Path(f).write_text(json.dumps(dat))
def section(text,start,end):return '\n'.join(text.splitlines()[start-1:end])+'\n'
spec=section(guide,68,95);gate=Path('checks/greeting.sh');gate.write_text(section(guide,59,64));gate.chmod(0o755)
file=Path('docs/tasks/001-greeting.md');file.write_text(spec)
git('add','.');git('commit','-qm','demo')
mode=sys.argv[1]
if mode=='lint':
 for k,v in [('routing',{'model':'finch'}),('routing',{'engine':'bogus','model':'finch'}),('routing',{'lane':'bogus'}),('spec_version',True),('owns',None),('gate',None),('budget',{'max_atempts':9}),('budget',{'max_attempts':9})]:
  a,b,c=spec.split('```');hdr=json.loads(b.split('\n',1)[1]);hdr[k]=v
  file.write_text(a+'```harness-spec\n'+json.dumps(hdr)+'\n```'+c)
  print(k,v,run('lint'))
 for bullet in ['* missing','- missing','- `thing`']:
  file.write_text(spec.replace('- `checks/greeting.sh` passes on the commit.',bullet));print(bullet,run('lint'))
 s=spec.replace('"family":','"parallel_safe":true,"family":')
 file.write_text(s);Path('docs/tasks/002-bud.md').write_text(s.replace('001-greeting','002-bud'))
 print('default',run('lint'),run('lint','--parallel'))
 write('.harness/lint.json',dict(checks={'shared-owner':'off'}))
 print('off',run('lint'),run('lint','--parallel'))
if mode=='gate':
 gate.write_text('#!/bin/sh\nif [ "$BUD_SHADE" = "violet" ]; then echo "PASS bud: saw violet"; else echo "PASS bud: absent"; fi\n')
 git('commit','-qam','gate')
 os.environ['BUD_SHADE']='violet'
 print(run('gate',str(file),'--worktree','lane'))
 write('.harness/gate.json',{'env':{'pass':['BUD_SHADE']}})
 print(git('status','--short','-uall'))
 print(run('gate',str(file),'--worktree','lane'))
 for ec in [1,3]:
  gate.write_text('#!/bin/sh\nexit '+str(ec)+'\n')
  file.write_text(spec.replace('"argv":','"exit_map":{"1":"ERROR","3":"FAIL"},"argv":'))
  print('exit',ec,run('gate',str(file),'--worktree','lane'))
if mode=='research':
 doc=json.loads(contract.split('The smallest valid file')[1].split('```json')[1].split('```')[0]);r=doc[0]
 def check(label,*opts):
  write('lane.json',doc);print(label,run('validate','--rules','research-lane','lane.json',*opts))
 check('sample')
 r['facts']['status']['last_commit']='20261220';check('compact');r['facts']['status'].pop('last_commit')
 r['scores']['extra']=r['scores']['terrain'];check('extra');del r['scores']['extra']
 r['scores']['terrain']['source_urls']=['http'];check('score http')
 r['sources']=[{'url':'http'}];check('source http')
 r['sources']=[{'url':'/madeup'}];check('absolute');check('shared','--shared')
 p=Path('bud.txt');p.write_text('no URL');git('add','bud.txt');git('commit','-qm','initial');oid=git('rev-parse','HEAD')
 r['sources']=[{'url':'./bud.txt'}];check('plain')
 p.write_text('https://example.invalid/bud');check('only disk')
 r['sources'][0]['commit']=oid;check('pinned')
 del r['sources'][0]['commit'];p.unlink();check('missing')
 p.write_bytes(b'\x00\x00');check('NUL')
 p.write_bytes(b'\xff');check('invalid UTF8')
if mode=='hook':
 cfg=json.loads(section(guide,230,233));write('.harness/project.json',cfg);f=Path('findings/bud.json');f.write_text('[')
 os.environ['CLAUDE_PROJECT_DIR']=str(d)
 payload=dict(cwd=str(d),hook_event_name='PostToolUse',tool_name='Write',tool_input=dict(file_path=str(f.resolve())))
 print('guide',run('hook','post-tool-use-validate',obj=payload))
 Path('local/project.json').write_text('[')
 print('bad personal',run('hook','post-tool-use-validate',obj=payload))
 cfg['hooks']['post-tool-use-validate']['outputs']=[];write('.harness/project.json',cfg)
 print('empty',run('hook','post-tool-use-validate',obj=payload))
if mode=='config':
 example=guide.split('A person\'s registry file turns on')[1].split('```json')[1].split('```')[0]
 reg=json.loads(example.replace("<your plan's name>",'bud').replace('<your reset day>','monday').replace('HH:MM','12:00'))
 write('local/registry.json',reg);print('guide',run('config','check','registry'))
 reg['providers']['openai'].pop('at_limit');write('local/registry.json',reg);print('missing limit',run('config','check','registry'))
 for k in ['registry','gate','project','content','lint']:
  Path('local/'+k+'.json').write_text('[');print(k,run('config','check',k))
 for args in [('registry','sync','--check'),('lint',),('content','check'),('gate',str(file),'--worktree','lane')]:print(args,run(*args))
if mode=='commands':
 for cmd in ['route','estimate','checkpoint','hook','lint','validate','registry','log','content','gate','config','selftest']:
  print(cmd,run(cmd,'--bad-opt')[:70])
