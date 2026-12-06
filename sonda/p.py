import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");sys.path.insert(0,"sonda")
import warnings;warnings.filterwarnings("ignore")
sys.argv=["x","--forzar"]
import icdv;print(len(icdv.archivos()))
import viviendas;viviendas.main()
