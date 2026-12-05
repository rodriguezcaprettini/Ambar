import subprocess,sys,site,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
import requests
from bs4 import BeautifulSoup
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
for u in ["https://www.one.gob.do/publicaciones/2026/informe-de-resultados-del-registro-de-oferta-de-edificaciones-2025-2/",
          "https://www.one.gob.do/datos-y-estadisticas/temas/estadisticas-economicas/construccion/",
          "https://www.one.gob.do/media/vcdbceg2/icdv-junio-2026.pdf",
          "https://asofidom.org/","https://asofidom.org/estadisticas/",
          "https://www.bancentral.gov.do/a/d/2537-sector-monetario-y-financiero",
          "https://www.mived.gob.do/transparencia/estadisticas-institucionales/"]:
    try:
        r=S.get(u,timeout=40);print("##",r.status_code,len(r.content),r.headers.get("content-type"),u)
        if "html" in (r.headers.get("content-type") or ""):
            b=BeautifulSoup(r.text,"html.parser");print("  title:",(b.title.string if b.title else "")[:100])
            for a in b.find_all("a",href=True):
                h=a["href"];t=" ".join(a.get_text().split())[:90]
                if re.search(r"\.(xlsx?|pdf|csv)|construcc|vivienda|edificac|icdv|roe|licencia|estad|fideicom|hipotec",h+t,re.I): print("   ",t,"|",h[:150])
    except Exception as e: print("##ERR",u,e)
