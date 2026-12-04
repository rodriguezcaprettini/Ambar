import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber","requests"]);sys.path.append(site.getusersitepackages())
import requests,io,pdfplumber
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
L=[l.strip() for l in open("sonda/letras_resultados_historicos.txt") if l.strip() and not l.startswith("#")]
ok=0
for f in [L[0],L[150],L[250],L[330],L[420],L[-1]]:
  r=requests.get(B+f,headers=H,timeout=60);print("\n#####",f,r.status_code,len(r.content))
  if r.status_code==200:
    with pdfplumber.open(io.BytesIO(r.content)) as pdf: print((pdf.pages[0].extract_text(x_tolerance=3) or "")[:1400])
st={}
for f in L[::25]:
  st[f]=requests.head(B+f,headers=H,timeout=30).status_code
print(st)
