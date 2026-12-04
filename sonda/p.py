import requests
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
for u in ["https://www.bvrd.com.do/indice/Data/factsheet.pdf"]:
  r=requests.get(u,headers=H,timeout=60);print(u,r.status_code,r.headers.get("content-type"),len(r.content),r.content[:8])
