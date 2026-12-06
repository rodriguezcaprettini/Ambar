import urllib.request, urllib.parse, json, os, gzip, time, collections
def get(u,data=None,t=200):
    r=urllib.request.Request(u,data=data,headers={"User-Agent":"Ambar terminal (datos abiertos; github.com/rodriguezcaprettini/Ambar)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read()
os.makedirs("sonda/geo",exist_ok=True)
q='[out:json][timeout:150];area["ISO3166-1"="DO"][admin_level=2]->.a;(node["place"~"^(suburb|neighbourhood|quarter|village|hamlet|town|city)$"](area.a);way["place"~"^(suburb|neighbourhood|quarter)$"](area.a);relation["place"~"^(suburb|neighbourhood|quarter)$"](area.a););out tags center;'
ok=False
for k in range(4):
    for ep in ["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://maps.mail.ru/osm/tools/overpass/api/interpreter","https://overpass.kumi.systems/api/interpreter"]:
        try:
            b=get(ep,urllib.parse.urlencode({"data":q}).encode()); o=json.loads(b)["elements"]
            print("OSM",ep,"elementos",len(o),collections.Counter((e["type"],e["tags"].get("place")) for e in o))
            S=[[e["type"][0],e["tags"].get("name"),e["tags"].get("place"),round(e.get("lat") or e.get("center",{}).get("lat") or 0,5),round(e.get("lon") or e.get("center",{}).get("lon") or 0,5)] for e in o if e["tags"].get("name")]
            open("sonda/geo/osm_barrios.json.gz","wb").write(gzip.compress(json.dumps(S,ensure_ascii=False,separators=(",",":")).encode(),9)); print("  guardados",len(S),S[:8]); ok=True; break
        except Exception as e: print("OSM ERR",ep,str(e)[:120])
    if ok: break
    time.sleep(30)
