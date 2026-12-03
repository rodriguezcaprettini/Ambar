import subprocess,gzip,json,collections,sys,os;os.makedirs("data",exist_ok=True)
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber"])
r=subprocess.run([sys.executable,"scripts/sipen.py","--forzar"],capture_output=True,text=True,timeout=1700);print(r.stdout[-1200:],r.stderr[-800:])
sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("sipen.json.gz","/tmp/p.gz");D=json.loads(gzip.decompress(open("/tmp/p.gz","rb").read()))
print(collections.Counter(a["g"] for a in D["archivos"] if a["g"].startswith("Estados")))
O=[a for a in D["archivos"] if "Otras" in a["g"]];print([(a["t"][:90],a["u"][-60:]) for a in O[:15]])
g=[g for g in D["grupos"] if g["id"]=="cotizantes_por_afp"]
if g:print([(s["n"],s["u"],s["v"][-3:]) for s in g[0]["series"]])
