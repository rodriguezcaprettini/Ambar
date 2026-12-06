import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");sys.path.insert(0,"sonda")
import warnings;warnings.filterwarnings("ignore")
import icdv
G,u=icdv.grupos()
for g in G: print(g["id"],len(g["series"]),"|",[s["n"] for s in g["series"]])
for a in icdv.archivos(): print("ARCH",a)
