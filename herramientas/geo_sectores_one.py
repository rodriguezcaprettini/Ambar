"""
Polígonos de sectores para el mapa de Valor del suelo, fuera del Distrito Nacional.

Catastro solo publica polígonos de sectores del Distrito Nacional (capa «Sectores DN»). Para el resto del país se
usan los barrios y parajes de la División Político Administrativa 2022 de la ONE (capa pública en ArcGIS Online,
12,585 polígonos) y se empareja cada sector de Catastro, por nombre, con el barrio o paraje del mismo municipio.
Si no hay uno en el municipio pero el nombre es único en la provincia (en la ONE y en Catastro), también se acepta
y se marca con q=1. No son límites trazados por Catastro. También añade los barrios del ROE de la provincia
Santo Domingo que no son sector de Catastro, para pintar su precio de oferta.

Uso (desde la raíz del repo, con data/out/catastro.json ya generado):  python herramientas/geo_sectores_one.py
Reescribe geo_sectores.json conservando el Distrito Nacional y las ubicaciones aproximadas.
"""
import json,gzip,re,unicodedata,collections,os,time,requests
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","")
CAPA="https://services1.arcgis.com/C4QnL6lJusCeBpYO/arcgis/rest/services/División_Político_Administrativa_2022_(pública)/FeatureServer/7/query"
def bajar():
    OUT=[];off=0
    while True:
        j=requests.get(CAPA,params={"f":"json","where":"1=1","outFields":"BP_COD,BP_NOM,BP_TIPO22,SEC_NOM,DM_NOM,MUN_NOM,PROV_NOM","outSR":4326,"geometryPrecision":5,
            "maxAllowableOffset":0.00015,"resultOffset":off,"resultRecordCount":500,"orderByFields":"OBJECTID_1"},headers={"User-Agent":"Ambar/1.0"},timeout=180).json()
        F=j.get("features") or []
        if not F: break
        for ft in F:
            a=ft["attributes"];OUT.append([a["BP_COD"],(a["BP_NOM"] or "").strip(),a["BP_TIPO22"],(a["SEC_NOM"] or "").strip(),(a["DM_NOM"] or "").strip(),(a["MUN_NOM"] or "").strip(),(a["PROV_NOM"] or "").strip(),(ft.get("geometry") or {}).get("rings") or []])
        off+=len(F);time.sleep(.3)
    return OUT
# copia local de la capa (herramientas/datos/one_bp.json.gz): si existe se usa; si no, se baja y se guarda
LOCAL=R+"herramientas/datos/one_bp.json.gz"
if os.path.exists(LOCAL): BP=json.load(gzip.open(LOCAL,"rt"))
else:
    BP=bajar();os.makedirs(os.path.dirname(LOCAL),exist_ok=True);gzip.open(LOCAL,"wt",encoding="utf-8").write(json.dumps(BP,ensure_ascii=False))
print("barrios y parajes ONE:",len(BP))
# municipios (geo_rd.json, de la propia ONE) para comprobar que el polígono cae en el municipio que dice Catastro
from shapely.geometry import Polygon
from shapely.ops import unary_union
RDM=json.load(open(R+'geo_rd.json'))["mun"]
def _pol(rs):
    ps=[Polygon(r) for r in rs if len(r)>=4];ps=[q if q.is_valid else q.buffer(0) for q in ps]
    return unary_union(ps) if ps else None
def _tk(n): return [w for w in re.sub(r"[^a-z0-9]+"," ",sin(n)).split() if len(w)>2 and w not in("del","las","los","de","la","el")]
MUNG={}
def mun_geo(mun,p):
    k=(p,mun)
    if k not in MUNG:
        A=_tk(mun);c=[o for o in RDM if o["p"]==p and A and (lambda B:B and (all(w in B for w in A) or all(w in A for w in B)))(_tk(o["n"]+" "+o.get("a","")))]
        c.sort(key=lambda o:(o.get("dm",0),abs(len(_tk(o["n"]))-len(A))))
        MUNG[k]=_pol(c[0]["r"]) if c else None
    return MUNG[k]
M=json.load(open(R+'data/out/catastro.json'))
GS=json.load(open(R+'geo_sectores.json'))
PR=json.load(open(R+'scripts/datos/roe_precios.json'))
def sin(s): return unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
def cl(n):
    s=sin(n);s=re.sub(r"\bvalor promedio\b.*$","",s)
    s=re.sub(r"^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+","",s);s=re.sub(r"^(de|del)\s+","",s)
    return re.sub(r"[^a-z0-9]+"," ",s).strip()
STOP={"de","del","la","las","los","el","dm","d","m","municipio","zu","zona","urbana"}
def toks(s): return {t for t in cl(s).split() if t not in STOP}
def munok(a,b):
    A,B=toks(a),toks(b)
    return bool(A) and bool(B) and (A<=B or B<=A)
dic,docs=M['dic'],M['docs']
S=collections.defaultdict(dict)
for r in M['filas']:
    d,mun,cat,nom=r[0],dic[r[1]],r[5],r[6]
    if r[9] or cat!='S' or not nom: continue
    p=docs[d].get('prov')
    if p and p!="Distrito Nacional": S[p].setdefault((cl(nom),mun),nom)
PA={"Baoruco":"Bahoruco","Sanchez Ramírez":"Sánchez Ramírez"}
byP=collections.defaultdict(list)
for o in BP: byP[PA.get(o[6],o[6])].append(o)
OUT={};st=collections.Counter();det={}
for p in sorted(S):
    L=byP.get(p,[]);K=collections.defaultdict(list)
    for o in L:
        ks={cl(o[1])}|{cl(x) for x in re.split(r"\s+o\s+",o[1])}
        for k in ks:
            if k: K[k].append(o)
    nomcnt=collections.Counter(k for k,_ in S[p])
    P=[];us=set();a=b=0
    for (k,mun),nom in sorted(S[p].items()):
        c=K.get(k) or []
        if not c: continue
        m=[o for o in c if munok(mun,o[5]) or munok(mun,o[4])]
        q=0
        if not m:
            # nombre único en la provincia: solo vale si el barrio queda dentro del municipio de Catastro o a menos de 2 km
            if len(c)==1 and nomcnt[k]==1:
                mg=mun_geo(mun,p);g=_pol(c[0][7])
                if mg is not None and g is not None and mg.distance(g)*111>2: st["unico_fuera_de_su_municipio"]+=1;continue
                m=c;q=1
            else: continue
        # varios barrios ONE con ese nombre en el municipio: el urbano y más grande en vértices
        m.sort(key=lambda o:(o[2]!=1,-sum(len(r) for r in o[7])))
        o=m[0]
        if not o[7]: continue
        e={"n":nom,"m":mun,"r":o[7],"one":o[1],"bp":o[0],"lim":[]}
        if q: e["q"]=1;b+=1
        else: a+=1
        P.append(e)
    # barrios del ROE de la provincia Santo Domingo que no son sector de Catastro
    if p=="Santo Domingo":
        dn=set(PR["distrito_nacional"]);ya={cl(e["n"]) for e in P}
        for bn in sorted({x for e in PR["ediciones"].values() for x in e["bar"]["v"]}-dn):
            k=cl(re.sub(r"\s*\(.*$","",bn))
            if k in ya: continue
            c=K.get(k) or K.get("los "+k) or []
            if len(c)>=1:
                c.sort(key=lambda o:(o[2]!=1,-sum(len(r) for r in o[7])));o=c[0]
                P.append({"n":bn,"m":o[5],"r":o[7],"one":o[1],"bp":o[0],"lim":[],"roe":1});st["roe_extra"]+=1
            else: st["roe_sin_poligono"]+=1;print("  ROE sin polígono ONE:",bn)
    OUT[p]=P;det[p]=(len({k for k,_ in S[p]}),a,b)
    st["sect"]+=len(S[p]);st["mun"]+=a;st["prov"]+=b
for p,(n,a,b) in det.items(): print(p.ljust(24),"sectores Catastro",str(n).rjust(4),"| con polígono ONE mismo municipio",str(a).rjust(4),"| nombre único en la provincia",str(b).rjust(3),"|",f"{(a+b)/max(n,1):.0%}")
print(dict(st))
GS["prov"]={"Distrito Nacional":GS["prov"]["Distrito Nacional"],**OUT}
GS["fuentes"]={"Distrito Nacional":"Dirección General del Catastro Nacional · División de Cartografía, capa pública «Sectores DN»","otras":"Oficina Nacional de Estadística (ONE) · División Político Administrativa 2022, barrios y parajes (capa pública en ArcGIS Online). Cada sector de Catastro se empareja por nombre con el barrio o paraje de la ONE del mismo municipio; no son límites trazados por Catastro."}
s=json.dumps(GS,ensure_ascii=False,separators=(",",":"))
open(R+'geo_sectores.json','w',encoding='utf-8').write(s)
print("geo_sectores.json",len(s)//1024,"KB","gz",len(gzip.compress(s.encode(),9))//1024,"KB","polígonos nuevos",sum(len(v) for v in OUT.values()),"vértices",sum(len(r) for v in OUT.values() for e in v for r in e["r"]))
