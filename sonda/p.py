import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
r=requests.get("https://www.feller-rate.com/clasificacion-riesgo/10172/banco-multiple-ademi-s-a",headers=H,timeout=40);t=r.text
print(sorted(set(re.findall(r'["\']([^"\' ]*\.php[^"\' ]*)',t))))
print(sorted(set(re.findall(r'(?:url|href|src)\s*[:=]\s*["\']([^"\']+)',t)))[-60:])
i=t.find("Clasificaci",t.find("<body"));
for k in ["informe","Informe","AA","Fecha","10172"]:
  for m in list(re.finditer(k,t))[:4]:print(k,"::",re.sub(r'\s+',' ',t[m.start()-200:m.start()+250]))
pf=re.search(r'<form name="form_pag".*?</form>',t,re.S);print(pf.group(0)[:800] if pf else "")
