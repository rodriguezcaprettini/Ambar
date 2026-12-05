import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import supa,gzip,json
d=json.loads(gzip.decompress(supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/monetario.json.gz").content))
print(d.get("actualizado"))
for g in d["grupos"]:
    if g["id"]=="sub_not_r":
        for s in g["series"]:
            p=s.get("p") or []
            for f in ("2017-05-10","2017-07-18"):
                if f in p: print(s["n"],f,s["v"][p.index(f)])
            print(s["n"],"min",min(s["v"]))
for k in ("banca.json.gz","banca_ent.json.gz"):
    b=json.loads(gzip.decompress(supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/{k}").content));print(k,b.get("actualizado"))
    for g in b["grupos"]:
        if g["id"] in ("bal","ent_dep"):
            for s in g["series"]:
                if g["id"]=="ent_dep" or "público" in s["n"].lower() or "publico" in s["n"].lower():
                    print(g["id"],s["n"][:40],s.get("p0") or (s.get("p") or ["?"])[0]);
                    if g["id"]=="ent_dep": break
