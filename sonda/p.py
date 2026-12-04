import sys,json,gzip,os
sys.path.insert(0,"scripts");import supa
os.makedirs("data",exist_ok=True)
supa.bajar_archivo("banca.json.gz","data/x.gz");J=json.loads(gzip.decompress(open("data/x.gz","rb").read()))
def per(x):
  if x.get("p"): return x["p"][0],x["p"][-1]
  y,m=map(int,x["p0"].split("-"));n=len(x["v"])-1;m+=n;return x["p0"],f"{y+(m-1)//12}-{(m-1)%12+1:02d}"
for g in J["grupos"]:
  if g["id"] in("bal","cap"):
    for x in g["series"]:
      a,b=per(x);vv=[v for v in x["v"] if v is not None];print(g["id"],"|",x["n"],"|",a,b,"| último",vv[-1] if vv else None)
