import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pandas","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
import requests,io,pandas as pd,time
B="https://cdn.bancentral.gov.do/documents/estadisticas/mercado-cambiario/documents/"
for f in ("TASA_DOLAR_MAYORISTA_MC.xlsx","VOLUMENES_USD_PLATAFORMA_MC.xlsx"):
    r=requests.get(B+f,params={"v":time.time_ns()},headers={"User-Agent":"Mozilla/5.0 Ambar/1.0"},timeout=90);print(f,r.status_code,len(r.content),r.headers.get("last-modified"))
    if r.status_code!=200: continue
    for k,df in pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None).items():
        print("HOJA",k,df.shape);print(df.head(14).to_string(max_colwidth=40));print("...");print(df.tail(6).to_string(max_colwidth=40))
