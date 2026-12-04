import subprocess,sys,site,os;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");os.makedirs("data/out",exist_ok=True)
import dgii as M
F=M.Fuente(None);L=[]
for sec,ruta in M.PAGINAS:
  try:
    for h,t in M.enlaces(F.pagina(ruta)):L.append((h,t))
  except Exception as e:print("x",ruta,e)
G=M.boletines(F,L)
for g in G:
  if "automoviles" in M.sin(g["n"]) and "marca" in M.sin(g["n"]):
    print([(s["n"],s["lv"]) for s in g["series"]]);print(g.get("nota"))
    for s in g["series"]:
      if s["n"].startswith(("Europeos","Total","Alemanes")):print(s["n"],list(zip(s["p"],s["v"])))
env=dict(os.environ,PYTHONPATH=site.getusersitepackages())
r=subprocess.run([sys.executable,"scripts/dgii.py","--forzar"],capture_output=True,text=True,env=env);print(r.stdout[-300:])
