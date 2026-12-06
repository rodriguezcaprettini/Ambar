import json, urllib.request, urllib.parse, io, sys, subprocess, collections
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"],check=False)
import site; sys.path.append(site.getusersitepackages()); import openpyxl
def get(u, raw=True):
    p=urllib.parse.urlsplit(u); u=urllib.parse.urlunsplit((p.scheme,p.netloc,urllib.parse.quote(p.path),p.query,p.fragment))
    r=urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0 (Ambar terminal; datos abiertos)"})
    with urllib.request.urlopen(r, timeout=60) as f: b=f.read()
    return b if raw else json.loads(b)
r=get("https://datos.gob.do/api/3/action/package_search?fq=organization:oficina-nacional-de-estadistica&rows=50",False)["result"]["results"]
for p in r:
    x=[q for q in p["resources"] if (q.get("format") or "").upper()=="XLSX"][0]
    print("\n######", p["name"])
    try:
        wb=openpyxl.load_workbook(io.BytesIO(get(x["url"])),read_only=True,data_only=True)
        for ws in wb.worksheets:
            R=[r for r in ws.iter_rows(values_only=True) if any(c not in (None,"") for c in r)]
            print(" hoja",ws.title,"filas",len(R),"cab",R[0])
            nc=len(R[0])
            for j in range(nc):
                vals=[r[j] for r in R[1:] if j<len(r)]
                if all(isinstance(v,(int,float)) or v is None for v in vals):
                    nn=[v for v in vals if v is not None]
                    print("   col",j,"num", len(nn), "min",min(nn) if nn else None,"max",max(nn) if nn else None, "dec",sum(1 for v in nn if isinstance(v,float) and v!=int(v)))
                else:
                    c=collections.Counter(str(v) for v in vals); print("   col",j,"txt",len(c),"distintos:",list(c.items())[:70])
    except Exception as e: print("ERR",e)
