import subprocess,gzip,json,collections,sys
for c in [["python","scripts/sipen.py","--forzar"],["python","scripts/bancos_eeff.py","--forzar"]]:
  r=subprocess.run(c,capture_output=True,text=True,timeout=1500);print(r.stdout[-1500:],r.stderr[-800:])
sys.path.insert(0,"scripts");import supa
supa.bajar_archivo("sipen.json.gz","/tmp/p.gz");D=json.loads(gzip.decompress(open("/tmp/p.gz","rb").read()))
print(collections.Counter(a["g"] for a in D["archivos"] if a["g"].startswith("Estados")))
print([(g["id"],g["n"],g["series"][0]["u"]) for g in D["grupos"] if "cotizante" in g["n"].lower() or "afiliado" in g["n"].lower()][:30])
