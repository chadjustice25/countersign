from common import *
r=Repo('fern-haven')
r.write('grove/branch/path/file')
r.commit()
r.git('checkout','-qb','other')
r.git('mv','grove','hedge')
r.commit('move')
r.git('tag','-a','leaf','-m','go')
r.git('checkout','-q','trunk')
r.write('note')
r.commit('note')
r.git('merge','-q','--no-ff','other','-m','join')
r.git('tag','twig')
r.git('update-ref','refs/remotes/origin/other','other')
r.git('update-index','--add','--cacheinfo','160000,'+'1'*40+',vendor/sub')
r.git('commit','-qm','add gitlink')
assert r.check('--history')==3
r.write('.harness/content.json','{"exclude":["vendor/sub"]}')
r.commit('exclude')
assert r.check('--history')==0
assert r.check('--history','--range=leaf..HEAD')==0
r.terms('hedge/branch/path/file')
r.git('rm','-qr','hedge')
r.commit('drop')
assert r.check('--history','--range=leaf..HEAD')==1
r.terms('fern-haven')
r.git('branch','fern-haven','leaf')
assert r.check('--history','--range=HEAD~1..HEAD')==1
r.git('branch','-D','fern-haven')
r.git('tag','-a','hold','-m','keep','leaf^{tree}')
assert r.check('--history','--range=--all')==0
