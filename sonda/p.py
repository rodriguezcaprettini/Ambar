import requests,re,json
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://dgii.gov.do"
out={}
r=requests.get(B+"/estadisticas/Paginas/default.aspx",headers=H,timeout=60);print("home",r.status_code,len(r.text))
open("sonda/dgii.html","w").write(r.text)
L=sorted(set(re.findall(r'href="([^"]*estadisticas[^"]*)"',r.text,re.I)))
print("\n".join(L))
for u in L[:60]:
  u2=u if u.startswith("http") else B+u
  if not u2.lower().endswith(".aspx"):continue
  try:
    x=requests.get(u2,headers=H,timeout=60);f=re.findall(r'href="([^"]+\.(?:xlsx?|pdf|csv|zip))"',x.text,re.I)
    out[u2]={"st":x.status_code,"files":sorted(set(f)),"links":sorted(set(re.findall(r'href="(/estadisticas/[^"]+)"',x.text,re.I)))}
  except Exception as e: out[u2]=str(e)
json.dump(out,open("sonda/dgii.json","w"),ensure_ascii=False,indent=1)
