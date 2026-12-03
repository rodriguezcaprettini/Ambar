import requests,re,json
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sipen.gob.do/estadisticas/"
out={}
for u in ["estadisticas-previsional/estadistica-previsional-en-excel-y-pdf","estadisticas-de-patrimonio-y-fondos-de-pensiones/fondos-de-pensiones","estadisticas-de-patrimonio-y-fondos-de-pensiones/estados-financieros-fondos-de-pensiones","estadisticas-e-informaciones-de-las-afp/estados-financieros-afp","resumenes-estadisticos","../publicaciones/boletines-trimestrales"]:
  x=requests.get(B+u,headers=H,timeout=60)
  L=sorted(set(re.findall(r'href="([^"#]+)"',x.text)))
  F=[l for l in L if re.search(r'descarga|\.(xlsx?|csv|pdf|zip)',l,re.I)]
  print("##",u,x.status_code,len(x.text),"archivos",len(F));print("  ",F[:25],F[-5:])
  # texto de los enlaces
  T=[(m.group(1),re.sub(r'<[^>]+>|\s+',' ',m.group(2)).strip()[:80]) for m in re.finditer(r'<a[^>]+href="([^"]*descarga[^"]*)"[^>]*>(.*?)</a>',x.text,re.S)]
  print("  T:",T[:12])
  out[u]=T
  open("sonda/sp_"+u.split("/")[-1]+".html","w").write(x.text)
json.dump(out,open("sonda/sipen.json","w"),indent=1,ensure_ascii=False)
