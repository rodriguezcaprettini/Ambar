import urllib.request, urllib.parse, json, os, gzip, time, re, unicodedata
D=os.path.dirname(os.path.abspath(__file__)); I=json.load(open(D+"/vias_in.json"))
def sin(s):
    s=unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower();return re.sub(r"\s+"," ",s).strip()
def cv(n):
    s=sin(n);s=re.sub(r"\(.*?\)"," ",s)
    s=re.sub(r"\b(avenida|ave|av|calle|c/|carretera|carr|autopista|aut|autovia|prolongacion|prol|boulevard|bulevar|blvd|paseo|camino|callejon|via|expreso|marginal|de la|de los|de las|del|de|la|el|los|las|dr|doctor|gral|general|pte|presidente|ing|ingeniero|lic|prof|profesor|padre|monsenor|mons|san|santa|sto|santo)\b\.?"," ",s)
    return re.sub(r"[^a-z0-9]+"," ",s).strip()
EP=["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter","https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
def over(q):
    for k in range(2):
        for ep in EP:
            try:
                r=urllib.request.Request(ep,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":"Ambar terminal (github.com/rodriguezcaprettini/Ambar)"})
                with urllib.request.urlopen(r,timeout=190) as f: return json.loads(f.read())["elements"]
            except Exception as e: err=str(e)[:80]
        time.sleep(15)
    raise RuntimeError(err)
OUT={}
for p,names in I["n"].items():
    if p not in I["b"] or not names: continue
    S=set(names); b=I["b"][p]
    toks=sorted({re.sub(r"[aeiou]",".",max(n.split(),key=len)) for n in names if len(max(n.split(),key=len))>=4})
    rx="|".join(toks)
    try: E=over(f'[out:json][timeout:170];way["highway"]["name"~"{rx}",i]({b[0]},{b[1]},{b[2]},{b[3]});out geom;')
    except Exception as e: print(p,"ERR",e); continue
    V={}
    for w in E:
        k=cv(w["tags"].get("name"))
        if k in S and w.get("geometry"):
            g=[[round(q["lon"],4),round(q["lat"],4)] for q in w["geometry"]]
            if len(g)>14: g=g[::2]+[g[-1]]
            V.setdefault(k,[]).append(g)
    OUT[p]=V; print(p,"vías OSM",len(E),"| nombres Catastro",len(S),"| casados",len(V),"| tramos",sum(len(v) for v in V.values())); time.sleep(4)
os.makedirs(D+"/geo",exist_ok=True)
b=json.dumps(OUT,ensure_ascii=False,separators=(",",":")).encode(); open(D+"/geo/vias.json.gz","wb").write(gzip.compress(b,9)); print("total KB",len(b)//1024)
