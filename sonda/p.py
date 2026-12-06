import json,urllib.request,urllib.parse,re,collections
out=[]
def get(u,t=120):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read().decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
B="https://services5.arcgis.com/cwtlXn8AR4ZMjbwh/arcgis/rest/services/"
def lista():
    j=json.loads(get(B+"?f=json"));return [s["name"]+":"+s["type"] for s in j.get("services",[])]
T("servicios",lista)
def svc(name):
    u=B+name+"/FeatureServer";j=json.loads(get(u+"?f=json"));r=[str({k:j.get(k) for k in ["serviceDescription","copyrightText"]})[:300]]
    for l in j.get("layers",[]):
        lu=f"{u}/{l['id']}";m=json.loads(get(lu+"?f=json"));c=json.loads(get(lu+"/query?where=1%3D1&returnCountOnly=true&f=json")).get("count")
        r.append(f"L{l['id']} {m.get('name')} {m.get('geometryType')} n={c} max={m.get('maxRecordCount')} campos={[f['name'] for f in m.get('fields',[])]}")
        if m.get("geometryType")!="esriGeometryPolygon" or not c or c>6000: continue
        F=[];off=0
        while off<c:
            q=json.loads(get(lu+f"/query?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson&resultOffset={off}&resultRecordCount=1000",t=180));g=q.get("features",[])
            if not g: break
            F+=g;off+=len(g)
        fn=re.sub(r"\W+","_",name)+f"_{l['id']}.geojson";json.dump({"type":"FeatureCollection","features":F},open("sonda/datos/"+fn,"w"),ensure_ascii=False,separators=(",",":"))
        r.append(f"  -> {fn} {len(F)} ej={[ {k:v for k,v in f['properties'].items() if v not in (None,'',' ')} for f in F[:2]]}"[:900])
        for k in F[0]["properties"] if F else []:
            vs=[f["properties"][k] for f in F if isinstance(f["properties"][k],str)]
            if vs and len(set(vs))<60 and len(set(vs))>1: r.append(f"  {k}: {collections.Counter(vs).most_common(40)}"[:700])
    return "\n".join(r)
import os;os.makedirs("sonda/datos",exist_ok=True)
for n in ["Sectores_Distrito_Nacional","LIMITES_SECTORES_DN_ACTUALIZADO","sectores","valor_catastral_del_pais","Municipio","SECTOR_LOS_MINA_SUR","ALMA_ROSA","Polino_Ozama"]: T(n,lambda n=n:svc(n))
T("hub",lambda:re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",get("https://geoportaldgcn-divicarto.hub.arcgis.com")))[:800])
open("sonda/probe.txt","w").write("\n".join(out))
