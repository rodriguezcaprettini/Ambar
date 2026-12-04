import sys,re,requests;sys.path.insert(0,"scripts")
from bcrd_archivos import lista
for p in ["2598"]:
  try:
    A=lista(p);print(p,len(A));[print(" ",a.get("t"),"|",a.get("u")) for a in A[:80]]
  except Exception as e:print("ERR",e)
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
for u in ["https://www.creditopublico.gob.do/inicio","https://www.creditopublico.gob.do/","https://www.creditopublico.gob.do/estadisticas"]:
  try:
    r=requests.get(u,headers=H,timeout=40);print("##",u,r.status_code,len(r.text))
    for m in sorted(set(re.findall(r'href="([^"]+)"',r.text))):
      if re.search(r'(?i)bono|vencim|estad|xls|subasta|domest|valores',m):print("  ",m)
  except Exception as e:print("ERR",u,e)
