import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sb.gob.do"
x=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/",headers=H,timeout=60)
L=sorted(set(re.findall(r'href="([^"#]+)"',x.text)))
E=[l for l in L if "/supervisados/entidades-de-intermediacion-financiera/" in l and l.count("/")>4]
print(x.status_code,len(E),E[:15])
for u in E[:3]:
  y=requests.get(u if u.startswith("http") else B+u,headers=H,timeout=60)
  LL=sorted(set(re.findall(r'href="([^"#]+)"',y.text)))
  print("##",u,y.status_code,[l for l in LL if re.search(r'\.(pdf|xlsx?|zip)|estado|financ|auditad|publica',l,re.I)][:40])
