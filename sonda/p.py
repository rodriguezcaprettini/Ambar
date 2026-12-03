import subprocess,sys,os,gzip,json;os.makedirs("data",exist_ok=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"])
r=subprocess.run([sys.executable,"scripts/sipen.py","--no-subir"],capture_output=True,text=True,timeout=1700);print(r.stdout[-300:],r.stderr[-800:])
D=json.loads(gzip.decompress(open("data/out/sipen.json.gz","rb").read()))
for g in D["grupos"]:
  if g["id"] in("car_emins","car_emifon"):
    print(g["id"],len(g["series"]));print([ (x["n"],x["v"][-1]) for x in g["series"] if "Bonao" in x["n"]])
print(os.path.getsize("data/out/sipen.json.gz"))
