import sys,subprocess,os,json,gzip,re,collections,unicodedata,math
subprocess.run([sys.executable,"-m","pip","install","-q","osmium","shapely"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import osmium
from shapely.geometry import Polygon,Point,LineString
from shapely.strtree import STRtree
def sin(s): return unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
RX=re.compile(r"\b(avenida|ave|av|calle|c/|carretera|carr|autopista|aut|autovia|prolongacion|prol|boulevard|bulevar|blvd|paseo|camino|callejon|via|expreso|marginal|de la|de los|de las|del|de|la|el|los|las|dr|doctor|gral|general|pte|presidente|ing|ingeniero|lic|prof|profesor|padre|monsenor|mons|san|santa|sto|santo)\b\.?")
def via(n): return re.sub(r"[^a-z0-9]+"," ",RX.sub(" ",re.sub(r"\(.*?\)"," ",sin(n)))).strip()
ESV=re.compile(r"^\s*(calle|c/|av\.?|ave\.?|avenida|carretera|carr\.?|autopista|autovia|camino|prolongacion|prol\.?|callejon|boulevard|bulevar|blvd|paseo|marginal)\b")
G=json.load(open("sonda/geo_rd.json"));NOM=json.load(open("sonda/nombres.json"))
def pol(rs):
    ps=[Polygon(r) for r in rs if len(r)>=4];ps=[q if q.is_valid else q.buffer(0) for q in ps]
    from shapely.ops import unary_union
    return unary_union(ps)
PR=[(x["n"],pol(x["r"])) for x in G["prov"]];MU=[(m["n"],m["p"],pol(m["r"])) for m in G["mun"]]
tp=STRtree([g for _,g in PR]);tm=STRtree([g for _,_,g in MU])
for u in ["https://download.openstreetmap.fr/extracts/central-america/dominican_republic-latest.osm.pbf","https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf"]:
    r=subprocess.run(["curl","-4","-sSL","--max-time","800","-A","Ambar-terminal/1.0","-o","/tmp/dr.pbf",u],capture_output=True,text=True);print(u[-45:],r.returncode,r.stderr[:120])
    if r.returncode==0 and os.path.exists("/tmp/dr.pbf") and os.path.getsize("/tmp/dr.pbf")>5e6: break
OSM=collections.defaultdict(lambda:collections.defaultdict(list));C=collections.Counter()
class H(osmium.SimpleHandler):
    def way(self,w):
        t=w.tags
        if "highway" not in t: return
        n=t.get("name") or t.get("official_name") or t.get("alt_name")
        if not n: return
        try: pts=[(nd.lon,nd.lat) for nd in w.nodes if nd.location.valid()]
        except Exception: return
        if len(pts)<2: return
        mid=Point(pts[len(pts)//2]);p=None
        for i in tp.query(mid):
            if PR[i][1].contains(mid): p=PR[i][0];break
        if not p: return
        C["ways"]+=1
        ks={via(x) for x in (t.get("name"),t.get("official_name"),t.get("alt_name"),t.get("old_name")) if x}
        for k in ks:
            if k: OSM[p][k].append(pts)
H().apply_file("/tmp/dr.pbf",locations=True,idx="flex_mem")
print("vías OSM con nombre",C["ways"],"provincias",len(OSM))
def munde(nombre,prov):
    A={t for t in re.sub(r"[^a-z0-9]+"," ",sin(nombre)).split() if len(t)>2 and t not in("del","las","los")}
    best=None
    for n,p,g in MU:
        if p!=prov: continue
        B={t for t in re.sub(r"[^a-z0-9]+"," ",sin(n)).split() if len(t)>2 and t not in("del","las","los")}
        if A and B and (A<=B or B<=A): best=g;break
    return best
def simp(pts):
    ls=LineString(pts).simplify(0.00003)
    return [[round(x,5),round(y,5)] for x,y in ls.coords]
OUT={};APX={};ST=collections.Counter()
for p,D in NOM.items():
    O=OSM.get(p,{});keys=list(O.keys());tk={k:set(k.split()) for k in keys}
    def busca(nom):
        k=via(nom)
        if not k: return None,None
        if k in O: return k,k
        A=set(k.split())
        if not any(len(t)>=4 for t in A): return k,None
        c=[q for q in keys if (A<=tk[q] or tk[q]<=A) and any(len(t)>=4 for t in (A&tk[q]))]
        if len(c)==1: return k,c[0]
        if c:
            c.sort(key=lambda q:(abs(len(tk[q])-len(A)),-sum(len(s) for s in O[q])))
            if abs(len(tk[c[0]])-len(A))<=1: return k,c[0]
        return k,None
    R={}
    for nom,mun,sec in D["V"]:
        k,q=busca(nom);ST["V"]+=1
        if q:
            ST["V_ok"]+=1
            if k not in R: R[k]=[simp(s) for s in O[q]]
    for nom,mun,sec,cat in D["O"]:
        if not ESV.match(sin(nom)): continue
        ST["O_calle"]+=1
        k,q=busca(nom)
        if not q: continue
        segs=O[q];g=munde(mun,p)
        if g is not None:
            dentro=[s for s in segs if g.contains(Point(s[len(s)//2]))]
            if dentro: segs=dentro
            elif len(O[q])>3: continue
        s=max(segs,key=len);c=s[len(s)//2]
        APX.setdefault(p,{})[("S|"+nom+"|"+mun) if cat=="S" else (sec+"|"+nom)]=[round(c[0],5),round(c[1],5),"vía",nom,"OpenStreetMap (calle)",1];ST["O_ok"]+=1
    OUT[p]=R
    print(p.ljust(24),"vías Catastro",len(D["V"]),"con calle OSM",sum(1 for nom,_,_ in D["V"] if busca(nom)[1]),"claves",len(R))
print(dict(ST))
b=json.dumps(OUT,ensure_ascii=False,separators=(",",":"));print("geo_vias MB",len(b)/1e6)
open("sonda/geo_vias.json.gz","wb").write(gzip.compress(b.encode(),9));open("sonda/apx_vias.json","w").write(json.dumps(APX,ensure_ascii=False))
print("gz MB",os.path.getsize("sonda/geo_vias.json.gz")/1e6)
