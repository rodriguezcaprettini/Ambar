import sys,json,gzip,io,statistics as st
sys.path.insert(0,"scripts");import supa
out=[]
r=supa.pedir("GET",f"object/authenticated/{supa.BUCKET}/plazo_constante.json.gz")
raw=r.content;out.append(f"http {r.status_code} bytes_gz {len(raw)}")
try:d=json.loads(gzip.decompress(raw))
except Exception:d=json.loads(raw)
F=d["fechas"];out.append(f"cfgId {d['cfgId']} ver {d['cfg'].get('ver')} generado {d['generado']} sesiones {len(F)} {F[0]}..{F[-1]} metodos {d['cfg']['metodos']} ant {len(d.get('ant') or [])} aud {len(d.get('aud') or [])}")
k0=next(iter(d["series"]));out.append("forma "+k0+" "+json.dumps(d["series"][k0])[:300])
def serie(k):
    s=d["series"].get(k)
    if s is None:return None
    if isinstance(s,dict):
        for c in ("y","v","r"):
            if c in s:s=s[c];break
    return s
def val(x):
    if isinstance(x,(list,tuple)):x=x[0] if x else None
    return x if isinstance(x,(int,float)) else None
n12=min(len(F),250)
for g in ("SOB_DOP","SEH_DOP","BCRD_DOP","GLOB_USD","SEH_USD"):
    for m in d["cfg"]["metodos"]:
        fila=[]
        for t in d["cfg"]["plazos"]:
            s=serie(f"{g}|{t}|{m}")
            if s is None:fila.append(f"{t}A -");continue
            if isinstance(s,dict):v=[val(s.get(f)) for f in F]
            else:v=[val(x) for x in s]
            u=v[-n12:];c=sum(x is not None for x in u)
            ch=[abs(u[i]-u[i-1])*100 for i in range(1,len(u)) if u[i] is not None and u[i-1] is not None]
            sal=sum(x>100 for x in ch)
            ult=[(F[i],v[i]) for i in range(len(v)) if v[i] is not None]
            q=sorted(ch)
            fila.append(f"{t}A cob {c}/{len(u)}={100*c/len(u):.0f}% dmed {st.median(ch):.0f} p90 {q[int(.9*(len(q)-1))]:.0f} saltos>100 {sal}/{len(ch)} max {max(ch):.0f} ult {ult[-1][0]} {ult[-1][1]:.3f}" if ch else f"{t}A cob {c}/{len(u)}")
        out.append(f"[{g} {m}] "+" | ".join(fila))
open("sonda/probe.txt","w").write("\n".join(out))
