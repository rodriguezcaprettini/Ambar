import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sb.gob.do"
x=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/",headers=H,timeout=60).text
print(sorted(set(re.findall(r'["\'](/[^"\']*(?:api|umbraco|surface|json|ajax)[^"\']*)["\']',x)))[:40])
print(sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"',x))))
print(re.findall(r'(?:fetch|axios|\$\.(?:get|post|ajax))\(([^)]{0,200})',x)[:20])
for m in re.finditer(r'entidades-de-intermediacion-financiera/[a-z0-9-]+/?',x):print(m.group(0))
