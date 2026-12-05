import subprocess,sys,site,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests,html
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
for u in ["https://tulugar.com/en/market/republica-dominicana/santo-domingo-de-guzman","https://tulugar.com/en/market/republica-dominicana/santo-domingo-de-guzman/ensanche-naco","https://tulugar.com/en/airbnb/republica-dominicana"]:
    t=S.get(u,timeout=60).text
    print("##",u,len(t))
    for m in sorted(set(re.findall(r'/api/market-data\?[^"\'\\ <]*',html.unescape(t)))): print("   ",m)
for q in ["city=santo-domingo-de-guzman","city=Santo%20Domingo%20de%20Guzm%C3%A1n","city=santo-domingo-de-guzman&dataset=sale","city=santo-domingo-de-guzman&dataset=str","city=bavaro&dataset=str","city=santo-domingo-de-guzman&neighborhood=ensanche-naco&dataset=sale"]:
    r=S.get("https://tulugar.com/api/market-data?country=republica-dominicana&"+q,timeout=60);L=r.text.splitlines();print("Q",q,r.status_code,len(L),L[1][:200] if len(L)>1 else "")
