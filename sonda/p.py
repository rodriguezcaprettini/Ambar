import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
r=requests.get("https://www.bancentral.gov.do/a/d/2598-subasta",headers=H,timeout=60);print(r.status_code,len(r.text))
t=r.text
print(re.findall(r"<title>(.*?)</title>",t,re.S))
L=sorted(set(re.findall(r'href=["\']([^"\'#]+)["\']',t)))
for l in L:
  if re.search(r"\.(xls|xlsx|pdf|csv|zip)|subasta|/a/d/",l,re.I): print(l)
i=t.find("ubasta");print(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",t[i-200:i+4000]))[:3000])
