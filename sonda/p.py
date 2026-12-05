import subprocess,sys,site,re,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
import requests
from bs4 import BeautifulSoup
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
r=S.get("https://tulugar.com/api/market-data?country=republica-dominicana&dataset=types",timeout=60);print("TYPES",r.status_code,r.text[:1500])
r=S.get("https://tulugar.com/api/market-data?country=republica-dominicana",timeout=60);print("DEF",r.status_code,r.headers.get("content-type"),r.text[:1500])
for u in ["https://tulugar.com/en/market/republica-dominicana","https://tulugar.com/en/market/republica-dominicana/santo-domingo-de-guzman"]:
    r=S.get(u,timeout=60);b=BeautifulSoup(r.text,"html.parser")
    print("######",u)
    for sc in b.find_all("script",type="application/ld+json"):
        print("LD:",sc.string[:1500] if sc.string else "")
    for t in b.find_all("table")[:6]:
        print("TABLE:")
        for tr in t.find_all("tr")[:25]: print("   "," | ".join(" ".join(c.get_text().split()) for c in tr.find_all(["th","td"]))[:250])
    txt=" ".join(b.get_text(" ").split());print("TEXT:",txt[:2500])
