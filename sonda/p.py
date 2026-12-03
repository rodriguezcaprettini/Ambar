import requests,re,json,html,collections
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
S=requests.Session();S.headers.update(H)
cola=collections.deque([("https://sipen.gob.do/estadisticas",0)]);vistos=set();docs=[]
while cola and len(vistos)<120:
  u,d=cola.popleft()
  if u in vistos:continue
  vistos.add(u)
  try:t=S.get(u,timeout=60).text
  except Exception as e:print("ERR",u,e);continue
  m=re.search(r'<main.*?</main>',t,re.S);t=m.group(0) if m else t
  for a in re.finditer(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',t,re.S):
    h=html.unescape(a.group(1));tx=re.sub(r'<[^>]+>|\s+',' ',a.group(2)).strip()
    if "/descarga/" in h:docs.append((u.split("/estadisticas/")[-1],h,tx[:120]))
    elif h.startswith("https://sipen.gob.do/estadisticas/") and d<4 and h not in vistos and "?" not in h:cola.append((h,d+1))
print("paginas",len(vistos),"docs",len(docs))
from collections import Counter
print(Counter(d[0] for d in docs).most_common(40))
for d in docs[:5]+[x for x in docs if re.search(r'\.xlsx?',x[1])][:40]:print(d)
json.dump(docs,open("sonda/sipen_docs.json","w"),ensure_ascii=False,indent=0)
