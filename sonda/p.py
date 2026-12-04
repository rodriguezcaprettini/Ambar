import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
t=requests.get("https://www.bancentral.gov.do/a/d/2598-subasta",headers=H,timeout=60).text
print(re.findall(r'<script[^>]+src="([^"]+)"',t))
for m in re.finditer(r"<script[^>]*>(.*?)</script>",t,re.S):
  c=m.group(1)
  if re.search(r"(?i)subast|ajax|fetch|\$\.get|url",c): print("----",c[:1500])
i=t.find("Subasta</");print(t[i-3000:i+200])
