import json,urllib.request,urllib.parse,re,csv,io,collections,os
os.makedirs("sonda/datos",exist_ok=True)
def raw(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Ambar-terminal/1.0 (rodriguezcaprettini.github.io/Ambar)"}),timeout=t).read()
for org in ["registro-inmobiliario","direccion-general-de-impuestos-internos-dgii","superintendencia-de-bancos-de-la-republica-dominicana","direccion-general-de-catastro-nacional"]:
    try:
        j=json.loads(raw(f"https://datos.gob.do/api/3/action/package_search?rows=200&fq=organization:{org}"));print("ORG",org,j['result']['count'])
        for p in j['result']['results']: print("   ",p['name'][:60],"|",p['title'][:110],"|",p.get('metadata_modified','')[:10])
    except Exception as e: print("ERR",org,repr(e)[:120])
for n,u in [("rt","https://ri.gob.do/wp-content/uploads/Transparencia/DatosAbiertos/DA_Tramites_RT.csv")]:
    try:
        b=raw(u,120);open(f"sonda/datos/ri_{n}.csv","wb").write(b[:3000000]);t=b.decode("utf-8-sig","replace");d=";" if t[:2000].count(";")>t[:2000].count(",") else ","
        R=list(csv.reader(io.StringIO(t),delimiter=d));print(n,"filas",len(R),R[0]);[print("  ",r) for r in R[1:4]]
        for i,c in enumerate(R[0]):
            v=[r[i] for r in R[1:] if len(r)>i];u2=collections.Counter(v);print("  ",i,c,len(u2),u2.most_common(25) if len(u2)<200 else (min(v),max(v)))
    except Exception as e: print("ERR",n,repr(e)[:200])
