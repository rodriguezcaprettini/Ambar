import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import bc_omab
G,A=bc_omab.omab()
for g in G:
  print("\n##",g["id"],g["f"],g["n"],len(g["series"]),g.get("nota","")[:80])
  for s in g["series"][:16]: print("  ",s["lv"],s["n"][:60],"|",s["p"][0],"→",s["p"][-1],len(s["p"]),"|",s["v"][-3:])
print(len(A))
