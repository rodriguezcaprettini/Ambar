import subprocess,sys,site,re,io
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","xlrd","openpyxl","pandas"]);sys.path.append(site.getusersitepackages())
import requests,pandas as pd
from bs4 import BeautifulSoup
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
def links(u,pat,n=40):
    try:
        r=S.get(u,timeout=40);b=BeautifulSoup(r.text,"html.parser");print("##",r.status_code,u,"|",(b.title.string or "")[:60] if b.title else "")
        seen=set()
        for a in b.find_all("a",href=True):
            h=a["href"];x=" ".join(a.get_text().split())[:80]
            if re.search(pat,h+" "+x,re.I) and h not in seen and len(seen)<n: seen.add(h);print("    ",x,"|",h[:150])
        return b
    except Exception as e: print("ERR",u,type(e).__name__)
links("https://ri.gob.do/?page_id=5956",r"\.(xlsx?|csv|pdf)|estad|bolet|anuario")
b=links("https://acoprovi.org/",r"\.(xlsx?|csv|pdf)|icdv|estad|indicador")
try:
    r=S.get("https://acoprovi.org/arreto/wp-content/uploads/2026/10/Reporte-ICDV-Septiembre-2026.xls",timeout=60);print("ICDV xls",r.status_code,len(r.content))
    X=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
    for n,d in X.items():
        print("  HOJA",n,d.shape)
        for row in d.head(14).values.tolist(): print("    ",[str(c)[:22] for c in row[:9] if str(c)!="nan"])
        for row in d.tail(4).values.tolist(): print("    ..",[str(c)[:22] for c in row[:9] if str(c)!="nan"])
except Exception as e: print("ICDV ERR",e)
links("https://adocem.org/categorias/estadisticas/",r"\.(xlsx?|csv|pdf)|estad|venta|producc|informe")
for q in ["vivienda","construccion","inmueble","catastro","titulos"]:
    links("https://datos.gob.do/dataset?q="+q,r"^/dataset/[a-z0-9\-]+$",25)
for u in ["https://alterestate.com/llms.txt"]:
    r=S.get(u,timeout=30);print("##",u,r.status_code);print(r.text[:1800])
r=S.get("https://www.globalpropertyguide.com/latin-america/dominican-republic/price-history",timeout=40);b=BeautifulSoup(r.text,"html.parser")
for t in b.find_all("table")[:5]:
    print("GPG TB")
    for tr in t.find_all("tr")[:14]: print("    "," | ".join(" ".join(c.get_text().split()) for c in tr.find_all(["th","td"]))[:220])
txt=" ".join(b.get_text(" ").split());i=txt.find("Source");print("GPG src:",[txt[m.start()-80:m.start()+160] for m in re.finditer(r"Sources?:",txt)][:5])
r=S.get("https://www.globalpropertyguide.com/latin-america/dominican-republic/square-meter-prices",timeout=40);b=BeautifulSoup(r.text,"html.parser")
for t in b.find_all("table")[:3]:
    print("GPG M2")
    for tr in t.find_all("tr")[:14]: print("    "," | ".join(" ".join(c.get_text().split()) for c in tr.find_all(["th","td"]))[:220])
txt=" ".join(b.get_text(" ").split());print("GPG m2 src:",[txt[m.start()-60:m.start()+200] for m in re.finditer(r"Sources?:|Methodolog",txt)][:4])
