import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
for u in ["https://www.one.gob.do/robots.txt","https://www.one.gob.do/sitemap.xml","https://www.one.gob.do/media/vcdbceg2/icdv-junio-2026.pdf","https://www.one.gob.do/publicaciones/2026/indice-de-costos-directos-de-la-construccion-de-viviendas-icdv-junio-2026/","https://www.one.gob.do/publicaciones?ID=5470","https://www.one.gob.do/rss","https://d3vyk2rpknl347.cloudfront.net/wp-content/uploads/2025/09/icdv-agosto-2025.pdf","https://d3vyk2rpknl347.cloudfront.net/"]:
    try:
        r=S.get(u,timeout=40);t=r.text if "pdf" not in r.headers.get("content-type","") else ""
        print("##",r.status_code,r.headers.get("content-type"),len(r.content),r.headers.get("server"),"CF-chal" if ("Just a moment" in t[:5000] or "challenge-platform" in t[:20000]) else "",u)
        if t and r.status_code==200: print("   ",t[:300].replace("\n"," "))
    except Exception as e: print("ERR",u,type(e).__name__,str(e)[:100])
