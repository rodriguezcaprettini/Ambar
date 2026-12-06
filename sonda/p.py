import subprocess,sys,site,re,json
subprocess.run([sys.executable,"-m","pip","install","-q","--user","--break-system-packages","requests","xlrd"]);sys.path.append(site.getusersitepackages())
sys.path.insert(0,"sonda")
import icdv,requests
G,u=icdv.grupos()
D={}
for g in G[1:]:
    for s in g["series"]: D.setdefault(s["n"],{})[g["id"]]=s["v"]
for n,d in D.items():
    ks=list(d);same=all(d[k]==d[ks[0]] for k in ks);mx=max(max(abs((a or 0)-(b or 0)) for a,b in zip(d[k],d[ks[0]])) for k in ks)
    print(f"{n[:60]:60} tipos={','.join(k[5:] for k in ks):12} igual={same} difmax={mx:.2f}")
S=requests.Session();S.headers.update(icdv.UA)
for q in ["icdv","ICDV","reporte-icdv","indice","costos"]:
    L=[];pg=1
    while pg<6:
        r=S.get(f"https://acoprovi.org/wp-json/wp/v2/media?search={q}&per_page=100&page={pg}",timeout=40)
        if r.status_code!=200: print("media",q,r.status_code,r.text[:120]);break
        J=r.json()
        if not J: break
        L+= [(m.get("date","")[:10],m.get("source_url"),m.get("mime_type")) for m in J];pg+=1
    print("## media",q,len(L))
    for x in sorted(set(L))[-60:]: print("   ",x)
