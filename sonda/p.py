import subprocess,sys,site,gzip,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.argv=["x","--no-subir","--forzar","ALPHA","PARVA"]
sys.path.insert(0,"scripts"); sys.path.insert(0,"sonda")
import ratios_emisores as R
R.main()
o=json.loads(gzip.decompress(open("data/out/ratios_emisores.json.gz","rb").read()))
for c,e in o["ents"].items():
    for z in e["per"][:4]:
        print(c,z["p"],z["t"][:60]); 
        for k,v in z["f"].items(): print("    ",k,"|",v)
