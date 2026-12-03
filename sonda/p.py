import sys,site,subprocess,io,re,zipfile,urllib.parse;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import dgii,requests,openpyxl
F=dgii.Fuente();L=[]
for sec,ruta in dgii.PAGINAS:
  try:L+=[h for h,_ in dgii.enlaces(F.pagina(ruta))]
  except Exception as e:pass
for pat in [r"ParqueVehicular2025\.zip",r"ParqueVehicular2019\.zip",r"BoletinEstadistico2025\.zip"]:
  h=[x for x in L if re.search(pat,urllib.parse.unquote(x))][0]
  z=zipfile.ZipFile(io.BytesIO(requests.get(dgii.B+urllib.parse.quote(h),headers=dgii.UA,timeout=180).content))
  for i in z.infolist():
    if not i.filename.lower().endswith(".xlsx"):continue
    wb=openpyxl.load_workbook(io.BytesIO(z.read(i)),read_only=True,data_only=True)
    print("#####",pat,len(wb.worksheets))
    for ws in wb.worksheets:
      R=[[c for c in r if c not in (None,"")] for r in ws.iter_rows(max_row=12,values_only=True)]
      tit=[str(x[0])[:70] for x in R if x and isinstance(x[0],str) and re.search(r"(?i)cuadro|seg[uú]n|por |recaud|parque|cantidad",str(x[0]))][:3]
      print(" ",ws.title[:30],"|",ws.max_row,"x",ws.max_column,"|"," // ".join(tit))
