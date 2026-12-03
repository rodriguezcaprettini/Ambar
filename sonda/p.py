import requests,re,sys
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
for u in ["https://www.aduanas.gob.do/estadisticas/series-de-tiempo/","https://www.aduanas.gob.do/estadisticas/informes-boletines/","https://www.aduanas.gob.do/estadisticas/estudios/"]:
  r=requests.get(u,headers=H,timeout=40);print("##",u,r.status_code,len(r.text))
  open("sonda/"+u.rstrip("/").split("/")[-1]+".html","w").write(r.text)
  for s in sorted(set(re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"',r.text))):print("JS",s)
  for s in sorted(set(re.findall(r'https?://[^"\' ]*(?:api|json|wp-json|document)[^"\' ]*',r.text)))[:40]:print("API",s)
