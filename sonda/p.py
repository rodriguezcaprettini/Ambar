import requests,re,json
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://www.aduanas.gob.do"
out={}
for pid in (3442,3443):
  c=requests.get(B+"/umbraco/api/searcher/getcategories",params={"id":pid},headers=H,timeout=40).json();out[f"cat{pid}"]=c
  d=requests.get(B+"/umbraco/api/searcher/getpageofdocuments",params={"id":pid,"year":"","month":"","category":"","name":""},headers=H,timeout=60).json();out[f"doc{pid}"]=d
  for x in c[:20]:
    cid=x.get("id") if isinstance(x,dict) else x
    try:out[f"doc{pid}_{cid}"]=requests.get(B+"/umbraco/api/searcher/getpageofdocuments",params={"id":pid,"year":"","month":"","category":cid,"name":""},headers=H,timeout=60).json()
    except Exception as e:out[f"doc{pid}_{cid}"]=str(e)
s=open("sonda/estudios.html").read()
out["estudios"]=sorted(set(re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv|zip)[^"]*)"',s,re.I)))
out["est_links"]=sorted(set(re.findall(r'href="(/estadisticas/[^"]+)"',s)))
json.dump(out,open("sonda/adu.json","w"),ensure_ascii=False,indent=1)
