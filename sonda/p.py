import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
import sys,re;sys.path.insert(0,"scripts")
import dgii as M
F=M.Fuente(None);L=[]
for sec,ruta in M.PAGINAS:
  try:
    for h,t in M.enlaces(F.pagina(ruta)):L.append((h,t))
  except Exception as e:print("x",ruta,e)
print([h for h,_ in L if "ParqueVehicular" in h])
import dgii_cuadros as dc
orig=dc.leer_libro
def ll(wb,ed,pub,D,meta):
  print("LIBRO",ed,[ws.title for ws in wb.worksheets][:40])
  if ed>=2025:
    for ws in wb.worksheets:
      try:
        for q in dc.cuadros(ws):
          t=" | ".join(q["tits"])
          print("ED",ed,ws.title,"::",t[:200],"::",q["cols"][:4],"::",q["filas"][:3])
      except Exception as e:print("ERR",ws.title,e)
  return orig(wb,ed,pub,D,meta)
dc.leer_libro=ll
G=M.boletines(F,L)
for g in G:
  if "carga" in M.sin(g["n"]):print("G",g["n"],[ (s["n"],s.get("p",[None])[-1]) for s in g["series"][:2]])
