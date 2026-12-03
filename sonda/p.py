import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
r=requests.get("https://www.creditopublico.gob.do/",headers=H,timeout=40)
print(r.status_code,dict(r.headers));print(r.text[:1500])
for u in ["https://www.creditopublico.gob.do/robots.txt","https://www.hacienda.gob.do/","https://www.digepres.gob.do/servicios/servicio/estadisticas-presupuestarias/","https://digepres.gob.do/informes/"]:
  x=requests.get(u,headers=H,timeout=40);print("##",u,x.status_code,len(x.text))
  print([l for l in sorted(set(re.findall(r'href="([^"#]+)"',x.text))) if re.search(r'\.xlsx?|estad|deuda|ejecuc',l,re.I)][:60])
