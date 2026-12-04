import requests,re,json,urllib.parse
H={"User-Agent":"AmbarBot/1.0 (+https://github.com/rodriguezcaprettini/Ambar)"}
t=requests.get("https://micm.gob.do/direcciones/combustibles/avisos-semanales-de-precios/avisos-semanales-de-precios-de-combustibles/",headers=H,timeout=60).text
L=re.findall(r'<a[^>]+href="(https://mindustriard-my\.sharepoint\.com[^"]+)"[^>]*>(.*?)</a>',t,re.S)
u,n=L[0];print(n.strip()[:50],u)
S=requests.Session();S.headers.update(H)
r=S.get(u,timeout=60);print(r.status_code,r.url[:160],list(S.cookies.keys()))
q=urllib.parse.parse_qs(urllib.parse.urlparse(r.url).query);fid=q.get("id",[""])[0];print("folder",fid)
base="https://mindustriard-my.sharepoint.com/personal/datos_micm_gob_do"
for api in [f"{base}/_api/web/GetFolderByServerRelativeUrl('{fid}')/Files?$select=Name,ServerRelativeUrl,Length,TimeLastModified",
            f"{base}/_api/web/GetFolderByServerRelativeUrl('{fid}')/Folders?$select=Name,ServerRelativeUrl"]:
  r=S.get(api,headers={"Accept":"application/json;odata=nometadata"},timeout=60);print(r.status_code,r.text[:1200])
# RenderListDataAsStream
r=S.post(f"{base}/_api/web/GetList('/personal/datos_micm_gob_do/Documents')/RenderListDataAsStream",headers={"Accept":"application/json;odata=nometadata","Content-Type":"application/json;odata=nometadata"},json={"parameters":{"RenderOptions":2,"FolderServerRelativeUrl":fid}},timeout=60)
print("RLDAS",r.status_code,r.text[:1500])
# powerbi
t=requests.get("https://datacomex.micm.gob.do/dashboard/",headers=H,timeout=60).text
print(re.findall(r'<h[1-4][^>]*>(.*?)</h[1-4]>',t,re.S)[:10])
r=requests.get("https://preciosjustos.micm.gob.do/api/productos",headers=H,timeout=60);print("PJ",r.status_code,r.text[:200])
