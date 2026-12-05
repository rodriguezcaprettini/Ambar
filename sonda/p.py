import subprocess,sys,site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");sys.path.insert(0,"sonda")
sys.argv=["x","--forzar"]
import tulugar;tulugar.main()
import viviendas;viviendas.main()
