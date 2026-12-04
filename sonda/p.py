import requests,re,io
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
t=requests.get("https://www.bancentral.gov.do/a/d/2598-subasta",headers=H,timeout=60).text
for m in re.finditer(r"(?i)subasta|resultado",t):
  pass
i=t.find('id="main"');j=t.find('<footer')
body=re.sub(r"<script.*?</script>|<style.*?</style>","",t,flags=re.S)
txt=re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",body))
k=txt.find("Subasta");print(txt[k-100:k+3500] if k>0 else txt[:3000])
print(re.findall(r'(https?://[^"\'\s]+(?:api|json|ashx|asmx)[^"\'\s]*)',t)[:20])
print(re.findall(r'<iframe[^>]+>',t))
import openpyxl,xlrd
for u in ["https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/valores_circulacion_serie_historica.xls","https://cdn.bancentral.gov.do/documents/instrumentos-de-inversion/instrumentos-operaciones-de-mercado-abierto/documents/Reporto-Plazos-BCRD.xlsx","https://cdn.bancentral.gov.do/documents/certificados_inversion_ti.xls"]:
  r=requests.get(u,headers=H,timeout=60);print("\n==",u[-50:],r.status_code,len(r.content))
