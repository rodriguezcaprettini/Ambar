"""
Segundo paso de los polígonos de sectores fuera del Distrito Nacional: límites ESTIMADOS con premisas para los
sectores de Catastro que no tienen un barrio de la ONE con su mismo nombre (ver herramientas/geo_sectores_one.py).
Premisas, en orden: (n) nombre parecido a un barrio o paraje de la ONE del mismo municipio, con un solo candidato;
(p) el punto de referencia del sector (OpenStreetMap o GeoNames) cae dentro de un barrio o paraje de la ONE;
(v) si varios sectores caen en el mismo barrio, se reparte entre ellos por cercanía (Voronoi).
Los sectores sin ninguna referencia de ubicación no se dibujan.
Entradas: /tmp/geo/one_bp.json.gz (capa de la ONE bajada por geo_sectores_one.py) y /tmp/geo/locs.json
(ubicación de cada sector tal como la calcula el mapa: ctUbica + aproximaciones de geo_sectores.json).
"""
import json,gzip,re,unicodedata,collections,math
from shapely.geometry import Polygon,MultiPolygon,Point,box
from shapely.strtree import STRtree
from shapely.ops import unary_union
R='/home/claude/ambar-repo/'
BP=json.load(gzip.open('/tmp/geo/one_bp.json.gz'))
GS=json.load(open(R+'geo_sectores.json'))
LOC=json.load(open('/tmp/geo/locs.json'))
def sin(s): return unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
def cl(n):
    s=sin(n);s=re.sub(r"\bvalor promedio\b.*$","",s)
    s=re.sub(r"^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+","",s);s=re.sub(r"^(de|del)\s+","",s)
    return re.sub(r"[^a-z0-9]+"," ",s).strip()
STOP={"de","del","la","las","los","el","dm","d","m","municipio","zu","zona","urbana","y","o","en"}
GEN=STOP|{"sector","barrio","urbanizacion","urb","residencial","res","ensanche","ens","villa","pueblo","centro","proyecto","reparto","nuevo","nueva","arriba","abajo","norte","sur","este","oeste","san","santa","los","las","i","ii","iii","1","2","3"}
def toks(s): return {t for t in cl(s).split() if t not in STOP}
def munok(a,b):
    A,B=toks(a),toks(b);return bool(A) and bool(B) and (A<=B or B<=A)
PA={"Baoruco":"Bahoruco","Sanchez Ramírez":"Sánchez Ramírez"}
def geom(rings):
    ps=[]
    for r in rings:
        if len(r)>=4:
            g=Polygon(r)
            if not g.is_valid: g=g.buffer(0)
            if not g.is_empty: ps.append(g)
    if not ps: return None
    ps.sort(key=lambda g:-g.area);out=ps[0]
    for g in ps[1:]:
        out=out.difference(g) if out.contains(g.representative_point()) else out.union(g)
    return out
byP=collections.defaultdict(list)
for o in BP:
    g=geom(o[7])
    if g is not None and not g.is_empty: byP[PA.get(o[6],o[6])].append({"cod":o[0],"n":o[1],"t":o[2],"dm":o[4],"mun":o[5],"g":g})
def rings(g):
    g=g.simplify(0.00005)
    P=list(g.geoms) if g.geom_type in("MultiPolygon","GeometryCollection") else [g]
    return [[[round(x,5),round(y,5)] for x,y in p.exterior.coords] for p in P if p.geom_type=="Polygon" and p.area>2e-9]
def voronoi(G,pts):
    k=math.cos(math.radians(G.centroid.y));out=[]
    minx,miny,maxx,maxy=G.bounds;D=max(maxx-minx,maxy-miny)*4+0.1
    for i,a in enumerate(pts):
        cell=G
        for j,b in enumerate(pts):
            if i==j: continue
            nx,ny=(b[0]-a[0])*k,(b[1]-a[1])
            L=math.hypot(nx,ny)
            if L<1e-9: continue
            nx/=L;ny/=L;mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
            # semiplano del lado de a: rectángulo grande detrás de la mediatriz
            tx,ty=-ny,nx
            ux,uy=nx/k,ny;vx,vy=tx/k,ty
            H=Polygon([(mx+vx*D,my+vy*D),(mx-vx*D,my-vy*D),(mx-vx*D-ux*D,my-vy*D-uy*D),(mx+vx*D-ux*D,my+vy*D-uy*D)])
            cell=cell.intersection(H)
            if cell.is_empty: break
        out.append(cell if not cell.is_empty else None)
    return out
ST=collections.Counter();DET={}
NEW={"Distrito Nacional":GS["prov"]["Distrito Nacional"]}
for p in sorted(LOC):
    if p=="Distrito Nacional": continue
    L=byP.get(p,[]);tree=STRtree([o["g"] for o in L]) if L else None
    bycod={o["cod"]:o for o in L}
    SEC=[r for r in LOC[p] if r[0]=="S"]
    old=GS["prov"].get(p,[]);extra=[e for e in old if e.get("roe")]
    own={}  # (clave,mun) → bp cod, real
    for e in old:
        if not e.get("roe") and e.get("bp") in bycod: own[(cl(e["n"]),e["m"])]=(e["bp"],e.get("q",0),e["n"])
    asign=collections.defaultdict(list)  # bp cod → [(nom,mun,punto|None,tipo)]
    usados={v[0] for v in own.values()}
    pend=[]
    for cat,nom,mun,sector,c,ap in SEC:
        k=(cl(nom),mun)
        if k in own: asign[own[k][0]].append((nom,mun,None,"q" if own[k][1] else "r"));continue
        pend.append((nom,mun,c))
    # premisa A: nombre parecido dentro del municipio (un solo candidato)
    pend2=[]
    for nom,mun,c in pend:
        A=toks(nom);sig={t for t in A if t not in GEN and len(t)>=5}
        cand=[]
        if sig:
            for o in L:
                if not(munok(mun,o["mun"]) or munok(mun,o["dm"])): continue
                for part in re.split(r"\s+o\s+",o["n"]):
                    B=toks(part)
                    if B and (A<=B or B<=A) and sig&B: cand.append(o);break
        if len(cand)==1: asign[cand[0]["cod"]].append((nom,mun,c,"n"))
        else: pend2.append((nom,mun,c))
    # premisa B: el punto de referencia cae dentro de un barrio o paraje de la ONE
    sinloc=0
    for nom,mun,c in pend2:
        if not c: sinloc+=1;ST["sin_ubicacion"]+=1;continue
        pt=Point(c);hit=None
        for i in tree.query(pt):
            if L[i]["g"].contains(pt): hit=L[i];break
        if hit is None:
            i=tree.nearest(pt);hit=L[i]
            if hit["g"].distance(pt)>0.01: sinloc+=1;ST["punto_fuera"]+=1;continue
        asign[hit["cod"]].append((nom,mun,c,"p"))
    P=[];cnt=collections.Counter()
    for cod,C in asign.items():
        o=bycod[cod];G=o["g"]
        if len(C)==1:
            nom,mun,c,t=C[0];rr=rings(G)
            if not rr: continue
            e={"n":nom,"m":mun,"r":rr,"one":o["n"],"bp":cod,"lim":[]}
            if t=="q": e["q"]=1
            if t in("n","p"): e["e"]=t
            P.append(e);cnt[t]+=1
        else:
            rp=G.representative_point();pts=[];k=0
            for nom,mun,c,t in C:
                if c and G.buffer(0.002).contains(Point(c)): pts.append(list(c))
                else:
                    # sin punto propio dentro del barrio: se reparte alrededor del centro
                    ang=2*math.pi*k/max(len(C),1);k+=1;d=min(G.bounds[2]-G.bounds[0],G.bounds[3]-G.bounds[1])*0.18
                    pts.append([rp.x+d*math.cos(ang),rp.y+d*math.sin(ang)])
            for i in range(len(pts)):
                for j in range(i):
                    if abs(pts[i][0]-pts[j][0])<1e-6 and abs(pts[i][1]-pts[j][1])<1e-6: pts[i][0]+=1e-4*(i+1);pts[i][1]+=7e-5*(i+1)
            V=voronoi(G,pts)
            for (nom,mun,c,t),cell in zip(C,V):
                if cell is None: ST["celda_vacia"]+=1;continue
                rr=rings(cell)
                if not rr: ST["celda_vacia"]+=1;continue
                P.append({"n":nom,"m":mun,"r":rr,"one":o["n"],"bp":cod,"lim":[],"e":"v","k":len(C)});cnt["v"]+=1
    NEW[p]=P+extra
    DET[p]=(len(SEC),cnt["r"]+cnt["q"],cnt["n"],cnt["p"],cnt["v"],sinloc)
    for k,v in cnt.items(): ST[k]+=v
print("provincia                 sect  igual  parecido  punto  reparto  sin delimitar")
for p,(n,a,b,c,d,s) in DET.items(): print(p.ljust(24),str(n).rjust(5),str(a).rjust(6),str(b).rjust(9),str(c).rjust(6),str(d).rjust(8),str(s).rjust(8))
T=[sum(x[i] for x in DET.values()) for i in range(6)];print("TOTAL".ljust(24),T,dict(ST))
GS["prov"]=NEW
GS["fuentes"]["premisas"]={"n":"nombre parecido al de un barrio o paraje de la ONE del mismo municipio (un solo candidato)","p":"el punto de referencia del sector (OpenStreetMap o GeoNames) cae dentro de ese barrio o paraje de la ONE y es el único sector de Catastro que cae ahí","v":"varios sectores de Catastro caen en el mismo barrio o paraje de la ONE: se reparte entre ellos por cercanía a su punto de referencia (polígonos de Voronoi)"}
s=json.dumps(GS,ensure_ascii=False,separators=(",",":"))
open(R+'geo_sectores.json','w',encoding='utf-8').write(s)
print("geo_sectores.json",len(s)//1024,"KB gz",len(gzip.compress(s.encode(),9))//1024,"KB")
