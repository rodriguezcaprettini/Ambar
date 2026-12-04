import requests,re,json
H={"User-Agent":"Mozilla/5.0 Ambar/1.0","Accept":"application/json,text/html,*/*"}
for u in ["https://deepblue.simv.gob.do/api/reports/","https://deepblue.simv.gob.do/api/reports","https://deepblue.simv.gob.do/","https://deepblue.simv.gob.do/api/","https://deepblue.simv.gob.do/swagger/index.html","https://deepblue.simv.gob.do/swagger/v1/swagger.json","https://deepblue.simv.gob.do/api/swagger.json"]:
  try:
    r=requests.get(u,headers=H,timeout=40);print("##",u,r.status_code,r.headers.get("content-type"),len(r.content));print(r.text[:1500].replace("\n"," "))
    for m in sorted(set(re.findall(r'(?:/api/[A-Za-z0-9_/\-{}.]+)',r.text)))[:80]:print("  ",m)
  except Exception as e:print("ERR",u,e)
