import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
import requests,io,openpyxl,pdfplumber
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["Letras_bc_resultados.xlsx","notas_resultados.xlsx","Compra_de_titulos_resultados.xlsx"]:
  r=requests.get(B+f,headers=H,timeout=60);print("\n=====",f,r.status_code,len(r.content))
  wb=openpyxl.load_workbook(io.BytesIO(r.content),data_only=True)
  for ws in wb.worksheets:
    R=[[c for c in row if c is not None] for row in ws.iter_rows(values_only=True)];R=[x for x in R if x]
    print("--",ws.title,len(R),ws.max_column)
    for x in R[:14]: print("  ",x[:14])
    print("  ...");[print("  ",x[:14]) for x in R[-4:]]
for f in ["certificados_especial_resultado.pdf"]:
  r=requests.get(B+f,headers=H,timeout=60);print("\n=====",f,r.status_code,len(r.content))
  with pdfplumber.open(io.BytesIO(r.content)) as pdf: print(len(pdf.pages));print((pdf.pages[0].extract_text() or "")[:1500])
