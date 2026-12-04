import requests,re,json
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
def g(u):
  r=requests.get(u,headers=H,timeout=40);print("==",u,r.status_code,len(r.content));return r
r=g("https://micm.gob.do/")
L=sorted(set(re.findall(r'href=["\']([^"\']+)',r.text)))
print("\n".join(l for l in L if "micm.gob.do" in l or l.startswith("/"))[:9000])
for u in ["https://datos.gob.do/api/3/action/package_search?q=MICM&rows=100","https://datos.gob.do/api/3/action/organization_list"]:
  r=g(u)
  try:
    d=r.json()["result"]
    if isinstance(d,list): print(d)
    else:
      print("count",d["count"])
      for p in d["results"]: print(" *",p["name"],"|",(p.get("organization") or {}).get("name"),"|",p.get("metadata_modified"),"|",[(x.get("format"),x.get("url")) for x in p["resources"]][:4])
  except Exception as e: print(r.text[:500])
r=g("https://preciosjustos.micm.gob.do/")
print(re.findall(r'src=["\']([^"\']+\.js)',r.text)); print(r.text[:1500])
