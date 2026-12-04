import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import bc_omab,traceback
try:
  g=bc_omab.inversionistas();print(g and [(s["n"],s["p"][:3],s["p"][-3:],s["v"][-2:]) for s in g["series"]])
except Exception: traceback.print_exc()
for k in ("vcih","vci"):
  for name,R in bc_omab.filas(k):
    for i,r in enumerate(R[:14]): print(k,i,r[:6])
