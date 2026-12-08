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
OSM=collections.defaultdict(lambda:collections.defaultdict(list));ONM=collections.defaultdict(dict);C=collections.Counter()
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
            if k: OSM[p][k].append(pts);ONM[p].setdefault(k,t.get("name") or n)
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

import difflib
ABR={"fco":"francisco","ma":"maria","hnos":"hermanos","hnas":"hermanas","sgto":"sargento","cap":"capitan","cnel":"coronel","tte":"teniente","ant":"antonio","alt":"altagracia","jose":"jose","rep":"republica","ind":"independencia","rest":"restauracion","nstra":"nuestra","sra":"senora","1ra":"primera","2da":"segunda","3ra":"tercera","4ta":"cuarta","5ta":"quinta"}
def tm_(a,b):
    a=ABR.get(a,a);b=ABR.get(b,b)
    if a==b: return 2
    if a.isdigit() or b.isdigit(): return 0
    if len(a)==1: return 1 if b[0]==a else 0
    if len(b)==1: return 1 if a[0]==b else 0
    if len(a)>=4 and len(b)>=4 and difflib.SequenceMatcher(None,a,b).ratio()>=0.84: return 2
    return 0
def casa(A,B):
    """tokens de la corta, en orden, dentro de la larga; devuelve (extras, fuertes) o None"""
    if len(A)>len(B): A,B=B,A
    j=0;fu=0
    for t in A:
        ok=False
        while j<len(B):
            m=tm_(t,B[j]);j+=1
            if m:
                ok=True
                if m==2 and len(t)>=4: fu+=1
                break
        if not ok: return None
    if not fu or tm_(A[-1],B[-1])==0 and len(A)>1 and len(B)-len(A)>1: return None
    return (len(B)-len(A),fu)
CORTE=re.compile(r"\b(desde|entre|hasta|tramo|esq\.?|esquina)\b|,| - ")
def partes(nom):
    s=sin(nom);m=CORTE.search(s)
    if not m: return None
    base=s[:m.start()].strip();resto=s[m.start():]
    y=z=None
    m1=re.search(r"desde\s+(.*?)\s+hasta\s+(.*)$",resto)
    m2=re.search(r"entre\s+(.*?)\s+y\s+(.*)$",resto)
    if m1: y,z=m1.group(1),m1.group(2)
    elif m2: y,z=m2.group(1),m2.group(2)
    return base,y,z
def pca_t(P):
    n=len(P);mx=sum(p[0] for p in P)/n;my=sum(p[1] for p in P)/n
    sxx=sum((p[0]-mx)**2 for p in P);syy=sum((p[1]-my)**2 for p in P);sxy=sum((p[0]-mx)*(p[1]-my) for p in P)
    th=0.5*math.atan2(2*sxy,sxx-syy);ux,uy=math.cos(th),math.sin(th)
    return lambda p:(p[0]-mx)*ux+(p[1]-my)*uy
def cerca(X,Y):
    b=None
    for s in X:
        for p in s:
            for s2 in Y:
                for q in s2[::2]+[s2[-1]]:
                    d=(p[0]-q[0])**2+(p[1]-q[1])**2
                    if b is None or d<b[0]: b=(d,p)
    return b
OUT={};APR={};ST=collections.Counter();LOG=[]
for p,D in NOM.items():
    O=OSM.get(p,{});keys=list(O.keys());tk={k:k.split() for k in keys};tks={k:set(v) for k,v in tk.items()}
    def viejo(k):
        if k in O: return k
        A=set(k.split())
        if not any(len(t)>=4 for t in A): return None
        c=[q for q in keys if (A<=tks[q] or tks[q]<=A) and any(len(t)>=4 for t in (A&tks[q]))]
        if len(c)==1: return c[0]
        if c:
            c.sort(key=lambda q:(abs(len(tks[q])-len(A)),-sum(len(s) for s in O[q])))
            if abs(len(tks[c[0]])-len(A))<=1: return c[0]
        return None
    def enmun(q,g):
        if g is None: return O[q]
        return [s for s in O[q] if g.contains(Point(s[len(s)//2]))]
    def flex(k,g):
        A=k.split()
        if not A or not any(len(t)>=4 for t in A): return None
        c=[]
        for q in keys:
            r=casa(A,tk[q])
            if r and r[0]<=2:
                segs=enmun(q,g)
                if segs: c.append((r[0],-r[1],-sum(len(s) for s in segs),q))
        if not c: return None
        c.sort()
        if len(c)>1 and c[0][:2]==c[1][:2] and c[0][3]!=c[1][3]:
            # empate entre dos calles distintas: solo si una tiene el doble de trazado
            if c[0][2]>c[1][2]*2: return None
        return c[0][3]
    R={};F={}
    def pon(k,segs):
        L=R.setdefault(k,[]);vis={json.dumps(x) for x in L}
        for s in segs:
            z=simp(s)
            if json.dumps(z) not in vis: L.append(z)
    for nom,mun,sec in D["V"]:
        k=via(nom);ST["V"]+=1
        if not k: ST["sin_clave"]+=1;continue
        q=viejo(k)
        if q: ST["V_ok"]+=1;pon(k,O[q]);continue
        g=munde(mun,p)
        q=flex(k,g)
        if q:
            ST["V_flex"]+=1;pon(k,enmun(q,g));F[k]=ONM[p].get(q,q);LOG.append(f"FLEX {p} | {mun} | {nom}  ->  {ONM[p].get(q,q)}");continue
        pt=partes(nom)
        if pt and pt[0]:
            kb=via(pt[0]);qb=(viejo(kb) if kb else None)
            if qb and g is not None and not enmun(qb,g): qb=None
            if not qb and kb: qb=flex(kb,g)
            if qb:
                X=enmun(qb,g) or O[qb];rec=0
                if pt[1] and pt[2]:
                    ky,kz=via(pt[1]),via(pt[2])
                    qy=(viejo(ky) or flex(ky,g)) if ky else None;qz=(viejo(kz) or flex(kz,g)) if kz else None
                    if qy and qz and qy!=qb and qz!=qb:
                        cy=cerca(X,enmun(qy,g) or O[qy]);cz=cerca(X,enmun(qz,g) or O[qz])
                        if cy and cz and cy[0]<0.0006**2 and cz[0]<0.0006**2:
                            T=pca_t([q_ for s in X for q_ in s]);a,b=sorted([T(cy[1]),T(cz[1])])
                            if b-a>0.0002:
                                X2=[]
                                for s in X:
                                    cur=[q_ for q_ in s if a-0.0001<=T(q_)<=b+0.0001]
                                    if len(cur)>=2: X2.append(cur)
                                if X2: X=X2;rec=1
                ST["V_tramo"]+=1;ST["V_tramo_rec"]+=rec;pon(k,X);F[k]=ONM[p].get(qb,qb)+(" (tramo recortado)" if rec else " (calle completa)")
                LOG.append(f"TRAMO{rec} {p} | {mun} | {nom}  ->  {ONM[p].get(qb,qb)}");continue
        ST["V_no"]+=1;LOG.append(f"NO {p} | {mun} | {nom}")
    OUT[p]=R
    if F: APR[p]=F
print(dict(ST))
OUT["_aprox"]=APR
b=json.dumps(OUT,ensure_ascii=False,separators=(",",":"));print("geo_vias MB",len(b)/1e6)
open("sonda/geo_vias.json.gz","wb").write(gzip.compress(b.encode(),9))
open("sonda/vias_log.txt","w").write("\n".join(LOG))
