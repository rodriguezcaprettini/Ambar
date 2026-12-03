import sys,site,subprocess,io,re,collections,zipfile;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","pdfplumber","requests"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"scripts");import dgii,requests,pdfplumber,urllib.parse
F=dgii.Fuente()
for sec,ruta in dgii.PAGINAS:
  try:L=dgii.enlaces(F.pagina(ruta))
  except Exception as e:print("ERR",sec,e);continue
  ex=collections.Counter(h.rsplit(".",1)[-1].lower() for h,_ in L)
  # nombres "familia" sin años
  fam=collections.Counter(re.sub(r"(19|20)\d\d|\d+","#",urllib.parse.unquote(h.rsplit("/",1)[-1])) for h,_ in L)
  print("##",sec,len(L),dict(ex));[print("   ",n,c) for n,c in fam.most_common(25)]
  if "vehic" in sec.lower():
    for h,t in L[:60]:print("  V",urllib.parse.unquote(h)[-90:],"|",t[:60])
r=requests.get("https://cdn.bancentral.gov.do/documents/institucional/documents/balance_general2025.pdf",headers={"User-Agent":"Mozilla/5.0"},timeout=90)
with pdfplumber.open(io.BytesIO(r.content)) as P:
  print("BCPAGES",len(P.pages));print(P.pages[0].extract_text()[:3500]);print("----P2");print(P.pages[1].extract_text()[:1500] if len(P.pages)>1 else "")
