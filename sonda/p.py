import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
s=requests.Session();s.headers.update(H)
t=s.get("https://www.feller-rate.com/clasificacion-reporte/20560_banco-multiple-ademi-sa",timeout=40).text
print(re.sub(r'\s+',' ',t)[:3000])
for p in [2,3,8]:
  t=s.post("https://www.feller-rate.com/clasificacion-area/DO/16/",data={"paginaclas":str(p),"areas":"16"},timeout=40).text
  L=re.findall(r'/clasificacion-riesgo/(\d+)/([^"]+)',t);print(p,len(L),L[:3],L[-2:])
