import subprocess,sys,site,json,os,collections,gzip,random
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","openpyxl","requests","pdfplumber"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import micm
micm.S.headers.update(micm.UA)
# muestra de cada época
L=[]
for u in micm.CMB_PAGS: L+= [(h,None) for h in micm.paginas(u) if h.lower().endswith(".pdf") and not micm.es_gn(h)]
import re,urllib.parse
t=micm.S.get(micm.AV_PAG,timeout=60).text
for enl,txt in re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S):
  s,F=micm.sp_archivos(enl);F=[f for f in F if f.lower().endswith(".pdf") and not micm.es_gn(f)]
  random.seed(1);L+=[("sp:"+f,s) for f in random.sample(F,min(4,len(F)))]
random.seed(2);web=[x for x in L if x[1] is None];L=random.sample(web,min(12,len(web)))+[x for x in L if x[1]]
ok=collections.Counter();tot=collections.Counter();malo=[]
for h,s in L:
  y=re.search(r"(20\d\d)",h);y=y.group(1) if y else "?"
  tot[y]+=1
  try:
    b=s.get(f"{micm.SP}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(h[3:])}')/$value",timeout=90).content if h.startswith("sp:") else micm.bajar(h)
    r=micm.aviso_pdf(b,h)
  except Exception as e: r=None
  if r: ok[y]+=1;print("OK",y,r["f"],len(r["p"]),r["tc"],h[-50:])
  else: malo.append(h)
print(sorted(tot.items()));print(sorted(ok.items()));print("\n".join(malo[:20]))
