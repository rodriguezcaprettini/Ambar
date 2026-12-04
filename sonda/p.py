import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber"]);sys.path.append(site.getusersitepackages())
import requests,io,pdfplumber
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["Caracteristicas_Emisiones_Notas.pdf","Caracteristicas_Emisiones_CIE.pdf","Caracteristicas_Emisiones_Letras.pdf"]:
  r=requests.get(B+f,headers=H,timeout=90);print("##",f,r.status_code,len(r.content))
  with pdfplumber.open(io.BytesIO(r.content)) as P:
    print("pags",len(P.pages));t=P.pages[0].extract_text() or "";print(t[:1800]);print("...");print((P.pages[-1].extract_text() or "")[-600:])
