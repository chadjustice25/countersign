import io,json,zipfile,hashlib,os,struct,tempfile
from pathlib import Path
from harnesslib import controls as c
def f(p,n=1):return dict(path=p,kind='file',size=n,sha256=hashlib.sha256(b'x').hexdigest(),exec=False)
def l(p,t):return dict(path=p,kind='link',target=t)
def pack(es,mode='regular'):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',compression=8 if mode=='deflate' else 0) as z:
  m=json.dumps(dict(format=1,entries=sorted(es,key=lambda e:e['path']))).encode()
  if mode=='nested': m=b'['*1100+b']'*1100
  with z.open('manifest.json','w',force_zip64=mode=='zip64') as w:w.write(m)
  if mode=='comment':z.comment=b'comment'
  if mode=='dir':z.writestr('blobs/',b'')
  if mode=='duplicate':z.writestr('manifest.json',m)
  if any(e['kind']=='file' for e in es):z.writestr('blobs/'+f('')['sha256'],b'x')
 data=bytearray(b.getvalue())
 i=data.index(b'PK\1\2')
 if mode=='encrypted':data[6]|=1;data[i+8]|=1
 if mode=='badcodec':data[8]=data[i+10]=99
 if mode=='badcrc':data[i+16]^=1
 if mode=='localcrc':data[14]^=1
 if mode=='prefix':data=b'stuff'+data
 if mode=='suffix':data+=b'stuff'
 if mode=='size':data[i+24]+=1
 if mode=='csize':data[i+20]+=1
 return io.BytesIO(data)
def test(mode,es):
 with tempfile.TemporaryDirectory() as t:
  d=Path(t)/'dest'
  (Path(t)/'marker').touch()
  try:
   c.unpack(pack(es,mode),d)
   print(mode,'OK',[(str(p.relative_to(d)),str(p.resolve().relative_to(t))) for p in d.rglob('*') if p.is_symlink()] if mode in ('escape','write') else '')
   if mode=='write':print('outside link created:',(Path(t)/'other'/'item').is_symlink())
  except Exception as e:print(mode,type(e).__name__,str(e)[:120])
for mode in 'zip64 deflate comment prefix suffix dir duplicate encrypted badcodec nested badcrc localcrc size csize'.split():test(mode,[f('x')])
for mode,es in [('twins',[f('A'),f('a')]),('dirs',[f('A/x'),f('a/y')]),('escape',[f('d/x'),l('X/Y','../d'),l('X/y/p','../../marker')]),('write',[f('d/x'),l('X/Y','../d'),l('X/y/p','../../other'),l('x/y/P/item','z')]),('long',[f('a'*300)]),('shared',[f('a'),f('b',2)]),('names',[f('manifest.json'),f('bin/harness'),f('file.'),f('name '),f('..／x'),f('．．/x')]),('linkchain',[l('a','b'),l('b','../marker')]),('below',[l('a','b'),f('a/c'),f('b')])]:test(mode,es)
