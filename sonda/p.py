import requests,re,json,urllib.parse,collections
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
base="https://mindustriard-my.sharepoint.com/personal/datos_micm_gob_do"
t=requests.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/",headers=H,timeout=60).text
L=re.findall(r'href="(https://mindustriard-my\.sharepoint\.com[^"]+)"',t)
t2=requests.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-gas-natural/",headers=H,timeout=60).text
L2=re.findall(r'href="(https://mindustriard-my\.sharepoint\.com[^"]+)"',t2)
print(len(L),len(L2),len(set(L)&set(L2)))
tot=collections.Counter();ej=[]
for u in sorted(set(L+L2))[:30]:
  S=requests.Session();S.headers.update(H)
  r=S.get(u,timeout=60);fid=urllib.parse.parse_qs(urllib.parse.urlparse(r.url).query).get("id",[""])[0]
  pend=[fid];n=0
  while pend:
    f=pend.pop()
    q=urllib.parse.quote(f.replace("'","''"))
    F=S.get(f"{base}/_api/web/GetFolderByServerRelativeUrl('{q}')/Files?$select=Name,ServerRelativeUrl,Length",headers={"Accept":"application/json;odata=nometadata"},timeout=60).json().get("value",[])
    D=S.get(f"{base}/_api/web/GetFolderByServerRelativeUrl('{q}')/Folders?$select=Name,ServerRelativeUrl",headers={"Accept":"application/json;odata=nometadata"},timeout=60).json().get("value",[])
    pend+= [d["ServerRelativeUrl"] for d in D if d["Name"]!="Forms"]
    for x in F: n+=1;tot[x["Name"].rsplit(".",1)[-1].lower()]+=1; 
    if F and len(ej)<12: ej.append(F[0]["ServerRelativeUrl"])
  print(fid,n)
print(tot);print(ej)
# probar descarga directa de un archivo con la cookie
S=requests.Session();S.headers.update(H);S.get(sorted(set(L))[0],timeout=60)
r=S.get(f"{base}/_api/web/GetFileByServerRelativeUrl('{urllib.parse.quote(ej[0])}')/$value",timeout=60);print("dl",r.status_code,r.headers.get("content-type"),len(r.content))
r=requests.get("https://mindustriard-my.sharepoint.com"+urllib.parse.quote(ej[0]),headers=H,timeout=60,allow_redirects=False);print("sin cookie",r.status_code,r.headers.get("location","")[:120])
for sm in ["https://micm.gob.do/sitemap_index.xml","https://micm.gob.do/wp-sitemap.xml","https://micm.gob.do/sitemap.xml"]:
  r=requests.get(sm,headers=H,timeout=60);print(sm,r.status_code,r.text[:600])
