import json,os,subprocess as sp,sys,tempfile
from pathlib import Path
base=Path.cwd();h=base/'src/bin/harness'
d=Path(tempfile.mkdtemp(dir=base/'scratch'));os.chdir(d);sp.run(['git','init','-q'],check=True)
os.environ.update(HARNESS_SWAP_USED_MB='none',HARNESS_CONFIG_HOME=str(d/'local'),HARNESS_IDENTITY=str(d/'local/identity.json'))
Path('local').mkdir();Path('.harness').mkdir();Path('.harness/project.json').write_text('{}')
def write(f,dat):Path(f).write_text(json.dumps(dat))
def session(actor='Lark',sid='face1234'):
 write('local/identity.json',dict(actor=actor,machine='moss'));os.environ['HARNESS_SESSION_ID']=sid
def time(t):os.environ['HARNESS_NOW']='2026-12-20T'+t
def run(*args,obj=None,expect=0):
 p=sp.run([sys.executable,h,*args],input=json.dumps(obj) if obj else None,text=True,capture_output=True)
 if expect!=None and p.returncode!=expect:raise ValueError((args,p.returncode,p.stdout,p.stderr))
 return (p.stdout+p.stderr).strip()
def board():
 b=json.loads(run('scoreboard','--json'));assert b['validation']['verdict']=='PASS';return b
def start(u='sprig/bud:session=10',bal=None):
 return run('log','start','--orchestrator','human','--model','finch','--goal','reeds','--usage',u,*(['--balance','aqua='+bal] if bal else []))
def end(u):return run('log','end','--usage',u,'--concurrent','none')
def override():return run('log','override','--provider','sprig','--window','session','--reason','test',expect=None)
def task(pool):
 return run('log','append',obj=dict(record_type='task',task_id='001-bud',spec='spec.md',family='code',task_type='text',review_tier='P2',estimate_id=None,routing=dict(provider=pool,model_id='finch' if pool in ('aqua','aquaa') else 'jay',spawn_alias=None,effort=None,engine='hand',override=False)))
def attempt():
 write('gate.json',dict(task_id='001-bud',verdict='PASS',reason='PASS bud: ok',duration_ms=10))
 return run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','pass','--model-reported','finch','--cost-basis','metered','--spend-usd','3')
def pool():return dict(label='pool',billing='metered',enabled=True,spend_needs_approval=True,balance=dict(reserve_usd=2,max_age_days=7))
def model(provider):return dict(provider=provider,efforts=[],status='active',choose='policy')
reg=dict(providers=dict(aqua=pool(),mist=pool(),sprig=dict(label='sprig',billing='plan',enabled=True,plan='bud',at_limit='stop',pace=dict(windows=dict(session=dict(kind='rolling',hours=5,stop_pct=75))))),models=dict(finch=model('aqua'),jay=model('mist')))
write('.harness/registry.json',reg)
session();time('08:00Z')
mode=sys.argv[1]
if mode=='registry':
 f=Path('.claude/agents/harness-sonnet-high.md');f.parent.mkdir(parents=True);f.write_text('iris');f.chmod(0o200)
 print(run('registry','sync',expect=3));f.chmod(0o600);print('preserved:',f.read_text(),len(list(f.parent.iterdir())))
 f.write_bytes(b'\xffiris');print(run('registry','sync',expect=1).splitlines()[-1])
 f.parent.chmod(0o000)
 try:print(run('registry','sync',expect=3))
 finally:f.parent.chmod(0o700)
 sys.exit()
run('config','check','registry')
def money():
 b=board();print('validated',len(b['sessions']),'session(s)',[(k,r['own_spend_since_usd'],r['stopped']) for k,r in b['pace'].items() if k.startswith('aqua:balance')])
if mode in ('late','other','early','same'):
 start(bal='4')
 if mode=='early':task('aqua')
 time('08:05Z');attempt();money()
 if mode in ('other','early'):session('Pip','deadbeef');time('08:10Z');start()
 time('08:15Z');task('mist');money()
if mode=='actor':
 start('sprig/bud:session=10',bal='25')
 session('Pip');time('09:00Z');start('sprig/bud:session=90',bal='1')
 time('09:05Z');end('sprig/bud:session=98')
 b=board();print(b['result']);print([(s['actor'],s['status'],s['readings_start'],s['readings_end']) for s in b['sessions']])
 print([(k,r['pct']) for k,r in b['pace'].items() if k.startswith('sprig:')])
if mode=='override':
 for actor,sid,stamp in [('Lark','face1234','08:00Z'),('Pip','deadbeef','08:10Z')]:
  session(actor,sid);time(stamp);start('sprig/bud:session=90@11:00');print(override().split(':')[0])
 b=board();print('pace',[(k,r['overridden']['by']) for k,r in b['pace'].items() if k.startswith('sprig:')]);print('active',b['overrides']['active'])
if mode=='reset':
 start('sprig/bud:session=90@11:00')
 session('Pip','deadbeef');time('08:10Z');start('sprig/bud:session=92')
 print(override())
 session();time('08:20Z');print(override());print(board()['overrides']['active'])
if mode=='offset':
 time('10:00+02:00');start('sprig/bud:session=90@14:00')
 time('09:00Z');run('log','reading','--usage','sprig/bud:session=93@10:00')
 time('09:05Z');print(override().split(':')[0]);r=board()['pace']['sprig:session'];print('reset',r['resets_at'],'override until',r['overridden']['expires_at'])
if mode=='solo':
 start('sprig/bud:session=90@11:00',bal='25');override()
 session('Pip','deadbeef');time('08:10Z');start('petal/bud:weekly=1')
 b=board();print([(s['actor'],s['status']) for s in b['sessions']])
 for line in run('scoreboard').splitlines():
  if 'aqua:balance' in line or 'sprig:session:' in line:print(line.strip())
if mode=='same-second':
 start(bal='4');task('aqua');attempt();money()
 print([(r['record_type'],r['ts'],r.get('cost',{}).get('spend_usd')) for r in map(json.loads,next(Path('.harness/log').iterdir()).read_text().splitlines())])
if mode in ('extra','extra-crash','wrong','gate','unknown','error','single'):
 start(bal='4')
 time('08:01Z')
 extra=dict(record_type='review',task_id='001-bud',tier='P2',minutes=1,corrections=0,writer_provider='aqua',reviewer=dict(person='Wisp',agent=None,model=None,provider=None))
 if mode=='extra':
  task('aqua');attempt();money()
  time('08:15Z');print(run('log','append',obj=dict(extra,balances=[dict(provider='aqua',usd=4)])));money()
 if mode=='extra-crash':
  reg['providers']['openrouter']={'key':None}
  write('.harness/registry.json',reg)
  run('config','check','registry')
  print(run('log','append',obj=dict(extra,keys=2)))
  print(run('validate',str(next(Path('.harness/log').iterdir())),'--rules','evidence-log'))
  for label,file in [('before',base/'scratch/before/bin/harness'),('after',h)]:
   p=sp.run([sys.executable,file,'scoreboard'],text=True,capture_output=True)
   print(label,p.returncode,(p.stdout+p.stderr).strip().splitlines()[-1])
 if mode=='wrong':
  print(task('mistt'));print(attempt());money()
 if mode in ('gate','error','unknown'):
  write('gate.json',dict(task_id='001-bud',verdict='ERROR' if mode=='error' else 'PASS'))
  print(run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','retry' if mode=='error' else 'pass','--cost-basis','metered','--spend-usd','3','--model-reported','wisp',expect=None))
  money();print(board()['kills'])
 if mode=='single':
  end('sprig/bud:session=10')
  session('Pip','deadbeef');time('09:00Z');start('sprig/bud:session=30');task('aqua')
  b=board();print([(s['actor'],s['status']) for s in b['sessions']]);print([(k,p['usd'],p['stopped']) for k,p in b['pace'].items() if k.startswith('aqua:')])
if mode=='plans':
 start('sprig/bud:session=90@11:00')
 time('08:05Z');run('log','reading','--usage','sprig/fern:session=10@11:00')
 b=board();print([(k,p['pct'],p['fan_out_stopped']) for k,p in b['pace'].items() if k.startswith('sprig:')])
if mode=='sameid':
 session('Pip');start(bal='4');task('aqua');time('08:05Z');attempt();money()
 session('Lark');time('08:20Z');start();task('mist');money()
if mode=='misroute':
 start(bal='4');time('08:05Z')
 print(task('aquaa'));print(attempt())
 row=board()['pace']['aqua:balance'];print('spend',row['own_spend_since_usd'],'unattributed',row['unattributed_metered_attempts'],'stopped',row['stopped'])
if mode=='missing':
 start(bal='4');time('08:05Z')
 write('gate.json',dict(task_id='001-bud',verdict='PASS'))
 print(run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','pass','--cost-basis','metered','--spend-usd','3'))
 row=board()['pace']['aqua:balance'];print('spend',row['own_spend_since_usd'],'unattributed',row['unattributed_metered_attempts'],'stopped',row['stopped'])
if mode=='kill':
 start()
 for n in [1,2,3,8]:
  write('gate.json',dict(task_id='001-bud',verdict='FAIL' if n<8 else 'ERROR',reason='bad'))
  print(n,run('log','attempt','--gate-json','gate.json','--attempt',str(n),'--engine','hand','--outcome','retry',expect=None))
 print(board()['kills'])
if mode=='recheck':
 start(bal='4');time('08:01Z');attempt();time('08:02Z');task('mist')
 for label,file in [('before',base/'scratch/before/bin/harness'),('after',h)]:
  b=json.loads(sp.check_output([sys.executable,file,'scoreboard','--json']))
  print(label,b['pace']['aqua:balance']['stopped'])
if mode=='lost':
 start('sprig/bud:session=90@11:00',bal='4');override();time('08:10Z')
 print(run('log','reading','--usage','sprig/bud:session=unknown','--balance','aqua=unknown'))
 b=board();print(b['pace']['sprig:session']['pct'],b['pace']['aqua:balance']['usd'])
