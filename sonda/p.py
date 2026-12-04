import subprocess,sys,os
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber","beautifulsoup4","pandas","xlrd"])
os.makedirs("data",exist_ok=True)
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True)
print([l for l in r.stdout.splitlines() if "dc_e5dbe712" in l or "Subido" in l]);print(r.stderr[-1500:])
