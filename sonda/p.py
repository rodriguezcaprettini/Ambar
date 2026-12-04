import subprocess,sys,site,json,gzip,os,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import supa
os.makedirs("data",exist_ok=True);supa.bajar_archivo("dgii.json.gz","data/d.gz")
J=json.loads(gzip.decompress(open("data/d.gz","rb").read()))
for g in J["grupos"]:
  for s in g["series"]:
    if "mitsub" in s["n"].lower() or "mitsub" in s["id"]:
      v=s["v"];p0=s.get("p0");P=s.get("p")
      print(g["id"],g["n"][:60],"|",s["n"],p0 or (P[0],P[-1]),v[-14:])
for g in J["grupos"]:
  if any("toyota" in s["n"].lower() for s in g["series"]): print("GRUPO con toyota:",g["id"],g["n"][:70],[s["n"] for s in g["series"]][:60])
