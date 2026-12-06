import json,urllib.request,urllib.parse,re
out=[]
def get(u,t=90):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read().decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
def hdx(q):
    j=json.loads(get("https://data.humdata.org/api/3/action/package_search?rows=15&q="+urllib.parse.quote(q)))
    return "\n".join(f"{p['name']} | {p['title']} | {p.get('dataset_source')} | {p.get('license_title')} | "+",".join(sorted(set((r.get('format') or '') for r in p['resources']))) for p in j['result']['results'])
for q in ["dominican republic barrios","barrios parajes","santo domingo neighbourhoods boundaries"]: T("hdx "+q,lambda q=q:hdx(q))
def agol(q):
    j=json.loads(get("https://www.arcgis.com/sharing/rest/search?f=json&num=25&q="+urllib.parse.quote(q)))
    return "\n".join(f"{r['title']} | {r['type']} | {r['owner']} | {r.get('access')} | {r.get('licenseInfo') and re.sub('<.*?>','',r['licenseInfo'])[:80]} | {r.get('url')}" for r in j['results'])
for q in ['barrios parajes republica dominicana type:"Feature Service"','barrios "santo domingo" type:"Feature Service"','sectores "distrito nacional" type:"Feature Service"','barrios ONE dominicana 2010 type:"Feature Service"','barrios santiago caballeros type:"Feature Service"']: T("agol "+q,lambda q=q:agol(q))
def caps(u):
    x=get(u);n=re.findall(r"<(?:wfs:)?Name>(.*?)</(?:wfs:)?Name>",x);return str(len(n))+" "+str([a for a in n if re.search("barr|paraj|secc|sector|urb",a.lower())][:60])
for u in ["https://geoportal.iderd.gob.do/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities","https://geoservicios.iderd.gob.do/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities","https://geoportal.one.gob.do/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities","https://geo.one.gob.do/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities","https://www.ign.gob.do/geoserver/ows?service=WFS&version=1.1.0&request=GetCapabilities"]: T(u[:50],lambda u=u:caps(u))
open("sonda/probe.txt","w").write("\n".join(out))
