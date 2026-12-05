import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import indice_series,contextlib,io
b=io.StringIO()
with contextlib.redirect_stdout(b): indice_series.main()
print(open("indice_series.json",encoding="utf-8").read())
