import json,gzip,re,unicodedata,collections
R='/home/claude/ambar-repo/'
BP=json.load(gzip.open(R+'herramientas/datos/one_bp.json.gz'));GS=json.load(open(R+'geo_sectores.json'));M=json.load(open(R+'data/out/catastro.json'))
def sin(s): return unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
def cl(n):
    s=sin(n);s=re.sub(r"\(.*?\)"," ",s)
    s=re.sub(r"^\s*(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?|paraje|seccion|batey)\s+","",s);s=re.sub(r"^(de|del)\s+","",s)
    return re.sub(r"[^a-z0-9]+"," ",s).strip()
STOP={"de","del","la","las","los","el","dm","d","m","municipio","zu","zona","urbana"}
def toks(s): return {t for t in re.sub(r"[^a-z0-9]+"," ",sin(s)).split() if t not in STOP}
def munok(a,b):
    A,B=toks(a),toks(b);return bool(A) and bool(B) and (A<=B or B<=A)
dic,docs=M['dic'],M['docs']
PA={"Baoruco":"Bahoruco","Sanchez Ramírez":"Sánchez Ramírez"}
byP=collections.defaultdict(list)
for o in BP: byP[PA.get(o[6],o[6])].append(o)
usados={e.get("bp") for L in GS["prov"].values() for e in L if e.get("bp") and not e.get("e")}
rows=collections.defaultdict(dict)
for r in M['filas']:
    if r[9] or r[5] not in("SS","P") or not r[6]: continue
    p=docs[r[0]].get('prov')
    if p: rows[p].setdefault((r[6],dic[r[1]],dic[r[4]]),r[5])
OUT={};st=collections.Counter()
def simp(rs,tol=0.0003):
    from shapely.geometry import Polygon
    out=[]
    for r in rs:
        if len(r)<4: continue
        g=Polygon(r).simplify(tol)
        if g.is_empty or g.geom_type!="Polygon": continue
        out.append([[round(x,4),round(y,4)] for x,y in g.exterior.coords])
    return out
for p,D in rows.items():
    L=byP.get(p,[]);K=collections.defaultdict(list)
    for o in L:
        for k in {cl(o[1])}|{cl(x) for x in re.split(r"\s+o\s+",o[1])}:
            if k: K[k].append(o)
    P=[]
    for (nom,mun,sec),cat in D.items():
        st[cat]+=1;k=cl(nom)
        if len(k)<3: continue
        c=[o for o in K.get(k,[]) if (munok(mun,o[5]) or munok(mun,o[4])) and o[7]]
        if not c: continue
        if cat=="SS":
            c=[o for o in c if o[0] not in usados]   # un subsector no toma el barrio que ya delimita a un sector
            if not c: continue
        c.sort(key=lambda o:((o[2]==1)!=(cat=="SS"),-sum(len(r) for r in o[7])))
        rr=simp(c[0][7],0.0003 if c[0][2]!=1 else 0.00008)
        if not rr: continue
        P.append({"n":nom,"m":mun,"s":sec,"r":rr,"one":c[0][1]});st[cat+"_ok"]+=1
    if P: OUT[p]=P
GS["par"]=OUT
GS["fuentes"]["par"]="Subsectores y parajes con un barrio o paraje de la ONE (DPA 2022) del mismo nombre en el mismo municipio."
s=json.dumps(GS,ensure_ascii=False,separators=(",",":"));open(R+'geo_sectores.json','w',encoding='utf-8').write(s)
print(dict(st),"polígonos",sum(len(v) for v in OUT.values()),"vértices",sum(len(r) for v in OUT.values() for e in v for r in e["r"]),"archivo KB",len(s)//1024,"gz",len(gzip.compress(s.encode(),9))//1024)
