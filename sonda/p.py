import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts")
import dgii as M
F=M.Fuente(None);L=[]
for sec,ruta in M.PAGINAS:
  try:
    for h,t in M.enlaces(F.pagina(ruta)):L.append((h,t))
  except Exception as e:print("x",ruta,e)
G=M.boletines(F,L)
for g in G:
  if "marca" in M.sin(g["n"]):
    print("G",g["n"]);print("  ",[(s["n"],s["lv"]) for s in g["series"]])
    for s in g["series"]:
      if s["n"] in ("Total","Japoneses (subtotal)"):print("  ",s["n"],list(zip(s.get("p"),s.get("v"))))
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True);print(r.stdout[-800:],r.stderr[-800:])
