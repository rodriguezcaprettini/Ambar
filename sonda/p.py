import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
for u in ["https://sb.gob.do/","https://sb.gob.do/estadisticas/","https://sb.gob.do/publicaciones/","https://sb.gob.do/estadisticas/estados-financieros/","https://sb.gob.do/publicaciones/publicaciones-de-entidades/"]:
  try:x=requests.get(u,headers=H,timeout=60)
  except Exception as e:print("##",u,e);continue
  print("##",u,x.status_code,x.url,len(x.text),"CF" if "Just a moment" in x.text else "")
  L=sorted(set(re.findall(r'href="([^"#]+)"',x.text)))
  print("  ",[l for l in L if re.search(r'estado|financ|entidad|publicac|estadist|informe|auditad',l,re.I)][:50])
