import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","requests"]);sys.path.append(site.getusersitepackages())
import requests,io,openpyxl,xlrd
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for u in ["https://cdn.bancentral.gov.do/documents/certificados_inversion_ti.xls",B+"Reporto-Plazos-BCRD.xlsx",B+"valores_circulacion.xlsx",B+"valores_circulacion_serie_historica.xls",B+"valores_inversionistas_tipodeplazos.xlsx",B+"valores_promedio_plazos.xlsx",B+"valores_vencimientos.xls"]:
  r=requests.get(u,headers=H,timeout=60);print("\n=====",u.rsplit("/",1)[1],r.status_code,len(r.content))
  try:
    if u.endswith("xlsx"):
      wb=openpyxl.load_workbook(io.BytesIO(r.content),read_only=True,data_only=True)
      for ws in wb.worksheets[:6]:
        R=[[c for c in row if c is not None] for row in ws.iter_rows(values_only=True)];R=[x for x in R if x]
        print("--",ws.title,len(R));[print("  ",x[:9]) for x in R[:9]];print("  ...",R[-2:] if R else "")
    else:
      wb=xlrd.open_workbook(file_contents=r.content)
      for sh in wb.sheets()[:6]:
        R=[[c for c in sh.row_values(i) if c not in ("",None)] for i in range(sh.nrows)];R=[x for x in R if x]
        print("--",sh.name,len(R));[print("  ",x[:9]) for x in R[:9]];print("  ...",R[-2:] if R else "")
  except Exception as e: print("ERR",e)
