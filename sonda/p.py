import sys,site,subprocess,io;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","pdfplumber"]);sys.path.append(site.getusersitepackages())
import requests,pdfplumber
for y in ["2025","2018","2010","2003",""]:
  u=f"https://cdn.bancentral.gov.do/documents/institucional/documents/balance_general{y}.pdf"
  if y and int(y)<2019 and y!="": u=u.replace("institucional","Institucional")
  r=requests.get(u,headers={"User-Agent":"Mozilla/5.0"},timeout=90)
  with pdfplumber.open(io.BytesIO(r.content)) as P:
    print("#####",y,len(P.pages))
    for pg in P.pages[:2]:
      t=pg.extract_text() or "";print("\n".join(l[:150] for l in t.splitlines()) if y in("2025","") else "\n".join(l[:110] for l in t.splitlines()[:25]))
