import subprocess,sys,site,re,json,gzip
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts")
import supa,requests
from bs4 import BeautifulSoup
supa.bajar_archivo("viviendas.json.gz","/tmp/v.gz");M=json.loads(gzip.decompress(open("/tmp/v.gz","rb").read()))
G={g["id"]:g for g in M["grupos"]}
a=G["viv_sol"]["series"];b=G["viv_per"]["series"]
for x,y in zip(a,b):
    print(x["n"][:30],[ (p,vx,vy,round(vy/vx,3) if vx else None) for p,vx,vy in zip(x["p"],x["v"],y["v"])][::3])
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
for u in ["https://acoprovi.org/buscar-icdv/","https://acoprovi.org/?s=icdv"]:
    r=S.get(u,timeout=40);b=BeautifulSoup(r.text,"html.parser");print("##",r.status_code,u)
    L=[(" ".join(a.get_text().split())[:70],a["href"]) for a in b.find_all("a",href=True) if re.search(r"\.(xlsx?|pdf)|icdv",a["href"]+a.get_text(),re.I)]
    print(len(L));[print("   ",t,"|",h[:140]) for t,h in L[:30]]
    for f in b.find_all(["form","select"])[:4]: print("  FORM",str(f)[:500])
