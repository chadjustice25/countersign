import os,sys,json,subprocess,tempfile,shlex,re
from pathlib import Path
S=Path.cwd()/'src'
base=Path(tempfile.mkdtemp(dir='scratch')).resolve()
root=base/'fen'
root.mkdir()
os.chdir(root)
for k in list(os.environ):
    if k.startswith(('HARNESS_','CLAUDE')): del os.environ[k]
os.environ.update(HOME=str(base/'home'),HARNESS_NOW="2026-12-23T14:00:00Z",GIT_AUTHOR_NAME="Pavo",GIT_COMMITTER_NAME="Pavo",GIT_AUTHOR_EMAIL="pavo@reed.invalid",GIT_COMMITTER_EMAIL="pavo@reed.invalid")
def put(file,x):
    p=Path(file); p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(x if type(x)==str else json.dumps(x)+'\n')
    return str(p)
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
def run(cmd,stdin=None,select=None):
    p=subprocess.run(['python3',str(S/'bin/harness')]+shlex.split(cmd),input=json.dumps(stdin) if stdin!=None else '',text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    raw=p.stdout.strip()
    out=select(raw) if select else raw
    print('$ harness',cmd,'\n',p.returncode,str(out).replace(str(base),'$BASE'),flush=True)
    return raw
def end(s): return s.splitlines()[-1]
def pick(*words): return lambda s:'\n'.join(line for line in s.splitlines() if any(w in line for w in words))
git('init','-q','-b','pond')
home=Path.home()/'.config/harness'
project=Path('.harness')
prog='post-tool-use-validate'
def identity():
    put(home/'identity.json',dict(actor='Pavo',machine='moss'))
def setup():
    identity()
    put(project/'project.json',{})
    os.environ['HARNESS_SESSION_ID']='face1234'
start='log start --orchestrator human --model finch --goal "Map reeds" --usage aqua/sprig:weekly=10'
def spec(name='001-moss',done='- `echo moss`',**extra):
    d=dict(spec_version=1,id=name,family='code',task_type='paint',status='open',owns=['reed'],gate={'argv':['checks/pond'],'timeout_s':4},review_tier='P2',parallel_safe=True)
    d.update(extra)
    parts=['```harness-spec',json.dumps(d),'```']
    for title in ['Goal','Read first','You may change','Build','Known gaps','Done when','Out of scope','Result','Review']:
        parts.append('## '+title)
        if title=='You may change': parts.extend('`'+x+'`' for x in d['owns'] or [])
        if title=='Done when': parts.append(done)
    return put('docs/tasks/'+name+'.md','\n'.join(parts)+'\n')
def gate(body):
    p=put('checks/pond','#!/bin/sh\n'+body+'\n')
    Path(p).chmod(0o755)
def task(t='001-moss',provider='aqua',model='finch'):
    return dict(record_type='task',task_id=t,spec='docs/tasks/'+t+'.md',family='code',task_type='paint',routing=dict(provider=provider,model_id=model,spawn_alias=None,effort='low',engine='swim',override=False),review_tier='P2',estimate_id=None)
def append(f,x): return run('log append --record '+put(f+'.json',x))
def lane():
    git('add','-A'); git('commit','-qm','start');git('worktree','add','-qb','lane','../lane')
def guide():
    run('lint')
    put(project/'project.json',{})
    run('lint')
    c='log start --model claude-opus-5-5 --goal "Map reeds" --usage session=0 --usage weekly=33 --usage google:weekly=15'
    run(c)
    identity()
    run(c)
    run(c+' --session-id fern0001')
    os.environ['HARNESS_SESSION_ID']='face1234'
    run(c);run(c+' --orchestrator human')
    run(start+' --actor Pavo_Fin')
    run('log start --orchestrator human --model finch --goal reeds',select=end)
    run('gate docs/tasks/001-x.md --worktree ../wt-001',select=end)
    gate('echo "PASS pond: 1 reed"')
    f=spec()
    run('lint')
    run('gate '+f)
    run(start)
    lane()
    append('task',task())
    run('log start --root ../lane --model finch --goal reeds --usage aqua/sprig:weekly=10 --orchestrator human')
    j=run('gate '+f+' --worktree ../lane --json')
    put('receipt.json',j)
    run('log attempt --gate-json receipt.json --attempt 1 --engine swim --outcome pass')
    append('review',dict(record_type='review',task_id='001-moss',reviewer=dict(person='Ibis',agent='swim',model='finch',provider='aqua'),writer_provider='aqua',tier='P2',minutes=2,corrections=0))
    run('log end --usage aqua/sprig:weekly=11 --concurrent none --deliverable reed')
    print(git('status','--short','--untracked-files=all'))
    run('scoreboard',select=pick('finch low','scoreboard:'))
def lint():
    gate('echo "PASS pond: 1 reed"')
    lane()
    for opts in [dict(owns=None),dict(gate=None),dict(spec_version=True),dict(assignee=dict(person='Pavo',agent='human')),dict(budget=dict(max_atempts=0),gate=dict(argv=['checks/pond'],timeout_s=2,exit_mpa={'2':'ERROR'})),dict(done='* no command'),dict(done=''),dict(done='- `moss`'),dict(routing={'model':'bogus-finch'}),dict(owns=['docs/./tasks/']),dict(owns=['reed//'],forbids=['reed//pond'])]:
        print(opts); f=spec(**opts);run('lint '+f)
        if None in opts.values(): run('gate '+f+' --worktree ../lane')
    run('lint '+spec(branch='',owns=['./reed'],forbids=['/pool'],budget={'max_tokens':0,'max_budget_usd':0,'max_attempts':0},checkpoint_every_n_tool_calls=0,parallel_safe=1,routing={}))
    spec(status='closed');spec('002-fen',status='merged')
    run('lint');run('lint --parallel')
    spec(owns=['pond/reed']);spec('002-fen',owns=['pond/./reed'])
    run('lint --parallel')
    spec(owns=['pond/reed']);spec('002-fen',owns=['pond/reed'])
    run('lint');run('lint --parallel')
    put(project/'lint.json',{'checks':{'shared-owner':'off'}})
    run('lint');run('lint --parallel')
def gates():
    setup()
    gate('echo "FAIL pond: frost"\necho "PASS pond: OK"\necho reeds')
    f=spec();lane()
    run('gate '+f+' --worktree ../lane')
    for code,m in [(0,{}),(2,{}),(1,{'1':'ERROR'}),(3,{'3':'FAIL'}),(4,{'4':'ERROR'})]:
        gate('echo reeds; exit '+str(code))
        f=spec(gate=dict(argv=['checks/pond'],timeout_s=3,exit_map=m))
        print(code,m)
        run('gate '+f+' --worktree ../lane')
    put(project/'gate.json',{'env':{'pass':['POND_COLOR']}})
    os.environ['POND_COLOR']='saffron'
    gate('echo "PASS pond: $POND_COLOR"')
    run('gate '+f+' --worktree ../lane')
    run('gate '+f+' --worktree ../lane --max-findings 0',select=end)
    run('lint --max-findings 0',select=end)
    run('lint '+spec(gate=dict(argv=['checks/pond'],timeout_s=1,env=['harness_reed'])))
def logs():
    setup()
    gate('echo "FAIL pond: frost" >&2; exit 1')
    f=spec(budget={'max_attempts':1})
    lane()
    run(start);append('task',task())
    put('fail.json',run('gate '+f+' --worktree ../lane --json'))
    a='log attempt --gate-json fail.json --engine swim --outcome retry --attempt '
    run(a+'1');run(a+'2');run(a+'3')
    run(a+'1');run(a+'8 --task-id 004-fern')
    run(a+'1 --task-id 003-fern --cost-basis plan --spend-usd 1')
    log=next((project/'log').glob('*.jsonl'))
    print(json.loads(log.read_text().splitlines()[2]))
    print(json.loads(log.read_text().splitlines()[-1])['cost'])
    append('empty',dict(record_type='usage_reading',balances=[],plan_usage=[]))
    append('key',dict(record_type='usage_reading',balances=[],plan_usage=[],keys=[dict(provider='aqua',source='api_response',limit_usd=None,limit_remaining_usd=-2,limit_reset=None,usage_usd=None,usage_daily_usd=None,expires_at=None,is_management_key=False)]))
    append('override',dict(record_type='override',provider='aqua',window='pond',reason='mist',expires_at='2030-12-23T12:00Z'))
    run('log override --provider aqua --window pond --reason mist')
    append('retry',dict(record_type='attempt',task_id='001-moss',attempt=8,engine='swim',model_reported='finch',usage=dict(source='unavailable'),cost=dict(basis='plan'),gate=dict(verdict='FAIL',reason='frost',duration_ms=5),outcome='retry',kill_rule='max_attempts',same_error_as_previous=None,coached_instead_of_killed=False))
    run('validate --rules evidence-log '+str(log))
    run('log reading --session-id face1234-other --usage aqua/sprig:weekly=21')
    run('validate --rules evidence-log '+str(log))
    run('scoreboard',select=pick('NO session_start','scoreboard:'))
    with log.open('a') as fh: fh.write('{}\n')
    run('log reading --usage aqua/sprig:weekly=30')
    run('validate --rules evidence-log '+str(log),select=end)
if __name__=='__main__':
    for k in sys.argv[1:]:globals()[k]()
