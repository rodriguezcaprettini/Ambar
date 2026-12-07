import sys,json,gzip,os,requests,time
UA={"User-Agent":"Ambar/1.0 (https://rodriguezcaprettini.github.io/Ambar/)"}
u="https://services1.arcgis.com/C4QnL6lJusCeBpYO/arcgis/rest/services/División_Político_Administrativa_2022_(pública)/FeatureServer/7/query"
OUT=[];off=0
while True:
    for k in range(4):
        try:
            j=requests.get(u,params={"f":"json","where":"1=1","outFields":"BP_COD,BP_NOM,BP_TIPO22,SEC_NOM,DM_NOM,MUN_NOM,PROV_NOM","outSR":4326,"geometryPrecision":5,"maxAllowableOffset":0.00015,"resultOffset":off,"resultRecordCount":500,"orderByFields":"OBJECTID_1"},headers=UA,timeout=180).json();break
        except Exception as e: print("reintento",off,repr(e)[:100]);time.sleep(5);j={}
    F=j.get("features") or []
    if not F: print("fin",off,str(j)[:200]);break
    for ft in F:
        a=ft["attributes"];g=(ft.get("geometry") or {}).get("rings") or []
        OUT.append([a["BP_COD"],(a["BP_NOM"] or "").strip(),a["BP_TIPO22"],(a["SEC_NOM"] or "").strip(),(a["DM_NOM"] or "").strip(),(a["MUN_NOM"] or "").strip(),(a["PROV_NOM"] or "").strip(),g])
    off+=len(F)
    if off%2000==0: print(off)
print("total",len(OUT),"urbanos",sum(1 for o in OUT if o[2]==1),"vertices",sum(len(r) for o in OUT for r in o[7]))
b=gzip.compress(json.dumps(OUT,ensure_ascii=False,separators=(",",":")).encode(),9);open("sonda/one_bp.json.gz","wb").write(b);print("gz MB",len(b)/1e6)
U=[o for o in OUT if o[2]==1];b=gzip.compress(json.dumps(U,ensure_ascii=False,separators=(",",":")).encode(),9);print("solo urbanos gz MB",len(b)/1e6,"vertices",sum(len(r) for o in U for r in o[7]))
