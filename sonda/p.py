import sys,site,subprocess,os,re,gzip,json;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True);env={**os.environ,"PYTHONPATH":site.getusersitepackages()}
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True,timeout=2400,env=env)
print("\n".join(l for l in r.stdout.splitlines() if re.search("Subido",l)),r.stderr[-300:])
D=json.loads(gzip.decompress(open("data/out/dgii.json.gz","rb").read()))
for g in D["grupos"]:
  if g["id"].startswith("dc_"):print("##",g["n"],[(x["lv"],x["n"]) for x in g["series"]] if "marca" in g["n"] and "autom" in g["n"] else len(g["series"]))
