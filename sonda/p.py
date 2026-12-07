import json,urllib.request,urllib.parse,os,subprocess,sys
os.makedirs("sonda/datos",exist_ok=True)
U=["https://www.one.gob.do/media/ei3k3jop/4-4-valor-tasado-construcciones-licencia-sector-privado-provincia-mes.xlsx","https://www.one.gob.do/media/wh3ndgbn/4-3-%C3%A1rea-construcci%C3%B3n-licencia-sector-privado-provincia-mes.xlsx"]
for i,u in enumerate(U):
    try:
        r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"})
        with urllib.request.urlopen(r,timeout=60) as f:
            b=f.read();print(i,f.status,f.headers.get("Content-Type"),len(b),b[:4]);open(f"sonda/datos/one_lic_{i}.xlsx","wb").write(b)
    except Exception as e: print(i,"ERROR",repr(e)[:200], getattr(e,'headers',None) and dict(e.headers).get('Server'), getattr(e,'headers',None) and dict(e.headers).get('cf-mitigated'))
def ckan(q):
    j=json.loads(urllib.request.urlopen(urllib.request.Request("https://datos.gob.do/api/3/action/package_search?rows=20&q="+urllib.parse.quote(q),headers={"User-Agent":"Ambar-terminal/1.0"}),timeout=60).read())
    return "\n".join(f"  {p['name']} | {p['title']} | "+" ; ".join((r.get('format') or '')+" "+r['url'][-70:] for r in p['resources'][:3]) for p in j['result']['results'])
for q in ["licencias construccion","valor tasado construcciones","area construccion sector privado","construccion"]:
    try: print("ckan",q,"\n"+ckan(q))
    except Exception as e: print("ckan ERROR",repr(e)[:150])
