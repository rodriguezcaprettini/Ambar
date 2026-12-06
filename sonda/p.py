import sys, subprocess, os, site
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests"],check=False)
sys.path.append(site.getusersitepackages()); os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.argv=["one_datos.py","--no-subir"]; sys.path.insert(0,".")
import one_datos, json; T=one_datos.tablas(); print([(r) for r in T["matr"]["filas"] if "2022" in str(r[2])])
one_datos.main()
M=json.load(open("data/out/one.json"))
for g in M["grupos"]:
    print("\n##",g["id"],"|",g["n"],"|",g.get("nota","")[:200])
    for s in g["series"][:60]: print("  ","  "*s["lv"],s["id"],"|",s["n"][:70],"|",s["p"][0],"→",s["p"][-1],len(s["v"]),"| últ",s["v"][-1])
for fn in (one_datos.g_energia, one_datos.g_pasajeros, one_datos.g_sdss):
    for g in fn():
        print("\n##",g["id"],"|",g["n"],"|",g.get("nota","")[:300])
        for s in g["series"][:25]: print("  ","  "*s["lv"],s["id"],"|",s["n"][:70],"|",s["p"][0],"→",s["p"][-1],len(s["v"]),"| últ",s["v"][-3:])
print("archivos",len(M["archivos"]),M["archivos"][:3])
print("KB",os.path.getsize("data/out/one.json.gz")//1024, "cache KB", os.path.getsize("data/one_cache.json")//1024)
