import requests,re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"}
u="https://mercadodevalores.simv.gob.do/ParticipantEntity?participantTypeCode=EV&participantTypeName=Emisor%20de%20Valores"
r=requests.get(u,headers=H,timeout=40);t=r.text;print(r.status_code,len(t),"CF" if "Just a moment" in t or "cf-chl" in t else "")
print(re.sub(r"\s+"," ",t[:1500]))
print(sorted(set(re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"',t))))
print(sorted(set(re.findall(r'["\'](/?api/[^"\']+|https?://[^"\']*api[^"\']*)["\']',t)))[:30])
