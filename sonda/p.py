import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for u in ["https://data.bvrd.com.do/hechos-relevantes/2026/02/","https://data.bvrd.com.do/","https://data.bvrd.com.do/hechos-relevantes/","https://bvrd.com.do/hechos-relevantes/","https://www.bvrd.com.do/wp-json/wp/v2/","https://bvrd.com.do/wp-json/","https://api.bvrd.com.do/","https://www.bvrd.com.do/hechos-relevantes"]:
  try:
    r=requests.get(u,headers=H,timeout=30);t=r.text;print("##",u,r.status_code,r.headers.get("content-type"),len(t),"CF" if "Just a moment" in t or "cf-chl" in t else "")
    print("  ",re.sub(r"\s+"," ",t[:600]))
    print("  ",sorted(set(re.findall(r'(https?://[a-z.]*bvrd[^"\'\s<>]+(?:api|json|hecho)[^"\'\s<>]*)',t)))[:15])
  except Exception as e:print(u,e)
