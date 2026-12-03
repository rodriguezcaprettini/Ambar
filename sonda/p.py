import requests,re,html
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
y=requests.get("https://sb.gob.do/supervisados/entidades-de-intermediacion-financiera/banco-popular/",headers=H,timeout=60).text
for k in ["emoria","uditad","nforme","stados financieros","Publicaci"]:
  for m in re.finditer(k,y):print(k,'|',html.unescape(re.sub(r'\s+',' ',y[m.start()-250:m.start()+120])))
