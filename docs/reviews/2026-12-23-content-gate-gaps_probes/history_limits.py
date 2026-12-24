from common import *
os.environ.update(GIT_AUTHOR_DATE='1730000000 +0000',GIT_COMMITTER_DATE='1730000000 +0000')
for codec,data in [('KOI8-RU',b'Pine-\xe9\n'),('Shift_JIS','Pine-森\n'.encode('shift_jis'))]:
    r=Repo('blue-mist')
    r.write('seed')
    r.commit()
    r.git('-c','i18n.commitEncoding='+codec,'commit','-q','--allow-empty','-F','-',data=data)
    print(r.git('log','-1','--encoding=UTF-8','--format=%e %B').decode())
    r.check('--history')
    r.check('--history',script=base/'old/bin/harness')
