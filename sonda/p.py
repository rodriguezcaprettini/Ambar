import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber"]);sys.path.append(site.getusersitepackages())
import requests,io,pdfplumber,re
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
for u in ["https://micm.gob.do/wp-content/uploads/2026/12/AVISO-PRE.-SEM.CORTE-05-11-DIC-DE-2026.pdf"]:
  b=requests.get(u,headers=H,timeout=60).content
  with pdfplumber.open(io.BytesIO(b)) as pdf:
    for i,pg in enumerate(pdf.pages):
      print("--- page",i);print(pg.extract_text())
      for t in pg.extract_tables(): print("TABLE");[print(r) for r in t]
t=requests.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-gas-natural/",headers=H,timeout=60).text
print(re.findall(r'href="([^"]+\.pdf)"',t,re.I))
t=requests.get("https://micm.gob.do/memorias-institucionales/",headers=H,timeout=60).text
print(re.findall(r'href="([^"]+\.pdf)"',t,re.I))
