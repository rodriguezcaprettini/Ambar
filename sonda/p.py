import json,urllib.request,urllib.parse,re,csv,io,collections
def raw(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=t).read()
vis=set()
for q in ["transferencia inmobiliaria","transferencias inmobiliarias","registro de títulos","inmobiliaria","inmuebles","bono vivienda","viviendas de bajo costo","fideicomiso","hipotecario","préstamos hipotecarios","compraventa","ventas de viviendas","apartamentos","proyectos inmobiliarios","CONFOTUR","unidades habitacionales","desembolsos vivienda","mensuras","catastro"]:
    try:
        r=json.loads(raw("https://datos.gob.do/api/3/action/package_search?rows=25&q="+urllib.parse.quote(q)))['result']
        for p in r['results']:
            t=(p['title']+" "+p['name']).lower()
            if p['name'] in vis or not re.search(r"inmobili|inmueble|titul|vivienda|fideicom|hipotec|transferenc|apartament|confotur|habitac|mensura|catastr|terreno|venta",t): continue
            vis.add(p['name']);print(f"[{q}] {p['name']} | {p['title']} | {(p.get('organization') or {}).get('name')} | {p.get('metadata_modified','')[:10]}")
            for x in p['resources'][:2]: print("      ",x.get('format'),x['url'])
    except Exception as e: print("ERR",q,repr(e)[:100])
try:
    j=json.loads(raw("https://datos.gob.do/api/3/action/organization_list"));print("ORGS",[o for o in j['result'] if re.search(r"inmobili|registro|titul|impuesto|dgii|catastr|banco|superintendencia-de-bancos|vivienda|invi|turismo|prodominicana|fiduci",o)])
except Exception as e: print("ERR orgs",repr(e)[:100])
try:
    b=raw("https://datos.gob.do/dataset/a99beb04-7b21-4db3-9ffb-0d1f12a8f317/resource/407d7a2c-639c-40a1-b09e-ff436f3a9d9c/download/proyectos-de-fideicomiso-2013-2026.csv",120)
    t=b.decode("utf-8-sig","replace");R=list(csv.reader(io.StringIO(t)));print("FIDEICOMISO filas",len(R));print(R[0]);[print(r) for r in R[1:5]]
    for i,c in enumerate(R[0]):
        v=[r[i] for r in R[1:] if len(r)>i];u=collections.Counter(v);print("  ",i,c,len(u),u.most_common(5) if len(u)<60 else (v[:3]))
except Exception as e: print("ERR fid",repr(e)[:200])
