import subprocess,sys,site,io,re,urllib.parse
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm,pdfplumber
t=micm.S.get(micm.AV_PAG,timeout=60).text
for enl,txt in re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S):
  if not re.search(r"2012|2005|2014",txt): continue
  s,F=micm.sp_archivos(enl);F=[f for f in F if f.lower().endswith(".pdf") and not micm.es_gn(f)]
  f=F[len(F)//2];b=s.get(f"{micm.SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(f)}')/$value",timeout=90).content
  with pdfplumber.open(io.BytesIO(b)) as pdf:
    print("\n####",f[-60:],len(b),len(pdf.pages));print((pdf.pages[0].extract_text(x_tolerance=6) or "")[:2200])
