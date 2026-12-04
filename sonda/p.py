import requests,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
js=requests.get("https://www.bancentral.gov.do/Scripts/mainScript.js",headers=H,timeout=60).text
for m in re.finditer(r"servicePath\s*\+\s*['\"]([^'\"]+)",js): print("EP",m.group(1))
print(re.findall(r"articleIdToFetch[^;]{0,200}",js)[:5])
for path in ["api/article/getarticle?articleId=2598-subasta","api/Article/GetArticle/2598-subasta","api/articles/2598-subasta"]:
  try:
    r=requests.get("https://gdc-v1-as-prd-cc.azurewebsites.net/"+path,headers=H,timeout=60);print(path,r.status_code,r.text[:300])
  except Exception as e: print(path,e)
