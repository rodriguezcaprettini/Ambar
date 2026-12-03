import sys,gzip,json,collections,random;sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("sipen.json.gz","/tmp/p.gz")
D=json.loads(gzip.decompress(open("/tmp/p.gz","rb").read()))
A=[a for a in D["archivos"] if a["g"].startswith("Estados financieros")]
print(collections.Counter(a["g"] for a in A))
O=[a for a in A if "Otras" in a["g"]];random.seed(1)
for a in random.sample(O,40):print(a["t"][:150],"|",a["y"],"|",a["u"][-90:])
supa.bajar_archivo("bancos_eeff.json.gz","/tmp/b.gz")
B=json.loads(gzip.decompress(open("/tmp/b.gz","rb").read()))
R=[a for a in B["archivos"] if a["g"]=="BANRESERVAS"]
print(collections.Counter((a["t"],a["y"][:3]) for a in R).most_common(30))
for a in R[:25]:print(a["t"],a["y"],a["d"][:70],a["u"][-70:])
