import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
r=requests.get("https://www.feller-rate.com/do/",headers=H,timeout=40);t=r.text
print(sorted(set(re.findall(r'href="([^"#]+)"',t)))[:200])
for u in ["https://www.feller-rate.com/do/clasificaciones/","https://www.feller-rate.com/do/calificaciones","https://www.feller-rate.com/do/emisores"]:
  try:r=requests.get(u,headers=H,timeout=40);print("##",u,r.status_code,len(r.text),len(re.findall(r'informes/[^"]+\.pdf',r.text)))
  except Exception as e:print(u,e)
