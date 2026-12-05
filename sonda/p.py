import subprocess,sys,site,re,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
def g(u,n=1500):
    try:
        r=S.get(u,timeout=60);print("##",r.status_code,r.headers.get("content-type"),len(r.text),u);print("  ",r.text[:n].replace("\n"," | "))
        return r
    except Exception as e: print("ERR",u,e)
g("https://tulugar.com/api/market-data?country=republica-dominicana&dataset=sale&city=santo-domingo")
g("https://tulugar.com/api/market-data?country=paraguay&dataset=sale",900)
r=g("https://tulugar.com/en/market/republica-dominicana",300)
if r:
    for m in sorted(set(re.findall(r'/api/[a-z\-/]+[^"\'\\ <]*',r.text)))[:40]: print("   api:",m[:200])
    for m in sorted(set(re.findall(r'href="(/en/market/republica-dominicana[^"]*)"',r.text)))[:60]: print("   href:",m)
    for m in re.findall(r'(?:per m²|/m²)[^<]{0,80}',r.text)[:15]: print("   m2:",m)
r=g("https://tulugar.com/en/mapa-de-precios/republica-dominicana",300)
if r:
    for m in sorted(set(re.findall(r'/api/price-map/[^"\'\\ <]*',r.text)))[:20]: print("   pm:",m[:200])
g("https://tulugar.com/api/price-map/republica-dominicana",1500)
