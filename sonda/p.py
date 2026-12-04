import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","requests"]);sys.path.append(site.getusersitepackages())
import requests,io,openpyxl,xlrd
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
r=requests.get(B+"valores_circulacion.xlsx",headers=H,timeout=60);wb=openpyxl.load_workbook(io.BytesIO(r.content),data_only=True)
for ws in wb.worksheets:
  print("##",ws.title,ws.max_row,ws.max_column)
  for row in ws.iter_rows(values_only=True):
    x=[c for c in row if c is not None]
    if x: print("  ",x[:22])
r=requests.get(B+"valores_circulacion_serie_historica.xls",headers=H,timeout=60);wb=xlrd.open_workbook(file_contents=r.content)
print([ (s.name,s.nrows,s.ncols) for s in wb.sheets()])
for sh in wb.sheets()[:2]:
  for i in range(min(sh.nrows,30)):
    x=[c for c in sh.row_values(i) if c not in ("",None)]
    if x: print("  ",sh.name[:10],x[:16])
r=requests.get("https://cdn.bancentral.gov.do/documents/certificados_inversion_ti.xls",headers=H,timeout=60);sh=xlrd.open_workbook(file_contents=r.content).sheets()[0]
for i in range(sh.nrows):
  x=[c for c in sh.row_values(i) if c not in ("",None)]
  if x: print("  TI",x[:14])
r=requests.get(B+"valores_promedio_plazos.xlsx",headers=H,timeout=60);wb=openpyxl.load_workbook(io.BytesIO(r.content),read_only=True,data_only=True)
print([ws.title for ws in wb.worksheets])
for ws in wb.worksheets:
  R=[[c for c in row if c is not None] for row in ws.iter_rows(values_only=True)];R=[x for x in R if x]
  print("##",ws.title,len(R));[print("  ",x) for x in R[:6]+R[-6:]]
