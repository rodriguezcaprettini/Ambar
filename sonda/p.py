import subprocess,sys,site,io,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm,pdfplumber,requests,urllib.parse
for h in ["https://micm.gob.do/wp-content/uploads/2026/10/AVISO-PRE.-SEM.CORTE-24-30-OCT-DE-2026.pdf","https://micm.gob.do/wp-content/uploads/2024/03/AVISO-PRECIOS-COMBUSTIBLES-SEM.CORTE-30-MAR-05-ABRL.-DE-2024-.pdf"]:
  b=micm.bajar(h)
  with pdfplumber.open(io.BytesIO(b)) as pdf: t="\n".join(pg.extract_text() or "" for pg in pdf.pages)
  print("\n####",h[-50:],len(b),len(t));print(t[:2500])
t=requests.get(micm.AV_PAG,headers=micm.UA,timeout=60).text
c=re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S)
e=[x for x in c if "2015" in x[1] or "2019" in x[1]]
for enl,_ in e[:2]:
  s,F=micm.sp_archivos(enl);f=[x for x in F if not micm.es_gn(x)][3]
  b=s.get(f"{micm.SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(f)}')/$value",timeout=90).content
  with pdfplumber.open(io.BytesIO(b)) as pdf: t="\n".join(pg.extract_text() or "" for pg in pdf.pages)
  print("\n####",f[-70:],len(b),len(t));print(t[:2500])
