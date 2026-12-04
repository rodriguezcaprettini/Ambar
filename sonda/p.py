import subprocess,sys,gzip,json
r=subprocess.run([sys.executable,"scripts/emisores_docs.py","--forzar"],capture_output=True,text=True);print(r.stdout[-6000:],r.stderr[-1500:])
d=json.loads(gzip.open("data/out/emdocs.json.gz").read())
for x in [x for x in d["ents"]["ACEST"]["docs"] if x["c"]=="fin"][:15]:print("ACEST",x["d"],x["t"][:80])
