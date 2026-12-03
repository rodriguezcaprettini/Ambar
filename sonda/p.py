import subprocess,sys,requests,os
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber"]);import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import pdfplumber,io
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://dgii.gov.do/estadisticas/informeRecaudacionMensual/Documents/"
os.makedirs("sonda/pdf",exist_ok=True)
for y,m in [("2019","Diciembre"),("2015","Diciembre"),("2010","Diciembre"),("2005","Diciembre"),("2012","Junio")]:
  u=f"{B}{y}/{m}{y}.pdf";r=requests.get(u,headers=H,timeout=90);print("##",u,r.status_code,len(r.content))
  if r.status_code!=200:continue
  open(f"sonda/pdf/{m}{y}.pdf","wb").write(r.content)
  with pdfplumber.open(io.BytesIO(r.content)) as p:
    print("paginas",len(p.pages))
    for i,pg in enumerate(p.pages[:40]):
      t=pg.extract_text() or "";print(f"--- p{i+1}",t[:700].replace("\n"," | "))
