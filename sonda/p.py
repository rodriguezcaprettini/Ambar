import json,urllib.request,urllib.parse,re,unicodedata,subprocess,sys,io,zipfile,os,collections,time
def get(u,t=300,data=None,h=None):
    r=urllib.request.Request(u,data=data,headers=dict({"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"},**(h or {})))
    with urllib.request.urlopen(r,timeout=t) as f: return f.read()
def sa(s): return ''.join(c for c in unicodedata.normalize('NFD',str(s)) if unicodedata.category(c)!='Mn').lower()
PRE=r'^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?|calle|c/|avenida|av\.?|edificio|edif\.?|torre|condominio|plaza|parque|proyecto|reparto|villa|colegio|escuela|iglesia|club|paraje|seccion|distrito municipal|d\. ?m\.?)\s+'
def claves(n):
    s=sa(n);s=re.sub(r'\bvalor promedio\b.*$','',s);a=re.sub(r'[^a-z0-9]+',' ',re.sub(r'^(de|del)\s+','',re.sub(r'^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+','',s))).strip()
    b=re.sub(r'[^a-z0-9]+',' ',re.sub(r'^(de|del|la|el|los|las)\s+','',re.sub(PRE,'',s))).strip()
    return {a,re.sub(r'[^a-z0-9]+',' ',re.sub(PRE,'',s)).strip()}
K=set(json.load(open("sonda/keys.json")));os.makedirs("sonda/datos",exist_ok=True);H=collections.defaultdict(set)
def pon(name,lon,lat,tipo):
    if not (-72.1<lon<-68.2 and 17.4<lat<20.0): return
    for k in claves(name):
        if k in K: H[k].add((tipo,round(lon,4),round(lat,4),name[:60]))
# 1) GeoNames
try:
    z=zipfile.ZipFile(io.BytesIO(get("https://download.geonames.org/export/dump/DO.zip")));n=0
    for l in z.read("DO.txt").decode("utf-8").split("\n"):
        c=l.split("\t")
        if len(c)<8: continue
        n+=1
        for nm in {c[1],c[2],*[a for a in c[3].split(",") if a]}: pon(nm,float(c[5]),float(c[4]),"gn:"+c[6]+"."+c[7])
    print("geonames filas",n,"claves",len(H))
except Exception as e: print("geonames ERROR",repr(e)[:200])
# 2) Wikidata
try:
    q='SELECT ?l ?c WHERE {?i wdt:P17 wd:Q786; wdt:P625 ?c; rdfs:label ?l. FILTER(lang(?l)="es")}'
    j=json.loads(get("https://query.wikidata.org/sparql?format=json&query="+urllib.parse.quote(q),t=120));n0=len(H)
    for b in j["results"]["bindings"]:
        m=re.match(r"Point\(([-\d.]+) ([-\d.]+)\)",b["c"]["value"])
        if m: pon(b["l"]["value"],float(m.group(1)),float(m.group(2)),"wd")
    print("wikidata",len(j["results"]["bindings"]),"claves",len(H)-n0)
except Exception as e: print("wikidata ERROR",repr(e)[:200])
# 3) OSM completo (Geofabrik) con todos los objetos con nombre
try:
    subprocess.run([sys.executable,"-m","pip","install","-q","osmium"],check=True)
    import osmium
    open("/tmp/rd.pbf","wb").write(get("https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf",t=900));print("pbf MB",os.path.getsize("/tmp/rd.pbf")//1e6)
    TG=("place","landuse","highway","building","amenity","leisure","shop","office","boundary","tourism","natural","railway","public_transport")
    class Hd(osmium.SimpleHandler):
        def tipo(s,t): return next((a+"="+t[a] for a in TG if a in t),"otro")
        def node(s,n):
            if "name" in n.tags and n.location.valid(): 
                for kn in ("name","alt_name","old_name","short_name","loc_name"):
                    if kn in n.tags: pon(n.tags[kn],n.location.lon,n.location.lat,"osm:"+s.tipo(n.tags))
        def way(s,w):
            if "name" in w.tags:
                P=[(x.lon,x.lat) for x in w.nodes if x.location.valid()]
                if not P: return
                lon=sum(p[0] for p in P)/len(P);lat=sum(p[1] for p in P)/len(P)
                for kn in ("name","alt_name","old_name","short_name","loc_name"):
                    if kn in w.tags: pon(w.tags[kn],lon,lat,"osm:"+s.tipo(w.tags))
    Hd().apply_file("/tmp/rd.pbf",locations=True)
    print("osm ok claves",len(H))
except Exception as e: print("osm ERROR",repr(e)[:300])
json.dump({k:sorted(v) for k,v in H.items()},open("sonda/datos/hits_rd.json","w"),ensure_ascii=False,separators=(",",":"))
print("claves con candidato",len(H),"de",len(K),"registros",sum(len(v) for v in H.values()),"MB",os.path.getsize("sonda/datos/hits_rd.json")/1e6)
print(collections.Counter(t[0].split("=")[0] for v in H.values() for t in v).most_common(20))
