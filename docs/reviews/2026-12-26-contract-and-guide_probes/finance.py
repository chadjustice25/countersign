from pathlib import Path
exec(Path('earlier-probes/b.py').read_text().split("if mode in ('late'")[0])
old=base/'scratch/before/bin/harness'
new=h
def pay(label=''):
 b=board()
 print(label,b['validation']['verdict'],[(k,r.get('own_spend_since_usd'),r.get('unattributed_metered_attempts'),r['stopped']) for k,r in b['pace'].items() if k.startswith('aqua:balance')])
def customtask(pool,stamp=None,kind='text',model='jay'):
 return run('log','append',*(['--ts','2026-12-20T'+stamp] if stamp else []),obj=dict(record_type='task',task_id='001-bud',spec='spec.md',family='code',task_type=kind,review_tier='P2',estimate_id=None,routing=dict(provider=pool,model_id=model,spawn_alias=None,effort=None,engine='hand',override=False)))
def tries():
 b=board();print(b['validation']['verdict'],b['first_try'])
def decision(**extra):
 obj=dict(record_type='decision',cost=dict(basis='metered',spend_usd=3),decision_id='d1',kind='route',primitive='choice',question_sha256='0'*64,options=['a','b'],answer='a',probabilities=None,lobe='x',fallbacks_used=0,latency_ms=5,outcome=None,outcome_source=None)
 return run('log','append', obj=dict(obj,**extra))
def view():
 b=board();print(b['result']);print([(s['actor'],s['status']) for s in b['sessions']])
if (mode.startswith('old') and mode!='oldmerge') or mode in ('new','same','unresolved','later','earlier'):
 if mode.startswith('old') or mode in ('unresolved','earlier'):h=old
 start(bal='4')
 if mode=='earlier':
  session('Pip','deadbeef');time('08:01Z');start();task('mist');session()
 if mode=='oldown':task('aqua')
 time('08:05Z')
 if mode in ('unresolved','oldmissing'):
  write('gate.json',dict(task_id='001-bud',verdict='PASS'))
  print(run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','pass','--cost-basis','metered','--spend-usd','3'))
 else:attempt()
 h=new
 print('cost',json.loads(next(Path('.harness/log').glob('*Lark*')).read_text().splitlines()[-1])['cost'])
 pay('before')
 if mode=='earlier':quit()
 if mode not in ('oldown','oldself','later'):
  session('Pip','deadbeef');time('08:06Z' if mode not in ('oldtie','unresolved') else '08:05Z');start()
 if mode in ('oldtie','unresolved','oldself','later','oldnormal','oldown'):
  print(task('mist'))
 else:print(customtask('mist','08:04Z'))
 pay('after')
if mode in ('credit','type'):
 start();task('aqua');time('08:01Z');attempt();tries()
 if mode=='type':session('Pip','deadbeef');time('08:02Z');start()
 time('08:03Z');print(customtask('mist',kind='paper' if mode=='type' else 'text'));tries()
if mode in ('shared','ended'):
 start();session('Pip');time('09:00Z');start()
 if mode=='ended':end('sprig/bud:session=15')
 print("running as Pip");view()
if mode in ('decision','plain','both','crash'):
 start(bal='4');time('08:01Z')
 if mode=='decision':print(decision(provider='mist'))
 if mode=='plain':print(decision())
 if mode=='both':print(decision(provider='mist',cost=dict(provider='aqua',basis='metered',spend_usd=3)))
 if mode=='crash':print(decision(task_id=[]))
 pay()
if mode in ('badreg','badreg2','reglink'):
 start('sprig/bud:session=90@11:00',bal='4')
 time('08:01Z')
 if mode=='reglink':
  f=Path('.harness/registry.json');f.rename('local/other.json');f.symlink_to('../local/other.json')
 else:write('.harness/registry.json',{'models':{'finch':{'provider':'aquaa'}}})
 print(run('config','check','registry',expect=None).splitlines()[-1])
 if mode=='badreg2':task('aqua')
 try:print(attempt())
 except ValueError as e:print(e.args[0][-1])
 b=board();print('pace',b['pace']); print('note',bool(b['pace_note']))
if mode in ('tie','backtime'):
 start('sprig/bud:session=90@12:00')
 session('Lark','feed1234');start('sprig/bud:session=90@10:00')
 session();time('08:10Z')
 print(override());r=board()['pace']['sprig:session'];print('reset',r['resets_at'],'override until',r['overridden']['expires_at'])
if mode in ('prefix','prefix2'):
 session('Lark','face1234-111');start(bal='4');task('aqua');time('08:01Z')
 session('Lark','face1234-222')
 if mode=='prefix':print(attempt())
 else:print(end('sprig/bud:session=25'))
 view()
if mode=='nosession':
 start(bal='4');end('sprig/bud:session=10');session('Pip','deadbeef');view();pay()
if mode=='twobal':
 start(bal='4');session('Pip','deadbeef');start(bal='5');attempt();pay()
if mode=='zerotie':
 start(bal='4');attempt();pay('first');session('Lark','feed1234');start(bal='4');pay('both')
if mode in ('spill','spillold','spillfixed','stopplan'):
 reg['models']['finch']['provider']='sprig'
 if mode!='stopplan':reg['providers']['sprig']['at_limit']={'spill_to':'aqua'}
 write('.harness/registry.json',reg)
 print(run('config','check','registry').splitlines()[-1])
 if mode=='spillold':h=old
 start('sprig/bud:session=100@11:00',bal='4')
 customtask('sprig',model='finch')
 time('08:01Z')
 write('gate.json',dict(task_id='001-bud',verdict='PASS'))
 print(run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','pass','--model-reported','finch','--cost-basis','metered','--spend-usd','3',*(['--provider','aqua'] if mode=='spillfixed' else [])))
 h=new
 b=board();print('spill',b['pace']['sprig:session'].get('spills_to'),'cost',json.loads(next(Path('.harness/log').iterdir()).read_text().splitlines()[-1])['cost'])
 pay('balance')
if mode=='dangling':
 reg['models']['finch']['provider']='aquaa'
 write('.harness/registry.json',reg)
 print(run('config','check','registry',expect=None).splitlines()[-1]);start(bal='4')
 print(attempt())
 print(json.loads(next(Path('.harness/log').iterdir()).read_text().splitlines()[-1])['cost'])
if mode in ('only','only2'):
 defaults=json.loads((base/'src/harnesslib/policy/registry.json').read_text())
 cfg={k:{key:None for key in defaults[k]} for k in ['providers','engines','lanes','models']}
 cfg['providers']['aqua']=pool()
 write('.harness/registry.json',cfg)
 print(run('config','check','registry',expect=None).splitlines()[-1])
 start(bal='4');time('08:01Z')
 if mode=='only':print(decision(cost=dict(basis='metered',provider='mist',spend_usd=3)))
 else:print(decision())
 pay('balance')
if mode=='mixed':
 start('sprig/bud:session=91@10:00',bal='4');time('08:01Z');attempt();pay('before')
 extra=dict(record_type='review',task_id='001-bud',tier='P2',minutes=1,corrections=0,writer_provider='aqua',reviewer=dict(person='Wisp',agent=None,model=None,provider=None))
 time('08:10Z');print(run('log','append',obj=dict(extra,keys=2,balances=[dict(provider='aqua',usd=14)],plan_usage=[dict(provider='sprig',window='session',pct=1,resets_at='2026-12-20T11:00Z')])))
 print(override());pay('after')
 row=board()['pace']['sprig:session'];print(row['pct'],row['overridden']['expires_at'])
if mode=='reggone':
 start('sprig/bud:session=91@10:00',bal='4')
 Path('local/registry.json').write_text('[')
 b=board();print(b['pace_note'].split('; ')[-1]);print(b['pace'])
if mode=='tie2':
 start('sprig/bud:session=90@10:00')
 session('Lark','feed1234');start('sprig/bud:session=90@12:00')
 session();time('08:10Z');print(override());r=board()['pace']['sprig:session'];print('reset',r['resets_at'],'override until',r['overridden']['expires_at'])
if mode=='joint':
 start(bal='4');time('08:01Z');attempt();pay('before')
 session('Pip','deadbeef');start(bal='24');time('08:02Z');task('mist');pay('after')
if mode=='oldmerge':
 def git(*args):return sp.check_output(['git',*args],text=True).strip()
 git('config','user.name','Mint');git('config','user.email','mint@example.invalid')
 git('add','.harness');git('commit','-qm','init');git('branch','two')
 h=old;start(bal='4');time('08:05Z');attempt();git('add','.harness');git('commit','-qm','charge')
 h=new;pay('before');branch=git('branch','--show-current')
 git('checkout','-q','two');session('Pip','deadbeef');time('08:01Z');start();time('08:02Z');task('mist')
 git('add','.harness');git('commit','-qm','task')
 git('checkout','-q',branch);git('merge','-q','--no-ff','-m','combine','two')
 time('08:15Z')
 print('parents',len(git('show','-s','--format=%P','HEAD').split()))
 for f in sorted(Path('.harness/log').iterdir()):
  r=json.loads(f.read_text().splitlines()[-1])
  print(r['actor'],r['record_type'],r['ts'],r['task_id'],r.get('model_reported'),r.get('cost') or r['routing']['provider'])
 pay('merged')
if mode=='split':
 def git(*args):return sp.check_output(['git',*args],text=True).strip()
 git('config','user.name','Mint');git('config','user.email','mint@example.invalid')
 git('add','.harness');git('commit','-qm','init');git('branch','two')
 time('23:50Z');start(bal='4')
 os.environ['HARNESS_NOW']='2026-12-21T00:01:00Z'
 attempt();git('add','.harness');git('commit','-qm','charge');pay('before');branch=git('branch','--show-current')
 git('checkout','-q','two');start(bal='4')
 git('add','.harness');git('commit','-qm','other')
 git('checkout','-q',branch);git('merge','-q','--no-ff','-m','combine','two')
 for f in sorted(Path('.harness/log').iterdir()):
  r=json.loads(f.read_text().splitlines()[-1]);print(f.name,r['record_type'],r['ts'])
 pay('merged')
if mode=='bignumber':
 start(bal='4');time('08:01Z');print(decision(cost=dict(basis='metered',provider='aqua',spend_usd=10**400)))
 print(run('validate',str(next(Path('.harness/log').iterdir())),'--rules','evidence-log'))
 for tool in (old,new):
  h=tool;print(run('scoreboard',expect=None).splitlines()[-1])
if mode=='nulls':
 start('sprig/bud:session=15@11:00',bal='4')
 time('08:10Z');print(run('log','reading','--usage','sprig/bud:session=unknown','--balance','aqua=unknown'))
 b=board();print(b['validation']['verdict'],b['pace']['sprig:session']['pct'],b['pace']['aqua:balance']['usd'],b['pace']['aqua:balance']['stopped'])
if mode=='precise':
 start(bal='4');time('08:01Z')
 print(decision(cost=dict(basis='metered',provider='aqua',spend_usd=1.99999)))
 pay()
if mode=='timefirst':
 start(bal='4');task('aqua')
 time('08:01Z');attempt();time('08:02Z');task('mist');time('08:03Z')
 print(run('log','attempt','--gate-json','gate.json','--attempt','2','--engine','hand','--outcome','pass','--model-reported','jay','--cost-basis','metered','--spend-usd','1'))
 print([(r['model_reported'],r['cost']['provider']) for r in map(json.loads,next(Path('.harness/log').iterdir()).read_text().splitlines()) if r['record_type']=='attempt'])
 tries()
if mode=='abrupt':
 start('sprig/bud:session=88@10:00',bal='4')
 time('09:05Z');print(run('log','end','--usage','sprig/bud:session=unknown','--concurrent','none','--abrupt'))
 session('Lark','feed1234');time('09:06Z');start('petal/bud:session=10')
 print(board()['pace']['sprig:session']);print(override())
if mode=='onlyattempt':
 defaults=json.loads((base/'src/harnesslib/policy/registry.json').read_text())
 cfg={k:{key:None for key in defaults[k]} for k in ['providers','engines','lanes','models']}
 cfg['providers']['aqua']=pool()
 write('.harness/registry.json',cfg)
 print(run('config','check','registry').splitlines()[-1])
 h=old;start(bal='4');time('08:01Z');task('mist');attempt()
 h=new;pay('charged')
if mode=='separate':
 session('Lark','face1234');start('sprig/bud:session=90@11:00',bal='4');override()
 session('Pip','face1234');time('08:02Z');start('sprig/bud:session=89@10:00',bal='12')
 print(override());b=board();print([(k,r['pct'],r['overridden']['by']) for k,r in b['pace'].items() if k.startswith('sprig')])
 print([(key,val['by']) for key,val in b['overrides']['active'].items()]);view()
if mode=='noacct':
 start(bal='4');time('08:01Z');print(decision(provider='mist'))
 print('cost and extra',[(r.get('cost'),r.get('provider')) for r in map(json.loads,next(Path('.harness/log').iterdir()).read_text().splitlines()) if r['record_type']=='decision'])
 pay('balance')
if mode=='agg':
 start(bal='4');time('08:01Z')
 for i in range(2):
  print(decision(decision_id='d'+str(i),cost=dict(basis='metered',provider='aqua',spend_usd=1e308)))
 b=board();print(b['validation']['verdict'],b['pace']['aqua:balance']['own_spend_since_usd'])
 print('Infinity' in run('scoreboard','--json'))
if mode=='reglinkshort':
 start('sprig/bud:session=90@11:00',bal='4')
 f=Path('.harness/registry.json');f.rename('local/other.json');f.symlink_to('../local/other.json')
 write('gate.json',dict(task_id='001-bud',verdict='PASS'))
 print(run('log','attempt','--gate-json','gate.json','--attempt','1','--engine','hand','--outcome','pass','--cost-basis','metered','--spend-usd','3'))
 b=board();print(b['pace_note'].split('; ')[-1],list(b['pace']))
