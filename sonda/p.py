import subprocess,sys,site,json,os,collections
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
os.environ["MICM_MIN"]="5"
sys.argv=["micm.py","--no-subir"];sys.path.insert(0,"sonda")
import micm;micm.main()
M=json.load(open("data/out/micm.json"))
AV=json.loads(__import__("gzip").decompress(open("data/micm_avisos.json.gz","rb").read()))
print("ok",len(AV.get("_urls",[])),"fallo",len(AV.get("_fallo",[])));print("fallos ej",AV.get("_fallo",[])[:8])
F=sorted(k for k in AV if not k.startswith("_"));print("semanas",len(F),F[:3],F[-3:])
print(collections.Counter(a["g"] for a in M["archivos"]))
g=[g for g in M["grupos"] if g["id"]=="cmb_des_gasolina_premium"][0];s=g["series"][0];print(s.get("w0"),len(s["v"]),s["v"][:5])
print(os.path.getsize("data/out/micm.json.gz"))
