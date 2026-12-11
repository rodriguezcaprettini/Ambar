import sys,json,gzip,io,statistics as st
sys.path.insert(0,"scripts");import supa
out=[]
r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/plazo_constante.json.gz")
raw=r.content;out.append(f"http {r.status_code} bytes_gz {len(raw)}")
try:d=json.loads(gzip.decompress(raw))
except Exception:d=json.loads(raw)
F=d["fechas"];out.append(f"cfgId {d['cfgId']} ver {d['cfg'].get('ver')} generado {d['generado']} sesiones {len(F)} {F[0]}..{F[-1]} metodos {d['cfg']['metodos']} aud {len(d.get('aud') or [])}")

def serie(k):
    s=d["series"].get(k)
    return None if s is None else s.get("o") or {}
def val(x):
    return x if isinstance(x,(int,float)) else None
n12=min(len(F),250)
for g in ("SOB_DOP","GLOB_USD","SEH_DOP","BCRD_DOP","SEH_USD"):
    for m in (["mer","lin"] if g in ("SOB_DOP","GLOB_USD") else ["lin"]):
        fila=[]
        for t in d["cfg"]["plazos"]:
            s=serie(f"{g}|{t}|{m}")
            if s is None:fila.append(f"{t}A -");continue
            v=[val(s.get(f)) for f in F]
            u=v[-n12:];c=sum(x is not None for x in u)
            ch=[abs(u[i]-u[i-1])*100 for i in range(1,len(u)) if u[i] is not None and u[i-1] is not None]
            sal=sum(x>100 for x in ch)
            ult=[(F[i],v[i]) for i in range(len(v)) if v[i] is not None]
            q=sorted(ch)
            n1=sum(x is not None for x in v[-21:]);fila.append(f"{t}A cob {c}/{len(u)}={100*c/len(u):.0f}% 1M {n1}/21 dmed {st.median(ch):.0f} p90 {q[int(.9*(len(q)-1))]:.0f} saltos>100 {sal}/{len(ch)} max {max(ch):.0f} ult {ult[-1][0]} {ult[-1][1]:.3f}" if ch else f"{t}A cob {c}/{len(u)}")
        out.append(f"[{g} {m}] "+" | ".join(fila))
A=d.get("ant");out.append("ant tipo "+type(A).__name__+" "+(str(list(A.keys())[:6]) if isinstance(A,dict) else str(len(A or [])))[:200])
if isinstance(A,dict):
    for k,v in list(A.items())[:2]:out.append("  "+str(k)+" "+(str(list(v.keys())[:8]) if isinstance(v,dict) else type(v).__name__)[:200])
# incoherencias: valores fuera de 2..20 % y cruces grandes entre plazos vecinos el mismo dia (solo conteos)
P=d["cfg"]["plazos"];o={t:serie(f"SOB_DOP|{t}|mer") for t in P}
raros=sum(1 for t in P for f,x in o[t].items() if not 2<x<20)
inv=0;tot=0;porm={}
for i in range(len(P)-1):
    for f,x in o[P[i]].items():
        y=o[P[i+1]].get(f)
        if y is None:continue
        tot+=1
        if abs(y-x)>3:inv+=1;porm[f[:7]]=porm.get(f[:7],0)+1
out.append(f"SOB mer fuera de 2-20%: {raros} · saltos >300 pb entre plazos vecinos el mismo dia: {inv}/{tot} · por mes {dict(sorted(porm.items()))}")
bajos={}
for t in P:
    for f,x in o[t].items():
        if x<8 and f>="2025-03":bajos[f[:7]]=bajos.get(f[:7],0)+1
out.append(f"SOB mer valores <8% por mes (desde 2025-03): {dict(sorted(bajos.items()))}")
def tri(f):return f[:4]+"T"+str((int(f[5:7])-1)//3+1)
for gid in ("SOB_DOP","GLOB_USD"):
    oo={t:serie(f"{gid}|{t}|mer") for t in P};Q=sorted({tri(f) for f in F})
    for q in Q:
        out.append(f"{gid} {q} mediana "+" ".join(f"{t}A {st.median([x for f,x in oo[t].items() if tri(f)==q]):.2f}({sum(1 for f in oo[t] if tri(f)==q)})" if any(tri(f)==q for f in oo[t]) else f"{t}A -" for t in P))
# en los dias con 5A y 10A: diferencia 10A-5A
df=[(f,o[10 if 10 in o else "10"][f]-x) for f,x in o[5 if 5 in o else "5"].items() if f in o[10 if 10 in o else "10"]]
if df:
    v=sorted(x for _,x in df);out.append(f"SOB 10A-5A: n {len(v)} min {v[0]:.2f} p10 {v[int(.1*(len(v)-1))]:.2f} med {st.median(v):.2f} p90 {v[int(.9*(len(v)-1))]:.2f} max {v[-1]:.2f} · ultimos 12M n {sum(1 for f,_ in df if f>=F[-250])} med {st.median([x for f,x in df if f>=F[-250]]):.2f}")
# detalle agregado de los votos largos admitidos (>6 anos) en los ultimos 60 dias: cuantos, por prefijo y rendimiento mediano
import collections
C=collections.defaultdict(list);NV=0
for f in F[-60:]:
    mk=((d["dias"].get(f) or {}).get("SOB_DOP") or {}).get("mk")
    if not mk:continue
    NV+=1
    for v in mk.get("v",[]):
        tit,ven,y=v[0],v[1],v[2];fl=v[6] if len(v)>6 else 0
        an=(int(ven[:4])-int(f[:4]))+(int(ven[5:7])-int(f[5:7]))/12
        if an>6:C[("".join(ch for ch in tit if ch.isalpha())[:4],"dentro" if fl else "fuera")].append(y)
out.append(f"SOB ultimos 60 dias ({NV} con curva) votos >6 anos: "+" · ".join(f"{k[0]} {k[1]} n {len(v)} med {st.median(v):.2f}" for k,v in sorted(C.items())))
C2=collections.defaultdict(list)
for f in F[-60:]:
    mk=((d["dias"].get(f) or {}).get("SOB_DOP") or {}).get("mk")
    if not mk:continue
    for v in mk.get("v",[]):
        an=(int(v[1][:4])-int(f[:4]))+(int(v[1][5:7])-int(f[5:7]))/12
        b="0-2" if an<2 else "2-4" if an<4 else "4-6" if an<6 else "6+"
        C2[(b,v[5],"dentro" if (v[6] if len(v)>6 else 0) else "fuera")].append(v[2])
out.append("SOB ultimos 60 dias votos por tramo/rueda: "+" · ".join(f"{k[0]} {k[1]} {k[2]} n {len(v)} med {st.median(v):.2f}" for k,v in sorted(C2.items())))
out=out[:2]
for t in P:
    z=d["series"][f"SOB_DOP|{t}|mer"]["z"][-21:];out.append(f"SOB {t}A motivos ultimas 21: "+str(dict(collections.Counter(z))))
B=collections.defaultdict(lambda:[0,set(),[]])
for f in F[-30:]:
    mk=((d["dias"].get(f) or {}).get("SOB_DOP") or {}).get("mk")
    if not mk:continue
    for v in mk.get("v",[]):
        an=(int(v[1][:4])-int(f[:4]))+(int(v[1][5:7])-int(f[5:7]))/12
        b="5-8" if 5<=an<8 else "8-12" if 8<=an<=12 else "12+" if an>12 else None
        if not b:continue
        k=(b,"d10" if ((v[6] if len(v)>6 else 0)&2) else "f10")
        B[k][0]+=1;B[k][1].add(v[0]);B[k][2].append(v[2])
out.append("SOB ultimas 30 sesiones votos largos (ventana 10): "+" · ".join(f"{k[0]} {k[1]} votos {v[0]} titulos {len(v[1])} med {st.median(v[2]):.2f}" for k,v in sorted(B.items())))
mx=[]
for f in F[-30:]:
    mk=((d["dias"].get(f) or {}).get("SOB_DOP") or {}).get("mk")
    if mk and mk.get("c",{}).get("10"):c=mk["c"]["10"];mx.append((round(c[4],1),round(c[5],1)))
out.append("rango admitido ventana 10 (a,b) ultimas 30: "+str(mx)[:700])
open("sonda/probe.txt","w").write("\n".join(out))
