import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import os,gzip,json
env=dict(os.environ,PYTHONPATH=site.getusersitepackages())
for c in (["sonda/emisores_docs.py","--forzar"],["sonda/bancos_eeff.py","--forzar"]):
    r=subprocess.run([sys.executable]+c,capture_output=True,text=True,env=env,timeout=900)
    print("####",c,r.returncode);print("\n".join(l for l in r.stdout.splitlines() if any(k in l for k in ("PARVA","ALPHA","AOCISA","VF1RIC01","BPROMER","PROMERICA","BONANZA","Subido","Total","sin cambios","revisado"))));print(r.stderr[-1500:])
d=json.loads(gzip.decompress(open("data/out/emdocs.json.gz","rb").read()))
for k in ("PARVA","ALPHA","AOCISA","VF1RIC01","BPROMER"):
    z=d["ents"].get(k,{});D=z.get("docs",[]);print(k,len(D),{c:sum(1 for x in D if x["c"]==c) for c in ("fin","cal","hr","pro","anu","otr")},[ (x["d"],x["t"][:60]) for x in D if x["c"]=="fin"][:4])
b=json.loads(gzip.decompress(open("data/out/bancos_eeff.json.gz","rb").read()))
for k in ("PROMERICA","BONANZA"):
    A=[a for a in b["archivos"] if a["g"]==k];print(k,len(A),b["sitios"].get(k),[(a["t"][:40],a["yk"]) for a in A][:8])
