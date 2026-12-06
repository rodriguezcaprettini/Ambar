import urllib.request, re, io, sys, subprocess, zipfile
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","xlrd"],check=False)
import site; sys.path.append(site.getusersitepackages())
B="https://www.catastro.gob.do/transparencia/index.php/datos-abiertos/category/547-indice-de-precios"
def get(u):
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=60) as f: return f.status, dict(f.headers), f.read()
L=[]
for q in ["","?start=20","?start=40"]:
    try:
        s,h,b=get(B+q); t=b.decode("utf-8","replace")
        if q=="": print("HTTP",s,h.get("Server"),len(t))
        for m in re.finditer(r'href="([^"]*download=(\d+):([^"]*))"',t):
            # título cercano
            i=m.start(); ctx=re.sub(r"<[^>]+>"," ",t[max(0,i-900):i]); ctx=re.sub(r"\s+"," ",ctx)[-160:]
            L.append((m.group(2),m.group(3),ctx))
    except Exception as e: print("ERR pag",q,e)
seen=set()
for i,sl,c in L:
    if i in seen: continue
    seen.add(i); print(i,sl,"|",c)
print("TOTAL",len(seen))
ids=sorted(seen,key=int)
for i in ids[:3]+ids[-2:]:
    try:
        s,h,b=get(B+"?download="+i+":x")
        print("\n== id",i,s,h.get("Content-Type"),h.get("Content-Disposition"),len(b),b[:8])
        if b[:2]==b"PK":
            z=zipfile.ZipFile(io.BytesIO(b)); print("  zip:",z.namelist()[:6])
            if any(n.startswith("xl/") for n in z.namelist()):
                import openpyxl; wb=openpyxl.load_workbook(io.BytesIO(b),read_only=True,data_only=True)
                for ws in wb.worksheets[:3]:
                    R=[r for r in ws.iter_rows(values_only=True) if any(c not in (None,"") for c in r)]; print("  hoja",ws.title,len(R))
                    for r in R[:10]+R[-3:]: print("    ",r[:10])
        elif b[:4]==b"%PDF": print("  PDF")
        elif b[:8].startswith(b"\xd0\xcf"):
            import xlrd; wb=xlrd.open_workbook(file_contents=b)
            for sh in wb.sheets()[:3]:
                print("  hoja",sh.name,sh.nrows)
                for r in list(range(min(10,sh.nrows)))+list(range(max(0,sh.nrows-3),sh.nrows)): print("    ",sh.row_values(r)[:10])
        else: print("  texto:",b[:600].decode("utf-8","replace"))
    except Exception as e: print("ERR",i,e)
