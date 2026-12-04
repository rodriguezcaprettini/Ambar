import requests,re
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
t=requests.get("https://micm.gob.do/post_combustibles-sitemap.xml",headers=H,timeout=60).text;U=re.findall(r"<loc>([^<]+)</loc>",t)
import collections
yrs=collections.Counter()
for u in U:
  m=re.search(r"(20\d\d)/?$",u); yrs[m.group(1) if m else "?"]+=1
print(yrs)
for u in [U[-1],U[-200],[x for x in U if "importacion" in x][0],[x for x in U if "gas-natural" in x][0]]:
  p=requests.get(u,headers=H,timeout=60).text
  print("\n",u,len(p));print(sorted(set(re.findall(r'(https?:[^"\'\s<>]+?\.(?:pdf|xlsx?))',p,re.I)))[:6])
  i=p.find('entry-content');print(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",p[i:i+3000]))[:400] if i>0 else "")
  print(re.findall(r'<(?:iframe|embed|object)[^>]+>',p)[:3])
