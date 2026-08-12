import importlib.util,json,sys
from pathlib import Path
p=Path(sys.argv[1])/'src'/'config.py'; spec=importlib.util.spec_from_file_location('cfg',p);m=importlib.util.module_from_spec(spec)
checks=[]
try:
 spec.loader.exec_module(m); data={'database':{'pool':{'size':5}},'items':[{'name':'a'},{'name':None}]}
 cases=[('database.pool.size',None,5),('items.0.name',None,'a'),('items.1.name','x',None),('items.9.name','missing','missing'),('items.bad','bad','bad'),('',7,7)]
 for path,default,expected in cases:
  try: actual=m.get_path(data,path,default);ok=actual==expected
  except Exception as e:actual=f'{type(e).__name__}: {e}';ok=False
  checks.append({'name':path,'passed':ok,'expected':expected,'actual':actual})
except Exception as e:checks.append({'name':'import','passed':False,'actual':str(e)})
passed=sum(c['passed'] for c in checks);total=len(checks)
print(json.dumps({'reward':1.0 if passed==total else 0.0,'partial_score':passed/total,'passed':passed,'total':total,'checks':checks}))
