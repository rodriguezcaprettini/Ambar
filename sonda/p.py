import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for u in ["https://simv.gob.do/","https://simv.gob.do/hechos-relevantes/","https://www.feller-rate.com/w15/res/ACCESO.asp?pais=RD","https://www.feller-rate.com/do/","https://www.fitchratings.com/es/region/dominican-republic","https://ratingspcr.com/","https://www.ratingspcr.com/republica-dominicana","https://www.apap.com.do/","https://deepblue.simv.gob.do/api/reports/hechos-relevantes.xlsx"]:
  try:
    r=requests.get(u,headers=H,timeout=40);t=r.text;print("##",u,r.status_code,len(t),"CF" if "Just a moment" in t else "")
    print("  ",sorted(set(re.findall(r'href="([^"]*(?:pdf|hecho|emisor|calificac|informe)[^"]*)"',t,re.I)))[:15])
  except Exception as e:print("ERR",u,e)
