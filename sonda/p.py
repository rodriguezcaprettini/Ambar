import urllib.request, urllib.parse, json, os, gzip
def get(u,data=None,t=180):
    r=urllib.request.Request(u,data=data,headers={"User-Agent":"Ambar terminal (datos abiertos; contacto en github.com/rodriguezcaprettini/Ambar)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read()
os.makedirs("sonda/geo",exist_ok=True)
try:
    A=json.loads(get("https://www.geoboundaries.org/api/current/gbOpen/DOM/ALL/"))
    for a in A:
        print("GB",a.get("boundaryType"),a.get("admUnitCount"),a.get("boundaryYearRepresented"),a.get("boundaryLicense"),"|",a.get("boundarySource"),"|",a.get("simplifiedGeometryGeoJSON"))
        try:
            b=get(a["simplifiedGeometryGeoJSON"]); g=json.loads(b); F=g["features"]
            print("   bytes",len(b),"features",len(F),"props",list(F[0]["properties"].keys()),"nombres",[f["properties"].get("shapeName") for f in F[:12]])
            open(f"sonda/geo/{a['boundaryType']}.geojson.gz","wb").write(gzip.compress(b,9))
        except Exception as e: print("   ERR",e)
except Exception as e: print("GB ERR",e)
# OSM: barrios/sectores como puntos o polígonos
q='[out:json][timeout:120];area["ISO3166-1"="DO"][admin_level=2]->.a;(node["place"~"suburb|neighbourhood|quarter"](area.a);way["place"~"suburb|neighbourhood|quarter"](area.a);relation["place"~"suburb|neighbourhood|quarter"](area.a);relation["boundary"="administrative"]["admin_level"~"9|10"](area.a););out tags center 20000;'
for ep in ["https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter"]:
    try:
        b=get(ep,urllib.parse.urlencode({"data":q}).encode(),240); o=json.loads(b)["elements"]
        import collections
        print("OSM elementos",len(o),collections.Counter((e["type"],e["tags"].get("place") or "adm"+e["tags"].get("admin_level","")) for e in o))
        print("  ejemplos",[(e["tags"].get("name"),e.get("lat") or e.get("center",{}).get("lat")) for e in o[:15]])
        S=[[e["type"][0],e["tags"].get("name"),e["tags"].get("place") or "adm"+e["tags"].get("admin_level",""),round(e.get("lat") or e.get("center",{}).get("lat") or 0,5),round(e.get("lon") or e.get("center",{}).get("lon") or 0,5)] for e in o if e["tags"].get("name")]
        open("sonda/geo/osm_barrios.json.gz","wb").write(gzip.compress(json.dumps(S,ensure_ascii=False,separators=(",",":")).encode(),9)); print("  guardados",len(S)); break
    except Exception as e: print("OSM ERR",ep,e)
