import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
import requests,re,html,urllib.parse as U,json
S=requests.Session();S.headers["User-Agent"]="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"
def g(u):
    try: r=S.get(u,timeout=40);return r
    except Exception as e: print("ERR",u,e)
for u in ["https://www.alpha.com.do/sitemap.xml","https://www.alpha.com.do/sitemap","https://www.alpha.com.do/robots.txt","https://parval.com.do/wp-sitemap.xml","https://parval.com.do/sitemap_index.xml"]:
    r=g(u)
    if not r: continue
    print("##",u,r.status_code,len(r.text));locs=re.findall(r"<loc>([^<]+)</loc>",r.text)
    print(" ",len(locs),[l for l in locs if re.search(r"financ|estado|informac|inversion|transpar|regulat|publicac|document|nosotros|sitemap",l,re.I)][:40])
    if "robots" in u: print(r.text[:500])
r=g("https://parval.com.do/wp-json/wp/v2/media?search=estados%20financieros&per_page=100&_fields=source_url,title,date")
if r is not None:
    print("## wp media",r.status_code)
    try:
        for m in r.json(): print("  M",m["date"][:10],m["source_url"][:150])
    except Exception as e: print(r.text[:300])
r=g("https://parval.com.do/wp-json/wp/v2/pages?search=financ&per_page=50&_fields=link,title")
if r is not None:
    print("## wp pages",r.status_code)
    try: [print("  P",m["link"],m["title"]["rendered"]) for m in r.json()]
    except Exception: print(r.text[:200])
for u in ["https://www.alpha.com.do/nosotros","https://www.alpha.com.do/sobre-nosotros","https://www.alpha.com.do/informacion-financiera","https://www.alpha.com.do/estados-financieros","https://www.alpha.com.do/transparencia"]:
    r=g(u)
    if r is None: continue
    t=r.text;docs=set(U.urljoin(r.url,h) for h in re.findall(r'href=["\']([^"\']+\.pdf)',t,re.I));print("##",u,r.status_code,len(docs));[print("  D",d[:150]) for d in list(docs)[:30]]
    print("  links:",[h for h in set(re.findall(r'href=["\'](/[^"\'#]+)',t)) if not h.startswith("/media")][:60])
