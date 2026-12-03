import subprocess,sys,shutil
subprocess.run([sys.executable,"-m","pip","install","-q","openpyxl"])
r=subprocess.run([sys.executable,"-W","ignore","scripts/dgii.py","--no-subir"],capture_output=True,text=True)
print(r.stdout[-6000:]);print(r.stderr[-4000:])
try: shutil.copy("data/out/dgii.json","sonda/dgii_out.json")
except Exception as e: print(e)
