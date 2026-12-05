import subprocess,sys,site,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
import requests
from bs4 import BeautifulSoup
S=requests.Session();S.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"})
U=["https://www.globalpropertyguide.com/latin-america/dominican-republic/square-meter-prices","https://www.globalpropertyguide.com/latin-america/dominican-republic/price-history","https://www.globalpropertyguide.com/latin-america/dominican-republic/rental-yields","https://www.globalpropertyguide.com/robots.txt",
"https://publicidad.corotos.com.do/","https://www.corotos.com.do/robots.txt","https://www.supercasas.com/robots.txt","https://www.supercasas.com/",
"https://alterestate.com/","https://alterestate.com/robots.txt","https://blog.alterestate.com/",
"https://www.numbeo.com/property-investment/country_result.jsp?country=Dominican+Republic","https://www.numbeo.com/robots.txt",
"https://ji.gob.do/estadisticas/","https://ji.gob.do/","https://ri.gob.do/",
"https://asofidom.org/","https://acoprovi.org/","https://aei.com.do/",
"https://mivhed.gob.do/catalogo-de-servicios/enlaces-y-recursos/direccion-de-tramitacion-tasacion-y-licencias/",
"https://dgii.gov.do/estadisticas/Paginas/default.aspx","https://www.mitur.gob.do/confotur/","https://adocem.org/estadisticas/","https://www.bancentral.gov.do/a/d/2585-encuesta-de-opinion-empresarial",
"https://www.remaxrd.com/robots.txt","https://www.point2homes.com/robots.txt","https://www.properstar.com/robots.txt","https://insideairbnb.com/get-the-data/","https://datos.gob.do/dataset?q=vivienda","https://datos.gob.do/dataset?q=inmobiliari","https://datos.gob.do/dataset?q=construccion"]
for u in U:
    try:
        r=S.get(u,timeout=30);ct=r.headers.get("content-type","")
        t=r.text;cf="Just a moment" in t[:3000] or "cf-chl" in t[:6000]
        print("##",r.status_code,len(t),"CF" if cf else "",u)
        if cf: continue
        if u.endswith("robots.txt"): print("   ",t[:500].replace("\n"," | "));continue
        b=BeautifulSoup(t,"html.parser");print("   T:",(b.title.string if b.title and b.title.string else "")[:90])
        seen=set()
        for a in b.find_all("a",href=True):
            h=a["href"];x=" ".join(a.get_text().split())[:70]
            if re.search(r"\.(xlsx?|csv|pdf)\b|estad|dataset|report|inform|bolet|precio|price|data|licencia|permiso",h+" "+x,re.I) and h not in seen and len(seen)<14:
                seen.add(h);print("     ",x,"|",h[:130])
        for tb in b.find_all("table")[:2]:
            for tr in tb.find_all("tr")[:6]: print("     TB:"," | ".join(" ".join(c.get_text().split()) for c in tr.find_all(["th","td"]))[:200])
    except Exception as e: print("##ERR",u,type(e).__name__)
