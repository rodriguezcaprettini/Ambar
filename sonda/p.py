import requests,re,json
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
t=requests.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/",headers=H,timeout=60).text
# link text near each sharepoint link
for m in re.finditer(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S):
  print(re.sub(r"<[^>]+>|\s+"," ",m.group(2)).strip()[:60],"|",m.group(1)[-40:])
for m in re.finditer(r'href="([^"]+\.pdf)"',t,re.I): print("PDF",m.group(1))
u=re.findall(r'https://mindustriard-my\.sharepoint\.com[^"]+',t)[0]
S=requests.Session();S.headers.update(H)
r=S.get(u,timeout=60,allow_redirects=True);print("SP",r.status_code,r.url[:200],len(r.text))
print(re.findall(r'"FileLeafRef":"[^"]+"',r.text)[:20])
print(re.findall(r'(ListData|g_listData|"Row"\s*:)',r.text)[:5])
print(r.text[:800] if r.status_code!=200 else "")
