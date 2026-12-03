import requests,re,json,urllib.parse
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
out={}
def get(u):
  try:
    r=requests.get(u,headers=H,timeout=40);return r.status_code,r.text,r.url
  except Exception as e:return str(e),"",u
for u in ["https://www.creditopublico.gob.do/","https://www.creditopublico.gob.do/inicio/estadisticas","https://www.creditopublico.gob.do/publicaciones","https://www.digepres.gob.do/","https://www.digepres.gob.do/estadisticas/","https://www.digepres.gob.do/estadisticas/gobierno-central/"]:
  st,t,fu=get(u);print("##",u,st,len(t),fu)
  L=sorted(set(re.findall(r'href="([^"#]+)"',t)))
  print("  links:",[l for l in L if re.search(r'estad|public|deuda|informe|ejecuc|\.xls|\.pdf|boletin|serie',l,re.I)][:80])
