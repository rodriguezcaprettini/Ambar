import sys,site,subprocess,os,re;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber","pandas","xlrd","bs4"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True);env={**os.environ,"PYTHONPATH":site.getusersitepackages()}
for c in (["scripts/monetario.py","--forzar"],["scripts/dgii.py","--forzar"]):
  r=subprocess.run([sys.executable]+c,capture_output=True,text=True,timeout=2400,env=env)
  print(c[0],"\n".join(l for l in r.stdout.splitlines() if re.search("Subido|bcbal|Balance BCRD 20(09|26)|Falló|dc_",l))[-2500:],r.stderr[-800:])
