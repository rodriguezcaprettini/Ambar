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
open("sonda/probe.txt","w").write("\n".join(out))
