import json,urllib.request,urllib.parse,re
def raw(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=t).read()
j=json.loads(raw("https://datos.gob.do/api/3/action/package_search?rows=100&fq=organization:oficina-nacional-de-estadistica"))
for p in j['result']['results']: print("ONE:",p['name'],"|",p['title'])
for q in ["registro de oferta de edificaciones","ROE edificaciones","oferta de edificaciones","precio metro cuadrado","precio por metro cuadrado apartamentos","oferta inmobiliaria","viviendas en oferta","mercado inmobiliario","tasaciones","avaluos","transferencias inmobiliarias","precio vivienda"]:
    try:
        r=json.loads(raw("https://datos.gob.do/api/3/action/package_search?rows=15&q="+urllib.parse.quote(q)))['result']
        print("Q",q,r['count'],[ (p['title'][:70],(p.get('organization') or {}).get('name','')[:30]) for p in r['results'][:8]])
    except Exception as e: print("ERR",q,repr(e)[:100])
for u in ["https://www.one.gob.do/datos-y-estadisticas/temas/estadisticas-economicas/construccion/","https://www.one.gob.do/publicaciones/?ID=6"]:
    try: print(u,len(raw(u,40)))
    except Exception as e: print("ERR",u,repr(e)[:80])
