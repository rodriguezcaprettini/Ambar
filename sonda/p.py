import json,urllib.request,urllib.parse,re
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0"}),timeout=90).read())
vis={}
def ver(p,por):
    if p['name'] in vis: return
    vis[p['name']]=1
    print(f"[{por}] {p['name']} | {p['title']} | org={(p.get('organization') or {}).get('name')} | mod={p.get('metadata_modified','')[:10]}")
    for r in p['resources'][:6]: print("     ",r.get('format'),"|",(r.get('name') or '')[:70],"|",r['url'])
for q in ["licencias","licencia de construcción","tasado","valor tasado","edificaciones","permisos de construcción","área de construcción","construcciones sector privado","tramitación de planos","planos aprobados","estadísticas de construcción","sector construcción","metros cuadrados construcción","viviendas licencias","obras privadas"]:
    try:
        j=get("https://datos.gob.do/api/3/action/package_search?rows=40&q="+urllib.parse.quote(q))
        for p in j['result']['results']:
            t=(p['title']+" "+p['name']+" "+(p.get('notes') or '')).lower()
            if re.search(r"licenci|tasad|edificac|construcc|plano|permiso de constr",t): ver(p,q)
    except Exception as e: print("ERROR",q,repr(e)[:120])
# todos los conjuntos de la ONE y de MOPC/MIVHED
for org in ["oficina-nacional-de-estadistica","ministerio-de-obras-publicas-y-comunicaciones","mopc","ministerio-de-la-vivienda-habitat-y-edificaciones","mivhed","mived"]:
    try:
        st=0;n=0
        while True:
            j=get(f"https://datos.gob.do/api/3/action/package_search?rows=200&start={st}&fq=organization:{org}");R=j['result']['results'];n+=len(R)
            for p in R:
                t=(p['title']+" "+p['name']).lower()
                if re.search(r"licenci|tasad|edificac|construcc|plano|permiso",t): ver(p,"org:"+org)
            st+=200
            if st>=j['result']['count']: break
        print("org",org,"conjuntos",n)
    except Exception as e: print("ERROR org",org,repr(e)[:120])
try:
    j=get("https://datos.gob.do/api/3/action/organization_list");print([o for o in j['result'] if re.search(r"obras|vivienda|edific|mopc|miv|estad",o)])
except Exception as e: print("ERROR orgs",repr(e)[:120])
