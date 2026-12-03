import sys,site,subprocess,os,re,gzip,json;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True);env={**os.environ,"PYTHONPATH":site.getusersitepackages()}
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True,timeout=2400,env=env)
print("\n".join(l for l in r.stdout.splitlines() if "Subido" in l),r.stderr[-400:])
D=json.loads(gzip.decompress(open("data/out/dgii.json.gz","rb").read()))
for g in D["grupos"]:
  if g["id"].startswith("dc_") and "autom" in g["n"].lower():print(g["n"],[(x["lv"],x["n"]) for x in g["series"]][:25])
