import subprocess,sys,site,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.argv=["micm.py","--no-subir"];sys.path.insert(0,"sonda")
import micm;micm.main()
M=json.load(open("data/out/micm.json"))
print(json.dumps(M["semana"],ensure_ascii=False)[:900])
for g in M["grupos"]:
  print("\n##",g["id"],g["n"],len(g["series"]),g.get("vig",""))
  for s in g["series"][:6]: print("  ",s["id"],"|",s["n"],"|",s["p"][-3:],s["v"][-3:])
print([ (a["g"],a["t"]) for a in M["archivos"]][:30])
