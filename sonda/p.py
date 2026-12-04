import requests,re
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
x=requests.get("https://micm.gob.do/sitemap_index.xml",headers=H,timeout=60).text
SM=re.findall(r"<loc>([^<]+)</loc>",x);print(SM)
for sm in SM:
  t=requests.get(sm,headers=H,timeout=60).text;U=re.findall(r"<loc>([^<]+)</loc>",t)
  print("\n##",sm,len(U));print(U[:8])
  if "page" in sm: print("\n".join(u for u in U if re.search(r"public|estudi|estad|boletin|observ|informe|document|transpar|biblio|memori|avis|comercio|mipyme|industr",u)))
t=requests.get("https://micm.gob.do/post_combustibles-sitemap.xml",headers=H,timeout=60).text;U=re.findall(r"<loc>([^<]+)</loc>",t)
p=requests.get(U[-1],headers=H,timeout=60).text;print(U[-1],re.findall(r'href="([^"]+\.pdf)"',p,re.I)[:5])
p=requests.get(U[5],headers=H,timeout=60).text;print(U[5],re.findall(r'href="([^"]+\.pdf)"',p,re.I)[:5])
