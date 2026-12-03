import sys,gzip,json;sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("dgii.json.gz","/tmp/d.gz");D=json.loads(gzip.decompress(open("/tmp/d.gz","rb").read()))
g=[g for g in D["grupos"] if g["id"]=="rec"][0];s=g["series"][0]
print(s["id"],s.get("p0"),len(s["v"]));print(list(enumerate(s["v"])))
print(len(g["series"]),[x["n"] for x in g["series"][:40]])
