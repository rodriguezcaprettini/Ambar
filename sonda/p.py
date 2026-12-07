import sys,subprocess,os,json,gzip,io,zipfile,collections,re
subprocess.run([sys.executable,"-m","pip","install","-q","osmium","shapely","pyshp","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import requests
UA={"User-Agent":"Ambar/1.0 (https://rodriguezcaprettini.github.io/Ambar/)"}
# 1. HDX COD-AB / COD-EM
for ds in ("cod-ab-dom","cod-em-dom"):
    try:
        j=requests.get(f"https://data.humdata.org/api/3/action/package_show?id={ds}",headers=UA,timeout=60).json()["result"]
        print("##",ds,"|",j.get("license_title"),"|",j.get("dataset_source"),"|",(j.get("notes") or "")[:300].replace("\n"," "))
        for r in j["resources"]: print("   R",r.get("name"),r.get("format"),r.get("size"),r.get("url"))
        if ds=="cod-ab-dom":
            import shapefile
            for r in j["resources"]:
                if (r.get("format") or "").upper() in("SHP","ZIPPED SHAPEFILE","ZIPPED SHAPEFILES") or r["url"].lower().endswith("shp.zip"):
                    b=requests.get(r["url"],headers=UA,timeout=300).content;print("   bajado",len(b))
                    z=zipfile.ZipFile(io.BytesIO(b));N=z.namelist();print("   ",N[:40])
                    for n in N:
                        if n.lower().endswith(".shp"):
                            base=n[:-4]
                            sf=shapefile.Reader(shp=io.BytesIO(z.read(n)),dbf=io.BytesIO(z.read(base+".dbf")),shx=io.BytesIO(z.read(base+".shx")),encoding="utf-8",encodingErrors="replace")
                            F=[f[0] for f in sf.fields[1:]];print("   CAPA",n,len(sf),F[:30]);
                            for rec in list(sf.iterRecords())[:3]: print("      ",dict(zip(F,rec)))
                    break
    except Exception as e: print("HDX err",ds,repr(e))
# 2. OSM: límites administrativos nivel 9/10 y polígonos de barrios
subprocess.run(["curl","-4","-sL","-o","/tmp/dr.pbf","https://download.geofabrik.de/central-america/haiti-and-domrep-latest.osm.pbf"],check=True)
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
    L=[o for o in OUT if o[0]==k];print(k,len(L),[ (o[1],o[2],o[3],o[4]) for o in L[:12]])
open("sonda/osm_areas.json.gz","wb").write(gzip.compress(json.dumps(OUT,ensure_ascii=False,separators=(",",":")).encode(),9));print("gz",os.path.getsize("sonda/osm_areas.json.gz"))
