import subprocess,sys,site,io,re,urllib.parse,random
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","pdfplumber","openpyxl"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm
micm.S.headers.update(micm.UA)
L=[h for u in micm.GN_PAGS for h in micm.paginas(u) if h.lower().endswith(".pdf")]
random.seed(3);ok=0
for h in random.sample(L,8):
  r=micm.aviso_gn(micm.bajar(h),h);ok+=bool(r);print(bool(r),r and r["f"],r and r["p"].get("pvp"),h[-55:])
t=micm.S.get(micm.AV_PAG,timeout=60).text
for enl,txt in re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S):
  if not re.search(r"2009|2013|2016|2021",txt): continue
  s,F=micm.sp_archivos(enl);F=[f for f in F if micm.es_gn(f) and f.lower().endswith(".pdf")]
  for f in random.sample(F,min(3,len(F))):
    b=s.get(f"{micm.SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(f)}')/$value",timeout=90).content
    r=micm.aviso_gn(b,"sp:"+f);print(bool(r),r and r["f"],r and r["p"].get("pvp"),f[-60:])
