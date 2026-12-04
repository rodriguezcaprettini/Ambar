import sys,site,subprocess,os,re;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pandas","xlrd","bs4"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True);env={**os.environ,"PYTHONPATH":site.getusersitepackages()}
r=subprocess.run([sys.executable,"scripts/externo.py","--forzar"],capture_output=True,text=True,timeout=1500,env=env)
print("\n".join(l for l in r.stdout.splitlines() if re.search("Subido|deudap|Falló|error",l,re.I))[-1500:],r.stderr[-600:])
