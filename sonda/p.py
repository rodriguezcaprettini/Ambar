import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests,re,html,urllib.parse as U
S=requests.Session();S.headers["User-Agent"]="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"
for u in ["https://cesariglesias.com/accionistas/","https://fideicomisorica.com/documentos/","https://www.promerica.com.do/quienes-somos/publicaciones-institucionales/estados-financieros/","https://bonanzabanco.com.do/estados-auditados/","https://www.alpha.com.do/","https://www.alpha.com.do/media/esfjorzg/estado-de-situacion-financiera-pasivos-diciembre-2025signed.pdf","https://parval.com.do/","https://parval.com.do/wp-content/uploads/2026/08/Estados-Financieros-y-Notas-semestrales-al-30.06.2026.pdf"]:
    try: r=S.get(u,timeout=40)
    except Exception as e: print("##",u,"ERR",e);continue
    ct=r.headers.get("content-type","");t=r.text if "html" in ct else ""
    print("##",u,r.status_code,ct[:30],len(r.content),"CF" if ("Just a moment" in t or "cf-chl" in t) else "")
    if t:
        L=[(U.urljoin(r.url,html.unescape(h)),re.sub(r"<[^>]+>|\s+"," ",x).strip()[:70]) for h,x in re.findall(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>',t,re.S|re.I)]
        docs=[l for l in L if re.search(r"\.(pdf|xlsx?)(\?|$)",l[0],re.I)];print(" docs",len(docs))
        for d in docs[:25]: print("  D",d[0][:150],"|",d[1])
        pag=[l for l in L if re.search(r"financ|estado|inversion|accionist|document|transpar|publicac|media",l[0]+l[1],re.I) and not re.search(r"\.(pdf|xlsx?)",l[0],re.I)]
        for p in pag[:20]: print("  P",p[0][:120],"|",p[1])
        # enlaces a pdf en scripts/json (sitios con JS)
        js=set(re.findall(r'https?:[^"\'\s<>]+\.pdf',t));print(" pdf en código:",len(js));[print("  J",x[:150]) for x in list(js)[:10]]
