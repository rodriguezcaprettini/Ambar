import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import supa,gzip,json
d=json.loads(gzip.decompress(supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/emdocs.json.gz").content))
for k in ("AOCISA","VF1RIC01","PARVA","ALPHA"):
    D=[x for x in d["ents"][k]["docs"] if x["c"]=="fin"]
    print("####",k,len(D))
    for x in D[:45]: print(" ",x["d"],"|",x["t"][:90],"|",x["u"].rsplit("/",1)[-1][:70])
