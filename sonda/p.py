import requests,json,os,re
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
D=json.load(open("sonda/sipen_docs.json"))
os.makedirs("sonda/s",exist_ok=True)
sel=[d for d in D if d[1].endswith(".xlsx") and (re.search(r"nueva-metodologia$|descontinuada$|fondos-de-pensiones-202[56]$",d[0]))]
for i,(p,u,t) in enumerate(sel[:45]):
  r=requests.get(u,headers=H,timeout=90)
  n=f"sonda/s/{i:02d}.xlsx";open(n,"wb").write(r.content);print(i,p.split('/')[-1],t[:70],len(r.content))
