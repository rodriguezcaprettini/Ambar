import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber","requests","openpyxl","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda");import bc_omab,requests,collections
H=bc_omab.notas_hist();print("notas subastas",len(H),min(H),max(H));k=max(H);print(H[k]["x"][:2])
L=[l.strip() for l in open(bc_omab.HIST_LETRAS) if l.strip() and not l.startswith("#")]
ok=collections.Counter();tot=collections.Counter();bad=[]
for nom in L[::13]:
  r=requests.get(bc_omab.B+nom,headers=bc_omab.UA,timeout=60)
  y=nom[-8:-4] if nom[-8:-6]=="20" else "20"+nom[-6:-4]
  tot[y]+=1
  if r.status_code!=200: bad.append((nom,r.status_code));continue
  try: x=bc_omab.letras_pdf(r.content,nom)
  except Exception as e: x=None;bad.append((nom,str(e)[:40]))
  if x and any(z["adj"] for z in x["x"]): ok[y]+=1;print("OK",nom,x["f"],len(x["conv"]),[(z["dias"],round(z["rec"],1),round(z["adj"],1),z["rp"],z["rc"]) for z in x["x"]][:3],x["tot"])
  else: bad.append((nom,"sin adj" if x else "None"))
print(sorted(tot.items()));print(sorted(ok.items()));print(bad)
