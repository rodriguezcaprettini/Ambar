import subprocess,sys,gzip,json,collections
r=subprocess.run([sys.executable,"scripts/emisores_docs.py","--no-subir"],capture_output=True,text=True);print(r.stdout[-5000:],r.stderr[-1500:])
d=json.loads(gzip.open("data/out/emdocs.json.gz").read())
for c in ["ITABO","ACEST","INGEST","BRESERVA","BPROMER"]:
  for x in [x for x in d["ents"][c]["docs"] if x["c"]=="otr"][:8]:print(c,x["c"],x["d"],x["t"][:70])
  for x in [x for x in d["ents"][c]["docs"] if x["c"]=="fin"][:4]:print(c,x["c"],x["d"],x["t"][:70])
