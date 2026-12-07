import sys,subprocess,os,json,gzip,io,zipfile,collections,re
subprocess.run([sys.executable,"-m","pip","install","-q","osmium","shapely","pyshp","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import requests
UA={"User-Agent":"Ambar/1.0 (https://rodriguezcaprettini.github.io/Ambar/)"}
# 1. ArcGIS: servicios de las organizaciones de Catastro y búsqueda pública
def gj(u,**p):
    p["f"]="json"
    try: return requests.get(u,params=p,headers=UA,timeout=60).json()
    except Exception as e: return {"err":repr(e)}
for org in("JVkbD2To0Sha6Lzq","cwtlXn8AR4ZMjbwh"):
    for host in("services","services5"):
        j=gj(f"https://{host}.arcgis.com/{org}/arcgis/rest/services")
        if j.get("services"):
            print("## ORG",org,host,len(j["services"]))
            for sv in j["services"]: print("   ",sv["name"],sv["type"])
            break
vis=set()
for q in("barrios Republica Dominicana","barrios parajes ONE","sectores Santiago de los Caballeros","barrios Santo Domingo Este","sectores Santo Domingo","barrios_parajes","division territorial barrios dominicana","sub barrios Republica Dominicana","sectores catastro dominicana","barrios La Romana","barrios San Pedro de Macoris","barrios Puerto Plata","urbanizaciones Santo Domingo","unidades barriales","BP_ONE","barrios 2010 censo dominicana"):
    j=gj("https://www.arcgis.com/sharing/rest/search",q=q+' type:"Feature Service"',num=40,bbox="-72.1,17.4,-68.2,20.0")
    for it in j.get("results",[]):
        if it["id"] in vis: continue
        vis.add(it["id"])
        t=(it.get("title") or "")+" "+" ".join(it.get("tags") or [])
        if not re.search(r"barri|sector|paraje|urbaniz|ensanche|division|territor|catastr",t,re.I): continue
        ex=it.get("extent") or []
        print("IT",it["id"],"|",it.get("title"),"|",it.get("owner"),"|",it.get("access"),"|",it.get("licenseInfo") and re.sub("<[^>]+>","",it["licenseInfo"])[:80],"|",it.get("url"),"|",ex)
        u=it.get("url")
        if not u: continue
        m=gj(u)
        for ly in (m.get("layers") or [])[:8]:
            c=gj(f"{u}/{ly['id']}/query",where="1=1",returnCountOnly="true")
            d=gj(f"{u}/{ly['id']}")
            print("     capa",ly["id"],ly.get("name"),d.get("geometryType"),"n=",c.get("count"),"campos:",[f["name"] for f in (d.get("fields") or [])][:14])
# 2. OSM: límites administrativos nivel 9/10 y polígonos de barrios
for u in ["https://download.openstreetmap.fr/extracts/central-america/dominican_republic-latest.osm.pbf","https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf"]:
    r=subprocess.run(["curl","-4","-sSL","--max-time","800","-A","Ambar-terminal/1.0","-o","/tmp/dr.pbf",u],capture_output=True,text=True);print(u[-50:],r.returncode,r.stderr[:150])
    if r.returncode==0 and os.path.exists("/tmp/dr.pbf") and os.path.getsize("/tmp/dr.pbf")>5e6: break
print("pbf",os.path.getsize("/tmp/dr.pbf"))
import osmium, shapely.wkb as W
from shapely.geometry import mapping
fab=osmium.geom.WKBFactory()
C=collections.Counter();OUT=[]
class H(osmium.SimpleHandler):
    def area(self,a):
        t=a.tags;n=t.get("name")
        if not n: return
        k=None
        if t.get("boundary")=="administrative" and t.get("admin_level") in("8","9","10","11"): k="adm"+t.get("admin_level")
        elif t.get("place") in("neighbourhood","suburb","quarter","city_block"): k="place_"+t.get("place")
        elif t.get("landuse")=="residential": k="residential"
        elif t.get("boundary") in("neighbourhood","census","political"): k="b_"+t.get("boundary")
        if not k: return
        try: g=W.loads(fab.create_multipolygon(a),hex=True)
        except Exception: C[k+"_err"]+=1;return
        c=g.representative_point()
        if not(17.4<c.y<20.0 and -72.1<c.x<-68.2): return
        if c.x<-71.6 and c.y>18.0 and c.y<19.75 and c.x< -71.62: pass
        C[k]+=1
        s=g.simplify(0.00012)
        P=[]
        for pol in (s.geoms if s.geom_type=="MultiPolygon" else [s]):
            P.append([[round(x,5),round(y,5)] for x,y in pol.exterior.coords])
        OUT.append([k,n,round(c.x,5),round(c.y,5),round(g.area*1.23e4,3),P,t.get("is_in") or "",t.get("ref") or t.get("ref:ONE") or ""])
h=H();h.apply_file("/tmp/dr.pbf",locations=True,idx="flex_mem")
print("OSM",dict(C))
for k in sorted(set(o[0] for o in OUT)):
    L=[o for o in OUT if o[0]==k];print(k,len(L),[ (o[1],o[2],o[3]) for o in L[:8]])
open("sonda/osm_areas.json.gz","wb").write(gzip.compress(json.dumps(OUT,ensure_ascii=False,separators=(",",":")).encode(),9));print("gz",os.path.getsize("sonda/osm_areas.json.gz"))
