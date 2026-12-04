import subprocess,sys,gzip,json
r=subprocess.run([sys.executable,"scripts/emisores_docs.py","--no-subir"],capture_output=True,text=True);print(r.stdout[-5000:],r.stderr[-1500:])
d=json.loads(gzip.open("data/out/emdocs.json.gz").read())
for c in ["CEPM","ITABO","HAINAINVES","BCARIBE"]:
  for x in d["ents"][c]["docs"][:12]:print(c,x["c"],x["d"],x["t"][:70])
