import subprocess,sys,site,re,io,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","xlrd"]);sys.path.append(site.getusersitepackages())
import requests,xlrd
from bs4 import BeautifulSoup
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
B="https://www.globalpropertyguide.com/latin-america/dominican-republic"
for p in ["/price-history","/square-meter-prices","/rental-yields","/home-price-trends","/rent-price-trends"]:
    r=S.get(B+p,timeout=40);t=r.text;b=BeautifulSoup(t,"html.parser")
    print("######",p,r.status_code,len(t),"|",(b.title.string or "")[:80] if b.title else "")
    if r.status_code!=200: continue
    for m in re.findall(r'(?:fetch|url|href|src)\s*[:=(]\s*["\']([^"\']*(?:api|json|csv|chart|data)[^"\']*)["\']',t)[:25]: print("   ref:",m[:160])
    # arrays of numbers / dates in scripts
    for sc in b.find_all("script"):
        s=sc.string or ""
        if re.search(r"20(1|2)\d",s) and re.search(r"\[[\d\.,\s\-\"Q]{60,}\]",s):
            for m in re.finditer(r"([A-Za-z_]{2,30})\s*[:=]\s*(\[[^\]]{60,3000}\])",s): print("   ARR",m.group(1),m.group(2)[:400],"…",m.group(2)[-120:])
    for tb in b.find_all("table")[:6]:
        R=tb.find_all("tr");print("   TABLE",len(R),"filas")
        for tr in R[:5]+R[-3:]: print("      "," | ".join(" ".join(c.get_text().split()) for c in tr.find_all(["th","td"]))[:230])
    txt=" ".join(b.get_text(" ").split())
    for m in re.finditer(r"(since|from|starting|desde|Q[1-4] 20\d\d|Sources?:|Methodolog)",txt):
        if m.group(1) in("Sources?:",) or m.group(1).startswith(("Source","Method","since")): print("   ctx:",txt[max(0,m.start()-100):m.start()+220])
r=S.get("https://www.globalpropertyguide.com/terms-of-use",timeout=40);print("TERMS",r.status_code)
if r.status_code==200:
    txt=" ".join(BeautifulSoup(r.text,"html.parser").get_text(" ").split())
    for m in re.finditer(r"(reproduc|republish|redistribut|attribution|cite|permission|scrap|automated|commercial)",txt,re.I): print("   T:",txt[max(0,m.start()-160):m.start()+240]);
