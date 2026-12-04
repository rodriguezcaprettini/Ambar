import subprocess,sys,gzip,json
r=subprocess.run([sys.executable,"scripts/feller.py","--forzar"],capture_output=True,text=True);print(r.stdout[-3000:],r.stderr[-2000:])
d=json.loads(gzip.open("data/out/feller.json.gz").read())
for e in d["ents"]:print(e["id"],e["n"][:45],"|",e["cal"],"|",e["per"],"|",len(e["com"]),len(e["inf"]),(e["com"][0]["d"] if e["com"] else ""))
