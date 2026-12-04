import requests,io,subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"]);sys.path.append(site.getusersitepackages())
import openpyxl
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for f in ["colocacion-rf.xlsx","colocacion-rv.xlsx","custodia-por-emisor.xlsx"]:
  wb=openpyxl.load_workbook(io.BytesIO(requests.get("https://deepblue.simv.gob.do/api/reports/"+f,headers=H,timeout=60).content),read_only=True,data_only=True)
  for ws in wb.worksheets:
    R=list(ws.iter_rows(values_only=True));print("###",f,ws.title,len(R))
    for r in R[:12]:print("  ",[c for c in r][:16])
    print("  ...");[print("  ",r[:16]) for r in R[-3:]]
