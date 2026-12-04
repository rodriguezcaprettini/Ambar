import sys,gzip,json;sys.path.insert(0,"scripts");import supa
for f in ["banca_ind.json.gz","banca_ent.json.gz"]:
  supa.bajar_archivo(f,"/tmp/x.gz");d=json.loads(gzip.open("/tmp/x.gz").read())
  print(f,list(d.keys()) if isinstance(d,dict) else type(d))
  G=d["grupos"] if "grupos" in d else d
  print(len(G));
  for g in G[:200]:print(g.get("id"),"|",g.get("n"),"|",g.get("sub"),"|",len(g["series"]),"|",{k:(v if k!="v" else str(v)[:60]) for k,v in g["series"][0].items()})
  print([s["n"] for s in G[0]["series"]][:80])
