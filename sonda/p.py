import sys,subprocess
subprocess.run([sys.executable,"-m","pip","install","-q","pandas","openpyxl","xlrd","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
sys.path.insert(0,"scripts");sys.path.insert(0,"sonda")
import runpy,warnings;warnings.filterwarnings("ignore")
sys.argv=["roe.py"];runpy.run_path("sonda/roe.py",run_name="__main__")
