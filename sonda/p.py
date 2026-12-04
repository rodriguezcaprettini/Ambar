import subprocess,sys,site,io,re
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm,pdfplumber
b=micm.bajar("https://micm.gob.do/wp-content/uploads/2026/10/AVISO-PRE.-SEM.CORTE-24-30-OCT-DE-2026.pdf")
with pdfplumber.open(io.BytesIO(b)) as pdf:
  for pg in pdf.pages:
    for xt in (6,):
      print("### xt",xt);print(pg.extract_text(x_tolerance=xt,y_tolerance=3))
    W=pg.extract_words(x_tolerance=6)
    print([ (w["text"],round(w["x0"]),round(w["top"])) for w in W if re.match(r"^\(?[\d.,]+\)?$",w["text"])][:80])
