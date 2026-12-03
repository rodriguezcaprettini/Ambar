import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sb.gob.do"
x=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/",headers=H,timeout=60).text
ents=sorted(set(re.findall(r'entidades-de-intermediacion-financiera/([a-z0-9-]+)/',x)))
print(len(ents),ents)
for e in ents[:3]:
  y=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/"+e+"/",headers=H,timeout=60).text
  for m in re.finditer(r'href="([^"]*/media/[^"]+\.(?:pdf|xlsx?))"[^>]*>(.{0,120})',y):print(e,m.group(1),re.sub(r'<[^>]+>|\s+',' ',m.group(2))[:80])
