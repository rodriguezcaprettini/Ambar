import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
import sys,re;sys.path.insert(0,"scripts")
import dgii as M
F=M.Fuente(None);L=[]
for sec,ruta in M.PAGINAS:
  try:
    for h,t in M.enlaces(F.pagina(ruta)):L.append((h,t))
  except Exception as e:print("x",ruta,e)
print([h for h,_ in L if "ParqueVehicular" in h])
G=M.boletines(F,L)
for g in G:
  if "carga" in M.sin(g["n"]) and "marca" in M.sin(g["n"]):
    print(g["n"])
    for s in g["series"]:
      if s["n"] in ("Total","Japoneses (subtotal)","Porsche"):print(s["n"],s.get("p"),s.get("v"))
