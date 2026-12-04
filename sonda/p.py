import requests
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for u in ["https://www.feller-rate.com/do/informes/bademi2609ra.pdf","https://www.feller-rate.com/do/informes/bademi2509ra.pdf","https://www.feller-rate.com/comunicado-pdf/10172/20561/banco-multiple-ademi-sa","https://www.feller-rate.com/comunicado-pdf/10172/19108/banco-multiple-ademi-sa"]:
  r=requests.get(u,headers=H,timeout=40);print(u,r.status_code,r.headers.get("content-type"),len(r.content),r.content[:5])
