import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
s=requests.Session();s.headers.update(H)
t=s.get("https://www.feller-rate.com/clasificacion-riesgo/10172/banco-multiple-ademi-s-a",timeout=40).text
i=t.find('id="cont_estudios"');print(re.sub(r'\s+',' ',t[i:i+2500]))
r=s.get("https://www.feller-rate.com/clasificacion-reporte/20560_banco-multiple-ademi-sa",timeout=40,allow_redirects=True)
print("REP",r.status_code,r.url,r.headers.get("content-type"),len(r.content),r.content[:8])
t=s.get("https://www.feller-rate.com/clasificacion-area/do/16",timeout=40).text
f=re.search(r'<form name="form_pag".*?</form>',t,re.S).group(0);print(f[:1500])
print(re.findall(r'form_pag[^;]{0,200}',t)[:6])
