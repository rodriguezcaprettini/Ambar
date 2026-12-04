import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
r=requests.get("https://www.feller-rate.com/clasificacion-riesgo/10172/banco-multiple-ademi-s-a",headers=H,timeout=40);t=r.text
L=sorted(set(re.findall(r'href="([^"#]+)"',t)));print([x for x in L if "pdf" in x.lower() or "informe" in x or "comunicado" in x][:80])
i=t.find("Solvencia");print(re.sub(r'\s+',' ',re.sub('<[^>]+>',' | ',t[i-800:i+3000]))[:2500])
r=requests.get("https://www.feller-rate.com/clasificacion-area/do/16",headers=H,timeout=40);t=r.text
print(re.findall(r'(?:pag|page|letra|ini)[a-z]*=[^"&\']+',t)[:30]);print(re.findall(r'<form[^>]*>',t)[:5]);print(re.findall(r'onclick="[^"]{0,120}',t)[:20])
