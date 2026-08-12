import importlib.util, json, sys
from pathlib import Path
root=Path(sys.argv[1]); p=root/'src'/'textops.py'
spec=importlib.util.spec_from_file_location('textops',p); m=importlib.util.module_from_spec(spec)
checks=[]
try:
 spec.loader.exec_module(m)
 cases={"Hello, World!":"hello-world","  A---B__C  ":"a-b-c","Crème brûlée":"creme-brulee","中文":"untitled","":"untitled"," déjà  vu ":"deja-vu"}
 for raw,expected in cases.items():
  try: actual=m.normalize_slug(raw); ok=actual==expected
  except Exception as e: actual=f"{type(e).__name__}: {e}"; ok=False
  checks.append({"name":raw,"passed":ok,"expected":expected,"actual":actual})
except Exception as e:
 checks.append({"name":"import","passed":False,"actual":f"{type(e).__name__}: {e}"})
passed=sum(x['passed'] for x in checks); total=len(checks)
print(json.dumps({"reward":1.0 if passed==total else 0.0,"partial_score":passed/total,"passed":passed,"total":total,"checks":checks},ensure_ascii=False))
