import subprocess,sys
r=subprocess.run([sys.executable,"scripts/emisores_docs.py","--forzar"],capture_output=True,text=True);print(r.stdout[-3000:],r.stderr[-1500:])
