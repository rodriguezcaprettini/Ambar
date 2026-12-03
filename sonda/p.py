import sys,gzip,json,collections;sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("estado/banca_cache.json.gz","/tmp/c.gz")
C=json.loads(gzip.decompress(open("/tmp/c.gz","rb").read()))
print(type(C), list(C)[:20] if isinstance(C,dict) else len(C))
for k,v in (C.items() if isinstance(C,dict) else []):
  if isinstance(v,dict): ks=sorted(v)[:3]+["..."]+sorted(v)[-3:]; print(k,len(v),ks if all(isinstance(x,str) for x in v) else "")
  elif isinstance(v,list): print(k,len(v),v[:3],v[-3:])
  else: print(k,str(v)[:200])
for a in ["bancae","bancai"]:
  try:
    supa.bajar_archivo(a+".json.gz","/tmp/a.gz") if hasattr(supa,"bajar_archivo") else 0
    D=json.loads(gzip.decompress(open("/tmp/a.gz","rb").read()))
    S=[s for g in D.get("G",{}).values() for s in (g.get("s") or g.get("series") or [])] if isinstance(D.get("G"),dict) else []
    print(a,list(D)[:10],str(D)[:300])
  except Exception as e:print(a,e)
