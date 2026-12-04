import requests,re,json
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
def g(u,**k):
  try:
    r=requests.get(u,headers=H,timeout=60,**k);print("\n==",u,r.status_code,r.headers.get("content-type"),len(r.content));return r
  except Exception as e: print("==",u,"ERR",e)
r=g("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/")
t=r.text
print("pdf mentions",len(re.findall(r'\.pdf',t,re.I)))
print(sorted(set(re.findall(r'(?:href|src|data-[a-z-]+)=["\']([^"\']+)',t)))[-60:])
print(re.findall(r'(wp-json[^"\']{0,120}|admin-ajax[^"\']{0,80}|\.pdf[^"\']{0,10})',t)[:20])
for u in ["https://micm.gob.do/wp-json/wp/v2/media?per_page=100&search=aviso&orderby=date","https://micm.gob.do/wp-json/wp/v2/media?per_page=5&mime_type=application/pdf"]:
  r=g(u)
  try:
    J=r.json();print(r.headers.get("X-WP-Total"),[ (x["date"][:10],x["source_url"]) for x in J][:15])
  except Exception as e: print(r.text[:300])
r=g("https://datacomex.micm.gob.do/dashboard/");t=r.text
print(re.findall(r'(app\.powerbi[^"\']+|tableau[^"\']+|iframe[^>]+|\.json[^"\']{0,40}|api[^"\']{0,60})',t)[:20])
r=g("https://industriasrd.micm.gob.do/estadisticas/");t=r.text
print("\n".join(sorted(set(l for l in re.findall(r'href=["\']([^"\']+)',t) if re.search(r'\.(pdf|xlsx?|csv)|estad',l,re.I)))))
r=g("https://preciosjustos.micm.gob.do/api/productos")
try:
  J=r.json();print(type(J),len(J));print(json.dumps(J[:2] if isinstance(J,list) else J,ensure_ascii=False)[:1500])
except Exception: print(r.text[:500])
r=g("https://micm.gob.do/direcciones/analisis-economico/");t=r.text
print("\n".join(sorted(set(l for l in re.findall(r'href=["\']([^"\']+)',t) if re.search(r'\.(pdf|xlsx?|csv)',l,re.I))))[:3000])
r=g("https://micm.gob.do/memorias-institucionales/");t=r.text
print(len(set(re.findall(r'href=["\']([^"\']+\.pdf)',t,re.I))))
r=g("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-gas-natural/");print(len(re.findall(r'\.pdf',r.text,re.I)))
