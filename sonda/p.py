import subprocess,sys,site,gzip,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
sys.argv=["x","--no-subir"];sys.path.insert(0,"sonda")
import tulugar;tulugar.main()
o=json.loads(gzip.decompress(open("data/out/inmob.json.gz","rb").read()))
F=o["foto"];print("PAIS",F["pais"]);print("CIU",[(c["n"],c["slug"],c["m2"],c["anun"]) for c in F["ciudades"]])
print("BAR",[(b["n"],b["cslug"],b["m2"],b["anun"]) for b in F["barrios"] if b["m2"]][:40])
print("TIPOS",F["tipos"]);print("DORM",F["dorm"])
for g in o["grupos"]: print(g["id"],[(s["n"],s["v"][-1]) for s in g["series"]][:12])
