import sys,site,subprocess,io,re,collections;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","bs4","pandas","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts")
from bcrd_archivos import lista
A=lista("2564-balance-general")
print(len(A));[print(a) for a in A[:40]]
import requests,pandas as pd
UA={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
for a in A[:3]:
  u=a.get("u") if isinstance(a,dict) else a[0]
  try:
    r=requests.get(u,headers=UA,timeout=90);X=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
    for k,df in list(X.items())[:3]:
      print("==",u[-50:],k,df.shape);print(df.iloc[:40,:8].to_string()[:3500])
  except Exception as e:print("ERR",u,e)
import dgii
