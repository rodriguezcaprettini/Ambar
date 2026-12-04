import requests
r=requests.get("https://mercadodevalores.simv.gob.do/RegistrationCard?code=SIVEV-072",headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Ambar/1.0"},timeout=40)
print(r.status_code,len(r.text),"CF" if "Just a moment" in r.text else "",r.text[:200])
