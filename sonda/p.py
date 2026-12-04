import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
for u in ["https://www.feller-rate.com/clasificacion-registro/DO/regis","https://www.feller-rate.com/clasificacion-cp/10172/20561/banco-multiple-ademi","https://www.feller-rate.com/clasificacion-area/do/16"]:
  r=requests.get(u,headers=H,timeout=40);t=r.text;print("##",u,r.status_code,len(t))
  L=sorted(set(re.findall(r'href="([^"#]+)"',t)));print(len(L),[x for x in L if "/w15/" not in x and "regulacion" not in x][:120])
  i=t.find("Ademi");print(re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',t[i-1500:i+2500]))[:1500] if i>0 else "")
