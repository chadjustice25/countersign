from common import *
r=Repo({'term':'sorrel','word':True},'twig-mill')
r.write('Xsorrel.txt','twig-mill\n')
r.write('Xsorrelsorrel.txt','twig-mill\n')
r.commit()
for script in [base/'old/bin/harness',harness]:
    r.check('--json',script=script)
