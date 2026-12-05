import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
import os,gzip,json
env=dict(os.environ,PYTHONPATH=site.getusersitepackages())
r=subprocess.run([sys.executable,"sonda/ratios_emisores.py","--no-subir"],capture_output=True,text=True,env=env,timeout=1500)
print(r.stdout[-6000:]);print(r.stderr[-2500:])
d=json.loads(gzip.decompress(open("data/out/ratios_emisores.json.gz","rb").read()))
for k,z in d["ents"].items():
    for p in z["per"][:3]:
        print("##",k,p["p"],p["t"][:50]);print("  x",{a:round(b/1e6,1) for a,b in p["x"].items()});print("  r",p["r"])
        for a,b in p["f"].items(): print("    ",a,"←",b)
