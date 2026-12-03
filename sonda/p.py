import sys,gzip,json;sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("sipen.json.gz","/tmp/p.gz");D=json.loads(gzip.decompress(open("/tmp/p.gz","rb").read()))
for g in D["grupos"]:
  for s in g["series"]:
    if "bonao" in s["n"].lower():
      p=[s["p0"]] if "p0" in s else s.get("p",[]);print(g["id"],g["n"],s["n"],s.get("p0"),s.get("p",[])[-6:],s["v"][-8:],len(s["v"]))
  if g["id"].startswith("car_emi"):print(g["id"],g["n"],[x["n"] for x in g["series"]][:40])
