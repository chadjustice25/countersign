from pathlib import Path
exec(Path('earlier-probes/c.py').read_text().split("if mode=='lint'")[0])
if mode=='lint':
 for bullet in ('- Result is filled in','- Check that the Result is filled in before merge','- Verify a greeting'):
  file.write_text(spec.replace('- `checks/greeting.sh` passes on the commit.',bullet));print(bullet,run('lint'))
 s=spec.replace('"family":','"parallel_safe":true,"family":')
 file.write_text(s)
 second=Path('docs/tasks/002-bud.md');second.write_text(s.replace('001-greeting','002-bud'))
 print('default',run('lint','--parallel'))
 write('.harness/lint.json',{'checks':{'shared-owner':'off'}})
 print('off',run('lint','--parallel'))
if mode=='env':
 gate.write_text('#!/bin/sh\necho "PASS bud: ${BUD_SHADE-absent}"\n')
 os.environ['BUD_SHADE']='violet'
 def report(what):
  print(what,run('config','check','gate'),run('gate',str(file),'--worktree','lane'))
 report('clean')
 write('local/gate.json',{'env':{'pass':['BUD_SHADE']}});report('widen')
 Path('local/gate.json').write_text('[');report('bad personal')
 write('.harness/gate.json',{'env':{'pass':['BUD_SHADE']}})
 report('bad personal and allowed by project')
 write('local/gate.json',{'env':{'pass':[]}});report('drop')
 file.write_text(spec.replace('"argv":','"env":["BUD_SHADE"],"argv":'));report('spec')
 Path('.harness/gate.json').write_text('[');report('bad project')
if mode=='citation':
 doc=json.loads(contract.split('The smallest valid file')[1].split('```json')[1].split('```')[0]);r=doc[0]
 def check(label):
  write('lane.json',doc);print(label,run('validate','--rules','research-lane','lane.json'))
 p=Path('bud.txt');p.write_text('no URL');git('add','bud.txt');git('commit','-qm','report');oid=git('rev-parse','HEAD')
 r['sources']=[{'url':'./bud.txt'}]
 check('plain')
 p.write_text('https://');check('empty host')
 p.write_text('HTTPS://violet.invalid');check('upper')
 p.write_text('no URL');p.chmod(0)
 try:check('unreadable')
 finally:p.chmod(0o600)
 p.unlink();p.symlink_to('other.txt');Path('other.txt').write_text('https://bud.invalid/a')
 git('add','.');git('commit','-qm','link')
 check('link')
 r['sources'][0]['commit']=git('rev-parse','HEAD');check('pinned link')
 r['sources']=[{'url':'./docs/tasks','commit':oid}];check('tree')
if mode=='routing':
 for v in ({'engine':'bogus'},{'engine':'native'},{'engine':'claude-code-agent'},{'engine':'bogus','model':'finch'},{'engine':'bogus','model':'sonnet'}):
  a,b,c=spec.split('```');hdr=json.loads(b.split('\n',1)[1]);hdr['routing']=v
  file.write_text(a+'```harness-spec\n'+json.dumps(hdr)+'\n```'+c)
  print(v,run('lint'))
if mode=='envsmall':
 gate.write_text('#!/bin/sh\necho "PASS bud: ${BUD_SHADE-absent}"\n')
 os.environ['BUD_SHADE']='violet'
 write('.harness/gate.json',{'env':{'pass':['BUD_SHADE']}})
 write('local/gate.json',{'env':{'pass':[]}})
 print('drop',run('gate',str(file),'--worktree','lane'))
 Path('local/gate.json').write_text('[')
 print('malformed',run('config','check','gate').split('personal gate.json')[0].strip(),run('gate',str(file),'--worktree','lane'))
