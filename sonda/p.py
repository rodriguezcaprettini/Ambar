import sys,subprocess,os,json,gzip,re,collections,unicodedata
subprocess.run([sys.executable,"-m","pip","install","-q","overturemaps","shapely"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
from shapely.geometry import Polygon,Point,shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
def sin(s): return unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
def cl(n):
    s=sin(n);s=re.sub(r"\(.*?\)"," ",s)
    s=re.sub(r"\b(sector|ensanche|ens|urbanizacion|urb|residencial|res|barrio|bo|proyecto|reparto|villa|los|las|el|la|de|del|y)\b\.?"," ",s)
    return re.sub(r"[^a-z0-9]+"," ",s).strip()
G=json.load(open("sonda/geo_rd.json"));U=json.load(open("sonda/sinloc.json"))
def pol(rs): return unary_union([Polygon(r).buffer(0) for r in rs if len(r)>=4])
MU=[(m["n"],m["p"],pol(m["r"])) for m in G["mun"]];tm=STRtree([g for _,_,g in MU])
def tk(n): return {t for t in re.sub(r"[^a-z0-9]+"," ",sin(n)).split() if len(t)>2 and t not in("del","las","los")}
def munok(a,b):
    A,B=tk(a),tk(b);return bool(A) and bool(B) and (A<=B or B<=A)
IDX=collections.defaultdict(lambda:collections.defaultdict(list))  # prov → clave → [(lon,lat,mun,nombre,fuente,cat)]
tot=collections.Counter()
for tipo in ("place","division"):
    f=f"/tmp/ov_{tipo}.geojsonseq"
    r=subprocess.run([sys.executable,"-m","overturemaps","download","--bbox=-72.05,17.45,-68.3,19.95","-f","geojsonseq","--type="+tipo,"-o",f],capture_output=True,text=True)
    print(tipo,"rc",r.returncode,(r.stderr or "")[-300:],os.path.getsize(f) if os.path.exists(f) else 0)
    if not os.path.exists(f): continue
    for ln in open(f,encoding="utf-8"):
        ln=ln.strip().lstrip("\x1e")
        if not ln: continue
        try: ft=json.loads(ln)
        except Exception: continue
        pr=ft.get("properties") or {};g=ft.get("geometry") or {}
        if g.get("type")!="Point": continue
        lon,lat=g["coordinates"][:2]
        nm=pr.get("names") or {};names=[nm.get("primary")]+list((nm.get("common") or {}).values() if isinstance(nm.get("common"),dict) else [])
        names=[x for x in names if x]
        if not names: continue
        pt=Point(lon,lat);mu=None
        for i in tm.query(pt):
            if MU[i][2].contains(pt): mu=MU[i];break
        if not mu: continue
        tot[tipo]+=1
        cat=(pr.get("categories") or {}).get("primary") if tipo=="place" else pr.get("subtype")
        src=",".join(sorted({(s.get("dataset") or "") for s in (pr.get("sources") or [])}))
        for n in names:
            k=cl(n)
            if k: IDX[mu[1]][k].append((round(lon,5),round(lat,5),mu[0],n,src,cat or "",tipo))
print("Overture en RD:",dict(tot))
RES={};ST=collections.Counter();ej=[]
for p,L in U.items():
    I=IDX.get(p,{});RES[p]={}
    for cat,nom,mun,sec in L:
        ST[cat]+=1;k=cl(nom)
        if not k or len(k)<4: continue
        c=I.get(k) or []
        cm=[x for x in c if munok(mun,x[2])]
        if not cm: continue
        # si hay varios, exige que estén juntos (menos de ~2 km) y toma el centro
        xs=[x[0] for x in cm];ys=[x[1] for x in cm]
        if max(xs)-min(xs)>0.02 or max(ys)-min(ys)>0.02:
            dv=[x for x in cm if x[6]=="division"]
            if len(dv)==1: cm=dv;xs=[dv[0][0]];ys=[dv[0][1]]
            else: ST[cat+"_disperso"]+=1;continue
        ST[cat+"_ok"]+=1
        RES[p][cat+"|"+nom+"|"+mun+"|"+sec]=[round(sum(xs)/len(xs),5),round(sum(ys)/len(ys),5),len(cm),cm[0][3],cm[0][4],cm[0][5],cm[0][6]]
        if len(ej)<40: ej.append((p,cat,nom,mun,"→",cm[0][3],cm[0][5],cm[0][4],len(cm)))
print(dict(ST))
for e in ej: print("  ",e)
print("por tipo de fuente:",collections.Counter(v[6]+"/"+v[4] for d in RES.values() for v in d.values()).most_common(8))
print("categorías:",collections.Counter(v[5] for d in RES.values() for v in d.values()).most_common(25))
open("sonda/overture_hits.json","w").write(json.dumps(RES,ensure_ascii=False))
