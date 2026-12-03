import requests,json,os
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://www.aduanas.gob.do";d=json.load(open("sonda/adu.json"));os.makedirs("sonda/x",exist_ok=True)
for c in d["doc3442"]:
  docs=c["documents"]
  if c["categoryName"].startswith("Recaud"):docs=docs[:1]
  for i,x in enumerate(docs):
    r=requests.get(B+x["documentFile"],headers=H,timeout=120);open(f"sonda/x/{c['categoryName'][:3]}{i}.xlsx","wb").write(r.content);print(x["documentName"],r.status_code,len(r.content))
