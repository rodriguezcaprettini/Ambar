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
# 3) OSM completo (Geofabrik) con todos los objetos con nombre
try:
    subprocess.run([sys.executable,"-m","pip","install","-q","osmium"],check=True)
    import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
    import osmium
    for u in ["https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf","https://download.openstreetmap.fr/extracts/central-america/dominican_republic-latest.osm.pbf"]:
        r=subprocess.run(["curl","-4","-sSL","--max-time","800","-A","Ambar-terminal/1.0","-o","/tmp/rd.pbf",u],capture_output=True,text=True);print(u[-50:],r.returncode,r.stderr[:150],os.path.getsize("/tmp/rd.pbf") if os.path.exists("/tmp/rd.pbf") else 0)
        if r.returncode==0 and os.path.getsize("/tmp/rd.pbf")>5e6: break
    print("pbf MB",os.path.getsize("/tmp/rd.pbf")//1e6)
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
json.dump({k:sorted(v) for k,v in H.items()},open("sonda/datos/hits_osm.json","w"),ensure_ascii=False,separators=(",",":"))
print("claves con candidato",len(H),"de",len(K),"registros",sum(len(v) for v in H.values()),"MB",os.path.getsize("sonda/datos/hits_osm.json")/1e6)
print(collections.Counter(t[0].split("=")[0] for v in H.values() for t in v).most_common(20))
