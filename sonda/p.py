import requests,re,json,zipfile,io,os,urllib.parse
H={"User-Agent":"Ambar/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
B="https://dgii.gov.do"
d=json.load(open("sonda/dgii.json"))
x=requests.get(B+"/estadisticas/Ingresos/Paginas/default.aspx",headers=H,timeout=60).text
open("sonda/ingresos.html","w").write(x)
print("ING links",sorted(set(re.findall(r'(?:href|src)="([^"]+)"',x)))[:200])
Z=sorted({f for v in d.values() if isinstance(v,dict) for f in v["files"] if f.lower().endswith(".zip")})
os.makedirs("sonda/z",exist_ok=True)
for f in Z:
  u=B+urllib.parse.quote(f)
  try:
    r=requests.get(u,headers=H,timeout=180);z=zipfile.ZipFile(io.BytesIO(r.content))
    print("ZIP",f,len(r.content),[(i.filename,i.file_size) for i in z.infolist()][:40])
    if len(r.content)<3_000_000:open("sonda/z/"+re.sub(r'[^A-Za-z0-9.-]','_',f.split("/estadisticas/")[1]),"wb").write(r.content)
  except Exception as e:print("ERR",f,e)
