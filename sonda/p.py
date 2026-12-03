import sys,site,subprocess,io,re,zipfile,urllib.parse;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import dgii,requests,openpyxl
F=dgii.Fuente();L=[]
for sec,ruta in dgii.PAGINAS:
  try:L+=[(h,sec) for h,_ in dgii.enlaces(F.pagina(ruta))]
  except Exception as e:pass
pick=[h for h,s in L if h.lower().endswith(".zip") and re.search(r"ParqueVehicular2025\.zip|ParqueVehicular2026-Rec|BoletinEstadistico2024|Boletin.*2025|Recaudo-mipymes-segun-provincia-2025|Estadisticas-Contribuyentes|Anexos-Informe-RST",urllib.parse.unquote(h),re.I)]
for h in pick[:8]:
  r=requests.get(dgii.B+urllib.parse.quote(h),headers=dgii.UA,timeout=180);z=zipfile.ZipFile(io.BytesIO(r.content))
  print("#####",urllib.parse.unquote(h)[-70:])
  for i in z.infolist()[:40]:
    print("  F",i.filename[:90])
    if i.filename.lower().endswith((".xlsx",".xls")):
      try:
        wb=openpyxl.load_workbook(io.BytesIO(z.read(i)),read_only=True,data_only=True)
        for ws in wb.worksheets[:12]:
          R=[[c for c in r if c not in (None,"")] for r in ws.iter_rows(max_row=14,values_only=True)]
          print("    H",ws.title[:40],"|"," / ".join(str(x[:6])[:110] for x in R if x)[:600])
      except Exception as e:print("    err",e)
