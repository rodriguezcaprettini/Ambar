import sys,gzip,json;sys.path.insert(0,"sonda");import supa
supa.bajar_archivo("banca_ent.json.gz","/tmp/be.gz")
D=json.loads(gzip.decompress(open("/tmp/be.gz","rb").read()))
g=[g for g in D["grupos"] if g["id"]=="ent_act"][0]
for s in g["series"]:print(s["id"],"|",s["n"],"|",s["v"][-1] if s["v"] else None)
print([ (g["id"],g["n"]) for g in D["grupos"]])
