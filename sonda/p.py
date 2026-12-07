import urllib.request,os
os.makedirs("sonda/datos",exist_ok=True)
U="https://www.one.gob.do/media/rapbkjst/base-de-datos-del-roe-2026-1.xlsx"
try:
    r=urllib.request.urlopen(urllib.request.Request(U,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=120);b=r.read();print("OK",r.status,r.headers.get("Content-Type"),len(b),b[:4])
    if b[:2]==b"PK": open("sonda/datos/roe_2026_1.xlsx","wb").write(b)
except Exception as e:
    h=getattr(e,"headers",None);print("ERR",repr(e)[:120],h and {k:h.get(k) for k in ("Server","cf-mitigated")})
