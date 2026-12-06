import json,urllib.request,urllib.parse,re,collections,os
out=[];os.makedirs("sonda/datos",exist_ok=True)
def get(u,t=120):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read().decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
B="https://services5.arcgis.com/cwtlXn8AR4ZMjbwh/arcgis/rest/services/"
def capa(lu,fn):
    m=json.loads(get(lu+"?f=json"))
    if "error" in m: return "err "+str(m["error"])[:200]
    c=json.loads(get(lu+"/query?where=1%3D1&returnCountOnly=true&f=json")).get("count")
    r=[f"{m.get('name')} {m.get('geometryType')} n={c} campos={[f['name'] for f in m.get('fields',[])]}"]
    if m.get("geometryType")!="esriGeometryPolygon" or not c or c>8000: return r[0]
    F=[];off=0
    while off<c:
        q=json.loads(get(lu+f"/query?where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson&resultOffset={off}&resultRecordCount=500",t=180));g=q.get("features",[])
        if not g: r.append("sin mas "+str(q)[:200]);break
        F+=g;off+=len(g)
    json.dump({"type":"FeatureCollection","features":F},open("sonda/datos/"+fn,"w"),ensure_ascii=False,separators=(",",":"))
    r.append(f"-> {fn} {len(F)} ej={[ {k:v for k,v in f['properties'].items() if v not in (None,'',' ')} for f in F[:2]]}"[:900])
    for k in (F[0]["properties"] if F else []):
        vs=[f["properties"][k] for f in F if isinstance(f["properties"][k],str)]
        if len(set(vs))>1: r.append(f"  {k} ({len(set(vs))}): {sorted(set(vs))[:45]}"[:800])
    return "\n".join(r)
T("raiz",lambda:get(B+"sectores/FeatureServer?f=json")[:700])
for n in ["Sectores_Distrito_Nacional","LIMITES_SECTORES_DN_ACTUALIZADO","sectores","valor_catastral_del_pais","VALOR_ESTIMADO_CATASTRAL_POR_SECTORES","SECTORES_AZUA","SECTOR_LOS_MINA_SUR","ALMA_ROSA","municipio_RD","ACTUALIZACION_VISOR_2022","URBA_MAXIMO"]:
    for i in range(0,4): T(f"{n}/{i}",lambda n=n,i=i:capa(B+n+f"/FeatureServer/{i}",f"{n}_{i}.geojson"))
T("gmt",lambda:capa("https://services.arcgis.com/JVkbD2To0Sha6Lzq/arcgis/rest/services/Sectores_DN/FeatureServer/2","gmt_sectores_dn.geojson"))
open("sonda/probe.txt","w").write("\n".join(o for o in out if "err {'code': 400" not in o and "Invalid URL" not in o))
