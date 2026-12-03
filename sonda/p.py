import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://sb.gob.do"
x=requests.get(B+"/supervisados/entidades-de-intermediacion-financiera/",headers=H,timeout=60)
t=x.text;m=re.search(r"<main.*?</main>",t,re.S);t=m.group(0) if m else t
print(len(t));print(re.sub(r'<(?!a )[^>]+>',' ',re.sub(r'\s+',' ',t))[:3000])
print(sorted(set(re.findall(r'(?:href|src|data-[a-z]+)="([^"]+)"',t)))[:60])
print(re.findall(r'https?://[^"\' ]*(?:api|json)[^"\' ]*',x.text)[:20])
