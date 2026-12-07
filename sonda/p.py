import io,os,re,sys,subprocess
subprocess.run([sys.executable,"-m","pip","install","-q","pdfplumber","requests"],check=True)
import site,importlib;sys.path.append(site.getusersitepackages());importlib.invalidate_caches()
import pdfplumber
sys.path.insert(0,"scripts");import supa
r=supa.pedir("POST",f"object/list/{supa.BUCKET}",json={"prefix":"incoming/one/roe","limit":100},extra={"content-type":"application/json"})
W={"2025-1":[64],"2025-2":[67,68],"2026-1":[68,69]}
os.makedirs("sonda/roe",exist_ok=True)
for o in r.json():
    n=o["name"]
    if not n.endswith(".pdf"): continue
    for k,ps in W.items():
        if k in n:
            b=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/incoming/one/roe/{n}").content
            with pdfplumber.open(io.BytesIO(b)) as pdf:
                for p in ps:
                    pg=pdf.pages[p-1]
                    im=pg.to_image(resolution=230).original.convert("RGB")
                    w,h=im.size
                    for j,(a,b2) in enumerate([(0.05,0.55),(0.45,0.95)]):
                        f=f"sonda/roe/{k.strip('-')}_p{p}_h{j}.jpg"; im.crop((0,int(h*a),w,int(h*b2))).save(f,quality=82); print(f,os.path.getsize(f))
