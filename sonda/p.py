import requests,re
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
u="https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/avisos-semanales-de-precios-de-combustibles-2024/"
t=requests.get(u,headers=H,timeout=60).text
print(re.findall(r'(e-page-[0-9a-f]+=\d+|page-numbers[^>]{0,120}|load[-_ ]more[^>]{0,120}|data-settings="[^"]{0,300}pagination[^"]{0,200})',t)[:10])
print(re.findall(r'href="([^"]*(?:/page/\d+|e-page)[^"]*)"',t)[:10])
for v in ["page/2/","?e-page-1=2"]:
  r=requests.get(u+v,headers=H,timeout=60);L=sorted(set(re.findall(r'href="([^"]+\.pdf)"',r.text,re.I)));print(v,r.status_code,len(L),L[:2])
i=t.find('AVISO-PRECIOS');print(t[i-1500:i+200])
