import json,urllib.request,urllib.parse,re,io,zipfile,collections
out=[]
def get(u,t=120,raw=False):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f:
        b=f.read();return (f.status,f.headers.get("Content-Type"),len(b),b) if raw else b.decode("utf-8","replace")
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
def caps():
    x=get("https://tiles.maps.eox.at/wmts/1.0.0/WMTSCapabilities.xml")
    L=re.findall(r"<Layer>.*?</Layer>",x,re.S)
    r=[]
    for l in L:
        idn=re.findall(r"<ows:Identifier>(.*?)</ows:Identifier>",l)
        if idn and "2016" in idn[0]: r.append(idn[0]+" | "+" ".join(re.findall(r"<TileMatrixSet>(.*?)</TileMatrixSet>",l))+" | "+" ".join(re.findall(r'template="(.*?)"',l))+" | "+" ".join(re.findall(r"<Format>(.*?)</Format>",l)))
    tm=re.findall(r"<TileMatrixSet>\s*<ows:Identifier>(.*?)</ows:Identifier>.*?</TileMatrixSet>",x,re.S)
    return "\n".join(r)+"\n"+str(tm)+"\n"+str(len(x))
T("caps",caps)
for u in ["https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2016/default/WGS84/8/101/156.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2016/default/WGS84/13/3254/5007.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2016/default/WGS84/14/6508/10014.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2016/default/WGS84/15/13016/20028.jpg",
  "https://tiles.maps.eox.at/wms?service=WMS&version=1.1.1&request=GetMap&layers=s2cloudless-2016&styles=&srs=EPSG:4326&bbox=-70.0,18.4,-69.85,18.52&width=800&height=640&format=image/jpeg"]:
    def f(u=u):
        s,c,n,b=get(u,raw=True);open("sonda/"+re.sub(r"\W+","_",u[-40:])+".jpg","wb").write(b) if n<400000 else None;return (s,c,n,get.__name__)
    T(u[-60:],f)
def hdx():
    s,c,n,b=get("https://data.humdata.org/dataset/1b26ea94-4d28-4167-9209-4984ab087973/resource/66c7a7c9-5be1-4b1a-8b5a-a559e0c970a8/download/dom_admin_boundaries.geojson.zip",t=300,raw=True)
    z=zipfile.ZipFile(io.BytesIO(b));r=[str([(i.filename,i.file_size) for i in z.infolist()])]
    for i in z.infolist():
        if re.search(r"adm(in)?_?[34]",i.filename.lower()) and i.filename.endswith("json"):
            j=json.loads(z.read(i));F=j["features"];r.append(i.filename+" n="+str(len(F))+" props="+str(F[0]["properties"]))
            k1=[k for k in F[0]["properties"] if re.search(r"adm1_(es|name)|ADM1_ES",k)]
            if k1:
                c=collections.Counter(f["properties"][k1[0]] for f in F);r.append(str(c.most_common(40)))
                dn=[f["properties"] for f in F if "Distrito Nacional" in str(f["properties"][k1[0]])];r.append("DN: "+str([[v for k,v in p.items() if re.search(r"adm[234]_(es|name)$",k.lower())] for p in dn][:80]))
    return "\n".join(r)
T("hdx",hdx)
open("sonda/probe.txt","w").write("\n".join(out))
