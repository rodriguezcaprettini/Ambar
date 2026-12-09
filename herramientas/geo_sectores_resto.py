import json,gzip,re,unicodedata,collections
from shapely.geometry import Polygon
from shapely.ops import unary_union
R='/home/claude/ambar-repo/'
exec(open('/home/claude/ambar-repo/herramientas/geo_sectores_estimados.py').read().split("ST=collections.Counter()")[0].split("GS=json.load")[0])  # utilidades y BP
GS=json.load(open(R+'geo_sectores.json'));LOC=json.load(open('/tmp/geo/locs.json'))
exec("def _dummy(): pass")
src=open('/home/claude/ambar-repo/herramientas/geo_sectores_estimados.py').read()
a=src.index("def sin(s)");b=src.index("ST=collections.Counter()")
exec(src[a:b])
RES={};n=0
for p in sorted(LOC):
    if p=="Distrito Nacional": continue
    L=byP.get(p,[]);claimed=[]
    for e in GS["prov"].get(p,[]):
        if e.get("roe"): continue
        g=geom(e["r"])
        if g is not None: claimed.append(g)
    U=unary_union(claimed).buffer(0) if claimed else None
    muns=sorted({r[2] for r in LOC[p] if r[0]=="S"})
    RES[p]={}
    for m in muns:
        B=[o["g"] for o in L if munok(m,o["mun"]) or munok(m,o["dm"])]
        if not B: continue
        Z=unary_union(B).buffer(0)
        if U is not None: Z=Z.difference(U)
        Z=Z.buffer(-0.0003).buffer(0.0003).simplify(0.0006)
        if Z.is_empty: continue
        P=list(Z.geoms) if Z.geom_type!="Polygon" else [Z]
        rr=[[[round(x,4),round(y,4)] for x,y in q.exterior.coords] for q in P if q.geom_type=="Polygon" and q.area>4e-6]
        if rr: RES[p][m]=rr;n+=1
GS["resto"]=RES
s=json.dumps(GS,ensure_ascii=False,separators=(",",":"));open(R+'geo_sectores.json','w',encoding='utf-8').write(s)
print("zonas",n,"vértices",sum(len(r) for v in RES.values() for z in v.values() for r in z),"archivo",len(s)//1024,"KB gz",len(gzip.compress(s.encode(),9))//1024)
