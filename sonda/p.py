import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
for u in ["https://www.sipen.gob.do/","https://www.sipen.gob.do/estadisticas","https://www.sipen.gob.do/estadisticas/","https://www.sipen.gob.do/publicaciones"]:
  try:x=requests.get(u,headers=H,timeout=60)
  except Exception as e:print("##",u,e);continue
  print("##",u,x.status_code,x.url,len(x.text),"cf" if "Just a moment" in x.text else "")
  L=sorted(set(re.findall(r'href="([^"#]+)"',x.text)))
  print("  F:",[l for l in L if re.search(r'\.(xlsx?|csv|pdf|zip)',l,re.I)][:60])
  print("  P:",[l for l in L if re.search(r'estad|boletin|serie|informe|datos|api|rentab|patrimonio|cartera|inversion',l,re.I)][:60])
