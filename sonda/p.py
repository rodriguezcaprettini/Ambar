import subprocess,sys,re,io
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"])
import site;sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import sipen,requests,openpyxl
S=requests.Session();S.headers.update(sipen.UA);B=sipen.B
pag=lambda r: sipen.enlaces(S.get(B+r if r.startswith("/") else r,timeout=90).text)
an=[h for h,t in pag(sipen.FONDOS) if h.endswith("2026")]
L=[(hh,t) for hh,t in pag(an[0]) if "/descarga/" in hh and hh.endswith(".xlsx")]
for hh,t in L: print("LIBRO",t[:80])
for hh,t in L:
  if not re.search(r"octubre|10",t.lower()) and len(L)>1: pass
for hh,t in [x for x in L if re.search(r"Composici|Tasa de Inter",x[1])]:
  wb=openpyxl.load_workbook(io.BytesIO(S.get(hh,timeout=120).content),read_only=True,data_only=True)
  print("==",t)
  for ws in wb.worksheets:
    R=[list(r) for r in ws.iter_rows(values_only=True)]
    for i,r in enumerate(R):
      if any("bonao" in sipen.sin(c) for c in r if isinstance(c,str)):
        print("HOJA",ws.title,"fila",i)
        for k in range(max(0,i-60),i):
          if R[k] and isinstance(R[k][0],str) and R[k][0]==R[k][0].lstrip() and R[k][0].strip(): last=(k,R[k][0])
        print(" sector:",last)
        hdr=[x for x in R if any(isinstance(c,str) and "total" in sipen.sin(c) for c in x[1:])][:1]
        print(" enc:",[c for c in (hdr[0] if hdr else []) if c not in (None,"")][:20])
        if ws.title in ("Septiembre","Octubre"):
          for k in range(0,8): print(" R",k,[(j,c) for j,c in enumerate(R[k]) if c not in (None,"")][:40])
          for k in range(i-2,i+5): print(" F",k,repr(R[k][0]),[(j,c) for j,c in enumerate(R[k]) if j in (1,10,42,46) and c not in (None,"")])
