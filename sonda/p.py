import subprocess,sys,site;subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","bs4","openpyxl","xlrd","pandas"]);sys.path.append(site.getusersitepackages())
import re,requests;sys.path.insert(0,"scripts")
H={"User-Agent":"Mozilla/5.0 Ambar/1.0"}
r=requests.get("https://www.bancentral.gov.do/a/d/2598",headers=H,timeout=60)
for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([^<]{0,80})</a>',r.text):
  if re.search(r'(?i)circulaci|vencim|plazo|inversionista|desmaterial',m.group(2)):print(m.group(2).strip(),"|",m.group(1))
from bcrd_archivos import lista
for pid in re.findall(r'/a/d/(\d+)',r.text):pass
