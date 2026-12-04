import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber","beautifulsoup4","pandas"])
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True)
print(r.stdout[-3000:]);print(r.stderr[-2000:])
