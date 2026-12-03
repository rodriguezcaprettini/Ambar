import sys,site,subprocess,os,gzip,json,re;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True)
r=subprocess.run([sys.executable,"scripts/dgii.py","--no-subir"],capture_output=True,text=True,timeout=2400,env={**os.environ,"PYTHONPATH":site.getusersitepackages(),"DGII_PDF_MAX":"0"})
print("\n".join(l for l in r.stdout.splitlines() if re.search("Boletín|Falló|Traceback",l)));print(r.stderr[-2500:])
fs=[f for f in os.listdir("data/out") if "dgii" in f];print(fs,[os.path.getsize("data/out/"+f) for f in fs])
D=json.loads(gzip.decompress(open("data/out/dgii.json.gz","rb").read())) if os.path.exists("data/out/dgii.json.gz") else json.load(open("data/out/dgii.json"))
dc=[g for g in D["grupos"] if g["id"].startswith("dc_")]
import collections;print(len(dc),sum(len(g["series"]) for g in dc),collections.Counter(g.get("sec") for g in dc))
for g in dc:
  s=g["series"]; p=s[0].get("p") or [s[0].get("p0")]
  print(g.get("sec","")[:16],"|",g["n"][:85],"|",g["f"],len(s),"|",p[0],p[-1],"|",", ".join(x["n"][:25] for x in s[:4]))
