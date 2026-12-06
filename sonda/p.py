import json,urllib.request,urllib.parse,traceback
out=[]
def get(u,data=None,t=90,raw=False):
    r=urllib.request.Request(u,data=data,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f:
        b=f.read();return (f.status,f.headers.get("Content-Type"),len(b)) if raw else b.decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
for z,y,x in [(8,45,157),(12,731,2516),(13,1463,5033),(14,2927,10067)]:
    T(f"eox wgs84 z{z}",lambda:get(f"https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2016/default/WGS84/{z}/{y}/{x}.jpg",raw=True))
T("eox caps",lambda:[l for l in get("https://tiles.maps.eox.at/wmts/1.0.0/WMTSCapabilities.xml").split("<Layer>") if "s2cloudless-2016<" in l][0][:1500])
def ckan(q):
    j=json.loads(get("https://datos.gob.do/api/3/action/package_search?rows=30&q="+urllib.parse.quote(q)))
    return "\n".join(f"{p['name']} | {p['title']} | {p.get('organization',{}).get('name') if p.get('organization') else ''} | "+",".join(sorted(set((r.get('format') or '') for r in p['resources']))) for p in j['result']['results'])
for q in ["barrios","shapefile","division territorial","cartografia","parajes","limites"]: T("ckan "+q,lambda q=q:ckan(q))
def hdx():
    j=json.loads(get("https://data.humdata.org/api/3/action/package_show?id=cod-ab-dom"))
    return "\n".join(f"{r['name']} | {r.get('format')} | {r.get('size')} | {r['url']} | {(r.get('description') or '')[:150]}" for r in j['result']['resources'])+"\n"+str(j['result'].get('license_title'))+" | "+str(j['result'].get('dataset_source'))
T("hdx",hdx)
def ov(q):
    return get("https://overpass-api.de/api/interpreter",data=("data="+urllib.parse.quote(q)).encode(),t=170)[:1200]
A='area["ISO3166-1"="DO"][admin_level=2]->.a;'
T("osm admin9-10",lambda:ov('[out:json][timeout:150];'+A+'(relation(area.a)[boundary=administrative][admin_level~"^(8|9|10)$"];);out tags 400;') and None)
def cnt():
    j=json.loads(get("https://overpass-api.de/api/interpreter",data=("data="+urllib.parse.quote('[out:json][timeout:150];'+A+'(relation(area.a)[boundary=administrative][admin_level~"^(7|8|9|10)$"];way(area.a)[place~"^(suburb|neighbourhood|quarter)$"];relation(area.a)[place~"^(suburb|neighbourhood|quarter)$"];);out tags;')).encode(),t=170))
    import collections
    c=collections.Counter((e['type'],e['tags'].get('admin_level') or e['tags'].get('place')) for e in j['elements'])
    ex=[e['tags'].get('name') for e in j['elements'] if e['tags'].get('admin_level')=='10'][:40]
    return str(c)+"\n"+str(ex)
T("osm conteo",cnt)
open("sonda/probe.txt","w").write("\n".join(out))
