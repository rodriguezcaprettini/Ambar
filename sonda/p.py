import subprocess,gzip,json,sys,os;os.makedirs("data",exist_ok=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"])
r=subprocess.run([sys.executable,"scripts/sipen.py","--no-subir"],capture_output=True,text=True,timeout=1700,env={**os.environ,"SIPEN_DEBUG":"1"})
print("\n".join(l for l in r.stdout.splitlines() if "DEBUG" in l and "2026" in l)[-3000:]);print(r.stderr[-600:])
D=json.loads(gzip.decompress(open("data/out/sipen.json.gz","rb").read())) if os.path.exists("data/out/sipen.json.gz") else {}
for g in D.get("grupos",[]):
  if g["id"]=="car_emi":print(len(g["series"]),[x["n"] for x in g["series"] if "Fondo" in x["n"]][:30])
