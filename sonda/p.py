import subprocess,sys,site,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests"]);sys.path.append(site.getusersitepackages())
sys.argv=["micm.py","--no-subir"];sys.path.insert(0,"sonda")
import micm;micm.main()
M=json.load(open("data/out/micm.json"))
print(json.dumps(M["semana"],ensure_ascii=False)[:1500])
for g in M["grupos"]:
  print("\n##",g["id"],g["n"],len(g["series"]))
  for s in g["series"][:12]: print("  ",s["id"],"|",s["n"],"|",s["u"],s["lv"],s["p"][0],s["p"][-1],s["v"][-3:])
print(len(M["archivos"]),M["archivos"][:3])
