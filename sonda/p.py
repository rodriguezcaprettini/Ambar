import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import bc_omab,json
G,H=bc_omab.subastas({})
for t,d in H.items():
  for f,r in d.items(): print(t,f,r["conv"],r["tot"]);[print("   ",x) for x in r["x"]]
for g in G:
  print("##",g["id"],g["n"]);[print("   ",s["n"],s["p"],s["v"]) for s in g["series"]]
