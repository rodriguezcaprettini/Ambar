import subprocess
print(subprocess.run(["python","scripts/bancos_eeff.py","--forzar"],capture_output=True,text=True,timeout=900).stdout[-3500:])
