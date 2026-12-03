import sys,site,subprocess,os,re,gzip,json;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True);env={**os.environ,"PYTHONPATH":site.getusersitepackages()}
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True,timeout=2400,env=env)
print("\n".join(l for l in r.stdout.splitlines() if re.search("Subido|atípica",l)),r.stderr[-300:])
D=json.loads(gzip.decompress(open("data/out/dgii.json.gz","rb").read()))
s=[g for g in D["grupos"] if g["id"]=="rec"][0]["series"][0];print(s["p0"],len(s["v"]));y,m=map(int,s["p0"].split("-"))
A={}
for i,v in enumerate(s["v"]):
  yy=y+(m-1+i)//12;A.setdefault(yy,[]).append(v)
print({k:(sum(x for x in v if x),sum(1 for x in v if x)) for k,v in A.items()})
