import urllib.request,re,json,os
os.makedirs("sonda/datos",exist_ok=True)
def raw(u,t=60):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=t);return r.status,r.headers.get("Content-Type"),r.read()
def txt(h): return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",re.sub(r"(?s)<(script|style).*?</\1>"," ",h)))
B="https://anda.one.gob.do/index.php"
for u in [B+"/catalog/105",B+"/catalog/105/study-description",B+"/catalog/105/data-dictionary",B+"/catalog/105/get-microdata",B+"/catalog/105/related-materials",B+"/api/catalog/105?id_format=id",B+"/api/catalog/search?sk=edificaciones&ps=50",B+"/api/catalog/search?sk=ROE&ps=50",B+"/api/catalog/105/data_files?id_format=id",B+"/api/catalog/105/resources?id_format=id","https://anda.one.gob.do/robots.txt"]:
    try:
        s,c,b=raw(u);h=b.decode("utf-8","replace");print("==",u,s,c,len(b))
        if "json" in (c or ""): print(h[:3500])
        else:
            print(txt(h)[:1800]);L=sorted(set(re.findall(r'href="([^"]+(?:download|\.pdf|\.xlsx?|\.csv|\.zip|\.sav|\.dta)[^"]*)"',h)));print("ENLACES",L[:40])
    except Exception as e: print("== ERR",u,repr(e)[:160])
