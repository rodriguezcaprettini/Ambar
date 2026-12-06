import urllib.request, urllib.parse, json, os, gzip, time, collections
D=os.path.dirname(os.path.abspath(__file__))
EP=["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
def over(q):
    err=""
    for k in range(3):
        for ep in EP:
            try:
                r=urllib.request.Request(ep,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":"Ambar terminal (github.com/rodriguezcaprettini/Ambar)"})
                with urllib.request.urlopen(r,timeout=200) as f: return json.loads(f.read())["elements"]
            except Exception as e: err=str(e)[:80]
        time.sleep(15)
    raise RuntimeError(err)
S=[]
for nom,q in [("landuse",'[out:json][timeout:170];area["ISO3166-1"="DO"][admin_level=2]->.a;(way["landuse"="residential"]["name"](area.a);relation["landuse"="residential"]["name"](area.a);way["place"]["name"](area.a);relation["place"]["name"](area.a);node["place"~"^(locality|isolated_dwelling|borough|city_block)$"]["name"](area.a););out tags center;'),
              ("otros",'[out:json][timeout:170];area["ISO3166-1"="DO"][admin_level=2]->.a;(relation["boundary"="administrative"]["admin_level"~"^(8|9|10)$"]["name"](area.a);way["residential"]["name"](area.a);node["residential"]["name"](area.a););out tags center;')]:
    try:
        E=over(q); print(nom,len(E),collections.Counter((e["type"],e["tags"].get("landuse") or e["tags"].get("place") or e["tags"].get("boundary") or "res") for e in E).most_common(8))
        for e in E:
            la=e.get("lat") or e.get("center",{}).get("lat"); lo=e.get("lon") or e.get("center",{}).get("lon")
            if la and e["tags"].get("name"): S.append([e["tags"]["name"],round(lo,4),round(la,4)])
    except Exception as e: print(nom,"ERR",e)
os.makedirs(D+"/geo",exist_ok=True); open(D+"/geo/osm_extra.json.gz","wb").write(gzip.compress(json.dumps(S,ensure_ascii=False,separators=(",",":")).encode(),9)); print("guardados",len(S))
