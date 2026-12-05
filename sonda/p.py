import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import supa,gzip,json
d=json.loads(gzip.decompress(supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/simv.json.gz").content))
print(list(d.keys()));ce=d["cust_emi"];print({k:(v if not isinstance(v,list) else len(v)) for k,v in ce.items()})
R=ce["rows"];B=[r for r in R if r[1].lower().startswith("banco central")]
print("BC usd>0:",[r for r in B if r[3]])
ps=sorted({r[0] for r in B if r[3]})
for p in ps:
    print(p,[r for r in R if r[0]==p])
    i=sorted({r[0] for r in R}).index(p);prev=sorted({r[0] for r in R})[i-1];print(prev,[r for r in R if r[0]==prev])
print("col monedas BC:",{(c[4]) for c in d.get("coloc",{}).get("rows",[]) if "banco central" in str(c[1]).lower()} if "coloc" in d else [k for k in d])
