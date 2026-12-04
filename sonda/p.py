import subprocess,sys
r=subprocess.run([sys.executable,"scripts/emisores_docs.py","--no-subir"]+[c for c in __import__("re").findall(r'"(SAFI:[a-z_]+)"',open("scripts/emisores_docs.py").read())],capture_output=True,text=True);print(r.stdout[-4000:],r.stderr[-1500:])
