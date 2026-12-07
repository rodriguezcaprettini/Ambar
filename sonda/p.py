import sys,json,re,requests,collections
UA={"User-Agent":"Ambar/1.0 (https://rodriguezcaprettini.github.io/Ambar/)"}
def gj(u,**p):
    p["f"]="json"
    try: return requests.get(u,params=p,headers=UA,timeout=90).json()
    except Exception as e: return {"err":repr(e)}
B="https://services5.arcgis.com/cwtlXn8AR4ZMjbwh/arcgis/rest/services/"
for sv in("sectores","SECTORES_AZUA","ALMA_ROSA","valor_catastral_del_pais","VALOR_ESTIMADO_CATASTRAL_POR_SECTORES","LIMITES_SECTORES_DN_ACTUALIZADO","Sectores_Distrito_Nacional","municipio_RD","Municipio","SECTOR_LOS_MINA_SUR","URBA_MAXIMO","ACTUALIZACION_VISOR_2022","MAPAS_DE_VALORACION_GASCUE","New_File_Geodatabase","OMIRD_gdb","SHAPE_HIGUEY","edificaciones_prov","Predios_prov"):
    u=B+sv+"/FeatureServer";m=gj(u)
    print("##",sv,"|",(m.get("serviceDescription") or "")[:100],"|",m.get("copyrightText"),"|",m.get("error"))
    for ly in (m.get("layers") or [])[:12]:
        d=gj(f"{u}/{ly['id']}");c=gj(f"{u}/{ly['id']}/query",where="1=1",returnCountOnly="true")
        F=[f["name"] for f in (d.get("fields") or [])]
        print("   capa",ly["id"],ly.get("name"),d.get("geometryType"),"n=",c.get("count"),"ext",d.get("extent",{}).get("spatialReference"),F[:22])
        if d.get("geometryType")=="esriGeometryPolygon" and (c.get("count") or 0)<=3000:
            q=gj(f"{u}/{ly['id']}/query",where="1=1",outFields="*",returnGeometry="false",resultRecordCount=4)
            for ft in (q.get("features") or [])[:4]: print("      ",json.dumps(ft["attributes"],ensure_ascii=False)[:420])
            if any(re.search("sector|nombre|topon|valor",f,re.I) for f in F):
                q=gj(f"{u}/{ly['id']}/query",where="1=1",outFields=",".join(f for f in F if re.search("sector|nombre|topon|valor|prov|mun|name",f,re.I))[:400],returnGeometry="false",resultRecordCount=2000)
                R=[ft["attributes"] for ft in (q.get("features") or [])]
                print("      TODOS",len(R),json.dumps(R[:60],ensure_ascii=False)[:1800])
# ONE barrios y parajes 2022
u="https://services1.arcgis.com/C4QnL6lJusCeBpYO/arcgis/rest/services/División_Político_Administrativa_2022_(pública)/FeatureServer"
m=gj(u);print("## ONE BP22 |",(m.get("serviceDescription") or "")[:300],"|",m.get("copyrightText"),"| maxRecordCount",m.get("maxRecordCount"))
it=gj("https://www.arcgis.com/sharing/rest/content/items/fea52441831847f0a6471a98e9c203dd");print("   item",it.get("title"),"|",it.get("owner"),"|",re.sub("<[^>]+>"," ",it.get("description") or "")[:600],"|lic:",re.sub("<[^>]+>"," ",it.get("licenseInfo") or "")[:300],"|",it.get("accessInformation"))
d=gj(u+"/7");print("   campos",[(f["name"],f.get("alias")) for f in d.get("fields",[])]);print("   sr",d.get("extent",{}).get("spatialReference"),"max",d.get("maxRecordCount"),d.get("advancedQueryCapabilities",{}).get("supportsPagination"))
q=gj(u+"/7/query",where="MUN_NOM LIKE '%Santiago%'",outFields="*",returnGeometry="false",resultRecordCount=6)
for ft in q.get("features",[])[:6]: print("     ",json.dumps(ft["attributes"],ensure_ascii=False)[:500])
q=gj(u+"/7/query",where="1=1",groupByFieldsForStatistics="PROV_NOM,BP_TIPO22",outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"BP_COD","outStatisticFieldName":"n"}]))
C=collections.defaultdict(dict)
for ft in q.get("features",[]): a=ft["attributes"];C[a["PROV_NOM"]][a["BP_TIPO22"]]=a["n"]
print("   por provincia y tipo:",json.dumps(C,ensure_ascii=False))
q=gj(u+"/7/query",where="PROV_NOM LIKE '%Santiago' AND MUN_NOM LIKE '%Santiago%'",outFields="BP_NOM,BP_TIPO22,SEC_NOM,DM_NOM",returnGeometry="false",resultRecordCount=400)
print("   Santiago BP:",[ (f["attributes"]["BP_NOM"],f["attributes"]["BP_TIPO22"]) for f in q.get("features",[])][:200])
u2="https://services4.arcgis.com/NUoutVupLh638bgB/arcgis/rest/services/Sectores_Santo_Domingo_angereichert/FeatureServer/0"
q=gj(u2+"/query",where="1=1",outFields="TOPONIMIA",returnGeometry="false",resultRecordCount=500);print("## Sectores_Santo_Domingo (MGS.050):",sorted(f["attributes"]["TOPONIMIA"] or "" for f in q.get("features",[]))[:400])
