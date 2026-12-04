import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
r=requests.get("https://cepm.com.do/inversionistas/",headers=H,timeout=40);t=r.text;print(r.status_code,len(t),"CF" if "Just a moment" in t else "")
L=re.findall(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>',t,re.S|re.I);print(len(L))
for u,x in L[:200]:print(u," | ",re.sub(r"\s+"," ",re.sub("<[^>]+>","",x))[:80])
