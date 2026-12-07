import json,urllib.request,urllib.parse,re,csv,io,collections,os
os.makedirs("sonda/datos",exist_ok=True)
def raw(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=120).read()
for org in ["ministerio-de-vivienda-y-edificaciones","ministerio-de-obras-publicas-y-comunicaciones-mopc"]:
    try:
        j=json.loads(raw(f"https://datos.gob.do/api/3/action/package_search?rows=200&fq=organization:{org}"));print("ORG",org,j['result']['count'])
        for p in j['result']['results']: print("   ",p['name'],"|",p['title'],"|",p.get('metadata_modified','')[:10])
    except Exception as e: print("ERROR",org,repr(e)[:150])
try:
    b=raw("https://mivhed.gob.do/wp-content/uploads/2026/11/licencias-emitidas-2022-2026.csv");open("sonda/datos/licencias.csv","wb").write(b);print("csv bytes",len(b))
    t=None
    for enc in ("utf-8-sig","latin-1"):
        try: t=b.decode(enc);break
        except Exception: pass
    print(t[:1500])
    d=csv.Sniffer().sniff(t[:5000]);R=list(csv.reader(io.StringIO(t),d));print("filas",len(R),"cols",R[0])
    for i,c in enumerate(R[0]):
        vals=[r[i] for r in R[1:] if len(r)>i];u=collections.Counter(vals);print(i,c,"| distintos",len(u),"|",u.most_common(8) if len(u)<400 else (min(vals),max(vals),vals[:3]))
except Exception as e: print("ERROR csv",repr(e)[:200])
