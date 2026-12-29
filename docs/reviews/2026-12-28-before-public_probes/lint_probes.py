from pathlib import Path
import json, shutil, subprocess, os
here=Path.cwd()
template=here/"countersign/fixtures/lint/positive-read-first-gone-finished/project"
probes=here/"probes"
def run(label, status='merged', path='src/prototype.ts', prose=None, before='', header=None, alt=None, argv=(), setup=None):
    root=probes/label
    shutil.copytree(template,root)
    order=root/'docs/tasks/001-alpha.md'
    txt=order.read_text().replace('@@PROJECT@@',str(root)).replace('merged',status)
    txt=txt.replace('**Status:** '+status, '**Status:** '+(alt or status))
    a,rest=txt.split('```harness-spec\n')
    h,b=rest.split('\n```\n')
    h=json.loads(h)
    h['read_first']=['AGENTS.md',path]
    if header: h.update(header)
    txt=a+before+'```harness-spec\n'+json.dumps(h,indent=1)+'\n```\n'+b.replace('`src/prototype.ts`',prose if prose is not None else '`'+path+'`')
    order.write_text(txt)
    if setup: setup(root)
    def lint(folder):
        p=subprocess.run([here/folder/'bin/harness','lint','--root',root,'--json',*argv,order],cwd=root,env=dict(os.environ,HARNESS_CONFIG_HOME=str(root/'personal')),capture_output=True,text=True)
        if p.stdout:
            d=json.loads(p.stdout)
            return (p.returncode, d['result'])
        return p.returncode,p.stderr[-140:]
    print(label,lint('before'),lint('countersign'))
for status in ('open','in progress','in review','closed','merged'):
    run(status,status)
run('removed gate',header={'gate':{'argv':['checks/retired.sh'],'timeout_s':10}})
run('parallel',argv=['--parallel'])
run('bad list',header={'read_first':False})
run('bad entry',header={'read_first':['']})
run('changed prose',prose='`src/other.ts`')
run('prose only','open',header={'read_first':['AGENTS.md']})
run('bad status',alt='open')
run('two statuses',before='**Status:** open\n')
run('NUL',path='bad\x00name')
run('NUL open','open',path='bad\x00name')
run('comment',prose='<!-- `src/prototype.ts` -->')
run('comment open','open',prose='<!-- `src/prototype.ts` -->')
run('padded span',prose='` src/prototype.ts `')
run('padded existing','open',path='src/types.ts',prose='` src/types.ts `')
run('unrelated spans',prose='`never`src/prototype.ts`again`')
run('directory','open',path='src')
run('trailing slash','open',path='src/types.ts/')
run('file as directory','open',path='src/types.ts/another.txt')
run('relative outside','open',path='../open/src/types.ts')
run('space',path=' ')
run('file as directory merged',path='src/types.ts/another.txt')
run('existing active','in progress',path='src/types.ts')
run('absent header path',header={'read_first':None})
