import urllib.request,re
out=[]
def get(u,t=120):
    r=urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (sonda)"})
    with urllib.request.urlopen(r,timeout=t) as f:
        return f.status,f.headers.get("Content-Type"),f.headers.get("Access-Control-Allow-Origin"),f.read()
def T(n,fn):
    try: out.append("== "+n+"\n"+str(fn()))
    except Exception as e: out.append("== "+n+" ERROR "+repr(e)[:300])
def caps():
    x=get("https://tiles.maps.eox.at/wmts/1.0.0/WMTSCapabilities.xml")[3].decode()
    ids=re.findall(r"<Layer>\s*(?:<ows:Title>.*?</ows:Title>\s*)?.*?<ows:Identifier>(.*?)</ows:Identifier>",x,re.S)
    i=x.find("<ows:Identifier>WGS84<");return str(ids)+"\n"+x[i:i+1500]+"\n"+str(re.findall(r'template="(.*?)"',x)[:3])
T("caps",caps)
for i,u in enumerate(["https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/8/101/156.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/13/3254/5007.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/14/6508/10014.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/15/13016/20028.jpg","https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless/default/WGS84/16/26032/40056.jpg",
  "https://tiles.maps.eox.at/wms?service=WMS&version=1.1.1&request=GetMap&layers=s2cloudless&styles=&srs=EPSG:4326&bbox=-70.0,18.4,-69.85,18.52&width=800&height=640&format=image/jpeg"]):
    def f(u=u,i=i):
        s,c,a,b=get(u);open(f"sonda/t{i}.jpg","wb").write(b);return (s,c,a,len(b))
    T(u[-60:],f)
open("sonda/probe.txt","w").write("\n".join(out))
