import requests
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for f in ["colocacion-rf.xlsx","colocacion-rv.xlsx","custodia-por-emisor.xlsx","custodia-por-emisor","custodia-instrumento.xlsx","custodia-por-instrumento.xlsx"]:
  u="https://deepblue.simv.gob.do/api/reports/"+f
  try:r=requests.get(u,headers=H,timeout=60);print(f,r.status_code,r.headers.get("content-type"),len(r.content),r.content[:60])
  except Exception as e:print(f,"ERR",e)
