import subprocess,sys,site,re,urllib.parse
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","openpyxl","xlrd","pdfplumber","beautifulsoup4"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import dgii
F=dgii.Fuente(False);L=[]
for sec,ruta in dgii.PAGINAS:
  try: L+=dgii.enlaces(F.pagina(ruta))
  except Exception as e: pass
for y in ("2024","2025"):
  h=[h for h,_ in L if re.search(r"ParqueVehicular%s\.zip$"%y,urllib.parse.unquote(h))][0]
  for wb in F.zip_xlsx(h):
    for ws in wb.worksheets:
      R=[[c for c in r] for r in ws.iter_rows(values_only=True)]
      txt=" ".join(str(c) for r in R[:8] for c in r if c)
      if re.search(r"(?i)autom[oó]vil",txt) and re.search(r"(?i)marca",txt):
        for r in R:
          if ws.title=="2.10.2" and any(isinstance(c,str) and re.search(r"(?i)^\s*\d/|incluye|otros",c) for c in r): print(y,[c for c in r if c not in (None,"")][:3])
