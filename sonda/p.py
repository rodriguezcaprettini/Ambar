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
        if not p:
            bd=None
            for nm,gg in PR:
                d=gg.distance(mid)
                if bd is None or d<bd[0]: bd=(d,nm)
            if bd and bd[0]<0.03: p=bd[1];C["costa"]+=1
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


ABR={"fco":"francisco","ma":"maria","hnos":"hermanos","hnas":"hermanas","sgto":"sargento","cap":"capitan","cnel":"coronel","tte":"teniente","jhon":"john","1ra":"primera","2da":"segunda","3ra":"tercera","4ta":"cuarta","5ta":"quinta"}
def lev1(a,b):
    if a==b: return True
    if sorted(a)==sorted(b) and len(a)>=6: return True
    if abs(len(a)-len(b))>1: return False
    if len(a)>len(b): a,b=b,a
    i=0
    while i<len(a) and a[i]==b[i]: i+=1
    return a[i:]==b[i+1:] if len(a)<len(b) else a[i+1:]==b[i+1:]
def tm_(a,b,fz):
    a=ABR.get(a,a);b=ABR.get(b,b)
    if a==b: return 2
    if a.isdigit() or b.isdigit(): return 0
    if len(a)==1: return 1 if b[0]==a else 0
    if len(b)==1: return 1 if a[0]==b else 0
    if fz and len(a)>=4 and len(b)>=4 and lev1(a,b): return 2
    return 0
def casa(A,B):
    A=[t for i,t in enumerate(A) if not(i==0 and t in("a","al","hacia"))];B=[t for i,t in enumerate(B) if not(i==0 and t in("a","al","hacia"))]
    if not A or not B: return None
    if len(A)>len(B): A,B=B,A
    ex=len(B)-len(A)
    if ex>1: return None
    if ex==0:
        ms=[tm_(x,y,True) for x,y in zip(A,B)]
        if 0 in ms or ms[-1]!=2 or not any(m==2 and len(x)>=4 for m,x in zip(ms,A)): return None
        if len(A)==1 and len(A[0])<5: return None
        return 0
    # una palabra de más: solo al final (segundo apellido) o iguales en orden sin parecidos
    ms=[tm_(x,y,False) for x,y in zip(A,B[:-1])]
    if 0 not in ms and ms[-1]==2 and len(A)>=2 and any(m==2 and len(x)>=4 for m,x in zip(ms,A)): return 1
    return None
CORTE=re.compile(r"\b(desde|entre|hasta|tramo|esq\.?|esquina)\b|,| - ")
def partes(nom):
    s=sin(nom);s=re.sub(r"([a-z)])desde\b",r"\1 desde",s);m=CORTE.search(s)
    if not m: return None
    base=s[:m.start()].strip();resto=s[m.start():]
    y=z=None
    m1=re.search(r"desde\s+(.*?)\s+hasta\s+(.*)$",resto);m2=re.search(r"entre\s+(.*?)\s+y\s+(.*)$",resto);m3=re.match(r"\s*hasta\s+(.*)$",resto)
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
                for q in s2:
                    d=(p[0]-q[0])**2+(p[1]-q[1])**2
                    if b is None or d<b[0]: b=(d,p)
    return b
class Ctx:
    def __init__(s,p):
        s.p=p;s.O=OSM.get(p,{});s.keys=list(s.O.keys());s.tk={k:k.split() for k in s.keys};s.tks={k:set(v) for k,v in s.tk.items()}
    def viejo(s,k):
        O=s.O
        if k in O: return k
        A=set(k.split())
        if not any(len(t)>=4 for t in A): return None
        c=[q for q in s.keys if (A<=s.tks[q] or s.tks[q]<=A) and any(len(t)>=4 for t in (A&s.tks[q]))]
        if len(c)==1: return c[0]
        if c:
            c.sort(key=lambda q:(abs(len(s.tks[q])-len(A)),-sum(len(x) for x in O[q])))
            if abs(len(s.tks[c[0]])-len(A))<=1: return c[0]
        return None
    def enmun(s,q,g):
        if g is None: return s.O[q]
        return [x for x in s.O[q] if g.contains(Point(x[len(x)//2]))]
    def flex(s,k,g):
        A=k.split()
        if not A or not any(len(t)>=4 for t in A): return None
        c=[]
        for q in s.keys:
            r=casa(A,s.tk[q])
            if r is not None:
                segs=s.enmun(q,g)
                if segs: c.append((r,-sum(len(x) for x in segs),q))
        if not c: return None
        c.sort()
        if len(c)>1 and c[0][0]==c[1][0] and c[1][1]*2<c[0][1]: return None
        return c[0][2]
CT={p:Ctx(p) for p in set(list(NOM.keys())+list(OSM.keys()))}
JUNK=re.compile(r"^(blocks?|cemento|granito|ceramica|mosaicos?|ladrillos?|hormigon|marmol|madera|concreto|granja|zinc|combustible)\b")
OUT={};APR={};ST=collections.Counter();LOG=[]
for p,D in NOM.items():
    R={};F={}
    def pon(k,segs):
        L=R.setdefault(k,[]);vis={json.dumps(x) for x in L}
        for x in segs:
            z=simp(x)
            if json.dumps(z) not in vis: L.append(z);vis.add(json.dumps(z))
    orden=[p]+(["Santo Domingo"] if p=="Distrito Nacional" else ["Distrito Nacional"] if p=="Santo Domingo" else [])
    for nom,mun,sec in D["V"]:
        k=via(nom);ST["V"]+=1
        if not k or not re.search(r"[a-z]{3}",sin(nom)) or JUNK.match(sin(nom)): ST["basura"]+=1;LOG.append(f"BASURA {p} | {mun} | {nom}");continue
        hecho=False
        for pi,pp in enumerate(orden):
            c=CT[pp];g=munde(mun,pp) if pi==0 else None
            q=c.viejo(k) if pi==0 else (k if k in c.O else None)
            if q:
                ST["V_ok" if pi==0 else "V_ok_vecina"]+=1;pon(k,c.O[q]);hecho=True
                if pi: F[k]=ONM[pp].get(q,q)+" · "+pp;LOG.append(f"VECINA {p} | {mun} | {nom}  ->  {ONM[pp].get(q,q)} ({pp})")
                break
        if hecho: continue
        for pi,pp in enumerate(orden):
            c=CT[pp];g=munde(mun,pp) if pi==0 else None
            q=c.flex(k,g)
            if q:
                ST["V_flex"]+=1;pon(k,c.enmun(q,g));F[k]=ONM[pp].get(q,q);LOG.append(f"FLEX {p} | {mun} | {nom}  ->  {ONM[pp].get(q,q)} ({pp})");hecho=True;break
        if hecho: continue
        pt=partes(nom)
        if pt and pt[0] and via(pt[0]):
            kb=via(pt[0])
            for pi,pp in enumerate(orden):
                c=CT[pp];g=munde(mun,pp) if pi==0 else None
                qb=kb if kb in c.O else c.flex(kb,g)
                if qb and not c.enmun(qb,g): qb=None
                if not qb: continue
                X=c.enmun(qb,g);rec=0
                if pt[1] and pt[2]:
                    ky,kz=via(pt[1]),via(pt[2])
                    qy=(ky if ky in c.O else c.flex(ky,g)) if ky else None;qz=(kz if kz in c.O else c.flex(kz,g)) if kz else None
                    if qy and qz and qy!=qb and qz!=qb:
                        cy=cerca(X,c.enmun(qy,g) or c.O[qy]);cz=cerca(X,c.enmun(qz,g) or c.O[qz])
                        if cy and cz and cy[0]<0.0006**2 and cz[0]<0.0006**2:
                            T=pca_t([q_ for x in X for q_ in x]);a,b=sorted([T(cy[1]),T(cz[1])])
                            if b-a>0.0002:
                                X2=[[q_ for q_ in x if a-0.0001<=T(q_)<=b+0.0001] for x in X];X2=[x for x in X2 if len(x)>=2]
                                if X2: X=X2;rec=1
                ST["V_tramo"]+=1;ST["V_tramo_rec"]+=rec;pon(k,X);F[k]=ONM[pp].get(qb,qb)+(" · tramo recortado" if rec else " · calle completa")
                LOG.append(f"TRAMO{rec} {p} | {mun} | {nom}  ->  {ONM[pp].get(qb,qb)}");hecho=True;break
        if hecho: continue
        ST["V_no"]+=1;LOG.append(f"NO {p} | {mun} | {nom}")
    OUT[p]=R
    if F: APR[p]=F
print(dict(ST),dict(C))
OUT["_aprox"]=APR
b=json.dumps(OUT,ensure_ascii=False,separators=(",",":"));print("geo_vias MB",len(b)/1e6)
open("sonda/geo_vias.json.gz","wb").write(gzip.compress(b.encode(),9))
open("sonda/vias_log.txt","w").write("\n".join(LOG))
