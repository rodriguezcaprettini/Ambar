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
G=json.load(open("sonda/geo_rd.json"));NOM=json.load(open("sonda/vias_in3.json"))
def pol(rs):
    ps=[Polygon(r) for r in rs if len(r)>=4];ps=[q if q.is_valid else q.buffer(0) for q in ps]
    from shapely.ops import unary_union
    return unary_union(ps)
PR=[(x["n"],pol(x["r"])) for x in G["prov"]];MU=[(m["n"]+" "+m.get("a",""),m["p"],pol(m["r"])) for m in sorted(G["mun"],key=lambda m:m.get("dm",0))]
tp=STRtree([g for _,g in PR]);tm=STRtree([g for _,_,g in MU])
for u in ["https://download.openstreetmap.fr/extracts/central-america/dominican_republic-latest.osm.pbf","https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf"]:
    r=subprocess.run(["curl","-4","-sSL","--max-time","800","-A","Ambar-terminal/1.0","-o","/tmp/dr.pbf",u],capture_output=True,text=True);print(u[-45:],r.returncode,r.stderr[:120])
    if r.returncode==0 and os.path.exists("/tmp/dr.pbf") and os.path.getsize("/tmp/dr.pbf")>5e6: break
OSM=collections.defaultdict(lambda:collections.defaultdict(list));ONM=collections.defaultdict(dict);C=collections.Counter()
WAT=collections.defaultdict(list);UNN=[]
OSMT={"A":collections.defaultdict(lambda:collections.defaultdict(list)),"C":collections.defaultdict(lambda:collections.defaultdict(list))}
ONMT={"A":collections.defaultdict(dict),"C":collections.defaultdict(dict)}
def tipo(n):
    x=sin(n).strip()
    if re.match(r"(avenida|ave|av|autopista|aut|autovia|carretera|carr|boulevard|bulevar|blvd|expreso|marginal|prolongacion|prol)\b",x): return "A"
    if re.match(r"(calle|callejon|paseo|camino)\b|c/",x): return "C"
    return None
def wkey(n): return re.sub(r"[^a-z0-9]+"," ",re.sub(r"\b(rio|arroyo|canal|canada|de|del|la|el|los|las)\b"," ",sin(n))).strip()
class H(osmium.SimpleHandler):
    def way(self,w):
        t=w.tags
        if "waterway" in t and t.get("name"):
            try: pw=[(nd.lon,nd.lat) for nd in w.nodes if nd.location.valid()]
            except Exception: return
            if len(pw)>=2: WAT[wkey(t.get("name"))].append(pw)
            return
        if "highway" not in t: return
        n=t.get("name") or t.get("official_name") or t.get("alt_name")
        try: pts=[(nd.lon,nd.lat) for nd in w.nodes if nd.location.valid()]
        except Exception: return
        if len(pts)<2: return
        if not n:
            if t.get("highway") in ("residential","unclassified","tertiary","secondary","primary","trunk","living_street","road"): UNN.append(pts)
            return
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
            if k:
                OSM[p][k].append(pts);ONM[p].setdefault(k,t.get("name") or n)
                tpo=tipo(t.get("name") or n)
                if tpo: OSMT[tpo][p][k].append(pts);ONMT[tpo][p].setdefault(k,t.get("name") or n)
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
    def __init__(s,p,O=None,N=None):
        s.p=p;s.O=OSM.get(p,{}) if O is None else O;s.N=ONM.get(p,{}) if N is None else N;s.keys=list(s.O.keys());s.tk={k:k.split() for k in s.keys};s.tks={k:set(v) for k,v in s.tk.items()}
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
CTT={t:{p:Ctx(p,OSMT[t].get(p,{}),ONMT[t].get(p,{})) for p in CT} for t in ("A","C")}
JUNK=re.compile(r"^(blocks?|cemento|granito|ceramica|mosaicos?|ladrillos?|hormigon|marmol|madera|concreto|granja|zinc|combustible)\b")

from shapely.geometry import LineString, MultiLineString
from shapely.ops import nearest_points
def tkey(t): return re.sub(r"[^a-z0-9]+"," ",sin(t)).strip()
def partram(t):
    s=sin(t);s=re.sub(r"\bc/\s*","calle ",s);s=re.sub(r"\s+"," ",s).strip()
    m=re.search(r"desde\s+(.*?)\s+hasta\s+(.*)$",s) or re.search(r"entre\s+(.*?)\s+y\s+(.*)$",s)
    if not m: return None,None
    lim=lambda x:re.sub(r"^(la|el|los|las)\s+","",re.sub(r"\(.*?\)"," ",x)).strip(" .,")
    return lim(m.group(1)),lim(m.group(2))
def mls(segs): return MultiLineString([LineString(x) for x in segs if len(x)>=2])
def refer(c,name,g,evita=None):
    """segmentos de la calle o del río que sirve de límite del tramo"""
    if not name: return None,None
    k=via(name)
    if k:
        q=k if k in c.O else c.flex(k,g)
        if q and q!=evita:
            X=c.enmun(q,g) or c.O[q]
            if X: return X,q
    if re.search(r"\b(rio|arroyo|canal|canada)\b",name):
        w=wkey(name)
        if w and w in WAT:
            X=[x for x in WAT[w] if g is None or g.intersects(LineString(x))]
            if X: return X,"~"+w
    return None,None
def recorta(X,py,pz):
    T=pca_t([q_ for x in X for q_ in x]);a,b=sorted([T(py),T(pz)])
    if b-a<=0.0002: return None
    X2=[[q_ for q_ in x if a-0.00012<=T(q_)<=b+0.00012] for x in X];X2=[x for x in X2 if len(x)>=2]
    return X2 or None
TREE={}
def arbol(p):
    if p not in TREE:
        G_=[];K_=[]
        for k,segs in OSM.get(p,{}).items():
            for x in segs:
                if len(x)>=2: G_.append(LineString(x));K_.append(k)
        TREE[p]=(STRtree(G_),G_,K_)
    return TREE[p]
UT=None
SECT=json.load(open("sonda/sect_pub.json"))
def clave_s(n):
    x=sin(n);x=re.sub(r"\bvalor promedio\b.*$","",x);x=re.sub(r"\s+valor$","",x);x=re.sub(r"^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+","",x);x=re.sub(r"^(de|del)\s+","",x)
    return re.sub(r"[^a-z0-9]+"," ",x).strip()
OUT={};APR={};ST=collections.Counter();LOG=[]
for p,D in NOM.items():
    R={};F={}
    def pon(k,segs):
        L=R.setdefault(k,[]);vis={json.dumps(x) for x in L}
        for x in segs:
            z=simp(x)
            if json.dumps(z) not in vis: L.append(z);vis.add(json.dumps(z))
    orden=[p]+(["Santo Domingo"] if p=="Distrito Nacional" else ["Distrito Nacional"] if p=="Santo Domingo" else [])
    for nom,mun,sec,tramo in D["V"]:
        k=via(nom);ST["V"]+=1
        if not k or not re.search(r"[a-z]{3}",sin(nom)) or JUNK.match(sin(nom)): ST["basura"]+=1;LOG.append(f"BASURA {p} | {mun} | {nom}");continue
        y,z=partram(tramo) if tramo else (None,None)
        if not y:
            pt=partes(nom)
            if pt and pt[1] and pt[2]: y,z=pt[1],pt[2]
        tk=tkey(tramo) if tramo else ""
        tc=tipo(nom);k0=k;k=(tc+":"+k0) if tc else k0
        base=None;otro=False
        # candidatos: mismo nombre (exacto, contenido o parecido), del mismo tipo de vía y de cualquier tipo
        sb=None
        ks_=clave_s(sec)
        for cn,cm,x0_,y0_,x1_,y1_ in SECT.get(p,[]):
            if cn==ks_ and (not cm or cm==mun):
                mg=max(0.0025,0.25*max(x1_-x0_,y1_-y0_));sb=(x0_-mg,y0_-mg,x1_+mg,y1_+mg);break
        Yr=Zr=None
        if y and z:
            Yr,qy_=refer(CT[p],y,munde(mun,p));Zr,qz_=refer(CT[p],z,munde(mun,p))
        A_=set(k0.split());pool=[]
        for same,CX in ([(1,CTT[tc])] if tc else [])+[(0,CT)]:
            for pi,pp in enumerate(orden):
                c=CX[pp];g=munde(mun,pp) if pi==0 else None
                qs=[]
                if k0 in c.O: qs.append((k0,2))
                if (pi==0 or len(orden)>1) and any(len(t)>=4 for t in A_):
                    for q in c.keys:
                        if q!=k0 and (A_<=c.tks[q] or c.tks[q]<=A_) and any(len(t)>=4 for t in (A_&c.tks[q])) and abs(len(c.tks[q])-len(A_))<=2: qs.append((q,1))
                    qf=c.flex(k0,g)
                    if qf and all(qf!=q for q,_ in qs): qs.append((qf,0))
                for q,ex in qs[:14]:
                    segs=(c.enmun(q,g) or (c.O[q] if len(orden)>1 else [])) if pi==0 else c.O[q]
                    if not segs: continue
                    es=0
                    if sb: es=1 if any(sb[0]<=pt_[0]<=sb[2] and sb[1]<=pt_[1]<=sb[3] for x_ in segs for pt_ in x_) else 0
                    ec=0
                    if Yr or Zr:
                        try:
                            mx_=mls(segs)
                            for R_ in (Yr,Zr):
                                if R_:
                                    a_=nearest_points(mx_,mls(R_))
                                    if a_[0].distance(a_[1])<0.0007: ec+=1
                        except Exception: pass
                    pool.append(((es,same if tc else 1,ec,ex,-abs(len(c.tks.get(q,()))-len(A_)),sum(len(x_) for x_ in segs)),c,q,g,pp,pi,same,ex))
        if pool:
            pool.sort(key=lambda r:r[0],reverse=True)
            sc,c,q,g,pp,pi,same,ex=pool[0]
            if sb and sc[0]==0 and sc[2]==0: ST["sin_evidencia_sector"]+=1;LOG.append(f"FUERASECTOR {p} | {mun} | {sec} | {nom}  ->  {c.N.get(q,q)}")
            base=(c,q,g,pp,("ok" if ex==2 else "flex") if pi==0 else "vecina");otro=bool(tc) and not same
        if not base:
            pt=partes(nom)
            if pt and pt[0] and via(pt[0]):
                kb=via(pt[0])
                for pi,pp in enumerate(orden):
                    c=CT[pp];g=munde(mun,pp) if pi==0 else None
                    qb=kb if kb in c.O else c.flex(kb,g)
                    if qb and c.enmun(qb,g): base=(c,qb,g,pp,"tramo");break
        if base:
            c,q,g,pp,how=base;ST["V_"+how+("_otro_tipo" if otro else "")]+=1
            X=(c.enmun(q,g) or c.O[q]) if pp==p else c.O[q]
            pon(k,X)
            if how!="ok" or otro:
                F[k]=c.N.get(q,q)+(" · "+pp if how=="vecina" else "")+(" · otro tipo de vía" if otro else "")
                LOG.append(f"{'OTROTIPO' if otro else how.upper()} {p} | {mun} | {nom}  ->  {c.N.get(q,q)}")
            if y and z and tk:
                XM=c.enmun(q,g) or c.O[q]
                Y,qy=refer(CT[pp],y,g,q);Z,qz=refer(CT[pp],z,g,q)
                if Y and Z and qy!=qz:
                    try:
                        mx=mls(XM);a1=nearest_points(mx,mls(Y));a2=nearest_points(mx,mls(Z))
                        if a1[0].distance(a1[1])<0.0007 and a2[0].distance(a2[1])<0.0007:
                            X2=recorta(XM,(a1[0].x,a1[0].y),(a2[0].x,a2[0].y))
                            if X2: pon(k+"|"+tk,X2);ST["tramo_recortado"]+=1
                            else: ST["tramo_sin_largo"]+=1
                        else: ST["tramo_cruce_lejos"]+=1;LOG.append(f"LEJOS {p} | {mun} | {sec} | {nom} [{tramo}]  ->  {c.N.get(q,q)}")
                    except Exception as e: ST["tramo_err"]+=1
                else: ST["tramo_sin_ref"]+=1
            continue
        # sin calle con ese nombre: se busca la calle (con otro nombre o sin nombre) que une sus dos cruces
        hecho=False
        if y and z:
            c=CT[p];g=munde(mun,p)
            Y,qy=refer(c,y,g);Z,qz=refer(c,z,g)
            if Y and Z and qy!=qz:
                try:
                    tr_,G_,K_=arbol(p);by_=mls(Y).buffer(0.00035);bz_=mls(Z).buffer(0.00035)
                    ky={K_[i] for i in tr_.query(by_) if G_[i].intersects(by_)};kz={K_[i] for i in tr_.query(bz_) if G_[i].intersects(bz_)}
                    cand=[q for q in (ky&kz) if q not in (qy,qz) and (g is None or c.enmun(q,g))]
                    A=set(k.split())
                    fuerte=[q for q in cand if any(len(t)>=4 and any(lev1(t,u) for u in q.split() if len(u)>=4) for t in A)]
                    pick=fuerte[0] if len(fuerte)==1 else (cand[0] if len(cand)==1 and not fuerte else None)
                    if pick:
                        XM=c.enmun(pick,g) or c.O[pick];mx=mls(XM);a1=nearest_points(mx,mls(Y));a2=nearest_points(mx,mls(Z))
                        X2=recorta(XM,(a1[0].x,a1[0].y),(a2[0].x,a2[0].y))
                        if X2:
                            kk=k+"|"+tk if tk else k
                            pon(kk,X2);F[kk]=ONM[p].get(pick,pick)+" · por sus cruces";ST["V_cruces"]+=1;hecho=True
                            LOG.append(f"CRUCES {p} | {mun} | {nom} [{tramo}]  ->  {ONM[p].get(pick,pick)}  (candidatas {len(cand)}, por nombre {len(fuerte)})")
                    else: ST["cruces_ambiguo" if cand else "cruces_sin_calle"]+=1
                except Exception as e: ST["cruces_err"]+=1;LOG.append("ERR "+repr(e)[:120])
            else: ST["no_sin_ref"]+=1
        if hecho: continue
        ST["V_no"]+=1;LOG.append(f"NO {p} | {mun} | {nom} [{tramo}]")
    OUT[p]=R
    if F: APR[p]=F
print(dict(ST),dict(C),"ríos",len(WAT),"sin nombre",len(UNN))
OUT["_aprox"]=APR
b=json.dumps(OUT,ensure_ascii=False,separators=(",",":"));print("geo_vias MB",len(b)/1e6)
open("sonda/geo_vias.json.gz","wb").write(gzip.compress(b.encode(),9))
open("sonda/vias_log.txt","w").write("\n".join(LOG))
