import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","bs4","pdfplumber","pandas","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
import re,requests,io;sys.path.insert(0,"scripts")
from bcrd_archivos import lista
A=lista("2598");print(len(A));[print(" ",a.get("t"),"|",a.get("u")) for a in A[:80]]
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
import pdfplumber
for q in ["2026/03Informe de la Deuda Pública de la RD Septiembre.pdf","2026/02Informe de la Deuda Pública de la RD Junio.pdf"]:
  u="https://www.creditopublico.gob.do/Content/publicaciones/informes_trimestrales/"+q
  r=requests.get(u,headers=H,timeout=90);print("##",q,r.status_code,r.headers.get("content-type"),len(r.content))
  if r.content[:4]==b"%PDF":
    with pdfplumber.open(io.BytesIO(r.content)) as P:
      for i,pg in enumerate(P.pages):
        t=pg.extract_text() or ""
        if re.search(r"DO100\d{7}",t):print("PAG",i);print(t[:2500]);break
    break
