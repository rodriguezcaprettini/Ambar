import subprocess,sys,os;os.makedirs("data",exist_ok=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"])
r=subprocess.run([sys.executable,"scripts/sipen.py","--forzar"],capture_output=True,text=True,timeout=1700);print(r.stdout[-300:],r.stderr[-500:])
