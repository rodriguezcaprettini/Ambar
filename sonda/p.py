import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests"]);sys.path.append(site.getusersitepackages())
import requests,io,openpyxl
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["Letras_bc_resultados.xlsx","notas_resultados.xlsx"]:
  r=requests.get(B+f,headers=H,timeout=60);wb=openpyxl.load_workbook(io.BytesIO(r.content),data_only=True)
  for ws in wb.worksheets:
    for i,row in enumerate(ws.iter_rows(values_only=True)):
      x=[(j,c) for j,c in enumerate(row) if c not in (None,"")]
      if x and i<40: print(f[:5],i,x[:16])
