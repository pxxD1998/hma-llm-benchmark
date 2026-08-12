import importlib.util,json,sys
from pathlib import Path
p=Path(sys.argv[1])/'src'/'retry.py';spec=importlib.util.spec_from_file_location('retry',p);m=importlib.util.module_from_spec(spec);checks=[]
try:
 spec.loader.exec_module(m)
 cases=[((4,1.0,30.0),[1.0,2.0,4.0,8.0]),((5,2,5),[2,4,5,5,5]),((0,1,2),[]),((-2,1,2),[])]
 for args,expected in cases:
  try:actual=m.retry_delays(*args);ok=actual==expected
  except Exception as e:actual=str(e);ok=False
  checks.append({'name':str(args),'passed':ok,'expected':expected,'actual':actual})
 for args in [(2,-1,3),(2,1,-3)]:
  try:m.retry_delays(*args);ok=False;actual='no error'
  except ValueError:ok=True;actual='ValueError'
  except Exception as e:ok=False;actual=type(e).__name__
  checks.append({'name':str(args),'passed':ok,'expected':'ValueError','actual':actual})
except Exception as e:checks.append({'name':'import','passed':False,'actual':str(e)})
passed=sum(c['passed'] for c in checks);total=len(checks)
print(json.dumps({'reward':1.0 if passed==total else 0.0,'partial_score':passed/total,'passed':passed,'total':total,'checks':checks}))
