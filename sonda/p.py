import json,urllib.request,urllib.parse,re,unicodedata,time,collections
out=[]
def get(u,data=None,t=200):
    r=urllib.request.Request(u,data=data,headers={"User-Agent":"Ambar-terminal/1.0 (sonda; rodriguezcaprettini.github.io/Ambar)"})
    with urllib.request.urlopen(r,timeout=t) as f: return f.read().decode("utf-8","replace")
def sa(s): return ''.join(c for c in unicodedata.normalize('NFD',str(s)) if unicodedata.category(c)!='Mn').lower()
def clave(n):
    s=sa(n);s=re.sub(r'\bvalor promedio\b.*$','',s);s=re.sub(r'^(sector|ensanche|ens\.?|urbanizacion|urb\.?|residencial|res\.?|barrio|bo\.?)\s+','',s);s=re.sub(r'^(de|del)\s+','',s);return re.sub(r'[^a-z0-9]+',' ',s).strip()
sin=json.load(open("sonda/dn_sin.json"));N={}
for sec,L in sin.items():
    for n in L:
        N.setdefault(clave(n),[]).append((sec,n))
        m=re.search(r'\((.*?)\)',n)
        if m: N.setdefault(clave(m.group(1)),[]).append((sec,n))
        N.setdefault(clave(re.sub(r'\(.*?\)','',n)),[]).append((sec,n))
try:
    q='[out:json][timeout:170];(nwr["name"](18.42,-70.03,18.56,-69.87);nwr["alt_name"](18.42,-70.03,18.56,-69.87);nwr["old_name"](18.42,-70.03,18.56,-69.87););out tags center;'
    j=json.loads(get("https://overpass-api.de/api/interpreter",data=("data="+urllib.parse.quote(q)).encode()))
    E=j["elements"];out.append(f"elementos {len(E)}")
    hit=collections.defaultdict(list)
    for e in E:
        t=e["tags"]
        for kn in ("name","alt_name","old_name"):
            if kn in t:
                k=clave(t[kn])
                if k in N and len(k)>3:
                    tipo=next((a+"="+t[a] for a in ("place","landuse","highway","building","amenity","leisure","shop","office","residential","boundary","tourism") if a in t),"otro")
                    c=e.get("center") or e;hit[k].append((tipo,round(c.get("lon",0),4),round(c.get("lat",0),4),e["type"]))
    tot=set(x for L in N.values() for x in L);enc=set(x for k in hit for x in N[k]);nohw=set(x for k,v in hit.items() if any(not a[0].startswith("highway") for a in v) for x in N[k])
    out.append(f"subsectores sin ubicar {len(tot)} con algun objeto {len(enc)} sin contar calles {len(nohw)}")
    out.append(str(collections.Counter(a[0] for v in hit.values() for a in v).most_common(25)))
    for k in ["paraiso","serralles","lope de vega","yolanda morales","el cayao","ferrua"]: out.append(k+" -> "+str(hit.get(k,[])[:8]))
    json.dump({k:v for k,v in hit.items()},open("sonda/dn_hits.json","w"))
except Exception as e: out.append("overpass ERROR "+repr(e)[:300])
for n in ["Paraíso","Ensanche Serrallés","Residencial Lope de Vega","Yolanda Morales","El Cayao","Ferrua","Ensanche Paraíso","Urbanización Fernández"]:
    try:
        j=json.loads(get("https://nominatim.openstreetmap.org/search?format=jsonv2&limit=3&countrycodes=do&viewbox=-70.03,18.56,-69.87,18.42&bounded=1&q="+urllib.parse.quote(n+", Santo Domingo")))
        out.append("nominatim "+n+" -> "+str([(x.get("display_name")[:70],x.get("category"),x.get("type"),x.get("lon")[:8],x.get("lat")[:7]) for x in j]))
    except Exception as e: out.append("nominatim "+n+" ERROR "+repr(e)[:150])
    time.sleep(1.2)
open("sonda/probe.txt","w").write("\n".join(out))
