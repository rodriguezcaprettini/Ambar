import sys,json,gzip,os
sys.path.insert(0,"scripts");import supa
os.makedirs("data",exist_ok=True)
supa.bajar_archivo("banca.json.gz","data/x.gz");J=json.loads(gzip.decompress(open("data/x.gz","rb").read()))
def ser(x):
  if x.get("p"): return dict(zip(x["p"],x["v"]))
  y,m=map(int,x["p0"].split("-"));D={}
  for v in x["v"]:
    D[f"{y}-{m:02d}"]=v;m+=1
    if m>12:m=1;y+=1
  return D
g=[g for g in J["grupos"] if g["id"]=="bal"][0]
for x in g["series"]:
  D=ser(x);print(f'{x["n"][:55]:55}',[round(D.get(p) or 0) for p in ("2021-10","2021-11","2021-12","2022-01","2022-02","2022-03")])
g=[g for g in J["grupos"] if g["id"]=="cap"][0];D=ser(g["series"][0]);print("cap total",[round(D.get(p) or 0) for p in ("2021-11","2021-12","2022-01","2022-02")])
