import subprocess,sys,site,os,base64;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"]);sys.path.append(site.getusersitepackages())
os.makedirs("data",exist_ok=True)
subprocess.run([sys.executable,"scripts/simv.py","--no-subir"],capture_output=True,text=True,timeout=900,env={**os.environ,"PYTHONPATH":site.getusersitepackages()})
print(base64.b64encode(open("data/out/simv.json.gz","rb").read()).decode())
