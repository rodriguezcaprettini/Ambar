import requests,re,json
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
out={}
for u in ["https://www.hacienda.gob.do/estadisticas-fiscales/","https://www.digepres.gob.do/estadisticas/ingresos/","https://www.digepres.gob.do/estadisticas/gastos/","https://www.digepres.gob.do/estadisticas/balance/","https://www.digepres.gob.do/estadisticas/consolidado/","https://digepres.gob.do/ejecucion-presupuestaria-2026/","https://digepres.gob.do/ejecucion-presupuestaria-2015/","http://www.digepres.gob.do/estadisticas-ejecucion-presupuestaria/"]:
  try:x=requests.get(u,headers=H,timeout=60)
  except Exception as e:print("##",u,e);continue
  L=sorted(set(re.findall(r'href="([^"#]+)"',x.text)))
  F=[l for l in L if re.search(r'\.(xlsx?|csv|pdf|zip)',l,re.I)]
  P=[l for l in L if re.search(r'estad|deuda|fiscal|ejecuc|boletin|informe',l,re.I) and not re.search(r'\.(xlsx?|csv|pdf|zip)',l,re.I)]
  print("##",u,x.status_code,x.url,len(x.text),"archivos",len(F));print("  F:",F[:70]);print("  P:",P[:40])
  out[u]=F
json.dump(out,open("sonda/hac.json","w"),indent=1)
