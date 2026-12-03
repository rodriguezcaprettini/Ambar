import re,sys,site,subprocess,os,gzip,json;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber","pandas","openpyxl","xlrd","bs4"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True)
r=subprocess.run([sys.executable,"scripts/monetario.py","--no-subir"],capture_output=True,text=True,timeout=1500,env={**os.environ,"PYTHONPATH":site.getusersitepackages(),"BCB_DEBUG":"1"})
print("\n".join(l for l in r.stdout.splitlines() if re.search("Balance|bcbal|SALTA|ENC",l))[-4000:]);print(r.stderr[-1500:])
D=json.load(open("data/out/monetario.json"))
g=[g for g in D["grupos"] if g["id"]=="bcbal"]
if g:
  for s in g[0]["series"]:print(s["lv"],s["n"][:60],s["p"][0],s["p"][-1],len(s["v"]),s["v"][-1])
