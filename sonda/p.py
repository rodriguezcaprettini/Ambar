import urllib.request,os
os.makedirs("sonda/datos",exist_ok=True)
U=["https://descargas.one.gob.do/media/ei3k3jop/4-4-valor-tasado-construcciones-licencia-sector-privado-provincia-mes.xlsx","https://descargas.one.gob.do/media/wh3ndgbn/4-3-%C3%A1rea-construcci%C3%B3n-licencia-sector-privado-provincia-mes.xlsx","https://descargas.one.gob.do/","https://archivo.one.gob.do/media/ei3k3jop/4-4-valor-tasado-construcciones-licencia-sector-privado-provincia-mes.xlsx"]
for i,u in enumerate(U):
    try:
        r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"})
        with urllib.request.urlopen(r,timeout=60) as f:
            b=f.read();print(i,f.status,f.headers.get("Content-Type"),len(b),b[:300] if i==2 else b[:4])
            if b[:2]==b"PK": open(f"sonda/datos/one_lic_{i}.xlsx","wb").write(b)
    except Exception as e: print(i,"ERROR",repr(e)[:200])
