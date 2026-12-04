import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests"]);sys.path.append(site.getusersitepackages())
import requests,io,openpyxl
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["Historico_Subastas_Notas.xlsx","Historico_Subastas_Letras.xlsx","Historico_Notas_detalle.xlsx","Notas_historico_vigentes.xlsx","Historico_Letras_detalle.xlsx","Letras_historico_vigentes.xlsx"]:
  r=requests.get(B+f,headers=H,timeout=60);print("\n=====",f,r.status_code,len(r.content))
  if r.status_code!=200 or r.content[:2]!=b"PK": continue
  wb=openpyxl.load_workbook(io.BytesIO(r.content),read_only=True,data_only=True)
  for ws in wb.worksheets[:4]:
    R=[[c for c in row if c is not None] for row in ws.iter_rows(values_only=True)];R=[x for x in R if x]
    print("--",ws.title,len(R));[print("  ",x[:14]) for x in R[:10]];print("  ...");[print("  ",x[:14]) for x in R[-3:]]
r=requests.get("https://www.bancentral.gov.do/a/d/2712-resultados-notas-del-banco-central",headers=H,timeout=60);print("2712",r.status_code,len(r.text))
