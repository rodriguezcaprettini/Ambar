import subprocess,sys,site,io,re,urllib.parse,random
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm,pdfplumber
micm.S.headers.update(micm.UA)
L=[h for u in micm.GN_PAGS for h in micm.paginas(u) if h.lower().endswith(".pdf")]
print(len(L))
def show(b,tag):
  with pdfplumber.open(io.BytesIO(b)) as pdf: t="\n".join(pg.extract_text(x_tolerance=6) or "" for pg in pdf.pages)
  print("\n####",tag);print(t[:1800])
show(micm.bajar(L[0]),L[0][-60:]); show(micm.bajar(L[-1]),L[-1][-60:])
t=micm.S.get(micm.GN_PAG,timeout=60).text
c=re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S)
print(len(c),[re.sub(r"<[^>]+>|\s+"," ",x[1]).strip()[-30:] for x in c][:5])
for enl,txt in c:
  if not re.search(r"2012|2018",txt): continue
  s,F=micm.sp_archivos(enl);F=[f for f in F if micm.es_gn(f)];print(len(F))
  if F:
    f=F[len(F)//2];b=s.get(f"{micm.SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(f)}')/$value",timeout=90).content;show(b,f[-60:])
