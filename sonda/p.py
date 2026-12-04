import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pandas"]);sys.path.append(site.getusersitepackages())
import requests,io,pandas as pd
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
B="https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/"
for f in ["valores_vencimientos.xls","notas_resultados.xlsx"]:
  r=requests.get(B+f,headers=H,timeout=90);print("##",f,r.status_code,len(r.content))
  X=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
  for k,df in X.items():
    print("== hoja",k,df.shape);print(df.dropna(how="all").head(25).to_string(max_colwidth=22)[:3500]);print(df.dropna(how="all").tail(5).to_string(max_colwidth=22)[:1500])
