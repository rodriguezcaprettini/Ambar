import sys,json,gzip,os
sys.path.insert(0,"scripts");import supa
os.makedirs("data",exist_ok=True)
for f in ["banca","banca_ent","banca_det"]:
  supa.bajar_archivo(f+".json.gz","data/x.gz");J=json.loads(gzip.decompress(open("data/x.gz","rb").read()))
  print("\n###",f,{k:J[k] for k in J if k not in("grupos","archivos","hash")} )
  for g in J["grupos"]:
    s=g["series"][0];p0=s.get("p0") or (s.get("p") or ["?"])[0]
    ini=min((x.get("p0") or (x.get("p") or ["9999"])[0]) for x in g["series"])
    print(" ",g["id"],"|",g["n"][:70],"|",len(g["series"]),"| desde",ini)
