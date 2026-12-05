import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");sys.path.insert(0,"sonda")
import warnings;warnings.filterwarnings("ignore")
import icdv
G,u=icdv.grupos();print(u)
for g in G: print(g["id"],len(g["series"]),g["series"][0]["p"][0],"→",g["series"][0]["p"][-1],[(s["n"][:30],s["v"][-13],s["v"][-1]) for s in g["series"][:5]])
print([s["n"] for s in G[-1]["series"]])
sys.argv=["x","--forzar"]
import viviendas;viviendas.main()
