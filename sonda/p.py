import subprocess,sys,site,os;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.makedirs("data/out",exist_ok=True)
env=dict(os.environ,PYTHONPATH=site.getusersitepackages())
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True,env=env);print(r.stdout[-1500:],r.stderr[-800:])
