import sys,os,subprocess,gzip
sys.path.insert(0,"scripts");import supa
os.makedirs("/tmp/d/ops",exist_ok=True)
def baja(n,dest):
    r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/{n}")
    if r.status_code!=200: print("no se pudo bajar",n,r.status_code); return False
    b=r.content
    if b[:2]==b"\x1f\x8b": b=gzip.decompress(b)
    open(dest,"wb").write(b); return True
baja("data.json","/tmp/d/data.json")
n=0
for a in (2023,2024,2025,2026,2027):
    for m in range(1,13):
        k=f"{a}-{m:02d}.json"
        if a in (2023,2024,2027) and m not in (1,6,12): continue
        if baja("ops/"+k,"/tmp/d/ops/"+k): n+=1
print("archivos de operaciones:",n)
for c in (["python3","sonda/cmt_analisis.py","/tmp/d"],["node","sonda/cmt_sim.js","sonda/cmt_bloques.js","/tmp/d"]):
    r=subprocess.run(c,capture_output=True,text=True); print(r.stdout); print(r.stderr[-1500:])
