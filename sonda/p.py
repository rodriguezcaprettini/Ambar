import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
for u in ["https://tulugar.com/api/market-data?country=republica-dominicana&dataset=sale","https://tulugar.com/api/market-data?country=republica-dominicana&dataset=str","https://tulugar.com/en/api-docs","https://tulugar.com/robots.txt"]:
    r=S.get(u,timeout=60);t=r.text
    print("##",r.status_code,r.headers.get("content-type"),len(t),u)
    L=t.splitlines();print("  lines",len(L))
    for l in L[:25]: print("  ",l[:300])
    if len(L)>25:
        import collections
        print("   ...");
        for l in L[-5:]: print("  ",l[:300])
