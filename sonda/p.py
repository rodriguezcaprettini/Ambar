import urllib.request,os,subprocess
os.makedirs("sonda/datos",exist_ok=True)
U="https://anda.one.gob.do/index.php/metadata/export/105/ddi"
for ua in ["Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(U,headers={"User-Agent":ua,"Accept":"application/xml,text/xml,*/*"}),timeout=60);b=r.read();print("urllib",r.status,r.headers.get("Content-Type"),len(b));open("sonda/datos/roe105.xml","wb").write(b);print(b[:600])
    except Exception as e:
        print("urllib ERR",repr(e)[:150]);h=getattr(e,"headers",None)
        if h: print({k:h.get(k) for k in ("Server","cf-mitigated","CF-RAY","Content-Type")})
        try: print(e.read()[:400])
        except Exception: pass
r=subprocess.run(["curl","-sS","-o","/tmp/x.xml","-w","%{http_code} %{content_type} %{size_download}","-A","Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)",U],capture_output=True,text=True);print("curl",r.stdout,r.stderr[:200])
